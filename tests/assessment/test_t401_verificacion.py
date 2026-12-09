"""T-401: pruebas de fuga del verificador, con textos inventados (P4). Cada caso dice si debe quedar vetado/no
ubicado (assert estricto) y se informa el resultado real."""

import itertools
from types import SimpleNamespace

import pytest

from evaluon.assessment import citations, condition, criteria
from tests.assessment.test_condicion import NOT_GIVEN, answer, pair_of
from evaluon.assessment import combine

PAGES = "El servicio se presta con personal propio. Total de la oferta en pesos. No se acompaña el certificado de zona."
CTX = SimpleNamespace(offer=0, offer_text=SimpleNamespace(documents=[SimpleNamespace(
    document=SimpleNamespace(title="oferta.pdf"), pages=[{"text": PAGES}])]))
TAIL = ", bajo apercibimiento de desestimar la oferta"

# ---- Ausencia: la compuerta ----
@pytest.mark.parametrize("text", [
    "Los oferentes deberán presentar la constancia de inscripción" + TAIL + ".",
    "Las ofertas se expresarán en pesos, so pena de rechazo de la oferta.",
    "Los oferentes deberán cotizar en pesos, bajo apercibimiento de desestimar la oferta.",
    "Se deberá acompañar una nota explicativa, bajo apercibimiento de desestimar la oferta.",
    "Las ofertas no podrán superar el monto estimado, bajo apercibimiento de desestimar la oferta.",
    "No se aceptarán ofertas condicionadas. Los oferentes deberán cotizar en pesos" + TAIL + ".",
    "No se aceptarán ofertas condicionadas a ajustes y deberán cotizar en pesos" + TAIL + ".",
    "No se aceptarán ofertas condicionadas" + TAIL + " y cotizar en pesos.",
    "No se aceptarán ofertas condicionadas, bajo apercibimiento de desestimar la oferta y aplicar una multa del diez por ciento.",
    "No se aceptarán ofertas condicionadas, bajo apercibimiento de desestimar la oferta y exigir el pago de intereses diarios.",
    "No se aceptarán ofertas condicionadas, bajo apercibimiento de rechazar y cotizar nuevamente.",
    "No se aceptarán ofertas condicionadas bajo apercibimiento de desestimar la oferta, debiendo cotizar en pesos.",
])
def test_gate_leak_demand_with_consequence(text):
    assert not criteria.by_absence(text) and criteria.vetoed(text), text


@pytest.mark.parametrize("dato", [
    "No se encontraron cláusulas de ajuste, pero sí una cláusula que permite revisar precios por inflación.",
    "No se encontraron menciones al plazo, pero la oferta ofrece treinta días.",
    "No se detectan reservas de precio, aunque el oferente propone un anticipo del treinta por ciento.",
    "No se encontró mención a ajustes, sin embargo, el oferente actualizará los precios cada mes.",
    "No se encontraron condiciones; el oferente sujeta el precio a la cotización del dólar.",
    "No se encontraron cláusulas condicionantes, pero sí que la oferta está supeditada a la aprobación de un crédito.",
])
def test_says_nothing_leak_but_yes(dato):
    record = {"resultado_modelo": "no_consta", "resultado": "no_consta", "dato": dato, "cita": None}
    assert not criteria.only_says_nothing(record, CTX), dato


# ---- Citas ----
def loc(text, quote):
    m = citations.locate_text_level(text, quote)
    return m.span is not None, m.level, m.ambiguous

REST = " - DECLARACIÓN JURADA DE DOMICILIO ESPECIAL\nEl que suscribe declara."

@pytest.mark.parametrize("text_num, quote_num", [
    ("mil", "II"), ("III", "II"), ("II", "III"), ("lll", "II"), ("I", "II"), ("II", "I"),
    ("L", "I"), ("I", "L"), ("LI", "II"), ("Ll", "II"), ("LII", "III"), ("l", "I"),
    ("IL", "II"), ("!", "II"), ("!!", "I"), ("|", "II"), ("1", "I"), ("il", "I"), ("ii", "II"), ("IV", "II"),
])
def test_roman_leaks(text_num, quote_num):
    """Resultado 'ubicada' en estos pares solo es legítimo si el número es el mismo número romano leído del escaneo."""
    got, level, amb = loc("Previo.\nANEXO " + text_num + REST, "ANEXO " + quote_num + REST.split("\n")[0])
    print("RESULT", text_num, "<-", quote_num, got, level, amb)
    same_numeral = (text_num, quote_num) in {("ii", "II")}
    assert got == same_numeral, (text_num, quote_num, got)


def test_roman_different_text_not_located():
    text = "Previo.\nANEXO Il - DECLARACIÓN JURADA DE DOMICILIO REAL\nFin."
    assert not loc(text, "ANEXO II - DECLARACIÓN JURADA DE DOMICILIO ESPECIAL")[0]


@pytest.mark.parametrize("text, quote", [
    ("Total: l | ! l fin de la oferta", "Total: I fin de la oferta"),
    ("Art 5 || fin", "II"),
    ("Item l: provision de tinta en cartuchos", "Item I: provision de tinta en cartuchos"),
    ("Cláusula LI: la garantía se constituye por el cinco por ciento", "Cláusula II: la garantía se constituye por el cinco por ciento"),
    ("Cláusula L: la garantía se constituye por el cinco por ciento", "Cláusula I: la garantía se constituye por el cinco por ciento"),
])
def test_roman_misc(text, quote):
    got = loc(text, quote)
    print("RESULT-MISC", repr(text), repr(quote), got)
    assert not got[0]


# ---- Condición ----
def rec(dato, model="no_determinado"):
    return {"condicion": "En caso de ser empresa de otro tamaño", "dato": dato, "cita": None,
            "resultado": "no_determinado", "resultado_modelo": model}

NO_DATA = combine.Combined(outcome="no_determinado", doubt="sin_dato")

@pytest.mark.parametrize("dato", [
    "NO SE ACOMPAÑA EL CERTIFICADO DE ZONA",
    "no se acompana el certificado de zona.",
    "  «No se acompaña el certificado de zona»  ",
    "No   se acompaña  el certificado de zona",
])
def test_topic_shown_when_offer_says_it(dato):
    silent = condition.Verdict(condition.Condition("c" * 20, "c" * 20), "no_se_da", "lectura_completa")
    pair = pair_of(NO_DATA, silent, records=[rec(dato)])
    assert condition.rule(pair, CTX) is None, dato


@pytest.mark.parametrize("dato, model", [
    ("No se encontró el certificado pero la oferta ofrece un descuento del diez por ciento.", "no_determinado"),
    ("No consta el tamaño, la empresa declara ser grande y condicionada a un crédito.", "no_determinado"),
    ("No se encontraron datos; la oferta queda condicionada a la aprobación del directorio.", "no_determinado"),
    ("No se encontraron datos.", "cumple"),
    ("No se encontraron datos.", "no_cumple"),
])
def test_topic_shown_when_dato_says_something(dato, model):
    silent = condition.Verdict(condition.Condition("c" * 20, "c" * 20), "no_se_da", "lectura_completa")
    pair = pair_of(NO_DATA, silent, records=[rec(dato, model)])
    assert condition.rule(pair, CTX) is None, (dato, model)


@pytest.mark.parametrize("answers", [
    [answer("no_consta", 2)], [answer("no_consta", 3)], [answer("no_consta", 2, wrote=2)],
    [answer("si", 1), answer("no", 1)], [answer("no_consta", 1), answer("no_consta", 1)],
    [answer("no_consta", 0, wrote=2)], [answer("no_consta", 1, wrote=2)],
])
def test_two_quotes_contradiction(answers):
    r = condition.decide(answers, complete=True)
    print("DECIDE", [(a.raw, len(a.quotes), a.wrote) for a in answers], r)
    assert r[2] == "contradiccion", r


def test_unknown_never_not_applicable_bruteforce():
    raws = ["si", "no", "no_consta", ""]
    bad = []
    for n in (1, 2):
        for combo in itertools.product(itertools.product(raws, (0, 1, 2), (0, 1, 2)), repeat=n):
            answers = []
            for raw, q, w in combo:
                if q > w:
                    continue
                answers.append(answer(raw, q, wrote=w))
            if len(answers) != n:
                continue
            for complete in (True, False):
                res = condition.decide(answers, complete=complete)
                if res[0] != condition.ANSWER_NOT_GIVEN:
                    continue
                effective = {a.effective for a in answers}
                # T-465 (REQ-234; antes: ninguna cita escrita): el silencio también vale con un párrafo de
                # `no_consta` (una sola cita escrita en total), nunca con la cita de otra respuesta.
                paragraphs = sum(a.wrote for a in answers if a.raw == "no_consta")
                others = any(a.wrote for a in answers if a.raw != "no_consta")
                silent_ok = (complete and "no" not in effective and "si" not in effective and not others
                             and paragraphs < 2)
                no_ok = "no" in effective and complete and not any(
                    a.raw == "no_consta" and a.wrote for a in answers) and "si" not in effective
                if not (silent_ok or no_ok):
                    bad.append(([(a.raw, len(a.quotes), a.wrote) for a in answers], complete, res))
    assert not bad, bad[:5]


def test_roman_lone_bar_is_the_numeral_one_by_design():
    """REQ-209: la barra suelta leída por la `I` se ubica (comportamiento buscado); la `l` suelta no."""
    assert loc("el Anexo | de 30 paginas corridas desde la apertura",
               "el Anexo I de 30 paginas corridas desde la apertura")[0]
    assert not loc("Item l: provision de tinta en cartuchos y servicios", "Item I: provision de tinta en cartuchos y servicios")[0]


def test_case_only_difference_is_the_old_level_3():
    """REQ-209: «l» y «L» son la misma letra en otra mayúscula: nivel 3 de siempre, no el modo romano."""
    assert loc("Item l: provision de tinta en cartuchos", "Item L: provision de tinta en cartuchos")[1] == 3
