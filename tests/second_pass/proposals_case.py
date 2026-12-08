"""Ayudas de las pruebas de la propuesta en el punto (T-432): propuestas guardadas directo, sin
el modelo ni la red, sobre el procedimiento inventado de `tests/journey/test_pantallas_028a.py`.
Datos inventados (P4)."""

from decimal import Decimal

from evaluon.audit import services as audit
from evaluon.audit.models import Channel, EventType, Outcome
from evaluon.second_pass import models as sp

CITE_TEXT = "Suma asegurada por acontecimiento: $ 8.000.000 (pesos ocho millones)."
RATIONALE = "La póliza presentada cubre más que el mínimo que pide el pliego."


def authorization(procedure, user, *, model="claude-opus-5-5"):
    event = audit.record(EventType.SECOND_PASS_AUTH, outcome=Outcome.OK, channel=Channel.SCREEN,
                         user=user)
    return sp.Authorization.objects.create(
        procedure=procedure, user=user, provider="anthropic", host="api.anthropic.com",
        model=model, mode=sp.Mode.DIRECTO,
        parameters={"effort": "medium", "thinking": "adaptive", "max_tokens": 6000},
        estimate_usd=Decimal("0.8"), case_cap_usd=Decimal("2"), spent_before_usd=Decimal("0"),
        list_sha256="1" * 64, plan={"ofertas": []}, event=event)


def propose(case, offer, requirement, base, *, outcome="cumple", outcome_model=None,
            status="propuesta", citations="auto", discarded=(), rationale=RATIONALE,
            model="claude-opus-5-5", by=None):
    """Una propuesta guardada del punto (`offer`, `requirement`) cuyo resultado vigente al pedir es
    `base`. `citations="auto"`: una cita literal del primer documento de la oferta."""
    user = by or case.user
    if citations == "auto":
        document = offer.documents.first()
        citations = [{"documento": document.pk, "texto": CITE_TEXT, "nivel": 1, "pagina": 12,
                      "archivo": document.file_name}]
    elif citations is None:
        citations = []
    if status != sp.ProposalStatus.PROPUESTA:
        outcome = outcome_model = ""
        rationale = ""
        citations = []
    return sp.Proposal.objects.create(
        authorization=authorization(case.procedure, user), offer=offer, requirement=requirement,
        base_result=base, status=status, outcome_model=outcome if outcome_model is None
        else outcome_model, outcome=outcome, rationale=rationale, citations=citations,
        discarded=list(discarded), cost_usd=Decimal("0.1"), model=model)
