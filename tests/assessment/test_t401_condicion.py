"""T-401 (REQ-205): hallazgos de la primera medición sobre la condición, con textos inventados (P4).

H4a. El «dato» que el modelo escribe en una condición de su lectura para decir que no encontró nada («No
     consta …», «No se acompaña …») no es un tema mostrado: no frena el «No aplica» de la doble llave.
H4b. Un «no consta» con UNA sola cita no es «textos que se contradicen» (la instrucción pide citar los dos
     textos de una contradicción): el punto sigue sin determinar, con su causa verdadera.
"""

from types import SimpleNamespace

import pytest

from evaluon.assessment import combine, condition, not_applicable, rules
from tests.assessment.test_condicion import NOT_GIVEN, answer, pair_of

CTX = SimpleNamespace(offer=0, offer_text=SimpleNamespace(documents=[SimpleNamespace(
    document=SimpleNamespace(title="oferta.pdf"),
    pages=[{"text": "El servicio se presta con personal propio. Total de la oferta en pesos. No consta ninguna reserva."}])]))
NO_DATA = combine.Combined(outcome="no_determinado", doubt="sin_dato")
SILENT = condition.verdict_of  # noqa: F841 - solo para dejar claro de dónde sale el veredicto


def silent_record(dato, model="no_determinado"):
    return {"condicion": "En caso de ser una empresa de otro tamaño", "dato": dato, "cita": None,
            "resultado": "no_determinado", "resultado_modelo": model}


@pytest.mark.parametrize("dato", [
    "No consta en la oferta ni en el Portal que el oferente sea mipyme.",
    "No se acompaña certificado de inscripción en la oferta.",
    "No se encontraron datos sobre el tamaño de la empresa.",
])
def test_a_datum_that_only_says_nothing_was_found_does_not_show_the_topic(dato):
    """REQ-205 (H4): con la condición que no se da por la lectura completa, los datos de la lectura propia
    que solo cuentan que no hay nada no cuentan como tema mostrado: sale «No aplica»."""
    silent = condition.Verdict(condition.Condition("c" * 20, "c" * 20), "no_se_da", "lectura_completa")
    pair = pair_of(NO_DATA, silent, records=[silent_record(""), silent_record(dato)])
    assert rules.apply(pair, CTX) == "condicion_no_se_da"
    assert not_applicable.is_not_applicable(pair.combined)


@pytest.mark.parametrize("dato", [
    "La oferta declara ser una empresa grande.",
    "Se acompaña el certificado de inscripción firmado.",
    "No cumple: la oferta limita el alcance.",
    "No consta ninguna reserva.",          # la oferta misma lo dice: no es un comentario del modelo
])
def test_a_datum_that_says_something_still_shows_the_topic(dato):
    """REQ-205 (P3): un dato que dice algo de la oferta sigue siendo tema mostrado: se evalúa normal."""
    silent = condition.Verdict(condition.Condition("c" * 20, "c" * 20), "no_se_da", "lectura_completa")
    pair = pair_of(NO_DATA, silent, records=[silent_record(dato)])
    assert condition.rule(pair, CTX) is None


def test_the_datum_is_not_ignored_when_the_pages_of_the_offer_are_not_at_hand():
    """REQ-205 (P3): sin las páginas a mano no se puede saber si lo dice la oferta: no cambia nada."""
    silent = condition.Verdict(condition.Condition("c" * 20, "c" * 20), "no_se_da", "lectura_completa")
    pair = pair_of(NO_DATA, silent, records=[silent_record("No consta nada sobre el tamaño.")])
    assert condition.rule(pair, SimpleNamespace(offer=0, offer_text=None)) is None


@pytest.mark.parametrize("answers, expected", [
    # una sola cita con «no consta»: no es una contradicción. Desde T-465 (REQ-234), con la oferta leída
    # completa y ningún «no» con cita ubicada, el campo cerrado manda: la condición no se da.
    ([answer("no_consta", 1)], ("no_se_da", "lectura_completa", "")),
    ([answer("no_consta", 1), answer("no_consta", 0)], ("no_se_da", "lectura_completa", "")),
    ([answer("no_consta", 0, wrote=1)], ("no_se_da", "lectura_completa", "")),
    # con un «no» con cita ubicada al lado, sigue sin determinar con su causa verdadera
    ([answer("no", 1), answer("no_consta", 1)], ("no_se_sabe", "", "cita_sin_respuesta")),
    ([answer("no", 1), answer("no_consta", 0, wrote=1)], ("no_se_sabe", "", "citas_sin_ubicar")),
    # dos citas, como pide la instrucción para una contradicción
    ([answer("no_consta", 2)], ("no_se_sabe", "", "contradiccion")),
])
def test_a_not_stated_with_one_quote_is_not_a_contradiction(answers, expected):
    """REQ-205 (H4) y REQ-234: solo un «no consta» con dos citas es «textos que se contradicen»; con una y
    la oferta leída completa la condición no se da; con un «no» con cita al lado queda sin determinar."""
    assert condition.decide(answers, complete=True) == expected


def test_the_new_cause_has_a_plain_explanation():
    """REQ-205: la causa nueva se dice en lenguaje llano en la explicación del punto."""
    assert "contradicen" not in condition.WHY["cita_sin_respuesta"]
    assert condition.WHY["cita_sin_respuesta"]
