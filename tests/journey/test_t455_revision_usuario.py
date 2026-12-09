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

