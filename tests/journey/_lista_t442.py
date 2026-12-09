"""Ayuda de los tests para la lista de puntos de «Evaluación y dictamen» (feature 031, T-442).

Las fichas de los puntos por decidir ya no están dentro del detalle «Por hacer»: están en la lista de
puntos, que dibuja solo el filtro activo (`?estado=`). Para los tests que miran todas las fichas, acá se
juntan las listas de los cinco estados.
"""

ESTADOS = ("revisar", "cumple", "no_cumple", "no_aplica", "espera")
INICIO = '<section class="rv-caja ph rv-lista"'
FIN = 'id="rv-accesos"'


def seccion_lista(html):
    """La lista de puntos de una página de «Evaluación y dictamen» (vacía si no la tiene)."""
    if INICIO not in html:
        return ""
    inicio = html.index(INICIO)
    return html[inicio:html.index(FIN, inicio)]


def todas_las_listas(client, url, *, ya=None):
    """Las listas de puntos de los cinco estados de `url`, una tras otra. `ya` es el HTML de la
    página sin filtro, si el test ya la tiene (su lista, la de «Para revisar», no se repite)."""
    partes = []
    for estado in ESTADOS:
        if estado == "revisar" and ya is not None:
            partes.append(seccion_lista(ya))
            continue
        respuesta = client.get(f"{url}?estado={estado}")
        assert respuesta.status_code == 200
        partes.append(seccion_lista(respuesta.content.decode()))
    return "\n".join(partes)


def mosaicos_de_la_propuesta(user, procedure):
    """`{clave: Tile}` de los mosaicos de la propuesta del sistema. «Evaluación y dictamen» ya no los
    dibuja (feature 031), pero el tema los sigue declarando: los tests que miraban su texto lo leen acá."""
    from evaluon.journey import memo
    from evaluon.journey.temas import s4_propuesta

    with memo.scope():
        return {tile.key: tile for tile in s4_propuesta.tiles(user, procedure, None)}


def texto_de(tile):
    """El texto de un mosaico, como lo diría la pantalla: título, cifra, unidad y renglón de apoyo."""
    return " ".join(str(x) for x in (tile.title, tile.big, tile.unit, tile.sub) if x not in (None, ""))
