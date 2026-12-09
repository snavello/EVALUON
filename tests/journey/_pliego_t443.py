"""Ayuda de los tests para «Pliego y matriz» (feature 031, T-443): la pestaña ya no dibuja el tablero de
mosaicos, pero sus temas siguen declarándolos (fijan sus detalles). Los tests que miraban el texto de un
mosaico lo leen acá."""

from django.test import RequestFactory

from tests.journey._lista_t442 import texto_de  # noqa: F401  (se reexporta)


def mosaicos_del_pliego(user, procedure):
    """`{clave: Tile}` de los mosaicos de los temas de «Pliego y matriz», como los calcula la vista."""
    from evaluon.journey import memo, temas

    request = RequestFactory().get("/")
    request.user = user
    found = {}
    with memo.scope():
        for tema in (temas.by_key("s2_documentos"), temas.by_key("s2_matriz")):
            context = tema.context(user, procedure, request)
            found.update({tile.key: tile for tile in tema.tiles(user, procedure, context)})
    return found
