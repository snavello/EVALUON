"""Ayuda de los tests del tablero de «Ofertas» (feature 031, T-444).

«Ofertas» ya no abre con el tablero de mosaicos: abre con una tarjeta por oferta (`_ofertas_simple.html`).
Los temas de la sección siguen declarando sus mosaicos y sus detalles (`tiles`, `details`), y estos tests
los prueban tal cual. Para verlos dibujados, el fixture `tablero_de_ofertas` hace que, solo durante el
test, la plantilla de la pestaña sea el tablero de siempre (`_tablero.html`). Las pantallas de la vista
simple se prueban en `test_t444_ofertas_simple.py`.
"""

import pytest
from django.conf import settings
from django.test import override_settings

TABLERO = '{% include "journey/_tablero.html" %}'


@pytest.fixture
def tablero_de_ofertas():
    base = settings.TEMPLATES[0]
    opciones = {**base["OPTIONS"], "loaders": [
        ("django.template.loaders.locmem.Loader", {"journey/_ofertas_simple.html": TABLERO}),
        "django.template.loaders.filesystem.Loader",
        "django.template.loaders.app_directories.Loader"]}
    plantillas = [{**base, "APP_DIRS": False, "OPTIONS": opciones}]
    with override_settings(TEMPLATES=plantillas):
        yield
