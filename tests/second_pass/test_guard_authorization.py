"""Regla 5 de la puerta: la autorización del evaluador (T-425; REQ-216, REQ-217, REQ-220;
ADR-0100; `puerta-v3`).

Para la etapa `relectura` (la `verificador` se prueba en `test_guard_verificador.py`, T-480). Una
autorización armada a mano con la forma de `Authorization.plan` (tasks.md, «Definiciones
compartidas»). Un caso por cada motivo de bloqueo, un pedido válido que pasa, ningún bloqueo deja
texto en el registro y la etapa `matriz` no cambia. Una autorización con `stage` del verificador no
sirve a la relectura.
Sin red (`fake_external`). Todo el texto es inventado (P4).
"""

from decimal import Decimal

import pytest

from evaluon.ai.external import guard, ledger
from evaluon.assessment import externals, grounds
from evaluon.audit import services as audit
from evaluon.audit.models import AuditEvent, Channel, EventType, Outcome
from evaluon.offers import models as om
from evaluon.offers.services import document_history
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

ECONOMIC = ("Propuesta económica inventada: renglón 1, resma de papel A4, cien unidades, "
            "precio unitario de tres mil pesos.")
TECHNICAL = "Documentación técnica inventada: papel blanco de 500 hojas por paquete."
TAX = "Constancia inventada ZORVANTIQ de situación fiscal del oferente de prueba."
SHEET = "Hoja de compliance inventada ZORVANTIQ, párrafo único."
SECRET = "texto-que-no-debe-quedar-en-el-registro"


def public_requirement(version):
    return next(r for r in version.requirements.order_by("number")
                if not externals.match(grounds.requirement_text(r).context))


@pytest.fixture
def case(matrix, operator_user):
    offer = make_offer(matrix.procedure, operator_user, "Oferente inventado", {
        "economica.pdf": [ECONOMIC], "tecnica.pdf": [TECHNICAL], "tributaria.pdf": [TAX],
        "hoja.pdf": [SHEET]},
        kinds={"economica.pdf": "economica", "tecnica.pdf": "tecnica",
               "hoja.pdf": "compliance"})
    documents = {d.file_name: d for d in offer.documents.all()}
    requirements = [r for r in matrix.version.requirements.order_by("number")
                    if not externals.match(grounds.requirement_text(r).context)]
    return type("Case", (), dict(
        procedure=matrix.procedure, offer=offer, documents=documents, user=operator_user,
        requirements=requirements, requirement=requirements[0]))


def classify(document, kind="otro"):
    """Una fila de clase con las instrucciones vigentes: la clase que la puerta lee es la de
    `classify.classes_of` (T-427)."""
    from evaluon.second_pass import classify as classifier
    version, sha = classifier.instruction()
    reading = document.readings.order_by("-sequence").first()
    return sp.DocumentClass.objects.create(
        document=document, reading=reading, kind=kind,
        reason=(sp.ClassReason.OTRO_CONFIRMADO if kind == "otro" else sp.ClassReason.CLASE_EXCLUIDA),
        windows=[], instruction_version=version, instruction_sha256=sha,
        model="modelo-local-inventado")


classify_current = classify


@pytest.fixture
def classified(case):
    """Las clases de los documentos: economica y tecnica `otro`, la tributaria `tributario`."""
    classify(case.documents["economica.pdf"])
    classify(case.documents["tecnica.pdf"])
    classify(case.documents["tributaria.pdf"], "tributario")
    return case


def plan_for(offer, documents, requirements, *, removed=()):
    return {"ofertas": [{
        "oferta": offer.pk, "numero": offer.number,
        "salen": [{"documento": d.pk, "numero_en_pedido": n, "titulo": d.title,
                   "archivo": d.file_name, "sha256_archivo": d.file_sha256, "clase": None}
                  for n, d in enumerate(documents, start=1)],
        "no_salen": [], "quitados": list(removed),
        "puntos": [{"requisito": r.pk, "resultado": None, "estado": "ne"}
                   for r in requirements]}]}


def authorize(case, *, procedure=None, plan=None, user=None):
    event = audit.record(EventType.SECOND_PASS_AUTH, outcome=Outcome.OK, channel=Channel.SCREEN,
                         user=user or case.user)
    return sp.Authorization.objects.create(
        procedure=procedure or case.procedure, user=user or case.user, provider="anthropic",
        host="api.anthropic.com", model="claude-opus-5-5", mode=sp.Mode.DIRECTO,
        parameters={"effort": "medium", "thinking": "adaptive", "max_tokens": 6000},
        estimate_usd=Decimal("0.5"), case_cap_usd=Decimal("2"), spent_before_usd=Decimal("0"),
        list_sha256="1" * 64, event=event,
        plan=(plan if plan is not None else plan_for(
            case.offer, [case.documents["economica.pdf"], case.documents["tecnica.pdf"]],
            case.requirements)))


def ask(case, authorization, *, documents=("economica.pdf",), requirement=None, offer=None,
        custom_id=None, stage="relectura", with_cell=True):
    requirement = requirement or case.requirement
    offer = offer or case.offer
    pieces = [guard.instruction("Instrucción inventada. ")]
    pieces += [guard.offer_document(case.documents[name], SECRET) for name in documents]
    return guard.build(
        stage=stage, custom_id=custom_id or f"relectura-a1-o{offer.pk}-r{requirement.pk}",
        procedure=case.procedure, offer=offer,
        cell=guard.Cell(requirement) if with_cell else None,
        system=guard.instruction("Sistema inventado."), messages=[("user", pieces)],
        max_tokens=6000, instruction_name="relectura", instruction_version="relectura-v1",
        instruction_sha256="0" * 64, authorization=authorization)


def assert_blocked(decision, reason):
    """Bloqueado por `reason` y su registro no lleva texto (REQ-216)."""
    assert decision.blocked, "el pedido debía bloquearse"
    assert reason in decision.reasons, decision.reasons
    event = AuditEvent.objects.get(pk=decision.event_id)
    assert event.detail["resultado"] == "bloqueado"
    assert event.detail["texto_enviado"] is None and event.detail["huella_pedido"] is None
    assert SECRET not in str(event.detail) and "Instrucción inventada" not in str(event.detail)


def test_a_request_with_a_valid_authorization_goes_out_and_records_its_number(
        case, classified, fake_external):
    """REQ-216: con una autorización del procedimiento y la oferta, el punto en su lista y el
    archivo que sale, vigente, sin cambios y de clase `otro`, el pedido sale; el número de la
    autorización va en el sello, en el filtro y en el hecho `external_request`."""
    fake_external.enable()
    authorization = authorize(case)
    admitted = ask(case, authorization)
    assert isinstance(admitted, guard.Admitted), getattr(admitted, "reasons", None)
    assert admitted.payload.authorization_id == authorization.pk and admitted.payload.sealed
    assert admitted.filter["version"] == "puerta-v3"
    assert admitted.filter["autorizacion"] == authorization.pk
    sent = ledger.send([admitted], mode="directo")
    assert sent.answers[admitted.custom_id].ok
    event = AuditEvent.objects.get(pk=sent.answers[admitted.custom_id].event_id)
    assert event.detail["autorizacion"] == authorization.pk
    assert event.detail["filtro"]["autorizacion"] == authorization.pk


def test_the_authorization_can_be_given_as_a_number(case, classified):
    """REQ-216: la puerta relee la autorización de la base; da igual si llega el objeto o el id."""
    authorization = authorize(case)
    assert isinstance(ask(case, authorization.pk), guard.Admitted)


def test_without_an_authorization_the_request_is_blocked(case, classified):
    """REQ-216: sin autorización, o con una que no existe, `sin_autorizacion`, sin texto."""
    assert_blocked(ask(case, None), "sin_autorizacion")
    assert_blocked(ask(case, 987654), "sin_autorizacion")


def test_an_authorization_of_another_procedure_is_blocked(case, classified, operator_user):
    """REQ-216: la autorización de otro procedimiento no sirve."""
    other = tm.Procedure.objects.create(
        number="OTRO-PROCEDIMIENTO-SINTETICO", procedure_type="Contratación sintética",
        subject="Otro procedimiento inventado", authorization_date="2026-01-15",
        created_by=operator_user)
    assert_blocked(ask(case, authorize(case, procedure=other)),
                   "autorizacion_de_otro_procedimiento")


def test_an_authorization_of_another_offer_is_blocked(case, classified, operator_user):
    """REQ-216: la autorización de una oferta no sirve para otra del mismo procedimiento."""
    other = make_offer(case.procedure, operator_user, "Otro oferente inventado",
                       {"economica.pdf": [ECONOMIC]}, kinds={"economica.pdf": "economica"})
    classify(other.documents.get())
    authorization = authorize(case)
    decision = guard.build(
        stage="relectura", custom_id="relectura-a1-otra", procedure=case.procedure, offer=other,
        cell=guard.Cell(case.requirement), system=guard.instruction("Sistema inventado."),
        messages=[("user", [guard.offer_document(other.documents.get(), SECRET)])],
        max_tokens=6000, authorization=authorization)
    assert_blocked(decision, "autorizacion_de_otra_oferta")


def test_a_point_that_is_not_in_the_list_is_blocked(case, classified):
    """REQ-216: un punto que no está en la lista autorizada no sale; sin celda, tampoco."""
    assert len(case.requirements) >= 2
    authorization = authorize(case, plan=plan_for(
        case.offer, [case.documents["economica.pdf"]], case.requirements[1:]))
    assert_blocked(ask(case, authorization), "punto_no_autorizado")
    assert_blocked(ask(case, authorize(case), with_cell=False), "punto_no_autorizado")


def test_a_document_that_is_not_in_the_list_or_was_removed_is_blocked(case, classified):
    """REQ-216, REQ-217: un archivo fuera de la lista que salen, o que el evaluador quitó, no
    sale: tampoco uno de clase `otro` que se cargó después."""
    authorization = authorize(case)
    assert_blocked(ask(case, authorization, documents=("economica.pdf", "tributaria.pdf")),
                   "documento_no_autorizado")
    removed = authorize(case, plan=plan_for(
        case.offer, [case.documents["tecnica.pdf"]], case.requirements,
        removed=[case.documents["economica.pdf"].pk]))
    assert_blocked(ask(case, removed), "documento_no_autorizado")
    both = plan_for(case.offer, [case.documents["economica.pdf"]], case.requirements,
                    removed=[case.documents["economica.pdf"].pk])
    assert_blocked(ask(case, authorize(case, plan=both)), "documento_no_autorizado")


def test_a_document_without_the_class_otro_is_blocked(case, classified):
    """REQ-217: la clase vigente tiene que ser `otro`: tributario, dudoso o sin clase, no sale
    aunque la lista lo traiga; la última clase de la lectura vigente es la que vale."""
    everything = plan_for(case.offer, list(case.documents.values()), case.requirements)
    authorization = authorize(case, plan=everything)
    assert_blocked(ask(case, authorization, documents=("tributaria.pdf",)), "clase_no_permitida")
    tax = case.documents["tributaria.pdf"]
    classify(tax, "dudoso")
    assert_blocked(ask(case, authorization, documents=("tributaria.pdf",)), "clase_no_permitida")
    # Sin ninguna clase (la hoja de compliance de la oferta, por ejemplo, nunca se clasificó).
    assert not sp.DocumentClass.objects.filter(document=case.documents["hoja.pdf"]).exists()
    decision = ask(case, authorization, documents=("hoja.pdf",))
    assert_blocked(decision, "clase_no_permitida")
    assert "documento_compliance" in decision.reasons  # y la regla 1, también
    # Una clase más nueva que cambia a `dudoso` lo bloquea.
    economic = case.documents["economica.pdf"]
    assert isinstance(ask(case, authorization), guard.Admitted)
    classify(economic, "dudoso")
    assert_blocked(ask(case, authorization), "clase_no_permitida")


def test_a_class_of_an_older_reading_does_not_count(case, classified):
    """REQ-217: la clase tiene que ser de la lectura vigente; si el documento se leyó de nuevo y
    la lectura nueva no tiene clase, no sale."""
    economic = case.documents["economica.pdf"]
    first = economic.readings.get()
    om.Reading.objects.create(
        document=economic, sequence=2, pages=first.pages, canonical_text=first.canonical_text,
        canonical_sha256=first.canonical_sha256, tool_versions={}, report=first.report)
    assert_blocked(ask(case, authorize(case)), "clase_no_permitida")


def test_a_document_that_changed_or_is_no_longer_current_is_blocked(case, classified):
    """REQ-216: si la huella del archivo no es la de la lista, o el documento se retiró, no sale."""
    document = case.documents["economica.pdf"]
    plan = plan_for(case.offer, [document, case.documents["tecnica.pdf"]], case.requirements)
    plan["ofertas"][0]["salen"][0]["sha256_archivo"] = "f" * 64
    assert_blocked(ask(case, authorize(case, plan=plan)), "documento_cambiado")
    authorization = authorize(case)
    assert isinstance(ask(case, authorization), guard.Admitted)
    document_history.withdraw(case.user, document, "se retira para la prueba")
    assert_blocked(ask(case, authorization), "documento_cambiado")


def test_an_authorization_serves_once_per_request(case, classified, fake_external):
    """REQ-216 (ADR-0100, punto 4): con un pedido ya registrado con esa autorización y ese
    `custom_id`, no vuelve a salir; otro punto de la misma autorización sí. Un bloqueado no
    cuenta como uso."""
    fake_external.enable()
    authorization = authorize(case)
    first = ask(case, authorization)
    assert ledger.send([first], mode="directo").answers[first.custom_id].ok
    assert_blocked(ask(case, authorization), "autorizacion_usada")
    other = ask(case, authorization, requirement=case.requirements[1])
    assert isinstance(other, guard.Admitted)
    # Un pedido bloqueado antes (sin salir) no gasta la autorización.
    blocked = ask(case, authorization, requirement=case.requirements[2]
                  if len(case.requirements) > 2 else case.requirements[1],
                  documents=("tributaria.pdf",), custom_id="relectura-a1-reintento")
    assert blocked.blocked
    assert isinstance(ask(case, authorization, requirement=case.requirements[1],
                          custom_id="relectura-a1-reintento"), guard.Admitted)


def test_a_blocked_request_with_a_number_still_records_it_without_text(case, classified):
    """REQ-220: el bloqueo guarda el número de la autorización (el que llegó) y no lleva texto."""
    authorization = authorize(case)
    decision = ask(case, authorization, documents=("tributaria.pdf",))
    event = AuditEvent.objects.get(pk=decision.event_id)
    assert event.detail["autorizacion"] == authorization.pk
    assert event.detail["filtro"]["autorizacion"] == authorization.pk
    assert "autorizacion" in decision.filter


def test_the_old_rules_still_block_an_authorized_request(case, classified):
    """REQ-217: la autorización se suma a las reglas 1 y 2: un documento `compliance` de la lista
    (y con clase `otro`) o un documento sugerido como compliance no sale."""
    sheet = case.documents["hoja.pdf"]
    classify(sheet)
    plan = plan_for(case.offer, [sheet], case.requirements)
    decision = ask(case, authorize(case, plan=plan), documents=("hoja.pdf",))
    assert decision.blocked and "documento_compliance" in decision.reasons
    tech = case.documents["tecnica.pdf"]
    tech_reading = tech.readings.get()
    om.Reading.objects.create(
        document=tech, sequence=2, pages=tech_reading.pages,
        canonical_text=tech_reading.canonical_text,
        canonical_sha256=tech_reading.canonical_sha256, tool_versions={},
        report={**tech_reading.report, "suggestion": {"kind": "compliance"}})
    classify(tech)
    decision = ask(case, authorize(case), documents=("tecnica.pdf",))
    assert decision.blocked and "documento_compliance_sugerido" in decision.reasons


def test_a_malformed_plan_fails_closed(case, classified):
    """REQ-216: una lista mal formada (sin ofertas, con ids que no son números) bloquea."""
    for plan in ({}, {"ofertas": "x"}, {"ofertas": [None, 3]},
                 {"ofertas": [{"oferta": case.offer.pk, "salen": "x", "puntos": "x"}]}):
        decision = ask(case, authorize(case, plan=plan))
        assert decision.blocked, plan


def test_the_other_stages_do_not_change(case, classified, fake_external):
    """Las etapas sin autorización del evaluador (`matriz_extraccion`) no miran la regla 5: salen sin
    ella, el filtro no lleva la clave y una autorización que llegue se ignora. (Desde T-480 el
    `verificador` sí la exige: `test_guard_verificador.py`.)"""
    fake_external.enable()
    for stage in ("matriz_extraccion",):
        for authorization in (None, authorize(case)):
            decision = ask(case, authorization, stage=stage, documents=("tributaria.pdf",),
                           custom_id=f"{stage}-{authorization and authorization.pk}")
            assert isinstance(decision, guard.Admitted), getattr(decision, "reasons", None)
            assert "autorizacion" not in decision.filter
            assert decision.payload.authorization_id is None


# --- T-425, correcciones de la verificación (H-425-1, 2, 3, 6, 7) -----------------------------


def test_a_second_send_of_the_same_admitted_is_blocked_without_text(case, classified,
                                                                    fake_external):
    """REQ-216 (H-425-2): el uso se vuelve a comprobar al mandar: un mismo `Admitted` sale una
    sola vez; el segundo envío queda `bloqueado` con motivo `autorizacion_usada`, sin texto."""
    fake_external.enable()
    first = ask(case, authorize(case))
    assert ledger.send([first], mode="directo").answers[first.custom_id].ok
    second = ledger.send([first], mode="directo").answers[first.custom_id]
    assert second.outcome == "bloqueado" and second.reason == "autorizacion_usada"
    event = AuditEvent.objects.get(pk=second.event_id)
    assert event.detail["texto_enviado"] is None and SECRET not in str(event.detail)
    assert len(fake_external.messages) == 1


def test_two_builds_before_the_first_send_go_out_once(case, classified, fake_external):
    """REQ-216 (H-425-2): dos `build` del mismo punto antes del primer envío: el segundo envío
    se bloquea."""
    fake_external.enable()
    authorization = authorize(case)
    one, two = ask(case, authorization), ask(case, authorization, custom_id="otro-nombre")
    assert ledger.send([one], mode="directo").answers[one.custom_id].ok
    assert ledger.send([two], mode="directo").answers[two.custom_id].reason == "autorizacion_usada"
    assert len(fake_external.messages) == 1


def test_a_fact_is_recorded_before_the_call_and_counts_as_used(case, classified, fake_external,
                                                               monkeypatch):
    """REQ-216 (H-425-2, ventana de la caída): antes de la llamada queda un hecho `en_vuelo` con
    la autorización, la oferta y el requisito, sin texto y de costo 0; si el proceso muere a mitad
    de la llamada el punto cuenta como usado y no se puede armar de nuevo."""
    fake_external.enable()
    authorization = authorize(case)
    first = ask(case, authorization)

    def dies(payload):
        raise SystemExit("el proceso murió a mitad de la llamada")

    monkeypatch.setattr(ledger.client, "send_message", dies)
    with pytest.raises(SystemExit):
        ledger.send([first], mode="directo")
    fact = AuditEvent.objects.get(event_type=EventType.EXTERNAL_REQUEST,
                                  detail__autorizacion=authorization.pk)
    assert fact.detail["resultado"] == "en_vuelo" and fact.detail["costo_usd"] == 0.0
    assert fact.detail["oferta"] == case.offer.pk
    assert fact.detail["requisito"] == case.requirement.pk
    assert fact.detail["texto_enviado"] is None and SECRET not in str(fact.detail)
    assert_blocked(ask(case, authorization, custom_id="despues-de-la-caida"),
                   "autorizacion_usada")


def test_the_stage_is_refused_in_lots_and_names_of_other_groups_are_blocked(
        case, classified, fake_external):
    """REQ-216 (H-425-1, H-425-3): `relectura` en `lotes` no sale; `matriz_relectura` y
    `verificador_relectura` (otro grupo) quedan bloqueadas por la puerta."""
    fake_external.enable()
    admitted = ask(case, authorize(case))
    sent = ledger.send([admitted], mode="lotes")
    assert sent.answers[admitted.custom_id].reason == "modo_no_permitido"
    assert fake_external.batches == []
    for stage in ("matriz_relectura", "verificador_relectura"):
        assert_blocked(ask(case, authorize(case), stage=stage, custom_id=stage),
                       "etapa_no_permitida")


def test_only_the_second_pass_module_uses_the_stage_relectura():
    """REQ-216 (H-425-3): en `evaluon/` ningún módulo, fuera de `second_pass/`, del libro (que
    la define) y de la configuración, nombra la etapa `relectura` entre comillas: así no hay
    nombres de etapa que contengan `relectura` y caigan en otro grupo."""
    import re
    from pathlib import Path

    root = Path(guard.__file__).resolve().parents[2]
    allowed = {"settings.py", "ai/external/ledger.py"}
    users = []
    for path in sorted(root.rglob("*.py")):
        relative = path.relative_to(root).as_posix()
        if relative.startswith("second_pass/") or relative in allowed:
            continue
        if re.search(r"""["']relectura""", path.read_text(encoding="utf-8")):
            users.append(relative)
    assert users == []


def test_a_huge_number_in_the_plan_or_an_odd_authorization_blocks_with_a_record(case, classified):
    """REQ-216 (H-425-5, H-425-6): ni una cadena de más de 4.300 dígitos en un id de la lista ni
    un tipo raro de autorización lanzan: bloquean con su hecho."""
    plan = plan_for(case.offer, [case.documents["economica.pdf"]], case.requirements)
    plan["ofertas"][0]["salen"][0]["documento"] = "9" * 5000
    assert_blocked(ask(case, authorize(case, plan=plan)), "documento_no_autorizado")
    for odd in (1.5, [1], object(), True):
        assert_blocked(ask(case, odd), "sin_autorizacion")


# --- La clase vigente es la de `classify.classes_of` (T-427; H-426-2) ---------------------------


def test_a_class_otro_of_an_old_instruction_version_does_not_let_the_document_out(
        case, fake_external):
    """REQ-217 (H-426-2): la puerta decide la clase con `classify.classes_of`, que exige la versión y
    la huella de las instrucciones vigentes. Un documento con clase `otro` de una versión vieja de las
    instrucciones queda bloqueado (`clase_no_permitida`); con la fila de la versión vigente, sale."""
    from evaluon.second_pass import classify
    fake_external.enable()
    economic = case.documents["economica.pdf"]
    sp.DocumentClass.objects.create(
        document=economic, reading=economic.readings.order_by("-sequence").first(), kind="otro",
        reason=sp.ClassReason.OTRO_CONFIRMADO, windows=[],
        instruction_version="clase-documento-v0+clase-documento-control-v0",
        instruction_sha256="0" * 64, model="modelo-local-inventado")
    authorization = authorize(case)
    assert_blocked(ask(case, authorization), "clase_no_permitida")
    classify_current(economic)
    assert isinstance(ask(case, authorization), guard.Admitted)


def test_the_guard_and_classes_of_agree_on_every_case(case):
    """REQ-217: sobre los mismos casos (sin clase, de la versión vigente, de una vieja, de otra
    huella, de una lectura anterior), `guard._current_class` da la clase de `classes_of` o `None`."""
    from evaluon.second_pass import classify
    documents = list(case.documents.values())
    version, sha = classify.instruction()
    reading = lambda d: d.readings.order_by("-sequence").first()  # noqa: E731
    make = lambda d, kind, v, s: sp.DocumentClass.objects.create(  # noqa: E731
        document=d, reading=reading(d), kind=kind, reason=sp.ClassReason.CLASE_EXCLUIDA,
        windows=[], instruction_version=v, instruction_sha256=s, model="m")
    make(documents[0], "otro", version, sha)
    make(documents[1], "otro", "clase-documento-v0", sha)
    make(documents[2], "tributario", version, "f" * 64)
    make(documents[3], "identidad", version, sha)
    rows = classify.classes_of(documents)
    for document in documents:
        row = rows[document.pk]
        assert guard._current_class(document.pk) == (row.kind if row else None)
    assert [guard._current_class(d.pk) for d in documents] == ["otro", None, None, "identidad"]


def test_an_authorization_of_the_verificador_does_not_serve_the_relectura(case, classified):
    """REQ-241 (T-480): la puerta compara la etapa de la autorización con la del pedido: una de
    `verificador` (aunque tenga el punto y el archivo) no sirve a la `relectura`."""
    authorization = authorize(case)
    other = sp.Authorization.objects.create(
        procedure=authorization.procedure, user=authorization.user, provider="anthropic",
        host="api.anthropic.com", model="claude-opus-5-5", mode=sp.Mode.DIRECTO,
        stage=sp.Stage.VERIFICADOR, parameters={}, estimate_usd=Decimal("0.5"),
        case_cap_usd=Decimal("2"), spent_before_usd=Decimal("0"), list_sha256="1" * 64,
        event=authorization.event, plan=authorization.plan)
    assert_blocked(ask(case, other), "autorizacion_de_otra_etapa")
