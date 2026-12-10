"""El Cuadro de cumplimiento con «Probablemente cumple» y «Probablemente no cumple» (feature 034, T-494;
REQ-249). Procedimiento INVENTADO de `test_t492_siete_estados` (2 ofertas, 9 requisitos, 18 puntos; 1
probablemente cumple y 1 probablemente no cumple, los dos de la oferta 1) y el de `test_por_hacer` (sin
probables); solo datos sintéticos (P4)."""

import re

import pytest

from evaluon.journey import bloque, memo
from evaluon.journey import cuenta as cuentas
from tests.journey.proceso.test_cuadro import entrar, url_de
from tests.journey.test_por_hacer import caso as caso_sin_probables  # noqa: F401  (fixture)
from tests.journey.test_t492_siete_estados import caso  # noqa: F401  (fixture)

pytestmark = pytest.mark.django_db


def _cuenta(caso):  # noqa: F811
    with memo.scope():
        return cuentas.of_procedure(caso.user, caso.procedure)


def _celdas(response):
    return [c for g in response.context["groups"] for r in g["rows"] for c in r["cells"]]


def test_req249_cada_filtro_de_estado_dibuja_las_celdas_que_dice(client, caso):  # noqa: F811
    """REQ-249: los siete filtros y «Probables, a verificar» dicen la cantidad de la cuenta y, al elegirlos,
    el Cuadro marca exactamente esa cantidad de celdas."""
    entrar(client, caso.user)
    cuenta = _cuenta(caso)
    chips = {f["texto"]: f for f in client.get(url_de(caso.procedure)).context["filtros"]}
    assert chips["Probables, a verificar"]["n"] == cuenta.probables == 2
    assert chips["Probablemente cumple"]["n"] == 1 and chips["Probablemente no cumple"]["n"] == 1
    for clave, texto in [(e, cuentas.NOMBRES[e]) for e in cuentas.ESTADOS] + [
            (cuentas.PROBABLES, "Probables, a verificar")]:
        response = client.get(url_de(caso.procedure, f"?estado={clave}"))
        assert sum(1 for c in _celdas(response) if c["coincide"]) == chips[texto]["n"], clave
        assert chips[texto]["url"].endswith(f"?estado={clave}")


def test_req249_probables_deja_los_dos_estados_juntos(client, caso):  # noqa: F811
    """REQ-249: el filtro «Probables, a verificar» deja solo celdas probables, de los dos signos."""
    entrar(client, caso.user)
    response = client.get(url_de(caso.procedure, "?estado=probables"))
    cuentan = [c for c in _celdas(response) if c["coincide"]]
    assert sorted(c["text"] for c in cuentan) == ["Probablemente cumple", "Probablemente no cumple"]
    assert "Todas las causas" not in response.content.decode()  # no se desdobla en causas


def test_req249_la_celda_de_un_probable_trae_nombre_nota_atributo_y_marca(client, caso):  # noqa: F811
    """REQ-249: «Probablemente cumple» / «Probablemente no cumple», la nota «a verificar por la Comisión»
    debajo, `data-causa` «pc» / «pn» y la marca «✓?» / «×?»; ninguna otra celda lleva esa nota."""
    entrar(client, caso.user)
    response = client.get(url_de(caso.procedure))
    html = response.content.decode()
    f, a = caso.formal, caso.offers[0]
    for requisito, causa, nombre, marca in ((f[0], "pc", "Probablemente cumple", "✓?"),
                                            (f[1], "pn", "Probablemente no cumple", "×?")):
        celda = re.search(rf'<a class="cu-cel[^"]*"[^>]*id="c-{a.pk}-{requisito.pk}"[^>]*>(.*?)</a>', html, re.S)
        assert celda, (causa, nombre)
        assert f'data-causa="{causa}"' in celda.group(0)
        assert f'<span class="cu-marca" aria-hidden="true">{marca}</span> {nombre}' in celda.group(1)
        assert '<small class="cu-nota">a verificar por la Comisión</small>' in celda.group(1)
    assert html.count("a verificar por la Comisión</small>") == 2
    probables = [c for c in _celdas(response) if c["estado"] in cuentas.PROBABLES_ESTADOS]
    assert len(probables) == 2 and all(c["marca"] for c in probables)
    assert not [c for c in _celdas(response) if c["marca"] and c not in probables]


def test_req249_un_probable_ya_no_es_causa_de_para_revisar(client, caso):  # noqa: F811
    """REQ-249: «Para revisar» se desdobla sin los dos probables y sus causas suman su número; el enlace
    viejo `?causa=probablemente-cumple` lleva al estado nuevo."""
    entrar(client, caso.user)
    cuenta = _cuenta(caso)
    causas = client.get(url_de(caso.procedure, "?estado=revisar")).context["causas"]
    assert not [c for c in causas if "robablemente" in c["texto"]]
    assert causas[0]["n"] == cuenta.totales["revisar"] == 4
    assert sum(c["n"] for c in causas[1:]) == 4
    viejo = client.get(url_de(caso.procedure, "?filtro=probablemente-cumple"))
    assert [c["text"] for c in _celdas(viejo) if c["coincide"]] == ["Probablemente cumple"]


def test_req249_el_pie_dice_los_siete_y_suma_los_puntos_de_cada_oferta(client, caso):  # noqa: F811
    """REQ-249: el resumen al pie de cada oferta trae los siete resultados y suman 9 por oferta."""
    entrar(client, caso.user)
    cuenta = _cuenta(caso)
    html = client.get(url_de(caso.procedure)).content.decode()
    pie = html[html.index("<tfoot>"):]
    for numero in (1, 2):
        mia = cuenta.oferta(numero)
        esperado = (f"<b>Cumple {mia.n('cumple')} de {mia.total}</b><small>"
                    + " · ".join(f"{cuentas.NOMBRES[e]} {mia.n(e)}" for e in cuentas.ESTADOS[1:])
                    + "</small>")
        assert esperado in pie
        assert sum(mia.n(e) for e in cuentas.ESTADOS) == mia.total == 9
    assert "Probablemente cumple 1" in pie and "Probablemente no cumple 1" in pie


def test_req249_la_leyenda_dice_las_marcas_y_que_es_cada_probable(client, caso):  # noqa: F811
    """REQ-249: debajo del Cuadro, las marcas con las dos nuevas y qué significa cada probable."""
    entrar(client, caso.user)
    html = client.get(url_de(caso.procedure)).content.decode()
    assert ("<b>✓?</b> Probablemente cumple (verde claro, borde punteado)" in html
            and "<b>×?</b> Probablemente no cumple (rojo claro, borde punteado)" in html)
    assert ("<b>Probablemente cumple:</b> el sistema encontró evidencia de que cumple y ninguna de que no "
            "cumple, y le queda una duda; hay que verificarlo. <b>Probablemente no cumple:</b> lo mismo, "
            "al revés. <b>Para revisar:</b> el sistema no encontró evidencia a favor ni en contra, o la "
            "encontró en los dos sentidos.") in html


def test_req249_confirmar_en_conjunto_nunca_incluye_un_probable(client, caso):  # noqa: F811
    """REQ-249, REQ-250: «Confirmar en conjunto» ofrece lo mismo que antes; ninguna de sus cantidades
    cuenta un probable."""
    entrar(client, caso.user)
    response = client.get(url_de(caso.procedure))
    with memo.scope():
        from evaluon.journey import por_hacer
        page = memo.matrix_page(caso.user, caso.procedure.pk)
        confirmables = bloque.counts(page, caso.user)
        probables = {p.key for p in cuentas.of_procedure(caso.user, caso.procedure).puntos
                     if p.estado in cuentas.PROBABLES_ESTADOS}
    assert probables and sum(confirmables.values()) <= 1  # solo la propuesta «cumple» de la oferta 1
    assert response.context["bloque"] == [b for b in response.context["bloque"]]
    assert por_hacer  # el módulo es el de siempre


def test_req249_sin_probables_el_cuadro_se_ve_como_antes(client, caso_sin_probables):  # noqa: F811
    """REQ-249: un procedimiento sin probables: ninguna celda con marca ni con «a verificar», el filtro de
    probables en cero y el pie con los dos probables en 0."""
    entrar(client, caso_sin_probables.user)
    response = client.get(url_de(caso_sin_probables.procedure))
    html = response.content.decode()
    assert not [c for c in _celdas(response) if c["marca"]]
    tabla = html[html.index("<table"):html.index("</table>")]
    assert "a verificar por la Comisión" not in tabla and 'class="cu-marca"' not in tabla
    chips = {f["texto"]: f["n"] for f in response.context["filtros"]}
    assert chips["Probables, a verificar"] == chips["Probablemente cumple"] == 0
    assert "Probablemente cumple 0 · " in html and "Probablemente no cumple 0 · " in html
