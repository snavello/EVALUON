"""T-511 (REQ-228; pedido del responsable del 2026-12-14): la zona «Decisión de la Comisión» va sobre
el verde de la marca, igual en los dos temas. Los tests leen las hojas de estilo."""

import re

from django.contrib.staticfiles import finders


def leer(nombre):
    return re.sub(r"/\*.*?\*/", "", open(finders.find(nombre), encoding="utf-8").read(), flags=re.S)


def test_the_decision_tokens_are_the_brand_green_in_both_themes():
    tokens = leer("diseno/tokens.css")
    comun = tokens[tokens.index(':root, [data-theme="negro"] {'):]
    comun = comun[:comun.index("}")]
    assert re.search(r"--com-bg:\s*var\(--lime\);", comun)
    assert re.search(r"--com-ink:\s*#171A20;", comun)
    assert tokens.count("--com-bg:") == 1 and tokens.count("--com-ink:") == 1


def test_the_three_decision_zones_use_the_green_background_and_dark_ink():
    lista = leer("journey/por_hacer_lista.css")
    pie = re.search(r"\.ph \.ph-dec \{[^}]*\}", lista).group(0)
    assert "background: var(--com-bg)" in pie and "color: var(--com-ink)" in pie
    assert "var(--tile)" not in pie
    opinion = leer("journey/opinion.css")
    regla = re.search(r"\.ph \.ph-dec, \.s4-prop \.op-decision, \.bloque\.op-decision \{[^}]*\}", opinion).group(0)
    assert "background: var(--com-bg)" in regla and "color: var(--com-ink)" in regla


def test_buttons_on_the_green_do_not_use_the_theme_button_colour():
    """En el tema negro el botón principal es verde: sobre la zona verde no se vería."""
    opinion = leer("journey/opinion.css")
    primario = re.search(r"\.btn\.primario:not\(details\.acc form \.btn\) \{[^}]*\}", opinion).group(0)
    assert "var(--com-ink)" in primario and "var(--btn)" not in primario
    assert re.search(r"details\.acc form \{ color: var\(--ink\); \}", opinion)
