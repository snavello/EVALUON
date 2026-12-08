"""La lista de lo que saldría en una segunda lectura externa: la que ve el evaluador y la que se
guarda al autorizar (REQ-215, REQ-216, REQ-217, REQ-220; plan 030, «Qué sale y qué no», capas 1 y 2;
ADR-0100; T-427).

**Qué sale y qué no** (capa 1). Por cada oferta con puntos consultables (`eligibility`), los archivos
vigentes —sin los retirados ni los reemplazados, y sin las copias— se separan en:

- `salen`: los que tienen clase vigente `otro` (`classify.classes_of`, el mismo criterio que la
  puerta) y no son de los que nunca salen;
- `no_salen`, cada uno con su clave de motivo (la pantalla la traduce a una oración):
  `hoja_compliance`, `sugerido_compliance`, `informe_tecnico` (los que `classify.never_leaves` marca
  y los que la puerta ya bloquea; una copia de uno de ellos lleva el mismo motivo), `sin_lectura`,
  `tributario`, `previsional`, `sanciones`, `identidad` (clase excluida), `dudoso` (clase dudosa o
  todavía sin clasificar) y `quitado_por_evaluador`.

**El evaluador solo quita** (capa 2). `removed` son ids de documento; el que no esté en `salen` de la
lista armada por el sistema se ignora (`Listing.ignored`): nunca agrega uno excluido. Un archivo
quitado figura en `quitados` y en `no_salen` con `quitado_por_evaluador`, no en `salen`; si el
evaluador lo vuelve a poner antes de autorizar, simplemente no viene en `removed`.

**La huella** (`list_sha256`) es la de la lista que arma el sistema, antes de lo que quita el
evaluador: ofertas, archivos con su huella y clase, motivos y puntos con su resultado. No incluye el
estimado (depende de los precios, no de lo que sale). Al autorizar se vuelve a armar y se compara.

**Forma de la lista guardada** (la leen la puerta, el servicio y el escáner independiente; no se
cambian nombres ni tipos):

    {"ofertas": [{"oferta": <id>, "numero": <n>,
                  "salen": [{"documento": <id>, "numero_en_pedido": <1..n>, "titulo": "",
                             "archivo": "", "sha256_archivo": "", "clase": <id de la clase>}],
                  "no_salen": [{"documento": <id>, "titulo": "", "archivo": "", "motivo": "<clave>"}],
                  "quitados": [<id>],
                  "puntos": [{"requisito": <id>, "resultado": <id>, "estado": "ne"|"cs"|"fd"|"ei"|"nse"}],
                  "estimado_usd": "0.1234"}]}

Una oferta sin ningún archivo que salga queda con `puntos: []` en la lista que se guarda (no se pide
nada a un modelo externo sin documentos); los puntos que tenía quedan en `puntos_sin_archivos`.

**El estimado** (`estimate_usd`) es el de `ledger.estimate_sizes`, un pedido por punto, en modo
`directo`, con el sistema (instrucción y archivos que salen) con caché por oferta. El pedido real lo
arma T-428; acá se supone un largo de instrucción y de datos del Portal y de subcláusula fijos
(`INSTRUCTION_CHARS`, `MESSAGE_RESERVE_CHARS`), conservadores.
"""

import hashlib
import json
from dataclasses import dataclass, field
from decimal import ROUND_UP, Decimal

from django.conf import settings

from evaluon.ai.external import client, guard, ledger
from evaluon.assessment import documents as assessment_documents
from evaluon.assessment import grounds
from evaluon.audit.models import Channel
from evaluon.offers.models import Document as OfferDocument
from evaluon.offers.models import DocumentKind as OfferDocumentKind
from evaluon.offers.models import Reading
from evaluon.offers.services import document_history
from evaluon.second_pass import classify, eligibility
from evaluon.second_pass.models import ClassReason, DocumentKind

STAGE = "relectura"
MODE = "directo"
MAX_TOKENS = 6000  # lo probado (plan 030, «Configuración»)
# Supuestos del estimado hasta que el pedido real lo mida: la instrucción `relectura-v1` y, en el
# mensaje de cada punto, los datos del Portal y el texto de una subcláusula (REQ-219).
INSTRUCTION_CHARS = 2200   # `relectura-v2`: 2.132 caracteres, más el rótulo de los documentos
MESSAGE_RESERVE_CHARS = 2000   # rótulos y datos del Portal (unos 350) más una subcláusula típica

# Claves de motivo de «no sale».
HOJA_COMPLIANCE = "hoja_compliance"
SUGERIDO_COMPLIANCE = "sugerido_compliance"
INFORME_TECNICO = "informe_tecnico"
SIN_LECTURA = "sin_lectura"
DUDOSO = "dudoso"
QUITADO = "quitado_por_evaluador"
COPIA = "copia"
REASONS = (HOJA_COMPLIANCE, SUGERIDO_COMPLIANCE, INFORME_TECNICO, *classify.EXCLUDED, DUDOSO,
           SIN_LECTURA, COPIA, QUITADO)


# --- El resultado --------------------------------------------------------------------------------


@dataclass
class Listing:
    """La lista armada: lo que ve el evaluador (`entries`, antes de quitar) y lo que se guardaría
    (`plan`, con lo quitado)."""

    procedure: object
    entries: list           # la lista del sistema: por oferta, `salen`, `no_salen` y `puntos`
    list_sha256: str        # la huella de `entries`
    plan: dict              # lo que se guarda: `{"ofertas": [...]}`, con `quitados` y el estimado
    removed: list           # los ids quitados que el sistema reconoce (de `salen`)
    ignored: list           # los ids pedidos que no estaban en `salen`: se ignoraron
    estimate_usd: object    # Decimal, o `None` si algún modelo no tiene precio
    spent_usd: Decimal
    cap_usd: Decimal
    model: str
    counts: dict = field(default_factory=dict)  # la cuenta de la pantalla (`eligibility.counts`)
    points: int = 0
    files: int = 0
    offers: list = field(default_factory=list)  # las ofertas (con puntos) de la lista

    @property
    def priced(self):
        return self.estimate_usd is not None

    @property
    def exceeds_cap(self):
        """Si el estimado más lo ya gastado pasa el tope del procedimiento."""
        return self.priced and self.estimate_usd + self.spent_usd > self.cap_usd

    @property
    def can_authorize(self):
        """Hay algo que mandar, tiene precio y entra en el tope."""
        return self.points > 0 and self.files > 0 and self.priced and not self.exceeds_cap

    def entry(self, offer_id):
        return next((e for e in self.plan["ofertas"] if e["oferta"] == offer_id), None)


def destination():
    """Lo que el evaluador autoriza además de los archivos: el modelo, el servicio de destino y la
    versión de la tabla de precios. Entra en la huella: si cambia entre «ver» y «autorizar», la
    lista cambió."""
    return {"modelo": settings.EXTERNAL_MODELS[STAGE], "servicio": client.PROVIDER,
            "servidor": client.HOST, "precios": settings.EXTERNAL_PRICES["version"]}


def sha256_of(entries, destination=None):
    """La huella de una lista: JSON canónico de las ofertas y, si se da, del destino."""
    text = json.dumps({"ofertas": entries, "destino": destination} if destination else entries,
                      sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


# --- Los archivos de una oferta ------------------------------------------------------------------


def _static_motive(document, suggested):
    """El motivo de un archivo que nunca sale por su tipo, o `None`."""
    if document.kind == OfferDocumentKind.COMPLIANCE:
        return HOJA_COMPLIANCE
    if document.kind == OfferDocumentKind.INFORME_TECNICO:
        return INFORME_TECNICO
    if document.pk in suggested or classify.never_leaves(document):
        return SUGERIDO_COMPLIANCE
    return None


def _class_motive(row):
    """`None` si la clase vigente deja salir; si no, la clave de motivo."""
    if row is None:
        return DUDOSO
    if row.kind == DocumentKind.OTRO:
        return None
    if row.reason == ClassReason.SIN_LECTURA:
        return SIN_LECTURA
    if row.kind in classify.EXCLUDED:
        return row.kind
    return DUDOSO


def _latest_readings(documents):
    """`{id del documento: su última lectura}`."""
    latest = {}
    for reading in Reading.objects.filter(document__in=documents).order_by("sequence", "pk"):
        latest[reading.document_id] = reading
    return latest


def _files(offer, suggested):
    """`(salen, no_salen)` de la oferta, en el orden de carga. Los archivos de texto idéntico van
    juntos: si alguno no puede salir (cualquier motivo), ninguno sale y todos figuran en `no_salen` con
    el motivo del primero excluido; si todos pueden, sale el primero y las demás copias figuran con el
    motivo `copia`. Ninguna copia se omite en silencio."""
    documents = list(document_history.current_documents(offer))
    readings = _latest_readings(documents)
    rows = classify.classes_of(documents)
    own = {}
    for document in documents:
        reading = readings.get(document.pk)
        own[document.pk] = (_static_motive(document, suggested)
                            or (SIN_LECTURA if reading is None else _class_motive(rows[document.pk])))
    group_motive, groups = {}, {}
    for document in documents:
        reading = readings.get(document.pk)
        if reading is None:
            continue
        key = reading.canonical_sha256
        groups.setdefault(key, []).append(document.pk)
        if own[document.pk] and key not in group_motive:
            group_motive[key] = own[document.pk]
    first_of = {key: members[0] for key, members in groups.items()}
    salen, no_salen = [], []
    for document in documents:
        reading = readings.get(document.pk)
        key = reading.canonical_sha256 if reading is not None else None
        motive = group_motive.get(key) if key else own[document.pk]
        if motive is None and first_of[key] != document.pk:
            motive = COPIA
        if motive:
            no_salen.append({"documento": document.pk, "titulo": document.title,
                             "archivo": document.file_name, "motivo": motive})
            continue
        row = rows[document.pk]
        salen.append({"documento": document.pk, "numero_en_pedido": len(salen) + 1,
                      "titulo": document.title, "archivo": document.file_name,
                      "sha256_archivo": document.file_sha256, "clase": row.pk})
    return salen, no_salen


def _points(points):
    return [{"requisito": p.requirement.pk, "resultado": p.result.pk, "estado": p.estado}
            for p in points]


def system_entries(user, procedure, *, page=None, channel=Channel.SCREEN):
    """La lista que arma el sistema: una entrada por oferta con puntos consultables, por número de
    oferta, sin lo que el evaluador quita. Devuelve `(entradas, ofertas, puntos)`; `puntos` es
    `{id de oferta: [Point]}`."""
    found, left_out = eligibility.split(user, procedure, page=page, channel=channel)
    grouped = eligibility.by_offer(found)
    suggested = guard.suggested_compliance(procedure.pk)
    entries = []
    for offer, points in grouped.items():
        salen, no_salen = _files(offer, suggested)
        entries.append({"oferta": offer.pk, "numero": offer.number, "salen": salen,
                        "no_salen": no_salen, "quitados": [], "puntos": _points(points)})
    return (entries, list(grouped), {offer.pk: points for offer, points in grouped.items()},
            (found, left_out))


# --- Lo que quita el evaluador -------------------------------------------------------------------


def _int(value):
    return value if isinstance(value, int) and not isinstance(value, bool) else None


def apply_removed(entries, removed):
    """`(entradas finales, quitados reconocidos, ignorados)`. Solo se quita lo que está en `salen` de
    la lista del sistema; todo otro id se ignora. No modifica `entries`."""
    valid = {item["documento"] for e in entries for item in e["salen"]}
    ids = [value for value in removed if _int(value) is not None]
    wanted = set(ids) & valid
    ignored = sorted(set(ids) - valid) + [str(value) for value in removed if _int(value) is None]
    final, taken = [], []
    for entry in entries:
        out_ids = {item["documento"] for item in entry["salen"]} & wanted
        salen = [dict(item) for item in entry["salen"] if item["documento"] not in out_ids]
        for number, item in enumerate(salen, start=1):
            item["numero_en_pedido"] = number
        quitados = sorted(out_ids)
        taken += quitados
        no_salen = [dict(item) for item in entry["no_salen"]]
        no_salen += [{"documento": item["documento"], "titulo": item["titulo"],
                      "archivo": item["archivo"], "motivo": QUITADO}
                     for item in entry["salen"] if item["documento"] in out_ids]
        out = {**entry, "salen": salen, "no_salen": no_salen, "quitados": quitados,
               "puntos": [dict(p) for p in entry["puntos"]]}
        if not salen:
            out["puntos_sin_archivos"], out["puntos"] = out["puntos"], []
        final.append(out)
    return final, sorted(taken), ignored


# --- El estimado ---------------------------------------------------------------------------------


def round_up(value):
    return Decimal(value).quantize(Decimal("0.0001"), rounding=ROUND_UP)


def _sizes(final, points_by_offer):
    """Un `Size` por punto de cada oferta con archivos que salen, en el orden de las ofertas, y a
    qué oferta pertenece cada uno."""
    model = settings.EXTERNAL_MODELS[STAGE]
    sizes, owners, document_chars, requirement_chars = [], [], {}, {}
    wanted = {item["documento"] for entry in final for item in entry["salen"]}
    documents = OfferDocument.objects.in_bulk(wanted)
    for entry in final:
        if not entry["salen"]:
            continue
        system_chars = INSTRUCTION_CHARS
        for item in entry["salen"]:
            pk = item["documento"]
            if pk not in document_chars:
                text = assessment_documents.read_document(documents[pk], len)
                document_chars[pk] = len(text.render()) + 16
            system_chars += document_chars[pk]
        for point in points_by_offer[entry["oferta"]]:
            key = point.requirement.pk
            if key not in requirement_chars:
                requirement_chars[key] = len(grounds.requirement_text(point.requirement).render())
            sizes.append(ledger.Size(
                model=model, group=STAGE, max_tokens=MAX_TOKENS, system_chars=system_chars,
                message_chars=requirement_chars[key] + MESSAGE_RESERVE_CHARS,
                system_key=entry["oferta"], cached=True))
            owners.append(entry["oferta"])
    return sizes, owners


def _estimate(final, points_by_offer):
    """`(total, {id de oferta: estimado})`; `total` es `None` si algún pedido no tiene precio."""
    sizes, owners = _sizes(final, points_by_offer)
    estimates = ledger.estimate_sizes(sizes, MODE)
    per_offer = {entry["oferta"]: Decimal(0) for entry in final}
    if any(value is None for value in estimates):
        return None, per_offer
    for owner, value in zip(owners, estimates):
        per_offer[owner] += Decimal(value)
    per_offer = {key: round_up(value) for key, value in per_offer.items()}
    return sum(per_offer.values(), Decimal(0)), per_offer


# --- Armar la lista ------------------------------------------------------------------------------


def build(user, procedure, removed=(), *, page=None, channel=Channel.SCREEN):
    """La lista de lo que saldría (ver el módulo). `removed`: ids de documento que el evaluador quitó;
    solo se quita, el id que el sistema no ponga en `salen` se ignora."""
    entries, offers, points_by_offer, (found, left_out) = system_entries(
        user, procedure, page=page, channel=channel)
    final, taken, ignored = apply_removed(entries, list(removed))
    total, per_offer = _estimate(final, points_by_offer)
    for entry in final:
        value = per_offer.get(entry["oferta"], Decimal(0))
        entry["estimado_usd"] = str(value) if total is not None else None
    without_files = [e["oferta"] for e in entries if not e["salen"]]
    return Listing(
        procedure=procedure, entries=entries, list_sha256=sha256_of(entries, destination()),
        counts=eligibility.counts(found, left_out, without_files),
        plan={"ofertas": final}, removed=taken, ignored=ignored, estimate_usd=total,
        spent_usd=ledger.spent_case(procedure.pk), cap_usd=ledger.case_cap(),
        model=settings.EXTERNAL_MODELS[STAGE],
        points=sum(len(e["puntos"]) for e in final), files=sum(len(e["salen"]) for e in final),
        offers=offers)
