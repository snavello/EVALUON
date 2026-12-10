"""Los controles de números comparan los siete estados entre pantallas (feature 034, T-498; REQ-249, REQ-231).

Material INVENTADO (P4): el caso de `test_t492_siete_estados` (dos ofertas, 18 puntos, un probable de cada
signo): cumple 3, probablemente cumple 1, no cumple 1, probablemente no cumple 1, no aplica 1, para revisar 4,
espera un documento 7.
"""

import re

import pytest
from django.core.management import call_command
from django.core.management.base import CommandError

from evaluon.journey import control, cuenta, resumen_evaluador
from evaluon.journey.proceso import frases
from tests.journey.test_t492_siete_estados import caso  # noqa: F401  (el caso inventado)

pytestmark = pytest.mark.django_db

PROBABLES = ("Probablemente cumple", "Probablemente no cumple")


def _diferencias(resultados):
    return [r for r in resultados if not r.coincide]


def test_req249_el_caso_con_un_probable_de_cada_signo_da_cero_diferencias(caso):  # noqa: F811
    """REQ-249 / REQ-231: los controles leen los siete estados en cada pantalla y todos coinciden."""
    resultados = control.controlar(caso.user, caso.procedure)
    assert _diferencias(resultados) == []
    assert len(resultados) > 150


def test_req249_cada_pantalla_controla_los_dos_probables(caso):  # noqa: F811
    """REQ-249: el resumen, Ofertas, el Cuadro (filtro y pie), el detalle, la portada, el menú, las donas y los
    mosaicos tienen su control de cada probable, y ninguno queda fuera del conteo."""
    resultados = control.controlar(caso.user, caso.procedure)
    nombres = [r.nombre for r in resultados]
    for probable in PROBABLES:
        for donde in ("resumen", "Ofertas", "Cuadro (filtro)", "Cuadro (pie)", "Resultado por oferta",
                      "línea de totales", "portada (paso 4)"):
            assert f"{probable}: {donde}" in nombres
        assert any(r.pantalla == "Ofertas" and r.nombre.endswith(f": {probable}") for r in resultados)
        assert any(r.pantalla == "Cuadro de cumplimiento" and probable in r.nombre and "Pie" in r.nombre
                   for r in resultados)
        assert any(r.pantalla == "Donas y mosaicos" and probable in r.nombre for r in resultados)
        assert any(r.pantalla == "Detalle de Evaluación y dictamen" and probable in r.nombre
                   for r in resultados)
    for fragmento in ("Filtro: Probables, a verificar", "Paso 4: Probablemente cumple", "Paso 6: Probables",
                      "Número del menú: probables por verificar", "Verificar lo que el sistema ve probable"):
        assert any(fragmento in n for n in nombres), fragmento


def test_req249_los_siete_suman_el_total_en_cada_pantalla_que_los_muestra(caso):  # noqa: F811
    """REQ-249 (control a): por oferta y en total, los siete suman los puntos en el resumen, Ofertas, el Cuadro,
    el detalle y la portada."""
    resultados = {r.nombre: r for r in control.controlar(caso.user, caso.procedure)}
    for nombre in ("Todas las ofertas: suma de los siete estados", "Oferta 1: suma de los siete estados",
                   "Paso 4: suma de los siete estados", "Pie, oferta 1: suma de los siete estados",
                   "Resultado por oferta, oferta 1: suma de los siete estados"):
        assert nombre in resultados, nombre
        assert resultados[nombre].coincide
    assert resultados["Todas las ofertas: suma de los siete estados"].numero == 18
    assert resultados["Oferta 2: estados que muestra la tarjeta"].numero == 7


def test_req249_el_comando_controla_el_caso_de_los_probables(caso, capsys):  # noqa: F811
    """REQ-249: el comando termina sin error y dice cuántos números controló."""
    call_command("controlar_numeros", str(caso.procedure.pk), "--usuario", caso.user.username)
    salida = capsys.readouterr().out
    assert re.search(r"\d+ números controlados, 0 diferencias", salida)


def test_req249_un_numero_de_probable_alterado_en_el_resumen_se_detecta(caso, monkeypatch):  # noqa: F811
    """REQ-249: si el resumen mostrara un probable de más, el control lo marca como diferencia (y el comando falla)."""
    original = resumen_evaluador._celda

    def alterada(procedure, estado, n, numero=None):
        return original(procedure, estado, n + 1 if estado == cuenta.PROB_CUMPLE else n, numero)

    monkeypatch.setattr(resumen_evaluador, "_celda", alterada)
    diferencias = _diferencias(control.controlar(caso.user, caso.procedure))
    assert diferencias
    assert any("Probablemente cumple" in r.nombre for r in diferencias)
    with pytest.raises(CommandError):
        call_command("controlar_numeros", str(caso.procedure.pk), "--usuario", caso.user.username)


def test_req249_un_probable_alterado_en_la_portada_se_detecta(caso, monkeypatch):  # noqa: F811
    """REQ-249: el renglón del paso 4 con un probable cambiado a propósito sale como diferencia."""
    original = frases.renglon_paso4

    def alterado(c):
        return original(c).replace("1 probablemente cumple", "5 probablemente cumple")

    monkeypatch.setattr(frases, "renglon_paso4", alterado)
    diferencias = _diferencias(control.controlar(caso.user, caso.procedure))
    assert any(r.nombre.startswith("Paso 4: Probablemente cumple") for r in diferencias)
    assert any(r.nombre == "Probablemente cumple: portada (paso 4)" for r in diferencias)


def test_req249_un_probable_alterado_en_el_cuadro_se_detecta(caso, monkeypatch):  # noqa: F811
    """REQ-249: si el pie del Cuadro mostrara un probable de más, el control de ese pie lo marca."""
    from evaluon.journey.views import cuadro

    original = cuadro._columnas

    def alteradas(page, figures, cuenta_):
        columnas = original(page, figures, cuenta_)
        for col in columnas:
            col["estados"] = [(n, v + 1 if n == "Probablemente no cumple" else v) for n, v in col["estados"]]
        return columnas

    monkeypatch.setattr(cuadro, "_columnas", alteradas)
    diferencias = _diferencias(control.controlar(caso.user, caso.procedure))
    assert any(r.nombre.startswith("Pie, oferta") and "Probablemente no cumple" in r.nombre for r in diferencias)
