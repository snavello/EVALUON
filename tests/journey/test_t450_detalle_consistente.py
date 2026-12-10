"""El detalle del proceso de la portada dice lo mismo que el resumen (feature 031, T-450; REQ-225,
REQ-226, REQ-231): los pasos 4 y 6 y «Qué se puede hacer ahora» toman sus números de la cuenta única
(`journey/cuenta.py`), con los mismos cinco nombres. Procedimiento INVENTADO de `test_por_hacer` (P4)."""

import re
from io import StringIO
from types import SimpleNamespace

import pytest
from django.core.management import call_command
from django.core.management.base import CommandError
from django.urls import reverse

from evaluon.journey import cuenta, memo, resumen_evaluador
from evaluon.journey.proceso import frases
from tests.journey.proceso.test_portada import entrar
from tests.journey.test_por_hacer import caso  # noqa: F401 - fixture del procedimiento inventado

pytestmark = pytest.mark.django_db


def portada(client, caso):  # noqa: F811
    entrar(client, caso.user)
    respuesta = client.get(reverse("expedientes:portada", args=[caso.procedure.pk]))
    assert respuesta.status_code == 200
    return respuesta.content.decode()


def detalle(html):
    """Solo el «Más detalle del proceso»."""
    return html[html.index('id="mas-detalle-proceso"'):]


def texto(html):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html)).strip()


def paso(html, numero):
    inicio = html.index(f'data-paso="{numero}"')
    return html[inicio:html.index("</li>", inicio)]


def cuenta_de(caso):  # noqa: F811
    with memo.scope():
        return cuenta.of_procedure(caso.user, caso.procedure)


def test_req225_el_paso_4_dice_los_estados_de_la_cuenta(client, caso):  # noqa: F811
    """REQ-225: el renglón del paso 4 son los estados con puntos (los dos probables, solo si hay), con los números y los nombres de la cuenta."""
    c = cuenta_de(caso)
    assert c.totales == {"cumple": 3, "prob_cumple": 0, "no_cumple": 1, "prob_no_cumple": 0, "no_aplica": 1,
                         "revisar": 4, "espera": 9}
    dato = texto(re.search(r'<p class="pr-dato">(.*?)</p>', paso(portada(client, caso), 4), re.S).group(1))
    assert dato == "3 cumplen · 1 no cumple · 1 no aplica · 4 para revisar · 9 esperan un documento"


def test_req225_la_oracion_larga_del_paso_4_suma_el_total_y_dice_las_causas_una_vez(client, caso):  # noqa: F811
    """REQ-225: «De N puntos…» suma N; los desgloses (qué documento y qué causa) cierran con su estado."""
    c = cuenta_de(caso)
    nota = texto(re.search(r'<p class="pr-nota">(De \d+ puntos.*?)</p>', paso(portada(client, caso), 4),
                           re.S).group(1))
    total = sum(c.totales.values())
    assert nota.startswith(f"De {total} puntos (9 requisitos × 2 ofertas evaluadas): 3 cumplen, 1 no cumple, "
                           "1 no aplica, 4 para revisar y 9 esperan un documento (")
    desglose = re.search(r"9 esperan un documento \((\d+) el informe técnico, (\d+) la hoja de compliance\)",
                         nota)
    assert sum(int(n) for n in desglose.groups()) == 9
    causas = nota.split("Los 4 para revisar son ")[1]
    assert sum(int(n) for n in re.findall(r"(\d+) ", causas)) == 4
    assert nota.count("Los 4 para revisar son") == 1


def test_req226_el_paso_6_no_cuenta_por_decidir_ni_mezcla_lo_propuesto(client, caso):  # noqa: F811
    """REQ-226: el paso 6 dice los para revisar, los propuestos y los que esperan un documento, con los
    números de la cuenta; no queda «de N puntos decididos»."""
    c = cuenta_de(caso)
    html = portada(client, caso)
    dato = texto(re.search(r'<p class="pr-dato">(.*?)</p>', paso(html, 6), re.S).group(1))
    assert dato == (f"{c.totales['revisar']} para revisar · {c.propuestos} propuestos sin confirmar · "
                    f"{c.totales['espera']} esperan un documento")
    assert "puntos decididos" not in html


def test_req226_no_aparecen_los_numeros_viejos(client, caso):  # noqa: F811
    """REQ-226: ni «Revisar 13» (para revisar + la hoja) ni una cantidad que mezcle lo propuesto."""
    c = cuenta_de(caso)
    viejo = c.totales["revisar"] + c.falta("hoja").cantidad
    html = texto(portada(client, caso))
    assert f"Revisar {viejo} puntos" not in html
    assert f"{c.propuestos + c.totales['revisar'] + c.totales['espera']} puntos" not in html


def _acciones_de(html):
    """`{id: (texto, detalle, href)}` de «Qué se puede hacer ahora»."""
    inicio = html.index('data-pieza="acciones"')
    cuerpo = html[inicio:html.index("</section>", inicio)]
    hallados = {}
    for ident, li in re.findall(r'<li class="pr-accion[^"]*" data-accion="([^"]+)"[^>]*>(.*?)</li>', cuerpo,
                                re.S):
        que = re.search(r'<div class="pr-que"><span>(.*?)</span>', li, re.S).group(1)
        det = re.search(r'<small class="pr-detalle">(.*?)</small>', li, re.S)
        href = re.search(r'href="([^"]*)"', li)
        hallados[ident] = (texto(que), texto(det.group(1)) if det else "", href.group(1) if href else "")
    return hallados


def test_req231_que_se_puede_hacer_ahora_dice_lo_mismo_que_que_falta(client, caso):  # noqa: F811
    """REQ-231: cada línea de «Qué falta para dictaminar» está en «Qué se puede hacer ahora» con su mismo
    número, sus mismas palabras (título y aclaración) y su mismo enlace."""
    c = cuenta_de(caso)
    html = portada(client, caso)
    lineas = resumen_evaluador.lineas(c, caso.procedure, True)
    assert {l.clave for l in lineas} >= {"informe", "hoja", "revisar", "propuestos"}
    acciones = _acciones_de(html)
    for l in lineas:
        # «Revisar N puntos» es la acción de siempre del paso 6; las demás dicen el título de la línea.
        dicho = f"Revisar {l.n} puntos" if l.clave == "revisar" else f"{l.n} · {l.titulo}"
        igual = [v for v in acciones.values() if v[0] == dicho]
        assert igual, f"falta la línea de {l.clave}"
        assert igual[0][1] == l.detalle and igual[0][2] == l.url.replace("&", "&amp;")


def test_req231_el_enlace_de_revisar_abre_una_lista_del_mismo_tamano(client, caso):  # noqa: F811
    """REQ-231: «Revisar» lleva al filtro «Para revisar» y la lista tiene exactamente ese número."""
    c = cuenta_de(caso)
    dicho, _, href = _acciones_de(portada(client, caso))["6-pendiente-decidir"]
    numero = int(re.search(r"(\d+)", dicho).group(1))
    assert numero == c.totales["revisar"]
    assert "pendiente" not in href and "estado=revisar" in href
    assert len(cuenta.filas(c, None, "revisar")) == numero


def test_req231_los_propuestos_tienen_su_linea_con_su_enlace(client, caso):  # noqa: F811
    c = cuenta_de(caso)
    n, _, href = _acciones_de(portada(client, caso))["6-pendiente-propuestos"]
    assert n.startswith(f"{c.propuestos} · Confirmar lo que el sistema propone")
    assert len(cuenta.filas(c, None, "propuestos")) == c.propuestos and "estado=propuestos" in href


def test_req231_cada_linea_dice_a_que_paso_pertenece(client, caso):  # noqa: F811
    cuerpo = detalle(portada(client, caso))
    cuerpo = cuerpo[cuerpo.index('data-pieza="acciones"'):]
    assert "Paso 4 · Cumplimiento de ofertas (matriz)" in cuerpo
    assert "Paso 6 · Evaluación Comisión" in cuerpo


def test_encabezado_dice_pasos_y_no_muestra_ceros(client, caso):  # noqa: F811
    """El encabezado: «2 ofertas · 7 pasos: X hechos, Y en curso» (los sin empezar solo si los hay)."""
    html = portada(client, caso)
    sub = texto(re.search(r'<p class="pr-sub">(.*?)</p>', html, re.S).group(1))
    assert re.search(r"2 ofertas · 7 pasos: \d+ hechos?, \d+ en curso", sub)
    assert "0 sin empezar" not in sub


def test_el_comando_controla_el_detalle_del_proceso(caso):  # noqa: F811
    """REQ-231: el comando compara los números del detalle del proceso contra la cuenta."""
    salida = StringIO()
    call_command("controlar_numeros", str(caso.procedure.pk), "--usuario", caso.user.username,
                 stdout=salida)
    texto_ = salida.getvalue()
    assert [l for l in texto_.splitlines() if "DIFERENCIA" in l] == []
    assert "0 diferencias" in texto_
    assert "Paso 4: Para revisar: 4 · filas del detalle: 4 · coincide" in texto_
    assert "Paso 6: Espera un documento: 9 · filas del detalle: 9 · coincide" in texto_
    assert "Qué se puede hacer ahora: revisar (el enlace abre): 4 · filas del detalle: 4" in texto_


def test_el_comando_detecta_un_numero_del_detalle_que_no_es_el_de_la_cuenta(caso, monkeypatch):  # noqa: F811
    """REQ-231: si el paso 4 dice otro número, el comando termina con error."""
    monkeypatch.setattr(
        frases, "renglon_paso4",
        lambda c: "3 cumplen · 1 no cumple · 1 no aplica · 5 para revisar · 9 esperan un documento")
    salida = StringIO()
    with pytest.raises(CommandError):
        call_command("controlar_numeros", str(caso.procedure.pk), "--usuario", caso.user.username,
                     stdout=salida)
    assert "Paso 4: Para revisar: 5 · filas del detalle: 4 · DIFERENCIA" in salida.getvalue()


def test_el_comando_detecta_una_linea_de_ahora_con_otro_numero(caso, monkeypatch):  # noqa: F811
    """REQ-231: si «Qué se puede hacer ahora» dice 29 donde la cuenta dice 4, el comando lo marca."""
    from evaluon.journey.proceso import acciones

    original = acciones._de_la_linea

    def vieja(linea, anterior):
        accion = original(linea, anterior)
        if linea.clave == "revisar":
            accion.texto = "Revisar 29 puntos"
        return accion

    monkeypatch.setattr(acciones, "_de_la_linea", vieja)
    salida = StringIO()
    with pytest.raises(CommandError):
        call_command("controlar_numeros", str(caso.procedure.pk), "--usuario", caso.user.username,
                     stdout=salida)
    assert "Qué se puede hacer ahora: revisar: 29 · filas del detalle: 4 · DIFERENCIA" in salida.getvalue()


def test_la_nota_del_paso_4_suma_con_cualquier_reparto():
    """REQ-225: los números de la oración suman el total; cada parte aparece solo si no es cero (salvo
    «cumplen»)."""
    def armar(ok, no, na, revisar, esp, df):
        puntos = ([SimpleNamespace(estado="revisar", causa="ne")] * revisar
                  + [SimpleNamespace(estado="espera", causa="esp")] * esp
                  + [SimpleNamespace(estado="espera", causa="df")] * df)
        totales = {"cumple": ok, "prob_cumple": 0, "no_cumple": no, "prob_no_cumple": 0, "no_aplica": na,
                   "revisar": revisar, "espera": esp + df}
        return SimpleNamespace(totales=totales, puntos=puntos, ofertas_evaluadas=1,
                               requisitos=SimpleNamespace(se_evaluan=sum(totales.values())))

    for dado in (armar(3, 1, 0, 2, 3, 0), armar(1, 0, 0, 0, 0, 0), armar(0, 0, 2, 0, 7, 1),
                 armar(4, 1, 1, 1, 2, 2)):
        nota = frases.nota_paso4(dado)
        total = int(re.match(r"De (\d+)", nota).group(1))
        assert total == sum(dado.totales.values())
        reparto = nota.split("): ")[1].split(". ")[0]
        principales = re.findall(
            r"(\d+) (?:cumplen?|no cumplen?|no aplican?|para revisar|esperan? un documento)", reparto)
        assert sum(int(n) for n in principales) == total
    assert "no aplica" not in frases.nota_paso4(armar(1, 1, 0, 1, 1, 0))
    assert frases.nota_paso4(None) == ""
