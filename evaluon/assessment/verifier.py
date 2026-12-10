"""Verificador externo de citas (T-299; REQ-121, REQ-122, REQ-124; plan 016, «Paso 4 · Verificador
externo de citas»; ADR-0065 a ADR-0068; constitución 1.6, P3, P4, P6 y P9).

Un paso posterior al contraste local y a las reglas, y anterior a la pregunta a la Comisión
(`combine.compose_question`) y al guardado de cada par: un modelo externo revisa si la cita de una
celda «cumple» o «no cumple» sostiene la conclusión. **Solo puede restar** (REQ-124): una celda que
no corrobora pasa a «no determinado» `sin_corroborar`; nunca un «no determinado» pasa a «cumple»,
nunca se agrega una cita ni un texto.

**A qué celdas** (`skip_reason`): a las «cumple» o «no cumple» que se apoyan en una oración citada
de la oferta o en un dato citado del Portal: las que decidieron el modelo y el contraste (sin regla
o con la cita del Portal agregada) y las de `portal_cumple` y `portal_no_cumple`. No van las que
decide el código con documentos nombrados (ausencia, criterio del IVA, presentación física, forma de
garantía, opción, informe técnico), las que no concluyen, los requisitos externos (P9, por el
catálogo o por la marca del modelo) ni las celdas con un documento `compliance` (o con la sugerencia)
en su grupo de lectura o en su cita. La puerta (`guard.build`) bloquea igual todo eso: esto evita
mandar lo que se sabe que no sale.

**Qué se manda** (lo mismo que ve el contraste local, y menos): el requisito con su punto completo y
la oración marcada (`guard.requirement`), la conclusión (`guard.instruction`), cada oración citada
de la oferta con su documento, su página y el contexto de la misma página (`guard.offer_document`,
`citations.context_of`) y los datos del Portal citados (`guard.portal`). No va el razonamiento ni la
explicación del modelo local, ni respuestas de la Comisión, ni otras partes de la oferta. Cada pieza
entra con su origen (O-290-3) y cada pedido lleva su celda (`guard.Cell`).

**Qué se le pide**: `verificador-v3` (`EXTERNAL_PROMPT_VERSIONS["verificador"]`), un objeto JSON con
`razonamiento`, `sostiene` (`si`, `no`, `parcial`) y `falta`; esfuerzo y pensamiento de la etapa
(`EXTERNAL_EFFORT`, `EXTERNAL_THINKING`: `low` y `between_tools`). Un pedido por celda, en modo directo
(T-481: esta etapa ya no sale en lotes): `verify_many` manda cada oferta con `ledger.send`, una tras otra
y un pedido tras otro, reclamando cada punto antes de la llamada.

**Qué hace con la respuesta** (`decide`): `si`, la celda queda; `no` o `parcial`, «no determinado»
`sin_corroborar` con las mismas citas; la pregunta la arma siempre el código
(`combine.compose_question`: requisito, conclusión y texto de la oferta, una sola vez) y cierra con
lo que el verificador dijo que falta (`falta`) o, si no sirve, con su razonamiento (T-302, D-301-3 y
D-301-4); el verificador ya no escribe la pregunta. Una respuesta
inválida, un pedido vencido o con error, un bloqueo de la puerta o del tope dejan la celda como
estaba, con la anomalía `verificador_sin_respuesta`.

**Registro** (P6): `facts["verificador"]` en cada celda mandada (`antes`, `despues`, `respuesta`,
`razonamiento`, `falta`, `falta_usada`, `hecho`), el hecho `external_request` de cada pedido y la clave `externo`
de la corrida (`Verification.record`, con la entrada propia `verificador`, como la matriz de T-291).

**Quién la manda (T-481; spec 033, ADR-0107, ADR-0108).** Esta etapa es la segunda lectura externa de
los «Cumple»: sale **solo** con la autorización de un evaluador, **solo** en modo directo (un pedido
por punto, cobrado una vez por punto) y **solo** sobre una evaluación ya guardada. Antes de armar cada
pedido corre la decisión previa (`second_pass.reading_gate`: clase del documento citado, decisión de
la Comisión, segunda lectura previa, autorización); lo que no puede salir no se arma y queda en
`Verification.checked` con su motivo cerrado. La puerta (`guard.build`, regla 5) repite todo y es la
garantía.

- Dentro de una evaluación completa (`services/evaluate.py`, `verify` sin autorización) la decisión
  previa corre entera y todo lo demás queda `sin_autorizacion`: no se arma ningún pedido ni lote.
- Sobre una evaluación guardada: `second_reading` (o sus tres pasos: `authorized_jobs`, `verify_many`
  con `authorization=` y `save_second_reading`). El guardado es una evaluación **derivada parcial** por
  oferta con solo los puntos enviados y respondidos, todo o nada en una transacción (REQ-243, REQ-244).
  Un punto con una decisión de la Comisión no se envía y, si aparece una entre el envío y el guardado,
  ese punto no se aplica (`cambio_mientras_tanto`). Un reintento lee las respuestas ya registradas.
"""

import json
import time
from dataclasses import dataclass, field, replace
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace

from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
from django.db import transaction
from django.db.models import Max
from django.utils import timezone

from evaluon.ai.external import client, guard, ledger
from evaluon.assessment import citations as citing
from evaluon.assessment import combine, externals, grounds, not_applicable, portal_facts, presentation
from evaluon.assessment import models as am
from evaluon.assessment.prompting import prompt_hash
from evaluon.audit import services as audit
from evaluon.audit.models import AuditEvent, Channel, EventType, Outcome
from evaluon.offers.models import Document as OfferDocument
from evaluon.offers.models import Offer

STAGE = "verificador"
RUN_KIND = "evaluacion"
# T-481: lo que se manda con una autorización es una «segunda lectura» y se cuenta por autorización.
SECOND_READING_KIND = "segunda_lectura"
DIRECT = "directo"
INSTRUCTION_NAME = "verificador"
PROMPTS_DIR = Path(__file__).resolve().parent / "prompts"

# Salida: razonamiento (hasta 400 caracteres), el veredicto y qué falta. El tope deja lugar al
# pensamiento previo de `between_tools`; una salida cortada no es JSON y deja la celda como estaba.
MAX_TOKENS = 1500
CACHE_TTL = "1h"
REASONING_MAX_CHARS = 400
MISSING_MAX_CHARS = 300
ANSWERS = ("si", "no", "parcial")

# El esquema que se manda con el pedido (`output_config.format`): sin largos (los valida el código).
OUTPUT_SCHEMA = {
    "type": "object",
    "properties": {"razonamiento": {"type": "string"},
                   "sostiene": {"type": "string", "enum": list(ANSWERS)},
                   "falta": {"type": "string"}},
    "required": ["razonamiento", "sostiene", "falta"],
    "additionalProperties": False,
}

ANOMALY = "verificador_sin_respuesta"
# Una decisión de la Comisión o una evaluación nueva apareció entre el envío y el guardado: el punto no
# se aplica (REQ-243).
CHANGED_MEANWHILE = "cambio_mientras_tanto"

# Las reglas cuya conclusión se apoya en una cita de la oferta o del Portal (además de la celda sin
# regla, que decidieron el modelo y el contraste).
CITED_RULES = (portal_facts.RULE_CUMPLE, portal_facts.RULE_NO_CUMPLE, portal_facts.RULE_BOTH,
               presentation.RULE_PORTAL_ELECTRONIC)

# Por qué una celda no se manda.
SKIP_OUTCOME = "no_concluye"
SKIP_RULE = "decidida_por_regla"
SKIP_CRITERION = "criterio_de_la_comision"
SKIP_NO_CITATION = "sin_cita"
SKIP_EXTERNAL = "requisito_externo"
SKIP_COMPLIANCE = "documento_compliance"

CONCLUSIONS = {combine.OUT_CUMPLE: "cumple", combine.OUT_NO_CUMPLE: "no cumple"}


def enabled():
    """Si el verificador corre: el uso externo encendido y la etapa en `externo`."""
    return bool(settings.EXTERNAL_ENABLED) and settings.EXTERNAL_STAGES.get(STAGE) == "externo"


# --- Instrucción -------------------------------------------------------------------------------


@dataclass(frozen=True)
class Instruction:
    version: str
    text: str
    sha256: str


def load_instruction():
    """La instrucción de `EXTERNAL_PROMPT_VERSIONS["verificador"]`, con los fines de línea en LF."""
    version = settings.EXTERNAL_PROMPT_VERSIONS[STAGE]
    text = (PROMPTS_DIR / f"{version}.md").read_text(encoding="utf-8").replace("\r\n", "\n")
    return Instruction(version, text, prompt_hash(text))


# --- Celdas ------------------------------------------------------------------------------------


@dataclass
class Cell:
    """Una celda de la evaluación de una oferta, tal como queda después del contraste y de las
    reglas: el requisito, su texto (`grounds.RequirementText`), el resultado (`combine.Combined`),
    si el modelo local lo marcó externo y los documentos de su grupo de lectura."""

    requirement: object
    text: object
    combined: object
    external_flagged: bool = False
    group_documents: tuple = ()


@dataclass
class Checked:
    """Lo que pasó con una celda: el resultado después del verificador (`combined`), por qué no se
    mandó (`skipped`) o la respuesta (`answer`: `si`, `no`, `parcial`, o `None` si no hubo una
    válida), el razonamiento, lo que dijo que falta, si esa frase entró en la pregunta, el hecho del
    registro y la anomalía, si la hubo."""

    cell: Cell
    combined: object
    skipped: str | None = None
    custom_id: str | None = None
    answer: str | None = None
    reasoning: str = ""
    missing: str = ""
    missing_used: bool = False
    event_id: int | None = None
    anomaly: dict | None = None
    result: object = None  # el resultado guardado del que sale la celda (`assessment.Result`), si lo hay

    @property
    def sent(self):
        return self.skipped is None

    @property
    def changed(self):
        return self.combined.outcome != self.cell.combined.outcome


def reserved_documents(offer):
    """Los documentos de la oferta que nunca salen: los `compliance` y los que tienen la sugerencia
    `compliance` en alguna lectura (la misma definición que la puerta, H-290-3)."""
    sheets = set(OfferDocument.objects.filter(offer=offer, kind=guard.COMPLIANCE)
                 .values_list("pk", flat=True))
    return sheets | guard.suggested_compliance(offer.procedure_id)


def _document_id(value):
    return getattr(value, "pk", value)


def cited_documents(combined):
    return tuple(dict.fromkeys(_document_id(c.document) for c in combined.citations))


def skip_reason(cell, reserved=frozenset()):
    """Por qué la celda no va al verificador (uno de los `SKIP_*`), o `None` si va."""
    combined = cell.combined
    facts = combined.facts or {}
    if combined.outcome not in CONCLUSIONS:
        return SKIP_OUTCOME
    rule = facts.get("regla")
    if (rule and rule not in CITED_RULES) or not_applicable.is_not_applicable(combined):
        return SKIP_RULE
    if facts.get("criterios"):
        return SKIP_CRITERION
    if not (combined.citations or combined.portal):
        return SKIP_NO_CITATION
    context = getattr(cell.text, "context", None) or getattr(cell.text, "text", "")
    if cell.external_flagged or externals.match(context):
        return SKIP_EXTERNAL
    documents = {_document_id(d) for d in (*cell.group_documents, *cited_documents(combined))}
    if documents & set(reserved):
        return SKIP_COMPLIANCE
    return None


def custom_id_of(offer, requirement):
    return f"verificador-o{offer.pk}-r{requirement.pk}"


def _message(cell, finder):
    """Las piezas del pedido de una celda, cada una con su origen (O-290-3)."""
    combined = cell.combined
    pieces = [guard.requirement(cell.requirement, cell.text.render()),
              guard.instruction(f"\n\nConclusión propuesta: {CONCLUSIONS[combined.outcome]}")]
    if combined.citations:
        pieces.append(guard.instruction(
            "\n\nTexto citado de la oferta (la oración completa y su contexto):"))
        for found in combined.citations:
            pieces.append(guard.offer_document(
                found.document,
                f"\n- {found.document.title}, página {found.page}: «{found.text}»"))
            before, after = ("", "")
            if getattr(found, "reading", None) is not None:
                before, after = citing.context_of(found, finder)
            context = " ".join(part for part in (
                f"antes: «{before}»" if before else "", f"después: «{after}»" if after else "")
                if part)
            if context:
                pieces.append(guard.instruction("\n  Contexto en la misma página (no es la cita): "))
                pieces.append(guard.offer_document(found.document, context))
    if combined.portal:
        pieces.append(guard.instruction("\n\nDatos del Portal citados (fuente oficial):"))
        for datum in combined.portal:
            pieces.append(guard.portal(f"\n- {datum['text']}", ref=datum.get("item")))
    pieces.append(guard.instruction(
        "\n\nDevolvé el objeto JSON pedido: primero el razonamiento, después si el texto citado "
        "sostiene la conclusión y, si no la sostiene, qué falta."))
    return pieces


# --- Respuesta ---------------------------------------------------------------------------------


class InvalidAnswer(ValueError):
    """La respuesta no es el objeto JSON pedido."""


def parse(text):
    """`(sostiene, razonamiento, falta)` de la respuesta del verificador. Lanza `InvalidAnswer` si
    no tiene la forma pedida. El razonamiento se recorta a 400 caracteres y lo que falta a 300,
    contado el «…» del recorte (O-299-4; la respuesta completa queda en el hecho del registro)."""
    try:
        data = json.loads(text)
    except (TypeError, ValueError) as error:
        raise InvalidAnswer("la respuesta no es JSON") from error
    if (not isinstance(data, dict) or not set(data) <= set(OUTPUT_SCHEMA["properties"])
            or data.get("sostiene") not in ANSWERS
            or not all(isinstance(data.get(k, ""), str) for k in ("razonamiento", "falta"))):
        raise InvalidAnswer("la respuesta no tiene los campos pedidos")
    reasoning = combine.clip(data.get("razonamiento", ""), REASONING_MAX_CHARS)
    if len(reasoning) > REASONING_MAX_CHARS:
        reasoning = combine.clip(reasoning, REASONING_MAX_CHARS - 1)
    missing = combine.clip(data.get("falta", ""), MISSING_MAX_CHARS)
    if len(missing) > MISSING_MAX_CHARS:
        missing = combine.clip(missing, MISSING_MAX_CHARS - 1)
    return data["sostiene"], reasoning, missing


MISSING_LABEL = "Lo que no consta en el texto citado"
REASONED_LABEL = "Lo que observó el verificador"


def missing_closing(missing, outcome, *, label=MISSING_LABEL):
    """La línea de cierre de la pregunta a la Comisión cuando el verificador no corroboró la
    conclusión `outcome`: dice qué no consta en el texto citado, con lo que dio el verificador,
    completo (T-302, D-301-3 y D-301-4). El requisito, la conclusión y el texto de la oferta los
    pone `combine.compose_question` en las líneas de arriba: acá no se repiten. `""` si no hay nada
    que decir o si, dicho así, se dirigiría al oferente (`combine.asks_the_offeror`): entonces la
    pregunta sigue con otra fuente (ver `decide`)."""
    missing = " ".join((missing or "").split()).rstrip(" .")
    if not missing or outcome not in CONCLUSIONS:
        return ""
    closing = (f"¿La Comisión confirma, corrige o rechaza la conclusión «{CONCLUSIONS[outcome]}»? "
               f"{label}: {missing}.")
    return "" if combine.asks_the_offeror(closing) else closing


def decide(cell, answer, *, reasoning="", missing="", event_id=None, anomaly=None,
           version=""):
    """El resultado de la celda después del verificador y su registro `facts["verificador"]`.
    `si` (o sin respuesta válida): la celda queda. `no` o `parcial`: «no determinado»
    `sin_corroborar`, con las mismas citas y la pregunta. Nunca cambia otra cosa que una
    conclusión: un «no determinado» queda como está.

    La pregunta la arma siempre el código (`combine.compose_question`: requisito, conclusión y
    texto de la oferta, una sola vez); acá se fija su cierre, que dice qué falta: lo que dijo el
    verificador (`missing`) y, si no sirve (vacío o dirigido al oferente), su razonamiento
    completo (D-301-3); sin ninguno de los dos queda la pregunta que la celda ya traía. Devuelve
    también si el cierre es el `missing` del verificador."""
    combined = cell.combined
    used = False
    after = combined
    if answer in ("no", "parcial") and combined.outcome in CONCLUSIONS:
        ask = missing_closing(missing, combined.outcome)
        used = bool(ask)
        ask = (ask or missing_closing(reasoning, combined.outcome, label=REASONED_LABEL)
               or combined.question)
        note = f"El verificador externo no corroboró la conclusión ({answer})"
        note = f"{note}: {reasoning}" if reasoning else f"{note}."
        after = replace(
            combined, outcome=combine.OUT_NO_DETERMINADO, doubt=combine.UNCORROBORATED,
            explanation=f"{combined.explanation} {note}".strip(),
            question=ask, ask=True, proposed=combined.outcome)
    record = {"antes": {"resultado": combined.outcome, "motivo": combined.doubt},
              "despues": {"resultado": after.outcome, "motivo": after.doubt},
              "respuesta": answer, "razonamiento": reasoning, "falta": missing,
              "falta_usada": used, "hecho": event_id, "instruccion": version}
    if anomaly:
        record["anomalia"] = anomaly
    return replace(after, facts={**(after.facts or {}), "verificador": record}), used


# --- Verificación de las celdas de una oferta -------------------------------------------------


@dataclass
class Verification:
    """Lo que hizo el verificador con las celdas de una oferta: una `Checked` por celda, en el
    orden recibido, el envío del libro (`sent`, o `None` si no salió ningún pedido) y las anomalías
    de la etapa (las del libro: bloqueo por tope, etapa frenada, proveedor no disponible)."""

    checked: list
    instruction: Instruction
    mode: str
    model: str
    measurement: str | None
    run_id: object
    sent: object = None
    anomalies: list = field(default_factory=list)
    blocked: int = 0
    seconds: float = 0.0
    run_kind: str = RUN_KIND
    # T-481: las respuestas que un reintento leyó del registro en vez de volver a pagarlas.
    recorded: dict = field(default_factory=dict)
    recorded_cost: Decimal = Decimal(0)

    @property
    def ran(self):
        """Si alguna respuesta volvió: la etapa corrió fuera del equipo."""
        return any(item.answer is not None for item in self.checked)

    def record(self):
        """La clave `externo` de la corrida (plan 016, «Modelo de datos»; contrato de T-300):
        `models` (etapas, proveedor y modelo), `parameters` (modo y parámetros), `prompt_versions`
        (versión y huella) y `counts` (pedidos, gasto y lo que pasó con las celdas), con la
        entrada propia `verificador`."""
        stages = {name: "local" for name in settings.EXTERNAL_STAGE_NAMES}
        stages[STAGE] = "externo" if self.ran else "local"
        own = {"proveedor": client.PROVIDER, "modelo": self.model}
        summary = self.sent.summary() if self.sent is not None else None
        read = len(self.recorded)
        skipped, answers = {}, {name: 0 for name in ANSWERS}
        for item in self.checked:
            if item.skipped:
                skipped[item.skipped] = skipped.get(item.skipped, 0) + 1
            elif item.answer:
                answers[item.answer] += 1
        sent = [item for item in self.checked if item.sent]
        return {
            "models": {"habilitado": True, "etapas": stages, **own, STAGE: dict(own)},
            "parameters": {"modo": self.mode, STAGE: {
                "modo": self.mode, "effort": settings.EXTERNAL_EFFORT.get(STAGE),
                "thinking": settings.EXTERNAL_THINKING.get(STAGE), "max_tokens": MAX_TOKENS,
                "cache_system_ttl": CACHE_TTL, "medicion": self.measurement,
                "corrida_registro": {"tipo": self.run_kind, "numero": self.run_id},
                "lote_id": getattr(self.sent, "batch_id", None),
                "segundos": round(self.seconds, 3)}},
            "prompt_versions": {STAGE: self.instruction.version,
                                "huellas": {STAGE: self.instruction.sha256}},
            "counts": {STAGE: {
                "pedidos": (summary["pedidos"] if summary else 0) + read,
                "gasto_usd": round((summary["gasto_usd"] if summary else 0.0)
                                   + float(self.recorded_cost), 8),
                "del_registro": read,
                "frenada": bool(summary and summary["frenada"]),
                "volvio_a_local": not self.ran,
                "celdas": len(self.checked), "enviadas": len(sent),
                "bloqueadas_puerta": self.blocked, "no_enviadas": dict(sorted(skipped.items())),
                "sostiene": answers,
                "sin_respuesta": sum(1 for item in sent if item.answer is None),
                "a_no_determinado": sum(1 for item in self.checked if item.changed),
                "faltas_del_verificador": sum(1 for item in self.checked
                                              if item.missing_used)}},
        }


def _stage_anomalies(sent):
    return [{"type": entry.get("anomalia", ledger.ANOMALY_UNAVAILABLE), "etapa": STAGE,
             **{k: v for k, v in entry.items() if k not in ("anomalia", "etapa")}}
            for entry in sent.anomalies]


@dataclass
class Job:
    """Las celdas de una oferta que se verifican: la oferta, la identificación de la corrida en el
    registro (`run_id`) y el `PageFinder` de su evaluación, si lo hay."""

    cells: list
    offer: object
    run_id: object
    finder: object = None
    # T-481: sobre una evaluación guardada, el resultado guardado de cada celda (en el mismo orden);
    # de ahí salen la decisión de la Comisión y la marca de una segunda lectura previa.
    results: list | None = None


def verify(cells, *, offer, run_id, finder=None, measurement=None, mode=None, user=None,
           channel=None, clock=time.monotonic, authorization=None, results=None):
    """Verifica las celdas de la oferta `offer` (una lista de `Cell`) con el modelo externo: corre la
    decisión previa de cada una, arma cada pedido admitido con la puerta, los manda y aplica cada
    respuesta (`decide`). Devuelve una `Verification`. Nunca lanza por una falla del proveedor, un
    bloqueo o el tope: la celda queda como estaba con la anomalía `verificador_sin_respuesta`.

    **Sin `authorization` no sale nada** (T-481, REQ-245): todas las celdas que pasan la decisión previa
    quedan `sin_autorizacion`. Es lo que pasa dentro de una evaluación completa, que no tiene
    autorización posible para resultados que todavía no existen. Es `verify_many` con una sola oferta."""
    return verify_many([Job(cells, offer, run_id, finder, results)], measurement=measurement,
                       mode=mode, user=user, channel=channel, clock=clock,
                       authorization=authorization)[0]


def _authorization_row(value):
    """La autorización como fila de la base (objeto o id), o `None` si no hay."""
    from evaluon.second_pass.models import Authorization

    if value is None:
        return None
    pk = getattr(value, "pk", value)
    return Authorization.objects.get(pk=pk)


def _recorded_text(detail):
    """El texto de la respuesta de un hecho `external_request` ya registrado."""
    body = detail.get("respuesta") or {}
    content = body.get("content") if isinstance(body, dict) else None
    if not isinstance(content, list):
        return ""
    return "".join(block.get("text", "") for block in content
                   if isinstance(block, dict) and block.get("type") == "text"
                   and isinstance(block.get("text"), str))


def _requests_of(authorization, offer, requirement):
    return AuditEvent.objects.filter(
        event_type=EventType.EXTERNAL_REQUEST, detail__autorizacion=authorization.pk,
        detail__oferta=offer.pk, detail__requisito=requirement.pk)


def _recorded_answer(authorization, offer, requirement, custom_id):
    """La respuesta `ok` que esta autorización ya tiene para el punto, o `None` (reintento: lo ya
    respondido se lee del registro y no se vuelve a pagar)."""
    event = (_requests_of(authorization, offer, requirement)
             .filter(detail__resultado=ledger.OK).order_by("pk").first())
    if event is None:
        return None
    return (ledger.Answer(custom_id, ledger.OK, text=_recorded_text(event.detail),
                          event_id=event.pk), Decimal(str(event.detail.get("costo_usd") or 0)))


EVALUACION_NUEVA = "evaluacion_nueva"
SIN_RESULTADO_GUARDADO = "sin_resultado_guardado"


def _listed_results(authorization, offer):
    """`{requisito: resultado}` que la lista guardada de la autorización dice para la oferta: el resultado
    que el evaluador vio al autorizar (`plan.ofertas[].puntos[].resultado`). Un punto repetido con
    resultados distintos no cuenta (queda sin entrada: ninguno coincide con certeza). Lista mal formada:
    vacío."""
    plan = authorization.plan if isinstance(authorization.plan, dict) else {}
    entries = plan.get("ofertas")
    found, doubtful = {}, set()
    for entry in entries if isinstance(entries, list) else []:
        if not isinstance(entry, dict) or entry.get("oferta") != offer.pk:
            continue
        points = entry.get("puntos")
        for point in points if isinstance(points, list) else []:
            if not isinstance(point, dict):
                continue
            requirement, result = point.get("requisito"), point.get("resultado")
            if isinstance(requirement, int) and isinstance(result, int):
                if found.setdefault(requirement, result) != result:
                    doubtful.add(requirement)
    return {key: value for key, value in found.items() if key not in doubtful}


def _prepare(job, instruction, *, mode, measurement, user, channel, authorization=None):
    """Arma los pedidos de una oferta: la `Verification` con una `Checked` por celda, los pedidos
    que la puerta admitió y los que bloqueó.

    Es el único lugar donde se arman los pedidos de la etapa, para los dos caminos (T-481). Cada celda
    pasa antes por la decisión previa (`reading_gate.decide`, con la autorización y, si se parte de
    una evaluación guardada, su resultado): lo que no puede salir no llega a la puerta, no genera
    pedido ni hecho `bloqueado` y queda con su motivo cerrado en `Checked.skipped`."""
    from evaluon.second_pass import reading_gate

    offer = job.offer
    finder = job.finder or citing.PageFinder()
    reserved = reserved_documents(offer)
    run_kind, run_id = ((SECOND_READING_KIND, f"autorizacion-{authorization.pk}")
                        if authorization is not None else (RUN_KIND, job.run_id))
    done = Verification(checked=[], instruction=instruction, mode=mode,
                        model=settings.EXTERNAL_MODELS[STAGE], measurement=measurement,
                        run_id=run_id, run_kind=run_kind)
    admitted, refused = {}, {}
    listed = _listed_results(authorization, offer) if authorization is not None else {}
    for index, cell in enumerate(job.cells):
        saved = job.results[index] if job.results is not None else None
        reason = reading_gate.reason(cell, result=saved, reserved=reserved,
                                     authorization=authorization, needs_authorization=True)
        if reason is None and authorization is not None and cell.requirement.pk in listed:
            # Lo que sale es lo que el evaluador vio al autorizar (T-485): si el resultado vigente ya no es
            # el de la lista (hay una evaluación nueva del punto), el punto no sale.
            if saved is None or saved.pk != listed[cell.requirement.pk]:
                reason = SIN_RESULTADO_GUARDADO if saved is None else EVALUACION_NUEVA
                # El hecho del motivo (P6): sin pedido, sin texto; lo que se comparó son solo números.
                ledger.record_blocked(
                    stage=STAGE, custom_id=custom_id_of(offer, cell.requirement), reason=reason,
                    reasons=[reason], procedure_id=offer.procedure_id, offer_id=offer.pk,
                    requirement_id=cell.requirement.pk, run_kind=run_kind, run_id=run_id,
                    model=settings.EXTERNAL_MODELS[STAGE], measurement=measurement,
                    channel=channel, user=user, authorization_id=authorization.pk,
                    filter={"resultado_listado": listed[cell.requirement.pk],
                            "resultado_vigente": getattr(saved, "pk", None)})
        if reason is None and authorization is None:  # respaldo: sin autorización no hay pedido
            reason = reading_gate.NO_AUTHORIZATION
        if reason:
            done.checked.append(Checked(cell, cell.combined, skipped=reason, result=saved))
            continue
        custom_id = custom_id_of(offer, cell.requirement)
        done.checked.append(Checked(cell, cell.combined, custom_id=custom_id, result=saved))
        before = _recorded_answer(authorization, offer, cell.requirement, custom_id)
        if before is not None:
            done.recorded[custom_id], cost = before
            done.recorded_cost += cost
            continue
        if ledger.authorization_used(authorization.pk, offer.pk, cell.requirement.pk):
            # Ya salió (o pudo salir) y no tiene respuesta registrada: no se reenvía solo. Sin pedido,
            # sin hecho nuevo; queda sin respuesta y se pide de nuevo con una autorización nueva.
            refused[custom_id] = SimpleNamespace(event_id=None,
                                                 reasons=(ledger.AUTHORIZATION_USED,))
            continue
        decision = guard.build(
            stage=STAGE, custom_id=custom_id, procedure=offer.procedure_id, offer=offer,
            cell=guard.Cell(cell.requirement, external_flagged=bool(cell.external_flagged),
                            group_documents=tuple(cell.group_documents),
                            cited_documents=cited_documents(cell.combined)),
            system=guard.instruction(instruction.text),
            messages=[("user", _message(cell, finder))], max_tokens=MAX_TOKENS,
            output_schema=OUTPUT_SCHEMA, cache_system_ttl=CACHE_TTL, run_kind=run_kind,
            run_id=run_id, instruction_name=INSTRUCTION_NAME,
            instruction_version=instruction.version, instruction_sha256=instruction.sha256,
            measurement=measurement, channel=channel, user=user, authorization=authorization)
        if decision.blocked:
            refused[custom_id] = decision
        else:
            admitted[custom_id] = decision
    done.blocked = sum(1 for decision in refused.values()
                       if getattr(decision, "event_id", None) is not None)
    return done, admitted, refused


def _apply(done, answers, refused, instruction):
    """Aplica a cada celda mandada la respuesta de su pedido (`decide`)."""
    for item in done.checked:
        if item.skipped:
            continue
        if item.custom_id in refused:
            blocked = refused[item.custom_id]
            item.event_id = blocked.event_id
            item.anomaly = {"type": ANOMALY, "motivo": guard.ANOMALY,
                            "motivos": list(blocked.reasons)}
        else:
            answer = answers.get(item.custom_id) or done.recorded.get(item.custom_id)
            item.event_id = getattr(answer, "event_id", None)
            if answer is None or not answer.ok:
                item.anomaly = {"type": ANOMALY, "motivo": getattr(answer, "outcome", None)
                                or "configuracion", "detalle": getattr(answer, "reason", None)}
            else:
                try:
                    item.answer, item.reasoning, item.missing = parse(answer.text)
                except InvalidAnswer as error:
                    item.anomaly = {"type": ANOMALY, "motivo": "respuesta_invalida",
                                    "detalle": str(error)}
        item.combined, item.missing_used = decide(
            item.cell, item.answer, reasoning=item.reasoning, missing=item.missing,
            event_id=item.event_id, anomaly=item.anomaly, version=instruction.version)


def verify_many(jobs, *, measurement=None, mode=None, user=None, channel=None,
                clock=time.monotonic, authorization=None):
    """Verifica las celdas de varias ofertas (`jobs`: una `Job` por oferta, del mismo
    procedimiento). Devuelve una `Verification` por `Job`, en el mismo orden; nunca lanza por una
    falla del proveedor, un bloqueo o el tope.

    **Sin `authorization` no se arma ningún pedido ni se crea ningún lote** (REQ-245): la decisión
    previa deja cada celda con su motivo o `sin_autorizacion`. **Con** `authorization` (la de la
    etapa `verificador`, objeto o id) la etapa corre solo en modo directo (T-480: el modo `lotes` es
    `modo_no_permitido`): un pedido por punto, cobrado una vez por punto, con `run_kind="segunda_lectura"`
    y `run_id="autorizacion-<id>"` (el freno de la etapa cuenta la autorización entera); sin medición,
    porque el reuso por huella no vale acá. Cada oferta conserva su envío del libro (sus pedidos y su
    gasto); el tope del caso y el del mes valen por envío."""
    started = clock()
    instruction = load_instruction()
    authorization = _authorization_row(authorization)
    if authorization is not None:
        mode, measurement = (mode or DIRECT), None
    mode = mode or settings.EXTERNAL_MODE
    prepared = [_prepare(job, instruction, mode=mode, measurement=measurement, user=user,
                         channel=channel, authorization=authorization) for job in jobs]

    # Una oferta tras otra y un pedido tras otro (modo directo): el tope del caso, el del mes y el
    # freno de la etapa de cada oferta cuentan lo que las anteriores ya gastaron de verdad.
    for done, admitted, refused in prepared:
        answers = {}
        if admitted:
            try:
                done.sent = ledger.send(list(admitted.values()), measurement=measurement,
                                        mode=mode, channel=channel, user=user)
                answers = done.sent.answers
                done.anomalies.extend(_stage_anomalies(done.sent))
            except ImproperlyConfigured as error:
                # Un tope o un precio mal configurado: no sale nada y la evaluación local sigue.
                done.anomalies.append({"type": ANOMALY, "etapa": STAGE, "motivo": "configuracion",
                                       "mensaje": str(error)})
        _apply(done, answers, refused, instruction)
        done.seconds = clock() - started
    return [done for done, _, _ in prepared]


# --- Segunda lectura sobre una evaluación guardada (T-481; plan 033) ----------------------------


def _saved_combined(result, citations):
    """El `Combined` de un resultado guardado: lo que el verificador necesita (resultado, citas de la
    oferta y del Portal, hechos, explicación). La pregunta de una conclusión es vacía."""
    return combine.Combined(
        outcome=result.outcome, doubt=result.doubt, exigence=result.exigence,
        citations=[c for c in citations if c.kind == am.CitationKind.OFERTA],
        explanation=result.explanation, unread_warning=result.unread_pages_warning,
        facts=dict(result.facts or {}), opinion=result.opinion,
        portal=[{"item": c.portal_item_id, "kind": c.portal_kind, "text": c.text,
                 "label": c.label} for c in citations if c.kind == am.CitationKind.PORTAL])


def origin_run(run):
    """`(evaluación de origen, cadena rota)`: sigue `Run.parameters["derivada_de"]` hasta la evaluación
    que no es derivada de otra. Los pasos de lectura (`group_documents`, la marca `externo`) están solo
    en ella: una derivada no los copia (T-481, REQ-243). Si la cadena no se puede seguir (el origen no
    está o da una vuelta) devuelve `True` y la celda se trata como requisito externo: no sale."""
    seen = {run.pk}
    while True:
        source = (run.parameters or {}).get("derivada_de")
        if source is None:
            return run, False
        pk = source.get("evaluacion") if isinstance(source, dict) else None
        parent = am.Run.objects.filter(pk=pk).first() if isinstance(pk, int) else None
        if parent is None or parent.pk in seen:
            return run, True
        seen.add(parent.pk)
        run = parent


def _saved_cells(run, results, citations):
    """Las celdas de los resultados guardados `results`. Los pasos de lectura de cada una salen de la
    evaluación de origen de SU evaluación (`origin_run`), para no perderlos cuando se parte de una
    derivada. `run` es la evaluación de los resultados que no traen la suya cargada."""
    origins, steps, cells = {}, {}, []
    for result in results:
        owner_id = result.run_id
        if owner_id not in origins:
            owner = run if run is not None and run.pk == owner_id else result.run
            origin, broken = origin_run(owner)
            origins[owner_id] = (origin, broken)
            if origin.pk not in steps:
                steps[origin.pk] = list(origin.steps.filter(purpose=am.Purpose.GRUPO))
        origin, broken = origins[owner_id]
        own = [s for s in steps[origin.pk] if s.requirement_id == result.requirement_id]
        group = tuple(dict.fromkeys(
            entry["document"] for step in own for entry in (step.documents or [])
            if isinstance(entry, dict) and "document" in entry))
        cells.append(Cell(
            requirement=result.requirement, text=grounds.requirement_text(result.requirement),
            combined=_saved_combined(result, citations[result.pk]),
            external_flagged=broken or any((step.parsed or {}).get("externo") is True
                                           for step in own),
            group_documents=group))
    return cells


def _documents_read(run):
    """Los títulos de los documentos leídos y las páginas sin leer, como los arma la evaluación
    para la pregunta (`documents.OfferText`)."""
    titles = [d.get("title", "") for d in run.documents or []]
    unread = [{"document": d.get("document"), "title": d.get("title", ""), "page": page}
              for d in run.documents or [] if d.get("copy_of") is None
              for page in d.get("unread_pages") or []]
    return titles, unread


def _copy_citation(citation, result):
    return am.Citation.objects.create(
        result=result, order=citation.order, kind=citation.kind, document_id=citation.document_id,
        reading_id=citation.reading_id, page=citation.page, char_start=citation.char_start,
        char_end=citation.char_end, text=citation.text,
        requirement_quote_id=citation.requirement_quote_id, original_text=citation.original_text,
        norm_unit_id=citation.norm_unit_id, label=citation.label, answer_id=citation.answer_id,
        portal_item_id=citation.portal_item_id, portal_kind=citation.portal_kind)


def _open_question(offer, requirement):
    return am.Question.objects.filter(offer=offer, requirement=requirement,
                                      answers__isnull=True).exists()


def _outcome_counts(combineds):
    by_outcome, by_doubt = {}, {}
    for combined in combineds:
        key = not_applicable.outcome_key(combined)
        by_outcome[key] = by_outcome.get(key, 0) + 1
        if combined.doubt:
            by_doubt[combined.doubt] = by_doubt.get(combined.doubt, 0) + 1
    return {"by_outcome": by_outcome, "by_doubt": by_doubt}


def saved_job(offer, *, requirements=None, run_id=None):
    """El `Job` de la oferta sobre su evaluación guardada: una celda por cada «Cumple» vigente (el
    resultado más reciente de cada par, `evaluate.current_results`), con su resultado guardado.
    `requirements` limita a esos requisitos (ids). Las celdas salen ordenadas por número de
    requisito."""
    from evaluon.assessment.services import evaluate

    found = evaluate.current_results([offer], requirements)
    results = sorted((r for r in found.values() if r.outcome == am.Outcome.CUMPLE),
                     key=lambda r: (r.requirement.number, r.pk))
    citations = {r.pk: [] for r in results}
    for citation in (am.Citation.objects.filter(result__in=results)
                     .select_related("document", "reading").order_by("result_id", "order")):
        citations[citation.result_id].append(citation)
    cells = _saved_cells(results[0].run if results else None, results, citations)
    return Job(cells, offer, run_id or f"sobre-evaluacion-{offer.pk}", results=results)


def _plan_offers(authorization):
    """`[(oferta, [ids de los requisitos autorizados])]` de la lista de la autorización, por número de
    oferta. Una lista mal formada no autoriza nada."""
    plan = authorization.plan if isinstance(authorization.plan, dict) else {}
    entries = plan.get("ofertas")
    found = {}
    for entry in entries if isinstance(entries, list) else []:
        if not isinstance(entry, dict) or not isinstance(entry.get("oferta"), int):
            continue
        points = entry.get("puntos")
        ids = [p["requisito"] for p in points if isinstance(p, dict)
               and isinstance(p.get("requisito"), int)] if isinstance(points, list) else []
        found[entry["oferta"]] = ids
    offers = Offer.objects.filter(pk__in=list(found), procedure_id=authorization.procedure_id)
    return [(offer, found[offer.pk]) for offer in offers.order_by("number", "pk")]


def authorized_jobs(authorization):
    """Los `Job` de la segunda lectura que autorizó `authorization` (objeto o id): por oferta, en orden
    de número, las celdas de los puntos de su lista sobre lo que hoy es vigente."""
    authorization = _authorization_row(authorization)
    return [saved_job(offer, requirements=ids, run_id=f"autorizacion-{authorization.pk}")
            for offer, ids in _plan_offers(authorization) if ids]


class StageOff(RuntimeError):
    """La etapa no está encendida (`enabled()`): la segunda lectura no corre."""


class AlreadySaved(RuntimeError):
    """Esta autorización ya tiene su evaluación derivada: no se guarda otra."""


@dataclass
class Saved:
    """Lo que dejó la segunda lectura en una oferta. `runs`: las evaluaciones derivadas parciales que se
    guardaron (una por versión de la matriz; normalmente una, ninguna si nada se aplicó);
    `applied`: los puntos enviados y respondidos que se guardaron; `without_answer`: los enviados sin
    respuesta válida (quedan sin cambios); `changed_meanwhile`: `[(punto, motivo)]` los que no se
    aplicaron porque aparecieron una decisión de la Comisión o una evaluación nueva; `cost_usd`: lo
    gastado por la autorización en esta oferta (incluye lo ya respondido que un reintento leyó)."""

    offer: object
    verification: Verification
    runs: list = field(default_factory=list)
    applied: list = field(default_factory=list)
    without_answer: list = field(default_factory=list)
    changed_meanwhile: list = field(default_factory=list)
    questions: int = 0
    cost_usd: Decimal = Decimal(0)

    @property
    def confirmed(self):
        return sum(1 for item in self.applied if not item.changed)

    @property
    def not_confirmed(self):
        return sum(1 for item in self.applied if item.changed)

    def counts(self):
        return {"respondidos": len(self.applied) + len(self.changed_meanwhile),
                "confirmados": self.confirmed, "no_confirmados": self.not_confirmed,
                "sin_respuesta": len(self.without_answer),
                "cambiados_mientras_tanto": len(self.changed_meanwhile),
                "costo_usd": float(self.cost_usd)}


def second_reading(authorization, *, user=None, channel=Channel.COMMAND, clock=time.monotonic):
    """La segunda lectura de los «Cumple» que autorizó `authorization`, entera: arma los `Job` de su
    lista (`authorized_jobs`), manda cada punto (`verify_many`, modo directo) y guarda (`save_second_reading`).
    Devuelve `[Saved]`, una por oferta. Lanza `StageOff` si la etapa no está encendida y `ValueError` si la
    autorización no es de esta etapa, sin enviar ni guardar nada. Un reintento sobre la misma autorización lee del registro lo ya respondido y no
    vuelve a pagarlo."""
    authorization = _authorization_row(authorization)
    if authorization.stage != STAGE:
        # La lista de otra etapa (la relectura) tiene la misma forma: no se la lee como si fuera esta.
        raise ValueError(f"La autorización {authorization.pk} no es de la etapa {STAGE}.")
    if not enabled():
        raise StageOff("La segunda lectura externa no está encendida (EXTERNAL_ENABLED=true y "
                       "EXTERNAL_STAGE_VERIFICADOR=externo).")
    jobs = authorized_jobs(authorization)
    dones = verify_many(jobs, user=user, channel=channel, clock=clock, authorization=authorization)
    return save_second_reading(authorization, jobs, dones, user=user, channel=channel)


def _meanwhile(item, offer):
    """`None` si el punto sigue como estaba al enviarse; si no, el motivo por el que no se aplica:
    apareció una decisión de la Comisión sobre su resultado o hay un resultado vigente más nuevo."""
    from evaluon.assessment.services import review

    if item.result is None:
        return SIN_RESULTADO_GUARDADO
    current = (am.Result.objects.filter(offer=offer, requirement=item.cell.requirement)
               .order_by("-run__number", "-pk").first())
    if current is None or current.pk != item.result.pk:
        return EVALUACION_NUEVA
    if review.current_decision(current) is not None:
        return "decision_de_la_comision"
    return None


def save_second_reading(authorization, jobs, dones, *, user=None, channel=Channel.COMMAND):
    """Guarda lo que respondió la segunda lectura: **todo o nada** para el procedimiento, en una sola
    transacción. Por oferta, una evaluación derivada PARCIAL (por versión de la matriz) con solo los
    puntos enviados y respondidos; los demás puntos de la oferta no tienen resultado nuevo y siguen
    con el que tenían y con sus decisiones. Cada resultado nuevo copia hechos, explicación y citas del
    anterior, apunta a él (`previous`) y trae `facts["verificador"]`; el que no se corrobora pasa a
    «no determinado» `sin_corroborar` con su pregunta.

    Dentro de la transacción, con la autorización y las ofertas bloqueadas, se vuelve a comprobar cada
    punto: que su resultado siga siendo el vigente del par y que no tenga una decisión de la Comisión.
    Si cambió, no se aplica (`cambio_mientras_tanto`) y no se pisa nada. Un punto sin respuesta válida
    queda sin cambios. Si algo falla, no queda nada guardado: ni evaluaciones, ni resultados, ni
    preguntas. Lanza `AlreadySaved` si la autorización ya tiene su evaluación derivada.
    Devuelve `[Saved]` en el orden de `jobs`."""
    authorization = _authorization_row(authorization)
    saved = [Saved(job.offer, done) for job, done in zip(jobs, dones)]
    with transaction.atomic():
        from evaluon.second_pass.models import Authorization

        Authorization.objects.select_for_update().get(pk=authorization.pk)
        list(Offer.objects.select_for_update().filter(
            pk__in=[job.offer.pk for job in jobs]).order_by("pk"))
        for entry in saved:
            for item in entry.verification.checked:
                if item.skipped:
                    continue
                if item.answer is None:
                    entry.without_answer.append(item)
                    continue
                reason = _meanwhile(item, entry.offer)
                if reason is None:
                    entry.applied.append(item)
                else:
                    entry.changed_meanwhile.append((item, reason))
        if (any(entry.applied for entry in saved)
                and am.Run.objects.filter(parameters__autorizacion=authorization.pk).exists()):
            raise AlreadySaved(f"La autorización {authorization.pk} ya tiene su evaluación derivada.")
        for entry in saved:
            _save_derived(authorization, entry, user, channel)
    return saved


def _registry_cost(authorization, offer):
    total = Decimal(0)
    for event in AuditEvent.objects.filter(event_type=EventType.EXTERNAL_REQUEST,
                                           detail__autorizacion=authorization.pk,
                                           detail__oferta=offer.pk):
        total += Decimal(str(event.detail.get("costo_usd") or 0))
    return total


def _save_derived(authorization, entry, user, channel):
    """Guarda las evaluaciones derivadas parciales de una oferta (ver `save_second_reading`)."""
    offer, done = entry.offer, entry.verification
    entry.cost_usd = _registry_cost(authorization, offer)
    record = done.record()
    cell_anomalies = [{**item.anomaly, "requirement": item.cell.requirement.number}
                      for item in (*entry.without_answer, *entry.applied) if item.anomaly]
    cell_anomalies += [{"type": CHANGED_MEANWHILE, "motivo": reason,
                        "requirement": item.cell.requirement.number}
                       for item, reason in entry.changed_meanwhile]
    by_version = {}
    for item in entry.applied:
        by_version.setdefault(item.result.run.matrix_version_id, []).append(item)
    for index, items in enumerate(by_version.values()):
        base = max((item.result.run for item in items), key=lambda r: r.number)
        titles, unread = _documents_read(base)
        last = am.Run.objects.filter(offer=offer).aggregate(last=Max("number"))["last"] or 0
        derived = am.Run.objects.create(
            request=base.request, offer=offer, matrix_version=base.matrix_version,
            number=last + 1, channel=base.channel, documents=base.documents, norms=base.norms,
            models_used={**base.models_used, "externo": record["models"]},
            parameters={**base.parameters, "externo": record["parameters"],
                        "derivada_de": {"evaluacion": base.pk, "numero": base.number},
                        "autorizacion": authorization.pk, "parcial": True},
            prompt_versions={**base.prompt_versions, "externo": record["prompt_versions"]},
            counts={"pairs": len(items), "parcial": True,
                    **_outcome_counts([i.combined for i in items]),
                    "externo": record["counts"]},
            timings={"verificador_seconds": round(done.seconds, 3)},
            anomalies=[*done.anomalies, *(cell_anomalies if index == 0 else [])],
            built_at=timezone.now())
        entry.runs.append(derived)
        for item in items:
            combined, source = item.combined, item.result
            new = am.Result.objects.create(
                run=derived, offer=offer, requirement=source.requirement,
                outcome=combined.outcome, doubt=combined.doubt, exigence=source.exigence,
                explanation=combined.explanation,
                unread_pages_warning=source.unread_pages_warning, facts=combined.facts,
                opinion=source.opinion, previous=source)
            for citation in source.citations.order_by("order"):
                _copy_citation(citation, new)
            if item.changed:
                text = combine.compose_question(
                    source.requirement.number, item.cell.text.text, combined, documents=titles,
                    unread=unread)
            else:
                old = am.Question.objects.filter(result=source).order_by("-pk").first()
                text = old.text if old else ""
            # H-299-1: la celda que el verificador cambió tiene su propia pregunta aunque siga
            # abierta una anterior; las demás siguen la regla de siempre: una pregunta abierta por
            # requisito.
            if text and (item.changed or not _open_question(offer, source.requirement)):
                am.Question.objects.create(
                    procedure=offer.procedure, requirement=source.requirement, offer=offer,
                    result=new, text=text, reason=combined.doubt)
                entry.questions += 1
        audit.record(
            EventType.EVAL_BUILD, outcome=Outcome.OK, channel=channel, user=user,
            detail={"procedure": offer.procedure_id, "offer": offer.pk,
                    "request": base.request_id, "run": derived.pk, "number": derived.number,
                    "derivada_de": {"evaluacion": base.pk, "numero": base.number},
                    "autorizacion": authorization.pk, "parcial": True,
                    "puntos": sorted(i.cell.requirement.number for i in items),
                    "externo": record, "questions_created": entry.questions,
                    "anomalies": derived.anomalies})


def spent(verifications):
    """El gasto real de varias verificaciones (USD, `Decimal`)."""
    return sum((v.sent.cost_usd for v in verifications if v.sent is not None), Decimal(0))
