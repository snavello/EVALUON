"""El detalle de un punto decidido por una regla de presentación dice su causa real (feature 030, T-441;
REQ-199, REQ-200).

Puntos INVENTADOS con `facts.regla` de presentación física (sin marca del Portal y con circular), más
uno con una explicación guardada sin condiciones: el encabezado, «Qué falta», «Qué encontró en la
oferta» y «Qué hacer» dicen lo que pasa, no «la oferta no trae lo que pide»."""

import re

import pytest
from django.template.loader import render_to_string

from evaluon.assessment import presentation
from evaluon.assessment.models import Doubt, Outcome
from evaluon.journey import opinion
from evaluon.journey.opinion import QuestionView
from tests.journey.test_opinion_028 import caso, punto  # noqa: F401  (fixture y ayuda)
from tests.journey.test_opinion_fundada import visible

pytestmark = pytest.mark.django_db

MARK = ("falta saber si el Portal marca algún documento de esta oferta como «Requiere presentar en "
        "Mesa de Entrada»: el sistema no trae esa marca")
CIRCULAR = ("una circular alcanza a este punto y falta saber si la presentación física sigue "
            "haciendo falta")
NADA = "Ninguna constancia de presentación física entre los archivos leídos."


def armar(caso, regla, explanation="Inventado."):
    result = punto(caso, "constancia de inscripción", Outcome.NO_DETERMINADO, Doubt.SIN_DATO,
                   explanation=explanation, facts={"regla": regla} if regla else {})
    found = opinion.build([result])[result.pk]
    text = visible(render_to_string("journey/_opinion.html", {"o": found}))
    return found, re.sub(r"\s+([.,;])", r"\1", text)


@pytest.mark.parametrize("regla, frase, falta", [
    (presentation.RULE_MARK, MARK,
     "Saber si el Portal marca algún documento de esta oferta como «Requiere presentar en Mesa de "
     "Entrada» · el sistema no trae esa marca del Portal."),
    (presentation.RULE_CIRCULAR, CIRCULAR,
     "Saber si, con la circular, la presentación física sigue haciendo falta · lo decide la "
     "Comisión."),
])
def test_req199_req200_el_detalle_de_la_regla_de_presentacion_dice_su_causa(caso, regla, frase, falta):
    """REQ-199, REQ-200: frase del encabezado, «Qué falta» y «Qué encontró» propios de la regla."""
    found, text = armar(caso, regla)
    assert opinion.causal_phrase(found.result) == frase
    assert frase in text
    assert falta in text
    assert NADA in text
    for viejo in ("la oferta no trae lo que pide", "no consta en la oferta", opinion.NO_TEXT):
        assert viejo not in text, viejo
    assert found.nothing_found == NADA


def test_req200_otro_punto_sin_nada_conserva_el_texto_de_siempre(caso):
    """REQ-200: fuera de las reglas de presentación, `nothing_found` es el texto de antes."""
    found, _ = armar(caso, "")
    assert found.nothing_found == opinion.NO_TEXT


def test_req199_la_explicacion_guardada_sin_condiciones_es_la_linea_de_que_falta(caso):
    """REQ-199: sin condiciones y con explicación propia, «Qué falta» la dice, sin «no consta»."""
    motivo = "El oferente cita un anexo que no está entre los archivos cargados."
    found, text = armar(caso, "", explanation=motivo)
    linea = opinion.missing_lines(found)[0]
    assert "".join(t for t, _ in linea.segments) == motivo
    assert "no consta en la oferta" not in text


def test_req199_una_explicacion_fija_deja_el_texto_generico_como_ultimo_recurso(caso):
    """REQ-199: una frase fija del sistema no se repite como línea: queda el genérico."""
    found, _ = armar(caso, "", explanation=opinion.ALL_READ)
    linea = opinion.missing_lines(found)[0]
    assert linea.segments[-1][0] == opinion.NOT_ON_OFFER


def _con_pregunta(caso, titulo):
    result = punto(caso, "constancia de inscripción", Outcome.NO_DETERMINADO, Doubt.SIN_DATO,
                   explanation="Falta el dato.")
    view = opinion.build([result])[result.pk]
    view.questions = [QuestionView(anchor="p", title=titulo)]
    return view.summary.todo


def test_req200_que_hacer_dice_la_pregunta(caso):
    """REQ-200: «responda: {primera oración del título}» hasta el primer «?»."""
    assert _con_pregunta(caso, "¿Qué dato falta? Indíquelo en la ficha.") == "responda: ¿Qué dato falta?"
    assert _con_pregunta(caso, "Indique el dato. Después confirme.") == "responda: Indique el dato."


def test_req200_que_hacer_corta_la_pregunta_larga_y_sin_titulo_queda_la_frase_vieja(caso):
    """REQ-200: tope de 200 caracteres cortando en palabra con «…»; sin título, `TODO_ANSWER`."""
    largo = "¿" + "Qué dato falta en la oferta " * 12 + "?"
    todo = _con_pregunta(caso, largo)
    assert todo.startswith("responda: ¿Qué dato") and todo.endswith("…")
    assert len(todo) <= len("responda: ") + 201
    assert _con_pregunta(caso, "") == "responda la pregunta del punto."
