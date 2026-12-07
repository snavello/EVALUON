"""REQ-192 (T-379): cada pantalla donde se nombra un requisito muestra la oración completa del
pliego con su punto y el fragmento resaltado, no el fragmento solo. Material inventado (P4)."""

import re

import pytest
from django.urls import reverse

from tests.accounts.test_session import TEST_PASSWORD
from tests.journey.test_requisito_entero import RUTA, FRAGMENTO, fragmentar, oracion_en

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


EVIDENCIA = ("<li><b>Del pliego</b> (7.1): «La documentación que se solicite en el presente punto "
             f"<mark>{FRAGMENTO}</mark>")
# T-382 (REQ-199): un punto que el sistema no afirma dice la oración en su fila «El pliego pide».
PLIEGO_PIDE = ("<p><b>Punto 7.1.</b> «La documentación que se solicite en el presente punto "
               f"<mark>{FRAGMENTO}</mark>")


def veces(html):
    """Cuántas veces dice la oración en la opinión, con la forma de cualquiera de sus filas."""
    return html.count(EVIDENCIA) + html.count(PLIEGO_PIDE)
ANTES = "La documentación que se solicite en el presente punto "


def nunca_solo(html):
    """El fragmento no se muestra solo: cada vez que aparece va dentro de su oración (o, desde la
    feature 027, entre comillas en la frase y en «Qué falta» de un punto que no se afirma)."""
    texto = " ".join(re.sub(r"<[^>]+>", "", html).split())
    assert texto.count(FRAGMENTO) >= 1
    # T-382 (REQ-199, REQ-200): la frase y «Qué falta» de un punto que el sistema no afirma nombran la
    # parte marcada entre comillas angulares («falta «…» · punto 7.1 del pliego»), a propósito.
    assert texto.count(FRAGMENTO) == texto.count(ANTES + FRAGMENTO) + texto.count("«" + FRAGMENTO)


def test_el_panel_del_cuadro_y_la_pagina_del_punto_dicen_la_oracion_una_vez_en_la_evidencia(
        client, caso):
    """REQ-192, REQ-195 (feature 026, T-380): el encabezado del panel y de la página del punto dice
    «Oferta N × requisito M · punto 7.1 del pliego», sin la oración; la oración completa va una sola
    vez, en «Con qué evidencia → Del pliego (7.1)», y el fragmento nunca se muestra solo."""
    oferta, requisito = caso.offers[0], caso.requisito
    cuadro = client.get(reverse("expedientes:cuadro", args=[caso.procedure.pk])
                        + f"?celda={oferta.pk}-{requisito.pk}").content.decode()
    panel = cuadro.split('id="cu-panel"', 1)[1]
    pagina = client.get(reverse("expedientes:s4_par", args=[caso.procedure.pk, oferta.pk,
                                                            requisito.pk])).content.decode()
    for html in (panel, pagina):
        encabezado = html.split('<section class="op ', 1)[0]
        # T-413: arriba de la opinión va «El pliego pide: «oración»» a la vista; el fragmento solo no.
        assert encabezado.count("El pliego pide:") == 1
        encabezado = re.sub(r'<p class="op-pliego-pide">.*?</p>', "", encabezado, flags=re.S)
        assert f"requisito {requisito.number} · punto 7.1 del pliego</h2>" in encabezado
        assert "par-requisito" not in html and FRAGMENTO not in encabezado
        opinion = html.split('<section class="op ', 1)[1].split("</section>", 1)[0]
        assert veces(opinion) == 1
        assert veces(html) == 1
        nunca_solo(html)


def test_la_ficha_de_por_hacer_nombra_el_punto_y_trae_la_oracion_en_la_evidencia(client, caso):
    """REQ-192, REQ-195 (feature 026, T-380): la ficha dice «Requisito N · punto 7.1 del pliego» en
    el encabezado, sin la oración; la oración va una vez, en la evidencia de la opinión."""
    html = client.get(reverse("expedientes:evaluacion", args=[caso.procedure.pk])).content.decode()
    oferta = caso.offers[0]
    ficha = html.split(f'id="punto-{oferta.pk}-{caso.requisito.pk}"', 1)[1].split("</article>")[0]
    cabecera = ficha.split('<section class="op ', 1)[0]
    assert cabecera.count("El pliego pide:") == 1  # T-413: la oración, a la vista, arriba de la opinión
    cabecera = re.sub(r'<p class="op-pliego-pide">.*?</p>', "", cabecera, flags=re.S)
    assert f"Requisito {caso.requisito.number}</b> · punto 7.1 del pliego" in cabecera
    assert "dec-requisito" not in ficha and FRAGMENTO not in cabecera
    assert veces(ficha) == 1
    nunca_solo(ficha)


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


def texto_plano(fila):
    return " ".join(re.sub(r"<[^>]+>", "", fila).split())


def test_la_fila_de_un_requisito_sin_sujeto_lleva_la_oracion_anterior(client, caso):
    """REQ-192: «Deberá elegir…» sola no dice de qué habla: va antes la oración anterior."""
    fragmentar(caso.preguntas[1].requirement,
               texto="7.5.2. Se presentará la nota original. Deberá elegir la que corresponda hoy.",
               fragmento="Deberá elegir la que corresponda", label="7.5.2.")
    html = client.get(reverse("expedientes:cuadro", args=[caso.procedure.pk])).content.decode()
    fila = fila_del_cuadro(html, caso.preguntas[1].requirement.number)
    assert '<span class="rq-punto">punto 7.5.2</span>' in fila
    assert "Se presentará la nota original. <mark>Deberá elegir la que corresponda</mark> hoy." in fila


def test_la_fila_de_un_requisito_de_tabla_usa_el_punto_de_la_ruta_y_el_titulo(client, caso):
    """REQ-192: un tramo «tabla 1» dice «punto 17.1» y empieza por «Criterios de adjudicación:»."""
    fragmentar(caso.preguntas[1].requirement, texto="Total Por Renglón X Por grupo de Renglones",
               fragmento="Por Renglón X", label="tabla 1", path=RUTA)
    html = client.get(reverse("expedientes:cuadro", args=[caso.procedure.pk])).content.decode()
    fila = fila_del_cuadro(html, caso.preguntas[1].requirement.number)
    assert '<span class="rq-punto">punto 17.1</span>' in fila
    assert ("Criterios de adjudicación: Total <mark>Por Renglón X</mark> Por grupo de Renglones"
            in fila)


def test_la_fila_tecnica_larga_empieza_por_el_renglon_y_tiene_tope(client, caso):
    """REQ-192: «Renglón 1 · ALIMENTO…», sin repetir «1. RENGLÓN N° 1 -», y no pasa de ~340
    caracteres; lo que sobra se corta con «…»."""
    tecnico = caso.procedure.matrix_versions.get(number=1).requirements.filter(
        category="tecnico").order_by("number").first()
    linea = "1. RENGLÓN N° 1 - ALIMENTO BALANCEADO PARA CANES GRANDES ADULTOS - MARCA X - MAXI ADULT."
    especificacion = " ".join(f"Proteína bruta (mín.) {n}%;" for n in range(60))
    todo = linea + chr(10) + especificacion
    fragmentar(tecnico, texto=todo, fragmento=todo, label="")
    html = client.get(reverse("expedientes:cuadro", args=[caso.procedure.pk])).content.decode()
    fila = fila_del_cuadro(html, tecnico.number)
    plano = texto_plano(fila)
    assert "Renglón 1 · ALIMENTO BALANCEADO PARA CANES GRANDES ADULTOS - MARCA X - MAXI ADULT." in plano
    assert "RENGLÓN N° 1" not in plano and "<mark>" not in fila  # todo el texto: sin resaltar
    assert len(plano) <= 340 + len(f"{tecnico.number}. ") + 4 and plano.endswith("…")


def test_la_columna_del_requisito_toma_el_ancho_que_sobra():
    """REQ-192: las ofertas tienen ancho fijo y chico (con el panel, más chico) y la columna del
    requisito no tiene `max-width`."""
    from pathlib import Path

    css = (Path(__file__).resolve().parents[3] / "evaluon/static/journey/cuadro.css").read_text(
        encoding="utf-8")
    assert re.search(r"th\.cu-of \{[^}]*width: 9\.5rem", css)
    assert re.search(r"con-panel \.cu-cuadro th\.cu-of \{[^}]*width: 7\.5rem", css)
    requisito = re.search(r"\.cu-cuadro th\.cu-req \{([^}]*)\}", css).group(1)
    assert "max-width" not in requisito and "min-width: 22rem" in requisito

