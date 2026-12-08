"""La respuesta del modelo externo y sus citas (T-428; REQ-218; plan 030, «Segunda lectura externa»;
ADR-0100, ADR-0095).

La respuesta es una propuesta: las citas se ubican en el texto del documento que se mandó, lo que se guarda
es el recorte de ese texto, la que no se ubica se descarta con su motivo y «cumple» o «no cumple» sin
ninguna cita ubicada se muestra «no determinado». Se decide por el campo `resultado` y por si la cita se
ubica, nunca por palabras del texto libre. Textos inventados (P4).
"""

import json

import pytest

from evaluon.second_pass import answer, request
from evaluon.second_pass import models as sp
from tests.second_pass.test_request import (  # noqa: F401 - la oferta de las pruebas del pedido
    authorize,
    case,
    pack_of,
    reply,
)

pytestmark = pytest.mark.django_db

PAPER = "El papel es de quinientas hojas por paquete."
VALIDITY = "La oferta mantiene su validez por sesenta días corridos desde la apertura."
PAGE_3 = "Página tres inventada ZETAPAG3 que la clasificación no vio."


@pytest.fixture
def documents(case):
    """Los archivos que salieron (número en el pedido → `SentDocument`): 1 economica.pdf y 2 tecnica.pdf."""
    return pack_of(authorize(case), case).documents


def interpret(documents, text, stop=None):
    return answer.interpret(text, stop, documents)


def test_a_literal_quote_is_located_and_saved_with_the_text_of_the_document(case, documents):
    """REQ-218: la cita que está en el archivo se guarda como un recorte del texto del documento, con el id
    del documento, su archivo, su página y el nivel de ubicación."""
    done = interpret(documents, reply("cumple", citas=[(2, PAPER)]))
    assert done.status == sp.ProposalStatus.PROPUESTA
    assert (done.outcome_model, done.outcome) == ("cumple", "cumple")
    assert done.citations == [{"documento": case.documents["tecnica.pdf"].pk, "texto": PAPER,
                               "nivel": 1, "pagina": 1, "archivo": "tecnica.pdf"}]
    assert done.discarded == [] and not done.lost_for_no_citation


def test_what_is_saved_is_the_text_of_the_document_not_what_the_model_wrote(case, documents):
    """REQ-218: el modelo copió con otros espacios y saltos de línea; se guarda el recorte del documento."""
    done = interpret(documents, reply("cumple", citas=[(1, "validez   por sesenta\ndías corridos")]))
    assert [c["texto"] for c in done.citations] == ["validez por sesenta días corridos"]
    assert done.citations[0]["pagina"] == 2 and done.citations[0]["archivo"] == "economica.pdf"


def test_a_quote_that_is_not_in_the_files_is_discarded_and_the_point_says_so(case, documents):
    """REQ-218: una cita que no es texto de un archivo enviado se descarta con su motivo; sin otra cita,
    «cumple» se muestra «no determinado» y lo que dijo el modelo queda guardado."""
    done = interpret(documents, reply("cumple", citas=[(1, "El oferente garantiza la entrega en un día.")]))
    assert done.status == sp.ProposalStatus.PROPUESTA and done.citations == []
    assert done.discarded == [{"tipo": "cita", "numero": 1,
                               "texto": "El oferente garantiza la entrega en un día.",
                               "motivo": answer.D_NOT_FOUND}]
    assert (done.outcome_model, done.outcome) == ("cumple", "no_determinado")
    assert done.lost_for_no_citation


def test_a_number_that_is_not_a_file_sent_is_discarded(documents):
    """REQ-218: el número 3 (el que se quitó) o el 9 (que no existe) no es un archivo enviado."""
    done = interpret(documents, reply("cumple", citas=[(3, "Anexo inventado DELTAQUIT que el evaluador"),
                                                       (9, PAPER), (0, PAPER)]))
    assert [item["motivo"] for item in done.discarded] == [answer.D_NO_DOCUMENT] * 3
    assert done.citations == [] and done.outcome == "no_determinado"


def test_a_quote_of_another_file_with_the_wrong_number_is_discarded(documents):
    """REQ-218: el texto es del archivo 2 pero el modelo dijo el 1: no se ubica en otro archivo."""
    done = interpret(documents, reply("cumple", citas=[(1, PAPER)]))
    assert done.citations == [] and done.discarded[0]["motivo"] == answer.D_NOT_FOUND


def test_a_quote_of_a_page_that_was_not_sent_is_discarded(documents):
    """REQ-217, REQ-218: la página 3 del archivo 2 está en el documento pero no salió (la clasificación no
    la vio): una cita de ahí no es evidencia de lo enviado."""
    done = interpret(documents, reply("cumple", citas=[(2, PAGE_3)]))
    assert done.citations == []
    assert done.discarded[0]["motivo"] == answer.D_PAGE and done.outcome == "no_determinado"


def test_a_repeated_and_an_empty_quote_are_discarded(documents):
    """REQ-218: la misma cita dos veces cuenta una; la vacía no es una cita."""
    done = interpret(documents, reply("cumple", citas=[(2, PAPER), (2, PAPER), (2, "  ")]))
    assert len(done.citations) == 1
    assert [item["motivo"] for item in done.discarded] == [answer.D_REPEATED, answer.D_EMPTY]
    assert done.outcome == "cumple"


def test_a_too_long_quote_is_discarded(documents, settings):
    """REQ-218: una cita más larga que el máximo de una cita se descarta."""
    settings.ASSESSMENT_CITATION_MAX_CHARS = 20
    done = interpret(documents, reply("cumple", citas=[(2, PAPER)]))
    assert done.discarded[0]["motivo"] == answer.D_TOO_LONG and done.citations == []


def test_a_tolerant_location_keeps_its_level_and_the_text_of_the_document(case, documents):
    """REQ-218 (ADR-0090): una cita que difiere en mayúsculas se ubica por un nivel tolerante; el nivel
    queda guardado y el texto es el del documento."""
    done = interpret(documents, reply("cumple", citas=[(2, PAPER.upper())]))
    assert [c["texto"] for c in done.citations] == [PAPER]
    assert done.citations[0]["nivel"] == 3


@pytest.mark.parametrize("result", ["cumple", "no_cumple"])
def test_cumple_or_no_cumple_without_a_located_quote_is_shown_as_undetermined(documents, result):
    """REQ-218 (P3): sin ninguna cita ubicada, «cumple» y «no cumple» se muestran «no determinado»."""
    done = interpret(documents, reply(result, "Lo dice el documento.", citas=[]))
    assert (done.outcome_model, done.outcome) == (result, "no_determinado")
    assert done.rationale == "Lo dice el documento." and done.lost_for_no_citation


@pytest.mark.parametrize("result", ["no_aplica", "no_determinado"])
def test_no_aplica_and_no_determinado_do_not_need_a_quote(documents, result):
    """REQ-218: «no aplica» y «no determinado» se guardan y se muestran como los dijo el modelo."""
    done = interpret(documents, reply(result, "No se da la condición.", citas=[], falta="Nada más."))
    assert done.status == sp.ProposalStatus.PROPUESTA
    assert (done.outcome_model, done.outcome) == (result, result) and done.missing == "Nada más."
    assert not done.lost_for_no_citation


def test_one_located_quote_is_enough_to_keep_the_result(documents):
    """REQ-218: con una cita ubicada y otra descartada, el resultado queda y el punto dice la descartada."""
    done = interpret(documents, reply("no_cumple", citas=[(1, VALIDITY), (2, "Texto que no está.")]))
    assert (done.outcome_model, done.outcome) == ("no_cumple", "no_cumple")
    assert len(done.citations) == 1 and [d["motivo"] for d in done.discarded] == [answer.D_NOT_FOUND]


def test_the_result_is_decided_by_the_field_and_not_by_the_words_of_the_text(documents):
    """ADR-0095: un fundamento que dice «cumple» no cambia un `resultado` «no_determinado», ni al revés."""
    done = interpret(documents, reply("no_determinado", "Cumple claramente con todo lo pedido."))
    assert done.outcome == "no_determinado"
    done = interpret(documents, reply("cumple", "No cumple, no está, no aparece.", citas=[(2, PAPER)]))
    assert done.outcome == "cumple"


@pytest.mark.parametrize("text,problem", [
    ("esto no es json", answer.P_NOT_JSON),
    ("", answer.P_NOT_JSON),
    ("[]", answer.P_SCHEMA),
    (json.dumps({"resultado": "cumple", "fundamento": "x", "citas": []}), answer.P_SCHEMA),
    (json.dumps({"resultado": "cumple", "fundamento": "x", "citas": [], "falta": "", "otro": 1}),
     answer.P_SCHEMA),
    (json.dumps({"resultado": "quizás", "fundamento": "x", "citas": [], "falta": ""}), answer.P_SCHEMA),
    (json.dumps({"resultado": "cumple", "fundamento": 3, "citas": [], "falta": ""}), answer.P_SCHEMA),
    (json.dumps({"resultado": "cumple", "fundamento": "x", "citas": "no", "falta": ""}),
     answer.P_SCHEMA),
    (json.dumps({"resultado": "cumple", "fundamento": "x", "falta": "",
                 "citas": [{"documento": "1", "texto": PAPER}]}), answer.P_SCHEMA),
    (json.dumps({"resultado": "cumple", "fundamento": "x", "falta": "",
                 "citas": [{"documento": True, "texto": PAPER}]}), answer.P_SCHEMA),
    (json.dumps({"resultado": "cumple", "fundamento": "x", "falta": "",
                 "citas": [{"documento": 1, "texto": PAPER, "pagina": 2}]}), answer.P_SCHEMA),
])
def test_an_answer_out_of_schema_is_without_answer(documents, text, problem):
    """REQ-218: lo que no es el objeto cerrado pedido deja la propuesta `sin_respuesta`, sin resultado ni
    citas."""
    done = interpret(documents, text)
    assert done.status == sp.ProposalStatus.SIN_RESPUESTA and done.problem == problem
    assert done.outcome == done.outcome_model == "" and done.citations == []


@pytest.mark.parametrize("stop", ["max_tokens", "refusal", "model_context_window_exceeded"])
def test_a_cut_answer_is_without_answer_even_if_it_looks_complete(documents, stop):
    """REQ-218: una respuesta cortada por el largo (o rechazada) no se usa, aunque el texto sea un JSON
    entero."""
    done = interpret(documents, reply("cumple", citas=[(2, PAPER)]), stop)
    assert done.status == sp.ProposalStatus.SIN_RESPUESTA and done.problem == answer.P_CUT


@pytest.mark.parametrize("stop", [None, "end_turn", "stop_sequence"])
def test_a_finished_answer_is_used(documents, stop):
    """REQ-218: el mensaje terminado (sin motivo registrado, `end_turn` o `stop_sequence`) sí se usa."""
    assert interpret(documents, reply("no_aplica"), stop).status == sp.ProposalStatus.PROPUESTA


def test_a_discarded_quote_keeps_only_the_start_of_what_the_model_wrote(documents):
    """P6: la cita descartada guarda el comienzo de lo que escribió el modelo (hasta 300 caracteres)."""
    done = interpret(documents, reply("no_determinado", citas=[(1, "x" * 1000)]))
    assert len(done.discarded[0]["texto"]) == answer.QUOTE_KEEP_CHARS


def test_a_file_that_could_not_be_sent_is_never_a_source_of_quotes(case):
    """REQ-217, REQ-218: un archivo de la lista que no se pudo mandar (cambió) no tiene texto cargado: una
    cita a su número se descarta, también si el texto existe."""
    from tests.second_pass.test_request import plan_entry

    d = case.documents
    entry = plan_entry(case.offer, [d["economica.pdf"], d["tecnica.pdf"]], case.requirements)
    entry["salen"][1]["sha256_archivo"] = "f" * 64
    refused = pack_of(authorize(case, [entry]), case).documents
    assert refused[2].text is None and refused[2].refused == request.R_CHANGED
    done = interpret(refused, reply("cumple", citas=[(2, PAPER), (1, VALIDITY)]))
    assert [d_["motivo"] for d_ in done.discarded] == [answer.D_NO_DOCUMENT]
    assert len(done.citations) == 1
