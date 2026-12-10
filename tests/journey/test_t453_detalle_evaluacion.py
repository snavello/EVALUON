"""Los detalles de «Evaluación y dictamen» dicen lo mismo que el resumen (feature 031, T-453; REQ-225,
REQ-226, REQ-231): «Orden económico total», «Resultado por oferta» y «Por hacer» toman sus números de la
cuenta única (`journey/cuenta.py`), con los mismos cinco nombres. Procedimiento INVENTADO de
`test_por_hacer` (P4)."""

import re
from io import StringIO

import pytest
from django.core.management import call_command
from django.core.management.base import CommandError
from django.urls import reverse

from evaluon.journey import cuenta, detalle_evaluacion, memo, resumen_evaluador
from evaluon.journey.proceso import frases
from tests.journey.proceso.test_portada import entrar
from tests.journey.test_por_hacer import caso  # noqa: F401 - fixture del procedimiento inventado

pytestmark = pytest.mark.django_db


def evaluacion(client, caso):  # noqa: F811
    entrar(client, caso.user)
    respuesta = client.get(reverse("expedientes:evaluacion", args=[caso.procedure.pk]))
    assert respuesta.status_code == 200
    return respuesta.content.decode()


def texto(html):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html)).strip()


def cuenta_de(caso):  # noqa: F811
    with memo.scope():
        return cuenta.of_procedure(caso.user, caso.procedure)


def bloque(html, ident):
    inicio = html.index(f'id="{ident}"')
    return html[inicio:html.index("</section>", inicio) if ident.startswith("ph-") else None]


def test_req225_el_orden_economico_dice_los_para_revisar_de_la_cuenta(client, caso):  # noqa: F811
    """REQ-225: la situación de cada oferta en «Orden económico total» dice sus para revisar (sin la
    hoja de compliance, que espera un documento)."""
    c = cuenta_de(caso)
    html = evaluacion(client, caso)
    orden = html[html.index('id="s4-resultado"'):]
    for o in c.ofertas:
        assert o.n("espera"), "el caso tiene puntos que esperan un documento"
        fila = re.search(rf"{o.numero} · Oferente [^<]*</th>(.*?)</tr>", orden, re.S)
        situacion = texto(fila.group(1))
        assert f"{o.n('revisar')} para revisar" in situacion
        mezcla = o.n("revisar") + o.n("espera")
        assert f"{mezcla} para revisar" not in situacion


def test_req225_resultado_por_oferta_es_la_tabla_de_siete_estados(client, caso):  # noqa: F811
    """REQ-225: «Resultado por oferta» tiene los siete estados, sin las columnas viejas, y sus números
    son los de la cuenta, por oferta y en total."""
    c = cuenta_de(caso)
    html = evaluacion(client, caso)
    tabla = html[html.index('data-pieza="tabla-estados"'):]
    tabla = tabla[:tabla.index("</table>")]
    cabeza = texto(tabla[tabla.index("<thead>"):tabla.index("</thead>")])
    assert cabeza == ("Oferta Cumple Probablemente cumple No cumple Probablemente no cumple No aplica "
                      "Para revisar Espera un documento")
    for viejo in ("Por decidir", "Decididos", "Sin resultado", "Espera el informe técnico",
                  "Probablemente cumple, a verificar", "Se resuelve con una consulta externa"):
        assert viejo not in tabla
    vistos = {(o, nombre): int(n) for n, nombre, o in re.findall(
        r'aria-label="(\d+) ([^",]+), oferta (\d+)"', tabla)}
    for o in c.ofertas:
        for e in cuenta.ESTADOS:
            assert vistos[(str(o.numero), cuenta.NOMBRES[e])] == o.n(e)
    totales = {nombre: int(n) for n, nombre in re.findall(
        r'aria-label="(\d+) ([^",]+), todas las ofertas"', tabla)}
    assert totales == {cuenta.NOMBRES[e]: c.totales[e] for e in cuenta.ESTADOS}


def test_req225_las_causas_se_agrupan_bajo_su_estado_y_suman(client, caso):  # noqa: F811
    """REQ-225: «Para revisar N: …» y «Espera un documento N: …» suman N por oferta."""
    c = cuenta_de(caso)
    aclaraciones = detalle_evaluacion.aclaraciones(c)
    assert aclaraciones
    for de_oferta in aclaraciones:
        for a in de_oferta.aclaraciones:
            assert a.n == c.oferta(de_oferta.numero).n(a.estado)
            assert sum(int(t.split(" ", 1)[0]) for t in a.causas) == a.n
    html = texto(evaluacion(client, caso))
    assert "Espera un documento" in html and re.search(r"Para revisar \d+: \d+ ", html)


def test_req226_por_hacer_son_las_lineas_de_que_falta_para_dictaminar(client, caso):  # noqa: F811
    """REQ-226, REQ-231: «Por hacer» muestra las mismas líneas (número, título, aclaración y enlace) que
    «Qué falta para dictaminar», una sola vez la descomposición de los para revisar, y ningún nombre viejo."""
    c = cuenta_de(caso)
    html = evaluacion(client, caso)
    ph = html[html.index('id="ph-puntos"'):]
    ph = ph[:ph.index("</section>")]
    for linea in resumen_evaluador.lineas(c, caso.procedure, True):
        assert re.search(rf'<li data-falta="{linea.clave}">\s*<span class="rv-n[^"]*">{linea.n}</span>', ph)
        assert linea.titulo in ph and linea.detalle in ph
        assert linea.url.replace("&", "&amp;") in ph
    causas = texto(re.search(r'id="ph-causas">(.*?)</p>', ph, re.S).group(1))
    assert causas == frases.nota_revisar(c)
    assert sum(int(n) for n in re.findall(r"(?:^|, | y | son )(\d+) ", causas)) == c.para_revisar
    for viejo in ("sin confirmar ·", "«cumple» sin confirmar", "«no aplica» sin confirmar",
                  "con una pregunta del sistema", "se resuelven con una consulta externa"):
        assert viejo not in ph
    assert f"= {sum(c.totales.values())} punto" in texto(html)


def test_req226_no_queda_por_decidir_referido_a_puntos(client, caso):  # noqa: F811
    """REQ-226: en «Evaluación y dictamen» ningún punto está «por decidir»; las observaciones y las
    subsanaciones pueden estarlo."""
    html = evaluacion(client, caso)
    for frase in re.findall(r"[^.<>]{0,40}por decidir[^.<>]{0,30}", texto(html)):
        assert re.search(r"observaci|subsanaci", frase, re.I), frase
    assert "Solo los puntos por decidir" not in html


def test_req226_el_filtro_de_la_propuesta_se_nombra_con_los_estados(client, caso):  # noqa: F811
    from evaluon.journey.temas import s4_propuesta

    nombre = dict(s4_propuesta.SHOW_OPTIONS)["sin-decidir"]
    assert "por decidir" not in nombre and "para revisar" in nombre and "esperan un documento" in nombre


def test_req226_los_pendientes_de_la_matriz_no_mezclan_la_hoja_con_para_revisar(caso):  # noqa: F811
    """REQ-226: el detalle de la etapa dice los para revisar de la cuenta y la hoja como «espera un
    documento»; el número por hacer (el del menú) no cambia."""
    from evaluon.journey.stages import matriz_evaluacion

    c = cuenta_de(caso)
    with memo.scope():
        etapa = matriz_evaluacion.compute(caso.user, caso.procedure)
    assert "para revisar" in etapa.detail
    assert "la hoja de compliance)" in etapa.detail and "esperan la hoja" not in etapa.detail
    assert "por decidir" not in etapa.detail.replace("observaciones por decidir", "") \
        .replace("observación por decidir", "")


def _controlar(caso):  # noqa: F811
    salida = StringIO()
    try:
        call_command("controlar_numeros", str(caso.procedure.pk), "--usuario", caso.user.username,
                     stdout=salida)
    except CommandError:
        return salida.getvalue(), True
    return salida.getvalue(), False


def test_el_comando_controla_los_detalles_de_la_evaluacion(caso):  # noqa: F811
    """REQ-231: el comando compara los detalles de «Evaluación y dictamen» contra la cuenta."""
    salida, fallo = _controlar(caso)
    assert not fallo and [l for l in salida.splitlines() if "DIFERENCIA" in l] == []
    c = cuenta_de(caso)
    assert f"Orden económico, oferta 1: Para revisar: {c.oferta(1).n('revisar')} · " in salida
    assert "Resultado por oferta, Todas las ofertas: Para revisar (la lista abre)" in salida
    assert f"Por hacer: revisar: {c.para_revisar} · filas del detalle: {c.para_revisar} · coincide" in salida
    assert "Por hacer: causas de los para revisar" in salida


def test_el_comando_detecta_un_para_revisar_distinto_en_el_orden_economico(caso, monkeypatch):  # noqa: F811
    """REQ-231: si el orden económico vuelve a mezclar la hoja con los para revisar, el comando falla."""
    from evaluon.journey.temas import s4_descartes

    original = s4_descartes._situation
    monkeypatch.setattr(s4_descartes, "_situation",
                        lambda units, n, *resto: original(units, n + 1, *resto))
    salida, fallo = _controlar(caso)
    assert fallo and "Orden económico, oferta 1: Para revisar" in salida
    assert "DIFERENCIA" in salida


def test_el_comando_detecta_una_linea_de_por_hacer_con_otro_numero(caso, monkeypatch):  # noqa: F811
    """REQ-231: si «Por hacer» dice otro número que la cuenta, el comando lo marca."""
    original = resumen_evaluador.lineas

    def torcida(*args):
        return tuple(l.__class__(**{**l.__dict__, "n": l.n + 5}) if l.clave == "revisar" else l
                     for l in original(*args))

    monkeypatch.setattr(resumen_evaluador, "lineas", torcida)
    salida, fallo = _controlar(caso)
    assert fallo
    assert any("Por hacer: revisar" in l and "DIFERENCIA" in l for l in salida.splitlines())


def test_sin_ofertas_nada_se_rompe(client, procedure, evaluator_user):
    """El detalle y el comando sobre un procedimiento sin ofertas ni evaluación: sin error y sin números
    inventados."""
    entrar(client, evaluator_user)
    respuesta = client.get(reverse("expedientes:evaluacion", args=[procedure.pk]))
    assert respuesta.status_code == 200
    salida = StringIO()
    call_command("controlar_numeros", str(procedure.pk), "--usuario", evaluator_user.username,
                 stdout=salida)
    assert "DIFERENCIA" not in salida.getvalue()
    with memo.scope():
        c = cuenta.of_procedure(evaluator_user, procedure)
        assert detalle_evaluacion.aclaraciones(c) == ()
        assert detalle_evaluacion.resultado_por_oferta(c, procedure)["filas"] == ()
