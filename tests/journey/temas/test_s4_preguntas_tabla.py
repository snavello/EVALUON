"""Ficha del punto en la lista «Por hacer» a la vista (feature 023, T-371, REQ-180; adaptada a la
ficha en la feature 024, T-372 y a la lista «Por hacer» en la feature 025, T-378, REQ-191).

Medido en el navegador con un asunto sin espacios cortables: una cadena sin espacios (un código, un
enlace, una referencia) no puede bajar de renglón, su ancho mínimo pasa a ser el de esa cadena y
ensancha la página con el resto fuera de la vista. La hoja del tema tiene que dejar cortar el texto en
cualquier punto y no recortarlo. Sin navegador en la suite, se comprueba la regla en la hoja (todo el
material es inventado, P4)."""

import re
from pathlib import Path

STATIC = Path(__file__).resolve().parents[3] / "evaluon" / "static" / "journey"
CSS = STATIC / "por_hacer_lista.css"
SOURCES = STATIC / "fuentes.css"


def rules(css):
    """Pares (selectores, declaraciones) de las reglas de primer nivel, sin comentarios."""
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    return [(sel.strip(), body.strip()) for sel, body in re.findall(r"([^{}]+)\{([^{}]*)\}", css)]


def test_el_texto_de_la_ficha_puede_cortarse_en_cualquier_punto():
    """REQ-180: la ficha (`.dec`) y las cajas de las fuentes (`.fte`) cortan el texto largo con
    `overflow-wrap: anywhere` y pueden achicarse (`min-width: 0`) para que una cadena sin espacios no
    fije el ancho del bloque."""
    for css, selector in ((CSS, ".ph .dec"), (SOURCES, ".fte")):
        hallada = [body for sel, body in rules(css.read_text(encoding="utf-8"))
                   if sel.split(",")[0].strip() == selector]
        assert any(re.search(r"overflow-wrap\s*:\s*anywhere", body) for body in hallada), selector
        assert any(re.search(r"min-width\s*:\s*0", body) for body in hallada), selector


def test_las_columnas_de_la_ficha_pueden_achicarse():
    """REQ-180: las columnas de pliego y oferta son `minmax(0, 1fr)`: ninguna se ensancha con su
    contenido."""
    css = CSS.read_text(encoding="utf-8")
    grids = [body for sel, body in rules(css) if sel.endswith(".dec-fuentes")]
    assert any("minmax(0, 1fr) minmax(0, 1fr)" in body for body in grids)


def test_no_se_oculta_ni_recorta_el_texto():
    """REQ-180: el texto baja de renglón; no se recorta ni se oculta (ni en la hoja de la ficha ni en
    la de las fuentes)."""
    for css in (CSS, SOURCES):
        for sel, body in rules(css.read_text(encoding="utf-8")):
            if "details-marker" in sel:  # el triángulo de los desplegables, no texto
                continue
            if sel.endswith(".fte-pliego .punto-tit"):
                continue  # el rótulo «Punto del pliego» repite al de la caja («El pliego pide»)
            assert not re.search(r"text-overflow|overflow\s*:\s*hidden|display\s*:\s*none", body), sel


def test_en_una_columna_bajo_900_px_y_lado_a_lado_arriba():
    """REQ-181: bajo 900 px la ficha va en una sola columna; el sistema ocupa todo el ancho."""
    css = CSS.read_text(encoding="utf-8")
    assert re.search(r"@media \(max-width: 900px\)\s*\{[^}]*\.dec-fuentes\s*\{[^}]*minmax\(0, 1fr\);", css)
    assert re.search(r"\.dec-fuentes \.fte-sistema\s*\{[^}]*grid-column: 1 / -1", css)
