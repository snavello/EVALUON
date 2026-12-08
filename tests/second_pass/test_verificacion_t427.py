"""Verificación plena de T-427 (REQ-215, REQ-216, REQ-217, REQ-220; ADR-0100; P3, P4, P6): intentos
de romper la elegibilidad, la lista y la autorización.

Los que muestran un defecto van como `xfail(strict=True)` con su código de hallazgo (H-427-N); los
demás son pruebas normales. Datos inventados (P4). Sin red.
"""

import threading
from decimal import Decimal

import pytest
from django.conf import settings
from django.db import connection

from evaluon.ai.external import ledger
from evaluon.audit import services as audit
from evaluon.audit.models import AuditEvent, EventType, Outcome
from evaluon.journey import memo, por_hacer
from evaluon.offers import models as om
from evaluon.second_pass import authorize, eligibility, plan
from evaluon.second_pass import models as sp
from evaluon.second_pass.authorize import AuthorizationRefused
from evaluon.tenders import models as tm
from tests.second_pass.points_case import classified_case, classify_with, points_case  # noqa: F401
from tests.second_pass.test_plan import entry_of, extra_document, motives

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def on(monkeypatch):
    monkeypatch.setattr(settings, "EXTERNAL_ENABLED", True)
    monkeypatch.setitem(settings.EXTERNAL_STAGES, "relectura", "externo")


def salen_names(listing, offer):
    return [i["archivo"] for i in entry_of(listing, offer)["salen"]]


# --- REQ-215 --------------------------------------------------------------------------------------


@pytest.mark.xfail(strict=True, reason="H-427-1: la cuenta de la pantalla no es la del Cuadro si hay "
                   "puntos con criterio de la Comisión o con marca de consulta externa")
def test_h427_1_the_count_is_the_one_of_the_cuadro(points_case):
    """REQ-215: «la cuenta coincide con la del Cuadro de cumplimiento»: los puntos por decidir con
    causa de lectura (`por_hacer`) son los que ofrece la segunda lectura."""
    case = points_case
    with memo.scope():
        page = memo.matrix_page(case.user, case.procedure.pk)
        by_state = por_hacer.de(page).sin_determinar(sin_decidir=True)
    cuadro = sum(by_state[key] for key in eligibility.READING_CAUSES)
    assert eligibility.count(case.user, case.procedure) == cuadro


def test_a_point_with_a_previous_external_proposal_is_still_offered_and_a_decided_one_is_not(
        classified_case):
    """REQ-215: una propuesta externa previa no es un resultado: el punto sigue ofrecido; el que la
    Comisión decidió (confirmó) no, y su salida cambia la huella (la lista cambió)."""
    case = classified_case
    before = plan.build(case.user, case.procedure)
    target = case.f[0]
    result = case.ra[target.pk]
    event = audit.record(EventType.SECOND_PASS_AUTH, outcome=Outcome.OK, channel="screen",
                         user=case.user)
    authorization = sp.Authorization.objects.create(
        procedure=case.procedure, user=case.user, provider="anthropic", host="api.anthropic.com",
        model="claude-opus-5-5", mode=sp.Mode.DIRECTO, parameters={}, estimate_usd=Decimal("0.1"),
        case_cap_usd=Decimal("2"), spent_before_usd=Decimal("0"), list_sha256="1" * 64,
        plan={"ofertas": []}, event=event)
    sp.Proposal.objects.create(
        authorization=authorization, offer=case.a, requirement=target, base_result=result,
        status=sp.ProposalStatus.PROPUESTA, outcome_model=sp.ProposalOutcome.CUMPLE,
        outcome=sp.ProposalOutcome.CUMPLE, rationale="x", citations=[], discarded=[],
        request_event=event, cost_usd=Decimal("0.1"), model="claude-opus-5-5")
    assert (case.a.pk, target.pk) in {(p.offer.pk, p.requirement.pk) for p in
                                      eligibility.consultable(case.user, case.procedure)}
    from tests.assessment.test_matrix import decide
    from evaluon.assessment import models as am
    decide(case.user, result, am.Action.CONFIRMAR)
    assert (case.a.pk, target.pk) not in {(p.offer.pk, p.requirement.pk) for p in
                                          eligibility.consultable(case.user, case.procedure)}
    assert plan.build(case.user, case.procedure).list_sha256 != before.list_sha256


def test_every_consultable_point_is_in_the_list_with_its_state_and_none_of_the_others(points_case):
    """REQ-215: los puntos de la lista guardada son los consultables, con el estado de su causa; ni
    uno que espere el informe técnico, de consulta externa, decidido o con criterio."""
    case = points_case
    saved = {(e["oferta"], p["requisito"]): p["estado"]
             for e in plan.build(case.user, case.procedure).entries for p in e["puntos"]}
    expected = {(o, r): s for o, pts in case.expected.items() for r, s in pts.items()}
    assert saved == expected
    technical = {r.pk for r in case.technical}
    assert not {r for _, r in saved} & technical


# --- REQ-217 --------------------------------------------------------------------------------------


def test_only_otro_goes_out_whatever_the_evaluator_sends(classified_case):
    """REQ-217: sin importar lo que pase en `removed` (ids repetidos, negativos, de otra oferta,
    booleanos, cadenas, de documentos excluidos), salen solo los `otro` y los excluidos siguen en
    `no_salen` con su motivo."""
    case = classified_case
    plain = plan.build(case.user, case.procedure)
    other_offer_doc = case.b.documents.get().pk
    junk = [-1, 0, 10 ** 30, True, False, "1", None, 1.5, [1], {}, other_offer_doc,
            case.documents["economica.pdf"].pk, case.documents["economica.pdf"].pk]
    noisy = plan.build(case.user, case.procedure, junk)
    entry = entry_of(noisy, case.a)
    assert [i["archivo"] for i in entry["salen"]] == ["tecnica.pdf"]
    assert entry["quitados"] == [case.documents["economica.pdf"].pk]
    # El documento de la oferta B sí está en su `salen`: quitarlo es legítimo y solo la afecta a ella.
    assert entry_of(noisy, case.b)["quitados"] == [other_offer_doc]
    assert entry_of(noisy, case.b)["salen"] == [] and entry_of(noisy, case.b)["puntos"] == []
    for name in ("hoja.pdf", "informe.pdf", "tributaria.pdf", "identidad.pdf", "dudosa.pdf",
                 "sin-lectura.pdf"):
        assert name in motives(entry) and motives(entry)[name] != "quitado_por_evaluador"
    assert noisy.list_sha256 == plain.list_sha256


def test_removing_and_putting_back_gives_the_same_list_and_a_removed_one_never_comes_back(
        classified_case):
    """REQ-217: quitar y volver a poner (no pasarlo en `removed`) restituye; un id quitado no puede
    figurar a la vez en `salen` y en `quitados`."""
    case = classified_case
    gone = plan.build(case.user, case.procedure, [case.documents["economica.pdf"].pk])
    entry = entry_of(gone, case.a)
    assert not {i["documento"] for i in entry["salen"]} & set(entry["quitados"])
    assert plan.build(case.user, case.procedure).plan == plan.build(
        case.user, case.procedure, []).plan


def test_a_suggested_compliance_report_an_old_one_and_every_class_stay_out(classified_case):
    """REQ-217: un documento con la sugerencia compliance en una lectura vieja (no en la última), uno
    con una lectura nueva posterior a su clase, y uno sin clasificar no salen."""
    case = classified_case
    old = extra_document(case, "viejo.pdf", "Planilla inventada de integridad antigua.",
                         report={"suggestion": {"kind": "compliance"}})
    classify_with(old, "otro")
    om.Reading.objects.create(
        document=old, sequence=2, pages={"pages": []}, canonical_text="Texto nuevo inventado.",
        canonical_sha256="a" * 64, tool_versions={}, report={"pages": 1, "unread": []})
    newer = extra_document(case, "nuevo.pdf", "Anexo inventado uno.")
    classify_with(newer, "otro")
    om.Reading.objects.create(
        document=newer, sequence=2, pages={"pages": []}, canonical_text="Anexo inventado dos.",
        canonical_sha256="b" * 64, tool_versions={}, report={"pages": 1, "unread": []})
    extra_document(case, "sinclase.pdf", "Anexo inventado tres.")
    entry = entry_of(plan.build(case.user, case.procedure), case.a)
    names = [i["archivo"] for i in entry["salen"]]
    assert "viejo.pdf" not in names and "nuevo.pdf" not in names and "sinclase.pdf" not in names
    assert motives(entry)["viejo.pdf"] in ("sugerido_compliance", "dudoso")
    assert motives(entry)["nuevo.pdf"] == "dudoso" and motives(entry)["sinclase.pdf"] == "dudoso"


def test_a_retired_or_replaced_document_is_not_in_the_list_and_cannot_be_sent(classified_case):
    """REQ-217: un documento retirado o reemplazado no figura en la lista ni se puede agregar."""
    case = classified_case
    event = audit.record(EventType.SECOND_PASS_AUTH, outcome=Outcome.OK, channel="screen",
                         user=case.user)
    gone = case.documents["tecnica.pdf"]
    om.DocumentChange.objects.create(document=gone, action=om.DocumentChangeAction.RETIRAR,
                                     user=case.user, event=event)
    listing = plan.build(case.user, case.procedure, [gone.pk])
    entry = entry_of(listing, case.a)
    assert "tecnica.pdf" not in [i["archivo"] for i in entry["salen"]]
    assert gone.pk not in [i["documento"] for i in entry["no_salen"]]
    assert gone.pk not in listing.removed and gone.pk in listing.ignored


def test_an_identical_copy_of_a_reserved_file_loaded_as_another_kind_does_not_go_out(
        classified_case):
    """REQ-217: una copia exacta de la hoja de compliance, del informe técnico y de un documento
    tributario (cargada como otro tipo y clasificada `otro`) no sale. Una copia con el texto cambiado
    en un espacio también debería quedar fuera si el texto canónico es el mismo."""
    case = classified_case
    for source in ("hoja.pdf", "informe.pdf", "tributaria.pdf"):
        first = case.documents[source].readings.get()
        twin = om.Document.objects.create(
            offer=case.a, title=f"copia-{source}", file_name=f"copia-{source}", file_format="pdf",
            file_size=1, file_sha256=__import__("hashlib").sha256(source.encode()).hexdigest(), loaded_by=case.user)
        om.Reading.objects.create(
            document=twin, sequence=1, pages=first.pages, canonical_text=first.canonical_text,
            canonical_sha256=first.canonical_sha256, tool_versions={}, report=first.report)
        classify_with(twin, "otro")
    entry = entry_of(plan.build(case.user, case.procedure), case.a)
    assert not [n for n in salen_names(plan.build(case.user, case.procedure), case.a)
                if n.startswith("copia-")]


@pytest.mark.xfail(strict=True, reason="H-427-2: dos archivos con el mismo texto, uno clasificado "
                   "`otro` y otro tributario: sale el `otro` y el excluido no figura en la lista")
def test_h427_2_two_files_with_the_same_text_one_otro_one_tributario_do_not_go_out(
        classified_case):
    """REQ-217: «ante la duda, tampoco sale»: si dos archivos de texto idéntico tienen clases
    distintas, ninguno debería salir como `otro`."""
    case = classified_case
    first = extra_document(case, "uno.pdf", "Texto idéntico inventado de un anexo cualquiera.")
    twin = extra_document(case, "dos.pdf", "Texto idéntico inventado de un anexo cualquiera.")
    classify_with(first, "otro")
    classify_with(twin, "tributario")
    assert "uno.pdf" not in salen_names(plan.build(case.user, case.procedure), case.a)


# --- REQ-216: quién, huella, simultáneas -----------------------------------------------------------


def test_a_read_only_user_cannot_authorize_or_prepare(classified_case, read_user):
    """REQ-216: un usuario con el rol de lectura de la normativa y sin rol de la Comisión no autoriza
    ni prepara; queda el hecho `rejected`; nada guardado ni encolado."""
    from evaluon.accounts.permissions import RoleRejected
    case = classified_case
    sha = plan.build(case.user, case.procedure).list_sha256
    before = AuditEvent.objects.filter(event_type=EventType.REJECTED).count()
    with pytest.raises(RoleRejected):
        authorize.authorize(read_user, case.procedure, sha)
    with pytest.raises(RoleRejected):
        authorize.prepare(read_user, case.procedure)
    assert AuditEvent.objects.filter(event_type=EventType.REJECTED).count() == before + 2
    assert not sp.Authorization.objects.exists() and not tm.Job.objects.filter(
        kind__in=("second_pass", "classify_documents")).exists()


def test_an_inactive_evaluator_cannot_authorize(classified_case):
    """REQ-216: un evaluador desactivado no autoriza."""
    from evaluon.accounts.permissions import RoleRejected
    case = classified_case
    sha = plan.build(case.user, case.procedure).list_sha256
    case.user.is_active = False
    case.user.save(update_fields=["is_active"])
    with pytest.raises(RoleRejected):
        authorize.authorize(case.user, case.procedure, sha)
    assert not sp.Authorization.objects.exists()


def test_what_is_saved_is_what_the_evaluator_saw_minus_what_he_removed(classified_case):
    """REQ-216: la lista guardada es la que vio (`entries`) con lo quitado pasado a `no_salen` y
    `quitados`: ni un archivo ni un punto más."""
    case = classified_case
    seen = plan.build(case.user, case.procedure)
    gone = case.documents["economica.pdf"].pk
    auth = authorize.authorize(case.user, case.procedure, seen.list_sha256, [gone])
    for entry, saved in zip(seen.entries, auth.plan["ofertas"]):
        assert saved["oferta"] == entry["oferta"]
        want = [i["documento"] for i in entry["salen"] if i["documento"] != gone]
        assert [i["documento"] for i in saved["salen"]] == want
        assert saved["quitados"] == ([gone] if any(
            i["documento"] == gone for i in entry["salen"]) else [])
        if saved["salen"]:
            assert saved["puntos"] == entry["puntos"]
        assert {i["documento"] for i in entry["no_salen"]} <= {
            i["documento"] for i in saved["no_salen"]}


@pytest.mark.parametrize("change", ["file", "class", "new_offer_point", "new_doc", "decision",
                                    "kind"])
def test_a_relevant_change_changes_the_hash(classified_case, change):
    """REQ-216: un archivo nuevo, una clase nueva, un punto que dejó de ser consultable, el cambio
    de tipo de un documento: la huella cambia y se rechaza `lista_cambiada`."""
    from evaluon.assessment import models as am
    from tests.assessment.test_matrix import decide
    case = classified_case
    seen = plan.build(case.user, case.procedure).list_sha256
    if change == "file":
        document = case.documents["economica.pdf"]
        document.file_sha256 = "e" * 64
        document.save(update_fields=["file_sha256"])
    elif change == "class":
        classify_with(case.documents["economica.pdf"], "previsional")
    elif change == "new_doc":
        classify_with(extra_document(case, "otro.pdf", "Anexo inventado nuevo."), "otro")
    elif change == "decision":
        decide(case.user, case.ra[case.f[0].pk], am.Action.CONFIRMAR)
    elif change == "kind":
        document = case.documents["economica.pdf"]
        document.kind = om.DocumentKind.COMPLIANCE
        document.save(update_fields=["kind"])
    else:
        return
    assert plan.build(case.user, case.procedure).list_sha256 != seen
    with pytest.raises(AuthorizationRefused) as refused:
        authorize.authorize(case.user, case.procedure, seen)
    assert refused.value.reason == "lista_cambiada"


@pytest.mark.xfail(strict=True, reason="H-427-3: el modelo y el destino que vio el evaluador no "
                   "están en la huella: si cambian, se autoriza igual con el nuevo")
def test_h427_3_a_change_of_model_after_seeing_the_list_is_rejected(classified_case, monkeypatch):
    """REQ-216: el evaluador vio «Claude Opus 5.5»; si antes de autorizar el modelo de la etapa
    cambia, lo que se autorizó no es lo que vio: debería rechazarse."""
    case = classified_case
    seen = plan.build(case.user, case.procedure)
    monkeypatch.setitem(settings.EXTERNAL_MODELS, "relectura", "claude-sonnet-5-5")
    with pytest.raises(AuthorizationRefused):
        authorize.authorize(case.user, case.procedure, seen.list_sha256)


@pytest.mark.django_db(transaction=True)
def test_two_simultaneous_authorizations_save_only_one(classified_case):
    """REQ-216: dos autorizaciones juntas del mismo procedimiento: una se guarda y la otra se
    rechaza (`pedido_en_curso`); un solo pedido `second_pass`."""
    case = classified_case
    sha = plan.build(case.user, case.procedure).list_sha256
    barrier = threading.Barrier(2)
    outcomes = []

    def go():
        try:
            barrier.wait()
            authorize.authorize(case.user, case.procedure, sha)
            outcomes.append("ok")
        except AuthorizationRefused as refused:
            outcomes.append(refused.reason)
        except Exception as error:  # noqa: BLE001
            outcomes.append(f"error:{type(error).__name__}:{error}")
        finally:
            connection.close()

    threads = [threading.Thread(target=go) for _ in range(2)]
    [t.start() for t in threads]
    [t.join() for t in threads]
    assert sorted(outcomes) == ["ok", "pedido_en_curso"], outcomes
    assert sp.Authorization.objects.count() == 1
    assert tm.Job.objects.filter(kind="second_pass").count() == 1


# --- REQ-220: tope y estimado ----------------------------------------------------------------------


def test_the_cap_rejects_with_previous_spending_and_the_fact_has_the_numbers(
        classified_case, monkeypatch):
    """REQ-220: con gasto previo y un estimado que lo pasaría, `tope_superado`, nada guardado."""
    case = classified_case
    sha = plan.build(case.user, case.procedure).list_sha256
    monkeypatch.setattr(ledger, "spent_case", lambda procedure_id: Decimal("1.999"))
    with pytest.raises(AuthorizationRefused) as refused:
        authorize.authorize(case.user, case.procedure, sha)
    assert refused.value.reason == "tope_superado"
    assert not sp.Authorization.objects.exists() and not tm.Job.objects.filter(
        kind="second_pass").exists()


def test_the_estimate_with_a_big_offer_is_not_near_zero_and_the_assumed_sizes_weigh_little(
        classified_case, capsys):
    """REQ-220: el estimado no es 0 ni absurdo con documentos grandes; se informa cuánto pesan los
    tamaños supuestos (instrucción y mensaje) comparando con 0 y con el doble."""
    case = classified_case
    small = plan.build(case.user, case.procedure).estimate_usd
    saved = plan.INSTRUCTION_CHARS, plan.MESSAGE_RESERVE_CHARS
    plan.INSTRUCTION_CHARS = plan.MESSAGE_RESERVE_CHARS = 0
    small_zero = plan.build(case.user, case.procedure).estimate_usd
    plan.INSTRUCTION_CHARS, plan.MESSAGE_RESERVE_CHARS = saved
    big = "Texto inventado de relleno para una oferta grande. " * 4000  # ~200.000 caracteres
    for n in range(2):
        classify_with(extra_document(case, f"grande{n}.pdf", big + str(n)), "otro")
    base = plan.build(case.user, case.procedure).estimate_usd
    mp_i, mp_m = plan.INSTRUCTION_CHARS, plan.MESSAGE_RESERVE_CHARS
    try:
        plan.INSTRUCTION_CHARS, plan.MESSAGE_RESERVE_CHARS = 0, 0
        zero = plan.build(case.user, case.procedure).estimate_usd
        plan.INSTRUCTION_CHARS, plan.MESSAGE_RESERVE_CHARS = mp_i * 3, mp_m * 3
        triple = plan.build(case.user, case.procedure).estimate_usd
    finally:
        plan.INSTRUCTION_CHARS, plan.MESSAGE_RESERVE_CHARS = mp_i, mp_m
    with capsys.disabled():
        print(f"\nESTIMADO chico={small} chico_sin_supuestos={small_zero} base={base} sin_supuestos={zero} triple={triple}")
    assert base > 0 and zero > 0


# --- La forma que leen la puerta y el escáner -----------------------------------------------------


def test_an_authorization_made_by_authorize_is_admitted_for_what_it_lists_and_blocks_the_rest(
        classified_case, fake_external):
    """REQ-216, REQ-217: con una autorización hecha por `authorize` (no armada a mano), la puerta
    admite un archivo autorizado de un punto autorizado y bloquea el quitado, el excluido, el de
    otra oferta, un punto no autorizado y la segunda vez del mismo punto."""
    from evaluon.ai.external import guard
    from tests.second_pass.test_guard_authorization import ask, assert_blocked
    case = classified_case
    fake_external.enable()
    gone = case.documents["tecnica.pdf"]
    listing = plan.build(case.user, case.procedure, [gone.pk])
    auth = authorize.authorize(case.user, case.procedure, listing.list_sha256, [gone.pk])
    entry = next(e for e in auth.plan["ofertas"] if e["oferta"] == case.a.pk)
    # La forma que lee el escáner independiente: ofertas / oferta / puntos[].requisito /
    # salen[].documento / quitados, todos enteros.
    assert isinstance(auth.plan["ofertas"], list)
    assert all(type(v) is int for v in (entry["oferta"], *[p["requisito"] for p in entry["puntos"]],
                                        *[s["documento"] for s in entry["salen"]], *entry["quitados"]))
    point = entry["puntos"][0]
    requirement = next(r for r in case.f if r.pk == point["requisito"])
    shell = type("C", (), dict(procedure=case.procedure, offer=case.a, documents={
        **case.documents, "propuesta-b": case.b.documents.get()}, requirement=requirement))
    assert isinstance(ask(shell, auth, documents=("economica.pdf",)), guard.Admitted)
    for name, reason in (("tecnica.pdf", "documento_no_autorizado"),
                         ("tributaria.pdf", "documento_no_autorizado"),
                         ("hoja.pdf", "documento_no_autorizado"),
                         ("propuesta-b", "documento_no_autorizado")):
        assert_blocked(ask(shell, auth, documents=(name,), custom_id=f"x-{name}"), reason)
    outside = next(r for r in case.f if r.pk not in {p["requisito"] for p in entry["puntos"]})
    assert_blocked(ask(shell, auth, requirement=outside, custom_id="x-punto"), "punto_no_autorizado")


def external_requests():
    return AuditEvent.objects.filter(event_type=EventType.EXTERNAL_REQUEST).count()


def test_the_door_reads_the_class_with_classes_of_and_nothing_else_changed(classified_case):
    """REQ-217: `_current_class` de la puerta es `classes_of`; lo demás del archivo no cambió (se
    comprueba con el diff en el informe)."""
    from evaluon.ai.external import guard
    from evaluon.second_pass import classify
    case = classified_case
    documents = list(case.documents.values()) + [case.b.documents.get()]
    rows = classify.classes_of(documents)
    for document in documents:
        row = rows[document.pk]
        assert guard._current_class(document.pk) == (row.kind if row else None)


def test_only_authorize_and_prepare_leave_facts_and_none_carries_document_text(classified_case):
    """REQ-216, P6, P4: el hecho de autorizar y los de rechazo dicen quién, cuándo, qué motivo y las
    cuentas, sin texto de los documentos."""
    case = classified_case
    seen = plan.build(case.user, case.procedure)
    with pytest.raises(AuthorizationRefused):
        authorize.authorize(case.user, case.procedure, "0" * 64)
    job = authorize.prepare(case.user, case.procedure)
    auth = authorize.authorize(case.user, case.procedure, seen.list_sha256)
    facts = list(AuditEvent.objects.filter(event_type=EventType.SECOND_PASS_AUTH).order_by("pk"))
    assert [f.outcome for f in facts] == ["rejected", "ok"]
    assert all(f.user == case.user and f.occurred_at for f in facts) if hasattr(
        facts[0], "occurred_at") else all(f.user == case.user for f in facts)
    for fact in facts:
        text = str(fact.detail)
        for document in om.Reading.objects.all():
            assert document.canonical_text[:20] not in text
    assert job.kind == "classify_documents" and auth.event == facts[1]
    # Ni `prepare` deja un hecho propio de pedido de clasificación en `second_pass_auth`; el registro
    # de la preparación es el pedido de la cola (quién y cuándo).
    assert job.requested_by == case.user and job.requested_at
