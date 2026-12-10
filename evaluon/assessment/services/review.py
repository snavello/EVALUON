"""Revisión de cada propuesta: confirmar, corregir y rechazar (REQ-053, REQ-056; plan 004,
"Revisión y decisión" y "Roles"; ADR-0039; T-153).

- `confirm`, `correct`, `reject`: la decisión del evaluador sobre el resultado vigente de un par.
  Cada una inserta su fila en `assessment_decision` (quién, cuándo, qué) y deja el hecho
  `eval_decision`, en la misma transacción (P6). La propuesta original no se toca: la
  corrección es otra fila que la nombra (tablas de solo inserción).
- `state_of` y `current_decision`: el estado de un par sale de la última decisión entre
  confirmar, corregir y rechazar sobre el resultado vigente; pedir la subsanación y subsanar
  (T-154) son recorrido y no cambian el estado. Es la única definición de "estado".
- `history`: todo el recorrido del par (propuestas, decisiones, autor, fecha).
- `block_checks` y `confirm_many` (feature 027, T-383, REQ-204): confirmar en bloque los puntos de una
  oferta que el sistema propone «Cumple» o «No aplica» con fundamento y nadie decidió. Cada punto
  pasa por `_decide`, igual que `confirm`; todos o ninguno, en una transacción.

Solo el evaluador decide (P3). El rol se comprueba antes de toda transacción, para que el
hecho `rejected` del rol no se pierda; todo lo demás se valida antes de escribir, y una
decisión rechazada deja solo un hecho `eval_decision` en resultado `rejected` con su motivo.
Se decide sobre el resultado vigente: si hay una evaluación más nueva del par, la decisión se
rechaza (la persona debe ver la propuesta nueva); una decisión sobre un resultado no pasa a la
propuesta que lo reemplaza.
"""

from dataclasses import dataclass, field

from django.db import transaction

from evaluon.accounts.models import CommissionRole
from evaluon.accounts.permissions import require_commission_role
from evaluon.assessment.models import (
    Action,
    Citation,
    CitationKind,
    Decision,
    Outcome,
    Result,
)
from evaluon.assessment.services.evaluate import current_result, current_results
from evaluon.assessment.signature import RULE as SIGNATURE_RULE
from evaluon.audit import services as audit
from evaluon.audit.models import Channel, EventType
from evaluon.audit.models import Outcome as EventOutcome
from evaluon.offers.services import sheets

DECIDE_OPERATION = "evaluon.assessment.services.review.decide"
HISTORY_OPERATION = "evaluon.assessment.services.review.history"

# Las acciones que fijan el estado de un par (las otras dos son el recorrido de la subsanación).
STATE_ACTIONS = (Action.CONFIRMAR, Action.CORREGIR, Action.RECHAZAR)

PROPOSED = "propuesto"
_STATES = {Action.CONFIRMAR: "confirmado", Action.CORREGIR: "corregido",
           Action.RECHAZAR: "rechazado"}


class ReviewRefused(ValueError):
    """No se guardó la decisión. `reason` es el motivo que queda en el registro y `field`, el
    dato que lo impidió. El mensaje es para la persona: español llano."""

    def __init__(self, message, reason, field=None, detail=None):
        super().__init__(message)
        self.reason = reason
        self.field = field
        self.detail = detail or {}


@dataclass(frozen=True)
class Decided:
    decision: Decision
    event: object


@dataclass
class Stage:
    """Una etapa del recorrido de un par: una propuesta del sistema y lo que se hizo con ella."""

    result: Result
    run: object
    is_current: bool
    state: str
    decisions: list
    citations: dict = field(default_factory=dict)


# --- Estado --------------------------------------------------------------------------------


def current_decision(result):
    """La última decisión de confirmar, corregir o rechazar sobre `result`, o `None`."""
    return (Decision.objects.filter(result=result, action__in=STATE_ACTIONS)
            .select_related("user").order_by("-at", "-pk").first())


def current_decisions(results):
    """`{id del resultado: última decisión de estado}` de varios resultados con una consulta; los
    que no tienen decisión no figuran. Misma definición que `current_decision`."""
    found = {}
    for decision in (Decision.objects.filter(result__in=[r.pk for r in results],
                                             action__in=STATE_ACTIONS)
                     .order_by("at", "pk")):
        found[decision.result_id] = decision
    return found


def state_from(decision):
    """El estado que resulta de `decision` (la de `current_decision`) o `None`."""
    return PROPOSED if decision is None else _STATES[decision.action]


def outcome_from(result, decision):
    """El resultado efectivo de `result` dada su última decisión de estado (o `None`)."""
    if decision is None or decision.action == Action.CONFIRMAR:
        return result.outcome
    return decision.outcome_after or None


def state_of(result):
    """«propuesto» (sin decisión), «confirmado», «corregido» o «rechazado»."""
    decision = current_decision(result)
    return PROPOSED if decision is None else _STATES[decision.action]


def effective_outcome(result):
    """El resultado que rige: el corregido si hay corrección, el propuesto si está propuesto o
    confirmado, y `None` si la propuesta fue rechazada (no hay resultado hasta decidir)."""
    decision = current_decision(result)
    if decision is None or decision.action == Action.CONFIRMAR:
        return result.outcome
    return decision.outcome_after or None


# --- Decidir -------------------------------------------------------------------------------


def _refuse_record(error, action, channel, user, detail):
    audit.record(
        EventType.EVAL_DECISION, outcome=EventOutcome.REJECTED, channel=channel, user=user,
        detail={**detail, **error.detail, "action": action, "reason": error.reason,
                "message": str(error)})


def decide(user, result_id, action, *, outcome_after="", note="", channel=Channel.SCREEN):
    """Registra la decisión `action` (confirmar, corregir o rechazar) del evaluador sobre el
    resultado `result_id`. Corregir pide el resultado nuevo y la nota; rechazar pide la nota."""
    require_commission_role(user, CommissionRole.EVALUATOR, operation=DECIDE_OPERATION,
                            channel=channel)
    note = (note or "").strip()
    detail = {"result": result_id}
    try:
        with transaction.atomic():
            return _decide(user, result_id, action, outcome_after, note, channel)
    except ReviewRefused as error:
        _refuse_record(error, str(action), channel, user, detail)
        raise


def _decide(user, result_id, action, outcome_after, note, channel, extra_detail=None):
    if action not in STATE_ACTIONS:
        raise ReviewRefused("Elija confirmar, corregir o rechazar.", "unknown_action",
                            "action")
    try:
        result = Result.objects.select_related("offer", "requirement").get(pk=int(result_id))
    except (Result.DoesNotExist, TypeError, ValueError):
        raise ReviewRefused("No hay un resultado con ese número.", "result_not_found",
                            "result")
    if sheets.is_item_row(result.requirement):
        # Una fila técnica por renglón se decide solo con el ok del informe técnico (REQ-159):
        # antes de mirar si el resultado fue reemplazado, para que el motivo sea siempre el mismo.
        raise ReviewRefused(
            "Esta fila es técnica y no se decide acá: la resuelve el informe técnico del área. "
            "Para cerrarla, dé el ok del informe técnico de la oferta.", "technical_row",
            "result", detail={"offer": result.offer_id, "requirement": result.requirement_id})
    if current_result(result.offer, result.requirement).pk != result.pk:
        raise ReviewRefused(
            "Hay una evaluación más nueva de este requisito: revise la propuesta nueva.",
            "result_replaced", "result")
    outcome_after = outcome_after or ""
    if action == Action.CORREGIR:
        if outcome_after not in Outcome.values:
            raise ReviewRefused("Elija el resultado correcto.", "outcome_required",
                                "outcome_after")
        if outcome_after == result.outcome:
            raise ReviewRefused("El resultado elegido es el mismo que propuso el sistema: "
                                "confirme la propuesta o elija otro.", "outcome_unchanged",
                                "outcome_after")
    else:
        outcome_after = ""
    if action in (Action.CORREGIR, Action.RECHAZAR) and not note:
        raise ReviewRefused("Escriba el motivo de la decisión.", "note_required", "note")
    event = audit.record(
        EventType.EVAL_DECISION, outcome=EventOutcome.OK, channel=channel, user=user,
        detail={"result": result.pk, "offer": result.offer_id,
                "requirement": result.requirement_id, "action": action,
                "outcome_before": result.outcome, "outcome_after": outcome_after,
                "note": note, **(extra_detail or {})})
    decision = Decision.objects.create(
        result=result, action=action, outcome_after=outcome_after, note=note, user=user,
        event=event)
    return Decided(decision=decision, event=event)


def confirm(user, result_id, *, note="", channel=Channel.SCREEN):
    return decide(user, result_id, Action.CONFIRMAR, note=note, channel=channel)


# --- Confirmar un probable (feature 034, T-496, REQ-250; ADR-0110) -----------------------------------

PROBABLE_OPERATION = "evaluon.assessment.services.review.confirm_probable"
PROBABLE_NOTE = "Confirmo lo que encontró el sistema."


def confirm_probable(user, result_id, kind, *, note="", channel=Channel.SCREEN):
    """Confirma lo que el sistema veía probable (`kind`: `cumple` o `no_cumple`): registra una decisión de la
    Comisión (corregir, con el resultado que el sistema veía) por el camino de siempre (`_decide`), con la
    nota editable (por omisión, `PROBABLE_NOTE`) y la marca de que venía de un probable en el registro de
    auditoría (`detail.probable`: la inclinación y la versión de la regla). Vuelve a calcular acá, en el
    servidor, que el punto sigue siendo un probable de ese signo y que nadie lo decidió; si no, rechaza sin
    escribir la decisión. Sin esquema nuevo."""
    from evaluon.assessment import inclination  # importa los modelos: se carga al usarlo

    require_commission_role(user, CommissionRole.EVALUATOR, operation=PROBABLE_OPERATION,
                            channel=channel)
    note = (note or "").strip() or PROBABLE_NOTE
    detail = {"result": result_id, "probable": {"inclinacion": str(kind)}}
    try:
        with transaction.atomic():
            if kind not in (Outcome.CUMPLE, Outcome.NO_CUMPLE):
                raise ReviewRefused("Elija si confirma que cumple o que no cumple.", "unknown_probable",
                                    "outcome_after")
            try:
                result = Result.objects.select_for_update(of=("self",)).get(pk=int(result_id))
            except (Result.DoesNotExist, TypeError, ValueError):
                raise ReviewRefused("No hay un resultado con ese número.", "result_not_found", "result")
            if current_decision(result) is not None:
                raise ReviewRefused("Este punto ya tiene una decisión de la Comisión.", "decided", "result")
            seen = inclination.inclination(inclination.of_results([result])[result.pk])
            if seen != str(kind):
                raise ReviewRefused(
                    "El sistema ya no ve este punto como probable de ese resultado: revíselo de nuevo.",
                    "not_probable", "result", detail={"inclinacion_actual": seen})
            marca = {"probable": {"inclinacion": seen, "version": inclination.INCLINATION_VERSION}}
            return _decide(user, result.pk, Action.CORREGIR, str(kind), note, channel,
                           extra_detail=marca)
    except ReviewRefused as error:
        _refuse_record(error, "confirmar_probable", channel, user, detail)
        raise


# --- Confirmar en bloque (feature 027, T-383, REQ-204) -------------------------------------------

BLOCK_OPERATION = "evaluon.assessment.services.review.confirm_many"

# Con qué se apoya un punto confirmable en bloque (`BlockCheck.ground`).
GROUND_OFFER, GROUND_PORTAL, GROUND_RULE = "oferta", "portal", "regla"

# Por qué un punto no se confirma en bloque: código y frase llana (se le antepone el requisito).
BLOCK_REASONS = {
    "not_found": "no hay un resultado con ese número",
    "other_offer": "no es de esta oferta",
    "replaced": "hay una evaluación más nueva de este requisito: revise la propuesta nueva",
    "decided": "ya tiene una decisión de la Comisión",
    "technical_row": ("es una fila técnica: la resuelve el informe técnico del área, no una "
                      "confirmación"),
    "not_proposed": "el sistema no propone «Cumple» ni «No aplica»",
    "signature": "hay que mirar la firma en el original: se confirma de a uno",
    "no_ground": ("no tiene una cita de la oferta, un dato del Portal ni una regla que lo "
                  "apoye"),
}


@dataclass(frozen=True)
class BlockCheck:
    """Si un resultado se puede confirmar en bloque. `reason` vacío: sí, y `ground` dice con qué se
    apoya (`GROUND_*`); si no, `reason` es el código de `BLOCK_REASONS`."""

    result: Result | None
    result_id: int
    reason: str = ""
    ground: str = ""

    @property
    def confirmable(self):
        return not self.reason

    @property
    def message(self):
        if not self.reason:
            return ""
        number = (f"requisito {self.result.requirement.number}" if self.result is not None
                  else f"resultado {self.result_id}")
        return f"el {number} {BLOCK_REASONS[self.reason]}"


def block_checks(results, *, offer_id=None):
    """`{id del resultado: BlockCheck}`: **la única definición de «confirmable en bloque»**, la que usa
    el servicio (`confirm_many`) y la que usa la pantalla del Cuadro. Un punto lo es si:

    - es el resultado vigente del par (no lo reemplazó una evaluación más nueva) y es de `offer_id`,
      si se dice;
    - la Comisión no decidió nada sobre él (ni confirmó, ni corrigió, ni rechazó);
    - no es una fila técnica por renglón (la decide el ok del informe técnico);
    - el sistema propone «Cumple» (que incluye el «No aplica»: es un «Cumple» con `facts.aplica`
      falso, `not_applicable`); y
    - tiene fundamento: una cita de la oferta, un dato del Portal o `facts["regla"]` (la regla que
      lo decidió y guarda en qué se apoya: cumplimiento por ausencia, forma de garantía u opción no
      usada).

    Un «Cumple» con aviso de firma (`facts.regla = cumple_firma_sin_comprobar`, T-412, REQ-213) nunca
    es confirmable en bloque: la firma no se pudo comprobar leyendo y la Comisión la confirma de a
    uno, después de mirar el original.

    Con una consulta por cada cosa que hay que mirar (vigentes, decisiones y citas), no una por
    punto. Solo lee."""
    results = list(results)
    vigentes = current_results({r.offer_id for r in results},
                               {r.requirement_id for r in results}) if results else {}
    decisions = current_decisions(results)
    cited = {}
    for result_id, kind in (Citation.objects
                            .filter(result__in=[r.pk for r in results],
                                    kind__in=(CitationKind.OFERTA, CitationKind.PORTAL))
                            .values_list("result_id", "kind").order_by("order")):
        cited.setdefault(result_id, set()).add(kind)
    found = {}
    for result in results:
        reason, ground = "", ""
        kinds = cited.get(result.pk, set())
        regla = (result.facts or {}).get("regla")
        if offer_id is not None and result.offer_id != offer_id:
            reason = "other_offer"
        elif vigentes.get((result.offer_id, result.requirement_id)) is None or (
                vigentes[(result.offer_id, result.requirement_id)].pk != result.pk):
            reason = "replaced"
        elif result.pk in decisions:
            reason = "decided"
        elif sheets.is_item_row(result.requirement):
            reason = "technical_row"
        elif result.outcome != Outcome.CUMPLE:
            reason = "not_proposed"
        elif regla == SIGNATURE_RULE:
            # T-412 (REQ-213, ADR-0093): el sistema no pudo ver la firma; alguien mira el original.
            reason = "signature"
        elif CitationKind.OFERTA in kinds:
            ground = GROUND_OFFER
        elif CitationKind.PORTAL in kinds:
            ground = GROUND_PORTAL
        elif regla:
            ground = GROUND_RULE
        else:
            reason = "no_ground"
        found[result.pk] = BlockCheck(result, result.pk, reason, ground)
    return found


@dataclass(frozen=True)
class BlockDecided:
    decided: list  # los `Decided`, uno por punto, en el orden pedido

    @property
    def count(self):
        return len(self.decided)


def _block_ids(result_ids):
    """Los ids pedidos como números, sin repetir y en orden; `ReviewRefused` si no hay ninguno o si
    alguno no es un número."""
    ids = []
    for raw in result_ids or ():
        try:
            number = int(raw)
        except (TypeError, ValueError):
            raise ReviewRefused("No hay un resultado con ese número.", "result_not_found",
                                "result")
        if number not in ids:
            ids.append(number)
    if not ids:
        raise ReviewRefused("Elija al menos un punto para confirmar.", "nothing_chosen",
                            "result")
    return ids


def confirm_many(user, result_ids, *, offer_id, channel=Channel.SCREEN):
    """Confirma en bloque los resultados `result_ids` de la oferta `offer_id` (REQ-204): todos o
    ninguno, en una sola transacción. Pide el mismo rol que `confirm` (evaluador) y vuelve a
    comprobar acá, en el servidor, que cada punto es confirmable en bloque (`block_checks`): si
    alguno no lo es, no confirma ninguno y dice cuál y por qué (`ReviewRefused`, con el rechazo
    registrado). Cada punto pasa por el mismo camino que la confirmación de a uno (`_decide`): su
    propia decisión, con su usuario y su hora, y su propio hecho de auditoría, que además dice que
    vino de un bloque y de cuántos puntos (`block`, `block_points`)."""
    require_commission_role(user, CommissionRole.EVALUATOR, operation=BLOCK_OPERATION,
                            channel=channel)
    detail = {"offer": offer_id, "results": [str(r) for r in (result_ids or ())][:200]}
    try:
        ids = _block_ids(result_ids)
        with transaction.atomic():
            return _confirm_many(user, ids, offer_id, channel)
    except ReviewRefused as error:
        _refuse_record(error, "confirmar_en_bloque", channel, user, detail)
        raise


def _confirm_many(user, ids, offer_id, channel):
    # Se bloquean las filas para que dos pedidos a la vez no confirmen dos veces el mismo punto.
    found = {r.pk: r for r in (Result.objects.select_for_update(of=("self",))
                               .select_related("requirement").filter(pk__in=ids))}
    missing = [i for i in ids if i not in found]
    if missing:
        raise ReviewRefused(f"No se confirmó ningún punto: no hay un resultado con el número "
                            f"{missing[0]}.", "block_refused", "result",
                            detail={"refused": [{"result": i, "reason": "not_found"}
                                                for i in missing]})
    try:
        wanted = int(offer_id)
    except (TypeError, ValueError):
        wanted = None
    checks = block_checks([found[i] for i in ids], offer_id=wanted if wanted is not None else -1)
    refused = [c for c in checks.values() if not c.confirmable]
    if refused:
        raise ReviewRefused(
            "No se confirmó ningún punto: " + "; ".join(c.message for c in refused[:5])
            + ("; y otros más." if len(refused) > 5 else "."), "block_refused", "result",
            detail={"refused": [{"result": c.result_id, "reason": c.reason}
                                for c in refused]})
    extra = {"block": True, "block_points": len(ids)}
    return BlockDecided(decided=[
        _decide(user, i, Action.CONFIRMAR, "", "", channel, extra_detail=extra) for i in ids])


def correct(user, result_id, outcome_after, note, *, channel=Channel.SCREEN):
    return decide(user, result_id, Action.CORREGIR, outcome_after=outcome_after, note=note,
                  channel=channel)


def reject(user, result_id, note, *, channel=Channel.SCREEN):
    return decide(user, result_id, Action.RECHAZAR, note=note, channel=channel)


# --- Historial -----------------------------------------------------------------------------


def history(user, offer_id, requirement_id, *, channel=Channel.SCREEN):
    """El recorrido del par, del resultado más antiguo al vigente: cada propuesta con sus
    fundamentos agrupados por clase y sus decisiones con autor y fecha. Lanza `RoleRejected`
    sin rol de la Comisión y `Result.DoesNotExist` si el par no se evaluó."""
    require_commission_role(user, CommissionRole.OPERATOR, operation=HISTORY_OPERATION,
                            channel=channel)
    results = list(Result.objects.filter(offer_id=offer_id, requirement_id=requirement_id)
                   .select_related("run__matrix_version", "offer", "requirement")
                   .order_by("run__number", "pk"))
    if not results:
        raise Result.DoesNotExist("El par no se evaluó.")
    steps = []
    for result in results:
        rows = list(Citation.objects.filter(result=result).select_related(
            "document", "requirement_quote", "answer__answered_by").order_by("order"))
        steps.append(Stage(
            result=result, run=result.run, is_current=result is results[-1],
            state=state_of(result),
            decisions=list(Decision.objects.filter(result=result).select_related("user")
                           .order_by("at", "pk")),
            citations={kind: [c for c in rows if c.kind == kind]
                       for kind in CitationKind.values}))
    return steps


# --- Lo que la página de un par agrega ------------------------------------------------------


@dataclass
class PairReview:
    state: str
    decision: Decision | None
    can_decide: bool
    outcomes: list


def pair_review(user, page):
    """El estado de la propuesta vigente y si `user` puede decidir sobre ella."""
    decision = current_decision(page.result)
    return PairReview(
        state=PROPOSED if decision is None else _STATES[decision.action], decision=decision,
        can_decide=getattr(user, "commission_role", "") == CommissionRole.EVALUATOR,
        outcomes=[(value, label) for value, label in Outcome.choices
                  if value != page.result.outcome])
