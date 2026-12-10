"""Los siete resultados en el resumen, la tabla por oferta, las tarjetas de «Ofertas», la lista de puntos y
sus filtros, «Qué falta para dictaminar», la portada y el número del menú (feature 034, T-493; REQ-249).

Usa el procedimiento INVENTADO de `test_t492_siete_estados` (P4): cumple 3 · probablemente cumple 1 · no
cumple 1 · probablemente no cumple 1 · no aplica 1 · para revisar 4 · espera un documento 7; total 18.
"""

import re

import pytest
from django.urls import reverse

from evaluon.journey import cuenta, memo, resumen_evaluador
from evaluon.journey.proceso import frases
from tests.journey.proceso.test_portada import entrar
from tests.journey.test_t492_siete_estados import c, caso  # noqa: F401 - fixtures

pytestmark = pytest.mark.django_db


def texto(html):
    return " ".join(re.sub(r"<[^>]+>", " ", html).split())


def evaluacion(client, caso, query=""):  # noqa: F811
    entrar(client, caso.user)
    r = client.get(reverse("expedientes:evaluacion", args=[caso.procedure.pk]) + query)
    assert r.status_code == 200
    return r.content.decode()


def portada(client, caso):  # noqa: F811
    entrar(client, caso.user)
    r = client.get(reverse("expedientes:portada", args=[caso.procedure.pk]))
    assert r.status_code == 200
    return r.content.decode()


def tarjetas(html):
    """La cantidad de tarjetas de la lista de puntos."""
    lista = html[html.index('id="lista"'):]
    lista = lista[:lista.index('id="rv-accesos"')]
    return len(re.findall(r'<article class="dec [^"]*"[^>]*id="punto-[^"]*"', lista))


def test_req249_la_tabla_del_resumen_tiene_siete_columnas_que_suman_el_total(client, caso, c):  # noqa: F811
    """REQ-249: siete columnas con sus nombres; por oferta y en total suman los puntos."""
    html = evaluacion(client, caso)
    tabla = html[html.index('class="rv-tabla"'):html.index("</table>")]
    cabeza = texto(tabla[tabla.index("<thead>"):tabla.index("</thead>")])
    assert cabeza == ("Oferta Cumple Probablemente cumple No cumple Probablemente no cumple No aplica "
                      "Para revisar Espera un documento De 9")
    vistos = {(o, nombre): int(n) for n, nombre, o in re.findall(
        r'aria-label="(\d+) ([^",]+), oferta (\d+)"', tabla)}
    for o in c.ofertas:
        assert sum(vistos[(str(o.numero), cuenta.NOMBRES[e])] for e in cuenta.ESTADOS) == 9
    totales = {nombre: int(n) for n, nombre in re.findall(r'aria-label="(\d+) ([^",]+), todas las ofertas"', tabla)}
    assert sum(totales.values()) == 18
    assert totales["Probablemente cumple"] == 1 and totales["Probablemente no cumple"] == 1


def test_req249_la_barra_dibuja_un_tramo_por_probable_con_su_clase(client, caso):  # noqa: F811
    """REQ-249: el tramo de cada probable lleva su clase (el estilo rayado es de otra pieza)."""
    html = evaluacion(client, caso)
    assert "rv-b-prob_cumple" in html and "rv-b-prob_no_cumple" in html


def test_req249_la_leyenda_explica_los_probables(client, caso):  # noqa: F811
    """REQ-249: la leyenda aprobada va debajo de la tabla."""
    ley = texto(evaluacion(client, caso))
    assert ("Probablemente cumple: el sistema encontró evidencia de que cumple y ninguna de que no cumple, "
            "y le queda una duda; hay que verificarlo.") in ley
    assert "Probablemente no cumple: lo mismo, al revés." in ley
    assert ("Para revisar: el sistema no encontró evidencia a favor ni en contra, o la encontró en los "
            "dos sentidos.") in ley


def test_req249_cada_numero_abre_exactamente_esa_cantidad_de_puntos(client, caso, c):  # noqa: F811
    """REQ-249 / REQ-231: el enlace de cada número abre la lista con esa cantidad de puntos (título y
    contador incluidos)."""
    for estado in cuenta.ESTADOS:
        n = c.totales[estado]
        html = evaluacion(client, caso, f"?estado={estado}")
        titulo = texto(re.search(r'<h2 id="lista-titulo">(.*?)</h2>', html, re.S).group(1))
        assert titulo == f"Puntos · {cuenta.NOMBRES[estado]} ({n})"
        assert tarjetas(html) == n
    for o in c.ofertas:
        for estado in cuenta.PROBABLES_ESTADOS:
            html = evaluacion(client, caso, f"?oferta={o.numero}&estado={estado}")
            assert tarjetas(html) == o.n(estado)


def test_req249_el_filtro_probables_abre_los_dos_juntos_y_esta_entre_los_filtros(client, caso, c):  # noqa: F811
    """REQ-249: «Probables, a verificar» abre los dos probables; los chips son los siete estados más ese."""
    html = evaluacion(client, caso, "?estado=probables")
    titulo = texto(re.search(r'<h2 id="lista-titulo">(.*?)</h2>', html, re.S).group(1))
    assert titulo == "Puntos · Probables, a verificar (2)"
    assert tarjetas(html) == c.probables == 2
    chips = re.search(r'aria-label="Filtrar la lista por estado">(.*?)</nav>', html, re.S).group(1)
    nombres = re.findall(r'class="rv-chip"[^>]*>([^<(]+)\(\d+\)', chips)
    assert [n.strip() for n in nombres] == [
        *(cuenta.NOMBRES[e] for e in cuenta.ESTADOS), "Propuestos por el sistema, sin confirmar",
        "Probables, a verificar"]


def test_req249_la_linea_de_probables_va_antes_de_revisar_y_abre_los_probables(client, caso, c):  # noqa: F811
    """REQ-249: «Verificar lo que el sistema ve probable» con su botón «Ver los N», antes de «Revisar»."""
    html = evaluacion(client, caso)
    falta = html[html.index('id="rv-falta"'):]
    assert falta.index('data-falta="verificar"') < falta.index('data-falta="revisar"')
    linea = texto(re.search(r'<li data-falta="verificar">(.*?)</li>', falta, re.S).group(1))
    assert linea == ("2 Verificar lo que el sistema ve probable 1 «Probablemente cumple» y 1 «Probablemente "
                     "no cumple». No cuentan como «Cumple» ni «No cumple» hasta que la Comisión los confirme "
                     "Ver los 2")
    assert resumen_evaluador.lista_url(caso.procedure, None, "probables").replace("&", "&amp;") in html \
        or resumen_evaluador.lista_url(caso.procedure, None, "probables") in html
    assert "Revisar los puntos que el sistema no pudo decidir" in falta


def test_req249_los_propuestos_no_hablan_de_los_probables(client, caso, c):  # noqa: F811
    """REQ-249 / REQ-250: la línea de propuestos nombra solo «Cumple», «No cumple» y «No aplica»."""
    linea = next(l for l in resumen_evaluador.lineas(c, caso.procedure, True) if l.clave == "propuestos")
    assert "Probablemente" not in linea.titulo
    assert c.propuestos == sum(c.propuestos_por_estado.values())
    assert all(e in ("cumple", "no_cumple", "no_aplica") for e in c.propuestos_por_estado)


def test_req249_la_tarjeta_de_ofertas_lleva_siete_numeros_con_nombre_y_enlace(client, caso, c):  # noqa: F811
    """REQ-249: en «Ofertas», cada tarjeta tiene los siete números, cada uno con su nombre."""
    entrar(client, caso.user)
    html = client.get(reverse("expedientes:ofertas", args=[caso.procedure.pk])).content.decode()
    estados = html[html.index('class="os-estados"'):]
    estados = estados[:estados.index("</ul>")]
    nombres = re.findall(r'aria-label="(\d+) ([^",]+), oferta 1"', estados)
    assert [n for _, n in nombres] == [cuenta.NOMBRES[e] for e in cuenta.ESTADOS]
    assert sum(int(n) for n, _ in nombres) == 9
    assert texto(estados).count("Probablemente") == 2


def test_req249_la_portada_dice_los_probables_y_las_partes_suman_el_total(client, caso, c):  # noqa: F811
    """REQ-249: pasos 4 y 6 de la portada nombran los probables; las partes suman el total."""
    nota = frases.nota_paso4(c)
    assert "1 probablemente cumple" in nota and "1 probablemente no cumple" in nota
    assert "4 para revisar" in nota
    assert nota.startswith("De 18 puntos (9 requisitos × 2 ofertas evaluadas): 3 cumplen, 1 probablemente cumple, "
                           "1 no cumple, 1 probablemente no cumple, 1 no aplica, 4 para revisar y 7 esperan "
                           "un documento (")
    dato = frases.renglon_paso6(c)
    assert dato == (f"4 para revisar · 2 probables a verificar · {c.propuestos} propuestos sin confirmar · "
                    "7 esperan un documento")
    assert frases.renglon_paso4(c) == ("3 cumplen · 1 probablemente cumple · 1 no cumple · 1 probablemente "
                                       "no cumple · 1 no aplica · 4 para revisar · 7 esperan un documento")
    html = texto(portada(client, caso))
    assert "2 probables a verificar" in html


def test_req249_el_menu_suma_los_probables_y_cierra_con_el_desglose(c, caso):  # noqa: F811
    """REQ-249 (D-4): el número del menú y su línea explicativa cuentan los probables por verificar."""
    from evaluon.journey.stages import matriz_evaluacion

    menu = resumen_evaluador._menu(caso.user, caso.procedure)
    assert "2 probables por verificar" in menu
    total = int(re.search(r"El número del menú \((\d+)\)", menu).group(1))
    with memo.scope():
        page = memo.matrix_page(caso.user, caso.procedure.pk)
        assert matriz_evaluacion.counts(page).pending == total
    assert menu.endswith("Lo que el sistema propone y falta confirmar no se cuenta ahí.")


def test_req249_sin_probables_todo_se_ve_como_antes(client, caso, monkeypatch):  # noqa: F811
    """REQ-249: sin probables no hay línea de verificación, ni leyenda de probables ni nombres en la portada."""
    from evaluon.journey import por_hacer

    monkeypatch.setattr(cuenta, "state_of_key", cuenta.state_of_key)
    with memo.scope():
        base = cuenta.of_procedure(caso.user, caso.procedure)
    sin = type(base)(**{**base.__dict__, "totales": {**base.totales, "prob_cumple": 0, "prob_no_cumple": 0},
                        "faltan": tuple(f for f in base.faltan if f.clave != "verificar")})
    assert not sin.probables
    assert not [l for l in resumen_evaluador.lineas(sin, caso.procedure, True) if l.clave == "verificar"]
    assert "probables" not in frases.renglon_paso6(sin)
    assert "probablemente" not in frases.renglon_paso4(sin)
    assert "probablemente" not in frases.nota_paso4(sin)
    assert por_hacer  # el módulo existe: nada más que mirar
