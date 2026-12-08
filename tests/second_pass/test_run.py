"""El manejador del pedido `second_pass` (T-428; REQ-216, REQ-218, REQ-219, REQ-220; plan 030, «Segunda
lectura externa» y «Registro de auditoría»; ADR-0100, ADR-0102).

Con el doble del proveedor (`fake_external`), sin red ni GPU. Lo que se prueba: lo que sale es la lista
autorizada y nada más (se compara el texto realmente enviado), un envío por oferta en modo directo, cada
propuesta con su hecho y su costo, el resultado vigente intacto, y qué pasa ante cada falla y al reanudar.
Textos inventados (P4).
"""

import json
from decimal import Decimal
from types import SimpleNamespace

import pytest

from evaluon.ai.external import client as external_client
from evaluon.ai.external import ledger
from evaluon.assessment import models as am
from evaluon.audit.models import AuditEvent, EventType, Outcome
from evaluon.second_pass import models as sp
from evaluon.second_pass import request, run
from evaluon.tenders import jobs
from evaluon.tenders import models as tm
from tests.offers.conftest import make_offer
from tests.second_pass.test_request import (  # noqa: F401 - la oferta de las pruebas del pedido
    MARKS,
    ECON,
    TECH,
    authorize,
    case,
    classify_document,
    make_result,
    plan_entry,
    reply,
)
from tests.second_pass.test_subclauses import make_document
from tests.second_pass.test_subclauses import requirement as quoted_requirement

pytestmark = pytest.mark.django_db

VALIDITY = "La oferta mantiene su validez por sesenta días corridos desde la apertura."
PAPER = "El papel es de quinientas hojas por paquete."
OTHER = ["Propuesta inventada de la otra oferta OMEGAOTRA. Cotiza el renglón uno a cuatro mil pesos."]


@pytest.fixture
def on(fake_external):
    """La función encendida: `EXTERNAL_ENABLED` y la etapa `relectura` en `externo`."""
    fake_external.enable("relectura")
    fake_external.respond(reply("no_determinado", "No consta en los documentos."))
    return fake_external


def job_for(case, authorization):
    return jobs.enqueue(tm.JobKind.SECOND_PASS, procedure=case.procedure, requested_by=case.user,
                        target_id=authorization.pk)


def answer_point(fake, authorization, offer, requirement, text):
    fake.respond(text, custom_id=request.custom_id_of(authorization, offer, requirement))


def good(*quotes, result="cumple"):
    return reply(result, "Lo dice el documento.", citas=list(quotes))


def requests_of(authorization):
    return list(AuditEvent.objects.filter(event_type=EventType.EXTERNAL_REQUEST,
                                          detail__autorizacion=authorization.pk).order_by("pk"))


def second_offer(case):
    offer = make_offer(case.procedure, case.operator, "Otro oferente inventado",
                       {"otra.pdf": OTHER}, kinds={"otra.pdf": "economica"})
    document = offer.documents.get()
    classify_document(document)
    return SimpleNamespace(offer=offer, document=document)


def results_snapshot():
    return list(am.Result.objects.order_by("pk").values()), am.Decision.objects.count()


def sent_text(fake):
    """Todo lo que salió: el sistema y el mensaje de cada pedido que llegó al proveedor."""
    return "\n".join(payload.system + "\n" + "\n".join(text for _, text in payload.messages)
                     for payload in fake.messages)


# --- Lo feliz --------------------------------------------------------------------------------------


def test_each_point_gets_its_proposal_and_the_current_result_does_not_change(case, on):
    """REQ-218: cada punto de la lista deja una propuesta aparte, con el resultado, el fundamento, las citas
    ubicadas, el hecho de su pedido y su costo; el resultado vigente de cada punto es el mismo antes y
    después y no se crea ningún resultado ni decisión."""
    first, second = case.requirements
    base = make_result(case, first)
    authorization = authorize(case, [plan_entry(
        case.offer, [case.documents["economica.pdf"], case.documents["tecnica.pdf"]],
        case.requirements, results={first.pk: base.pk})])
    answer_point(on, authorization, case.offer, first, good((2, PAPER), (1, VALIDITY)))
    answer_point(on, authorization, case.offer, second, good((1, "Una cita que no está.")))
    before = results_snapshot()

    summary = run.run_second_pass(job_for(case, authorization))

    assert results_snapshot() == before
    one = sp.Proposal.objects.get(authorization=authorization, requirement=first)
    two = sp.Proposal.objects.get(authorization=authorization, requirement=second)
    assert (one.status, one.outcome_model, one.outcome) == ("propuesta", "cumple", "cumple")
    assert one.base_result_id == base.pk and two.base_result_id is None
    assert one.citations == [
        {"documento": case.documents["tecnica.pdf"].pk, "texto": PAPER, "nivel": 1, "pagina": 1,
         "archivo": "tecnica.pdf"},
        {"documento": case.documents["economica.pdf"].pk, "texto": VALIDITY, "nivel": 1, "pagina": 2,
         "archivo": "economica.pdf"}]
    assert one.rationale == "Lo dice el documento."
    # La cita que no está en los archivos: se descarta, el punto lo dice y «cumple» queda «no determinado».
    assert (two.outcome_model, two.outcome) == ("cumple", "no_determinado") and two.citations == []
    assert [d["motivo"] for d in two.discarded if d["tipo"] == "cita"] == ["no_ubicada"]
    # El hecho de cada pedido, su costo y el modelo que respondió.
    for proposal in (one, two):
        event = proposal.request_event
        assert event.event_type == EventType.EXTERNAL_REQUEST and event.detail["resultado"] == "ok"
        assert event.detail["autorizacion"] == authorization.pk
        assert event.detail["requisito"] == proposal.requirement_id
        assert event.detail["modo"] == "directo" and event.detail["etapa"] == "relectura"
        assert proposal.cost_usd == run._cost(event.detail) > 0
        assert proposal.model == "claude-opus-5-5"
    assert summary["propuestas"] == 2 and summary["por_estado"] == {"propuesta": 2}
    total = sum((p.cost_usd for p in (one, two)), Decimal(0))
    assert abs(total - ledger.spent_case(case.procedure.pk)) < Decimal("0.00001")


def test_the_prop_event_of_the_offer_has_its_counts(case, on):
    """REQ-220 (P6): por oferta queda el hecho `second_pass_prop` con la autorización, el modelo, la
    instrucción y su huella y las cuentas; no lleva texto."""
    authorization = authorize(case)
    answer_point(on, authorization, case.offer, case.requirements[0], good((2, PAPER)))
    answer_point(on, authorization, case.offer, case.requirements[1], good())
    run.run_second_pass(job_for(case, authorization))
    [event] = AuditEvent.objects.filter(event_type=EventType.SECOND_PASS_PROP)
    detail = event.detail
    assert event.outcome == Outcome.OK and detail["authorization"] == authorization.pk
    assert detail["offer"] == case.offer.pk and detail["model"] == "claude-opus-5-5"
    assert detail["instruccion"]["version"] == "relectura-v2" and len(detail["instruccion"]["sha256"]) == 64
    counts = detail["counts"]
    assert counts["propuestas"] == 2 and counts["citas_ubicadas"] == 1
    assert counts["por_resultado"] == {"cumple": 1, "no_determinado": 1}
    assert counts["sin_cita_a_no_determinado"] == 1 and counts["por_estado"] == {"propuesta": 2}
    assert PAPER not in json.dumps(detail)


def test_what_leaves_is_exactly_the_authorized_list(case, on):
    """REQ-216: con la lista autorizada (dos archivos que salen y uno quitado), el texto de cada pedido
    registrado trae los archivos autorizados y nada de los demás: ni el quitado, ni el tributario, ni la
    hoja de compliance, ni la página que la clasificación no vio."""
    authorization = authorize(case)
    run.run_second_pass(job_for(case, authorization))
    events = requests_of(authorization)
    assert len(events) == 4 and {e.detail["resultado"] for e in events} == {"en_vuelo", "ok"}
    sent = [e for e in events if e.detail["resultado"] == "ok"]
    assert len(sent) == 2 == len(on.messages)
    allowed = {case.documents["economica.pdf"].pk, case.documents["tecnica.pdf"].pk}
    for event in sent:
        text = event.detail["texto_enviado"]
        shown = text if isinstance(text, str) else json.dumps(text, ensure_ascii=False)
        for mark in (MARKS["economica"], MARKS["tecnica"], PAPER, VALIDITY):
            assert mark in shown
        for name in ("quitada", "tributaria", "hoja", "pagina3"):
            assert MARKS[name] not in shown, name
        assert {d["documento"] for d in event.detail["filtro"]["documentos"]
                if d["origen"] == "oferta"} == allowed
    everything = sent_text(on)
    for page in ECON + TECH[:2]:
        assert page in everything
    for text in ("Constancia fiscal inventada", "Anexo inventado DELTAQUIT", "Hoja de compliance inventada",
                 "Página tres inventada"):
        assert text not in everything


def test_a_file_outside_the_list_never_leaves_even_if_it_is_in_the_list_by_mistake(case, on):
    """REQ-216, REQ-217: con un tributario y la hoja de compliance «colados» en la lista, ningún pedido
    sale: cada punto queda bloqueado por la puerta, sin texto en el registro, y nada llega al proveedor."""
    d = case.documents
    authorization = authorize(case, [plan_entry(
        case.offer, [d["economica.pdf"], d["tributaria.pdf"], d["hoja.pdf"]], case.requirements)])
    before = results_snapshot()
    run.run_second_pass(job_for(case, authorization))
    assert on.messages == [] and results_snapshot() == before
    proposals = list(sp.Proposal.objects.filter(authorization=authorization))
    assert {p.status for p in proposals} == {"bloqueada"} and len(proposals) == 2
    for proposal in proposals:
        reasons = proposal.discarded[0]["motivos"]
        assert proposal.discarded[0]["tipo"] == "bloqueo" and "clase_no_permitida" in reasons
        detail = proposal.request_event.detail
        assert detail["resultado"] == "bloqueado" and detail["texto_enviado"] is None
        assert MARKS["economica"] not in json.dumps(detail) and MARKS["tributaria"] not in json.dumps(detail)
    assert not [e for e in requests_of(authorization) if e.detail["resultado"] != "bloqueado"]


def test_one_send_per_offer_in_direct_mode_in_order_of_offer_number(case, on, monkeypatch):
    """ADR-0102: un `ledger.send` por oferta, en modo directo explícito y en orden de número de oferta; el
    `custom_id` de cada punto es único."""
    other = second_offer(case)
    d = case.documents
    entries = [
        plan_entry(other.offer, [other.document], case.requirements),
        plan_entry(case.offer, [d["economica.pdf"], d["tecnica.pdf"]], case.requirements)]
    authorization = authorize(case, entries)
    calls = []
    real = ledger.send

    def spy(admitted, **options):
        calls.append(([a.custom_id for a in admitted], options.get("mode")))
        return real(admitted, **options)

    monkeypatch.setattr(ledger, "send", spy)
    run.run_second_pass(job_for(case, authorization))
    assert [mode for _, mode in calls] == ["directo", "directo"] and len(calls) == 2
    assert [ids[0].split("-o")[1].split("-")[0] for ids, _ in calls] == [
        str(o.pk) for o in sorted((case.offer, other.offer), key=lambda o: o.number)]
    flat = [i for ids, _ in calls for i in ids]
    assert len(flat) == len(set(flat)) == 4
    assert sp.Proposal.objects.filter(authorization=authorization).count() == 4
    assert "OMEGAOTRA" in sent_text(on) and MARKS["economica"] in sent_text(on)
    other_texts = [p for p in on.messages if f"-o{other.offer.pk}-" in p.custom_id]
    assert other_texts and all(MARKS["economica"] not in p.system for p in other_texts)


def test_a_requirement_that_names_a_subclause_carries_its_text_and_the_notes_are_saved(case, on):
    """REQ-219: el pedido de un requisito que remite a otra subcláusula lleva su texto; la remisión que no
    se encuentra queda anotada en la propuesta para que el punto la informe; la que no remite no trae nada."""
    clause = "88.3. La garantía será del diez por ciento del monto adjudicado QUILOTEXTO."
    _, segments = make_document(case.procedure, case.operator, "Pliego inventado de la remisión", [
        ("88.3.", clause), ("90.1.", "90.1. El oferente presentará la documentación requerida.")])
    draft = tm.MatrixVersion.objects.create(procedure=case.procedure, number=99,
                                            created_by=case.operator)
    tender = SimpleNamespace(version=draft, segments={s.label: s for s in segments})
    found, missing, plain = (
        quoted_requirement(tender, text, number=number, segment=tender.segments["90.1."])
        for number, text in ((900, "Constituir la garantía según la subcláusula 88.3."),
                             (901, "Cumplir lo que dice la subcláusula 77.7."),
                             (902, "Presentar la documentación requerida.")))
    authorization = authorize(case, [plan_entry(
        case.offer, [case.documents["economica.pdf"]], [found, missing, plain])])
    run.run_second_pass(job_for(case, authorization))
    by_id = {p.custom_id: p for p in on.messages}
    text = {r.pk: by_id[request.custom_id_of(authorization, case.offer, r)].messages[0][1]
            for r in (found, missing, plain)}
    assert clause in text[found.pk] and "QUILOTEXTO" not in text[plain.pk]
    assert "QUILOTEXTO" not in text[missing.pk]
    notes = {r.pk: [d for d in sp.Proposal.objects.get(authorization=authorization,
                                                      requirement=r).discarded
                    if d["tipo"] == "nota_subclausula"] for r in (found, missing, plain)}
    assert notes[found.pk] == [] and notes[plain.pk] == []
    assert [(n["referencia"], n["motivo"]) for n in notes[missing.pk]] == [("77.7", "no_encontrada")]


# --- Las fallas -------------------------------------------------------------------------------------


def test_a_send_that_would_pass_the_cap_stays_blocked_without_text_and_the_proposals_say_so(
        case, on, settings):
    """REQ-220: un envío que pasaría el tope del procedimiento no sale: queda `bloqueado` con motivo `tope`
    y sin texto, nada llega al proveedor, las propuestas quedan en `tope` y lo dicen, y el resultado
    vigente no cambia."""
    settings.EXTERNAL_CASE_CAP_USD = Decimal("0.00000001")
    make_result(case, case.requirements[0])
    authorization = authorize(case)
    before = results_snapshot()
    run.run_second_pass(job_for(case, authorization))
    assert on.messages == [] and results_snapshot() == before
    proposals = list(sp.Proposal.objects.filter(authorization=authorization))
    assert len(proposals) == 2 and {p.status for p in proposals} == {"tope"}
    for proposal in proposals:
        assert proposal.discarded[0] == {"tipo": "tope", "motivo": "tope", "tope": "caso"}
        detail = proposal.request_event.detail
        assert detail["resultado"] == "bloqueado" and detail["motivo"] == "tope"
        assert detail["texto_enviado"] is None and proposal.cost_usd == 0
    assert ledger.spent_case(case.procedure.pk) == 0


def test_the_stage_stop_leaves_the_points_that_are_left_in_tope_and_says_so(case, on, settings):
    """REQ-220 (ADR-0102): cuando el gasto de la etapa llega a su freno, las ofertas que faltan quedan en
    `tope` con motivo `etapa`; la primera, ya leída, conserva su propuesta."""
    settings.EXTERNAL_STAGE_ESTIMATE_USD = {**settings.EXTERNAL_STAGE_ESTIMATE_USD,
                                            "relectura": Decimal("0.000001")}
    other = second_offer(case)
    d = case.documents
    entries = [plan_entry(case.offer, [d["economica.pdf"], d["tecnica.pdf"]], case.requirements),
               plan_entry(other.offer, [other.document], case.requirements)]
    entries.sort(key=lambda e: e["numero"])
    authorization = authorize(case, entries)
    run.run_second_pass(job_for(case, authorization))
    first_offer, second_offer_ = sorted((case.offer, other.offer), key=lambda o: o.number)
    assert {p.status for p in sp.Proposal.objects.filter(authorization=authorization,
                                                         offer=first_offer)} == {"propuesta"}
    stopped = list(sp.Proposal.objects.filter(authorization=authorization, offer=second_offer_))
    assert len(stopped) == 2 and {p.status for p in stopped} == {"tope"}
    assert all(p.discarded[0]["motivo"] == "etapa" for p in stopped)
    assert len(on.messages) == 2


def test_a_service_that_does_not_answer_leaves_the_points_as_they_were(case, on):
    """REQ-218: si el servicio no responde, cada punto queda `sin_respuesta` con el hecho del pedido
    fallido; el resultado vigente no cambia y el pedido de la cola termina bien."""
    on.unavailable()
    make_result(case, case.requirements[0])
    authorization = authorize(case)
    before = results_snapshot()
    job = job_for(case, authorization)
    jobs.run(job)
    job.refresh_from_db()
    assert job.status == tm.JobStatus.DONE and results_snapshot() == before
    proposals = list(sp.Proposal.objects.filter(authorization=authorization))
    assert {p.status for p in proposals} == {"sin_respuesta"} and len(proposals) == 2
    for proposal in proposals:
        assert proposal.outcome == proposal.outcome_model == "" and proposal.citations == []
        assert proposal.request_event.detail["resultado"] == "error"
        assert proposal.discarded[0]["tipo"] == "sin_respuesta"


@pytest.mark.parametrize("stop_reason,text,problem", [
    ("max_tokens", good((2, PAPER)), "cortada"),
    ("end_turn", "esto no es json", "no_es_json"),
    ("end_turn", json.dumps({"resultado": "cumple"}), "fuera_de_esquema")])
def test_a_cut_or_out_of_schema_answer_leaves_the_point_without_answer(case, on, stop_reason, text,
                                                                        problem):
    """REQ-218: una respuesta cortada o fuera de esquema deja la propuesta en `sin_respuesta`, con el costo
    del pedido y el motivo; el resultado vigente no cambia."""
    on.respond(text, stop_reason=stop_reason)
    make_result(case, case.requirements[0])
    authorization = authorize(case)
    before = results_snapshot()
    run.run_second_pass(job_for(case, authorization))
    assert results_snapshot() == before
    for proposal in sp.Proposal.objects.filter(authorization=authorization):
        assert proposal.status == "sin_respuesta" and proposal.outcome == "" and proposal.citations == []
        assert proposal.discarded[0] == {"tipo": "sin_respuesta", "motivo": problem}
        assert proposal.request_event.detail["resultado"] == "ok" and proposal.cost_usd > 0


def test_a_list_that_changed_after_authorizing_blocks_the_points(case, on):
    """REQ-216: un archivo que cambió de clase después de autorizar no se lee ni sale; los puntos quedan
    bloqueados por la puerta y nada llega al proveedor."""
    authorization = authorize(case)
    classify_document(case.documents["tecnica.pdf"], "identidad")
    run.run_second_pass(job_for(case, authorization))
    assert on.messages == []
    proposals = list(sp.Proposal.objects.filter(authorization=authorization))
    assert {p.status for p in proposals} == {"bloqueada"}
    assert all("clase_no_permitida" in p.discarded[0]["motivos"] for p in proposals)


def test_a_malformed_list_blocks_the_points_without_a_request(case, on):
    """REQ-216: una lista con un número repetido no arma ningún pedido: los puntos quedan `bloqueada`
    (`lista_mal_formada`), sin hecho de pedido, y nada sale."""
    d = case.documents
    entry = plan_entry(case.offer, [d["economica.pdf"], d["tecnica.pdf"]], case.requirements)
    entry["salen"][1]["numero_en_pedido"] = 1
    authorization = authorize(case, [entry])
    run.run_second_pass(job_for(case, authorization))
    assert on.messages == [] and requests_of(authorization) == []
    for proposal in sp.Proposal.objects.filter(authorization=authorization):
        assert proposal.status == "bloqueada" and proposal.request_event is None
        assert proposal.discarded[0] == {"tipo": "bloqueo", "motivos": ["lista_mal_formada"]}


def test_a_list_without_files_blocks_the_points(case, on):
    """REQ-216: si el evaluador dejó la oferta sin ningún archivo, no sale nada."""
    d = case.documents
    entry = plan_entry(case.offer, [d["economica.pdf"]], case.requirements, removed=[d["economica.pdf"]])
    authorization = authorize(case, [entry])
    run.run_second_pass(job_for(case, authorization))
    assert on.messages == []
    assert {p.discarded[0]["motivos"][0] for p in sp.Proposal.objects.all()} == {"sin_archivos"}


def test_with_the_function_off_nothing_is_read_or_saved(case, fake_external):
    """REQ-221: con la etapa en `local` el pedido falla antes de leer nada: ni propuestas, ni hechos de
    pedido, ni mensajes."""
    authorization = authorize(case)
    job = job_for(case, authorization)
    jobs.run(job)
    job.refresh_from_db()
    assert job.status == tm.JobStatus.FAILED and "apagada" in job.error
    assert sp.Proposal.objects.count() == 0 and requests_of(authorization) == []
    assert fake_external.messages == []


def test_an_authorization_of_another_procedure_is_not_run(case, on):
    """REQ-216: el pedido tiene que ser del procedimiento de la autorización."""
    authorization = authorize(case)
    other = tm.Procedure.objects.create(number="OTRO-1/2026", procedure_type="Licitación inventada",
                                        subject="Otro objeto", authorization_date="2026-01-10",
                                        created_by=case.operator)
    job = jobs.enqueue(tm.JobKind.SECOND_PASS, procedure=other, requested_by=case.user,
                       target_id=authorization.pk)
    with pytest.raises(ValueError):
        run.run_second_pass(job)
    assert on.messages == [] and sp.Proposal.objects.count() == 0


def test_the_queue_runs_the_handler_and_reports_the_progress(case, on):
    """REQ-220: el manejador registrado en la cola lee la autorización del pedido; el avance dice cuántos
    puntos van de cuántos y que la evaluación local no cambia."""
    authorization = authorize(case)
    job = job_for(case, authorization)
    jobs.run(job)
    job.refresh_from_db()
    assert job.status == tm.JobStatus.DONE
    assert job.progress["total"] == 2 and job.progress["done"] == 2
    assert "La evaluación local no cambia." in job.progress["step"]
    assert job.progress["scope"] == f"Oferta {case.offer.number}"


# --- Reanudar -----------------------------------------------------------------------------------------


def test_running_the_same_authorization_again_sends_nothing(case, on):
    """REQ-216: una autorización sirve una vez por punto: al volver a correr el pedido no sale nada, no
    se repite ninguna propuesta ni ningún hecho de pedido."""
    authorization = authorize(case)
    run.run_second_pass(job_for(case, authorization))
    events, messages = len(requests_of(authorization)), len(on.messages)
    summary = run.run_second_pass(job_for(case, authorization))
    assert len(requests_of(authorization)) == events and len(on.messages) == messages == 2
    assert sp.Proposal.objects.filter(authorization=authorization).count() == 2
    assert summary["propuestas"] == 0


def test_after_a_crash_before_saving_the_proposal_is_rebuilt_from_the_registry(case, on, monkeypatch):
    """REQ-216, REQ-220: si el proceso muere después de la respuesta y antes de guardar la propuesta, al
    reanudar se arma con la respuesta ya registrada, sin volver a mandar ni a gastar."""
    authorization = authorize(case)
    answer_point(on, authorization, case.offer, case.requirements[0], good((2, PAPER)))
    real = run._Run.save
    state = {"calls": 0}

    def crash(self, *args, **kwargs):
        state["calls"] += 1
        raise RuntimeError("se cortó la luz")

    monkeypatch.setattr(run._Run, "save", crash)
    with pytest.raises(RuntimeError):
        run.run_second_pass(job_for(case, authorization))
    assert sp.Proposal.objects.count() == 0 and len(on.messages) == 2
    failed = AuditEvent.objects.get(event_type=EventType.SECOND_PASS_PROP)
    assert failed.outcome == Outcome.FAILED and "se cortó la luz" in failed.detail["error"]
    spent = ledger.spent_case(case.procedure.pk)

    monkeypatch.setattr(run._Run, "save", real)
    summary = run.run_second_pass(job_for(case, authorization))
    assert len(on.messages) == 2 and ledger.spent_case(case.procedure.pk) == spent
    first = sp.Proposal.objects.get(authorization=authorization, requirement=case.requirements[0])
    assert first.status == "propuesta" and [c["texto"] for c in first.citations] == [PAPER]
    assert first.request_event.detail["resultado"] == "ok" and first.cost_usd > 0
    assert summary["propuestas"] == 2 and summary["pudieron_haber_salido"] == 0


def test_a_request_that_may_have_gone_out_is_counted_as_used_and_reported_not_resent(
        case, on, monkeypatch):
    """REQ-216 (aviso de T-425): un hecho previo `en_vuelo` sin respuesta posterior es un pedido que pudo
    haber salido: al reanudar se trata como usado, queda `sin_respuesta` con su aviso, se informa y no se
    reenvía solo; el punto que no llegó a pedirse sí sale."""
    authorization = authorize(case)
    first, second = case.requirements
    calls = []

    def dies(payload, **options):
        calls.append(payload.custom_id)
        raise RuntimeError("se cayó el proceso a mitad de la llamada")

    monkeypatch.setattr(external_client, "send_message", dies)
    with pytest.raises(RuntimeError):
        run.run_second_pass(job_for(case, authorization))
    assert calls == [request.custom_id_of(authorization, case.offer, first)]
    assert [e.detail["resultado"] for e in requests_of(authorization)] == ["en_vuelo"]

    monkeypatch.setattr(external_client, "send_message", on.send_message)
    job = job_for(case, authorization)
    summary = run.run_second_pass(job)
    assert summary["pudieron_haber_salido"] == 1
    lost = sp.Proposal.objects.get(authorization=authorization, requirement=first)
    assert lost.status == "sin_respuesta" and lost.outcome == ""
    assert lost.discarded[0] == {"tipo": "sin_respuesta", "motivo": "pudo_haber_salido"}
    assert lost.request_event.detail["resultado"] == "en_vuelo"
    assert [p.custom_id for p in on.messages] == [request.custom_id_of(authorization, case.offer, second)]
    assert sp.Proposal.objects.get(authorization=authorization, requirement=second).status == "propuesta"
    job.refresh_from_db()
    assert "pudieron haberse pedido" in job.progress["step"]


def test_an_authorization_already_served_is_a_served_retry_not_an_error(case, on, monkeypatch):
    """REQ-216 (aviso de T-425): si el libro contesta `autorizacion_usada` (otro proceso ya sirvió el
    punto), no es un error: se resuelve con la respuesta ya registrada, sin volver a mandar."""
    authorization = authorize(case)
    answer_point(on, authorization, case.offer, case.requirements[0], good((2, PAPER)))
    real = run._Run.save
    monkeypatch.setattr(run._Run, "save", lambda self, *a, **k: (_ for _ in ()).throw(
        RuntimeError("se cortó la luz")))
    with pytest.raises(RuntimeError):
        run.run_second_pass(job_for(case, authorization))
    monkeypatch.setattr(run._Run, "save", real)
    sent_before = len(on.messages)

    # Mientras se arma el pedido el punto parece libre (otro proceso lo sirve en medio): el libro lo ve usado.
    used = ledger.authorization_used
    skipped = {"calls": 0}

    def late(authorization_id, offer_id, requirement_id):
        skipped["calls"] += 1
        return False if skipped["calls"] <= 2 * 2 else used(authorization_id, offer_id, requirement_id)

    monkeypatch.setattr(ledger, "authorization_used", late)
    run.run_second_pass(job_for(case, authorization))
    assert len(on.messages) == sent_before
    first = sp.Proposal.objects.get(authorization=authorization, requirement=case.requirements[0])
    assert first.status == "propuesta" and first.request_event.detail["resultado"] == "ok"
    assert first.discarded == [] or all(d["tipo"] != "bloqueo" for d in first.discarded)
