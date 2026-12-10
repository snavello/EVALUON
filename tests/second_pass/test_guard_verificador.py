"""Regla 5 de la puerta para la etapa `verificador` (segunda lectura de los «Cumple»; T-480;
REQ-240, REQ-241, REQ-244, REQ-245; ADR-0107, ADR-0108).

Sin una autorización guardada de un evaluador PARA ESTA ETAPA, para ese procedimiento y oferta, que
cubra ese punto y esos documentos, la puerta bloquea. Solo un documento vigente de clase `otro` sale;
identidad, tributario, previsional, sanciones, `dudoso` y sin clasificar no salen. Cada bloqueo queda
sin texto. La relectura no cambia. Sin red (`fake_external`). Todo el texto es inventado (P4); cada
documento trae un TEXTO CENTINELA propio.
"""

from decimal import Decimal

import pytest

from evaluon.ai.external import guard, ledger
from evaluon.assessment import externals, grounds
from evaluon.audit import services as audit
from evaluon.audit.models import AuditEvent, Channel, EventType, Outcome
from evaluon.offers import models as om
from evaluon.second_pass import models as sp
from evaluon.tenders import models as tm
from tests.offers.conftest import (  # noqa: F401 - fixtures de la 008 y la 003
    evaluator_user,
    expected,
    make_offer,
    matrix,
    operator_user,
    procedure,
)

pytestmark = pytest.mark.django_db

STAGE = "verificador"
CLASSES = ("identidad", "tributario", "previsional", "sanciones", "dudoso")
SENTINEL = {name: f"CENTINELA-{name.upper()}-ZORVANTIQ" for name in (
    "otro", "otro2", *CLASSES, "sinclase", "hoja")}
INSTRUCTION = "Instrucción inventada de la segunda lectura. "


@pytest.fixture
def case(matrix, operator_user):
    names = {"otro": "otro.pdf", "otro2": "otro2.pdf", "sinclase": "sinclase.pdf",
             "hoja": "hoja.pdf", **{c: f"{c}.pdf" for c in CLASSES}}
    offer = make_offer(
        matrix.procedure, operator_user, "Oferente inventado",
        {file: [f"Texto inventado. {SENTINEL[key]}"] for key, file in names.items()},
        kinds={"hoja.pdf": "compliance"})
    documents = {key: offer.documents.get(file_name=file) for key, file in names.items()}
    requirements = [r for r in matrix.version.requirements.order_by("number")
                    if not externals.match(grounds.requirement_text(r).context)]
    return type("Case", (), dict(
        procedure=matrix.procedure, offer=offer, documents=documents, user=operator_user,
        requirements=requirements, requirement=requirements[0]))


def classify(document, kind="otro"):
    """Una fila de clase con las instrucciones vigentes (la que lee `classify.classes_of`)."""
    from evaluon.second_pass import classify as classifier
    version, sha = classifier.instruction()
    return sp.DocumentClass.objects.create(
        document=document, reading=document.readings.order_by("-sequence").first(), kind=kind,
        reason=(sp.ClassReason.OTRO_CONFIRMADO if kind == "otro" else sp.ClassReason.CLASE_EXCLUIDA),
        windows=[], instruction_version=version, instruction_sha256=sha, model="modelo-inventado")


@pytest.fixture
def classified(case):
    """Todos con su clase vigente, salvo `sinclase`: `otro` y `otro2` son `otro`, la hoja de
    compliance también (la regla 1 la sigue bloqueando)."""
    for key in ("otro", "otro2", "hoja"):
        classify(case.documents[key])
    for kind in CLASSES:
        classify(case.documents[kind], kind)
    return case


def plan_for(case, keys=("otro",), *, requirements=None, point_documents=None, stage=STAGE,
             not_sent=(), offer=None):
    """La lista guardada de esta etapa (forma de la 030 más `documentos` por punto)."""
    offer = offer or case.offer
    documents = [case.documents[k] for k in keys]
    ids = [d.pk for d in documents] if point_documents is None else point_documents
    plan = {"ofertas": [{
        "oferta": offer.pk, "numero": offer.number,
        "salen": [{"documento": d.pk, "titulo": d.title, "archivo": d.file_name,
                   "sha256_archivo": d.file_sha256, "clase": None} for d in documents],
        "no_salen": [], "quitados": [],
        "puntos": [{"requisito": r.pk, "resultado": None, "documentos": list(ids)}
                   for r in (requirements or case.requirements)],
        "puntos_no_enviados": [{"requisito": r.pk, "resultado": None, "motivo": "x",
                                "documentos": []} for r in not_sent]}]}
    if stage:
        plan["etapa"] = stage
    return plan


def authorize(case, *, stage=STAGE, procedure=None, plan=None):
    event = audit.record(EventType.SECOND_PASS_AUTH, outcome=Outcome.OK, channel=Channel.SCREEN,
                         user=case.user)
    return sp.Authorization.objects.create(
        procedure=procedure or case.procedure, user=case.user, provider="anthropic",
        host="api.anthropic.com", model="claude-sonnet-5-5", mode=sp.Mode.DIRECTO, stage=stage,
        parameters={"effort": "low", "thinking": "between_tools", "max_tokens": 600},
        estimate_usd=Decimal("0.5"), case_cap_usd=Decimal("2"), spent_before_usd=Decimal("0"),
        list_sha256="1" * 64, event=event,
        plan=plan if plan is not None else plan_for(case, stage=stage if stage == STAGE else None))


def ask(case, authorization, *, keys=("otro",), requirement=None, offer=None, custom_id=None,
        stage=STAGE, mode_cell=True):
    requirement = requirement or case.requirement
    offer = offer or case.offer
    pieces = [guard.instruction(INSTRUCTION)]
    pieces += [guard.offer_document(case.documents[k], SENTINEL[k]) for k in keys]
    return guard.build(
        stage=stage, custom_id=custom_id or f"verificador-o{offer.pk}-r{requirement.pk}",
        procedure=case.procedure, offer=offer, cell=guard.Cell(requirement) if mode_cell else None,
        system=guard.instruction("Sistema inventado."), messages=[("user", pieces)],
        max_tokens=600, instruction_name="verificador", instruction_version="verificador-v3",
        instruction_sha256="0" * 64, authorization=authorization)


def assert_blocked(decision, reason):
    """Bloqueado por `reason`; el registro no lleva texto, ni de la instrucción ni de ningún
    documento, ni el texto centinela de ninguna clase (P4)."""
    assert decision.blocked, "el pedido debía bloquearse"
    assert reason in decision.reasons, decision.reasons
    event = AuditEvent.objects.get(pk=decision.event_id)
    assert event.detail["resultado"] == "bloqueado"
    assert event.detail["texto_enviado"] is None and event.detail["huella_pedido"] is None
    seen = str(event.detail) + str(decision.filter) + str(decision.reasons)
    assert INSTRUCTION not in seen and "ZORVANTIQ" not in seen


# --- Lo que antes salía sin autorización y ahora no ---------------------------------------------


def test_a_valid_request_of_this_stage_goes_out_with_its_number(case, classified, fake_external):
    """REQ-241: con la autorización de esta etapa, el punto, el documento del punto, vigente y de
    clase `otro`, el pedido sale (en modo directo) y lleva el número de la autorización."""
    fake_external.enable()
    authorization = authorize(case)
    admitted = ask(case, authorization)
    assert isinstance(admitted, guard.Admitted), getattr(admitted, "reasons", None)
    assert admitted.payload.authorization_id == authorization.pk
    assert admitted.filter["autorizacion"] == authorization.pk
    sent = ledger.send([admitted], mode="directo")
    assert sent.answers[admitted.custom_id].ok


def test_without_an_authorization_the_stage_is_blocked(case, classified):
    """REQ-241 (falla antes: la etapa salía sin autorización): sin autorización o con un número que
    no existe, `sin_autorizacion`."""
    assert_blocked(ask(case, None), "sin_autorizacion")
    assert_blocked(ask(case, 987654), "sin_autorizacion")


def test_an_authorization_of_the_other_stage_does_not_serve(case, classified):
    """REQ-241: la autorización de la relectura (aunque tenga el punto y el documento y su lista
    diga `verificador`) no sirve para el verificador."""
    other = authorize(case, stage="relectura", plan=plan_for(case, stage=STAGE))
    assert_blocked(ask(case, other), "autorizacion_de_otra_etapa")


def test_the_list_of_this_stage_has_to_say_so(case, classified):
    """REQ-241: una autorización de esta etapa cuya lista no dice `"etapa": "verificador"` (o dice
    otra) no vale: falla cerrada."""
    for stage in (None, "relectura", 5):
        plan = plan_for(case, stage=None)
        if stage is not None:
            plan["etapa"] = stage
        assert_blocked(ask(case, authorize(case, plan=plan)), "autorizacion_de_otra_etapa")


def test_the_relectura_does_not_accept_an_authorization_of_the_verificador(case, classified):
    """REQ-241: al revés, una autorización de esta etapa no sirve para la relectura."""
    authorization = authorize(case)
    decision = ask(case, authorization, stage="relectura", custom_id="relectura-a1")
    assert_blocked(decision, "autorizacion_de_otra_etapa")


def test_an_authorization_of_another_procedure_is_blocked(case, classified, operator_user):
    """REQ-241: la autorización de otro procedimiento no sirve."""
    other = tm.Procedure.objects.create(
        number="OTRO-PROCEDIMIENTO-SINTETICO", procedure_type="Contratación sintética",
        subject="Otro procedimiento inventado", authorization_date="2026-01-15",
        created_by=operator_user)
    assert_blocked(ask(case, authorize(case, procedure=other)),
                   "autorizacion_de_otro_procedimiento")


def test_an_authorization_of_another_offer_is_blocked(case, classified, operator_user):
    """REQ-241: la autorización de una oferta no sirve para otra del mismo procedimiento."""
    other = make_offer(case.procedure, operator_user, "Otro oferente inventado",
                       {"x.pdf": ["Texto inventado."]})
    authorization = authorize(case)
    decision = guard.build(
        stage=STAGE, custom_id="verificador-otra", procedure=case.procedure, offer=other,
        cell=guard.Cell(case.requirement), system=guard.instruction("Sistema inventado."),
        messages=[("user", [guard.offer_document(other.documents.get(), "texto")])],
        max_tokens=600, authorization=authorization)
    assert_blocked(decision, "autorizacion_de_otra_oferta")


def test_a_point_outside_the_list_is_blocked(case, classified):
    """REQ-241: el requisito del pedido no está entre los puntos autorizados, o figura entre los
    no enviados."""
    plan = plan_for(case, requirements=case.requirements[1:])
    assert_blocked(ask(case, authorize(case, plan=plan)), "punto_no_autorizado")
    plan = plan_for(case, requirements=case.requirements, not_sent=[case.requirement])
    assert_blocked(ask(case, authorize(case, plan=plan)), "punto_no_autorizado")


def test_a_document_outside_the_list_or_the_point_is_blocked(case, classified):
    """REQ-241: un documento que no está en `salen`, o que está pero no es de los `documentos` de ESE
    punto (autorizado para otro punto), no sale."""
    authorization = authorize(case)
    assert_blocked(ask(case, authorization, keys=("otro2",)), "documento_no_autorizado")
    other_point = plan_for(case, ("otro", "otro2"), requirements=case.requirements[:1],
                           point_documents=[case.documents["otro"].pk])
    other_point["ofertas"][0]["puntos"].append({
        "requisito": case.requirements[1].pk, "resultado": None,
        "documentos": [case.documents["otro2"].pk]})
    authorization = authorize(case, plan=other_point)
    assert_blocked(ask(case, authorization, keys=("otro2",)), "documento_no_autorizado")
    assert isinstance(ask(case, authorization, keys=("otro",)), guard.Admitted)
    assert isinstance(ask(case, authorization, keys=("otro2",), requirement=case.requirements[1]),
                      guard.Admitted)
    assert_blocked(ask(case, authorization, keys=("otro",), requirement=case.requirements[1]),
                   "documento_no_autorizado")


def test_a_changed_or_used_document_or_authorization_is_blocked(case, classified, fake_external):
    """REQ-241: huella distinta, documento retirado o autorización ya usada para el punto."""
    plan = plan_for(case)
    plan["ofertas"][0]["salen"][0]["sha256_archivo"] = "0" * 64
    assert_blocked(ask(case, authorize(case, plan=plan)), "documento_cambiado")
    fake_external.enable()
    authorization = authorize(case)
    first = ask(case, authorization)
    assert ledger.send([first], mode="directo").answers[first.custom_id].ok
    assert_blocked(ask(case, authorization), "autorizacion_usada")


@pytest.mark.parametrize("kind", CLASSES)
def test_each_reserved_class_and_dudoso_is_blocked_without_leaving_text(case, classified, kind):
    """REQ-240, REQ-241, REQ-245: aunque la lista autorizada nombre el documento, identidad,
    tributario, previsional, sanciones y dudoso no salen; el registro no lleva el centinela."""
    authorization = authorize(case, plan=plan_for(case, (kind,)))
    decision = ask(case, authorization, keys=(kind,))
    assert_blocked(decision, "clase_no_permitida")
    entry = next(e for e in decision.filter["motivos"] if e["motivo"] == "clase_no_permitida")
    assert entry["clase"] == kind
    assert SENTINEL[kind] not in str(AuditEvent.objects.get(pk=decision.event_id).detail)


def test_an_unclassified_document_is_blocked(case, classified):
    """REQ-240: sin clase vigente no es `otro`: no sale."""
    authorization = authorize(case, plan=plan_for(case, ("sinclase",)))
    decision = ask(case, authorization, keys=("sinclase",))
    assert_blocked(decision, "clase_no_permitida")
    entry = next(e for e in decision.filter["motivos"] if e["motivo"] == "clase_no_permitida")
    assert entry["clase"] is None


def test_the_sheet_of_compliance_and_the_suggested_stay_blocked(case, classified):
    """REQ-240: la hoja de compliance (con clase `otro` y en la lista) y un documento con la
    sugerencia `compliance` siguen bloqueados por las reglas 1 y 2."""
    plan = plan_for(case, ("hoja", "otro2"))
    authorization = authorize(case, plan=plan)
    assert_blocked(ask(case, authorization, keys=("hoja",)), "documento_compliance")
    suggested = case.documents["otro2"]
    reading = suggested.readings.get()
    om.Reading.objects.create(
        document=suggested, sequence=2, pages=reading.pages, canonical_text=reading.canonical_text,
        canonical_sha256=reading.canonical_sha256, tool_versions={},
        report={**reading.report, "suggestion": {"kind": "compliance"}})
    classify(suggested)
    assert_blocked(ask(case, authorization, keys=("otro2",)), "documento_compliance_sugerido")


def test_a_malformed_list_fails_closed(case, classified):
    """REQ-241: una lista mal formada bloquea, sin lanzar."""
    for plan in ({}, {"etapa": STAGE}, {"etapa": STAGE, "ofertas": "x"},
                 {"etapa": STAGE, "ofertas": [None, 3]},
                 {"etapa": STAGE, "ofertas": [{"oferta": case.offer.pk, "salen": "x",
                                               "puntos": [{"requisito": case.requirement.pk,
                                                           "documentos": "x"}]}]}):
        assert ask(case, authorize(case, plan=plan)).blocked, plan
    plan = plan_for(case)
    plan["ofertas"][0]["puntos"][0]["documentos"] = [{"x": 1}, None, True]
    assert_blocked(ask(case, authorize(case, plan=plan)), "documento_no_autorizado")


def test_names_of_other_groups_that_contain_the_stage_are_blocked(case, classified):
    """REQ-245: `matriz_verificador`, `relectura_verificador` y `verificador_relectura` no esquivan la
    regla por el nombre: `etapa_no_permitida`."""
    for stage in ("matriz_verificador", "relectura_verificador", "verificador_relectura"):
        assert_blocked(ask(case, authorize(case), stage=stage, custom_id=stage),
                       "etapa_no_permitida")


def test_this_stage_is_only_direct_mode(case, classified, fake_external):
    """REQ-244: en lotes no existe el cobro «una vez por punto»: el modo `lotes` es
    `modo_no_permitido` y no se crea ningún lote."""
    fake_external.enable()
    assert ledger.VERIFICADOR in ledger.DIRECT_ONLY_STAGES
    admitted = ask(case, authorize(case))
    sent = ledger.send([admitted], mode="lotes")
    assert sent.answers[admitted.custom_id].reason == "modo_no_permitido"
    assert fake_external.batches == []


def test_the_relectura_is_unchanged(case, classified, fake_external):
    """REQ-241: una autorización de la relectura (stage por omisión) sigue sirviendo a la relectura,
    sin `etapa` en su lista, y su clase se mira igual."""
    fake_external.enable()
    plan = plan_for(case, stage=None)
    for point in plan["ofertas"][0]["puntos"]:
        point.pop("documentos")
    authorization = authorize(case, stage="relectura", plan=plan)
    decision = ask(case, authorization, stage="relectura", custom_id="relectura-a1-x")
    assert isinstance(decision, guard.Admitted), getattr(decision, "reasons", None)


def test_the_guard_and_the_gate_agree_on_every_class(case, classified):
    """REQ-245: sobre cada clase (las cinco reservadas o dudosas, sin clasificar y `otro`), la
    decisión previa (`reading_gate`) y la puerta coinciden: ninguna deja pasar lo que la otra
    bloquea, ni al revés."""
    from evaluon.second_pass import reading_gate
    for key in ("otro", "sinclase", *CLASSES):
        authorization = authorize(case, plan=plan_for(case, (key,)))
        passes_gate = reading_gate._documents([case.documents[key].pk]) is None
        decision = ask(case, authorization, keys=(key,), custom_id=f"verificador-{key}")
        assert passes_gate == isinstance(decision, guard.Admitted), (key, decision)
