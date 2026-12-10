"""El esquema de la segunda pasada: solo inserción, valores válidos y unicidad (REQ-216, REQ-221;
plan 030, «Modelo de datos»; ADR-0100 y ADR-0101; T-423)."""

import pytest
from django.db import IntegrityError, connection, transaction

from evaluon.audit.models import EventType
from evaluon.second_pass import models as sp

pytestmark = pytest.mark.django_db

TABLES = ("second_pass_document_class", "second_pass_authorization",
          "second_pass_proposal", "second_pass_decision")


@pytest.mark.parametrize("table", TABLES)
def test_every_table_is_insert_only(rows, table):
    """REQ-216 (P3, P6): ninguna de las cuatro tablas admite UPDATE ni DELETE, ni por SQL."""
    with pytest.raises(Exception, match="solo admite agregar filas"), transaction.atomic():
        with connection.cursor() as cursor:
            cursor.execute(f"UPDATE {table} SET id = id")
    with pytest.raises(Exception, match="solo admite agregar filas"), transaction.atomic():
        with connection.cursor() as cursor:
            cursor.execute(f"DELETE FROM {table}")


def test_a_proposal_cannot_be_overwritten_from_the_model(rows):
    """REQ-216: una propuesta no se pisa desde el modelo ni con `update()`."""
    rows.proposal.outcome = sp.ProposalOutcome.NO_CUMPLE
    with pytest.raises(Exception, match="solo admite agregar filas"), transaction.atomic():
        rows.proposal.save()
    with pytest.raises(Exception, match="solo admite agregar filas"), transaction.atomic():
        sp.Proposal.objects.filter(pk=rows.proposal.pk).update(rationale="otra")
    assert sp.Proposal.objects.get(pk=rows.proposal.pk).outcome == sp.ProposalOutcome.CUMPLE


@pytest.mark.parametrize("field,value", [
    ("kind", "secreto"), ("reason", "porque si")])
def test_a_document_class_outside_the_list_is_rejected(rows, field, value):
    """REQ-217: la clase de un documento y su motivo son de una lista cerrada."""
    values = dict(document=rows.document, kind=sp.DocumentKind.DUDOSO,
                  reason=sp.ClassReason.SIN_LECTURA, windows=[],
                  instruction_version="v", instruction_sha256="0" * 64, model="m")
    values[field] = value
    with pytest.raises(IntegrityError), transaction.atomic():
        sp.DocumentClass.objects.create(**values)


@pytest.mark.parametrize("field,value", [
    ("status", "enviada"), ("outcome", "quizas"), ("outcome_model", "quizas")])
def test_a_proposal_outside_the_lists_is_rejected(rows, matrix, field, value):
    """REQ-218: el estado y el resultado de una propuesta son de una lista cerrada."""
    other = matrix.version.requirements.exclude(pk=rows.requirement.pk).first()
    requirement = other or rows.requirement
    values = dict(authorization=rows.authorization, offer=rows.offer, requirement=requirement,
                  status=sp.ProposalStatus.SIN_RESPUESTA)
    values[field] = value
    if requirement == rows.requirement:
        # Sin otro requisito en la matriz, otra autorización evita chocar con la unicidad.
        values["authorization"] = sp.Authorization.objects.create(
            procedure=rows.authorization.procedure, user=rows.evaluator, provider="anthropic",
            host="api.anthropic.com", model="claude-opus-5-5", mode=sp.Mode.DIRECTO,
            estimate_usd=0, case_cap_usd=2, spent_before_usd=0, list_sha256="2" * 64,
            plan={}, event=rows.event)
    with pytest.raises(IntegrityError), transaction.atomic():
        sp.Proposal.objects.create(**values)


def test_a_decision_action_and_an_authorization_mode_outside_the_lists_are_rejected(rows):
    """REQ-216, REQ-218: la acción sobre una propuesta y el modo del pedido son de lista cerrada."""
    with pytest.raises(IntegrityError), transaction.atomic():
        sp.Decision.objects.create(
            proposal=rows.proposal, action="archivar", user=rows.evaluator,
            event=rows.decision_event)
    with pytest.raises(IntegrityError), transaction.atomic():
        sp.Authorization.objects.create(
            procedure=rows.authorization.procedure, user=rows.evaluator, provider="anthropic",
            host="api.anthropic.com", model="claude-opus-5-5", mode="paralelo",
            estimate_usd=0, case_cap_usd=2, spent_before_usd=0, list_sha256="3" * 64,
            plan={}, event=rows.event)


def test_there_is_one_proposal_per_authorization_offer_and_requirement(rows):
    """REQ-216: único por (autorización, oferta, requisito)."""
    with pytest.raises(IntegrityError), transaction.atomic():
        sp.Proposal.objects.create(
            authorization=rows.authorization, offer=rows.offer, requirement=rows.requirement,
            status=sp.ProposalStatus.SIN_RESPUESTA)


def test_a_proposal_creates_no_assessment_result(rows):
    """REQ-218: la propuesta externa vive aparte: el único `Result` es el vigente que ya había,
    y la propuesta lo nombra sin reemplazarlo."""
    from evaluon.assessment.models import Result

    assert Result.objects.count() == 1
    assert rows.proposal.base_result == Result.objects.get()


def test_the_new_audit_event_types_exist_and_fit_the_column():
    """REQ-216: los cuatro hechos nuevos son del registro y entran en el campo `event_type`."""
    names = ("second_pass_auth", "second_pass_class", "second_pass_prop", "second_pass_decide")
    assert {t.value for t in EventType} >= set(names)
    assert max(len(n) for n in names) <= 20


def test_the_audit_event_with_a_new_type_is_stored(rows):
    """REQ-216: el hecho de una autorización se guarda con su tipo nuevo."""
    assert rows.event.event_type == EventType.SECOND_PASS_AUTH
    assert rows.decision_event.event_type == EventType.SECOND_PASS_DECIDE


# --- T-479 (spec 033): la etapa de la autorización ---------------------------------------


def _new_authorization(rows, **extra):
    return sp.Authorization.objects.create(
        procedure=rows.authorization.procedure, user=rows.evaluator, provider="anthropic",
        host="api.anthropic.com", model="claude-sonnet-5-5", mode=sp.Mode.DIRECTO,
        estimate_usd=0, case_cap_usd=5, spent_before_usd=0, list_sha256="4" * 64,
        plan={}, event=rows.event, **extra)


def test_an_authorization_has_a_stage_and_the_default_is_the_reread(rows):
    """REQ-241: la autorización dice de qué etapa es; sin decirlo es la relectura de la 030."""
    assert sp.Stage.RELECTURA == "relectura" and sp.Stage.VERIFICADOR == "verificador"
    assert rows.authorization.stage == "relectura"
    assert _new_authorization(rows, stage=sp.Stage.VERIFICADOR).stage == "verificador"
    assert sp.Authorization.objects.get(pk=rows.authorization.pk).stage == "relectura"


def test_a_stage_outside_the_two_is_rejected(rows):
    """REQ-241: la etapa es de una lista cerrada de dos valores."""
    with pytest.raises(IntegrityError), transaction.atomic():
        _new_authorization(rows, stage="otra")
