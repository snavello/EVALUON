"""REQ-192 (T-379): cada pantalla donde se nombra un requisito muestra la oración completa del
pliego con su punto y el fragmento resaltado, no el fragmento solo. Material inventado (P4)."""

import re

import pytest
from django.urls import reverse

from tests.accounts.test_session import TEST_PASSWORD
from tests.journey.test_requisito_entero import FRAGMENTO, fragmentar, oracion_en

pytestmark = pytest.mark.django_db


@pytest.fixture
def caso(caso_varios_en_curso, client):
    """El caso de la maqueta A con el primer requisito formal reducido a un fragmento sin sujeto."""
    requisito = caso_varios_en_curso.preguntas[0].requirement
    fragmentar(requisito)
    assert client.login(username=caso_varios_en_curso.user.username, password=TEST_PASSWORD)
    caso_varios_en_curso.requisito = requisito
    return caso_varios_en_curso


def fila_del_cuadro(html, numero):
    return re.search(rf'<tr>\s*<th scope="row" class="cu-req"><span class="cu-num">{numero}\.</span>'
                     r'.*?</th>', html, re.S).group(0)


def test_la_fila_del_cuadro_muestra_la_oracion_completa_y_su_punto(client, caso):
    """REQ-192: la fila del Cuadro dice el punto y la oración, con el fragmento resaltado."""
    html = client.get(reverse("expedientes:cuadro", args=[caso.procedure.pk])).content.decode()
    fila = fila_del_cuadro(html, caso.requisito.number)
    oracion_en(fila)
    assert "Fin del punto" not in fila and "Los plazos" not in fila
    assert "requisito.css" in html


def test_el_panel_del_cuadro_y_la_pagina_del_punto_encabezan_con_el_requisito_entero(client, caso):
    """REQ-192: el encabezado del panel y de la página del punto lleva la oración con su punto."""
    oferta, requisito = caso.offers[0], caso.requisito
    cuadro = client.get(reverse("expedientes:cuadro", args=[caso.procedure.pk])
                        + f"?celda={oferta.pk}-{requisito.pk}").content.decode()
    panel = cuadro.split('id="cu-panel"', 1)[1]
    encabezado = panel.split('<p class="resumen-linea">', 1)[0]
    assert '<p class="par-requisito">' in encabezado
    oracion_en(encabezado)
    pagina = client.get(reverse("expedientes:s4_par", args=[caso.procedure.pk, oferta.pk,
                                                            requisito.pk])).content.decode()
    oracion_en(pagina.split('<p class="resumen-linea">', 1)[0])


def test_la_ficha_de_por_hacer_nombra_el_punto_y_trae_la_oracion(client, caso):
    """REQ-192: la ficha dice «Requisito N · punto 7.1 del pliego» y debajo la oración."""
    html = client.get(reverse("expedientes:evaluacion", args=[caso.procedure.pk])).content.decode()
    oferta = caso.offers[0]
    ficha = html.split(f'id="punto-{oferta.pk}-{caso.requisito.pk}"', 1)[1]
    cabecera = ficha.split('<div class="dec-fuentes">', 1)[0]
    assert f"Requisito {caso.requisito.number}</b> · punto 7.1 del pliego" in cabecera
    assert '<p class="dec-requisito">' in cabecera
    assert "La documentación que se solicite en el presente punto <mark>" in cabecera
    assert f"<mark>{FRAGMENTO}</mark>" in cabecera


def test_la_propuesta_del_sistema_muestra_la_oracion_en_la_fila_del_requisito(client, caso):
    """REQ-192: la fila de «Propuesta del sistema» lleva la oración y su punto."""
    html = client.get(reverse("expedientes:evaluacion", args=[caso.procedure.pk])).content.decode()
    fila = re.search(rf'<tr class="fila-req[^"]*" data-numero="{caso.requisito.number}".*?</tr>',
                     html, re.S).group(0)
    oracion_en(fila)


def test_un_requisito_cuya_cita_no_se_ubica_en_el_pliego_muestra_la_cita_y_no_inventa_un_punto(
        client, caso):
    """REQ-192: sin punto ubicado no hay oración ni pastilla: la fila muestra la cita guardada."""
    from django.db import connection

    otro = caso.preguntas[1].requirement
    with connection.cursor() as cursor:
        cursor.execute("SET CONSTRAINTS ALL IMMEDIATE")
        cursor.execute("ALTER TABLE tenders_requirement_quote DISABLE TRIGGER USER")
    otro.quotes.update(text="Texto inventado que el tramo no contiene")
    html = client.get(reverse("expedientes:cuadro", args=[caso.procedure.pk])).content.decode()
    fila = fila_del_cuadro(html, otro.number)
    assert "Texto inventado que el tramo no contiene" in fila and "rq-punto" not in fila
