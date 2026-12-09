"""T-459 (REQ-228): el Cuadro de cumplimiento explica las marcas de sus celdas («?», «…», «✓»…)."""
from pathlib import Path

import pytest

import evaluon
from evaluon.journey.opinion import local_format

TEMPLATE = Path(evaluon.__file__).parent / "templates" / "journey" / "cuadro.html"
CSS = Path(evaluon.__file__).parent / "static" / "journey"


def test_el_cuadro_explica_cada_marca_de_sus_celdas():
    html = TEMPLATE.read_text(encoding="utf-8")
    line = next(l for l in html.splitlines() if "cu-marcas" in l)
    for mark, state in (("✓", "Cumple"), ("×", "No cumple"), ("?", "Para revisar"),
                        ("…", "Espera un documento")):
        assert f"<b>{mark}</b> {state}" in line
    assert "No aplica (gris, sin marca)" in line


@pytest.mark.parametrize("text", ["versión 2022.05 del anexo", "Dec. 1030.16 y sus normas", "plazo 2026.12",
                                  "Ley 1023.45"])
def test_un_numero_que_no_es_monto_no_se_reescribe(text):
    assert local_format(text) == text


@pytest.mark.parametrize("text, shown", [("El Portal informa 5045030.00", "El Portal informa 5.045.030,00"),
                                         ("cotiza 7390.0000 por unidad", "cotiza 7.390,00 por unidad")])
def test_un_monto_suelto_del_portal_sale_con_formato_local(text, shown):
    assert local_format(text) == shown
