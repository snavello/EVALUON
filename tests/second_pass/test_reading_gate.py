"""La decisión previa de la segunda lectura de los «Cumple» (`reading_gate`; T-480; REQ-240, REQ-245;
ADR-0107, ADR-0108): para un punto candidato dice si puede enviarse o, si no, con qué motivo de una
lista cerrada. La garantía es la puerta (`test_guard_verificador.py`); esta función es para que la
pantalla y el registro muestren «no sale» y por qué. Todo el texto es inventado (P4).
"""

from types import SimpleNamespace

import pytest

from evaluon.assessment import combine, verifier
from evaluon.assessment import models as am
from evaluon.audit import services as audit
from evaluon.audit.models import Channel, EventType, Outcome
from evaluon.offers.services import document_history
from evaluon.second_pass import classify as classifier
from evaluon.second_pass import models as sp
from evaluon.second_pass import reading_gate
from tests.offers.conftest import (  # noqa: F401 - fixtures de la 008 y la 003
    evaluator_user,
    expected,
    make_offer,
    matrix,
    operator_user,
    procedure,
)

pytestmark = pytest.mark.django_db

TEXT = "Presentar la nota firmada por el oferente."
CLASS_KEYS = ("identidad", "tributario", "previsional", "sanciones", "dudoso")


@pytest.fixture
def case(matrix, operator_user, evaluator_user):
    names = {"otro": "otro.pdf", "otro2": "otro2.pdf", "sinclase": "sinclase.pdf",
             "hoja": "hoja.pdf", **{c: f"{c}.pdf" for c in CLASS_KEYS}}
    offer = make_offer(matrix.procedure, operator_user, "Oferente inventado",
                       {file: ["Texto inventado CENTINELA."] for file in names.values()},
                       kinds={"hoja.pdf": "compliance"})
    documents = {key: offer.documents.get(file_name=file) for key, file in names.items()}
    version, sha = classifier.instruction()
    for key, document in documents.items():
        if key in ("sinclase",):
            continue
        kind = key if key in CLASS_KEYS else "otro"
        sp.DocumentClass.objects.create(
            document=document, reading=document.readings.order_by("-sequence").first(), kind=kind,
            reason=sp.ClassReason.OTRO_CONFIRMADO, windows=[], instruction_version=version,
            instruction_sha256=sha, model="modelo-inventado")
    return SimpleNamespace(matrix=matrix, offer=offer, documents=documents, user=evaluator_user,
                           requirement=matrix.version.requirements.order_by("number").first())


def cell(case, *keys, outcome=combine.OUT_CUMPLE, facts=None, group=()):
    citations = [SimpleNamespace(document=case.documents[k], page=1, text="Texto citado.",
                                 reading=None, char_start=0, char_end=5) for k in keys]
    combined = combine.Combined(outcome=outcome, citations=citations, facts=facts or {},
                                explanation="Explicación.")
    return verifier.Cell(
        requirement=SimpleNamespace(pk=case.requirement.pk, number=1),
        text=SimpleNamespace(context=TEXT, text=TEXT, quotes=[SimpleNamespace(text=TEXT)]),
        combined=combined, group_documents=tuple(group) or tuple(case.documents[k].pk for k in keys))


def saved_result(case, *, facts=None, decide=False):
    request = am.Request.objects.create(
        procedure=case.matrix.procedure, matrix_version=case.matrix.version,
        offers=[case.offer.pk], requirements=None, cause=am.Cause.MATRIZ,
        requested_by=case.user)
    number = am.Run.objects.filter(offer=case.offer).count() + 1
    run = am.Run.objects.create(
        request=request, offer=case.offer, matrix_version=case.matrix.version, number=number,
        channel=am.Channel.SCREEN, documents=[], norms={}, models_used={}, parameters={},
        prompt_versions={})
    result = am.Result.objects.create(run=run, offer=case.offer, requirement=case.requirement,
                                      outcome=am.Outcome.CUMPLE, facts=facts or {})
    if decide:
        event = audit.record(EventType.EVAL_DECISION, outcome=Outcome.OK, channel=Channel.SCREEN,
                             user=case.user)
        am.Decision.objects.create(result=result, action=am.Action.CONFIRMAR, user=case.user,
                                   event=event)
    return result


def test_the_closed_list_of_reasons_contains_the_ones_of_the_verifier():
    """REQ-240: los motivos de `skip_reason` son los mismos que los de esta lista (no se repiten a
    mano con otro nombre) y la lista no tiene repetidos."""
    assert set(reading_gate.SKIP_REASONS) == {
        verifier.SKIP_OUTCOME, verifier.SKIP_RULE, verifier.SKIP_CRITERION,
        verifier.SKIP_NO_CITATION, verifier.SKIP_EXTERNAL, verifier.SKIP_COMPLIANCE}
    assert len(set(reading_gate.REASONS)) == len(reading_gate.REASONS) == 15
    assert reading_gate.REASONS[-1] == "sin_autorizacion"


def test_a_cumple_that_cites_a_class_otro_can_be_sent(case):
    """REQ-240: un «Cumple» con cita en un documento vigente de clase `otro`, sin decisión ni
    segunda lectura, puede enviarse: motivo `None`."""
    verdict = reading_gate.decide(cell(case, "otro"), result=saved_result(case))
    assert verdict.can_send and verdict.reason is None
    assert reading_gate.reason(cell(case, "otro", "otro2")) is None


@pytest.mark.parametrize("kind", CLASS_KEYS)
def test_each_reserved_class_and_dudoso_gives_its_own_reason(case, kind):
    """REQ-240: cada clase reservada y `dudoso` da su motivo (`documento_<clase>`), con el documento
    que lo causa; vale aunque otro documento citado sea `otro`."""
    expected_reason = "documento_dudoso" if kind == "dudoso" else f"documento_{kind}"
    verdict = reading_gate.decide(cell(case, "otro", kind))
    assert verdict.reason == expected_reason and not verdict.can_send
    assert verdict.document_id == case.documents[kind].pk and verdict.kind == kind


def test_an_unclassified_or_not_current_document_is_sin_clasificar(case, operator_user):
    """REQ-240: sin clase vigente (o de una instrucción vieja), o un documento que ya no es vigente,
    no es `otro`: `documento_sin_clasificar`."""
    verdict = reading_gate.decide(cell(case, "sinclase"))
    assert (verdict.reason, verdict.kind) == ("documento_sin_clasificar", None)
    # Una fila de una instrucción vieja no cuenta: el documento sin ninguna fila vigente queda sin
    # clasificar aunque la vieja diga `otro`.
    other = case.documents["sinclase"]
    sp.DocumentClass.objects.create(
        document=other, reading=other.readings.order_by("-sequence").first(), kind="otro",
        reason=sp.ClassReason.OTRO_CONFIRMADO, windows=[],
        instruction_version="clase-documento-v0", instruction_sha256="0" * 64, model="m")
    assert reading_gate.reason(cell(case, "sinclase")) == "documento_sin_clasificar"
    withdrawn = case.documents["otro"]
    document_history.withdraw(operator_user, withdrawn, note="retirado")
    assert reading_gate.reason(cell(case, "otro")) == "documento_sin_clasificar"


def test_the_compliance_sheet_is_the_reason_of_the_verifier(case):
    """REQ-240: la hoja de compliance (reservada) se descarta con el motivo de `skip_reason`."""
    reserved = {case.documents["hoja"].pk}
    assert reading_gate.reason(cell(case, "otro", "hoja"), reserved=reserved) == (
        "documento_compliance")
    assert reading_gate.reason(cell(case, "otro", group=(case.documents["hoja"].pk,)),
                               reserved=reserved) == "documento_compliance"


def test_the_reasons_of_skip_reason_come_first(case):
    """REQ-240: no concluye, regla que decide sola, criterio de la Comisión y sin cita se dicen antes
    que cualquier clase (aunque el documento citado sea reservado)."""
    assert reading_gate.reason(cell(case, "tributario", outcome=combine.OUT_NO_DETERMINADO)) == (
        "no_concluye")
    assert reading_gate.reason(cell(case, "tributario", facts={"criterios": ["x"]})) == (
        "criterio_de_la_comision")
    assert reading_gate.reason(cell(case)) == "sin_cita"


def test_a_point_decided_by_the_commission_or_already_read_is_not_sent(case):
    """REQ-240, REQ-243: con una decisión de estado de la Comisión, `decidido_por_la_comision`; con
    `facts["verificador"]`, `ya_tuvo_segunda_lectura`; la decisión se dice primero. Sin resultado
    guardado, no se miran."""
    decided = saved_result(case, decide=True, facts={"verificador": {"respuesta": "si"}})
    assert reading_gate.reason(cell(case, "otro"), result=decided) == "decidido_por_la_comision"
    again = saved_result(case, facts={"verificador": {"respuesta": "si"}})
    assert reading_gate.reason(cell(case, "otro"), result=again) == "ya_tuvo_segunda_lectura"
    assert reading_gate.reason(cell(case, "otro")) is None


def test_without_an_authorization_when_the_stage_needs_it(case):
    """REQ-241: `sin_autorizacion` solo si la etapa la necesita aquí y no hay; va después de todo lo
    demás. Que la autorización sea la correcta lo comprueba la puerta, no esta función."""
    point = cell(case, "otro")
    assert reading_gate.reason(point, needs_authorization=True) == "sin_autorizacion"
    assert reading_gate.reason(point, needs_authorization=True, authorization=7) is None
    assert reading_gate.reason(point) is None
    assert reading_gate.reason(cell(case, "identidad"), needs_authorization=True) == (
        "documento_identidad")


def test_every_reason_it_gives_is_in_the_closed_list(case):
    """REQ-240: todo motivo que devuelve está en `REASONS`."""
    seen = {reading_gate.reason(cell(case, key)) for key in ("otro", "sinclase", *CLASS_KEYS)}
    seen |= {reading_gate.reason(cell(case, "otro"), needs_authorization=True),
             reading_gate.reason(cell(case)),
             reading_gate.reason(cell(case, "otro"), result=saved_result(case, decide=True))}
    assert (seen - {None}) <= set(reading_gate.REASONS)
    assert len(seen - {None}) == 9


def test_the_gate_and_the_guard_use_the_same_class_criterion():
    """REQ-245: la decisión previa compara con `guard.ALLOWED_CLASS` y usa `classify.classes_of`."""
    from evaluon.ai.external import guard
    assert guard.ALLOWED_CLASS == "otro"
    assert reading_gate.classify is classifier
    assert reading_gate.CLASS_REASONS == {
        "identidad": "documento_identidad", "tributario": "documento_tributario",
        "previsional": "documento_previsional", "sanciones": "documento_sanciones"}
