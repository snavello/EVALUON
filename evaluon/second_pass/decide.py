"""Aceptar o rechazar una propuesta de la segunda lectura externa (REQ-218, REQ-221; plan 030; ADR-0100;
T-432).

La propuesta nunca cambia el resultado vigente por sí sola (P3). Acá la Comisión hace algo con ella:

- `accept(user, proposal_id)`: solo un evaluador. Llama a `review.decide` por el camino de siempre:
  «corregir» con el resultado propuesto, o «confirmar» si el resultado propuesto es el mismo que
  tiene el punto, con una nota «Propuesta externa N» que lleva el fundamento y las citas. Guarda
  `second_pass.Decision` (con la decisión de la Comisión que se creó) y el hecho `second_pass_decide`.
  Todo en una transacción. Un resultado más nuevo del par lo rechaza `review.decide` con el mensaje de
  siempre.
- `reject(user, proposal_id, note)`: solo un evaluador. Pide el motivo y solo deja registrado el
  rechazo (`second_pass.Decision` y su hecho): el punto no cambia.

No se ofrece aceptar ni rechazar una propuesta «No aplica» (decisión del responsable, 2026-12-08: una
decisión de la Comisión no puede expresar «No aplica»; la Comisión resuelve el punto con las opciones
de siempre) ni una «No determinado» ni una que no llegó (sin respuesta, bloqueada, detenida por el
tope). Tampoco la que ya tiene una decisión, la que tiene una más nueva del mismo punto ni la de un
punto que la Comisión ya decidió. Apagada la función (REQ-221), todo se rechaza.

El rol se comprueba antes de leer nada (`require_commission_role`): un operador, un rol de lectura o un
usuario sin rol deja el hecho `rejected` y no se guarda nada. El resto de los rechazos deja un hecho
`second_pass_decide` en resultado `rejected` con el motivo, sin texto de documentos.
"""

from django.db import transaction

from evaluon.accounts.models import CommissionRole
from evaluon.accounts.permissions import require_commission_role
from evaluon.assessment.models import Action
from evaluon.assessment.services import review
from evaluon.audit import services as audit
from evaluon.audit.models import Channel, EventType, Outcome
from evaluon.second_pass import authorize
from evaluon.second_pass.models import (
    Decision,
    DecisionAction,
    Proposal,
    ProposalOutcome,
    ProposalStatus,
)

OPERATION_ACCEPT = "evaluon.second_pass.decide.accept"
OPERATION_REJECT = "evaluon.second_pass.decide.reject"

# Lo que se puede aceptar o rechazar: el resultado propuesto que la Comisión sabe expresar.
DECIDABLE_OUTCOMES = (ProposalOutcome.CUMPLE, ProposalOutcome.NO_CUMPLE)


class ProposalRefused(ValueError):
    """No se guardó nada. `reason` es el motivo que queda en el registro; el mensaje es para la
    persona, en español llano."""

    def __init__(self, message, reason):
        super().__init__(message)
        self.reason = reason


def decidable(proposal):
    """Si la propuesta es de las que se aceptan o rechazan desde el punto."""
    return (proposal.status == ProposalStatus.PROPUESTA
            and proposal.outcome in DECIDABLE_OUTCOMES)


def can_decide(user):
    """Solo el evaluador de la Comisión acepta o rechaza."""
    return bool(user is not None and getattr(user, "is_authenticated", False)
                and user.is_active and user.commission_role == CommissionRole.EVALUATOR)


def _event_detail(proposal, **extra):
    return {"proposal": proposal.pk, "offer": proposal.offer_id,
            "requirement": proposal.requirement_id, "resultado_propuesto": proposal.outcome,
            **extra}


def _check(user, proposal):
    """Las condiciones de una decisión sobre `proposal` (la fila ya bloqueada). Levanta
    `ProposalRefused` sin guardar el hecho: lo guarda quien llama, fuera de la transacción."""
    if not decidable(proposal):
        raise ProposalRefused("Esta propuesta no se puede aceptar ni rechazar desde acá. La "
                              "Comisión resuelve el punto con las opciones de siempre.",
                              "no_decidible")
    newer = (Proposal.objects.filter(offer_id=proposal.offer_id,
                                     requirement_id=proposal.requirement_id)
             .exclude(pk=proposal.pk).filter(pk__gt=proposal.pk).exists())
    if newer:
        raise ProposalRefused("Hay una propuesta más nueva de este punto: revísela.",
                              "propuesta_reemplazada")
    if Decision.objects.filter(proposal=proposal).exists():
        raise ProposalRefused("Esta propuesta ya se aceptó o se rechazó.", "ya_decidida")
    if proposal.base_result is None:
        raise ProposalRefused("Este punto no tiene un resultado del sistema sobre el que decidir.",
                              "sin_resultado")
    if review.current_decision(proposal.base_result) is not None:
        raise ProposalRefused("La Comisión ya decidió este punto.", "punto_decidido")


def _locked(proposal_id):
    try:
        return (Proposal.objects.select_for_update(of=("self",))
                .select_related("authorization__user", "base_result", "offer", "requirement")
                .get(pk=proposal_id))
    except (Proposal.DoesNotExist, TypeError, ValueError):
        raise ProposalRefused("No hay una propuesta con ese número.", "no_existe")


def _ordinal(proposal):
    """El número de la propuesta entre las de su punto («Propuesta externa 2»)."""
    return (Proposal.objects.filter(offer_id=proposal.offer_id, requirement_id=proposal.requirement_id,
                                    pk__lte=proposal.pk).count())


def note_for(proposal):
    """La nota de la decisión de la Comisión al aceptar: de dónde salió, el fundamento y cada cita
    con su archivo y su página."""
    from evaluon.second_pass.proposal_block import day, model_name, person

    authorization = proposal.authorization
    lines = [f"Propuesta externa {_ordinal(proposal)} "
             f"({model_name(proposal.model or authorization.model)}, el {day(proposal.created_at)}, "
             f"autorizada por {person(authorization.user)})."]
    if (proposal.rationale or "").strip():
        lines.append(f"Por qué: {proposal.rationale.strip()}")
    for item in proposal.citations or []:
        if not isinstance(item, dict) or not item.get("texto"):
            continue
        where = ", ".join(part for part in (
            item.get("archivo") or "", f"página {item['pagina']}" if item.get("pagina") else "")
            if part)
        lines.append(f"Dónde lo dice: «{item['texto']}»" + (f" ({where})" if where else ""))
    return "\n".join(lines)


def accept(user, proposal_id, *, channel=Channel.SCREEN):
    """«Aceptar la propuesta». Devuelve la `Decision` de la segunda lectura."""
    require_commission_role(user, CommissionRole.EVALUATOR, operation=OPERATION_ACCEPT,
                            channel=channel)
    if not authorize.enabled():
        raise ProposalRefused("La segunda lectura con un modelo externo no está activa.",
                              "funcion_apagada")
    refused = None
    with transaction.atomic():
        try:
            proposal = _locked(proposal_id)
            _check(user, proposal)
            outcome = proposal.outcome
            action = (Action.CONFIRMAR if proposal.base_result.outcome == outcome
                      else Action.CORREGIR)
            note = note_for(proposal)
            try:
                decided = review.decide(
                    user, proposal.base_result_id, action,
                    outcome_after=outcome if action == Action.CORREGIR else "", note=note,
                    channel=channel)
            except review.ReviewRefused as error:
                # El rechazo ya quedó registrado por `review.decide`; se vuelve a levantar al salir de
                # la transacción para que ese registro no se pierda con la vuelta atrás.
                refused = error
            else:
                event = audit.record(
                    EventType.SECOND_PASS_DECIDE, outcome=Outcome.OK, channel=channel, user=user,
                    detail=_event_detail(proposal, action=DecisionAction.ACEPTAR,
                                         decision=decided.decision.pk,
                                         accion_de_la_comision=action))
                return Decision.objects.create(
                    proposal=proposal, action=DecisionAction.ACEPTAR, user=user, note=note,
                    decision=decided.decision, event=event)
        except ProposalRefused as error:
            refused = error
    if isinstance(refused, ProposalRefused):
        _record_refusal(user, proposal_id, refused, DecisionAction.ACEPTAR, channel)
    raise refused


def reject(user, proposal_id, note, *, channel=Channel.SCREEN):
    """«Rechazar la propuesta»: pide el motivo y solo deja el rechazo registrado. No cambia el
    resultado del punto."""
    require_commission_role(user, CommissionRole.EVALUATOR, operation=OPERATION_REJECT,
                            channel=channel)
    if not authorize.enabled():
        raise ProposalRefused("La segunda lectura con un modelo externo no está activa.",
                              "funcion_apagada")
    note = (note or "").strip()
    refused = None
    with transaction.atomic():
        try:
            proposal = _locked(proposal_id)
            _check(user, proposal)
            if not note:
                raise ProposalRefused("Escriba el motivo del rechazo.", "motivo_obligatorio")
            event = audit.record(
                EventType.SECOND_PASS_DECIDE, outcome=Outcome.OK, channel=channel, user=user,
                detail=_event_detail(proposal, action=DecisionAction.RECHAZAR, note=note))
            return Decision.objects.create(
                proposal=proposal, action=DecisionAction.RECHAZAR, user=user, note=note,
                event=event)
        except ProposalRefused as error:
            refused = error
    _record_refusal(user, proposal_id, refused, DecisionAction.RECHAZAR, channel)
    raise refused


def _record_refusal(user, proposal_id, error, action, channel):
    """El hecho de un rechazo que no es de rol, ya fuera de la transacción (para que no se pierda)."""
    if error.reason == "no_existe":
        detail = {"proposal": str(proposal_id)[:20], "action": action, "motivo": error.reason}
    else:
        proposal = Proposal.objects.filter(pk=proposal_id).first()
        detail = (_event_detail(proposal, action=action, motivo=error.reason)
                  if proposal else {"action": action, "motivo": error.reason})
    audit.record(EventType.SECOND_PASS_DECIDE, outcome=Outcome.REJECTED, channel=channel, user=user,
                 detail=detail)
