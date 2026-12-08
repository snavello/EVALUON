"""Aceptar o rechazar una propuesta de la segunda lectura (REQ-218, REQ-221; T-432): la propuesta
nunca cambia el resultado vigente por sí sola; aceptar es una decisión de la Comisión por el camino de
siempre, con el fundamento y la cita en la nota; rechazar solo se registra.

Datos inventados (P4); el procedimiento es el de `tests/journey/test_pantallas_028a.py`: la oferta A
tiene f0 y f1 «no se pudo evaluar» (sin determinar) y f5 «no cumple»."""

import pytest
from django.conf import settings
from django.core.exceptions import PermissionDenied

from evaluon.assessment import models as am
from evaluon.assessment.services import review
from evaluon.audit.models import AuditEvent, EventType
from evaluon.audit.models import Outcome as EventOutcome
from evaluon.second_pass import decide
from evaluon.second_pass import models as sp
from tests.journey.test_pantallas_028a import con_nse  # noqa: F401  (fixture)
from tests.second_pass.proposals_case import CITE_TEXT, RATIONALE, propose
from tests.second_pass.test_authorize import on  # noqa: F401  (fixture)

pytestmark = pytest.mark.django_db


def snapshot(case):
    """Lo que dice el sistema de cada punto de la oferta A: resultado y decisiones."""
    return (sorted((r.pk, r.outcome) for r in am.Result.objects.all()),
            sorted(am.Decision.objects.values_list("pk", "result_id", "action", "outcome_after")))


def test_a_proposal_never_changes_the_current_result_by_itself(con_nse, on):
    """REQ-218: guardar la propuesta y mostrarla no cambia ningún resultado ni decisión."""
    a, f = con_nse.offers[0], con_nse.formal
    before = snapshot(con_nse)
    propose(con_nse, a, f[0], con_nse.ra[f[0].pk])
    assert snapshot(con_nse) == before
    assert review.effective_outcome(con_nse.ra[f[0].pk]) == am.Outcome.NO_DETERMINADO


def test_accepting_registers_a_correction_of_the_commission_with_the_note_and_the_reference(
        con_nse, on):
    """REQ-218: «Aceptar» crea una corrección de la Comisión por `review.decide` con el fundamento y la
    cita en la nota, la decisión de la segunda lectura que la nombra y el hecho; no antes."""
    a, f = con_nse.offers[0], con_nse.formal
    base = con_nse.ra[f[0].pk]
    proposal = propose(con_nse, a, f[0], base)
    assert review.current_decision(base) is None and not sp.Decision.objects.exists()
    saved = decide.accept(con_nse.user, proposal.pk)
    correction = review.current_decision(base)
    assert correction.action == am.Action.CORREGIR and correction.outcome_after == "cumple"
    assert correction.user == con_nse.user and saved.decision == correction
    assert correction.note.startswith("Propuesta externa 1 (Claude Opus 5.5, el ")
    assert "autorizada por " + con_nse.user.username in correction.note
    assert RATIONALE in correction.note and CITE_TEXT in correction.note
    assert "página 12" in correction.note and a.documents.first().file_name in correction.note
    assert saved.action == sp.DecisionAction.ACEPTAR and saved.proposal == proposal
    event = AuditEvent.objects.get(event_type=EventType.SECOND_PASS_DECIDE)
    assert event.outcome == EventOutcome.OK and event.detail["proposal"] == proposal.pk
    assert event.detail["decision"] == correction.pk and saved.event == event
    assert review.effective_outcome(base) == "cumple"


def test_accepting_a_proposal_equal_to_the_current_result_is_a_confirmation(con_nse, on):
    """REQ-218: si el resultado propuesto es el que tiene el punto, queda como una confirmación."""
    a, f = con_nse.offers[0], con_nse.formal
    base = con_nse.ra[f[5].pk]
    assert base.outcome == "no_cumple"
    proposal = propose(con_nse, a, f[5], base, outcome="no_cumple")
    decide.accept(con_nse.user, proposal.pk)
    assert review.current_decision(base).action == am.Action.CONFIRMAR


def test_rejecting_asks_for_a_reason_and_only_records_the_rejection(con_nse, on):
    """REQ-218: «Rechazar» pide el motivo y no cambia el resultado: solo la decisión de la segunda
    lectura y su hecho."""
    a, f = con_nse.offers[0], con_nse.formal
    base = con_nse.ra[f[0].pk]
    proposal = propose(con_nse, a, f[0], base)
    before = snapshot(con_nse)
    with pytest.raises(decide.ProposalRefused) as refused:
        decide.reject(con_nse.user, proposal.pk, "   ")
    assert str(refused.value) == "Escriba el motivo del rechazo."
    assert not sp.Decision.objects.exists()
    saved = decide.reject(con_nse.user, proposal.pk, "No coincide con el pliego.")
    assert saved.action == sp.DecisionAction.RECHAZAR and saved.decision is None
    assert saved.note == "No coincide con el pliego."
    assert snapshot(con_nse) == before
    event = AuditEvent.objects.get(event_type=EventType.SECOND_PASS_DECIDE,
                                   outcome=EventOutcome.OK)
    assert event.detail["action"] == "rechazar" and event.detail["proposal"] == proposal.pk


@pytest.mark.parametrize("who", ["operator_user", "no_commission_user"])
def test_only_an_evaluator_accepts_or_rejects_and_the_refusal_is_recorded(con_nse, on, who,
                                                                          request):
    """REQ-218: el operador y un usuario sin rol de la Comisión no deciden: el rol se comprueba en el
    servicio, queda el hecho `rejected` y no se guarda nada."""
    user = request.getfixturevalue(who)
    a, f = con_nse.offers[0], con_nse.formal
    proposal = propose(con_nse, a, f[0], con_nse.ra[f[0].pk])
    before = snapshot(con_nse)
    for call in (lambda: decide.accept(user, proposal.pk),
                 lambda: decide.reject(user, proposal.pk, "No sirve.")):
        with pytest.raises(PermissionDenied):
            call()
    assert snapshot(con_nse) == before and not sp.Decision.objects.exists()
    assert AuditEvent.objects.filter(event_type=EventType.REJECTED, user=user).count() == 2


@pytest.mark.parametrize("outcome,model_outcome", [("no_aplica", "no_aplica"),
                                                   ("no_determinado", "cumple"),
                                                   ("no_determinado", "no_determinado")])
def test_a_not_applicable_or_undetermined_proposal_is_not_decided_from_here(
        con_nse, on, outcome, model_outcome):
    """REQ-218 (decisión del responsable, 2026-12-08): «No aplica» y «No determinado» no se aceptan ni
    se rechazan desde el punto; el punto sigue como estaba."""
    a, f = con_nse.offers[0], con_nse.formal
    proposal = propose(con_nse, a, f[0], con_nse.ra[f[0].pk], outcome=outcome,
                       outcome_model=model_outcome, citations=None)
    before = snapshot(con_nse)
    for call in (lambda: decide.accept(con_nse.user, proposal.pk),
                 lambda: decide.reject(con_nse.user, proposal.pk, "Motivo.")):
        with pytest.raises(decide.ProposalRefused) as refused:
            call()
        assert refused.value.reason == "no_decidible"
    assert snapshot(con_nse) == before and not sp.Decision.objects.exists()


@pytest.mark.parametrize("status", ["sin_respuesta", "bloqueada", "tope"])
def test_a_proposal_that_did_not_arrive_is_not_decided(con_nse, on, status):
    """REQ-218: sin respuesta, bloqueada o detenida por el tope: no hay nada que aceptar."""
    a, f = con_nse.offers[0], con_nse.formal
    proposal = propose(con_nse, a, f[0], con_nse.ra[f[0].pk], status=status)
    with pytest.raises(decide.ProposalRefused):
        decide.accept(con_nse.user, proposal.pk)
    assert not sp.Decision.objects.exists()


def test_a_decided_a_replaced_or_already_resolved_proposal_is_refused_and_recorded(con_nse, on):
    """REQ-218: una propuesta ya decidida, una con otra más nueva del punto o un punto que la Comisión
    ya decidió no se aceptan; cada rechazo deja su hecho `rejected` con el motivo."""
    a, f = con_nse.offers[0], con_nse.formal
    old = propose(con_nse, a, f[0], con_nse.ra[f[0].pk])
    new = propose(con_nse, a, f[0], con_nse.ra[f[0].pk])
    with pytest.raises(decide.ProposalRefused) as refused:
        decide.accept(con_nse.user, old.pk)
    assert refused.value.reason == "propuesta_reemplazada"
    decide.reject(con_nse.user, new.pk, "No sirve.")
    with pytest.raises(decide.ProposalRefused) as again:
        decide.accept(con_nse.user, new.pk)
    assert again.value.reason == "ya_decidida"
    other = propose(con_nse, a, f[1], con_nse.ra[f[1].pk])
    review.decide(con_nse.user, con_nse.ra[f[1].pk].pk, am.Action.CORREGIR, outcome_after="cumple",
                  note="Lo vi a mano.")
    with pytest.raises(decide.ProposalRefused) as decided:
        decide.accept(con_nse.user, other.pk)
    assert decided.value.reason == "punto_decidido"
    reasons = set(AuditEvent.objects.filter(
        event_type=EventType.SECOND_PASS_DECIDE, outcome=EventOutcome.REJECTED)
        .values_list("detail__motivo", flat=True))
    assert reasons == {"propuesta_reemplazada", "ya_decidida", "punto_decidido"}


def test_a_newer_result_of_the_point_refuses_with_the_usual_message_and_changes_nothing(
        con_nse, on):
    """REQ-218: si el par tiene un resultado más nuevo, `review.decide` rechaza con su mensaje de
    siempre: no queda ninguna decisión ni de la Comisión ni de la segunda lectura."""
    a, f = con_nse.offers[0], con_nse.formal
    proposal = propose(con_nse, a, f[0], con_nse.ra[f[0].pk])
    old = con_nse.ra[f[0].pk]
    run = am.Run.objects.create(
        request=old.run.request, offer=a, matrix_version=old.run.matrix_version, number=2,
        channel=am.Channel.SCREEN, documents=[], norms={}, models_used={}, parameters={},
        prompt_versions={})
    am.Result.objects.create(run=run, offer=a, requirement=f[0], outcome=am.Outcome.CUMPLE,
                             exigence=am.Exigence.CONDICION, explanation="Más nueva.", facts={})
    with pytest.raises(review.ReviewRefused) as refused:
        decide.accept(con_nse.user, proposal.pk)
    assert "evaluación más nueva" in str(refused.value)
    assert not sp.Decision.objects.exists() and not am.Decision.objects.filter(
        result=con_nse.ra[f[0].pk]).exists()


def test_with_the_function_off_nothing_is_accepted_or_rejected(con_nse, monkeypatch):
    """REQ-221: apagada la función, el servicio rechaza aunque haya propuestas guardadas."""
    monkeypatch.setattr(settings, "EXTERNAL_ENABLED", False)
    a, f = con_nse.offers[0], con_nse.formal
    proposal = propose(con_nse, a, f[0], con_nse.ra[f[0].pk])
    for call in (lambda: decide.accept(con_nse.user, proposal.pk),
                 lambda: decide.reject(con_nse.user, proposal.pk, "Motivo.")):
        with pytest.raises(decide.ProposalRefused) as refused:
            call()
        assert refused.value.reason == "funcion_apagada"
    assert not sp.Decision.objects.exists()
