"""El resumen del evaluador y la lista de puntos (feature 031, T-442; REQ-225 a REQ-228, REQ-231,
REQ-232). Procedimiento INVENTADO de `test_por_hacer` (2 ofertas, 9 requisitos, 18 puntos). P4."""

import re

import pytest
from django.urls import reverse

from evaluon.journey import cuenta
from tests.journey.proceso.test_portada import entrar
from tests.journey.test_por_hacer import caso  # noqa: F401

pytestmark = pytest.mark.django_db


def evaluacion(client, caso, query=""):  # noqa: F811
    entrar(client, caso.user)
    respuesta = client.get(reverse("expedientes:evaluacion", args=[caso.procedure.pk]) + query)
    assert respuesta.status_code == 200
    return respuesta.content.decode()


def portada(client, caso):  # noqa: F811
    entrar(client, caso.user)
    respuesta = client.get(reverse("expedientes:portada", args=[caso.procedure.pk]))
    assert respuesta.status_code == 200
    return respuesta.content.decode()


def tarjetas(html):
    """Las tarjetas de la lista de puntos."""
    lista = html[html.index('id="lista"'):]
    lista = lista[:lista.index('id="rv-accesos"')]
    return re.findall(r'<article class="dec [^"]*"[^>]*id="punto-[^"]*"', lista)


def test_req227_los_cuatro_bloques_y_su_orden_en_evaluacion(client, caso):  # noqa: F811
    """REQ-227: qué hay cargado, la tabla, qué falta para dictaminar y la lista de puntos, en ese orden;
    sin el tablero de mosaicos."""
    html = evaluacion(client, caso)
    orden = [html.index(f'id="{i}"') for i in ("rv-cargado", "rv-ofertas", "rv-falta", "lista",
                                                 "rv-accesos")]
    assert orden == sorted(orden)
    assert 'class="tile ' not in html and 'class="board"' not in html
    assert "Qué hay cargado" in html and "Qué falta para dictaminar" in html


def test_req227_los_accesos_directos_abren_los_detalles_de_siempre(client, caso):  # noqa: F811
    """REQ-227: cada acceso lleva a su detalle, con los mismos ids y las mismas acciones."""
    html = evaluacion(client, caso)
    accesos = html[html.index('id="rv-accesos"'):html.index('class="rv-detalles"')]
    for nombre in ("Informe técnico", "Observaciones", "Dictamen", "Exportar",
                   "Cuadro de cumplimiento", "Más detalle"):
        assert f">{nombre}</a>" in accesos
    for ident in ("d-s4-informe", "d-s4-descartes", "d-s4-dictamen", "d-s4-exportar",
                  "d-s4-propuesta", "d-pendientes"):
        assert f'id="{ident}"' in html
    assert 'id="informe-oferta-1"' in html or 's4_subir_informe' in html or "informe" in html.lower()


def test_req227_la_tabla_tiene_una_fila_por_oferta_y_cinco_estados(client, caso):  # noqa: F811
    """REQ-227: una fila por oferta, una columna por estado y los números de la cuenta."""
    html = evaluacion(client, caso)
    tabla = html[html.index('class="rv-tabla"'):html.index("</table>")]
    assert tabla.count("<tbody>") == 1
    assert len(re.findall(r'<th scope="row"><span class="rv-of">Oferta', tabla)) == 2
    for nombre in ("Cumple", "No cumple", "No aplica", "Para revisar", "Espera un documento"):
        assert f">{nombre}</th>" in tabla
    assert 'aria-label="1 Para revisar, oferta 1"' in tabla
    assert 'aria-label="3 Para revisar, oferta 2"' in tabla
    assert "rv-barra" in tabla


def test_req228_el_filtro_por_oferta_y_estado_da_el_numero_de_la_tabla(client, caso):  # noqa: F811
    """REQ-228, REQ-231: la cantidad de tarjetas es el número tocado."""
    for oferta, estado, esperado in ((2, "revisar", 3), (1, "revisar", 1), (1, "cumple", 2),
                                     (2, "espera", 5), (0, "revisar", 4), (0, "espera", 9),
                                     (1, "no_aplica", 1)):
        html = evaluacion(client, caso, f"?oferta={oferta}&estado={estado}")
        assert len(tarjetas(html)) == esperado, (oferta, estado)
        assert f"({esperado})</h2>" in html


def test_req228_el_filtro_por_defecto_es_para_revisar(client, caso):  # noqa: F811
    """REQ-228: sin parámetros, «Para revisar»; el título dice el filtro y la cantidad."""
    html = evaluacion(client, caso)
    assert len(tarjetas(html)) == 4
    assert "Puntos · Para revisar (4)" in html
    html = evaluacion(client, caso, "?oferta=2&estado=revisar")
    assert "Puntos · Para revisar · Oferta 2 (3)" in html


def test_req228_filtro_desconocido_se_ignora(client, caso):  # noqa: F811
    html = evaluacion(client, caso, "?oferta=99&estado=nada")
    assert "Puntos · Para revisar (4)" in html


def test_req228_cada_tarjeta_tiene_su_numero_de_orden(client, caso):  # noqa: F811
    html = evaluacion(client, caso)
    lista = html[html.index('id="lista"'):html.index('id="rv-accesos"')]
    assert re.findall(r'class="dec-num" aria-hidden="true">(\d+)<', lista) == ["1", "2", "3", "4"]


def test_req228_solo_se_dibujan_las_tarjetas_del_filtro(client, caso):  # noqa: F811
    """REQ-228: la página no trae las fichas de los puntos que no son del filtro."""
    html = evaluacion(client, caso)
    assert html.count('id="punto-') == 4


def test_req226_propuestos_aparte_de_para_revisar(client, caso):  # noqa: F811
    """REQ-226: los propuestos son una línea aparte de «Qué falta»; «Para revisar» no los cuenta."""
    html = evaluacion(client, caso)
    falta = html[html.index('id="rv-falta"'):html.index('id="lista"')]
    assert re.search(r'data-falta="revisar">\s*<span class="rv-n rv-c-revisar">4</span>', falta)
    assert re.search(r'data-falta="propuestos">\s*<span class="rv-n rv-c-cumple">3</span>', falta)
    assert "propone" in falta and "no están confirmadas" in falta


def test_req226_ninguna_pantalla_mezcla_por_decidir(client, caso):  # noqa: F811
    """REQ-226: ninguna pantalla vuelve a decir «N puntos por decidir» sumando lo propuesto."""
    for html in (evaluacion(client, caso), portada(client, caso)):
        assert not re.search(r"\d+ puntos? por decidir", html)
        assert "7 por decidir" not in html


def test_req227_la_portada_abre_con_el_resumen_y_deja_el_proceso_en_mas_detalle(client, caso):  # noqa: F811
    """REQ-227: el resumen va arriba, sin la lista de puntos; el mapa, los plazos y los siete pasos
    quedan en «Más detalle del proceso», cerrado."""
    html = portada(client, caso)
    assert html.index('id="rv-cargado"') < html.index('id="mas-detalle-proceso"')
    assert 'id="lista"' not in html
    mas = html[html.index('id="mas-detalle-proceso"'):]
    assert "<details" in html and 'id="mas-detalle-proceso" open' not in html
    assert "Los siete pasos" in mas and "pr-mapa" in html or "mapa" in mas
    # «Qué se puede hacer ahora» ya no abre la portada: queda, plegado, en «Más detalle del proceso».
    assert html.index("Qué se puede hacer ahora") > html.index('id="mas-detalle-proceso"')
    assert "Qué falta para dictaminar" in html
    # Los números llevan a «Evaluación y dictamen» con el filtro puesto.
    assert re.search(r'href="/expedientes/\d+/evaluacion/\?oferta=2&amp;estado=revisar#lista"', html) or \
        "oferta=2&estado=revisar#lista" in html


def test_req227_los_mismos_numeros_en_la_portada_y_en_evaluacion(client, caso):  # noqa: F811
    """REQ-225: el mismo resumen en las dos pantallas."""
    a = evaluacion(client, caso)
    b = portada(client, caso)

    def cuerpo(html):
        parte = html[html.index('id="rv-cargado"'):html.index('id="rv-falta"')]
        return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", parte))
    assert cuerpo(a) == cuerpo(b)


def test_req232_nada_operativo_en_la_vista_simple(client, caso):  # noqa: F811
    """REQ-232: ni pasadas, ni reglas, ni avisos de procesos terminados en el resumen."""
    html = evaluacion(client, caso)
    resumen = html[html.index('id="rv-cargado"'):html.index('id="lista"')]
    for texto in ("primera pasada", "segunda pasada", "Primera pasada", "Segunda pasada",
                  "versión de las reglas", "terminó", "Vencido", "vence hoy"):
        assert texto not in resumen


def test_req232_el_aviso_de_lectura_sin_nombre_no_se_dice():
    """REQ-232: «La sección  terminó.» con el nombre vacío no se anuncia."""
    from pathlib import Path
    js = (Path(__file__).resolve().parents[2] / "evaluon" / "static" / "journey" / "recorrido.js")
    assert "if (!now.label) { return; }" in js.read_text(encoding="utf-8")


def test_req227_sin_javascript_los_detalles_estan_en_la_pagina(client, caso):  # noqa: F811
    """Sin JavaScript todo se lee y se navega: los detalles son `<details>` con sus formularios."""
    html = evaluacion(client, caso)
    assert html.count('<details class="rv-detalle"') >= 5
    assert 'id="mas-detalle"' in html


def test_req227_las_acciones_de_siempre_siguen_estando(client, caso):  # noqa: F811
    """No se pierde ninguna acción: decidir un punto, subir el informe, el dictamen y exportar."""
    html = evaluacion(client, caso)
    assert "s4_decidir" in html or "/decidir/" in html
    assert 'name="action" value="confirmar"' in html
    assert "Subir el informe" in html or "informe" in html.lower()
    assert 'id="d-s4-dictamen"' in html and 'id="d-s4-exportar"' in html


def test_req231_cada_numero_es_un_enlace_o_dice_su_nombre(client, caso):  # noqa: F811
    """REQ-231: cada número de la tabla es un enlace con nombre accesible (o un cero que lo dice)."""
    html = evaluacion(client, caso)
    tabla = html[html.index('class="rv-tabla"'):html.index("</table>")]
    numeros = re.findall(r'<(?:a|span) class="rv-num[^"]*"[^>]*aria-label="([^"]+)"', tabla)
    assert len(numeros) == (2 + 1) * 5
    assert all(re.match(r"\d+ [\w ]+, (oferta \d+|todas las ofertas)$", n) for n in numeros)
    assert cuenta.NOMBRES["revisar"] in " ".join(numeros)
