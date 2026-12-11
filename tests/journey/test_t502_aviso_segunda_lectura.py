"""El recuadro de la segunda lectura con modelo externo en «Evaluación y dictamen» (T-502, REQ-241).
Procedimiento INVENTADO de `test_por_hacer`. P4."""

import pytest
from django.conf import settings

from tests.journey.test_por_hacer import caso  # noqa: F401
from tests.journey.test_t442_resumen import evaluacion

pytestmark = pytest.mark.django_db


def recuadro(html):
    inicio = html.index('id="rv-segunda-lectura"')
    inicio = html.rindex("<section", 0, inicio)
    return html[inicio:html.index("</section>", inicio) + len("</section>")]


def test_req241_con_la_funcion_encendida_el_recuadro_va_antes_de_la_lista(client, caso, monkeypatch):  # noqa: F811
    """REQ-241: el recuadro está entre el resumen y la lista de puntos, con su enlace a cada detalle."""
    monkeypatch.setattr(settings, "EXTERNAL_ENABLED", True)
    monkeypatch.setitem(settings.EXTERNAL_STAGES, "relectura", "externo")
    monkeypatch.setitem(settings.EXTERNAL_STAGES, "verificador", "externo")
    html = evaluacion(client, caso)
    assert html.index('id="rv-segunda-lectura"') < html.index('id="lista"')
    assert html.index('id="rv-ofertas"') < html.index('id="rv-segunda-lectura"')
    caja = recuadro(html)
    print(caja)
    assert "Segunda lectura con un modelo externo" in caja
    assert 'href="#d-segunda-lectura"' in caja
    assert 'href="#d-segunda-lectura-cumple"' in caja
    assert "Ver y autorizar" in caja
    assert "Nada sale del equipo hasta que usted lo autorice en esa pantalla." in caja
    assert "style=" not in caja and "<script" not in caja


def test_req241_con_todo_apagado_no_hay_recuadro(client, caso, monkeypatch):  # noqa: F811
    """REQ-241: sin ninguna función encendida, el recuadro no se dibuja."""
    monkeypatch.setattr(settings, "EXTERNAL_ENABLED", False)
    html = evaluacion(client, caso)
    assert 'id="rv-segunda-lectura"' not in html
