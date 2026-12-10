"""La lista de lo que saldría en la segunda lectura de los «Cumple»: la que ve el evaluador y la que se
guarda al autorizar (T-482; REQ-240, REQ-241, REQ-244; ADR-0107, ADR-0108; plan 033, «Autorización y
puerta» y «Transaccionalidad, reintento y topes»).

**Solo lee.** Arma la lista sin mandar nada, sin pasar por la puerta (que deja registro de lo que
bloquea) y sin escribir en la base: ni un hecho de auditoría, ni un pedido, ni una fila. Todo sale de
datos cerrados de la base (nunca del texto libre de un modelo, ADR-0095).

**Qué puntos** son candidatos: el resultado vigente de cada par (oferta, requisito de la matriz
validada) es «Cumple». Cada uno pasa por la decisión previa (`reading_gate.decide`: los motivos de
`verifier.skip_reason`, `decidido_por_la_comision`, `ya_tuvo_segunda_lectura` y la clase de cada
documento citado), más dos comprobaciones que repiten las de la puerta para no mostrar como «sale» lo
que ella bloquearía: el requisito que depende de una consulta externa (`guard._external_requirement`)
y el documento citado de un tipo que la puerta no deja salir (`documento_no_permitido`, motivo propio de
esta lista: no está en `reading_gate.REASONS`).

**Qué sale y qué no.** Sale el punto sin motivo. Sus documentos son los citados por los puntos que
salen (`salen`: título tal como sale, archivo, huella y clase). Los que no salen se listan uno por
uno si los decide la puerta de seguridad o la Comisión (`LISTED_REASONS`); los que decide una regla del
código y no tienen una cita para releer (`RULE_REASONS`) solo se cuentan (`by_rule`).

**Forma de la lista guardada** (la lee la puerta, `guard._Check.authorization`, para esta etapa; no se
cambian nombres ni tipos):

    {"etapa": "verificador",
     "ofertas": [{"oferta": <id>, "numero": <n>,
                  "salen": [{"documento": <id>, "numero_en_pedido": <1..n>, "titulo": "",
                             "archivo": "", "sha256_archivo": "", "clase": <id de la fila de clase>}],
                  "no_salen": [{"documento": <id>, "titulo": "", "archivo": "", "motivo": "<clave>"}],
                  "quitados": [],
                  "puntos": [{"requisito": <id>, "resultado": <id>, "documentos": [<id>]}],
                  "puntos_no_enviados": [{"requisito": <id>, "resultado": <id>,
                                          "motivo": "<clave>", "documentos": [<id>]}],
                  "estimado_usd": "0.1234"}]}

`quitados` queda siempre vacío (el evaluador no quita archivos en esta etapa). `salen` son solo los
documentos citados por los puntos que salen; cada punto trae los suyos en `documentos` y la puerta no
deja salir con un punto un documento que no sea uno de los suyos.

**La huella** (`list_sha256`) es la de lo que el evaluador mira: la lista, la huella del mensaje de cada
punto, la cuenta de los que decide una regla y el destino (modelo, servicio, servidor, tabla de
precios e instrucción con su huella). Si cambia un punto, un documento, una clase, un mensaje o el
destino entre «ver» y «autorizar», la lista cambió. No incluye el estimado (depende de los precios, ya
presentes en el destino).

**El estimado** es el del mensaje real de cada punto (`verifier._message`, sin pasar por la puerta) con
`ledger.estimate_sizes` en modo `directo`, un `Size` por punto y el sistema (la instrucción) con caché
por oferta (conservador: paga la escritura de la caché en cada oferta). Se compara con el tope por
procedimiento y con el del mes, junto con lo ya gastado.
"""

import hashlib
import json
from collections import Counter
from dataclasses import dataclass, field
from decimal import ROUND_UP, Decimal

from django.conf import settings
from django.core.exceptions import ImproperlyConfigured

from evaluon.ai.external import client, guard, ledger
from evaluon.assessment import citations as citing
from evaluon.assessment import models as am
from evaluon.assessment import verifier
from evaluon.assessment.services import evaluate
from evaluon.offers.models import Document as OfferDocument
from evaluon.offers.services import sheets
from evaluon.second_pass import classify, reading_gate
from evaluon.tenders.services.validation import latest_validated

STAGE = verifier.STAGE
MODE = "directo"

# Motivo propio de esta lista: el documento citado es de un tipo que la regla 1 de la puerta no deja
# salir (p. ej. el informe técnico del área) o no es de la oferta del punto. Falla cerrada.
NOT_PERMITTED = "documento_no_permitido"

# Los motivos que se muestran punto por punto (los decide la puerta de seguridad o la Comisión).
LISTED_REASONS = (
    reading_gate.DECIDED_BY_COMMISSION, reading_gate.ALREADY_READ, reading_gate.COMPLIANCE_DOCUMENT,
    *reading_gate.CLASS_REASONS.values(), reading_gate.DOUBTFUL, reading_gate.UNCLASSIFIED,
    NOT_PERMITTED)
# Los que decide una regla del código y no tienen una cita para releer: solo se cuentan.
RULE_REASONS = (reading_gate.NOT_CONCLUDING, reading_gate.RULE_DECIDED,
                reading_gate.COMMISSION_CRITERION, reading_gate.NO_CITATION,
                reading_gate.EXTERNAL_REQUIREMENT)


# --- El resultado --------------------------------------------------------------------------------


@dataclass
class Listing:
    """La lista armada: lo que ve el evaluador y lo que se guardaría."""

    procedure: object
    entries: list           # lo que entra en la huella: `plan` más la huella del mensaje de cada punto
    list_sha256: str
    plan: dict              # lo que se guarda: `{"etapa": "verificador", "ofertas": [...]}`
    estimate_usd: object    # Decimal, o `None` si algún pedido no tiene precio
    spent_usd: Decimal      # lo gastado en el procedimiento
    cap_usd: object         # tope por procedimiento (Decimal) o `None` si la configuración no sirve
    month_spent_usd: Decimal
    month_cap_usd: object
    model: str
    destination: dict
    points: int = 0         # puntos que salen
    files: int = 0          # documentos que salen
    offers: list = field(default_factory=list)   # ids de las ofertas con puntos que salen
    not_sent: int = 0       # puntos que no salen y se listan
    by_reason: dict = field(default_factory=dict)  # `{motivo: cuántos}` de los listados
    by_rule: dict = field(default_factory=dict)    # `{motivo: cuántos}` de los que decide una regla
    messages: list = field(default_factory=list)   # por punto que sale: huella, largo y estimado
    misconfigured: bool = False

    @property
    def rule_count(self):
        return sum(self.by_rule.values())

    @property
    def priced(self):
        return self.estimate_usd is not None

    @property
    def exceeds_case_cap(self):
        return (self.priced and self.cap_usd is not None
                and self.estimate_usd + self.spent_usd > self.cap_usd)

    @property
    def exceeds_month_cap(self):
        return (self.priced and self.month_cap_usd is not None
                and self.estimate_usd + self.month_spent_usd > self.month_cap_usd)

    @property
    def exceeds_cap(self):
        """El estimado más lo ya gastado pasa el tope del procedimiento o el del mes."""
        return self.exceeds_case_cap or self.exceeds_month_cap

    @property
    def can_authorize(self):
        """Hay algo que mandar, tiene precio, la configuración sirve y entra en los topes."""
        return (self.points > 0 and self.files > 0 and self.priced and not self.misconfigured
                and not self.exceeds_cap)

    def entry(self, offer_id):
        return next((e for e in self.plan["ofertas"] if e["oferta"] == offer_id), None)


def round_up(value):
    return Decimal(value).quantize(Decimal("0.0001"), rounding=ROUND_UP)


def destination():
    """Lo que el evaluador autoriza además de los puntos: el modelo, el servicio y el servidor de
    destino, la tabla de precios, la instrucción con su huella y los parámetros del pedido. Entra en la
    huella: si cambia entre «ver» y «autorizar», la lista cambió."""
    instruction = verifier.load_instruction()
    return {"modelo": settings.EXTERNAL_MODELS[STAGE], "servicio": client.PROVIDER,
            "servidor": client.HOST, "precios": settings.EXTERNAL_PRICES["version"],
            "instruccion": {"version": instruction.version, "sha256": instruction.sha256},
            "parametros": parameters()}


def parameters():
    """Los parámetros del pedido que se guardan con la autorización (esfuerzo, pensamiento y
    `max_tokens` de la etapa)."""
    return {"effort": settings.EXTERNAL_EFFORT.get(STAGE),
            "thinking": settings.EXTERNAL_THINKING.get(STAGE, "off"),
            "max_tokens": verifier.MAX_TOKENS}


def sha256_of(entries, by_rule, destination):
    """La huella de una lista: JSON canónico de las ofertas, la cuenta de las reglas y el destino."""
    text = json.dumps({"etapa": STAGE, "ofertas": entries, "por_regla": by_rule,
                       "destino": destination},
                      sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


# --- Los candidatos ------------------------------------------------------------------------------


def _origin(run, cache):
    """La evaluación de origen de `run` (la primera que no es una derivada): de ella salen los pasos
    de lectura del punto (`verifier._saved_cells`)."""
    seen = set()
    while run.pk not in seen:
        seen.add(run.pk)
        derived = (run.parameters or {}).get("derivada_de")
        origin_id = derived.get("evaluacion") if isinstance(derived, dict) else None
        if not isinstance(origin_id, int) or isinstance(origin_id, bool):
            break
        if origin_id not in cache:
            cache[origin_id] = am.Run.objects.filter(pk=origin_id).first()
        origin = cache[origin_id]
        if origin is None:
            break
        run = origin
    return run


def _candidates(procedure):
    """`[(oferta, [(resultado, celda)])]`, por número de oferta y de requisito: los «Cumple» vigentes
    de la matriz validada, cada uno con la celda que arma el verificador."""
    version = latest_validated(procedure)
    offers = list(procedure.offers.order_by("number"))
    if version is None or not offers:
        return []
    requirements = sheets.evaluable_requirements(version)
    current = evaluate.current_results(offers, requirements) if requirements else {}
    runs = {}
    out = []
    for offer in offers:
        results = sorted((r for (offer_id, _), r in current.items()
                          if offer_id == offer.pk and r.outcome == am.Outcome.CUMPLE),
                         key=lambda r: (r.requirement.number, r.pk))
        if not results:
            continue
        citations = {r.pk: list(r.citations.select_related("document", "reading").order_by("order"))
                     for r in results}
        by_origin = {}
        for result in results:
            origin = _origin(result.run, runs)
            by_origin.setdefault(origin.pk, (origin, []))[1].append(result)
        cells = {}
        for origin, group in by_origin.values():
            for result, cell in zip(group, verifier._saved_cells(origin, group, citations)):
                cells[result.pk] = cell
        out.append((offer, [(r, cells[r.pk]) for r in results]))
    return out


def _static_reason(offer, cell, cited):
    """Lo que la puerta bloquearía por el tipo o el origen de un documento citado o por ser el
    requisito de una consulta externa, y la decisión previa no mira; `None` si nada."""
    if guard._external_requirement(cell.requirement.pk, offer.pk, bool(cell.external_flagged)):
        return reading_gate.EXTERNAL_REQUIREMENT
    found = {d.pk: d for d in OfferDocument.objects.filter(pk__in=cited)}
    for document_id in cited:
        document = found.get(document_id)
        if (document is None or document.offer_id != offer.pk
                or (document.kind or "") not in guard.OFFER_KINDS_ALLOWED):
            return NOT_PERMITTED
    return None


def _message_text(cell, finder):
    """El mensaje que se armaría para el punto, tal como lo arma el verificador (las piezas juntas, en
    orden), sin pasar por la puerta."""
    return "".join(piece.text for piece in verifier._message(cell, finder))


# --- Armar la lista ------------------------------------------------------------------------------


def _estimates(sizes):
    """`(estimado de cada punto, configuración inválida)`, en el orden de `sizes`; `None` en el lugar
    de un pedido sin precio (todos, si la configuración de precios no sirve)."""
    try:
        return ledger.estimate_sizes(sizes, MODE), False
    except ImproperlyConfigured:
        return [None] * len(sizes), True


def _per_offer(estimates, owners, offers):
    """`(total, {oferta: estimado})`; `total` es `None` si algún pedido no tiene precio."""
    per_offer = {offer_id: Decimal(0) for offer_id in offers}
    if any(value is None for value in estimates):
        return None, per_offer
    for owner, value in zip(owners, estimates):
        per_offer[owner] += Decimal(value)
    per_offer = {key: round_up(value) for key, value in per_offer.items()}
    return sum(per_offer.values(), Decimal(0)), per_offer


def _caps(procedure):
    """`(gastado, tope, gastado en el mes, tope del mes, configuración inválida)`."""
    spent, month_spent = ledger.spent_case(procedure.pk), ledger.spent_month()
    try:
        return spent, ledger.case_cap(), month_spent, ledger.month_cap(), False
    except ImproperlyConfigured:
        return spent, None, month_spent, None, True


def build(procedure):
    """La lista de lo que saldría (ver el módulo). Solo lee."""
    instruction = verifier.load_instruction()
    dest = destination()
    model = settings.EXTERNAL_MODELS[STAGE]
    finder = citing.PageFinder()
    entries, plan_offers, sizes, owners, messages = [], [], [], [], []
    by_reason, by_rule = Counter(), Counter()
    for offer, pairs in _candidates(procedure):
        reserved = verifier.reserved_documents(offer)
        sent, not_sent, blocked_documents = [], [], {}
        for result, cell in pairs:
            verdict = reading_gate.decide(cell, result=result, reserved=reserved)
            reason, document_id = verdict.reason, verdict.document_id
            cited = list(verifier.cited_documents(cell.combined))
            if reason is None:
                reason = _static_reason(offer, cell, cited)
            if reason is None:
                sent.append((result, cell, cited))
            elif reason in RULE_REASONS:
                by_rule[reason] += 1
            else:
                by_reason[reason] += 1
                not_sent.append({"requisito": result.requirement_id, "resultado": result.pk,
                                 "motivo": reason, "documentos": cited})
                if document_id is not None:
                    blocked_documents.setdefault(document_id, reason)
                elif reason == reading_gate.COMPLIANCE_DOCUMENT:
                    for found in set(cited) & set(reserved):
                        blocked_documents.setdefault(found, reason)
        if not sent and not not_sent:
            continue
        wanted = {d for _, _, cited in sent for d in cited} | set(blocked_documents)
        documents = OfferDocument.objects.in_bulk(wanted)
        rows = classify.classes_of(sorted(wanted - set(blocked_documents)))
        salen = []
        for number, document_id in enumerate(sorted(d for d in wanted if d not in blocked_documents),
                                             start=1):
            document, row = documents[document_id], rows[document_id]
            salen.append({"documento": document_id, "numero_en_pedido": number,
                          "titulo": document.title, "archivo": document.file_name,
                          "sha256_archivo": document.file_sha256, "clase": row.pk})
        no_salen = [{"documento": document_id, "titulo": documents[document_id].title,
                     "archivo": documents[document_id].file_name, "motivo": motive}
                    for document_id, motive in sorted(blocked_documents.items())
                    if document_id in documents]
        points, offer_messages = [], []
        system_chars = len(instruction.text)
        for result, cell, cited in sent:
            text = _message_text(cell, finder)
            points.append({"requisito": result.requirement_id, "resultado": result.pk,
                           "documentos": cited})
            offer_messages.append({
                "oferta": offer.pk, "requisito": result.requirement_id, "resultado": result.pk,
                "mensaje_sha256": hashlib.sha256(text.encode("utf-8")).hexdigest(),
                "caracteres": len(text)})
            sizes.append(ledger.Size(model=model, group=STAGE, max_tokens=verifier.MAX_TOKENS,
                                     system_chars=system_chars, message_chars=len(text),
                                     system_key=offer.pk, cached=True))
            owners.append(offer.pk)
        messages += offer_messages
        entries.append({"oferta": offer.pk, "numero": offer.number, "salen": salen,
                        "no_salen": no_salen, "quitados": [], "puntos": points,
                        "puntos_no_enviados": not_sent,
                        "mensajes": [{k: m[k] for k in ("requisito", "mensaje_sha256", "caracteres")}
                                     for m in offer_messages]})
        if sent:
            plan_offers.append(offer.pk)
    estimates, misconfigured = _estimates(sizes)
    total, per_offer = _per_offer(estimates, owners, plan_offers)
    spent, cap, month_spent, month_cap, bad_caps = _caps(procedure)
    final = []
    for entry in entries:
        out = {key: value for key, value in entry.items() if key != "mensajes"}
        value = per_offer.get(entry["oferta"], Decimal(0))
        out["estimado_usd"] = str(value) if total is not None else None
        final.append(out)
    with_points = [e for e in final if e["puntos"]]
    for item, estimate in zip(messages, estimates):
        item["estimado_usd"] = None if estimate is None else str(round_up(estimate))
    return Listing(
        procedure=procedure, entries=entries,
        list_sha256=sha256_of(entries, dict(sorted(by_rule.items())), dest),
        plan={"etapa": STAGE, "ofertas": final}, estimate_usd=total, spent_usd=spent, cap_usd=cap,
        month_spent_usd=month_spent, month_cap_usd=month_cap, model=model, destination=dest,
        points=sum(len(e["puntos"]) for e in with_points),
        files=sum(len(e["salen"]) for e in with_points), offers=plan_offers,
        not_sent=sum(by_reason.values()), by_reason=dict(sorted(by_reason.items())),
        by_rule=dict(sorted(by_rule.items())), messages=messages,
        misconfigured=misconfigured or bad_caps)

