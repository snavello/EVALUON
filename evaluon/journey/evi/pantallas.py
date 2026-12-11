"""Qué paso o pasos resuelve cada pantalla (REQ-165; feature 020, T-367).

Cada pantalla de un procedimiento se declara acá por el nombre de su ruta. El punto de partida es
`pasos.DESTINOS` (dónde se resuelve cada paso): de ahí salen los pasos de cada pantalla, así que
una pantalla que cambie de lugar en `DESTINOS` cambia también acá. La portada del procedimiento
(la lista de los siete pasos) marca los mismos que «Indicadores», el primer panel (1 y 5); el par
que se abre desde el cuadro de cumplimiento marca los del cuadro (4 y 6).

Las pantallas de un procedimiento que no resuelven ningún paso (las normativas del procedimiento)
quedan con la tupla vacía: Evi muestra los estados pero no marca ninguno. Las pantallas sin
procedimiento (el inicio, el alta, las normativas generales, la consulta, el perfil) no figuran.
No consulta la base: sólo mira el nombre de la ruta.
"""

from evaluon.journey.proceso import pasos

NAMESPACE = "expedientes"


def _pasos_de(ruta):
    """Los pasos que `DESTINOS` resuelve en la pantalla `expedientes:<ruta>`."""
    return tuple(n for n, (r, _) in pasos.DESTINOS.items() if r == ruta)


# Nombre de ruta (dentro de `expedientes:`) -> pasos que se resuelven ahí.
PANTALLAS = {
    "portada": _pasos_de("procedimiento"),
    "procedimiento": _pasos_de("procedimiento"),
    "pliego": _pasos_de("pliego"),
    "ofertas": _pasos_de("ofertas"),
    "cuadro": _pasos_de("cuadro"),
    "s4_par": _pasos_de("cuadro"),
    "evaluacion": _pasos_de("evaluacion"),
    "normativas": (),
}


def de_la_ruta(match):
    """`(procedure_id, pasos)` de la ruta resuelta de un pedido: `procedure_id` es `None` si la pantalla no
    cuelga de un procedimiento (entonces `pasos` está vacío). Sin consultas."""
    if match is None or match.namespace != NAMESPACE:
        return None, ()
    procedure_id = match.kwargs.get("procedure_id")
    if procedure_id is None:
        return None, ()
    return procedure_id, PANTALLAS.get(match.url_name, ())


def pasos_pedidos(texto):
    """Los pasos de `?pasos=1,5`: enteros de 1 a 7, sin repetir y en orden; lo demás se ignora."""
    salida = set()
    for parte in (texto or "").split(","):
        parte = parte.strip()
        if parte.isdigit() and 1 <= int(parte) <= 7:
            salida.add(int(parte))
    return tuple(sorted(salida))


# --- Las preguntas de ejemplo de cada pantalla (REQ-254) --------------------------------------------------

# Sin procedimiento abierto: las generales, que responde la guía.
GENERALES = ("¿Qué hago primero en un procedimiento recién cargado?",
             "¿Qué quiere decir «Probablemente cumple»?",
             "¿Qué es una subsanación?")

_PROCEDIMIENTO = ("¿Qué me falta hacer para llegar al dictamen?",
                  "¿Cuántos puntos tiene cada oferta en cada resultado?",
                  "¿Qué es una hoja de compliance?")

# Por nombre de ruta (dentro de `expedientes:`). `portada` y `procedimiento` son la misma pantalla.
EJEMPLOS = {
    "portada": _PROCEDIMIENTO,
    "procedimiento": _PROCEDIMIENTO,
    "pliego": ("¿Qué es la matriz de requisitos y cómo se valida?",
               "¿Qué pasa si llega una circular que cambia un requisito?",
               "¿Qué me falta hacer en el pliego y la matriz?"),
    "ofertas": ("¿Qué documentos tiene que tener cada oferta?",
                "¿Para qué sirve la hoja de compliance de cada oferta?",
                "¿Qué hago si llega una subsanación?"),
    "cuadro": ("¿Qué quiere decir «Para revisar»?",
               "¿Cuántos puntos tiene cada oferta en cada resultado?",
               "¿Cómo se confirma un «Probablemente cumple»?"),
    "evaluacion": ("¿Qué es la segunda lectura de los «Cumple»?",
                   "¿Qué sale en la segunda lectura y qué nunca sale?",
                   "¿Qué me falta hacer para cargar el dictamen?"),
    "normativas": ("¿Qué se hace en Normativas?",
                   "¿Qué normas rigen un procedimiento?",
                   "¿Quién decide qué se hace con lo que propone el sistema?"),
}

# La ficha de un punto: nombran el punto con los números que ve la persona y su resultado real.
FICHA = ("¿Por qué el requisito {requisito} de la oferta {oferta} está «{resultado}»?",
         "¿Qué evidencia encontró el sistema para el requisito {requisito} de la oferta {oferta}?",
         "¿Qué puedo mirar para decidir el requisito {requisito} de la oferta {oferta}?")


def ruta_valida(texto):
    """El nombre de ruta pedido si es de la lista cerrada de `PANTALLAS`; si no, `""`."""
    return texto if texto in PANTALLAS else ""


def entero(texto):
    """Un entero positivo de `?requisito=` u `?oferta=` (el número interno de la ruta de la ficha), o `None`."""
    texto = (texto or "").strip()
    if texto.isascii() and texto.isdigit() and len(texto) <= 9 and int(texto) > 0:
        return int(texto)
    return None


def ejemplos(ruta, hay_procedimiento, punto=None):
    """Las tres preguntas de ejemplo de la pantalla `ruta`. `punto` es `(número de requisito, número de oferta,
    resultado)` del punto de la ficha, si la hay; sin él, la ficha cae a las del procedimiento. Una ruta
    desconocida también cae a las del procedimiento; sin procedimiento, a las generales."""
    if not hay_procedimiento:
        return GENERALES
    if ruta == "s4_par" and punto is not None:
        requisito, oferta, resultado = punto
        return tuple(f.format(requisito=requisito, oferta=oferta, resultado=resultado) for f in FICHA)
    return EJEMPLOS.get(ruta, _PROCEDIMIENTO)
