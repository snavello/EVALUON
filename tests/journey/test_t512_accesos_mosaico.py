"""T-512 (REQ-227, REQ-229, REQ-230; pedido del responsable del 2026-12-14): «Accesos directos» en
mosaico, con el más usado primero, en oscuro y al doble de ancho, en dos filas en una pantalla ancha."""

import re

from django.contrib.staticfiles import finders
from django.template.loader import render_to_string

from evaluon.journey import accesos


def test_the_main_access_goes_first_and_the_rest_keep_their_order():
    lista = [("Fichas opcionales", "#a"), ("Ofertas y sus documentos", "#b"), ("Más detalle", "#c")]
    mosaicos = accesos.build(lista, "ofertas")
    assert [m.nombre for m in mosaicos] == ["Ofertas y sus documentos", "Fichas opcionales", "Más detalle"]
    assert [m.principal for m in mosaicos] == [True, False, False]
    assert [m.url for m in mosaicos] == ["#b", "#a", "#c"]


def test_the_three_shapes_of_access_are_read_the_same():
    class Objeto:
        nombre, url = "Ver la matriz", "#m"
    for acceso in (Objeto(), {"nombre": "Ver la matriz", "url": "#m"}, ("Ver la matriz", "#m")):
        (m,) = accesos.build([acceso], "pliego")
        assert (m.nombre, m.url, m.principal, m.accion) == ("Ver la matriz", "#m", True, False)
        assert m.ayuda


def test_an_access_outside_the_catalogue_is_still_shown():
    (m,) = accesos.build([("Un acceso nuevo", "#x")], "pliego")
    assert (m.nombre, m.url, m.ayuda, m.accion, m.principal) == ("Un acceso nuevo", "#x", "", False, False)


def test_every_catalogue_entry_has_an_icon_and_a_short_help_line():
    for nombre, (icono, ayuda, _) in accesos.CATALOGO.items():
        assert icono in accesos.ICONS, nombre
        assert 0 < len(ayuda) <= 45, nombre
        assert not ayuda.endswith("."), nombre
    for principal in accesos.PRINCIPAL.values():
        assert principal in accesos.CATALOGO


def test_the_box_is_links_only_with_one_wide_tile():
    lista = [("Ver el pliego", "/x/"), ("Ver la matriz", "#m"), ("Subir archivo", "#s"), ("Más detalle", "#mas-detalle")]
    html = render_to_string("journey/_accesos.html", {"mosaicos": accesos.build(lista, "pliego")})
    assert 'id="rv-accesos"' in html and "<form" not in html and "<button" not in html
    assert html.count('<li class="acc-principal">') == 1 and html.count("<li") == 4
    assert html.index("Ver la matriz") < html.index("Ver el pliego")
    assert re.search(r'<a class="acc acc-accion" href="#s">.*?<b>Subir archivo</b>', html, re.S)
    assert html.count('aria-hidden="true"') == 4


def test_the_grid_fits_eleven_places_in_two_rows():
    css = re.sub(r"/\*.*?\*/", "", open(finders.find("journey/resumen_evaluador.css"), encoding="utf-8").read(), flags=re.S)
    assert re.search(r"\.rv-accesos ul \{[^}]*grid-template-columns: repeat\(6,", css)
    assert re.search(r"\.rv-accesos li\.acc-principal \{ grid-column: span 2; \}", css)
    principal = re.search(r"\.acc-principal a\.acc \{[^}]*\}", css).group(0)
    assert "background: var(--btn)" in principal and "color: var(--on-btn)" in principal
    # Con diez accesos (el máximo de «Pliego y matriz») son once lugares: dos filas de seis.
    assert len([n for n in accesos.CATALOGO]) >= 10 and (10 + 1) <= 6 * 2
