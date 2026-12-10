"""El Cuadro de cumplimiento con la cuenta única de cinco estados (feature 031, T-446; REQ-225, REQ-226,
REQ-231, REQ-232). Procedimiento INVENTADO de `test_por_hacer` (2 ofertas, 9 requisitos, 18 puntos) y el
de `caso_varios_en_curso`; solo datos sintéticos (P4)."""

import re
from decimal import Decimal
from io import StringIO

import pytest
from django.core.management import call_command
from django.urls import reverse

from evaluon.journey import cuenta as cuentas
from evaluon.journey import memo
from evaluon.journey.views import cuadro as vista
from evaluon.portal import models as pm
from tests.journey.proceso.conftest import caso_varios_en_curso  # noqa: F401  (fixture)
from tests.journey.proceso.test_cuadro import entrar, url_de
from tests.journey.test_por_hacer import caso  # noqa: F401  (fixture)

pytestmark = pytest.mark.django_db

SIETE = tuple(cuentas.NOMBRES[e] for e in cuentas.ESTADOS)
CINCO = SIETE  # el nombre quedó de cuando eran cinco; hoy son los siete de la feature 034


def _cuenta(caso):  # noqa: F811
    with memo.scope():
        return cuentas.of_procedure(caso.user, caso.procedure)


def _celdas(response):
    return [c for g in response.context["groups"] for r in g["rows"] for c in r["cells"]]


def test_req225_los_filtros_son_los_numeros_de_la_cuenta(client, caso):  # noqa: F811
    """REQ-225, REQ-226, REQ-249: la primera fila trae «Todos», los siete estados, los propuestos y los
    probables a verificar, con las cantidades de la cuenta (las del resumen del evaluador); «Con puntos
    por decidir» ya no está."""
    entrar(client, caso.user)
    response = client.get(url_de(caso.procedure))
    cuenta = _cuenta(caso)
    chips = {f["texto"]: f["n"] for f in response.context["filtros"]}
    assert list(chips) == ["Todos", *SIETE, "Propuestos por el sistema, sin confirmar",
                           "Probables, a verificar"]
    assert chips["Todos"] == len(cuenta.puntos) == 18
    for estado, nombre in cuentas.NOMBRES.items():
        assert chips[nombre] == cuenta.totales[estado] == len(cuentas.filas(cuenta, estado=estado))
    assert chips["Propuestos por el sistema, sin confirmar"] == cuenta.propuestos
    assert chips["Probables, a verificar"] == cuenta.probables == len(cuentas.filas(cuenta, estado="probables"))
    assert sum(chips[n] for n in SIETE) == chips["Todos"]
    html = response.content.decode()
    assert "Con puntos por decidir" not in html and "por decidir" not in html.lower()
    assert "Todos (18)" in html and f"Para revisar ({cuenta.totales['revisar']})" in html


@pytest.mark.parametrize("estado", ["revisar", "espera"])
def test_req225_la_suma_de_las_causas_es_el_numero_del_estado(client, caso, estado):  # noqa: F811
    """REQ-225, REQ-231: al elegir «Para revisar» o «Espera un documento» aparece la segunda fila; sus
    causas suman el número del estado."""
    entrar(client, caso.user)
    cuenta = _cuenta(caso)
    sin = client.get(url_de(caso.procedure))
    assert sin.context["causas"] == [] and 'aria-label="Filtrar el cuadro por causa"' not in sin.content.decode()
    response = client.get(url_de(caso.procedure, f"?estado={estado}"))
    causas = response.context["causas"]
    assert causas[0]["n"] == cuenta.totales[estado] > 0
    assert sum(c["n"] for c in causas[1:]) == cuenta.totales[estado]
    assert 'aria-label="Filtrar el cuadro por causa"' in response.content.decode()
    for c in causas[1:]:  # cada causa deja las celdas de su número
        propia = client.get(url_de(caso.procedure, f"?estado={estado}&causa={c['clave']}"))
        assert sum(1 for x in _celdas(propia) if x["coincide"]) == c["n"]


def test_req225_cada_celda_dice_uno_de_los_cinco_nombres_y_nunca_por_decidir(client, caso):  # noqa: F811
    """REQ-225, REQ-226: el nombre del estado y, debajo, la causa, «propuesto por el sistema, sin
    confirmar» o «confirmado por la Comisión»."""
    entrar(client, caso.user)
    response = client.get(url_de(caso.procedure))
    celdas = _celdas(response)
    assert len(celdas) == 18
    for c in celdas:
        assert c["text"] in CINCO
    html = response.content.decode()
    assert "por decidir" not in html.lower()
    for g in response.context["groups"]:
        for r in g["rows"]:
            for c, oferta in zip(r["cells"], response.context["columns"]):
                assert c["text"] == cuentas.NOMBRES[c["estado"]]
                if c["estado"] in (cuentas.REVISAR, cuentas.ESPERA):
                    assert c["nota"]  # la causa, escrita debajo del nombre
                elif c["unconfirmed"]:
                    assert c["nota"] == "propuesto por el sistema, sin confirmar"
    assert any(c["nota"] == "propuesto por el sistema, sin confirmar" for c in celdas)


def test_req225_la_suma_de_los_grupos_son_los_requisitos_que_se_evaluan(client, caso):  # noqa: F811
    """REQ-225: cada encabezado de grupo dice la cantidad de filas del grupo y la suma es la de la cuenta."""
    entrar(client, caso.user)
    response = client.get(url_de(caso.procedure))
    cuenta = _cuenta(caso)
    grupos = response.context["groups"]
    assert [g["total"] for g in grupos] == [len(g["rows"]) for g in grupos]
    assert sum(g["total"] for g in grupos) == cuenta.requisitos.se_evaluan
    html = response.content.decode()
    encabezados = [int(n) for n in re.findall(r'class="cu-gl">[^·<]+· (?:\d+ de )?(\d+) requisito', html)]
    assert sum(encabezados) == cuenta.requisitos.se_evaluan


def test_req225_con_filtro_el_grupo_dice_cuantos_de_cuantos(client, caso):  # noqa: F811
    """REQ-225: con un filtro, el encabezado dice «N de M requisitos» y M sigue sumando los que se evalúan."""
    entrar(client, caso.user)
    response = client.get(url_de(caso.procedure, "?estado=no_cumple"))
    html = response.content.decode()
    assert re.search(r'class="cu-gl">[^·<]+· \d+ de \d+ requisito', html)
    assert sum(g["total"] for g in response.context["groups"]) <= _cuenta(caso).requisitos.se_evaluan


def test_req225_una_linea_dice_los_requisitos_que_no_se_evaluan(client, caso, monkeypatch):  # noqa: F811
    """REQ-225: si la matriz tiene requisitos que no se evalúan contra las ofertas, una línea al pie lo
    dice con su cantidad; si no hay, no hay línea."""
    entrar(client, caso.user)
    original = cuentas.of_procedure
    assert "no se evalúan contra las ofertas" not in client.get(url_de(caso.procedure)).content.decode()

    def con_dos(user, procedure):
        c = original(user, procedure)
        from dataclasses import replace
        return replace(c, requisitos=replace(c.requisitos, total=c.requisitos.se_evaluan + 2))

    monkeypatch.setattr(cuentas, "of_procedure", con_dos)
    html = client.get(url_de(caso.procedure)).content.decode()
    assert "2 requisitos de la matriz no se evalúan contra las ofertas." in html


def test_req226_las_claves_viejas_se_traducen_al_filtro_nuevo(client, caso):  # noqa: F811
    """REQ-226: los enlaces de antes siguen andando y caen en su equivalente; «Con puntos por decidir»
    (que mezclaba dos cosas) muestra todo; las dos causas que hoy son estados propios (034, REQ-249) van
    a su estado nuevo."""
    entrar(client, caso.user)
    asi = {"a-decidir": ("revisar", ""), "no-cumple": ("no_cumple", ""),
           "espera-informe": ("espera", "espera-informe"), "falta-documento": ("espera", "falta-documento"),
           "probablemente-cumple": ("prob_cumple", ""), "pendiente": ("", ""),
           "todos": ("", ""), "inventado": ("", "")}
    for viejo, (estado, causa) in asi.items():
        activos = [f["clave"] for f in client.get(url_de(caso.procedure, f"?filtro={viejo}"))
                   .context["filtros"] if f["act"]]
        assert activos == ([] if causa else [estado or "todos"]), viejo


def test_req225_el_regreso_de_una_decision_conserva_el_filtro(client, caso_varios_en_curso):  # noqa: F811
    """REQ-154, REQ-225: el panel manda a los formularios el filtro viejo más cercano, y lo desconocido no."""
    caso = caso_varios_en_curso
    entrar(client, caso.user)
    cuenta = _cuenta(caso)
    punto = next(p for p in cuenta.puntos if p.estado == cuentas.REVISAR)
    response = client.get(url_de(caso.procedure, f"?celda={punto.oferta.pk}-{punto.requisito.pk}&estado=revisar"))
    assert response.content.decode().count('name="filtro" value="a-decidir"') == 3
    otra = client.get(url_de(caso.procedure, f"?celda={punto.oferta.pk}-{punto.requisito.pk}&estado=cumple"))
    assert 'name="filtro"' not in otra.content.decode()


def test_req225_el_monto_va_en_formato_argentino_con_dos_decimales(client, caso):  # noqa: F811
    """REQ-225: «$ 96.387.689,50» (no «,5»); sin centavos, también con dos decimales (T-448)."""
    assert vista.monto(Decimal("96387689.50")) == "$ 96.387.689,50"
    assert vista.monto(Decimal("96387689.05"), "ARS") == "$ 96.387.689,05"
    assert vista.monto(Decimal("1000"), "$") == "$ 1.000,00"
    assert vista.monto(Decimal("12.5"), "USD") == "USD 12,50"
    entrar(client, caso.user)
    oferta = caso.offers[0]
    datos = pm.PortalOfferData.objects.filter(offer=oferta)
    assert datos.update(currency="ARS", total=Decimal("96387689.50")) == 1
    html = client.get(url_de(caso.procedure)).content.decode()
    assert "$ 96.387.689,50" in html and "96.387.689,5<" not in html


def test_req232_los_siete_pasos_no_se_ven_arriba(client, caso):  # noqa: F811
    """REQ-232: la lista «Paso 1 … Paso 7» queda dentro de un «Más detalle» cerrado, con sus nombres."""
    entrar(client, caso.user)
    html = client.get(url_de(caso.procedure)).content.decode()
    detalle = re.search(r'<details class="cu-mas">(.*?)</details>', html, re.S)
    assert detalle and "Más detalle" in detalle.group(1) and "Paso 1 · " in detalle.group(1)
    assert "Paso 7 · " in detalle.group(1)
    assert 'class="cu-mas" open' not in html
    assert "Paso 1" not in html.replace(detalle.group(0), "")


def test_la_confirmacion_en_conjunto_sigue(client, caso_varios_en_curso):  # noqa: F811
    """P3: la franja «Confirmar en conjunto» se conserva tal cual, con un botón por oferta."""
    caso = caso_varios_en_curso
    entrar(client, caso.user)
    html = client.get(url_de(caso.procedure)).content.decode()
    assert "Confirmar en conjunto." in html
    assert re.findall(r'<a class="btn secundario" href="([^"]+/confirmar-en-bloque/\d+/)">', html)


def test_req228_la_lista_de_puntos_lleva_al_cuadro(client, caso):  # noqa: F811
    """REQ-228: «Ver todo en un cuadro» en el encabezado de la lista, con el estado del filtro."""
    entrar(client, caso.user)
    cuadro = reverse("expedientes:cuadro", args=[caso.procedure.pk])
    html = client.get(reverse("expedientes:evaluacion", args=[caso.procedure.pk])).content.decode()
    assert f'href="{cuadro}?estado=revisar">Ver todo en un cuadro</a>' in html
    espera = client.get(reverse("expedientes:evaluacion", args=[caso.procedure.pk]) + "?estado=espera")
    assert f'href="{cuadro}?estado=espera">Ver todo en un cuadro</a>' in espera.content.decode()
    assert html.index("Ver todo en un cuadro") < html.index('class="rv-puntos"')


def test_req231_los_controles_del_cuadro_coinciden(caso):  # noqa: F811
    """REQ-231: los controles del cuadro corren con los de siempre y no encuentran diferencias."""
    salida = StringIO()
    call_command("controlar_numeros", str(caso.procedure.pk), "--usuario", caso.user.username, stdout=salida)
    texto = salida.getvalue()
    assert "DIFERENCIA" not in texto and "0 diferencias" in texto
    assert "Cuadro de cumplimiento" in texto
    for nombre in ("Filtro: Para revisar", "Causas de Para revisar: suma", "Celdas dibujadas: Cumple",
                   "Requisitos de los grupos"):
        assert nombre in texto, nombre


def test_req231_los_controles_del_cuadro_detectan_una_diferencia(caso, monkeypatch):  # noqa: F811
    """REQ-231: si una celda dibujada no coincide con el número del filtro, el comando falla."""
    from django.core.management.base import CommandError

    original = vista.puntos_de
    monkeypatch.setattr(vista, "puntos_de", lambda c, f: original(c, f)[1:])
    salida = StringIO()
    with pytest.raises(CommandError):
        call_command("controlar_numeros", str(caso.procedure.pk), "--usuario", caso.user.username,
                     stdout=salida)
    assert "Celdas dibujadas" in salida.getvalue() and "DIFERENCIA" in salida.getvalue()
