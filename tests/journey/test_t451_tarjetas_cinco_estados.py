"""Tarjetas de «Ofertas» con los cinco estados (feature 031, T-451; REQ-230, REQ-231). Procedimiento
INVENTADO de `test_por_hacer` más una oferta sin evaluar. P4."""

import re
from html import unescape

import pytest
from django.urls import reverse

from evaluon.journey import control, cuenta
from tests.journey.proceso.test_portada import entrar
from tests.journey.test_por_hacer import caso  # noqa: F401
from tests.journey.test_t444_ofertas_simple import tarjetas, texto

pytestmark = pytest.mark.django_db


def pagina(client, caso):  # noqa: F811
    entrar(client, caso.user)
    return client.get(reverse("expedientes:ofertas", args=[caso.procedure.pk])).content.decode()


def estados_de(cuerpo):
    """`[(rótulo, número, href)]` de las celdas de una tarjeta, en el orden en que se leen."""
    celdas = re.findall(r'<li class="os-e">(.*?)</li>', cuerpo, re.S)
    salida = []
    for c in celdas:
        numero = int(re.search(r'class="rv-num[^"]*"[^>]*>(\d+)<', c).group(1))
        href = re.search(r'href="([^"]*)"', c)
        rotulo = re.search(r'<span class="os-rotulo">(.*?)</span>', c).group(1)
        salida.append((rotulo, numero, unescape(href.group(1)) if href else ""))
    return salida


def test_req230_cada_tarjeta_muestra_los_cinco_estados_en_el_orden_del_resumen(client, caso):  # noqa: F811
    """REQ-230: «Puntos · N» y los cinco estados, siempre, con los nombres y el orden del resumen."""
    c = cuenta.of_procedure(caso.user, caso.procedure)
    por_oferta = tarjetas(pagina(client, caso))
    for o in c.ofertas:
        assert f"Puntos · {o.total}" in texto(por_oferta[o.numero])
        celdas = estados_de(por_oferta[o.numero])
        assert [r for r, _, _ in celdas] == [cuenta.NOMBRES[e] for e in cuenta.ESTADOS]
        assert [n for _, n, _ in celdas] == [o.n(e) for e in cuenta.ESTADOS]
        assert sum(n for _, n, _ in celdas) == o.total


def test_req230_un_cero_no_enlaza_y_los_demas_si(client, caso):  # noqa: F811
    """REQ-230: cada número distinto de cero es un enlace; el cero se escribe sin enlace."""
    por_oferta = tarjetas(pagina(client, caso))
    hubo_cero = False
    for numero, cuerpo in por_oferta.items():
        for _, n, href in estados_de(cuerpo):
            assert bool(href) == bool(n)
            hubo_cero = hubo_cero or n == 0
    assert hubo_cero


def test_req231_los_enlaces_abren_una_lista_del_mismo_tamano(client, caso):  # noqa: F811
    """REQ-231: la lista de cada enlace tiene tantas tarjetas como el número."""
    por_oferta = tarjetas(pagina(client, caso))
    abiertos = 0
    for numero, cuerpo in por_oferta.items():
        for _, n, href in estados_de(cuerpo):
            if not href:
                continue
            assert f"oferta={numero}" in href
            lista = client.get(href.split("#")[0]).content.decode()
            assert len(re.findall(r'<article class="dec [^"]*"[^>]*id="punto-', lista)) == n
            abiertos += 1
    assert abiertos >= 4


def test_req231_el_control_verifica_los_cinco_numeros_y_su_suma(caso):  # noqa: F811
    """REQ-231: el control revisa los cinco estados por tarjeta y que sumen el total."""
    resultados = [r for r in control.controlar(caso.user, caso.procedure) if r.pantalla == "Ofertas"]
    assert all(r.coincide for r in resultados), [r for r in resultados if not r.coincide]
    nombres = {r.nombre for r in resultados}
    for e in cuenta.ESTADOS:
        assert f"Oferta 1: {cuenta.NOMBRES[e]}" in nombres
        assert f"Oferta 1: {cuenta.NOMBRES[e]} (contra el resumen)" in nombres
    assert "Oferta 2: suma de los cinco estados" in nombres


def test_req231_el_control_detecta_un_estado_que_no_suma(caso, monkeypatch):  # noqa: F811
    """REQ-231: si el listado de «No aplica» pierde una fila, el control lo marca."""
    original = cuenta.filas

    def sembrada(c, oferta=None, estado=None):
        encontrados = original(c, oferta, estado)
        return encontrados[1:] if (oferta, estado) == (1, "no_aplica") and encontrados else encontrados

    monkeypatch.setattr(cuenta, "filas", sembrada)
    malos = [r.nombre for r in control.controlar(caso.user, caso.procedure)
             if r.pantalla == "Ofertas" and not r.coincide]
    assert "Oferta 1: No aplica" in malos
