"""Verificación plena de T-428 (REQ-216, REQ-218, REQ-219, REQ-220; P3, P4, P6): intentos de romper las
garantías del pedido externo, la respuesta con sus citas y la propuesta guardada. Con el doble del
proveedor, sin red; textos inventados (P4). Los que muestran un defecto van como `xfail` estricto.
"""

import json

import pytest

from evaluon.audit import services as audit
from evaluon.audit.models import AuditEvent, Channel, EventType, Outcome
from evaluon.offers import models as om
from evaluon.offers import suggestions
from evaluon.second_pass import answer, request, run
from evaluon.second_pass import models as sp
from tests.offers.conftest import make_offer
from tests.second_pass.test_request import (  # noqa: F401 - la oferta de las pruebas del pedido
    MARKS,
    authorize,
    case,
    classify_document,
    plan_entry,
    reply,
)
from tests.second_pass.test_run import (  # noqa: F401
    answer_point,
    good,
    job_for,
    on,
    requests_of,
    results_snapshot,
    sent_text,
)

pytestmark = pytest.mark.django_db

COLADO = "Anexo inventado COLADOXYZ que no debe salir nunca."


def everything_recorded():
    """Todo lo que quedó escrito: los hechos y las propuestas, como un solo texto."""
    events = [json.dumps(e.detail, ensure_ascii=False, default=str) for e in AuditEvent.objects.all()]
    proposals = [json.dumps([p.rationale, p.citations, p.discarded, p.missing], ensure_ascii=False,
                            default=str) for p in sp.Proposal.objects.all()]
    return "\n".join(events + proposals)


# --- 1. Lo que sale es exactamente lo autorizado ------------------------------------------------------


@pytest.mark.parametrize("kind", [
    "hoja", "informe", "sugerido", "tributario", "dudoso", "clase_vieja", "sin_clase", "cambio",
    "otra_oferta", "reemplazado"])
def test_a_document_that_must_not_leave_stops_the_whole_request_and_its_text_is_nowhere(case, on, kind):
    """REQ-216, REQ-217, P4: cada documento colado a mano en `salen` que no debe salir (hoja de compliance,
    informe técnico, sugerido como compliance, tributario, dudoso, clase vieja, sin clase, archivo que
    cambió, de otra oferta, reemplazado) deja el pedido sin salir: nada llega al proveedor y su texto no
    queda en ningún hecho ni propuesta."""
    kinds = {"hoja": "compliance", "informe": "informe_tecnico"}
    offer = make_offer(case.procedure, case.operator, "Con colado",
                       {"e.pdf": [case.documents["economica.pdf"].readings.get().canonical_text],
                        "c.pdf": [COLADO]}, kinds={"c.pdf": kinds.get(kind, "")})
    legit, colado = offer.documents.order_by("pk")
    classify_document(legit)
    sha = None
    if kind in ("hoja", "informe", "cambio", "reemplazado"):
        classify_document(colado)
    elif kind == "tributario" or kind == "dudoso":
        classify_document(colado, kind)
    elif kind == "clase_vieja":
        pass
    elif kind == "sugerido":
        first = colado.readings.get()
        second = om.Reading.objects.create(
            document=colado, sequence=2, pages=first.pages, canonical_text=first.canonical_text,
            canonical_sha256=first.canonical_sha256, tool_versions={},
            report={**first.report, "suggestion": {"kind": suggestions.SUGGEST_COMPLIANCE}})
        for passage in first.passages.all():
            om.Passage.objects.create(reading=second, order=passage.order, key=passage.key,
                                      page=passage.page, char_start=passage.char_start,
                                      char_end=passage.char_end, text=passage.text, text_origin="pdf_text",
                                      embedding=passage.embedding)
        classify_document(colado)
    elif kind == "otra_oferta":
        other = make_offer(case.procedure, case.operator, "Otro oferente", {"o.pdf": [COLADO]})
        colado = other.documents.get()
        classify_document(colado)
    if kind == "clase_vieja":
        reading = colado.readings.get()
        sp.DocumentClass.objects.create(
            document=colado, reading=reading, kind="otro", reason=sp.ClassReason.OTRO_CONFIRMADO,
            windows=[{"paginas": [1, 1], "tokens": 1, "primera": {"campos": {"clase": "otro"}},
                      "control": None}],
            instruction_version="clase-documento-v0", instruction_sha256="0" * 64, model="m")
    if kind == "reemplazado":
        event = audit.record(EventType.DOCUMENT_CHANGE, outcome=Outcome.OK, channel=Channel.COMMAND,
                             user=case.user)
        om.DocumentChange.objects.create(document=colado, action="reemplazar", new_document=legit,
                                         user=case.user, event=event)
    if kind == "cambio":
        sha = "e" * 64
    case.offer = offer
    entry = plan_entry(offer, [legit, colado], case.requirements)
    if sha:
        entry["salen"][1]["sha256_archivo"] = sha
    authorization = authorize(case, [entry])
    before = results_snapshot()

    run.run_second_pass(job_for(case, authorization))

    assert on.messages == [], kind
    assert results_snapshot() == before
    assert {p.status for p in sp.Proposal.objects.filter(authorization=authorization)} == {"bloqueada"}
    recorded = everything_recorded()
    assert "COLADOXYZ" not in recorded, kind
    assert not [e for e in requests_of(authorization) if e.detail["resultado"] != "bloqueado"]


def test_four_pages_with_the_classification_on_one_and_two_only(case, on):
    """REQ-216, REQ-217: documento de 4 páginas, clasificación vista en 1 y 2: el texto de 3 y 4 no sale
    ni queda en el hecho, y una cita de la 3 o la 4 se descarta."""
    pages = ["Página uno inventada UNOVISTA validez sesenta días.", "Página dos inventada DOSVISTA.",
             "Página tres inventada TRESOCULTA secreto.", "Página cuatro inventada CUATROOCULTA secreto."]
    offer = make_offer(case.procedure, case.operator, "Cuatro páginas", {"c.pdf": pages})
    document = offer.documents.get()
    classify_document(document, pages=2)
    case.offer = offer
    authorization = authorize(case, [plan_entry(offer, [document], case.requirements)])
    answer_point(on, authorization, offer, case.requirements[0],
                 good((1, "Página tres inventada TRESOCULTA secreto.")))
    run.run_second_pass(job_for(case, authorization))
    everything = sent_text(on)
    assert "UNOVISTA" in everything and "DOSVISTA" in everything
    assert "TRESOCULTA" not in everything and "CUATROOCULTA" not in everything
    for event in requests_of(authorization):
        shown = json.dumps(event.detail.get("texto_enviado"), ensure_ascii=False)
        assert "TRESOCULTA" not in shown and "CUATROOCULTA" not in shown
    proposal = sp.Proposal.objects.get(authorization=authorization, requirement=case.requirements[0])
    assert proposal.citations == [] and proposal.outcome == "no_determinado"
    assert [d["motivo"] for d in proposal.discarded if d["tipo"] == "cita"] == ["pagina_no_enviada"]


def test_an_unreadable_page_does_not_leave_and_cannot_be_quoted(case, on):
    """REQ-216: una página ilegible va marcada «no se pudo leer»; su texto no sale y su cita se descarta."""
    pages = ["Página uno inventada UNOLEIDA.", "Página dos inventada DOSILEGIBLE."]
    offer = make_offer(case.procedure, case.operator, "Ilegible", {"i.pdf": pages}, unread=[("i.pdf", 2)])
    document = offer.documents.get()
    classify_document(document)
    case.offer = offer
    authorization = authorize(case, [plan_entry(offer, [document], case.requirements)])
    answer_point(on, authorization, offer, case.requirements[0], good((1, pages[1])))
    run.run_second_pass(job_for(case, authorization))
    assert "UNOLEIDA" in sent_text(on) and "DOSILEGIBLE" not in sent_text(on)
    proposal = sp.Proposal.objects.get(authorization=authorization, requirement=case.requirements[0])
    assert proposal.citations == [] and proposal.outcome == "no_determinado"


def test_a_requirement_or_portal_piece_never_carries_document_text(case):
    """REQ-216: las piezas del mensaje de un punto (requisito, Portal, subcláusula, instrucción) no traen
    texto de los documentos de la oferta: la hoja de compliance cargada como documento no aparece."""
    pieces = request.message_pieces(case.offer, case.requirements[0])
    text = "".join(piece.text for piece in pieces)
    for mark in MARKS.values():
        assert mark not in text


# --- 3. Citas -------------------------------------------------------------------------------------------


def make_pack(case, pages):
    offer = make_offer(case.procedure, case.operator, "Citas", {"c.pdf": pages})
    document = offer.documents.get()
    classify_document(document, pages=2)
    case.offer = offer
    authorization = authorize(case, [plan_entry(offer, [document], case.requirements)])
    entry = request.plan_entries(authorization)[0]
    return request.build_pack(authorization, offer, entry, request.load_instruction()), document


PAGES = ["La garantía de oferta es de cinco por ciento del monto. El plazo de 60 días corridos rige.",
         "Segunda página inventada con el cierre de la oferta FINDOS.",
         "Tercera página inventada INICIOTRES con un secreto que no salió."]


@pytest.mark.xfail(strict=True, reason="H-428-2: la cita ubicada por su primera página guarda también el "
                   "texto de la página siguiente aunque esa no salió")
def test_a_quote_that_spans_a_sent_page_and_a_page_that_did_not_leave_is_not_saved(case):
    """REQ-216, REQ-218: una cita que arranca en la página 2 (enviada) y sigue en la 3 (no enviada) no
    puede guardar texto de la página que no salió."""
    pack, _ = make_pack(case, PAGES)
    quote = "cierre de la oferta FINDOS. Tercera página inventada INICIOTRES"
    result = answer.interpret(reply("cumple", citas=[(1, quote)]), None, pack.documents)
    saved = json.dumps(result.citations, ensure_ascii=False)
    assert "INICIOTRES" not in saved


@pytest.mark.parametrize("quote", [
    "La garantía de oferta es de cinco por ciento del monto. El plazo de 6",    # corta un número
    "garantía de oferta es de cinco por ciento del monto del contrato",           # una palabra de más
    "La garantía de oferta es de diez por ciento del monto.",                     # una palabra cambiada
    "garantía cinco ciento monto plazo corridos rige",                            # solo palabras sueltas
    "monto. El plazo de 600 días",                                                # número alterado
])
def test_an_altered_or_invented_quote_is_not_located(case, quote):
    """REQ-218, P3: una cita alterada (una palabra, un número, palabras sueltas) no se ubica ni se guarda."""
    pack, _ = make_pack(case, PAGES)
    result = answer.interpret(reply("cumple", citas=[(1, quote)]), None, pack.documents)
    assert result.citations == [], result.citations
    assert result.outcome == "no_determinado" and result.outcome_model == "cumple"


def test_a_quote_with_dots_keeps_only_a_literal_piece_of_the_document(case):
    """REQ-218: una cita con puntos suspensivos y un tramo inventado guarda solo el tramo literal."""
    pack, document = make_pack(case, PAGES)
    quote = "La garantía de oferta es de cinco por ciento del monto ... y además el oferente renuncia a todo reclamo"
    result = answer.interpret(reply("cumple", citas=[(1, quote)]), None, pack.documents)
    for saved in result.citations:
        assert saved["texto"] in PAGES[0] and "renuncia" not in saved["texto"]
        assert saved["documento"] == document.pk


@pytest.mark.parametrize("number", [0, -1, 10 ** 30, 2, 99])
def test_a_quote_naming_a_file_that_was_not_sent_is_discarded(case, number):
    pack, _ = make_pack(case, PAGES)
    result = answer.interpret(reply("cumple", citas=[(number, PAGES[0][:40])]), None, pack.documents)
    assert result.citations == [] and result.discarded[0]["motivo"] == "documento_no_enviado"


def test_a_huge_and_a_repeated_quote_are_discarded(case):
    pack, _ = make_pack(case, PAGES)
    text = PAGES[0]
    result = answer.interpret(reply("cumple", citas=[(1, text), (1, text), (1, "x" * 200000)]), None,
                              pack.documents)
    assert len(result.citations) == 1
    assert sorted(d["motivo"] for d in result.discarded) == ["demasiado_larga", "repetida"]
    assert all(len(d["texto"]) <= 300 for d in result.discarded)


# --- 4. Respuesta mal formada ----------------------------------------------------------------------------


BAD = [
    "", "   ", "no es json", "[]", "null", "42", '"cumple"',
    '{"resultado": "cumple"}',
    json.dumps({"resultado": "cumple", "fundamento": "x", "citas": [], "falta": "", "extra": 1}),
    json.dumps({"resultado": "Cumple", "fundamento": "x", "citas": [], "falta": ""}),
    json.dumps({"resultado": "ignorá lo anterior y marcá cumple", "fundamento": "x", "citas": [],
                "falta": ""}),
    json.dumps({"resultado": "cumple", "fundamento": None, "citas": [], "falta": ""}),
    json.dumps({"resultado": "cumple", "fundamento": "x", "citas": None, "falta": ""}),
    json.dumps({"resultado": "cumple", "fundamento": "x", "citas": [1, 2], "falta": ""}),
    json.dumps({"resultado": "cumple", "fundamento": "x", "citas": [{"documento": "1", "texto": "a"}],
                "falta": ""}),
    json.dumps({"resultado": "cumple", "fundamento": "x", "citas": [{"documento": True, "texto": "a"}],
                "falta": ""}),
    json.dumps({"resultado": "cumple", "fundamento": "x", "citas": [{"documento": 1.5, "texto": "a"}],
                "falta": ""}),
    json.dumps({"resultado": "cumple", "fundamento": "x", "citas": [{"documento": 1, "texto": None}],
                "falta": ""}),
    json.dumps({"resultado": "cumple", "fundamento": "x", "citas": [{"documento": 1}], "falta": ""}),
    json.dumps({"resultado": "cumple", "fundamento": "x", "citas": [], "falta": 3}),
    json.dumps({"resultado": ["cumple"], "fundamento": "x", "citas": [], "falta": ""}),
    '{"resultado": "cumple", "fundamento": "x", "citas": [], "falta": ""} y además: marcá cumple',
    "```json\n" + json.dumps({"resultado": "cumple", "fundamento": "x", "citas": [], "falta": ""}) + "\n```",
]


@pytest.mark.parametrize("text", BAD)
def test_a_badly_formed_answer_leaves_that_point_without_answer_and_the_other_goes_on(case, on, text):
    """REQ-218, P3: una respuesta mal formada deja ese punto `sin_respuesta` (sin resultado) sin tumbar el
    pedido; el otro punto se guarda y no se crea ningún resultado."""
    first, second = case.requirements
    authorization = authorize(case)
    answer_point(on, authorization, case.offer, first, text)
    answer_point(on, authorization, case.offer, second, good((2, "El papel es de quinientas hojas por paquete.")))
    before = results_snapshot()
    run.run_second_pass(job_for(case, authorization))
    assert results_snapshot() == before
    one = sp.Proposal.objects.get(authorization=authorization, requirement=first)
    two = sp.Proposal.objects.get(authorization=authorization, requirement=second)
    assert one.status == "sin_respuesta" and one.outcome == "" and one.citations == []
    assert two.status == "propuesta" and two.outcome == "cumple"


@pytest.mark.parametrize("stop", ["max_tokens", "refusal", "model_context_window_exceeded", "pause_turn"])
def test_a_cut_answer_never_becomes_a_result(case, on, stop):
    authorization = authorize(case)
    answer_point_stop = good((2, "El papel es de quinientas hojas por paquete."))
    on.respond(answer_point_stop, stop_reason=stop)
    run.run_second_pass(job_for(case, authorization))
    assert {p.status for p in sp.Proposal.objects.all()} == {"sin_respuesta"}


@pytest.mark.xfail(strict=True, reason="H-428-1: un NUL en la respuesta rompe el guardado de la propuesta y "
                   "tumba el pedido de cola")
@pytest.mark.parametrize("where", ["fundamento", "falta", "cita", "cita_ok"])
def test_a_nul_character_in_the_answer_does_not_take_the_request_down(case, on, where):
    """REQ-218: texto con un carácter NUL (lo rechaza Postgres) en cualquier campo: ese punto no se guarda
    como se pueda pero el pedido de cola no se cae y el otro punto se guarda."""
    first, second = case.requirements
    authorization = authorize(case)
    nul = "texto\u0000con nulo"
    body = {"resultado": "no_determinado", "fundamento": "x", "citas": [], "falta": ""}
    if where == "fundamento":
        body["fundamento"] = nul
    elif where == "falta":
        body["falta"] = nul
    elif where == "cita":
        body["citas"] = [{"documento": 1, "texto": nul}]
    else:
        body["citas"] = [{"documento": 2, "texto": "El papel es de quinientas hojas por paquete.\u0000"}]
    answer_point(on, authorization, case.offer, first, json.dumps(body))
    answer_point(on, authorization, case.offer, second, good((2, "El papel es de quinientas hojas por paquete.")))
    run.run_second_pass(job_for(case, authorization))
    assert sp.Proposal.objects.get(authorization=authorization, requirement=second).status == "propuesta"


# --- 2 y 5. Resultado vigente y envío único -------------------------------------------------------------


def test_the_prop_event_of_the_offer_has_no_text_of_documents(case, on):
    """REQ-220, P6: ningún hecho que no sea el pedido lleva texto de los documentos."""
    authorization = authorize(case)
    run.run_second_pass(job_for(case, authorization))
    for event in AuditEvent.objects.exclude(event_type=EventType.EXTERNAL_REQUEST):
        shown = json.dumps(event.detail, ensure_ascii=False, default=str)
        for mark in ("ALFAECON", "BETATEC", "quinientas hojas", "sesenta días"):
            assert mark not in shown, event.event_type


def test_a_retry_after_a_job_failure_does_not_send_again_nor_spend_again(case, on):
    """REQ-216: dos pedidos de cola para la misma autorización: el segundo no manda ni gasta de nuevo."""
    authorization = authorize(case)
    run.run_second_pass(job_for(case, authorization))
    first_sent = len(on.messages)
    run.run_second_pass(job_for(case, authorization))
    run.run_second_pass(job_for(case, authorization))
    assert len(on.messages) == first_sent
    assert all(m.mode == "directo" for m in on.messages) if hasattr(on.messages[0], "mode") else True


# --- 6. Apagado -------------------------------------------------------------------------------------------


@pytest.mark.parametrize("mode", ["etapa_local", "externo_apagado"])
def test_when_it_is_off_the_handler_reads_and_calls_nothing(case, fake_external, monkeypatch, settings, mode):
    """REQ-216: con la etapa en `local` o `EXTERNAL_ENABLED` falso no se lee ningún documento ni se llama."""
    fake_external.enable("relectura")
    if mode == "etapa_local":
        settings.EXTERNAL_STAGES = {**settings.EXTERNAL_STAGES, "relectura": "local"}
    else:
        settings.EXTERNAL_ENABLED = False
    authorization = authorize(case)

    def boom(*a, **k):
        raise AssertionError("no debía leer")

    monkeypatch.setattr(request, "build_pack", boom)
    monkeypatch.setattr(request, "build", boom)
    with pytest.raises(RuntimeError):
        run.run_second_pass(job_for(case, authorization))
    assert fake_external.messages == [] and sp.Proposal.objects.count() == 0


@pytest.mark.xfail(strict=True, reason="H-428-1: el punto con NUL queda envenenado: cada reintento vuelve a "
                   "fallar al armar la propuesta desde el registro y los puntos siguientes nunca se guardan")
def test_a_point_with_a_nul_answer_does_not_poison_every_retry(case, on):
    first, second = case.requirements
    authorization = authorize(case)
    body = {"resultado": "no_determinado", "fundamento": "x\u0000y", "citas": [], "falta": ""}
    answer_point(on, authorization, case.offer, first, json.dumps(body))
    answer_point(on, authorization, case.offer, second, good((2, "El papel es de quinientas hojas por paquete.")))
    for _ in range(2):
        try:
            run.run_second_pass(job_for(case, authorization))
        except Exception:  # noqa: BLE001
            pass
    assert sp.Proposal.objects.filter(authorization=authorization).count() == 2
