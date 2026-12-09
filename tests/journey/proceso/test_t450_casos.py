"""El detalle del proceso con los tres casos inventados de la feature 018 (feature 031, T-450; REQ-231):
sin ofertas ni matriz validada, y con evaluación. El detalle no se rompe y el comando de control cierra sin
diferencias. Material inventado (P4)."""

from io import StringIO

import pytest
from django.core.management import call_command

from tests.journey.test_t450_detalle_consistente import paso, portada, texto  # noqa: F401

pytestmark = pytest.mark.django_db


def test_sin_ofertas_ni_matriz_el_detalle_no_se_rompe(client, caso_recien_cargado):
    """Sin ofertas ni matriz validada el detalle se dibuja, sin números de puntos, y el comando no falla."""
    caso_ = caso_recien_cargado
    html = portada(client, caso_)
    assert "Todavía sin evaluar" in paso(html, 4)
    assert "puntos decididos" not in html and "7 pasos:" in html
    salida = StringIO()
    call_command("controlar_numeros", str(caso_.procedure.pk), "--usuario", caso_.user.username,
                 stdout=salida)
    assert "0 diferencias" in salida.getvalue()


@pytest.mark.parametrize("nombre", ["caso_varios_en_curso", "caso_todo_hecho"])
def test_con_evaluacion_el_detalle_cierra_sin_diferencias(nombre, client, request):
    """Con evaluación (los otros dos casos inventados) la portada se dibuja y cierra sin diferencias."""
    caso_ = request.getfixturevalue(nombre)
    portada(client, caso_)
    salida = StringIO()
    call_command("controlar_numeros", str(caso_.procedure.pk), "--usuario", caso_.user.username,
                 stdout=salida)
    assert "0 diferencias" in salida.getvalue()
