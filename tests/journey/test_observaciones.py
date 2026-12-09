"""Las observaciones (feature 024, REQ-186): lo que la pantalla llamaba «descarte» de una oferta o
de un renglón se llama «observación» en todo lo que ve quien usa el sistema; los nombres internos,
las direcciones y los otros usos de la palabra no cambian. Material inventado (P4)."""

import html as htmllib
import re
from decimal import Decimal

import pytest
from django.urls import reverse

from evaluon.assessment import models as am
from evaluon.journey.sections import sections_for
from evaluon.journey.stages import matriz_evaluacion
from tests.assessment.test_matrix import (  # noqa: F401  (fixtures y ayudas)
    add_run,
    open_matrix,
    requirement,
    three,
)
from tests.assessment.test_ordering import portal, quote_data  # noqa: F401  (fixtures y ayudas)
from tests.journey.temas.test_s4_descartes import block, post
from tests.journey.temas.test_s4_propuesta import log_in, notice, page

pytestmark = pytest.mark.django_db


@pytest.fixture
def observed(three, portal, procedure, operator_user):  # noqa: F811
    """A con una observación sobre el renglón 1, B sobre la oferta entera y C sobre el renglón 2:
    las tres sin decidir."""
    a, b, c = three
    open_matrix()
    declaration = requirement(procedure, "declaración jurada")
    add_run(operator_user, procedure, a, {declaration: "cumple",
                                          requirement(procedure, item=1): "no_cumple",
                                          requirement(procedure, item=2): "cumple"})
    add_run(operator_user, procedure, b, {declaration: "no_cumple"})
    add_run(operator_user, procedure, c, {requirement(procedure, item=2): "no_cumple",
                                          requirement(procedure, item=1): "cumple"})
    for offer, total in ((a, "900"), (b, "100"), (c, "500")):
        quote_data(portal, procedure, offer, total=Decimal(total),
                   prices={1: (Decimal("5"), 1), 2: (Decimal("5"), 1)})
    return three


def visible(html):
    """El texto que se lee: sin etiquetas, estilos ni programas."""
    html = re.sub(r"<(script|style)\b.*?</\1>", " ", html, flags=re.S)
    return htmllib.unescape(re.sub(r"<[^>]+>", " ", html))


def concept_blocks(html):
    """Resultado y orden económico, y el bloque de observaciones (hasta el del informe: las preguntas
    ya no son un bloque, feature 025, T-378)."""
    return html.split('id="s4-resultado"', 1)[1].split('id="s4-informe"', 1)[0]


def test_the_block_says_observaciones_and_the_undecided_ones(
        client, observed, procedure, operator_user):
    """REQ-186: el bloque, su cuenta, su columna, el estado y el orden económico hablan de
    observaciones; sin la palabra «descarte» en lo que se lee, con los textos de la tabla."""
    log_in(client, operator_user)
    html = page(client, procedure)
    text = visible(concept_blocks(html))
    assert "descart" not in text.lower()
    bloque = visible(block(html, "s4-descartes", "s4-informe"))
    assert "Observaciones" in bloque and "3 por decidir · 0 decididas" in bloque
    assert "Observación" in bloque and "Propuesta, sin decidir" in bloque
    assert "Observación propuesta, sin decidir" in text
    assert "Observación propuesta del renglón 1, sin decidir" in text
    assert ("Orden económico total (una oferta con la observación confirmada no se ordena)"
            in text)
    assert 'id="s4-descartes"' in html  # el ancla no cambia


def test_confirmed_and_rejected_observations_are_shown_with_the_new_words(
        client, observed, procedure, evaluator_user):
    """REQ-186: confirmada y rechazada, de la oferta entera y de un renglón, en el bloque y en el
    orden económico; la decisión sigue yendo por la misma dirección y su aviso dice «observación»."""
    a, b, c = observed
    assert reverse("expedientes:s4_decidir_descarte", args=[procedure.pk]).endswith(
        "/evaluacion/descarte/decidir/")
    log_in(client, evaluator_user)
    ok, aviso = notice(client, post(client, procedure, b, note="Falta la DJ."))
    assert ok and f"Se confirmó la observación de la oferta {b.number}" in aviso
    ok, aviso = notice(client, post(client, procedure, c, line="2", action="rechazar"))
    assert ok and "Se rechazó la observación" in aviso and "renglón 2" in aviso
    assert am.DiscardDecision.objects.count() == 2
    html = page(client, procedure)
    text = visible(concept_blocks(html))
    assert "descart" not in text.lower()
    assert "1 por decidir · 2 decididas" in text
    assert "Observación confirmada. Confirmada por" in text
    assert f"Rechazada por {evaluator_user.username} el " in text
    assert "Observación rechazada por la Comisión" not in text  # la de C es de un renglón
    assert "Observación propuesta del renglón 1, sin decidir" in text
    assert text.count("(con observación confirmada)") == 2  # la oferta B, en sus dos renglones
    post(client, procedure, c, line="2", action="confirmar")  # cambia de idea: ahora confirma
    text = visible(concept_blocks(page(client, procedure)))
    assert "Renglón 2 con observación confirmada" in text
    assert text.count("(con observación confirmada)") == 3  # y el renglón 2 de la oferta C
    assert "descart" not in text.lower()


def test_a_rejected_whole_observation_has_its_own_words(
        client, observed, procedure, evaluator_user):
    """REQ-186: la observación de la oferta entera rechazada dice «Observación rechazada por la
    Comisión»."""
    b = observed[1]
    log_in(client, evaluator_user)
    post(client, procedure, b, action="rechazar")
    text = visible(concept_blocks(page(client, procedure)))
    assert "Observación rechazada por la Comisión" in text and "descart" not in text.lower()


def test_pending_items_and_stage_say_observaciones(
        client, observed, procedure, operator_user):
    """REQ-186: los pendientes, la etapa, el mosaico y el mapa del proceso hablan de observaciones."""
    stage = matriz_evaluacion.compute(operator_user, procedure)
    assert "3 observaciones por decidir" in stage.detail and "descart" not in stage.detail.lower()
    section = sections_for(operator_user, procedure).get("evaluacion")
    items = [i for i in section.pending_items if "Observación propuesta" in i.text]
    assert len(items) == 3 and all(i.action == "Resolver" for i in items)
    assert all("descart" not in i.text.lower() and "descart" not in i.noun.lower()
               for i in section.pending_items)
    assert items[0].text.startswith("Observación propuesta por decidir: oferta")
    log_in(client, operator_user)
    html = page(client, procedure)
    # T-442: sin mosaicos, el bloque de observaciones (su detalle) dice lo mismo.
    tile = html.split('id="d-s4-descartes"', 1)[1].split('<details class="rv-detalle"', 1)[0]
    assert "Observaciones" in visible(tile) and "descart" not in visible(tile).lower()
    assert "descart" not in visible(html).lower()


def test_without_evaluation_the_empty_block_says_observaciones(
        client, procedure, matrix, offer, operator_user):
    """REQ-186: sin evaluación y sin observaciones, los avisos vacíos usan la palabra nueva."""
    log_in(client, operator_user)
    text = visible(page(client, procedure))
    assert "no hay observaciones que señalar" in text
    assert "descart" not in text.lower()


def test_other_uses_of_the_word_do_not_change():
    """REQ-186: descartar una subida o una lectura, y las filas descartadas por el sistema, siguen
    diciendo «descart…»."""
    from pathlib import Path
    root = Path(__file__).resolve().parents[2] / "evaluon"
    s5 = (root / "journey" / "temas" / "s5_normas.py").read_text(encoding="utf-8")
    assert "Se descartó la subida" in s5
    s1 = (root / "journey" / "temas" / "s1_pliego.py").read_text(encoding="utf-8")
    assert "Se descartó la lectura" in s1
    s3 = (root / "journey" / "temas" / "s3_ofertas.py").read_text(encoding="utf-8")
    assert "Se descartó la propuesta" in s3
    s2 = (root / "journey" / "temas" / "s2_matriz.py").read_text(encoding="utf-8")
    assert '"Descartada"' in s2
