"""Pedir y armar la evaluación de las ofertas de un procedimiento (REQ-052 a REQ-055, REQ-059,
REQ-060; plan 004, "Flujo de IA", "Roles" y "Registro de auditoría"; ADR-0037 a ADR-0039;
T-150).

- `request_evaluation`: pide la evaluación de una o varias ofertas (todas por omisión) y de uno
  o varios requisitos (todos por omisión). Lo hacen el operador y el evaluador. Encola un solo
  pedido `evaluate_offers` y deja el hecho `eval_request`. Se rechaza, sin encolar nada y con el
  hecho en resultado `rejected` y su motivo, si no hay matriz validada (`no_matrix`), si el
  procedimiento no tiene ofertas (`no_offers`), si una oferta pedida no tiene documentos
  (`no_documents`) o algún documento está en lectura (`reading_in_progress`) o falló
  (`reading_failed`), si un requisito o una oferta no son del procedimiento (`invalid_request`),
  si la matriz no tiene ningún requisito que se evalúe contra la oferta (`no_requirements`: todos son
  posteriores a la adjudicación o de la Administración, T-394) o si ya hay un pedido de evaluación en
  espera o en curso (`request_in_progress`).
- `run_evaluate_offers`: el manejador del pedido (lo registra `tenders.jobs`). Evalúa las ofertas
  de a una; cada una se guarda entera, en una transacción, al terminar: un pedido cortado
  conserva las ofertas ya evaluadas y no deja ninguna a medias.
- `evaluate_offer`: la evaluación de una oferta. Antes de leer los requisitos comprueba, una vez por
  condición distinta del pliego, si la condición de los requisitos condicionales se da en la oferta
  (`condition.py`, `condicion-v1`, REQ-205). Lee completos sus documentos por grupos
  (`documents.py`, ADR-0037); por cada requisito y grupo, un pedido al modelo; el sistema ubica
  cada cita en el texto canónico (`citations.py`), une los grupos con reglas fijas y contrasta
  antes de concluir "cumple" o "no cumple" (`combine.py`, ADR-0038). Sin cita ubicada no hay
  conclusión (P3). Cada pedido al modelo queda en `assessment_step` y el armado deja el hecho
  `eval_build` (P6).
  El tope de los documentos de cada grupo es lo que realmente entra en el contexto del motor de
  lotes para ese requisito (`sizing.documents_budget`, T-261); antes de mandar un pedido se cuenta
  armado (`sizing.request_fits`). Un pedido que igual no entra se parte en dos (hasta
  `sizing.MAX_SPLITS` veces); lo que ni así entra queda «no determinado» con el motivo «el pedido no
  entra en el contexto» y su anomalía, y la oferta sigue con los demás requisitos.
- `current_result`: **la función única** del resultado vigente de un par: el de la evaluación
  más reciente de esa oferta (ADR-0039).
- `pair_page`: la página de un par, en solo lectura.

El rol se comprueba fuera de toda transacción. Todo corre en el equipo, sin servicios externos
(P4), salvo el verificador externo de citas (T-299; plan 016, «Paso 4»): con el uso externo
encendido y la etapa `verificador` en `externo`, después del contraste y de las reglas y antes de la
pregunta, `verifier.verify` revisa con el modelo externo cada «cumple» o «no cumple» que se apoya en
una cita; solo puede pasarlos a «no determinado» `sin_corroborar`. La corrida guarda la clave
`externo` en `models_used`, `parameters`, `prompt_versions` y `counts`. Apagado, nada de esto corre y
la evaluación es la de siempre.
"""

import re
import time
from dataclasses import dataclass, field, replace

from django.conf import settings
from django.db import transaction
from django.db.models import Max
from django.utils import timezone

from evaluon.accounts.models import CommissionRole
from evaluon.accounts.permissions import require_commission_role
from evaluon.ai import InputTooLongError, ServiceTimeoutError, ServiceUnavailableError, generation
from evaluon.assessment import absence, imposed
from evaluon.assessment import citations as citing
from evaluon.assessment import combine, criteria, documents, externals, grounds, portal_block
from evaluon.assessment import condition as tender_condition
from evaluon.assessment import not_applicable, prompting, reach, rules, signature, sizing
from evaluon.assessment import unreadable, verifier
from evaluon.assessment.models import (
    Answer,
    Cause,
    Citation,
    CitationKind,
    Decision,
    Question,
    Request,
    Result,
    Run,
    Step,
)
from evaluon.assessment.models import Channel as RunChannel
from evaluon.assessment.models import Purpose
from evaluon.audit import services as audit
from evaluon.audit.models import Channel, EventType, Outcome
from evaluon.offers import vision
from evaluon.offers.models import Offer
from evaluon.offers.services import offers as offers_service
from evaluon.offers.services import sheets
from evaluon.tenders import jobs
from evaluon.tenders.models import (
    Job,
    JobKind,
    JobStatus,
    MatrixVersion,
    Requirement,
    RequirementClass,
)
from evaluon.tenders.proposal import quotes as tender_quotes
from evaluon.tenders.services.validation import latest_validated

REQUEST_OPERATION = "evaluon.assessment.services.evaluate.request_evaluation"
PAGE_OPERATION = "evaluon.assessment.services.evaluate.pair_page"

# Anomalías del registro.
ANOMALY_NO_QUOTE = "requisito_sin_cita"
ANOMALY_NO_CLAUSE = "no_cumple_sin_clausula"
ANOMALY_REWRITE = "reescritura_descartada"
ANOMALY_UNKNOWN_ALIAS = "alias_inexistente"
ANOMALY_CONTRAST_INVALID = "contraste_invalido"
ANOMALY_UNREAD_GROUPS = "grupos_sin_leer"
ANOMALY_VISION_ERRORS = "vision_con_errores"
ANOMALY_VISION_OVER_LIMIT = "vision_sobre_el_tope"
ANOMALY_UNREADABLE_NOT_BACKED = unreadable.ANOMALY_NOT_BACKED
# T-261 (D-260-1): un pedido que no entra en el contexto del motor de lotes. `pedido_partido`: el
# grupo se partió en dos; `pedido_fuera_de_contexto`: ni partido entra (o el motor lo rechazó) y esa
# parte de la oferta no se leyó; `reintento_fuera_de_contexto`: el reintento no entra y no se hace.
ANOMALY_SPLIT = "pedido_partido"
ANOMALY_TOO_LONG = "pedido_fuera_de_contexto"
ANOMALY_RETRY_TOO_LONG = "reintento_fuera_de_contexto"
# REQ-211 (ADR-0092): un pedido al modelo que no respondió (tiempo vencido o servicio caído).
ANOMALY_NO_RESPONSE = "pedido_sin_respuesta"
# El motivo del «no determinado» de un requisito con una parte que no se pudo pedir.
TOO_LONG_NOTE = ("El pedido no entra en el contexto del modelo: una parte de los documentos de la "
                 "oferta no se pudo leer para este requisito.")
# T-277 (REQ-120): lo que el código deja en la celda cuando convierte lo que dijo el modelo. Cada
# conversión deja el motivo en la explicación y la pregunta o el documento en la celda; la tabla es
# el inventario (la prueba `test_tres_salidas.py` recorre cada una). `salida_invalida` y
# `conclusion_sin_cita` se suman a las de la 015: el grupo queda «no determinado» con su motivo.
CONVERSIONS = {
    "condicion_sin_cita": "la condición «cumple» o «no cumple» cuya cita no se ubicó pasa a «no "
                          "determinado»; la explicación nombra la condición (`missing_note`) y la "
                          "pregunta a la Comisión también (`missing_question`)",
    "condicion_sin_dato": "la condición sin dato pasa a «no determinado»; la explicación y la "
                          "pregunta nombran la condición",
    "condicion_no_aplica": "la condición «cumple» con el dato «no aplica…» pasa a «no determinado» "
                           "(lo decide una regla, no el modelo); la explicación y la pregunta nombran "
                           "la condición",
    "resultado_derivado": "gana el más conservador entre el modelo y sus condiciones; si queda «no "
                          "determinado», la explicación nombra la condición que falta y la pregunta "
                          "también",
    "resultado_no_sostenido": "«no determinado» con la explicación de que el modelo y sus "
                              "condiciones no coinciden y la pregunta a la Comisión",
    "no_cumple_sin_clausula": "«no determinado» `sin_dato` con la nota de la cláusula faltante y la "
                              "pregunta que pide la cláusula (`NO_CLAUSE_QUESTION`)",
    "requisito_sin_cita": "«no determinado» con la explicación de que el pliego no está citado y la "
                          "pregunta por el texto del pliego (`NO_QUOTE_QUESTION`)",
    "contraste_invalido": "«no determinado» `sin_corroborar` con la explicación del contraste y la "
                          "pregunta de confirmar, corregir o rechazar",
    "pedido_fuera_de_contexto": "«no determinado» `lectura_incompleta` con la nota del pedido "
                                "(`TOO_LONG_NOTE`) y la pregunta por las partes sin leer",
    "salida_invalida": "«no determinado» `duda` con la explicación de la salida inválida y la "
                       "pregunta por defecto",
    "conclusion_sin_cita": "«no determinado» `sin_cita` con la explicación del modelo y la pregunta "
                           "por el texto que muestra lo exigido",
    "pedido_sin_respuesta": "«no determinado» `no_se_pudo_evaluar` con la explicación de que el "
                            "pedido al modelo no respondió en dos intentos y la pregunta a la "
                            "Comisión (REQ-211)",
    "clausulas": "«no determinado» `sin_dato` con las cláusulas no confirmadas nombradas en la "
                 "explicación y en la pregunta (`combine.apply_clauses`)",
}
NO_QUOTE_NOTE = "El requisito no tiene texto citado del pliego: no se puede evaluar."
NO_QUOTE_QUESTION = ("¿Cuál es el texto del pliego que fija este requisito? La Comisión debe "
                     "indicarlo: la matriz no lo trae citado y, sin él, el sistema no puede "
                     "evaluarlo.")
NO_CLAUSE_QUESTION = ("¿Qué cláusula del pliego contradice lo ofrecido? La Comisión debe "
                      "indicarla: el sistema no encontró ninguna, y sin ella no se da por "
                      "incumplido el requisito.")


class EvaluationRefused(ValueError):
    """No se pidió la evaluación. `reason` es el motivo que queda en el registro."""

    def __init__(self, message, reason):
        super().__init__(message)
        self.reason = reason


class EvaluationFailed(RuntimeError):
    """El pedido terminó, pero alguna oferta no se pudo evaluar. Las que sí, quedaron."""


class RequestTooLong(Exception):
    """El pedido de un grupo no entra en el contexto del motor de lotes (T-261): `tokens` son los
    de sus mensajes (o `None` si lo rechazó el motor) y `output` la salida reservada."""

    def __init__(self, tokens, output, message=""):
        super().__init__(message or f"{tokens} tokens más {output} de salida")
        self.tokens = tokens
        self.output = output


@dataclass(frozen=True)
class Requested:
    """Lo que devuelve `request_evaluation`: el pedido, el pedido de la cola y el hecho."""

    request: Request
    job: Job
    event: object


# --- Resultado vigente -------------------------------------------------------------------------


def current_result(offer, requirement):
    """El resultado vigente del par: el de la evaluación más reciente de la oferta que incluyó
    ese requisito, o `None` si nunca se evaluó. Es la única definición de "vigente" (ADR-0039):
    la pantalla, la matriz y la medición la usan."""
    return (Result.objects.filter(offer=offer, requirement=requirement)
            .select_related("run").order_by("-run__number", "-pk").first())


def current_results(offers, requirements=None):
    """`{(oferta, requisito): resultado vigente}` de varios pares con una sola consulta. Es la
    misma definición que `current_result` (la evaluación más reciente del par); los pares sin
    resultado no figuran. Con `requirements=None` toma todos los requisitos evaluados."""
    results = Result.objects.filter(offer__in=offers).select_related("run__matrix_version", "requirement")
    if requirements is not None:
        results = results.filter(requirement__in=requirements)
    found = {}
    for result in results.order_by("run__number", "pk"):
        found[(result.offer_id, result.requirement_id)] = result
    return found


# --- Pedido ------------------------------------------------------------------------------------


def _requested_offers(procedure, offers):
    if offers is None:
        return list(procedure.offers.order_by("number"))
    ids = [o.pk if isinstance(o, Offer) else int(o) for o in offers]
    found = {o.pk: o for o in procedure.offers.filter(pk__in=ids)}
    unknown = [i for i in ids if i not in found]
    if unknown:
        raise EvaluationRefused("Hay ofertas pedidas que no son de este procedimiento.",
                                "invalid_request")
    return [found[i] for i in dict.fromkeys(ids)]


def _requested_requirements(version, requirements):
    firm = {r.pk for r in sheets.firm_requirements(version)}
    if requirements is None:
        return None
    ids = [r.pk if isinstance(r, Requirement) else int(r) for r in requirements]
    if not ids or any(i not in firm for i in ids):
        raise EvaluationRefused("Hay requisitos pedidos que no son de la matriz validada.",
                                "invalid_request")
    evaluable = {r.pk for r in sheets.evaluable_requirements(version)}
    if any(i not in evaluable for i in ids):
        # REQ-206: un requisito posterior a la adjudicación o de la Administración no se evalúa.
        raise EvaluationRefused(
            "Hay requisitos pedidos que no se evalúan contra la oferta: son posteriores a la "
            "adjudicación o de la Administración.", "invalid_request")
    return list(dict.fromkeys(ids))


def _check_request(procedure, offers, requirements):
    """Lanza `EvaluationRefused` si no se puede pedir; si no, devuelve `(versión, ofertas,
    ids de requisitos o None)`."""
    version = latest_validated(procedure)
    if version is None:
        raise EvaluationRefused(
            "El procedimiento no tiene una matriz validada: la evaluación se arma solo contra "
            "una matriz validada.", "no_matrix")
    if not sheets.evaluable_requirements(version):
        # REQ-206 (H2 de la verificación de T-393): una corrida sin puntos no muestra nada.
        raise EvaluationRefused(
            "La matriz validada no tiene ningún requisito que se evalúe contra la oferta: todos son "
            "posteriores a la adjudicación o de la Administración.", "no_requirements")
    chosen = _requested_offers(procedure, offers)
    if not chosen:
        raise EvaluationRefused("El procedimiento no tiene ofertas cargadas.", "no_offers")
    requirement_ids = _requested_requirements(version, requirements)
    for offer in chosen:
        rows = [offers_service.document_row(d)
                for d in offers_service.own_documents(offer).order_by("loaded_at", "id")]
        if not rows:
            raise EvaluationRefused(
                f"La oferta {offer.number} no tiene documentos cargados.", "no_documents")
        waiting = [r.document.title for r in rows
                   if r.state in (offers_service.STATE_QUEUED, offers_service.STATE_RUNNING)]
        if waiting:
            raise EvaluationRefused(
                f"En la oferta {offer.number} hay documentos que todavía se están leyendo: "
                + ", ".join(f"«{t}»" for t in waiting) + ". Espere a que terminen.",
                "reading_in_progress")
        failed = [r.document.title for r in rows
                  if r.state == offers_service.STATE_FAILED or r.reading is None]
        if failed:
            raise EvaluationRefused(
                f"En la oferta {offer.number} no se pudo leer: "
                + ", ".join(f"«{t}»" for t in failed) + ".", "reading_failed")
    if Job.objects.filter(kind=JobKind.EVALUATE_OFFERS, procedure=procedure,
                          status__in=[JobStatus.QUEUED, JobStatus.RUNNING]).exists():
        raise EvaluationRefused(
            "Ya hay un pedido de evaluación de este procedimiento en espera o en curso.",
            "request_in_progress")
    return version, chosen, requirement_ids


def request_evaluation(user, procedure, offers=None, requirements=None, cause=Cause.MATRIZ,
                       *, decision=None, answer=None, channel=Channel.SCREEN):
    """Pide la evaluación de `offers` (todas por omisión) y `requirements` (todos por
    omisión) de `procedure`. Ver el módulo. Lanza `RoleRejected` sin rol de la Comisión y
    `EvaluationRefused` si no se puede pedir."""
    require_commission_role(user, CommissionRole.OPERATOR, operation=REQUEST_OPERATION,
                            channel=channel)
    detail = {"procedure": procedure.pk, "cause": str(cause)}
    try:
        version, chosen, requirement_ids = _check_request(procedure, offers, requirements)
    except EvaluationRefused as error:
        audit.record(EventType.EVAL_REQUEST, outcome=Outcome.REJECTED, channel=channel,
                     user=user, detail={**detail, "reason": error.reason,
                                        "message": str(error)})
        raise
    with transaction.atomic():
        job = jobs.enqueue(JobKind.EVALUATE_OFFERS, procedure=procedure, requested_by=user)
        request = Request.objects.create(
            procedure=procedure, matrix_version=version, offers=[o.pk for o in chosen],
            requirements=requirement_ids, cause=cause, decision=decision, answer=answer,
            requested_by=user, job=job)
        # Las tablas de la evaluación son de solo inserción: el pedido nace con su `job` y el
        # `job` (que sí admite el cambio) anota el pedido después.
        Job.objects.filter(pk=job.pk).update(target_id=request.pk)
        job.target_id = request.pk
        event = audit.record(
            EventType.EVAL_REQUEST, outcome=Outcome.OK, channel=channel, user=user,
            detail={**detail, "request": request.pk, "job": job.pk,
                    "matrix_version": version.pk, "matrix_version_number": version.number,
                    "offers": request.offers, "requirements": request.requirements,
                    "decision": decision.pk if decision else None,
                    "answer": answer.pk if answer else None})
    return Requested(request=request, job=job, event=event)


# --- Armado ------------------------------------------------------------------------------------


def _read_with_vision(offer, user, audit_channel, job, clock):
    """La lectura con visión de las páginas dudosas de la oferta (`offers/vision.py`). Nada de lo
    que falle ahí frena la evaluación: sigue con la lectura que haya."""
    try:
        return vision.read_offer(offer, user=user, channel=audit_channel, job=job, clock=clock)
    except Exception as error:  # noqa: BLE001 - la evaluación sigue sin visión
        summary = vision.VisionSummary()
        summary.errors.append(f"{type(error).__name__}: {error}")
        return summary


def vision_pages_of(offer_text, document_id):
    """Páginas del documento de la oferta cuyo texto es una transcripción de la visión."""
    for doc in offer_text.documents:
        if doc.document.pk == document_id:
            return doc.vision_pages
    return []


def _models():
    return {
        "generation_batch": {
            "model": settings.GENERATION_BATCH_MODEL,
            "file": settings.GENERATION_BATCH_MODEL_FILE,
            "sha256": settings.GENERATION_BATCH_MODEL_SHA256,
            "mmproj_file": settings.GENERATION_BATCH_MMPROJ_FILE,
            "mmproj_sha256": settings.GENERATION_BATCH_MMPROJ_SHA256,
            "engine_build": settings.GENERATION_ENGINE_BUILD,
            "context_tokens": settings.GENERATION_BATCH_CONTEXT_TOKENS},
        "embeddings": {
            "model": settings.EMBEDDINGS_MODEL, "file": settings.EMBEDDINGS_MODEL_FILE,
            "sha256": settings.EMBEDDINGS_MODEL_SHA256},
        "reranker": {
            "model": settings.RERANKER_MODEL, "file": settings.RERANKER_MODEL_FILE,
            "sha256": settings.RERANKER_MODEL_SHA256},
    }


def _parameters():
    return {
        "group_tokens": settings.ASSESSMENT_GROUP_TOKENS,
        "max_groups": settings.ASSESSMENT_MAX_GROUPS,
        # Lo que entra en un pedido de lectura (T-261): el tope de cada grupo sale del contexto.
        "context_tokens": settings.GENERATION_BATCH_CONTEXT_TOKENS,
        "request_margin_tokens": sizing.REQUEST_MARGIN_TOKENS,
        "template_tokens": sizing.TEMPLATE_TOKENS,
        "max_splits": sizing.MAX_SPLITS,
        "max_output_tokens": settings.ASSESSMENT_MAX_OUTPUT_TOKENS,
        # El paso de la condición (REQ-205): sus topes de salida (P6).
        "condition_reasoning_max_chars": prompting.CONDITION_REASONING_MAX_CHARS,
        "condition_explanation_max_chars": prompting.CONDITION_EXPLANATION_MAX_CHARS,
        # La propuesta de ausencia y su revisión (REQ-207): sus topes de salida (P6).
        "absence_reason_max_chars": prompting.ABSENCE_REASON_MAX_CHARS,
        "absence_explanation_max_chars": prompting.ABSENCE_EXPLANATION_MAX_CHARS,
        # Lo que suman el razonamiento y las condiciones al máximo de un pedido de lectura (T-237).
        "evaluation_max_output_tokens": prompting.evaluation_max_tokens(),
        "reasoning_max_chars": prompting.REASONING_MAX_CHARS,
        "max_citations": settings.ASSESSMENT_MAX_CITATIONS,
        "citation_max_chars": settings.ASSESSMENT_CITATION_MAX_CHARS,
        "request_timeout_seconds": settings.ASSESSMENT_REQUEST_TIMEOUT_SECONDS,
        "norm_units_max": settings.ASSESSMENT_NORM_UNITS_MAX,
        # Los artículos que el requisito cita van primero, con su tope propio (REQ-238, P6).
        "cited_units_max": settings.ASSESSMENT_CITED_UNITS_MAX,
        "cited_unit_max_chars": settings.ASSESSMENT_CITED_UNIT_MAX_CHARS,
        "answers_max": settings.ASSESSMENT_ANSWERS_MAX,
        "temperature": settings.GENERATION_TEMPERATURE,
        "seed": settings.GENERATION_SEED,
        "thinking": settings.GENERATION_THINKING,
        # El razonamiento propio del modelo por paso, su tope y su espera extra (T-253, P6).
        "reasoning": dict(settings.GENERATION_BATCH_REASONING),
        "reasoning_budget_tokens": dict(settings.GENERATION_BATCH_REASONING_BUDGET_TOKENS),
        "reasoning_extra_timeout_seconds": settings.GENERATION_BATCH_REASONING_EXTRA_TIMEOUT_SECONDS,
        "generation_batch_url": settings.GENERATION_BATCH_URL,
        "passage_max_chars": settings.OFFERS_PASSAGE_MAX_CHARS,
        "passage_min_chars": settings.OFFERS_PASSAGE_MIN_CHARS,
        "rules_version": settings.ASSESSMENT_RULES_VERSION,
        "technical_opinion": settings.ASSESSMENT_TECHNICAL_OPINION,
    }


@dataclass
class StepData:
    """Un pedido al modelo, todavía sin guardar."""

    purpose: str
    requirement: object | None
    group_index: int | None = None
    documents: list = field(default_factory=list)
    request: dict | None = None
    raw_output: str = ""
    parsed: dict | None = None
    anomalies: list = field(default_factory=list)
    retry_of: int | None = None  # posición del pedido anterior en la lista de la evaluación
    prompt_tokens: int | None = None
    completion_tokens: int | None = None
    timings: dict = field(default_factory=dict)
    # El razonamiento propio del modelo de este pedido, si su paso lo tenía encendido (T-253).
    reasoning: dict | None = None


@dataclass
class PairData:
    """Un par (oferta y requisito) en armado."""

    requirement: Requirement
    text: object
    answers: list = field(default_factory=list)
    norms: list = field(default_factory=list)
    # REQ-238 (P6): `True` si se le mandó al modelo al menos un pedido de lectura con `norms`.
    norms_given: bool = False
    groups: list = field(default_factory=list)
    combined: object = None
    anomalies: list = field(default_factory=list)
    seconds: float = 0.0
    contrast: tuple | None = None
    # La regla de `rules.py` que decidió el par (`None` si ninguna).
    rule: str | None = None
    # El resultado vigente del par antes de esta evaluación (para el recorrido).
    previous: object = None
    # Texto literal de la oferta con el monto o el CUIT (campo `datos`, ya ubicado) que
    # `portal_facts.py` compara con el Portal (REQ-062).
    datos: list = field(default_factory=list)
    # El modelo marcó el requisito como externo (aunque la hoja ya esté subida y deje de regir
    # la marca): `externals.py` lo usa para decir que la hoja no trata el chequeo (REQ-073).
    external_flagged: bool = False
    # Las condiciones del requisito que revisó el modelo en cada grupo, ya controladas por el
    # sistema (T-237, REQ-104): `{índice del grupo: [dict]}`.
    conditions: dict = field(default_factory=dict)
    # Lo que dijo el modelo de la opción en cada grupo (`usa_opcion`, T-257): `{índice: str}`.
    option_use: dict = field(default_factory=dict)
    # La respuesta del paso de la condición (`condition.Verdict`, T-394, REQ-205), o `None` si el
    # requisito no es condicional o no tiene una condición que se pueda comprobar.
    condition: object = None
    # Lo que se dejó en el par sobre la ausencia (`absence.Verdict`, T-395, REQ-207): la propuesta del
    # modelo y la revisión de esta oferta, o `None` si el punto no era candidato a la ausencia.
    absence: object = None
    # Lo que se dejó en el par sobre las partes impuestas por el pliego (`imposed.Verdict`, T-414, REQ-214).
    imposed: object = None
    # T-507 (REQ-258; ADR-0111): el punto se leyó solo con la hoja de compliance (`_read_sheet`):
    # `externals._sheet_gap` lo usa para decir que la hoja no trata el chequeo (REQ-260).
    sheet_read: bool = False


class Context:
    """Lo que comparten los pares de una oferta mientras se arma su evaluación."""

    def __init__(self, offer, offer_text, rewrites, clock, job=None, scope=""):
        self.offer = offer
        self.job = job
        self.scope = scope
        self.offer_text = offer_text
        self.rewrites = rewrites
        self.clock = clock
        self.finder = citing.PageFinder()
        self.steps = []
        self.single_plan = None
        self.unreadable_flags = []
        self.rewrites_reused = 0
        self.total = 0
        self.read_done = 0
        self.contrast_done = 0
        # Diferencias con el Portal ya señaladas en esta oferta (`portal_facts`, T-231).
        self.portal_flagged = {}
        self._portal_block = None
        # T-261: los tokens de la instrucción y del Portal (los mismos en todos los pedidos de
        # lectura de la oferta), el tope de documentos de cada requisito y la oferta en ventanas
        # para un tope menor que el de su armado.
        self._fixed_tokens = None
        self.budgets = {}
        self.within = {}
        # REQ-211: cuántos puntos seguidos quedaron sin respuesta del modelo (el motor puede estar
        # caído); un pedido que responde lo vuelve a cero.
        self.unanswered_streak = 0
        # T-394: las anomalías del paso de la condición (no son de un requisito sino de la condición).
        self.condition_anomalies = []

    def portal_block(self):
        """`(texto, {alias: dato})` del Portal de esta oferta, armado una sola vez (T-235)."""
        if self._portal_block is None:
            self._portal_block = portal_block.build(self.offer)
        return self._portal_block

    def fixed_tokens(self):
        """Tokens de la instrucción de la evaluación y del bloque del Portal de la oferta, contados
        una vez con el tokenizador del motor de lotes (T-261)."""
        if self._fixed_tokens is None:
            portal_text, _ = self.portal_block()
            self._fixed_tokens = (
                generation.count_tokens_batch(prompting.load_prompt("evaluacion"))
                + (generation.count_tokens_batch(portal_text) if portal_text else 0))
        return self._fixed_tokens

    def add(self, step):
        self.steps.append(step)
        return len(self.steps) - 1

    def report(self, step, done=None, total=None):
        """Avance fino del pedido (REQ-067): en lenguaje llano y sin datos personales."""
        if self.job is not None:
            jobs.report(self.job, step, done, total, self.scope)


class RequestUnanswered(Exception):
    """El pedido al modelo no respondió en ninguno de los intentos (REQ-211). `cause` es la falla
    del último intento; `positions`, los pasos de la evaluación que dejó cada intento. `engine_cut`
    es la cantidad de pedidos seguidos sin respuesta que cortaron la oferta (0 si no la cortó)."""

    engine_cut = 0

    def __init__(self, cause, positions, attempts):
        super().__init__(str(cause))
        self.cause = cause
        self.positions = positions
        self.attempts = attempts


def _wait(seconds):
    """La espera entre dos intentos de un pedido sin respuesta. Las pruebas la sustituyen."""
    if seconds and seconds > 0:
        time.sleep(seconds)


def _generate(messages, schema, step, ctx, max_tokens=None, reasoning_step=None):
    """El pedido al motor de lotes; anota en `step` lo que se envió y lo que volvió. Si no
    responde (`ServiceTimeoutError`, `ServiceUnavailableError`), espera y lo repite hasta
    `ASSESSMENT_RETRY_ATTEMPTS` veces en total; cada intento fallido queda como un paso con la
    anomalía `pedido_sin_respuesta` y, si fallan todos, se lanza `RequestUnanswered` (REQ-211)."""
    attempts = max(1, settings.ASSESSMENT_RETRY_ATTEMPTS)
    positions = []
    for attempt in range(1, attempts + 1):
        started = ctx.clock()
        try:
            result = _generate_once(messages, schema, step, ctx, max_tokens, reasoning_step)
        except (ServiceTimeoutError, ServiceUnavailableError) as error:
            last = attempt == attempts
            error.__cause__ = None      # una instancia compartida no arrastra un corte anterior
            # El último intento fallido queda en el paso del pedido; los anteriores, en uno propio.
            failed = step if last else StepData(
                step.purpose, step.requirement, group_index=step.group_index,
                documents=step.documents)
            failed.request = generation.build_batch_request(
                messages, schema, max_tokens or settings.ASSESSMENT_MAX_OUTPUT_TOKENS,
                reasoning_step)
            failed.timings["generation_seconds"] = round(ctx.clock() - started, 3)
            failed.anomalies.append({"type": ANOMALY_NO_RESPONSE, "attempt": attempt,
                                     "attempts": attempts, "reason": error.reason,
                                     "message": str(error)})
            positions.append(ctx.add(failed) if failed is not step else _position(ctx, step))
            if last:
                raise RequestUnanswered(error, positions, attempts) from error
            _wait(settings.ASSESSMENT_RETRY_WAIT_SECONDS)
        else:
            ctx.unanswered_streak = 0
            return result


def _position(ctx, step):
    """La posición de `step` en la lista de pasos de la evaluación (por identidad)."""
    return next(i for i, other in enumerate(ctx.steps) if other is step)


def _generate_once(messages, schema, step, ctx, max_tokens, reasoning_step):
    started = ctx.clock()
    result = generation.generate_batch(
        messages, schema, max_tokens=max_tokens or settings.ASSESSMENT_MAX_OUTPUT_TOKENS,
        timeout=settings.ASSESSMENT_REQUEST_TIMEOUT_SECONDS, step=reasoning_step)
    step.timings["generation_seconds"] = round(ctx.clock() - started, 3)
    step.request = result.request
    step.raw_output = result.content
    step.prompt_tokens = result.prompt_tokens
    step.completion_tokens = result.completion_tokens
    step.reasoning = result.reasoning_record()
    return result


def _count_unanswered(ctx, error):
    """Suma un pedido más sin respuesta. Tres seguidos cortan la oferta (el motor está caído): se
    vuelve a lanzar la falla del servicio (REQ-211). Lo usan el par que no se pudo evaluar y el paso
    de la condición (T-394)."""
    ctx.unanswered_streak += 1
    if ctx.unanswered_streak >= max(1, settings.ASSESSMENT_CONSECUTIVE_FAILURES_CUT):
        # La marca le dice a `execute` que el motor no responde: las ofertas que faltan no se
        # intentan (cantidad de pedidos que quedaron sin respuesta). La lleva `RequestUnanswered`
        # y la falla original se lanza encadenada a ella, sin tocar la instancia de la falla.
        error.engine_cut = ctx.unanswered_streak * error.attempts
        raise error.cause from error


def _not_evaluated(ctx, pair, error, phase):
    """El par queda «no determinado» con el motivo `no_se_pudo_evaluar` (REQ-211): su explicación y
    su pregunta, la anomalía del punto y qué se había propuesto. Tres puntos seguidos así cortan la
    oferta como hoy: se vuelve a lanzar la falla del servicio."""
    _count_unanswered(ctx, error)
    before = pair.combined
    pair.anomalies.append({"type": ANOMALY_NO_RESPONSE, "requirement": pair.requirement.number,
                           "phase": phase, "attempts": error.attempts,
                           "reason": error.cause.reason, "steps": error.positions,
                           "message": str(error.cause)})
    pair.combined = combine.Combined(
        outcome=combine.OUT_NO_DETERMINADO, doubt=combine.NOT_EVALUATED,
        explanation=combine.NOT_EVALUATED_NOTE, ask=True,
        unread_warning=ctx.offer_text.has_unread,
        facts={"no_se_pudo_evaluar": {
            "paso": phase, "intentos": error.attempts, "motivo": error.cause.reason,
            "pasos": error.positions, "propuesta": before.outcome if before else ""}})


def _with_reasoning(parsed, reasoning):
    """El `parsed` de un pedido con el razonamiento propio del modelo, si lo hubo (T-253, P6).
    Sin razonamiento, el `parsed` queda como está."""
    if not reasoning:
        return parsed
    return {**(parsed or {}), "razonamiento_propio": reasoning}


def _pair_budget(ctx, pair):
    """El tope de tokens de los documentos de cada grupo para este requisito (T-261): lo que entra
    en el contexto del motor de lotes después de la instrucción, el Portal, el requisito con su
    punto, las respuestas y las normas que van al pedido, la salida reservada (con el razonamiento
    de la lectura si está encendido) y el margen; `ASSESSMENT_GROUP_TOKENS` es el techo."""
    answers_text, _ = prompting.render_answers(pair.answers)
    norms_text, _ = prompting.render_norms(pair.norms)
    own = "\n\n".join(part for part in (answers_text, norms_text, pair.text.render(),
                                         prompting.CLOSING) if part)
    fixed = ctx.fixed_tokens() + generation.count_tokens_batch(own)
    budget = sizing.documents_budget(
        fixed, sizing.reserved_output(prompting.evaluation_max_tokens(), "evaluation"))
    ctx.budgets[pair.requirement.number] = budget
    return budget


def _within(ctx, budget):
    """La oferta con sus piezas dentro de `budget`: la misma si ya lo están (o si el tope no es
    menor que el de su armado); si no, los documentos mayores que el tope en ventanas de ese tope,
    como en `documents.build_offer_text` y sin volver a contar."""
    offer_text = ctx.offer_text
    if budget >= offer_text.budget or all(p.tokens <= budget for p in offer_text.pieces):
        return offer_text
    if budget not in ctx.within:
        pieces = []
        for entry in offer_text.documents:
            if entry.reading is None or entry.copy_of is not None:
                continue
            if entry.tokens <= budget:
                pieces.append(documents.Piece(entry, entry.tokens))
                continue
            for part in sizing.windows(entry.page_tokens, budget):
                pieces.append(_window(entry, part[0] + 1, part[-1] + 1))
        ctx.within[budget] = replace(offer_text, pieces=pieces, budget=budget)
    return ctx.within[budget]


def _window(entry, first, last):
    """La ventana de las páginas `first` a `last` (desde 1) del documento `entry`."""
    return documents.Piece(entry, entry.header_tokens + sum(entry.page_tokens[first - 1:last]),
                           first_page=first, last_page=last)


def _halves(pieces):
    """El grupo partido en dos (T-261): las piezas en dos mitades o, si es una sola pieza de
    varias páginas, sus páginas en dos ventanas. `None` si es una sola página."""
    if len(pieces) > 1:
        middle = len(pieces) // 2
        return [pieces[:middle], pieces[middle:]]
    piece = pieces[0]
    first = piece.first_page or 1
    last = piece.last_page or len(piece.doc.pages)
    if last <= first:
        return None
    middle = (first + last) // 2
    return [[_window(piece.doc, first, middle)], [_window(piece.doc, middle + 1, last)]]


def _plan_for(ctx, pair, budget):
    """Los grupos con que se lee la oferta para este requisito, con el tope `budget`. Si la
    oferta entera entra en el tope, es el grupo único de siempre (el mismo para todos los
    requisitos)."""
    offer_text = ctx.offer_text
    if offer_text.tokens <= budget:
        if ctx.single_plan is None:
            ctx.single_plan = documents.plan_groups(offer_text)
        return ctx.single_plan, None
    offer_text = _within(ctx, budget)
    requirement = pair.requirement
    item_row = sheets.is_item_row(requirement)
    text = pair.text.text
    rewrite = None
    if text and not item_row:
        rewrite = ctx.rewrites.get(requirement.pk)
        if rewrite is None:
            rewrite = sheets.rewrite_requirement(text, ctx.clock)
            ctx.rewrites[requirement.pk] = rewrite
            step = StepData(Purpose.REESCRITURA, None, request=rewrite["request"],
                            raw_output=rewrite["raw_output"],
                            parsed={"requirement": requirement.pk, "query": rewrite["query"],
                                    "prompt_version": rewrite["prompt_version"]},
                            timings={"generation_seconds": rewrite["seconds"]})
            if rewrite.get("anomaly"):
                step.anomalies.append({"type": ANOMALY_REWRITE, "reason": rewrite["anomaly"]})
                pair.anomalies.append({"type": ANOMALY_REWRITE, "reason": rewrite["anomaly"]})
            ctx.add(step)
        else:
            ctx.rewrites_reused += 1
    query = sheets.retrieval_query(requirement, text)
    scores, found = documents.relevance(
        offer_text, query, rewrite["query"] if rewrite else "")
    plan = documents.plan_groups(offer_text, scores, budget=budget)
    return plan, {"relevance": {str(k): round(v, 6) for k, v in scores.items()},
                  "query": found.query, "rewrite": found.rewrite}


ANOMALY_CONDITION_NO_CITATION = "condicion_sin_cita"
ANOMALY_CONDITION_NO_DATUM = "condicion_sin_dato"
# T-240: el modelo dio por «cumple» una condición con el dato «no aplica…». Un requisito que no aplica
# a la oferta lo decide la regla del sistema (`guarantee_form`), no el modelo: la celda no dice «Cumple».
ANOMALY_CONDITION_NOT_APPLICABLE = "condicion_no_aplica"
ANOMALY_RESULT_DERIVED = "resultado_derivado"
ANOMALY_RESULT_CONTRADICTED = "resultado_no_sostenido"
# T-285 (D-283-6, b): la condición «cumple» o «no cumple» sin su número de cita (o con uno que no se
# ubicó) cuyo dato está, letra por letra, dentro de una de las citas que el sistema ubicó: esa es su
# cita. No es prestarle la cita de otra condición (D-237-2): la cita contiene el dato de esta.
ANOMALY_CONDITION_CITED_BY_DATUM = "condicion_citada_por_su_dato"
# Palabras con contenido (tres letras o más) que tiene que tener un dato para ubicarlo así: un «sí»
# o un número suelto está en cualquier texto.
DATUM_MIN_WORDS = 2


def _says_not_applicable(datum):
    """Si el dato de una condición dice que no aplica («no aplica: la oferta eligió…»)."""
    return externals.fold(datum).strip().lstrip("«\"'(").startswith("no aplica")


def _repeated_citation(piece, quote, ctx, others, located, anomalies):
    """La cita ya ubicada que `quote` repite, o `None` (T-285, H-285-2). `locate_quote` devuelve
    `None` con la anomalía `cita_repetida` cuando la cita, ampliada a la oración, da el mismo tramo
    que otra ya ubicada (un título sin punto y la oración que lo sigue, por ejemplo): es la misma
    cita, literal y ya ubicada, y no se pierde. Solo si la última anomalía es esa."""
    if not anomalies or anomalies[-1].get("type") != citing.ANOMALY_REPEATED:
        return None
    again = citing.locate_quote(piece.doc, quote, ctx.finder, (), [], others=others, expand=True)
    if again is None:
        return None
    return next((c for c in located if c.span == again.span), None)


def _cite_by_datum(datum, evidence):
    """El número de la cita ubicada (de la oferta o del Portal) que contiene `datum` letra por letra,
    con los espacios colapsados, o `None` (T-285, D-283-6). Un dato con menos de `DATUM_MIN_WORDS`
    palabras con contenido no se ubica."""
    text = " ".join((datum or "").split()).strip(" «»\"'.;,")
    if len(re.findall(r"[^\W\d_]{3,}", text)) < DATUM_MIN_WORDS:
        return None
    for number in sorted(evidence):
        _, item = evidence[number]
        if tender_quotes.locate(getattr(item, "text", "") or "", text) is not None:
            return number
    return None


def _check_conditions(conditions, evidence, cited, anomalies, unlocated=()):
    """Las condiciones que escribió el modelo, controladas contra lo que el sistema ubicó
    (REQ-104; P3; D-237-2). `evidence`: `{número de la cita: ("oferta", Located) | ("portal",
    Datum)}`, solo de las citas que se ubicaron; `cited`: cuántas citas escribió el modelo.

    Una condición «cumple» o «no cumple» vale solo con **su** dato (no vacío) y **su** cita:
    `1 <= cita <= cited` y ubicada. Sin dato, con la cita 0, con una cita que no existe o que no se
    ubicó, pasa a «no determinado» y queda la anomalía; no se le presta la cita de otra condición
    aunque sea la única que se ubicó. T-285 (D-283-6, b): si su dato está letra por letra dentro de
    una cita ubicada (`_cite_by_datum`), esa es su cita: una misma oración puede sostener varias
    condiciones. Devuelve `(condiciones efectivas, registros)`: las
    `prompting.Condition` con el resultado que cuenta y, para el registro y la pantalla, un dict
    por condición con su dato, su cita y su resultado. `unlocated`: los números de las citas que el
    modelo escribió y no se ubicaron; la condición que apunta a una queda marcada `cita_no_ubicada`
    (T-285, H-285-2), para que la pregunta lo diga."""
    effective, records = [], []
    for index, condition in enumerate(conditions, start=1):
        pointed = 1 <= condition.cite <= cited
        found = evidence.get(condition.cite) if pointed else None
        result = condition.result
        if result in (prompting.CUMPLE, prompting.NO_CUMPLE):
            if not condition.datum.strip():
                result = prompting.NO_DETERMINADO
                anomalies.append({"type": ANOMALY_CONDITION_NO_DATUM, "condition": index})
            elif condition.result == prompting.CUMPLE and _says_not_applicable(condition.datum):
                result = prompting.NO_DETERMINADO
                anomalies.append({"type": ANOMALY_CONDITION_NOT_APPLICABLE, "condition": index})
            elif found is None:
                by_datum = _cite_by_datum(condition.datum, evidence)
                if by_datum is None:
                    result = prompting.NO_DETERMINADO
                    anomalies.append({"type": ANOMALY_CONDITION_NO_CITATION,
                                      "condition": index})
                else:
                    found = evidence[by_datum]
                    anomalies.append({"type": ANOMALY_CONDITION_CITED_BY_DATUM,
                                      "condition": index, "cita": by_datum})
        cite = None
        if found is not None:
            kind, item = found
            cite = ({"tipo": "oferta", "documento": item.document.title, "pagina": item.page,
                     "texto": item.text} if kind == "oferta"
                    else {"tipo": "portal", "texto": item.text})
        effective.append(replace(condition, result=result))
        record = {"condicion": condition.text, "dato": condition.datum,
                  "resultado": result, "resultado_modelo": condition.result, "cita": cite}
        if cite is None and condition.cite in unlocated:
            record["cita_no_ubicada"] = True
        records.append(record)
    return effective, records


def _group_result(ctx, pair, group_index, pieces, relevance_note, sheet=False):
    """Pide un grupo (con un reintento si hace falta) y devuelve su `GroupResult`. Con `sheet=True`
    (T-507, REQ-258, REQ-259; ADR-0111) los documentos son solo las hojas de compliance y el pedido
    lleva la instrucción `hoja`, sin Portal, sin respuestas de la Comisión y sin normas."""
    docs_text, doc_map = prompting.render_documents(pieces)
    if sheet:
        answers_text, norms_text, portal_text = "", "", ""
        answer_map, norm_map, portal_map = {}, {}, {}
    else:
        answers_text, answer_map = prompting.render_answers(pair.answers)
        norms_text, norm_map = prompting.render_norms(pair.norms)
        portal_text, portal_map = ctx.portal_block()
    support_map = {**answer_map, **norm_map}
    schema = prompting.evaluation_schema(list(doc_map), list(support_map), list(portal_map))
    prompt_name = "hoja" if sheet else "evaluacion"
    system = prompting.load_prompt(prompt_name)
    instruction = prompting.prompt_record(prompt_name)
    requirement_block = pair.text.render()
    pieces_record = [p.record() for p in pieces]
    if relevance_note:
        pieces_record.append(relevance_note)

    # T-261: la salida que se reserva en el contexto (con el razonamiento de la lectura, si está
    # encendido) y la cuenta del pedido armado antes de mandarlo.
    output = sizing.reserved_output(prompting.evaluation_max_tokens(), "evaluation")
    correction, previous, previous_output = "", None, ""
    for attempt in range(2):
        messages = prompting.build_evaluation_messages(
            system, docs_text, answers_text, norms_text, requirement_block, correction,
            portal_text=portal_text, previous=previous_output)
        fits, tokens = sizing.request_fits(messages, output)
        if not fits and attempt == 0:
            # No se manda: el grupo se parte (`_read_group`).
            raise RequestTooLong(tokens, output)
        if not fits:
            # El reintento suma la salida anterior y la corrección: si no entra, no se hace y
            # queda lo del primer pedido.
            pair.anomalies.append({"type": ANOMALY_RETRY_TOO_LONG,
                                   "requirement": pair.requirement.number, "step": previous,
                                   "tokens": tokens, "output": output,
                                   "context": settings.GENERATION_BATCH_CONTEXT_TOKENS})
            break
        step = StepData(Purpose.GRUPO, pair.requirement, group_index=group_index,
                        documents=pieces_record, retry_of=previous)
        position = ctx.add(step)
        if not sheet:
            # P6: con la hoja no se mandó ninguna norma.
            pair.norms_given = True
        try:
            result = _generate(messages, schema, step, ctx,
                               max_tokens=prompting.evaluation_max_tokens(),
                               reasoning_step="evaluation")
        except InputTooLongError as error:
            # El motor lo rechazó aunque la cuenta diera que entraba: queda el pedido que no
            # salió (P6) y se trata como uno que no entra.
            step.request = generation.build_batch_request(
                messages, schema, prompting.evaluation_max_tokens(), "evaluation")
            step.anomalies.append({"type": ANOMALY_TOO_LONG, "message": str(error),
                                   "tokens": tokens, "output": output})
            pair.anomalies.append({"type": ANOMALY_TOO_LONG,
                                   "requirement": pair.requirement.number, "step": position,
                                   "message": str(error)})
            if attempt == 0:
                raise RequestTooLong(None, output, str(error)) from error
            break
        problem, evaluation, located, backed, data_located = None, None, [], None, []
        unlocated_numbers = set()
        portal_cited, evidence, unlocated = [], {}, []
        effective, records, derived, unsupported = [], [], None, False
        try:
            evaluation = prompting.parse_evaluation(
                result.content, list(doc_map), list(support_map))
        except prompting.InvalidOutput as error:
            step.anomalies.append({"type": error.kind, "message": str(error)})
            step.parsed = {"instruccion": instruction}
            problem = prompting.ANOMALY_INVALID_OUTPUT
        else:
            used = {c.span for c in located}
            for number, (alias, quote) in enumerate(evaluation.citations, start=1):
                piece = doc_map.get(alias)
                if piece is None:
                    datum = portal_map.get(alias)
                    if datum is not None:
                        # T-235: una cita del Portal. El texto lo escribe el sistema desde las
                        # columnas (`Datum.citation()`), nunca el modelo.
                        if datum not in portal_cited:
                            portal_cited.append(datum)
                        evidence[number] = ("portal", datum)
                    else:
                        step.anomalies.append({"type": ANOMALY_UNKNOWN_ALIAS, "alias": alias})
                        unlocated_numbers.add(number)
                    continue
                others = [p.doc for p in pieces if p is not piece]
                found = citing.locate_quote(piece.doc, quote, ctx.finder, used,
                                            step.anomalies, others=others, expand=True)
                if found is not None:
                    located.append(found)
                    used.add(found.span)
                    evidence[number] = ("oferta", found)
                    continue
                same = _repeated_citation(piece, quote, ctx, others, located, step.anomalies)
                if same is not None:
                    # T-285 (H-285-2): la cita repite una ya ubicada (al ampliarse a la oración
                    # da el mismo tramo): es esa misma cita, y la condición que la nombra la toma.
                    evidence[number] = ("oferta", same)
                    continue
                unlocated.append(quote)
                unlocated_numbers.add(number)
            for alias, quote in evaluation.data:
                # `datos`: texto literal con el monto o el CUIT; se ubica como cualquier cita
                # y solo lo que se ubicó se compara con el Portal (REQ-062).
                piece = doc_map.get(alias)
                if piece is None:
                    step.anomalies.append({"type": ANOMALY_UNKNOWN_ALIAS, "alias": alias})
                    continue
                found = citing.locate_quote(piece.doc, quote, ctx.finder,
                                            {c.span for c in data_located}, step.anomalies,
                                            others=[p.doc for p in pieces if p is not piece])
                if found is not None:
                    data_located.append(found)
            if evaluation.unreadable:
                # El alias `ilegible` se comprueba contra el informe de lectura (REQ-064).
                piece = doc_map.get(evaluation.unreadable)
                backed = None if piece is None else unreadable.resolve(
                    piece, ctx.offer_text.unread)
                if backed is None:
                    step.anomalies.append({"type": ANOMALY_UNREADABLE_NOT_BACKED,
                                           "alias": evaluation.unreadable})
            # T-237 (REQ-104): el resultado del grupo sale de las condiciones, cada una con su
            # dato y su cita ubicada; sin condiciones (salida anterior a `evaluacion-v6`) vale el
            # que escribió el modelo.
            effective, records = _check_conditions(
                evaluation.conditions, evidence, len(evaluation.citations), step.anomalies,
                unlocated_numbers)
            by_conditions = prompting.derive_result(effective)
            # El más conservador entre el que dijo el modelo y el de sus condiciones (D-237-2).
            derived = prompting.reconcile_result(evaluation.result, by_conditions)
            if derived != evaluation.result:
                step.anomalies.append({"type": ANOMALY_RESULT_DERIVED,
                                       "modelo": evaluation.result, "derivado": derived})
            unsupported = (derived == prompting.NO_DETERMINADO
                           and by_conditions in (prompting.CUMPLE, prompting.NO_CUMPLE))
            if unsupported:
                step.anomalies.append({"type": ANOMALY_RESULT_CONTRADICTED,
                                       "modelo": evaluation.result, "condiciones": by_conditions})
            step.parsed = {**evaluation.as_json(conditions=records),
                           "resultado_derivado": derived,
                           "instruccion": instruction,
                           "citas_ubicadas": [{"documento": c.document.pk, "pagina": c.page,
                                               "inicio": c.char_start, "fin": c.char_end,
                                               "fragmento_inicio": c.fragment_start,
                                               "fragmento_fin": c.fragment_end}
                                              for c in located],
                           "citas_portal": [{"item": d.item, "tipo": d.kind, "texto": d.text}
                                            for d in portal_cited],
                           "datos_ubicados": [{"documento": c.document.pk, "pagina": c.page,
                                               "inicio": c.char_start, "fin": c.char_end}
                                              for c in data_located]}
            # T-285 (D-283-6, d): si ninguna condición tiene nada (`no_consta`) y el modelo no dijo «no
            # cumple», no hay una conclusión que citar: el «cumple» del modelo sobre lo que la oferta no
            # dice es la ausencia que verifica `absence.py` con los documentos leídos.
            nothing = derived == prompting.NO_CONSTA and evaluation.result != prompting.NO_CUMPLE
            if ({evaluation.result, derived} & {prompting.CUMPLE, prompting.NO_CUMPLE}
                    and not nothing and not located and not portal_cited):
                step.anomalies.append({"type": prompting.ANOMALY_NO_CITATION})
                problem = prompting.ANOMALY_NO_CITATION
        pair.anomalies.extend({**a, "requirement": pair.requirement.number, "step": position}
                              for a in step.anomalies)
        if problem is None:
            break
        if attempt == 0:
            # El reintento le muestra su respuesta anterior y la cita que no se ubicó.
            correction = prompting.correction_for(problem, unlocated)
            previous_output = result.content
            previous = position

    known = {c.span for c in pair.datos}
    pair.datos.extend(c for c in data_located if c.span not in known)
    if problem == prompting.ANOMALY_INVALID_OUTPUT:
        return combine.GroupResult(group_index, prompting.NO_DETERMINADO, doubt=combine.DOUBT,
                                   explanation="El modelo no devolvió una salida válida.")
    pair.conditions[group_index] = records
    pair.option_use[group_index] = evaluation.option_use
    supports = [support_map[a] for a in evaluation.supports]
    if problem == prompting.ANOMALY_NO_CITATION:
        return combine.GroupResult(
            group_index, prompting.NO_DETERMINADO, doubt=combine.NO_CITATION,
            exigence=evaluation.exigence, supports=supports,
            explanation=evaluation.explanation, question=evaluation.question,
            external=evaluation.external, unreadable=backed, found=True,
            option_use=evaluation.option_use)
    explanation, question, doubt = evaluation.explanation, evaluation.question, combine.DOUBT
    lost = {c.cite for c in effective
            if c.result in (prompting.NO_DETERMINADO, prompting.NO_CONSTA)
            and c.cite in unlocated_numbers}
    note = prompting.missing_note(effective, unlocated=lost)
    if derived == prompting.NO_DETERMINADO and note and not evaluation.external:
        # «No determinado» dice qué condición no se pudo determinar (REQ-104) y se lo pregunta a
        # la Comisión (REQ-105): falta el dato de una condición, que no es una duda sin razón.
        # Con partes de la oferta sin leer vale lo de `combine`: la duda pasa a lectura incompleta.
        doubt = (combine.DOUBT if ctx.offer_text.without_reading
                 or _relevant_unread(ctx, pair) else combine.NO_DATA)
        if note not in explanation:
            explanation = f"{explanation} {note}".strip()
        if not question or combine.addresses_offeror(question):
            question = prompting.missing_question(effective, unlocated=lost)
    if unsupported and not evaluation.external:
        # El modelo y sus condiciones no concluyen lo mismo: no se da por concluido (D-237-2).
        explanation = (f"{explanation} El resultado que propuso el modelo («{evaluation.result}») "
                       "no coincide con el de sus condiciones: el sistema no lo da por "
                       "concluido.").strip()
        if not question or combine.addresses_offeror(question):
            question = ("¿Cómo resuelve la Comisión este requisito? El resultado que propuso el "
                        "modelo no coincide con el de sus condiciones.")
    portal_record = [] if derived == prompting.NO_CONSTA else [
        d.citation() for d in portal_cited]
    if (derived == prompting.NO_CUMPLE
            and pair.requirement.category == RequirementClass.TECNICO
            and not combine.clause_supported(evaluation.clause, pair.text.text)):
        pair.anomalies.append({"type": ANOMALY_NO_CLAUSE, "requirement": pair.requirement.number,
                               "group": group_index})
        return combine.GroupResult(
            group_index, prompting.NO_DETERMINADO, doubt=combine.NO_DATA,
            exigence=evaluation.exigence, citations=located, supports=supports,
            explanation=f"{explanation} {combine.NO_CLAUSE_NOTE}".strip(),
            question=(question if question and not combine.asks_the_offeror(question)
                      else NO_CLAUSE_QUESTION),
            external=evaluation.external, unreadable=backed, found=True,
            option_use=evaluation.option_use)
    keep = [] if derived == prompting.NO_CONSTA else located
    # T-285 (D-283-5): un «no consta» que ubicó un texto de la oferta o del Portal, o sobre el que el
    # modelo concluyó, no muestra que el documento falte (`combine`, regla 5).
    found = bool(located or portal_cited
                 or evaluation.result in (prompting.CUMPLE, prompting.NO_CUMPLE))
    return combine.GroupResult(
        group_index, derived,
        doubt=doubt if derived == prompting.NO_DETERMINADO else "",
        exigence=evaluation.exigence, citations=keep, supports=supports,
        explanation=explanation, question=question,
        external=evaluation.external, unreadable=backed, portal=portal_record,
        found=found, seen=list(located) if derived == prompting.NO_CONSTA else [],
        option_use=evaluation.option_use)


def _relevant_unread(ctx, pair):
    """Las páginas sin leer de la oferta que podían responder el requisito del par (REQ-208 a)."""
    return reach.relevant(pair.requirement.category, pair.text.text, ctx.offer_text.unread,
                          reach.kinds_of(ctx.offer_text.documents))


def _read_pair(ctx, pair):
    """Lee los grupos que le tocan al requisito y deja `pair.combined` sin el contraste. Un pedido
    que no responde en ningún intento deja solo este par sin evaluar (REQ-211)."""
    try:
        _read_pair_groups(ctx, pair)
    except RequestUnanswered as error:
        _not_evaluated(ctx, pair, error, "lectura")


def _read_pair_groups(ctx, pair):
    started = ctx.clock()
    offer_text = ctx.offer_text
    if not pair.text.quotes:
        pair.anomalies.append({"type": ANOMALY_NO_QUOTE, "requirement": pair.requirement.number})
        pair.combined = combine.Combined(
            outcome=combine.OUT_NO_DETERMINADO, doubt=combine.DOUBT,
            explanation=NO_QUOTE_NOTE, question=NO_QUOTE_QUESTION, ask=True,
            unread_warning=offer_text.has_unread)
        return
    budget = _pair_budget(ctx, pair)
    if budget <= 0:
        # Ni sin documentos entra el pedido (T-261): no se pide nada y el requisito sigue.
        pair.anomalies.append({"type": ANOMALY_TOO_LONG, "requirement": pair.requirement.number,
                               "budget": budget,
                               "context": settings.GENERATION_BATCH_CONTEXT_TOKENS})
        pair.combined = combine.Combined(
            outcome=combine.OUT_NO_DETERMINADO, doubt=combine.INCOMPLETE,
            explanation=TOO_LONG_NOTE, unread_warning=True, ask=True)
        pair.seconds = ctx.clock() - started
        return
    sheet = externals.sheet_pieces(offer_text, pair)
    if sheet is not None:
        # REQ-258, REQ-259 (ADR-0111): el punto externo con la hoja leída se lee solo con la hoja.
        _read_sheet(ctx, pair, sheet, budget, started)
        return
    plan, note = _plan_for(ctx, pair, budget)
    if plan.unread_groups:
        pair.anomalies.append({"type": ANOMALY_UNREAD_GROUPS,
                               "requirement": pair.requirement.number,
                               "groups": plan.unread_groups})
    too_long = 0
    for index, pieces in enumerate(plan.groups):
        if len(plan.groups) > 1:
            ctx.report(f"Leyendo el requisito {pair.requirement.number}: grupo de documentos "
                       f"{index + 1} de {len(plan.groups)}", ctx.read_done, ctx.total)
        too_long += _read_group(ctx, pair, pieces, note if index == 0 else None, budget)
    pair.external_flagged = any(group.external for group in pair.groups)
    if pair.external_flagged and not externals.match(
            getattr(pair.text, "context", None) or pair.text.text):
        # REQ-237: el catálogo no conoce el requisito: la marca del modelo es solo una nota y el
        # punto sigue su lectura (con su contraste). `external_flagged` no cambia: la puerta de la
        # salida externa lo sigue leyendo.
        for group in pair.groups:
            group.external = False
    if externals.remedied(ctx.offer, pair.requirement):
        # La Comisión ya subió la hoja: es un documento más y se evalúa por lectura (REQ-063).
        for group in pair.groups:
            group.external = False
    pair.combined = combine.combine(
        pair.groups, unread=offer_text.unread, without_reading=offer_text.without_reading,
        unread_groups=plan.unread_groups + too_long,
        condition=pair.condition.condition.text if pair.condition is not None else "",
        relevant_unread=_relevant_unread(ctx, pair))
    if too_long and TOO_LONG_NOTE not in pair.combined.explanation:
        pair.combined = replace(pair.combined, explanation=(
            f"{pair.combined.explanation} {TOO_LONG_NOTE}".strip()))
    pair.seconds = ctx.clock() - started


def _sheet_within(entries, budget):
    """Las piezas de las hojas `entries` (`DocumentText` con lectura) dentro de `budget`: el documento
    entero si entra y, si no, ventanas de ese tope, como en `_within`."""
    pieces = []
    for entry in entries:
        if entry.tokens <= budget:
            pieces.append(documents.Piece(entry, entry.tokens))
            continue
        for part in sizing.windows(entry.page_tokens, budget):
            pieces.append(_window(entry, part[0] + 1, part[-1] + 1))
    return pieces


def _read_sheet(ctx, pair, pieces, budget, started):
    """T-507 (REQ-258, REQ-259, REQ-260, REQ-261; ADR-0111): lee el punto externo con la hoja de
    compliance de la oferta en pedidos cuyos únicos documentos son las hojas (`hoja-v1`), con la misma
    ubicación de citas y el mismo resultado por condición de siempre. Los demás documentos de la oferta no
    entran: ni el reparto de su lectura ni lo que declaren cambian el resultado. La unión no cuenta lo que
    no son las hojas: las páginas sin leer y los documentos sin lectura son los de las hojas."""
    offer_text = ctx.offer_text
    entries = externals.sheet_documents(offer_text)
    readable = [entry for entry in entries if entry.reading is not None]
    ids = {entry.document.pk for entry in entries}
    if not all(piece.tokens <= budget for piece in pieces):
        pieces = _sheet_within(readable, budget)
    sheet_text = replace(
        offer_text, documents=entries, pieces=pieces, budget=budget,
        unread=[page for page in offer_text.unread if page["document"] in ids],
        without_reading=[pk for pk in offer_text.without_reading if pk in ids])
    plan = documents.plan_groups(sheet_text, budget=budget)
    if plan.unread_groups:
        pair.anomalies.append({"type": ANOMALY_UNREAD_GROUPS,
                               "requirement": pair.requirement.number,
                               "groups": plan.unread_groups})
    too_long = 0
    for index, group in enumerate(plan.groups):
        if len(plan.groups) > 1:
            ctx.report(f"Leyendo el requisito {pair.requirement.number}: grupo de la hoja de "
                       f"compliance {index + 1} de {len(plan.groups)}", ctx.read_done, ctx.total)
        too_long += _read_group(ctx, pair, group, None, budget, sheet=True)
    pair.external_flagged = any(group.external for group in pair.groups)
    for group in pair.groups:
        # El campo `externo` no decide nada con la hoja delante (como cuando la hoja ya está subida).
        group.external = False
    pair.sheet_read = True
    pair.combined = combine.combine(
        pair.groups, unread=sheet_text.unread, without_reading=sheet_text.without_reading,
        unread_groups=plan.unread_groups + too_long,
        condition=pair.condition.condition.text if pair.condition is not None else "",
        relevant_unread=list(sheet_text.unread))
    if too_long and TOO_LONG_NOTE not in pair.combined.explanation:
        pair.combined = replace(pair.combined, explanation=(
            f"{pair.combined.explanation} {TOO_LONG_NOTE}".strip()))
    # P6: qué hojas se leyeron y con qué instrucción (sin `regla`: no cambia cómo tratan el punto el
    # verificador, la consistencia ni la barrera de las reglas).
    pair.combined = replace(pair.combined, facts={
        **pair.combined.facts,
        "hoja_compliance": {"documentos": [entry.document.pk for entry in readable],
                            "instruccion": settings.ASSESSMENT_PROMPT_VERSIONS["hoja"]}})
    pair.seconds = ctx.clock() - started


def _read_group(ctx, pair, pieces, note, budget, splits=0, sheet=False):
    """Lee un grupo y suma su resultado a `pair.groups`. Si su pedido no entra en el contexto
    (T-261), lo parte en dos y lee cada mitad, hasta `sizing.MAX_SPLITS` veces; lo que ni así
    entra queda como un grupo «no determinado» por lectura incompleta, con su anomalía (P6).
    Devuelve cuántas partes quedaron sin leer."""
    index = len(pair.groups)
    try:
        pair.groups.append(_group_result(ctx, pair, index, pieces, note, sheet=sheet))
        return 0
    except RequestTooLong as error:
        tokens, output = error.tokens, error.output
    record = {"requirement": pair.requirement.number, "group": index, "tokens": tokens,
              "output": output, "context": settings.GENERATION_BATCH_CONTEXT_TOKENS,
              "budget": budget, "documents": [p.record() for p in pieces], "splits": splits}
    halves = _halves(pieces) if splits < sizing.MAX_SPLITS else None
    if halves:
        pair.anomalies.append({"type": ANOMALY_SPLIT, **record})
        return sum(_read_group(ctx, pair, half, note if number == 0 else None, budget,
                               splits + 1, sheet=sheet) for number, half in enumerate(halves))
    pair.anomalies.append({"type": ANOMALY_TOO_LONG, **record})
    pair.groups.append(combine.GroupResult(
        index, prompting.NO_DETERMINADO, doubt=combine.INCOMPLETE, explanation=TOO_LONG_NOTE))
    return 1


# --- La condición del pliego (REQ-205; ADR-0087; T-394) ---------------------------------------------


def _condition_budget(ctx, text):
    """El tope de tokens de los documentos de un grupo para el pedido de la condición: lo que entra en
    el contexto del motor de lotes después de la instrucción, el Portal, la condición y la salida."""
    portal_text, _ = ctx.portal_block()
    own = f"Condición del pliego:\n<<<{text}>>>\n\n{prompting.CONDITION_CLOSING}"
    fixed = (generation.count_tokens_batch(prompting.load_prompt("condicion"))
             + (generation.count_tokens_batch(portal_text) if portal_text else 0)
             + generation.count_tokens_batch(own))
    return sizing.documents_budget(
        fixed, sizing.reserved_output(settings.ASSESSMENT_MAX_OUTPUT_TOKENS))


def _condition_plan(ctx, text, budget):
    """Los grupos de documentos con que se comprueba la condición: los mismos de la lectura (`documents.
    plan_groups`). Si la oferta entera entra en el tope, el grupo único de siempre; si no, los
    documentos se ordenan por su relevancia para el texto de la condición."""
    offer_text = ctx.offer_text
    if offer_text.tokens <= budget:
        if ctx.single_plan is None:
            ctx.single_plan = documents.plan_groups(offer_text)
        return ctx.single_plan
    offer_text = _within(ctx, budget)
    scores, _ = documents.relevance(offer_text, text)
    return documents.plan_groups(offer_text, scores, budget=budget)


def _located_quote(found):
    return {"tipo": "oferta", "documento": found.document.title, "documento_id": found.document.pk,
            "pagina": found.page, "inicio": found.char_start, "fin": found.char_end,
            "texto": found.text}


def _condition_quotes(ctx, parsed, doc_map, portal_map, pieces, anomalies):
    """Las citas de la condición que el sistema ubicó: `(citas ubicadas, citas del Portal, cuántas
    no se ubicaron)`. El texto de una cita de la oferta es el recorte literal del archivo, no lo que
    escribió el modelo; el de una del Portal lo escribe el sistema (P3)."""
    located, quotes, unlocated = [], [], 0
    used = set()
    for alias, quote in parsed.citations:
        piece = doc_map.get(alias)
        if piece is None:
            datum = portal_map.get(alias)
            if datum is None:
                anomalies.append({"type": ANOMALY_UNKNOWN_ALIAS, "alias": alias})
                unlocated += 1
            else:
                quotes.append({"tipo": "portal", "texto": datum.text, "item": datum.item,
                               "clase": datum.kind})
            continue
        found = citing.locate_quote(piece.doc, quote, ctx.finder, used, anomalies,
                                    others=[p.doc for p in pieces if p is not piece], expand=True)
        if found is None:
            unlocated += 1
            continue
        used.add(found.span)
        located.append(found)
        quotes.append(_located_quote(found))
    return located, quotes, unlocated


def _condition_request(ctx, entry, pieces, index):
    """Pide un grupo para la condición (con un reintento si la salida no tiene la forma pedida) y
    devuelve su `GroupAnswer`. Si el pedido no entra en el contexto, lanza `RequestTooLong` y el grupo
    se parte (`_condition_group`). Un pedido que no responde lanza `RequestUnanswered`."""
    cond = entry.condition
    docs_text, doc_map = prompting.render_documents(pieces)
    portal_text, portal_map = ctx.portal_block()
    schema = prompting.condition_check_schema(list(doc_map), list(portal_map))
    system = prompting.load_prompt("condicion")
    instruction = prompting.prompt_record("condicion")
    numbers = [p.requirement.number for p in entry.pairs]
    output = sizing.reserved_output(settings.ASSESSMENT_MAX_OUTPUT_TOKENS)
    pieces_record = [p.record() for p in pieces]
    answer = tender_condition.GroupAnswer(index)
    correction, previous_output, previous = "", "", None
    for attempt in range(2):
        messages = prompting.build_condition_messages(
            system, docs_text, portal_text, cond.text, correction, previous_output)
        fits, tokens = sizing.request_fits(messages, output)
        if not fits and attempt == 0:
            raise RequestTooLong(tokens, output)
        if not fits:
            break   # el reintento no entra: queda la salida inválida del primero
        step = StepData(Purpose.CONDICION, None, group_index=index, documents=pieces_record,
                        retry_of=previous)
        position = ctx.add(step)
        answer.steps.append(position)
        try:
            result = _generate(messages, schema, step, ctx,
                               max_tokens=settings.ASSESSMENT_MAX_OUTPUT_TOKENS)
        except InputTooLongError as error:
            step.request = generation.build_batch_request(
                messages, schema, settings.ASSESSMENT_MAX_OUTPUT_TOKENS, None)
            step.anomalies.append({"type": ANOMALY_TOO_LONG, "message": str(error),
                                   "tokens": tokens, "output": output})
            ctx.condition_anomalies.append({**step.anomalies[-1], "condicion": cond.text,
                                            "requisitos": numbers, "step": position})
            if attempt == 0:
                raise RequestTooLong(None, output, str(error)) from error
            break
        try:
            parsed = prompting.parse_condition(result.content)
        except prompting.InvalidOutput as error:
            step.anomalies.append({"type": error.kind, "message": str(error)})
            step.parsed = {"instruccion": instruction, "condicion": cond.text,
                           "requisitos": numbers}
            ctx.condition_anomalies.append({**step.anomalies[-1], "condicion": cond.text,
                                            "requisitos": numbers, "step": position})
            correction = prompting.correction_for(prompting.ANOMALY_INVALID_OUTPUT)
            previous_output, previous = result.content, position
            continue
        _, quotes, unlocated = _condition_quotes(
            ctx, parsed, doc_map, portal_map, pieces, step.anomalies)
        answer.raw, answer.wrote, answer.quotes = parsed.answer, len(parsed.citations), quotes
        answer.explanation = parsed.explanation
        answer.effective = tender_condition.effective_answer(parsed.answer, quotes)
        if parsed.answer == "si" and not quotes:
            step.anomalies.append({"type": tender_condition.ANOMALY_YES_WITHOUT_QUOTE})
        elif parsed.answer == "no" and not quotes:
            step.anomalies.append({"type": tender_condition.ANOMALY_NO_WITHOUT_QUOTE})
        step.parsed = {**parsed.as_json(), "se_da_efectivo": answer.effective,
                       "instruccion": instruction, "condicion": cond.text,
                       "origen": cond.origin, "requisitos": numbers, "citas_ubicadas": quotes,
                       "citas_sin_ubicar": unlocated}
        ctx.condition_anomalies.extend(
            {**a, "condicion": cond.text, "requisitos": numbers, "step": position}
            for a in step.anomalies)
        return answer
    answer.problem = prompting.ANOMALY_INVALID_OUTPUT
    return answer


def _condition_group(ctx, entry, pieces, answers, splits=0):
    """Lee un grupo para la condición y suma su `GroupAnswer` a `answers`. Si su pedido no entra en el
    contexto, lo parte en dos (hasta `sizing.MAX_SPLITS` veces), como la lectura de un requisito; lo
    que ni así entra queda sin leer. Devuelve cuántas partes quedaron sin leer."""
    try:
        answers.append(_condition_request(ctx, entry, pieces, len(answers)))
        return 0
    except RequestTooLong as error:
        tokens, output = error.tokens, error.output
    record = {"condicion": entry.condition.text, "tokens": tokens, "output": output,
              "context": settings.GENERATION_BATCH_CONTEXT_TOKENS, "splits": splits,
              "documents": [p.record() for p in pieces]}
    halves = _halves(pieces) if splits < sizing.MAX_SPLITS else None
    if halves:
        ctx.condition_anomalies.append({"type": ANOMALY_SPLIT, **record})
        return sum(_condition_group(ctx, entry, half, answers, splits + 1) for half in halves)
    ctx.condition_anomalies.append({"type": ANOMALY_TOO_LONG, **record})
    return 1


def _condition_verdict(ctx, entry):
    """La respuesta del paso para una condición: el Portal si responde sin el modelo (la cotización
    parcial); si no, un pedido por grupo de documentos de la oferta. Un pedido que no responde deja la
    condición como «no se sabe» y el resto de la oferta sigue (REQ-211); tres seguidos cortan la
    oferta como siempre."""
    cond = entry.condition
    titles = criteria.documents_read(ctx)
    if cond.option == tender_condition.PORTAL_OPTION:
        return tender_condition.portal_verdict(cond, ctx.offer, documents=titles)
    budget = _condition_budget(ctx, cond.text)
    if budget <= 0:
        return tender_condition.Verdict(cond, tender_condition.ANSWER_UNKNOWN, "", "no_entra",
                                        documents=titles)
    started = len(ctx.steps)
    plan = _condition_plan(ctx, cond.text, budget)
    answers, unread = [], plan.unread_groups
    for pieces in plan.groups:
        try:
            unread += _condition_group(ctx, entry, pieces, answers)
        except RequestUnanswered as error:
            _count_unanswered(ctx, error)
            answers.append(tender_condition.GroupAnswer(
                len(answers), problem="sin_respuesta", steps=list(error.positions)))
            ctx.condition_anomalies.append({
                "type": tender_condition.ANOMALY_UNANSWERED, "condicion": cond.text,
                "requisitos": [p.requirement.number for p in entry.pairs],
                "attempts": error.attempts, "reason": error.cause.reason, "steps": error.positions})
            break
    if plan.unread_groups:
        ctx.condition_anomalies.append({"type": ANOMALY_UNREAD_GROUPS, "condicion": cond.text,
                                        "groups": plan.unread_groups})
    offer_text = ctx.offer_text
    complete = not (offer_text.unread or offer_text.without_reading or unread)
    return tender_condition.verdict_of(
        cond, answers, complete=complete, documents=titles, requests=len(ctx.steps) - started,
        instruction=prompting.prompt_record("condicion"))


def _verify_conditions(ctx, pairs):
    """El paso de la condición (REQ-205): antes de leer los requisitos, comprueba una vez cada condición
    distinta de los requisitos condicionales y deja la respuesta en cada par que depende de ella."""
    found = tender_condition.collect(pairs)
    for number, entry in enumerate(found.values(), start=1):
        ctx.report(f"Comprobando las condiciones del pliego en la oferta ({number} de "
                   f"{len(found)})", number - 1, len(found))
        verdict = _condition_verdict(ctx, entry)
        for pair in entry.pairs:
            pair.condition = verdict


# --- La ausencia propuesta y revisada (REQ-207; ADR-0089; T-395) -----------------------------------


def _absence_proposal(ctx, pair, proposals):
    """La propuesta de ausencia del requisito (`ausencia-v1`): se pide una vez por requisito y por
    pedido de evaluación (`proposals`, que `execute` comparte entre las ofertas) y se reutiliza para las
    demás ofertas con el paso de origen registrado. El modelo ve solo el requisito, sin documentos; el
    sistema comprueba que su cita sea literal (`absence.proposal_of`). Un pedido que no responde lanza
    `RequestUnanswered` y no se guarda (la próxima oferta lo vuelve a pedir)."""
    key = pair.requirement.pk
    if key in proposals:
        return proposals[key]
    system = prompting.load_prompt("ausencia")
    instruction = prompting.prompt_record("ausencia")
    schema = prompting.absence_schema()
    block = pair.text.render()
    output = sizing.reserved_output(settings.ASSESSMENT_MAX_OUTPUT_TOKENS)
    number = pair.requirement.number
    correction, previous_output, previous, position = "", "", None, None
    proposal, made = None, []
    for attempt in range(2):
        messages = prompting.build_absence_messages(system, block, correction, previous_output)
        if not sizing.request_fits(messages, output)[0]:
            break
        step = StepData(Purpose.AUSENCIA, pair.requirement, retry_of=previous)
        position = ctx.add(step)
        made.append(position)
        origin = {"oferta": ctx.offer.pk, "numero": ctx.offer.number, "paso": position}
        try:
            result = _generate(messages, schema, step, ctx,
                               max_tokens=settings.ASSESSMENT_MAX_OUTPUT_TOKENS)
        except InputTooLongError as error:
            step.anomalies.append({"type": ANOMALY_TOO_LONG, "message": str(error)})
            break
        try:
            parsed = prompting.parse_absence(result.content)
        except prompting.InvalidOutput as error:
            step.anomalies.append({"type": error.kind, "message": str(error)})
            step.parsed = {"instruccion": instruction, "requisito": number}
            correction = prompting.correction_for(prompting.ANOMALY_INVALID_OUTPUT)
            previous_output, previous = result.content, position
            continue
        proposal = absence.proposal_of(number, pair.text.text, parsed, origin=origin,
                                       instruction=instruction)
        step.parsed = {**parsed.as_json(), "instruccion": instruction, "requisito": number,
                       "hay_propuesta": proposal.valid, "problema": proposal.problem}
        if proposal.problem == absence.NO_PROPOSAL_QUOTE:
            step.anomalies.append({"type": absence.ANOMALY_QUOTE_NOT_LITERAL})
        break
    if proposal is None:
        proposal = absence.failed_proposal(
            number, absence.NO_PROPOSAL_INVALID, instruction=instruction,
            origin={"oferta": ctx.offer.pk, "numero": ctx.offer.number, "paso": position}
            if position is not None else {})
    for at in made:
        pair.anomalies.extend({**a, "requirement": number, "step": at}
                              for a in ctx.steps[at].anomalies)
    proposals[key] = proposal
    return proposal


def _absence_review_budget(ctx, pair, reason, block=None):
    """El tope de tokens de los documentos del grupo de la revisión: lo que entra en el contexto del
    motor de lotes después de la instrucción, el Portal, el requisito con su punto, el motivo y la
    salida."""
    portal_text, _ = ctx.portal_block()
    own = "\n\n".join((block or pair.text.render(), reason, prompting.ABSENCE_REVIEW_CLOSING))
    fixed = (generation.count_tokens_batch(prompting.load_prompt("ausencia_revision"))
             + (generation.count_tokens_batch(portal_text) if portal_text else 0)
             + generation.count_tokens_batch(own))
    return sizing.documents_budget(
        fixed, sizing.reserved_output(settings.ASSESSMENT_MAX_OUTPUT_TOKENS))


def _absence_review(ctx, pair, proposal, block=None):
    """La revisión de un candidato (`ausencia-revision-v1`): lee el primer grupo de documentos por
    relevancia para el requisito (`_plan_for`) y dice si algo lo contradice; el sistema ubica sus
    citas en los archivos. Con un grupo que no entra o con un pedido sin salida válida, la revisión
    queda con su problema y la ausencia no se confirma. Un pedido que no responde lanza
    `RequestUnanswered`."""
    budget = _absence_review_budget(ctx, pair, proposal.reason, block)
    instruction = prompting.prompt_record("ausencia_revision")
    if budget <= 0:
        return absence.Review(problem=absence.REVIEW_TOO_LONG, instruction=instruction)
    plan, _ = _plan_for(ctx, pair, budget)
    if not plan.groups:
        return absence.Review(problem=absence.REVIEW_NO_READING, instruction=instruction)
    pieces = plan.groups[0]
    docs_text, doc_map = prompting.render_documents(pieces)
    portal_text, portal_map = ctx.portal_block()
    schema = prompting.absence_review_schema(list(doc_map), list(portal_map))
    system = prompting.load_prompt("ausencia_revision")
    block = block or pair.text.render()
    output = sizing.reserved_output(settings.ASSESSMENT_MAX_OUTPUT_TOKENS)
    pieces_record = [p.record() for p in pieces]
    titles = list(dict.fromkeys(p.doc.document.title for p in pieces))
    review = absence.Review(documents=titles, instruction=instruction)
    number = pair.requirement.number
    correction, previous_output, previous = "", "", None
    for attempt in range(2):
        messages = prompting.build_absence_review_messages(
            system, docs_text, portal_text, block, proposal.reason, correction, previous_output)
        fits, tokens = sizing.request_fits(messages, output)
        if not fits:
            if attempt == 0:
                review.problem = absence.REVIEW_TOO_LONG
            break   # el reintento no entra: queda la salida inválida del primero
        step = StepData(Purpose.REV_AUSENCIA, pair.requirement, group_index=0,
                        documents=pieces_record, retry_of=previous)
        position = ctx.add(step)
        review.steps.append(position)
        try:
            result = _generate(messages, schema, step, ctx,
                               max_tokens=settings.ASSESSMENT_MAX_OUTPUT_TOKENS)
        except InputTooLongError as error:
            step.request = generation.build_batch_request(
                messages, schema, settings.ASSESSMENT_MAX_OUTPUT_TOKENS, None)
            step.anomalies.append({"type": ANOMALY_TOO_LONG, "message": str(error),
                                   "tokens": tokens, "output": output})
            pair.anomalies.append({**step.anomalies[-1], "requirement": number, "step": position})
            review.problem = absence.REVIEW_TOO_LONG
            return review
        try:
            parsed = prompting.parse_absence_review(result.content)
        except prompting.InvalidOutput as error:
            step.anomalies.append({"type": error.kind, "message": str(error)})
            step.parsed = {"instruccion": instruction, "requisito": number}
            pair.anomalies.append({**step.anomalies[-1], "requirement": number, "step": position})
            correction = prompting.correction_for(prompting.ANOMALY_INVALID_OUTPUT)
            previous_output, previous = result.content, position
            continue
        located, quotes, unlocated = _condition_quotes(
            ctx, parsed, doc_map, portal_map, pieces, step.anomalies)
        review.contradicts, review.wrote = parsed.contradicts, len(parsed.citations)
        review.explanation, review.quotes, review.located = parsed.explanation, quotes, located
        review.problem = ""
        if parsed.contradicts == "si" and not quotes:
            step.anomalies.append({"type": absence.ANOMALY_UNLOCATED_CONTRADICTION})
        elif parsed.contradicts == "no" and parsed.citations:
            step.anomalies.append({"type": absence.ANOMALY_NO_WITH_QUOTES})
        step.parsed = {**parsed.as_json(), "instruccion": instruction, "requisito": number,
                       "motivo_de_la_propuesta": proposal.reason, "citas_ubicadas": quotes,
                       "citas_sin_ubicar": unlocated}
        pair.anomalies.extend({**a, "requirement": number, "step": position}
                              for a in step.anomalies)
        return review
    review.problem = review.problem or absence.REVIEW_INVALID
    return review


def _unanswered_absence(ctx, pair, error, phase):
    """El pedido de la propuesta o de la revisión no respondió en ningún intento (REQ-211): la
    ausencia no se confirma y el punto sigue como estaba; tres pedidos seguidos sin respuesta cortan la
    oferta (`_count_unanswered`)."""
    _count_unanswered(ctx, error)
    pair.anomalies.append({"type": absence.ANOMALY_UNANSWERED, "requirement": pair.requirement.number,
                           "phase": phase, "attempts": error.attempts, "reason": error.cause.reason,
                           "steps": error.positions, "message": str(error.cause)})


def _review_absences(ctx, pairs, proposals):
    """El paso de la ausencia (REQ-207), después de las reglas del par: para cada punto que ninguna
    regla decidió y que es candidato a cumplirse por ausencia, la propuesta del modelo (una vez por
    requisito y por pedido) y, si hay propuesta, la revisión de esta oferta. Lo decide `absence.rule`
    con código; sin «Cumple» queda el resultado anterior con `facts.ausencia`."""
    candidates = [pair for pair in pairs if not pair.rule and absence.candidate(pair, ctx)]
    for number, pair in enumerate(candidates, start=1):
        ctx.report(f"Comprobando la ausencia en el requisito {pair.requirement.number} "
                   f"({number} de {len(candidates)})", number - 1, len(candidates))
        try:
            proposal = _absence_proposal(ctx, pair, proposals)
        except RequestUnanswered as error:
            _unanswered_absence(ctx, pair, error, "propuesta_ausencia")
            proposal = absence.failed_proposal(
                pair.requirement.number, absence.NO_PROPOSAL_UNANSWERED,
                instruction=prompting.prompt_record("ausencia"))
        pair.absence = absence.Verdict(proposal)
        if proposal.valid:
            try:
                pair.absence.review = _absence_review(ctx, pair, proposal)
            except RequestUnanswered as error:
                _unanswered_absence(ctx, pair, error, "revision_ausencia")
                pair.absence.review = absence.Review(
                    problem=absence.REVIEW_UNANSWERED, steps=list(error.positions),
                    instruction=prompting.prompt_record("ausencia_revision"))
        decided = absence.rule(pair, ctx)
        if decided is None:
            pair.combined = absence.keep(pair, ctx)
            continue
        decided.facts = {**decided.facts, "version_reglas": settings.ASSESSMENT_RULES_VERSION}
        pair.combined, pair.rule = decided, absence.RULE
        ctx.report(f"Una regla fija decidió el requisito {pair.requirement.number}",
                   ctx.total, ctx.total)


def _by_parts(pair, found):
    """Si el punto se revisa por partes. Un requisito cuya ausencia entera ya se propuso y se revisó no se vuelve
    a revisar; uno cuya propuesta falló (salida inválida, cita no literal, sin respuesta) tampoco; y la
    prohibición de condicionar la oferta, si el modelo dijo que no rige por defecto, queda como la dejó T-395
    (el modelo y la revisión pueden frenarla). Lo demás (el mantenimiento que el modelo no propuso por pedir
    «garantizar») se revisa por partes."""
    verdict = getattr(pair, "absence", None)
    if verdict is None:
        return True
    proposal = verdict.proposal
    if proposal.valid or proposal.problem != absence.NO_PROPOSAL_NOT_DEFAULT:
        return False
    return all(form != "no_se_admite" for _, form in found)


def _review_imposed(ctx, pairs):
    """El paso de las partes impuestas por el pliego (REQ-214; ADR-0094; T-414), después de la ausencia: para cada
    punto con partes impuestas (`imposed.candidate`), la revisión dirigida de la ausencia (`ausencia-revision-v1`,
    la misma instrucción, sin cambios) de cada parte. Lo decide `imposed.rule` con código; sin «Cumple» queda el
    resultado anterior con `facts.impuestas`."""
    candidates = [(pair, found) for pair in pairs
                  if (found := imposed.candidate(pair, ctx)) is not None and _by_parts(pair, found)]
    for number, (pair, found) in enumerate(candidates, start=1):
        ctx.report(f"Comprobando las partes impuestas del requisito {pair.requirement.number} "
                   f"({number} de {len(candidates)})", number - 1, len(candidates))
        verdict = imposed.Verdict()
        for text, form in found:
            part = imposed.Part(text, form)
            proposal = absence.Proposal(pair.requirement.number, reason=imposed.REASON, quote=text,
                                        said="si")
            try:
                part.review = _absence_review(ctx, pair, proposal, f"Requisito del pliego (parte impuesta del requisito "
                                                  f"{pair.requirement.number}):\n<<<{text}>>>")
            except RequestUnanswered as error:
                _unanswered_absence(ctx, pair, error, "revision_parte_impuesta")
                part.review = absence.Review(
                    problem=absence.REVIEW_UNANSWERED, steps=list(error.positions),
                    instruction=prompting.prompt_record("ausencia_revision"))
            verdict.parts.append(part)
        pair.imposed = verdict
        decided = imposed.rule(pair, ctx)
        if decided is None:
            pair.combined = imposed.keep(pair, ctx)
            continue
        decided.facts = {**decided.facts, "version_reglas": settings.ASSESSMENT_RULES_VERSION}
        pair.combined, pair.rule = decided, imposed.RULE
        ctx.report(f"Una regla fija decidió el requisito {pair.requirement.number}",
                   ctx.total, ctx.total)


def _supports_text(combined):
    """Los fundamentos que el contraste recibe: normas y respuestas que se usaron."""
    lines = []
    for support in combined.supports:
        if isinstance(support, Answer):
            lines.append(f"- Respuesta de la Comisión: {support.text}")
        else:
            lines.append(f"- {support.label}: {support.text}")
    return "Fundamentos:\n" + "\n".join(lines) if lines else ""


def _clause_chunks(quotes):
    """Las cláusulas del renglón en pedidos de a lo sumo `ASSESSMENT_CLAUSES_PER_REQUEST`
    cláusulas y `ASSESSMENT_CLAUSES_REQUEST_CHARS` caracteres. Una cita del pliego (con sus
    fórmulas o tablas) no se parte nunca: va entera en un solo pedido (T-164)."""
    chunks, current, chars = [], [], 0
    for quote in quotes:
        size = len(quote.text) + len(quote.original or "")
        if current and (len(current) >= settings.ASSESSMENT_CLAUSES_PER_REQUEST
                        or chars + size > settings.ASSESSMENT_CLAUSES_REQUEST_CHARS):
            chunks.append(current)
            current, chars = [], 0
        current.append(quote)
        chars += size
    if current:
        chunks.append(current)
    return chunks


def _offer_documents(ctx, combined):
    """Los documentos de la oferta que respaldan la cita (`DocumentText`) y su texto para el
    pedido: el documento entero si entra en `ASSESSMENT_CLAUSES_DOCUMENT_TOKENS`; si no, las
    páginas que rodean a las citadas (T-164)."""
    cited = {}
    for found in combined.citations:
        cited.setdefault(found.document.pk, []).append(found.page)
    shown = [d for d in ctx.offer_text.documents if d.document.pk in cited and d.pages]
    budget = settings.ASSESSMENT_CLAUSES_DOCUMENT_TOKENS
    rendered = []
    for doc in shown:
        if doc.tokens <= budget // max(len(shown), 1):
            rendered.append(doc.render())
            continue
        pages = cited[doc.document.pk]
        first, last = max(1, min(pages) - 1), max(pages) + 1
        rendered.append(doc.render(first, last))
    return shown, "\n\n".join(rendered)


def _locate_evidence(ctx, shown, rows):
    """Ubica en el texto canónico la cita de la oferta de cada cláusula "contradice". Devuelve
    las filas con la `Located` (o `None` si el modelo no citó nada ubicable)."""
    out = []
    for clause, state, why, quote in rows:
        located = None
        if state == "contradice" and quote and shown:
            located = citing.locate_quote(shown[0], quote, ctx.finder, others=shown[1:],
                                          expand=True)
        out.append((clause, state, why, located))
    return out


def _clauses_request(ctx, pair, quotes, shown, documents, cited, system, state, retry_of,
                     correction):
    """Un pedido del contraste por cláusula para `quotes`; `(filas, pregunta)` o `None` si la
    salida no es válida (cortada o con otra forma)."""
    step = StepData(Purpose.CONTRASTE, pair.requirement, retry_of=retry_of)
    position = ctx.add(step)
    block = replace(pair.text, quotes=quotes).render()
    # El reintento le muestra al modelo su salida anterior (T-237, ADR-0055, regla 7).
    previous = ctx.steps[retry_of].raw_output if correction and retry_of is not None else ""
    messages = prompting.build_clauses_messages(system, block, cited, correction, documents,
                                                previous=previous)
    instruction = prompting.prompt_record("clausulas")
    try:
        result = _generate(messages, prompting.CLAUSES_SCHEMA, step, ctx,
                           max_tokens=settings.ASSESSMENT_CLAUSES_MAX_OUTPUT_TOKENS,
                           reasoning_step="contrast")
    except InputTooLongError as error:
        # T-261: como una salida inválida (el contraste se parte o queda sin corroborar).
        step.request = generation.build_batch_request(
            messages, prompting.CLAUSES_SCHEMA, settings.ASSESSMENT_CLAUSES_MAX_OUTPUT_TOKENS,
            "contrast")
        step.anomalies.append({"type": ANOMALY_TOO_LONG, "message": str(error)})
        step.parsed = {"instruccion": instruction}
        pair.anomalies.append({"type": ANOMALY_TOO_LONG, "requirement": pair.requirement.number,
                               "step": position})
        state["last"] = position
        return None
    try:
        rows, question = prompting.parse_clauses(result.content)
    except prompting.InvalidOutput as error:
        step.anomalies.append({"type": error.kind, "message": str(error)})
        step.parsed = {"instruccion": instruction}
        pair.anomalies.append({"type": ANOMALY_CONTRAST_INVALID,
                               "requirement": pair.requirement.number, "step": position})
        state["last"] = position
        return None
    rows = _locate_evidence(ctx, shown, rows)
    step.parsed = {"razonamiento": prompting.clauses_reasoning(result.content),
                   "clausulas": [{"clausula": c, "estado": s, "motivo": m,
                                  "cita_ubicada": located is not None}
                                 for c, s, m, located in rows], "pregunta": question,
                   "instruccion": instruction}
    return rows, question


def _clauses_rows(ctx, pair, quotes, shown, documents, cited, system, state, retry_of=None):
    """Las filas del contraste de `quotes`. Una salida inválida (por ejemplo, cortada) se
    reintenta en partes: el grupo se divide en dos; un grupo de una sola cita se repite una
    vez con la corrección. Si ni así sale, `None`."""
    first = _clauses_request(ctx, pair, quotes, shown, documents, cited, system, state,
                             retry_of, "")
    if first is not None:
        return first
    if len(quotes) > 1:
        middle = len(quotes) // 2
        rows, questions = [], []
        for part in (quotes[:middle], quotes[middle:]):
            got = _clauses_rows(ctx, pair, part, shown, documents, cited, system, state,
                                state["last"])
            if got is None:
                return None
            rows.extend(got[0])
            questions.append(got[1])
        return rows, " ".join(q for q in questions if q)
    return _clauses_request(ctx, pair, quotes, shown, documents, cited, system, state,
                            state.get("last"),
                            prompting.correction_for(prompting.ANOMALY_INVALID_OUTPUT))


def _clauses_pair(ctx, pair):
    """Contraste por cláusula de un "cumple" técnico (T-158, T-164): cada especificación del
    renglón se compara con la oferta (la cita y el documento que la respalda); una contradicha
    con una cita ubicada da "no cumple", una que no aparece o no se lee, "no determinado". Las
    cláusulas van en pedidos acotados; una salida inválida se reintenta en partes y, si no
    sale, el "cumple" queda sin corroborar."""
    combined = pair.combined
    system = prompting.load_prompt("clausulas")
    cited = [(c.document.title, c.page, c.text) for c in combined.citations]
    shown, documents = _offer_documents(ctx, combined)
    rows, questions, state = [], [], {}
    for quotes in _clause_chunks(pair.text.quotes):
        got = _clauses_rows(ctx, pair, quotes, shown, documents, cited, system, state)
        if got is None:
            pair.combined = combine.apply_contrast(
                combined, "parcial", "el contraste por cláusula no devolvió una salida válida")
            return
        rows.extend(got[0])
        questions.append(got[1])
    question = " ".join(q for q in questions if q)
    pair.combined = combine.apply_clauses(combined, rows, question, pair.text.text)


def _contrast_pair(ctx, pair):
    """El pedido corto del contraste de un "cumple" o un "no cumple". Un pedido que no responde en
    ningún intento deja solo este par sin evaluar (REQ-211)."""
    try:
        _contrast_pair_requests(ctx, pair)
    except RequestUnanswered as error:
        _not_evaluated(ctx, pair, error, "contraste")


def _contrast_pair_requests(ctx, pair):
    combined = pair.combined
    if combined is None or not combined.needs_contrast:
        return
    ctx.report(f"Contrastando la conclusión del requisito {pair.requirement.number}",
               ctx.contrast_done, ctx.total)
    started = ctx.clock()
    if (combined.outcome == combine.OUT_CUMPLE
            and pair.requirement.category == RequirementClass.TECNICO
            and settings.ASSESSMENT_TECHNICAL_OPINION):
        _clauses_pair(ctx, pair)
        combined = pair.combined
        if not combined.needs_contrast:
            pair.seconds += ctx.clock() - started
            return
    system = prompting.load_prompt("contraste")
    # T-235: el contraste recibe la oración citada y su contexto (las oraciones vecinas de la misma
    # página) y, si la hay, la cita del Portal.
    cited, contexts = [], []
    for c in combined.citations:
        before, after = citing.context_of(c, ctx.finder)
        context = " ".join(part for part in (
            f"antes: «{before}»" if before else "", f"después: «{after}»" if after else "")
            if part)
        cited.append((c.document.title, c.page, c.text, context))
        contexts.append(context)
    portal_cites = [d["text"] for d in combined.portal]
    # T-257 (H9 de la mesa de comité): el contraste ve el bloque del Portal de la oferta completo, no
    # solo lo que la evaluación citó (sin el total no puede comprobar el porcentaje de la garantía).
    _, portal_map = ctx.portal_block()
    portal_offer = [d.text for d in portal_map.values() if d.text not in portal_cites]
    conclusion = "cumple" if combined.outcome == combine.OUT_CUMPLE else "no cumple"
    instruction = prompting.prompt_record("contraste")
    answer, reason, previous, correction, previous_output = None, "", None, "", ""
    detail = None
    for attempt in range(2):
        step = StepData(Purpose.CONTRASTE, pair.requirement, retry_of=previous)
        position = ctx.add(step)
        messages = prompting.build_contrast_messages(
            system, pair.text.render(), conclusion, cited, _supports_text(combined),
            correction, portal_cites=portal_cites, previous=previous_output,
            portal_offer=portal_offer, sheet_source=pair.sheet_read)
        try:
            result = _generate(messages, prompting.CONTRAST_SCHEMA, step, ctx,
                               reasoning_step="contrast")
        except InputTooLongError as error:
            # T-261: el contraste no se pudo pedir; el «cumple» o «no cumple» queda sin
            # corroborar y la oferta sigue.
            step.request = generation.build_batch_request(
                messages, prompting.CONTRAST_SCHEMA, settings.ASSESSMENT_MAX_OUTPUT_TOKENS,
                "contrast")
            step.anomalies.append({"type": ANOMALY_TOO_LONG, "message": str(error)})
            step.parsed = {"instruccion": instruction}
            pair.anomalies.append({"type": ANOMALY_TOO_LONG,
                                   "requirement": pair.requirement.number, "step": position})
            answer, reason = None, "el pedido no entra en el contexto"
            break
        try:
            answer, reason = prompting.parse_contrast(result.content)
        except prompting.InvalidOutput as error:
            step.anomalies.append({"type": error.kind, "message": str(error)})
            step.parsed = {"instruccion": instruction}
            pair.anomalies.append({"type": ANOMALY_CONTRAST_INVALID,
                                   "requirement": pair.requirement.number, "step": position})
            previous = position
            # El reintento le muestra su respuesta anterior (T-237, ADR-0055, regla 7).
            previous_output = result.content
            correction = prompting.correction_for(prompting.ANOMALY_INVALID_OUTPUT)
            continue
        detail = prompting.contrast_detail(result.content)
        step.parsed = {"respuesta": answer, "razonamiento": reason, "motivo": reason,
                       "documento_presente": (detail or {}).get("documento_presente"),
                       "objecion": (detail or {}).get("objecion"),
                       "contexto": contexts,
                       "contexto_max_caracteres": citing.CONTEXT_MAX_CHARS,
                       "citas_portal": portal_cites, "portal_oferta": portal_offer,
                       "instruccion": instruction}
        break
    if answer is None:
        answer, reason = "parcial", reason or "el contraste no devolvió una salida válida"
    pair.contrast = (answer, reason)
    # REQ-213 (T-418): si lo único que el contraste no pudo comprobar es la firma, el punto queda
    # «Cumple» con su aviso; lo decide el campo cerrado del contraste, no su texto libre.
    pair.combined = (signature.contrast_rule(pair, combined, answer, reason, detail, instruction)
                     or combine.apply_contrast(combined, answer, reason))
    pair.seconds += ctx.clock() - started


def _group_documents(ctx, pair):
    """Los documentos de la oferta que leyó el modelo para el requisito (los de sus pedidos de
    lectura de un grupo), sin repetir: los que la puerta del verificador mira en la celda."""
    found = []
    for step in ctx.steps:
        if step.purpose != Purpose.GRUPO or step.requirement != pair.requirement:
            continue
        for entry in step.documents:
            if isinstance(entry, dict) and "document" in entry and entry["document"] not in found:
                found.append(entry["document"])
    return tuple(found)


def _verify(request, offer, pairs, ctx, user, audit_channel):
    """El verificador externo de citas (T-299, REQ-124) sobre los pares de la oferta, después del
    contraste y de las reglas. Devuelve la `verifier.Verification` o `None` si la etapa no corre
    (uso externo apagado o la etapa en `local`): entonces no toca nada.

    **Dentro de una evaluación completa la etapa no envía nada** (T-481; REQ-245, ADR-0108): no hay
    autorización posible para resultados que todavía no existen. Corre la misma decisión previa
    (`verifier.verify` sin `authorization`): deja a cada «Cumple» con su motivo (clase del documento
    citado, requisito externo, compliance...) o `sin_autorizacion`, no arma ningún pedido ni lote y los
    «Cumple» quedan como candidatos para pedirlos desde la pantalla, sobre la evaluación guardada."""
    if not verifier.enabled():
        return None
    ctx.report("Verificando las citas con el modelo externo", ctx.total, ctx.total)
    cells = [verifier.Cell(requirement=pair.requirement, text=pair.text, combined=pair.combined,
                           external_flagged=pair.external_flagged,
                           group_documents=_group_documents(ctx, pair)) for pair in pairs]
    done = verifier.verify(cells, offer=offer, run_id=f"pedido-{request.pk}", finder=ctx.finder,
                           user=user, channel=audit_channel, clock=ctx.clock, authorization=None)
    for pair, item in zip(pairs, done.checked):
        pair.combined = item.combined
        if item.anomaly:
            pair.anomalies.append({**item.anomaly, "requirement": pair.requirement.number})
    return done


def _requirements(request, version):
    evaluable = sheets.evaluable_requirements(version)
    if request.requirements is None:
        return evaluable
    wanted = set(request.requirements)
    return [r for r in evaluable if r.pk in wanted]


def _counts(pairs, steps):
    by_outcome, by_doubt, by_rule = {}, {}, {}
    for pair in pairs:
        key = pair.rule or "sin_regla"
        by_rule[key] = by_rule.get(key, 0) + 1
        # Un requisito que no aplica a la oferta no es «cumple»: se cuenta aparte (T-240).
        key = not_applicable.outcome_key(pair.combined)
        by_outcome[key] = by_outcome.get(key, 0) + 1
        if pair.combined.doubt:
            by_doubt[pair.combined.doubt] = by_doubt.get(pair.combined.doubt, 0) + 1
    return {"pairs": len(pairs), "by_outcome": by_outcome, "by_doubt": by_doubt,
            "model_requests": len(steps),
            "retries": sum(1 for s in steps if s.retry_of is not None),
            "contrasts": sum(1 for s in steps if s.purpose == Purpose.CONTRASTE),
            "questions": sum(1 for p in pairs if p.combined.question),
            # REQ-205: el paso de la condición, una vez por condición distinta (P6).
            "conditions": _condition_counts(pairs, steps),
            # REQ-207: el paso de la ausencia, la propuesta de cada requisito y la revisión (P6).
            "absence": {"proposals": sum(1 for s in steps if s.purpose == Purpose.AUSENCIA),
                        "reviews": sum(1 for s in steps if s.purpose == Purpose.REV_AUSENCIA),
                        "candidates": sum(1 for p in pairs if getattr(p, "absence", None)),
                        "by_answer": _absence_answers(pairs)},
            # REQ-211: los puntos cuyo pedido al modelo no respondió (P6).
            "no_se_pudo_evaluar": {
                "pairs": sum(1 for p in pairs if p.combined.doubt == combine.NOT_EVALUATED),
                "requirements": [p.requirement.number for p in pairs
                                 if p.combined.doubt == combine.NOT_EVALUATED]},
            # Cuántos pares decidió cada regla (P6); `sin_regla` sigue el flujo de la 004.
            "by_rule": by_rule,
            # El origen de las citas del Portal (`portal_item`) de cada par (REQ-062; P6).
            "portal": {"citations": sum(len(p.combined.portal) for p in pairs),
                       "items": sorted({d["item"] for p in pairs for d in p.combined.portal})}}


def _absence_answers(pairs):
    """Cuántos candidatos a la ausencia dieron cada resultado (`absence.decide`)."""
    out = {}
    for pair in pairs:
        verdict = getattr(pair, "absence", None)
        if verdict is not None:
            out[verdict.answer] = out.get(verdict.answer, 0) + 1
    return out


def _condition_counts(pairs, steps):
    """Las cuentas del paso de la condición (P6): condiciones comprobadas, pedidos al modelo y cuántas
    dieron cada respuesta."""
    held = [(p, getattr(p, "condition", None)) for p in pairs]
    verdicts = {id(v): v for _, v in held if v is not None}
    by_answer = {}
    for verdict in verdicts.values():
        by_answer[verdict.answer] = by_answer.get(verdict.answer, 0) + 1
    return {"checked": len(verdicts), "by_answer": by_answer,
            "model_requests": sum(1 for s in steps if s.purpose == Purpose.CONDICION),
            "requirements": sum(1 for _, v in held if v is not None)}


def _open_question(offer, requirement):
    """La pregunta abierta (sin respuesta) del par, si hay."""
    return (Question.objects.filter(offer=offer, requirement=requirement, answers__isnull=True)
            .order_by("-pk").first())


def _pair_conditions(pair):
    """Las condiciones del grupo que sostiene el resultado del par (el que concluyó lo mismo que
    el par, antes del contraste) o, si ninguno, las del primer grupo que las tiene."""
    wanted = pair.combined.proposed or pair.combined.outcome
    first = []
    for group in pair.groups:
        records = pair.conditions.get(group.index) or []
        if not records:
            continue
        if group.result == wanted:
            return records
        first = first or records
    return first


def _save_pair(run, offer, pair, procedure):
    combined = pair.combined
    facts = combined.facts
    conditions = _pair_conditions(pair)
    if conditions and pair.rule is None:
        # Las condiciones del requisito, cada una con su dato, su cita y su resultado, para
        # mostrarlas por separado en la celda (REQ-104). Si decidió una regla, no se muestran:
        # la celda dice la regla.
        facts = {**facts, "condiciones": conditions}
    if pair.norms_given and getattr(pair.norms, "has_citations", False):
        # REQ-238 (P6): qué unidades de norma recibió el modelo y de dónde salió cada una, decida
        # quien decida el punto (las reglas corren después de la lectura). Un punto que no se leyó
        # o un requisito sin artículos citados no guardan nada: queda como antes.
        facts = {**facts, "normas_citadas": pair.norms.record()}
    result = Result.objects.create(
        run=run, offer=offer, requirement=pair.requirement, outcome=combined.outcome,
        doubt=combined.doubt, exigence=combined.exigence, explanation=combined.explanation,
        unread_pages_warning=combined.unread_warning, facts=facts,
        opinion=combined.opinion, previous=pair.previous)
    order = 0

    def cite(**fields):
        nonlocal order
        order += 1
        return Citation.objects.create(result=result, order=order, **fields)

    for found in combined.citations:
        cite(kind=CitationKind.OFERTA, document=found.document, reading=found.reading,
             page=found.page, char_start=found.char_start, char_end=found.char_end,
             text=found.text)
    for datum in combined.portal:
        cite(kind=CitationKind.PORTAL, portal_item_id=datum["item"],
             portal_kind=datum["kind"], label=datum.get("label", ""), text=datum["text"])
    for quote in pair.text.quotes:
        cite(kind=CitationKind.PLIEGO, requirement_quote=quote.quote, text=quote.text,
             original_text=quote.original)
    for support in combined.supports:
        if isinstance(support, Answer):
            cite(kind=CitationKind.RESPUESTA, answer=support)
        else:
            cite(kind=CitationKind.NORMA, norm_unit=support.unit, label=support.label[:300],
                 text=support.text)
    question = None
    if combined.question and _open_question(offer, pair.requirement) is None:
        question = Question.objects.create(
            procedure=procedure, requirement=pair.requirement, offer=offer, result=result,
            text=combined.question, reason=combined.doubt)
    return result, question


def evaluate_offer(request, offer, user, *, channel=RunChannel.SCREEN,
                   audit_channel=Channel.COMMAND, job=None, rewrites=None,
                   clock=time.monotonic, position=None, proposals=None):
    """Evalúa la oferta `offer` (la `position` = (k, n) del pedido, para el avance) contra la matriz del pedido y guarda la evaluación entera en una
    transacción. Cualquier falla deja el hecho `eval_build` fallido y se vuelve a lanzar."""
    rewrites = rewrites if rewrites is not None else {}
    # REQ-207: la propuesta de ausencia de cada requisito, una vez por pedido (como las reescrituras).
    proposals = proposals if proposals is not None else {}
    detail = {"procedure": offer.procedure_id, "offer": offer.pk, "request": request.pk,
              "job": job.pk if job else None,
              "matrix_version": request.matrix_version_id}
    try:
        version = request.matrix_version
        requirements = _requirements(request, version)
        started = clock()
        # Antes de armar los documentos: las páginas de lectura dudosa se leen por visión y
        # quedan como lectura nueva del documento (ADR-0041; T-160).
        scope = f"Oferta {position[0]} de {position[1]}" if position else f"Oferta {offer.number}"
        if job is not None:
            jobs.report(job, "Revisando con visión las páginas de lectura dudosa", None, None,
                        scope)
        seen = _read_with_vision(offer, user, audit_channel, job, clock)
        offer_text = documents.build_offer_text(offer)
        if not offer_text.pieces:
            raise EvaluationRefused("La oferta no tiene ningún documento leído.",
                                    "no_documents")
        ctx = Context(offer, offer_text, rewrites, clock, job=job, scope=scope)
        ctx.total = len(requirements)
        pairs = []
        for requirement in requirements:
            pair = PairData(requirement=requirement, text=grounds.requirement_text(requirement),
                            answers=grounds.applicable_answers(requirement, offer),
                            norms=grounds.norm_grounds(requirement))
            pair.previous = current_result(offer, requirement)
            pairs.append(pair)
        # REQ-205: antes de leer los requisitos, si se da la condición de los condicionales.
        _verify_conditions(ctx, pairs)
        # Por cada requisito se piden seguidos todos los grupos; los contrastes, al final y
        # juntos, para no desalojar el prefijo de los documentos (plan, "Orden de los pedidos").
        for index, pair in enumerate(pairs):
            ctx.read_done = index
            ctx.report(f"Leyendo el requisito {pair.requirement.number} en los documentos de la "
                       f"oferta", index, ctx.total)
            _read_pair(ctx, pair)
        for index, pair in enumerate(pairs):
            ctx.contrast_done = index
            _contrast_pair(ctx, pair)
        ctx.report("Aplicando las reglas fijas a los resultados", ctx.total, ctx.total)
        # Lo que se decide sin el modelo, después de unir y contrastar y antes de guardar.
        ctx.unreadable_flags = unreadable.collect(pairs)
        for pair in pairs:
            pair.rule = rules.apply(pair, ctx)
            if pair.rule:
                ctx.report(f"Una regla fija decidió el requisito {pair.requirement.number}",
                           ctx.total, ctx.total)
            if pair.condition is not None and "condicion_verificada" not in pair.combined.facts:
                # P6: lo que se comprobó de la condición queda en el punto aunque lo haya decidido
                # otra regla o la lectura del requisito (la regla de la condición ya lo guarda).
                pair.combined = replace(pair.combined, facts={
                    **pair.combined.facts, "condicion_verificada": pair.condition.record()})
        # REQ-207: la propuesta y la revisión de la ausencia, después de las reglas del par.
        _review_absences(ctx, pairs, proposals)
        # REQ-214: las partes que el pliego impone y la oferta, leída completa, no contradice.
        _review_imposed(ctx, pairs)
        # T-299 (REQ-124): el verificador externo de citas, si corre, antes de armar la pregunta.
        verified = _verify(request, offer, pairs, ctx, user, audit_channel)
        # T-235 (REQ-105): la pregunta a la Comisión la arma el código con el requisito, la
        # conclusión y el texto de la oferta, y la dirige a la Comisión.
        titles = [d.document.title for d in offer_text.documents]
        for pair in pairs:
            # REQ-208 (a): el aviso por punto de las páginas sin leer, con datos del sistema (P6).
            note = reach.record(pair.requirement.category, pair.text.text, offer_text.unread,
                                offer_text.documents)
            if note is not None:
                pair.combined = replace(pair.combined, facts={
                    **pair.combined.facts, "lectura": note})
            pair.combined = replace(pair.combined, question=combine.compose_question(
                pair.requirement.number, pair.text.text, pair.combined, documents=titles,
                unread=offer_text.unread, conditions=_pair_conditions(pair)))
        ctx.report("Guardando la evaluación de la oferta", ctx.total, ctx.total)
        anomalies = [a for pair in pairs for a in pair.anomalies] + ctx.condition_anomalies
        if seen.errors:
            anomalies.append({"type": ANOMALY_VISION_ERRORS, "errors": seen.errors})
        if seen.over_limit:
            anomalies.append({"type": ANOMALY_VISION_OVER_LIMIT, "pages": seen.over_limit})
        vision_cited = sum(
            1 for pair in pairs for c in pair.combined.citations
            if c.page in vision_pages_of(offer_text, c.document.pk))
        counts = {**_counts(pairs, ctx.steps), "rewrites_reused": ctx.rewrites_reused,
                  "documents": len(offer_text.documents),
                  "copies": sum(1 for d in offer_text.documents if d.copy_of is not None),
                  "pieces": len(offer_text.pieces), "tokens": offer_text.tokens,
                  "unread_pages": len(offer_text.unread),
                  "without_reading": len(offer_text.without_reading),
                  "vision": {**seen.record(), "citations": vision_cited},
                  # T-261: el tope de documentos por grupo de cada requisito (P6).
                  "group_budgets": {str(number): budget
                                    for number, budget in ctx.budgets.items()}}
        models_used, parameters = _models(), _parameters()
        # La versión de cada instrucción y la huella SHA-256 de su texto (P6, REQ-106).
        prompt_versions = {**settings.ASSESSMENT_PROMPT_VERSIONS,
                           "reglas": settings.ASSESSMENT_RULES_VERSION,
                           "huellas": prompting.prompt_hashes()}
        if verified is not None:
            # T-299 (REQ-122): la clave `externo` de la corrida, con la entrada del verificador.
            record = verified.record()
            models_used = {**models_used, "externo": record["models"]}
            parameters = {**parameters, "externo": record["parameters"]}
            prompt_versions = {**prompt_versions, "externo": record["prompt_versions"]}
            counts = {**counts, "externo": record["counts"]}
            anomalies.extend(verified.anomalies)
        timings = {"total_seconds": round(clock() - started, 3), "pairs": len(pairs),
                   "model_requests": len(ctx.steps),
                   "pair_seconds": {str(p.requirement.number): round(p.seconds, 3)
                                    for p in pairs}}

        with transaction.atomic():
            Offer.objects.select_for_update().get(pk=offer.pk)
            last = Run.objects.filter(offer=offer).aggregate(last=Max("number"))["last"] or 0
            run = Run.objects.create(
                request=request, offer=offer, matrix_version=version, number=last + 1,
                channel=channel, documents=offer_text.record(),
                norms=grounds.norms_record(version), models_used=models_used,
                parameters=parameters, prompt_versions=prompt_versions, counts=counts,
                timings=timings, anomalies=anomalies, built_at=timezone.now())
            saved = []
            for step in ctx.steps:
                saved.append(Step.objects.create(
                    run=run, offer=offer, requirement=step.requirement, purpose=step.purpose,
                    group_index=step.group_index, documents=step.documents,
                    request=step.request, raw_output=step.raw_output,
                    parsed=_with_reasoning(step.parsed, step.reasoning),
                    anomalies=step.anomalies,
                    retry_of=None if step.retry_of is None else saved[step.retry_of],
                    prompt_tokens=step.prompt_tokens,
                    completion_tokens=step.completion_tokens, timings=step.timings))
            questions = 0
            for pair in pairs:
                _, question = _save_pair(run, offer, pair, offer.procedure)
                questions += question is not None
            audit.record(
                EventType.EVAL_BUILD, outcome=Outcome.OK, channel=audit_channel, user=user,
                detail={**detail, "run": run.pk, "number": run.number, "documents": run.documents,
                        "norms": run.norms, "models": run.models_used,
                        "parameters": run.parameters, "prompt_versions": run.prompt_versions,
                        "counts": counts, "questions_created": questions,
                        "anomalies": anomalies, "timings": timings})
    except Exception as error:
        audit.record(EventType.EVAL_BUILD, outcome=Outcome.FAILED, channel=audit_channel,
                     user=user, detail={**detail, "error": f"{type(error).__name__}: {error}"})
        raise
    return run


def execute(request, user, *, channel=RunChannel.SCREEN, audit_channel=Channel.COMMAND,
            job=None, clock=time.monotonic):
    """Evalúa las ofertas del pedido, de a una. Cada una queda guardada al terminar; si alguna
    falla, las demás siguen y al final se lanza `EvaluationFailed` con lo que falló."""
    rewrites, runs, failures = {}, [], []
    proposals = {}   # REQ-207: la propuesta de ausencia de cada requisito, una vez por pedido
    total = len(request.offers)
    for index, offer_id in enumerate(request.offers, start=1):
        offer = Offer.objects.select_related("procedure").get(pk=offer_id)
        if job is not None:
            jobs.report(job, f"Empezando la oferta {index} de {total}", index - 1, total,
                        f"Oferta {index} de {total}")
        try:
            runs.append(evaluate_offer(request, offer, user, channel=channel,
                                       audit_channel=audit_channel, job=job,
                                       rewrites=rewrites, clock=clock,
                                       position=(index, total), proposals=proposals))
        except Exception as error:  # noqa: BLE001 - ya quedó el hecho fallido de la oferta
            failures.append(f"oferta {offer.number}: {type(error).__name__}: {error}")
            unanswered = error.__cause__
            cut = (unanswered.engine_cut if isinstance(unanswered, RequestUnanswered)
                   and unanswered.cause is error else 0)
            if cut:
                # REQ-211: el motor no responde; insistir con las demás tardaría otro tanto.
                rest = [Offer.objects.get(pk=pk).number for pk in request.offers[index:]]
                if rest:
                    failures.append(
                        f"El motor de IA no responde: se cortó la evaluación después de {cut} "
                        f"pedidos seguidos sin respuesta en la oferta {offer.number}; las ofertas "
                        f"que faltaban no se intentaron ({', '.join(str(n) for n in rest)})")
                break
    if failures:
        raise EvaluationFailed("; ".join(failures))
    return runs


def run_evaluate_offers(job):
    """Manejador del pedido `evaluate_offers`: evalúa las ofertas del pedido que nombra
    `job.target_id`. No marca el estado del pedido: eso es de `jobs.run`."""
    request = Request.objects.select_related("procedure", "matrix_version").get(
        pk=job.target_id)
    if request.procedure_id != job.procedure_id:
        raise ValueError("El pedido de evaluación no es del procedimiento del pedido.")
    return execute(request, job.requested_by, channel=RunChannel.SCREEN,
                   audit_channel=Channel.SCREEN, job=job)


# --- Página de un par --------------------------------------------------------------------------


@dataclass
class PairPage:
    """La página de un par: el resultado vigente con sus fundamentos, en solo lectura."""

    offer: Offer
    requirement: Requirement
    result: Result
    run: Run
    offer_citations: list
    requirement_citations: list
    norm_citations: list
    answer_citations: list
    question: Question | None
    newer_version: MatrixVersion | None
    decisions: list
    # Alguna cita de la oferta cae en una página leída por visión (ADR-0041): el texto es la
    # transcripción del modelo y la persona compara con el original antes de confirmar (P3).
    by_vision: bool = False
    # Datos del Portal citados (cotización del renglón) y hechos verificados por regla (T-167).
    portal_citations: list = field(default_factory=list)
    technical_facts: dict | None = None


def _technical_facts(result):
    """Los hechos de una fila técnica para la pantalla (T-167), o `None` si la fila no los
    tiene."""
    facts = result.facts or {}
    if "documento_tecnico" not in facts:
        return None
    labels = {"hay": "hay", "no_se_encontro": "no se encontró", "si": "sí", "no": "no",
              "no_determinado": "no se pudo determinar"}
    return {"document": labels.get(facts["documento_tecnico"], facts["documento_tecnico"]),
            "line": (labels.get(facts["renglon_ofertado"], facts["renglon_ofertado"])
                     if "renglon_ofertado" in facts else None),
            "item": facts.get("renglon")}


def pair_page(user, offer_id, requirement_id, *, channel=Channel.SCREEN):
    """El resultado vigente de un par para la pantalla. Lanza `RoleRejected` sin rol de la
    Comisión y `Result.DoesNotExist` si el par no se evaluó."""
    require_commission_role(user, CommissionRole.OPERATOR, operation=PAGE_OPERATION,
                            channel=channel)
    result = (Result.objects.filter(offer_id=offer_id, requirement_id=requirement_id)
              .select_related("offer__procedure", "requirement", "run__matrix_version")
              .order_by("-run__number", "-pk").first())
    if result is None:
        raise Result.DoesNotExist("El par no se evaluó.")
    rows = list(result.citations.select_related(
        "document", "reading", "requirement_quote", "norm_unit", "answer__question",
        "portal_item__page", "portal_item__proposal",
        "answer__answered_by").order_by("order"))
    latest = latest_validated(result.offer.procedure)
    newer = latest if latest is not None and latest.number > result.run.matrix_version.number \
        else None
    offer_citations = [c for c in rows if c.kind == CitationKind.OFERTA]
    for citation in offer_citations:
        citation.by_vision = (citation.reading is not None
                              and citation.page in vision.vision_pages(citation.reading))
    return PairPage(
        offer=result.offer, requirement=result.requirement, result=result, run=result.run,
        by_vision=any(c.by_vision for c in offer_citations),
        offer_citations=offer_citations,
        requirement_citations=[c for c in rows if c.kind == CitationKind.PLIEGO],
        norm_citations=[c for c in rows if c.kind == CitationKind.NORMA],
        answer_citations=[c for c in rows if c.kind == CitationKind.RESPUESTA],
        portal_citations=[c for c in rows if c.kind == CitationKind.PORTAL],
        technical_facts=_technical_facts(result),
        question=_open_question(result.offer, result.requirement), newer_version=newer,
        decisions=list(Decision.objects.filter(result=result).order_by("at", "pk")))
