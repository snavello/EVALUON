"""El comando de control de los números (feature 031, T-442; REQ-231). Procedimiento INVENTADO de
`test_por_hacer` (P4)."""

from io import StringIO

import pytest
from django.core.management import call_command
from django.core.management.base import CommandError

from evaluon.audit.models import AuditEvent
from evaluon.journey import control, cuenta
from tests.journey.test_por_hacer import caso  # noqa: F401

pytestmark = pytest.mark.django_db


def correr(caso, *extra):  # noqa: F811
    salida = StringIO()
    call_command("controlar_numeros", str(caso.procedure.pk), "--usuario", caso.user.username,
                 *extra, stdout=salida)
    return salida.getvalue()


def test_req231_el_comando_no_encuentra_diferencias(caso):  # noqa: F811
    """REQ-231: sobre un caso inventado, cada número coincide con su detalle."""
    texto = correr(caso)
    assert "DIFERENCIA" not in texto
    assert "0 diferencias" in texto
    assert "Oferta 2: Para revisar: 3 · filas del detalle: 3 · coincide" in texto
    assert "Todas las ofertas: Espera un documento: 9 · filas del detalle: 9 · coincide" in texto
    assert "Cantidad de números del resumen" in texto and "Números distintos entre las dos pantallas: 0" in texto


def test_req231_el_comando_es_de_solo_lectura(caso):  # noqa: F811
    """REQ-231: no registra eventos."""
    antes = AuditEvent.objects.count()
    correr(caso)
    assert AuditEvent.objects.count() == antes


def test_req231_detecta_una_diferencia_sembrada(caso, monkeypatch):  # noqa: F811
    """REQ-231: si la lista no da el número, el comando termina con error."""
    original = cuenta.filas

    def sembrada(c, oferta=None, estado=None):
        encontrados = original(c, oferta, estado)
        return encontrados[1:] if (oferta, estado) == (2, "revisar") else encontrados

    monkeypatch.setattr(cuenta, "filas", sembrada)
    salida = StringIO()
    with pytest.raises(CommandError, match="1 diferencias|diferencias"):
        call_command("controlar_numeros", str(caso.procedure.pk), "--usuario", caso.user.username,
                     stdout=salida)
    assert "Oferta 2: Para revisar: 3 · filas del detalle: 2 · DIFERENCIA" in salida.getvalue()


def test_req231_la_suma_por_oferta_se_controla(caso, monkeypatch):  # noqa: F811
    """REQ-225: si una oferta no suma los requisitos que se evalúan, el comando lo dice."""
    original = cuenta.of_procedure

    def rota(user, procedure):
        c = original(user, procedure)
        o = c.ofertas[0]
        o.cantidades["cumple"] += 1
        return c

    monkeypatch.setattr(cuenta, "of_procedure", rota)
    salida = StringIO()
    with pytest.raises(CommandError):
        call_command("controlar_numeros", str(caso.procedure.pk), "--usuario", caso.user.username,
                     stdout=salida)
    assert "Oferta 1: suma de los siete estados: 10 · filas del detalle: 9 · DIFERENCIA" in salida.getvalue()


def test_req231_la_lista_de_controles_se_amplia(caso):  # noqa: F811
    """REQ-231: un control nuevo se registra con `@control` y el comando lo corre."""
    @control.control
    def uno(c):
        yield control.Resultado("Prueba", "Un número", 3, 3)

    try:
        assert "Prueba" in correr(caso)
    finally:
        control.CONTROLES.remove(uno)


def test_req231_no_imprime_nombres_de_oferentes(caso):  # noqa: F811
    texto = correr(caso)
    for oferta in caso.offers:
        assert oferta.bidder not in texto


def test_req231_usuario_o_procedimiento_inexistentes(caso):  # noqa: F811
    with pytest.raises(CommandError):
        call_command("controlar_numeros", "999999", "--usuario", caso.user.username)
    with pytest.raises(CommandError):
        call_command("controlar_numeros", str(caso.procedure.pk), "--usuario", "nadie")
