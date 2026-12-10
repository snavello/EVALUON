"""Los dos probables en las pantallas de detalle, los mosaicos y las donas (feature 034, T-495; REQ-249).

Material INVENTADO (P4): el caso de `test_t492_siete_estados` (18 puntos; Oferta 1 con un «Probablemente
cumple» y un «Probablemente no cumple»; Oferta 2 sin probables)."""

import re

import pytest
from django.urls import reverse

from evaluon.journey import cuenta, memo, por_hacer
from evaluon.journey.tablero import charts, ingreso
from evaluon.journey.temas import s4_descartes, s4_preguntas, s4_propuesta
from tests.accounts.test_session import TEST_PASSWORD
from tests.journey.test_t492_siete_estados import c, caso  # noqa: F401  (fixtures)

pytestmark = pytest.mark.django_db


def _pagina(client, caso):
    assert client.login(username=caso.user.username, password=TEST_PASSWORD)
    response = client.get(reverse("expedientes:evaluacion", args=[caso.procedure.pk]))
    assert response.status_code == 200
    return response.content.decode()


# --- Las donas -----------------------------------------------------------------------------------


def test_req249_la_dona_dibuja_un_sector_para_cada_probable_con_su_tono_y_su_rotulo():
    """REQ-249: cada probable es un sector propio (`g-okp` / `g-nop`) con su nombre en la leyenda, y la
    suma de los sectores es el total."""
    dona = charts.Donuts(uid="d", title="Resultado", items=[
        charts.DonutItem("Of. 1", ok=3, no=1, pc=2, pn=1, ne=1, pe=2)])
    assert {"g-okp", "g-nop"} <= charts.CLASSES
    tonos = [a["tone"] for a in dona.geometry[0]["arcs"]]
    assert tonos.count("okp") == 1 and tonos.count("nop") == 1
    leyenda = {l["name"]: l["tone"] for l in dona.legend}
    assert leyenda["Probablemente cumple"] == "okp" and leyenda["Probablemente no cumple"] == "nop"
    assert dona.items[0].total == 10 and dona.items[0].counts["pc"] == 2
    assert "2 probablemente cumple" in dona.description.lower()
    assert "1 probablemente no cumple" in dona.description.lower()


def test_req249_sin_probables_la_dona_no_dibuja_sectores_de_probables():
    """REQ-249: sin probables todo se ve como antes (ningún arco `okp` ni `nop`)."""
    dona = charts.Donuts(uid="d", title="Resultado", items=[charts.DonutItem("Of. 1", ok=5, no=1, pe=2)])
    tonos = {a["tone"] for a in dona.geometry[0]["arcs"]}
    assert not tonos & {"okp", "nop"}


def test_req249_las_donas_de_cada_oferta_suman_los_puntos_de_la_cuenta(caso, c):  # noqa: F811
    """REQ-249: la suma de los sectores de cada oferta es su total de la cuenta menos «No aplica» (que no
    se cuenta en la dona), en el tablero de la propuesta y en el del primer panel."""
    with memo.scope():
        cifras = s4_propuesta.figures_of(memo.matrix_page(caso.user, caso.procedure.pk))
        panel = ingreso.evaluation(caso.user, caso.procedure).donuts
    for donas in ([charts.DonutItem(o.label, ok=o.ok, no=o.no, ne=o.ne, cs=o.cs, fd=o.fd, pc=o.pc,
                                    pn=o.pn, ei=o.ei, df=o.df, nse=o.nse, pe=o.pe)
                   for o in cifras.offers], panel):
        for item, oferta in zip(donas, c.ofertas):
            assert item.total == oferta.total - oferta.n(cuenta.NO_APLICA)
            assert item.counts["pc"] == oferta.n(cuenta.PROB_CUMPLE)
            assert item.counts["pn"] == oferta.n(cuenta.PROB_NO_CUMPLE)


# --- Los mosaicos --------------------------------------------------------------------------------


def test_req249_los_mosaicos_cuentan_los_probables_aparte_y_todo_suma(caso, c):  # noqa: F811
    """REQ-249: los mosaicos de «Probablemente cumple» y «Probablemente no cumple» cuentan sus puntos, con su
    tono; los mosaicos de cada causa suman los puntos de la cuenta (menos «No aplica»)."""
    with memo.scope():
        mosaicos = {t.key: t for t in s4_propuesta.tiles(caso.user, caso.procedure, None)}
    assert mosaicos["probablementecumple"].title == "Probablemente cumple"
    assert mosaicos["probablementecumple"].big == c.totales[cuenta.PROB_CUMPLE] == 1
    assert mosaicos["probablementecumple"].accent == "okp"
    assert mosaicos["probablementenocumple"].title == "Probablemente no cumple"
    assert mosaicos["probablementenocumple"].big == c.totales[cuenta.PROB_NO_CUMPLE] == 1
    assert mosaicos["probablementenocumple"].accent == "nop"
    assert "Para revisar" not in mosaicos["probablementecumple"].title
    # Cada mosaico de causa cuenta los puntos de esa causa en la cuenta única; los probables no se suman a
    # ninguna otra.
    causas = {t.key: t.big for t in mosaicos.values() if t.key not in ("resultado", "tipo")}
    esperados = sum(1 for p in c.puntos if p.causa in (por_hacer.NO, *por_hacer.SIN_DETERMINAR))
    assert sum(causas.values()) == esperados
    assert causas["probablementecumple"] + causas["probablementenocumple"] == c.probables


# --- La pantalla de detalle de la propuesta --------------------------------------------------------


def test_req249_el_resumen_del_detalle_nombra_los_dos_probables(client, caso, c):  # noqa: F811
    """REQ-249: la línea de totales dice «Probablemente cumple 1» y «Probablemente no cumple 1», aparte de
    «Para revisar»; el total de puntos es el de la cuenta."""
    html = _pagina(client, caso)
    resumen = html[html.index('id="e-resumen"'):]
    resumen = resumen[:resumen.index("</div>")]
    assert "Probablemente cumple <b>1</b>" in resumen
    assert "Probablemente no cumple <b>1</b>" in resumen
    assert f"Para revisar <b>{c.para_revisar}</b>" in resumen
    assert f"Puntos <b>{sum(c.totales.values())}</b>" in resumen


def test_req249_la_tabla_dibuja_cada_probable_con_su_nombre_y_su_icono(client, caso):  # noqa: F811
    """REQ-249: en la tabla por requisito y oferta el probable lleva su nombre y su marca, no la del «?»
    de «Para revisar»; la leyenda los nombra."""
    html = _pagina(client, caso)
    tabla = html[html.index('id="t-eval"'):]
    assert 'aria-label="Probablemente cumple"' in tabla and 'href="#i-prob-cumple"' in tabla
    assert 'aria-label="Probablemente no cumple"' in tabla and 'href="#i-prob-nocumple"' in tabla
    assert re.search(r'class="est prob-cumple"[^>]*aria-label="Probablemente cumple"', tabla)
    assert 'id="i-prob-cumple"' in html and 'id="i-prob-nocumple"' in html


# --- La ficha en la lista y la situación por oferta ------------------------------------------------


def test_req249_la_tarjeta_de_un_probable_lleva_su_icono_y_su_caja(caso, c):  # noqa: F811
    """REQ-249: la tarjeta de un probable ya no se ve como «Para revisar»: su ícono y su caja son propios."""
    from evaluon.journey import memo as _memo

    with _memo.scope():
        page = _memo.matrix_page(caso.user, caso.procedure.pk)
        puntos = cuenta.filas(cuenta.of_procedure(caso.user, caso.procedure), estado=cuenta.PROBABLES)
        tarjetas = s4_preguntas.fichas_de(caso.user, caso.procedure, page, puntos)
    visto = {t.punto.estado: (t.ficha.icon, t.ficha.opinion.css if t.ficha.opinion else None,
                              t.ficha.name) for t in tarjetas}
    assert visto["prob_cumple"][0] == "prob-cumple" and visto["prob_cumple"][1] == "r-prob-cumple"
    assert visto["prob_no_cumple"][0] == "prob-nocumple"
    assert visto["prob_no_cumple"][1] == "r-prob-nocumple"
    assert visto["prob_cumple"][2].startswith("Probablemente cumple")


def test_req249_la_situacion_de_cada_oferta_nombra_sus_probables_aparte_de_para_revisar():
    """REQ-249: la situación de una oferta del orden económico dice cuántos probables tiene, con su nombre,
    antes de «para revisar»; sin probables queda como antes."""
    sit = s4_descartes._situation([], 3, "", (), probables=(1, 2))
    assert sit == "1 probablemente cumple · 2 probablemente no cumplen · 3 para revisar"
    assert s4_descartes._situation([], 0, "", (), probables=(2, 1)) == (
        "2 probablemente cumplen · 1 probablemente no cumple")
    assert s4_descartes._situation([], 3, "", ()) == "3 para revisar"
    assert s4_descartes._situation([], 0, "", ()) == "Sin observaciones"
