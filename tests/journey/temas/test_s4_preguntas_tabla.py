"""Tabla de preguntas y pedidos de subsanación a la vista (feature 023, T-371; REQ-180).

Medido en el navegador con un asunto sin espacios cortables: la celda de fila (`th scope="row"`) no
podía bajar de renglón, su ancho mínimo era el del texto entero y las otras tres columnas quedaban
fuera del bloque. La hoja del tema tiene que dejar cortar el asunto en cualquier punto. Sin
navegador en la suite, se comprueba la regla en la hoja (todo el material es inventado, P4)."""

import re
from pathlib import Path

CSS = Path(__file__).resolve().parents[3] / "evaluon" / "static" / "journey" / "s4_preguntas.css"


def rules(css):
    """Pares (selectores, declaraciones) de las reglas de primer nivel, sin comentarios."""
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    return [(sel.strip(), body.strip()) for sel, body in re.findall(r"([^{}]+)\{([^{}]*)\}", css)]


def test_asunto_de_fila_puede_cortarse_en_cualquier_punto():
    """REQ-180: el asunto de cada fila (`th` de fila) corta el texto largo para que la columna no
    fije el ancho de la tabla; todo bajo `.s4-preg`."""
    hallada = [
        (sel, body) for sel, body in rules(CSS.read_text(encoding="utf-8"))
        if re.search(r"(^|,)\s*\.s4-preg\b[^,]*\bth\b", sel)
        and re.search(r"overflow-wrap\s*:\s*anywhere", body)
    ]
    assert hallada, "ninguna regla de `.s4-preg` deja cortar el asunto de fila con overflow-wrap: anywhere"
    for sel, _ in hallada:
        assert "tbody" in sel or "scope" in sel or "row" in sel, f"la regla toca también el encabezado: {sel}"


def test_no_se_oculta_ni_recorta_el_texto():
    """REQ-180: el asunto baja de renglón; no se recorta ni se oculta."""
    for sel, body in rules(CSS.read_text(encoding="utf-8")):
        if "th" in sel:
            assert not re.search(r"text-overflow|overflow\s*:\s*hidden|display\s*:\s*none", body), sel
