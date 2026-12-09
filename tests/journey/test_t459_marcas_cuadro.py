"""T-459 (REQ-228): el Cuadro de cumplimiento explica las marcas de sus celdas («?», «…», «✓»…)."""
from pathlib import Path

import evaluon

TEMPLATE = Path(evaluon.__file__).parent / "templates" / "journey" / "cuadro.html"
CSS = Path(evaluon.__file__).parent / "static" / "journey"


def test_el_cuadro_explica_cada_marca_de_sus_celdas():
    html = TEMPLATE.read_text(encoding="utf-8")
    line = next(l for l in html.splitlines() if "cu-marcas" in l)
    for mark, state in (("✓", "Cumple"), ("×", "No cumple"), ("?", "Para revisar"),
                        ("…", "Espera un documento")):
        assert f"<b>{mark}</b> {state}" in line
    assert "No aplica (gris, sin marca)" in line
