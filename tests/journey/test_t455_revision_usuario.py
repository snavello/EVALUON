"""T-455 (feature 031, REQ-225 a REQ-232): correcciones de presentación de una revisión hecha como
usuario sobre un procedimiento con varias ofertas. Procedimiento INVENTADO de `test_por_hacer` (P4)."""

import re
from io import StringIO

import pytest
from django.core.management import call_command
from django.urls import reverse

from evaluon.journey import cuenta, memo, por_hacer
from tests.journey.proceso.test_portada import entrar
from tests.journey.test_por_hacer import caso, caso_completo  # noqa: F401 - procedimientos inventados

pytestmark = pytest.mark.django_db


def texto(html):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html)).strip()


def pagina(client, caso, nombre, query="", **kw):  # noqa: F811
    entrar(client, caso.user)
    url = reverse(f"expedientes:{nombre}", args=[caso.procedure.pk]) + query
    respuesta = client.get(url)
    assert respuesta.status_code == 200
    return respuesta.content.decode()


def cuenta_de(caso):  # noqa: F811
    with memo.scope():
        return cuenta.of_procedure(caso.user, caso.procedure)


# --- 1 · La hoja de compliance por oferta -------------------------------------------------------------


def test_req231_la_hoja_dice_por_oferta_que_puntos_esperan_de_verdad(client, caso):  # noqa: F811
    """REQ-231: el detalle de cada oferta dice cuántos y cuáles puntos esperan su hoja, no el total de
    requisitos externos del procedimiento."""
    c = cuenta_de(caso)
    vistos = set()
    for o in c.ofertas:
        esperan = sorted({p.requisito.number for p in o.puntos if p.causa == por_hacer.DF})
        assert esperan, "el caso tiene puntos que esperan la hoja"
        html = texto(pagina(client, caso, "ofertas", f"?oferta={o.oferta.pk}"))
        frase = ("1 punto espera" if len(esperan) == 1 else f"{len(esperan)} puntos esperan")
        cuales = ", ".join(f"requisito {n}" for n in esperan)
        assert f"{frase} esta hoja ({cuales})" in html
        assert "requisitos externos esperan" not in html
        vistos.add(tuple(esperan))
    assert len(vistos) > 1, "las ofertas del caso esperan puntos distintos"


def test_req231_el_comando_controla_los_que_esperan_la_hoja(caso, monkeypatch):  # noqa: F811
    """REQ-231: el comando compara los puntos que esperan la hoja con el listado, y detecta una
    diferencia sembrada."""
    from evaluon.journey.temas import s3_ofertas

    salida = StringIO()
    call_command("controlar_numeros", str(caso.procedure.pk), "--usuario", caso.user.username,
                 stdout=salida)
    assert "requisitos que esperan la hoja" in salida.getvalue()
    assert "0 diferencias" in salida.getvalue()
    monkeypatch.setattr(s3_ofertas, "externals_of", lambda *a: ((1, 2, 3, 4, 5, 6, 7), 0))
    salida = StringIO()
    with pytest.raises(Exception):
        call_command("controlar_numeros", str(caso.procedure.pk), "--usuario", caso.user.username,
                     stdout=salida)
    assert "requisitos que esperan la hoja" in salida.getvalue() and "DIFERENCIA" in salida.getvalue()


# --- 2 · «Todas evaluadas» ------------------------------------------------------------------------------


def test_req227_la_oferta_leida_no_se_dice_evaluada(client, caso):  # noqa: F811
    """REQ-227: «Qué hay cargado» dice que el sistema ya las leyó y opinó, no que están evaluadas."""
    html = texto(pagina(client, caso, "evaluacion"))
    assert "Todas leídas, con la opinión del sistema" in html
    assert "Todas evaluadas" not in html


def test_req227_con_una_oferta_sin_evaluar_lo_dice(caso_completo):  # noqa: F811
    """REQ-227: la variante cuando falta alguna oferta."""
    from evaluon.journey import resumen_evaluador

    c = cuenta_de(caso_completo)
    detalle = resumen_evaluador._cargado(c, c.procedure)[2].detalle
    assert detalle == "2 de 3 leídas, con la opinión del sistema; 1 sin evaluar"


# --- 4 · Propuestas que parecen decisiones --------------------------------------------------------------


def test_req226_la_tabla_separa_lo_confirmado_de_lo_propuesto(client, caso):  # noqa: F811
    """REQ-226: debajo de la tabla, una línea destacada con los confirmados y los propuestos de «Cumple»,
    «No cumple» y «No aplica», con el enlace a los propuestos; en el resumen y en el detalle."""
    c = cuenta_de(caso)
    total = sum(c.totales[e] for e in ("cumple", "no_cumple", "no_aplica"))
    assert c.propuestos and total > c.propuestos
    esperada = (f"De esos {total} «Cumple», «No cumple» y «No aplica», la Comisión confirmó "
                f"{total - c.propuestos}; {c.propuestos} ")
    html = pagina(client, caso, "evaluacion")
    assert html.count('data-pieza="confirmacion"') == 2  # el resumen y «Resultado por oferta»
    assert esperada in texto(html)
    enlace = re.search(r'<p class="rv-confirma"[^>]*>.*?<a href="([^"]+)">', html, re.S).group(1)
    assert "estado=propuestos" in enlace
    cantidad = len(cuenta.filas(c, estado=cuenta.PROPUESTOS))
    assert cantidad == c.propuestos


def test_req231_el_comando_controla_confirmados_y_propuestos(caso, monkeypatch):  # noqa: F811
    """REQ-231: el comando compara los dos números de la línea y detecta una diferencia sembrada."""
    from evaluon.journey import resumen_evaluador

    salida = StringIO()
    call_command("controlar_numeros", str(caso.procedure.pk), "--usuario", caso.user.username,
                 stdout=salida)
    assert "Confirmados y propuestos (el resumen): confirmados" in salida.getvalue()
    assert "0 diferencias" in salida.getvalue()
    original = resumen_evaluador.confirmacion

    def torcida(c, procedure):
        conf = original(c, procedure)
        return resumen_evaluador.Confirmacion(conf.total, conf.confirmados + 3, conf.propuestos, conf.url)

    monkeypatch.setattr(resumen_evaluador, "confirmacion", torcida)
    salida = StringIO()
    with pytest.raises(Exception):
        call_command("controlar_numeros", str(caso.procedure.pk), "--usuario", caso.user.username,
                     stdout=salida)
    assert "DIFERENCIA" in salida.getvalue()


# --- 6 · «Informe técnico: falta» en la tarjeta de «Ofertas» -----------------------------------------------


def test_req230_la_tarjeta_sin_informe_ofrece_subirlo_donde_lo_ofrece_que_falta(client, caso):  # noqa: F811
    """REQ-230: «Subir el informe» en la tarjeta, al mismo destino que el botón de «Qué falta para
    dictaminar»."""
    from evaluon.journey import resumen_evaluador

    destino = resumen_evaluador.informe_url(caso.procedure)
    falta = pagina(client, caso, "evaluacion")
    assert re.search(r'data-falta="informe".*?href="%s"' % re.escape(destino), falta, re.S)
    tarjeta = pagina(client, caso, "ofertas")
    assert len(re.findall(r'<a class="btn [^"]*" href="%s">Subir el informe</a>' % re.escape(destino),
                          tarjeta)) == 2  # una por oferta sin informe
