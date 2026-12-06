"""T-401 (REQ-207): hallazgos de la primera medición sobre la ausencia, con textos inventados (P4).

H1a. La prohibición de condicionar la oferta con su consecuencia («bajo apercibimiento de …») y con
     varias condiciones unidas por «o» sigue siendo una forma de la lista cerrada: la consecuencia no es
     otro pedido.
H1b. Las frases con que el modelo cuenta que no encontró nada («no se encontraron …», «no se detectan
     condiciones adicionales …») son frases de ausencia; no frenan la regla.
"""

from types import SimpleNamespace

import pytest

from evaluon.assessment import criteria

CTX = SimpleNamespace(offer_text=SimpleNamespace(documents=[SimpleNamespace(
    pages=[{"text": "La oferta se presenta en pesos."}])]))
TAIL = ", bajo apercibimiento de desestimar por esa causal la oferta en cuestión."


@pytest.mark.parametrize("text", [
    "No se aceptarán ofertas condicionadas a variaciones del tipo de cambio o a cualquier otra "
    "circunstancia" + TAIL,
    "No se admitirán ofertas condicionadas" + TAIL,
    "1.2. Las ofertas no podrán estar condicionadas a futuros ajustes de la moneda, so pena de "
    "rechazo de la oferta.",
])
def test_the_prohibition_with_its_consequence_is_still_a_form_of_the_closed_list(text):
    """REQ-207 (H1): la consecuencia «bajo apercibimiento de desestimar …» y la alternativa «o a …» no
    sacan a la prohibición de condicionar de la lista cerrada."""
    assert criteria.by_absence(text) and not criteria.vetoed(text), text


@pytest.mark.parametrize("text", [
    # el apercibimiento no hace pasar un pedido de documento ni de otra cosa
    "No se aceptarán ofertas condicionadas a variaciones del tipo de cambio" + TAIL.replace(
        "desestimar por esa causal la oferta", "desestimar la oferta y ejecutar la garantía"),
    "No se aceptarán ofertas condicionadas y se deberá presentar una nota" + TAIL,
    "Las ofertas deberán incluir precios fijos" + TAIL,
    "No se aceptarán ofertas condicionadas a ajustes y deberán cotizar en pesos" + TAIL,
])
def test_the_consequence_does_not_let_another_demand_through(text):
    """REQ-207 (H1, P3): el apercibimiento solo se acepta detrás de una forma entera; otro pedido en la
    misma oración sigue siendo veto."""
    assert not criteria.by_absence(text) and criteria.vetoed(text), text


@pytest.mark.parametrize("dato", [
    "No se encontraron cláusulas condicionantes en los documentos de la oferta.",
    "No se detectan cláusulas de ajuste o condiciones adicionales en la oferta económica.",
    "No se detectó ninguna mención al tema en los documentos.",
    "No se encontró mención a variaciones cambiarias en los documentos ni en el Portal.",
])
def test_a_datum_that_only_says_nothing_was_found_does_not_stop_the_absence(dato):
    """REQ-207 (H1): el «dato» de una condición «no consta» que cuenta que no se encontró nada, en
    cualquiera de sus formas verbales, es una frase de ausencia."""
    record = {"resultado_modelo": "no_consta", "resultado": "no_consta", "dato": dato, "cita": None}
    assert criteria.only_says_nothing(record, CTX)


@pytest.mark.parametrize("dato", [
    "La oferta queda condicionada a la variación del tipo de cambio.",
    "No se encontró la garantía pero el oferente fija un plazo menor.",
    "No cumple: limita el plazo de la oferta.",
])
def test_a_datum_that_says_something_still_stops_the_absence(dato):
    """REQ-207 (P3): lo que dice algo de la oferta, aunque empiece con «no se encontró», sigue
    frenando la regla."""
    record = {"resultado_modelo": "no_consta", "resultado": "no_consta", "dato": dato, "cita": None}
    assert not criteria.only_says_nothing(record, CTX)


# --- De punta a punta con el doble del modelo ----------------------------------------------------

from tests.assessment.fakes import proposes, says  # noqa: E402
from tests.assessment.test_ausencia import (  # noqa: E402,F401 - `clean` y `waits` son fixtures
    clean, point, waits, with_requirement_text)
from tests.assessment.fakes import model  # noqa: E402,F401
from tests.assessment.test_evaluate import run_all  # noqa: E402

pytestmark = pytest.mark.django_db

WITH_TAIL = ("No se aceptarán ofertas condicionadas a variaciones del tipo de cambio o a cualquier otra "
             "circunstancia" + TAIL)


def test_a_prohibition_with_its_consequence_and_a_datum_of_nothing_found_is_met_by_absence(
        clean, operator_user, procedure, model):
    """REQ-207 (H1): el requisito entero con su «bajo apercibimiento…», con dos condiciones cuyo dato
    cuenta que no se encontró nada («no se encontraron …»), pasa la compuerta, el modelo lo propone, la
    revisión no halla nada y sale «Cumple» por ausencia."""
    number = with_requirement_text(procedure, operator_user, WITH_TAIL)

    def reading(call):
        if "variaciones del tipo de cambio" not in call.requirement:
            return None
        return says("no_consta", exigence="condicion", conditions=[
            ("No se aceptarán ofertas condicionadas a variaciones del tipo de cambio",
             "No se encontraron menciones a variaciones en los documentos ni en el Portal.", 0,
             "no_consta"),
            ("No se aceptarán ofertas condicionadas a cualquier otra circunstancia",
             "No se detectan condiciones adicionales en la oferta.", 0, "no_consta")])

    model.evaluates(reading)
    model.absences(lambda call: proposes("No se aceptarán ofertas condicionadas")
                   if "variaciones del tipo de cambio" in call.requirement else None)
    _, runs = run_all(operator_user, procedure, offers=[clean])
    result = point(runs, number)
    assert result.outcome == "cumple" and result.facts["regla"] == "cumple_por_ausencia"
