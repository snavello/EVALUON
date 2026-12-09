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
