"""Fixtures de la feature 030 (segunda pasada con un modelo externo; T-423).

Reutiliza los de la 004 (procedimiento del caso chico, matriz validada, oferta con documentos
leídos y usuarios de la Comisión) y arma una fila de cada tabla de la segunda pasada. Datos
inventados (P4).
"""

from decimal import Decimal
from types import SimpleNamespace

import pytest

from evaluon.audit import services as audit
from evaluon.audit.models import Channel, EventType, Outcome
from evaluon.second_pass import models as sp
from tests.assessment.conftest import (  # noqa: F401 - fixtures de la 004, la 008 y la 003
    evaluator_user,
    expected,
    matrix,
    no_commission_user,
    offer,
    operator_user,
    procedure,
    rows as assessment_rows,
)


@pytest.fixture
def rows(assessment_rows, matrix, offer, evaluator_user):
    """Una fila de cada tabla de la segunda pasada (`SimpleNamespace`), sobre la oferta de la 004."""
    document = assessment_rows.document
    document_class = sp.DocumentClass.objects.create(
        document=document, reading=assessment_rows.reading, kind=sp.DocumentKind.OTRO,
        reason=sp.ClassReason.OTRO_CONFIRMADO, windows=[{"pages": [1, 2], "clase": "otro"}],
        instruction_version="clase-documento-v1", instruction_sha256="0" * 64,
        model="modelo-local-inventado")
    event = audit.record(EventType.SECOND_PASS_AUTH, outcome=Outcome.OK,
                         channel=Channel.SCREEN, user=evaluator_user)
    authorization = sp.Authorization.objects.create(
        procedure=matrix.procedure, user=evaluator_user, provider="anthropic",
        host="api.anthropic.com", model="claude-opus-5-5", mode=sp.Mode.DIRECTO,
        parameters={"effort": "medium", "thinking": "adaptive", "max_tokens": 6000},
        estimate_usd=Decimal("0.8000"), case_cap_usd=Decimal("2.0000"),
        spent_before_usd=Decimal("0.0000"), list_sha256="1" * 64,
        plan={"ofertas": []}, event=event)
    proposal = sp.Proposal.objects.create(
        authorization=authorization, offer=offer, requirement=assessment_rows.requirement,
        base_result=assessment_rows.result, status=sp.ProposalStatus.PROPUESTA,
        outcome_model=sp.ProposalOutcome.CUMPLE, outcome=sp.ProposalOutcome.CUMPLE,
        rationale="Lo dice el anexo.", citations=[], discarded=[], request_event=event,
        cost_usd=Decimal("0.120000"), model="claude-opus-5-5")
    decision_event = audit.record(EventType.SECOND_PASS_DECIDE, outcome=Outcome.OK,
                                  channel=Channel.SCREEN, user=evaluator_user)
    decision = sp.Decision.objects.create(
        proposal=proposal, action=sp.DecisionAction.RECHAZAR, user=evaluator_user,
        note="No coincide con el pliego.", event=decision_event)
    return SimpleNamespace(
        document=document, requirement=assessment_rows.requirement, offer=offer,
        document_class=document_class, authorization=authorization, proposal=proposal,
        decision=decision, event=event, decision_event=decision_event,
        evaluator=evaluator_user)
