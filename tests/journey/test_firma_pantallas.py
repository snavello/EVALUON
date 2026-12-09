"""La firma que falta mirar, en las pantallas (feature 028, T-413; REQ-213; ADR-0093).

Un punto que el sistema propone «Cumple» porque el documento está, y al que solo le falta ver la firma
en el original (`facts.regla = cumple_firma_sin_comprobar`), se dice igual en todas las pantallas:

- en la ficha del punto, con la frase 3 de la página que aprobó el responsable (el documento está, la
  firma no se puede comprobar leyendo el texto), la cita con su archivo, su página y su enlace, y qué
  hacer;
- en «Confirmar en conjunto», que lo deja afuera y dice cuántos puntos quedan fuera porque hay que mirar
  la firma en el original;
- en la exportación, donde el punto dice «Cumple, falta mirar la firma».

Resultados y citas guardados directo, sin el modelo; todo el material es inventado (P4)."""

import pytest
from django.urls import reverse

from evaluon.assessment import models as am
from evaluon.assessment.models import Outcome
from evaluon.assessment.services import export as export_service
from evaluon.assessment.signature import RULE as SIGNATURE_RULE
from evaluon.journey import por_hacer
from tests.assessment.test_matrix import open_matrix, three  # noqa: F401  (fixture)
from tests.journey.test_opinion_028 import (  # noqa: F401  (fixture)
    _vistas,
    evaluator,
)
from tests.journey.test_opinion_fundada import (
    DECLARATION,
    GUARANTEE,
    cell_text,
    cuadro,
    point,
    visible,
)

pytestmark = pytest.mark.django_db

FIRMA = {"condiciones": ["firmada por el oferente"], "documentos": [
    {"archivo": "oferta.pdf", "pagina": 1}],
    "lectura": "La firma no se puede comprobar leyendo el texto."}
NOMBRE = "Cumple, falta mirar la firma"
FRASE = ("La firma no se puede comprobar leyendo el texto.")
TODO = ("Qué hacer: abra el original y mire si está firmada. Este punto no entra en la confirmación "
        "en conjunto.")


def firma(procedure, user, offer, needle=DECLARATION):
    return point(procedure, user, offer, needle, Outcome.CUMPLE, quotes=1,
                 explanation="El documento está en la oferta, pero la firma no se puede comprobar "
                             "leyendo el texto: hay que mirarla en el original.",
                 facts={"regla": SIGNATURE_RULE, "firma": FIRMA})


def test_req213_la_ficha_dice_la_frase_3_con_el_enlace_al_archivo_y_la_pagina(
        client, three, procedure, evaluator):  # noqa: F811
    """REQ-213: la ficha del punto con aviso de firma se ve como la frase 3 aprobada: el nombre «Cumple,
    falta mirar la firma», la razón, la cita con su archivo, su página y el enlace «ver», y qué hacer;
    en el panel del Cuadro y en la página del punto."""
    open_matrix()
    result = firma(procedure, evaluator, three[0])
    document = result.citations.filter(kind=am.CitationKind.OFERTA).first().document
    for pantalla, bloque in _vistas(client, procedure, result).items():
        visto = visible(bloque)
        assert f"{NOMBRE}. " in visto and "Cumple. " not in visto.split("Ver el detalle")[0], pantalla
        assert FRASE in visto.split("Ver el detalle")[0], pantalla
        assert f"· {document.title}, pág. 1 · ver" in visto, pantalla
        assert TODO in visto.split("Ver el detalle")[0], pantalla
        enlace = reverse("offers:document_original", args=[document.pk]) + "#page=1"
        assert f'href="{enlace}"' in bloque.split('<details class="op-detalle">')[0], pantalla


def test_req213_confirmar_en_bloque_dice_cuantos_puntos_quedan_fuera_por_la_firma(
        client, three, procedure, evaluator):  # noqa: F811
    """REQ-213: la pantalla de «Confirmar en conjunto» no lista el punto con aviso de firma y dice cuántos
    puntos quedan fuera «porque hay que mirar la firma en el original»; sin esos puntos no lo dice."""
    open_matrix()
    a = three[0]
    point(procedure, evaluator, a, GUARANTEE, Outcome.CUMPLE, quotes=1)
    url = reverse("expedientes:cuadro_bloque", args=[procedure.pk, a.pk])
    sin_firma = visible(client.get(url).content.decode())
    assert "Se aplica a 1 punto" in sin_firma
    assert "porque hay que mirar la firma en el original" not in sin_firma
    conjunta = firma(procedure, evaluator, a)
    pantalla = client.get(url).content.decode()
    visto = visible(pantalla)
    assert "Se aplica a 1 punto" in visto  # el de la firma no se suma
    assert "1 punto queda fuera porque hay que mirar la firma en el original" in visto
    assert f'value="{conjunta.pk}"' not in pantalla  # no tiene casilla
    otro = firma(procedure, evaluator, a, "constancia de inscripción")
    visto = visible(client.get(url).content.decode())
    assert "2 puntos quedan fuera porque hay que mirar la firma en el original" in visto
    assert otro.pk != conjunta.pk


def test_req213_sin_otro_punto_confirmable_la_pantalla_igual_dice_lo_de_la_firma(
        client, three, procedure, evaluator):  # noqa: F811
    """REQ-213: si todos los puntos de la oferta tienen aviso de firma, la lista está vacía y dice por
    qué quedaron fuera."""
    open_matrix()
    a = three[0]
    firma(procedure, evaluator, a)
    visto = visible(client.get(reverse("expedientes:cuadro_bloque",
                                       args=[procedure.pk, a.pk])).content.decode())
    assert "No quedan puntos para confirmar en conjunto en esta oferta." in visto
    assert "1 punto queda fuera porque hay que mirar la firma en el original" in visto


def test_req213_la_exportacion_dice_cumple_falta_mirar_la_firma(three, procedure, evaluator):  # noqa: F811
    """REQ-213: la planilla y el cuadro comparativo dicen «Cumple, falta mirar la firma» para ese punto
    (propuesto, mientras la Comisión no lo decida); uno decidido dice «Cumple»; y un «Cumple» común no
    cambia."""
    open_matrix()
    a, b, _ = three
    con_aviso = firma(procedure, evaluator, a)
    comun = point(procedure, evaluator, a, GUARANTEE, Outcome.CUMPLE, quotes=1)
    decidido = firma(procedure, evaluator, b)
    from evaluon.assessment.services import review
    review.confirm(evaluator, decidido.pk)
    data = export_service.collect(evaluator, procedure.pk, names=por_hacer.export_names)
    filas = {(s.offer.number, row.number): row for s in data.sheets for row in s.rows}

    def fila(result):
        return filas[(result.offer.number, result.requirement.number)]

    assert fila(con_aviso).proposed == NOMBRE and fila(con_aviso).effective == NOMBRE
    assert fila(comun).proposed == "Cumple" and fila(comun).effective == "Cumple"
    assert fila(decidido).proposed == NOMBRE and fila(decidido).effective == "Cumple"
    textos = [t for _, _, cells in data.grid for t in cells]
    assert any(t.startswith(f"{NOMBRE} (propuesto)") for t in textos)
    sin_nombres = export_service.collect(evaluator, procedure.pk)
    filas = {(s.offer.number, row.number): row for s in sin_nombres.sheets for row in s.rows}
    assert fila(con_aviso).proposed == "Cumple"  # `assessment` no conoce `journey`: lo de siempre


def test_req213_el_cuadro_no_cambia_el_nombre_de_la_celda(client, three, procedure, evaluator):  # noqa: F811
    """REQ-213: lo único que cambia es el nombre en la ficha y en la exportación; la celda del Cuadro
    sigue diciendo «Cumple» (no hay un resultado más)."""
    open_matrix()
    result = firma(procedure, evaluator, three[0])
    assert por_hacer.NOMBRE_FIRMA == NOMBRE
    assert cell_text(cuadro(client, procedure, result), result).startswith("Cumple")
    assert NOMBRE not in cell_text(cuadro(client, procedure, result), result)
