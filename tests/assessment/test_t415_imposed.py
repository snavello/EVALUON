"""T-415, ajustes A1 y A2 de las partes impuestas (REQ-214; ADR-0094; spec 028). Textos inventados (P4); sin
modelo (la revisión dirigida se arma a mano, como en `test_t414_impuestas.py`).

A1. El comentario del modelo que es la negación de la parte misma («No hay texto que declare que los precios son
    fijos e inamovibles») vale como dato de una parte impuesta; `_pure_negative` no se afloja.
A2. El nombre entrecomillado de un apartado del Portal puede traer su porcentaje en forma cerrada.
"""

from types import SimpleNamespace

import pytest

from evaluon.assessment import criteria, imposed
from tests.assessment.test_t414_impuestas import CTX, done, pair_of, record, verdict_for

FIXED_FULL = "Tanto los precios unitarios como los totales serán fijos e inamovibles"
FACULTY_65 = ("podrá cotizar dentro del apartado “oferta alternativa del SESENTA Y CINCO POR CIENTO (65%)” del "
              "Portal de Compras diferentes precios considerando los diferentes porcentajes de adjudicación "
              "posibles")

# --- A1: el dato que niega la parte misma ----------------------------------------------------------------


@pytest.mark.parametrize("part, datum", [
    (FIXED_FULL, "No hay texto en la oferta que declare explícitamente que los precios son fijos e inamovibles"),
    (FIXED_FULL, "No consta declaración explícita en la oferta"),
    (FIXED_FULL, "No consta declaración explícita en la oferta."),
    (FACULTY_65, "No consta en los documentos la presentación de precios en el apartado de oferta alternativa "
                 "del 65%."),
    ("Los precios unitarios serán fijos e inamovibles", "No se encontró mención expresa de que los precios sean "
                                                          "fijos"),
    ("Los precios unitarios serán fijos e inamovibles", "No se menciona que los precios sean fijos"),
])
def test_a1_the_negation_of_the_part_itself_is_a_valid_datum(part, datum):
    """REQ-214 (A1): el dato del modelo que empieza con una negación cerrada y solo trae palabras del vocabulario
    cerrado, de la propia parte o de «decir» deja la parte como candidata."""
    pair = pair_of([done(), record(part, dato=datum)])
    assert imposed.candidate(pair, CTX) == [(part, imposed.form_of(part))]
    assert imposed.form_of(part)


def test_a1_the_point_is_met_with_that_datum_and_a_clean_review():
    """REQ-214 (A1): con el dato de la parte negada, la revisión dirigida sin hallazgos y todo lo demás de la regla,
    el punto sale «Cumple» con la regla de las partes impuestas."""
    pair = pair_of([done(), record(FIXED_FULL, dato="No consta declaración explícita en la oferta", model="no_determinado")])
    verdict_for(pair)
    result = imposed.rule(pair, CTX)
    assert result is not None and result.outcome == "cumple" and result.facts["regla"] == imposed.RULE


@pytest.mark.parametrize("datum", [
    # una palabra de más (de contenido, que no es de la parte)
    "No consta que los precios se ajusten por inflación",
    "No hay texto que declare que los precios son variables",
    "No consta en la oferta la visita al edificio",
    # una negación o una reserva dentro del dato, aunque la parte las traiga
    "No hay texto que declare que los precios no son fijos",
    "No consta en la oferta salvo los precios fijos",
    # puntuación que hoy se rechaza
    "No consta declaración explícita en la oferta, pero los precios se ajustan",
    "No consta declaración explícita (ver anexo)",
    "No consta declaración explícita; los precios son fijos",
    # no empieza con un comienzo de negación de la lista
    "La oferta declara que los precios son fijos e inamovibles",
    "Se declara explícitamente que los precios son fijos",
    # dice algo de la oferta
    "No hay texto en la oferta que establezca que los precios son fijos",
    "No hay texto en la oferta que limite los precios fijos",
    # vacío de contenido
    "No",
    # dice que la oferta no TIENE lo que la parte impone (la contradice) y no que no lo dice
    "No hay precios fijos e inamovibles en la oferta",
    "No se encontraron los precios unitarios fijos",
])
def test_a1_negative_cases_do_not_rule(datum):
    """REQ-214 (A1, P3): una palabra de más, una negación o reserva interior, otra puntuación, un comienzo que no es
    de negación o algo que dice la oferta dejan el punto como estaba."""
    pair = pair_of([done(), record(FIXED_FULL, dato=datum)])
    assert imposed.candidate(pair, CTX) is None, datum


def test_a1_a_datum_that_is_in_the_documents_of_the_offer_is_not_a_comment_of_the_model():
    """REQ-214 (A1, P3): si el texto del dato está en los documentos de la oferta, es de la oferta y no un
    comentario del modelo: no rige."""
    datum = "No consta declaración explícita en la oferta"
    ctx = SimpleNamespace(offer=0, offer_text=SimpleNamespace(documents=[
        SimpleNamespace(document=SimpleNamespace(title="oferta.pdf"),
                        pages=[{"text": f"Cláusula 4. {datum}."}])]))
    pair = pair_of([done(), record(FIXED_FULL, dato=datum)])
    assert imposed.candidate(pair, ctx) is None


def test_a1_a_part_with_a_citation_or_an_unlocated_citation_does_not_rule_whatever_its_datum():
    """REQ-214 (A1, P3): solo vale para una parte sin cita y sin cita no ubicada."""
    datum = "No consta declaración explícita en la oferta"
    cited = record(FIXED_FULL, dato=datum, cita={"tipo": "oferta", "texto": "x"})
    unlocated = record(FIXED_FULL, dato=datum, cita_no_ubicada=True)
    assert imposed.candidate(pair_of([done(), cited]), CTX) is None
    assert imposed.candidate(pair_of([done(), unlocated]), CTX) is None


def test_a1_a_part_that_does_not_pass_the_gate_is_not_helped_by_its_datum():
    """REQ-214 (A1): el ajuste es solo para una parte que ya pasó `form_of`: un pedido (con el veto) no entra por su
    dato."""
    asked = "El oferente deberá presentar una nota de aceptación"
    assert imposed.form_of(asked) == ""
    pair = pair_of([done(), record(asked, dato="No consta declaración explícita en la oferta")])
    assert imposed.candidate(pair, CTX) is None


def test_a1_the_pure_negative_is_not_loosened_for_its_other_uses():
    """REQ-214 (A1): `says_no_content` (ausencia, condición) sigue pidiendo la negación pura: el dato del ejemplo no
    lo es; el vocabulario nuevo no se filtró."""
    datum = "No hay texto en la oferta que declare explícitamente que los precios son fijos e inamovibles"
    item = record(FIXED_FULL, dato=datum)
    assert criteria.says_no_content(item, CTX) is False
    assert criteria.says_part_absent(item, FIXED_FULL, CTX) is True
    assert criteria.only_says_nothing(item, CTX) is False


def test_a1_a_review_that_finds_a_contradiction_stops_the_point_even_with_that_datum():
    """REQ-214 (A1): la revisión dirigida sigue pudiendo frenar: con un texto que contradice, no hay «Cumple»."""
    pair = pair_of([done(), record(FIXED_FULL, dato="No consta declaración explícita en la oferta")])
    verdict_for(pair, contradicts="si", quotes=1)
    assert imposed.rule(pair, CTX) is None


def test_a1_an_incomplete_reading_stops_the_point_even_with_that_datum():
    """REQ-214 (A1): sin lectura completa no hay candidato."""
    pair = pair_of([done(), record(FIXED_FULL, dato="No consta declaración explícita en la oferta")],
                   unread=True)
    assert imposed.candidate(pair, CTX) is None


# --- A2: el nombre entrecomillado con su porcentaje ----------------------------------------------------------


def test_a2_the_quoted_name_with_its_percentage_is_a_closed_form():
    """REQ-214 (A2): «oferta alternativa del SESENTA Y CINCO POR CIENTO (65%)» entre comillas es de la forma
    cerrada «facultad»."""
    assert imposed.form_of(FACULTY_65) == "facultad"


@pytest.mark.parametrize("name", [
    "oferta alternativa del DIEZ POR CIENTO (10%)",
    "oferta alternativa al CINCUENTA POR CIENTO (50%)",
    "oferta alternativa del CIEN POR CIENTO (100%)",
    "oferta alternativa del TREINTA Y CINCO POR CIENTO (35%)",
    "oferta alternativa del VEINTICINCO POR CIENTO (25%)",
])
def test_a2_other_closed_percentages_pass(name):
    """REQ-214 (A2): los números en letras de la lista, con «y», «del» o «al» y el mismo número entre paréntesis."""
    text = f"podrá cotizar dentro del apartado “{name}” del Portal de Compras diferentes precios"
    assert imposed.form_of(text) == "facultad", name


@pytest.mark.parametrize("text", [
    # el número de los paréntesis no es el de las letras
    "podrá cotizar dentro del apartado “oferta alternativa del SESENTA Y CINCO POR CIENTO (60%)” del Portal "
    "diferentes precios",
    # un número en letras fuera de la lista
    "podrá cotizar dentro del apartado “oferta alternativa del TRESCIENTOS POR CIENTO (300%)” del Portal "
    "diferentes precios",
    # una cifra fuera de las comillas
    "podrá cotizar dentro del apartado “oferta alternativa” del Portal diferentes precios al 65%",
    "podrá cotizar dentro del apartado “oferta alternativa” del Portal diferentes precios considerando el "
    "sesenta y cinco por ciento",
    # coma dentro del nombre
    "podrá cotizar dentro del apartado “oferta alternativa, del SESENTA Y CINCO POR CIENTO (65%)” del Portal "
    "diferentes precios",
    # una palabra de más dentro del nombre
    "podrá cotizar dentro del apartado “oferta alternativa premium del SESENTA Y CINCO POR CIENTO (65%)” del "
    "Portal diferentes precios",
    # solo los dígitos, sin las letras
    "podrá cotizar dentro del apartado “oferta alternativa (65%)” del Portal diferentes precios",
    # las letras sin los dígitos
    "podrá cotizar dentro del apartado “oferta alternativa del SESENTA Y CINCO POR CIENTO” del Portal "
    "diferentes precios",
    # «por ciento» sin número
    "podrá cotizar dentro del apartado “oferta alternativa del POR CIENTO (65%)” del Portal diferentes precios",
    # la decena mal formada
    "podrá cotizar dentro del apartado “oferta alternativa del VEINTE Y CINCO POR CIENTO (25%)” del Portal "
    "diferentes precios",
    # dos porcentajes
    "podrá cotizar dentro del apartado “oferta alternativa del DIEZ POR CIENTO (10%) del DIEZ POR CIENTO "
    "(10%)” del Portal diferentes precios",
    # otra cosa dentro del nombre, después del porcentaje
    "podrá cotizar dentro del apartado “oferta alternativa del DIEZ POR CIENTO (10%) más IVA” del Portal "
    "diferentes precios",
])
def test_a2_a_figure_or_a_foreign_word_in_the_quote_is_not_a_closed_form(text):
    """REQ-214 (A2, P3): un porcentaje que no es el mismo, un número fuera de la lista, una cifra fuera de las
    comillas, una coma o una palabra de más: no rige."""
    assert imposed.form_of(text) == "", text


def test_a2_the_example_datum_of_the_measure_passes_with_a1():
    """REQ-214 (A2 con A1): el dato del modelo para esa parte («No consta … oferta alternativa del 65%.») pasa,
    porque el «65%» es de la propia parte."""
    datum = "No consta en los documentos la presentación de precios en el apartado de oferta alternativa del 65%."
    pair = pair_of([done(), record(FACULTY_65, dato=datum)])
    assert imposed.candidate(pair, CTX) == [(FACULTY_65, "facultad")]
    other = pair_of([done(), record(FACULTY_65, dato=datum.replace("65%", "70%"))])
    assert imposed.candidate(other, CTX) is None
