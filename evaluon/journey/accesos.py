"""El mosaico de «Accesos directos» de las vistas simples (T-512, REQ-227, REQ-229, REQ-230; pedido del
responsable del 2026-12-14): cada acceso con su icono y una línea que dice qué abre; el más usado de la
sección va primero, en oscuro y al doble de ancho. No cambia qué accesos hay ni a dónde llevan: eso lo
arma cada sección. Un acceso que no está en el catálogo se muestra igual, con el icono genérico y sin
línea de ayuda."""

from dataclasses import dataclass

from django.utils.safestring import mark_safe

# Trazos de 24 × 24, línea de 1,7; el color lo pone el texto (`currentColor`).
ICONS = {
    "doc": '<path d="M14 3H7a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V8z"/><path d="M14 3v5h5M9 13h6M9 17h4"/>',
    "grid": '<rect x="3" y="4" width="18" height="16" rx="2"/><path d="M3 10h18M9 4v16M15 4v16"/>',
    "folder": '<path d="M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/>',
    "up": '<path d="M12 16V4M7 9l5-5 5 5M5 20h14"/>',
    "down": '<path d="M12 4v12M7 11l5 5 5-5M5 20h14"/>',
    "portal": '<circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3c3 3.5 3 14.500 0 18M12 3c-3 3.5-3 14.500 0 18"/>',
    "circ": '<path d="M14 3H7a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V8z"/><path d="M14 3v5h5M12 11v6M9 14h6"/>',
    "plus": '<circle cx="12" cy="12" r="9"/><path d="M12 8v8M8 12h8"/>',
    "check": '<circle cx="12" cy="12" r="9"/><path d="M8 12l3 3 5-6"/>',
    "hist": '<path d="M3 12a9 9 0 1 0 3-6.700L3 8"/><path d="M3 3v5h5M12 7v5l3 2"/>',
    "tabla": '<rect x="3" y="4" width="18" height="16" rx="2"/><path d="M8 9l2 2 3-3M8 15h8"/>',
    "ojo": '<path d="M2 12s3.600-7 10-7 10 7 10 7-3.600 7-10 7-10-7-10-7z"/><circle cx="12" cy="12" r="3"/>',
    "sello": '<path d="M6 3h12v18l-6-4-6 4z"/>',
    "lupa": '<circle cx="11" cy="11" r="7"/><path d="M20 20l-3.500-3.500"/>',
    "mas": '<circle cx="5" cy="12" r="1.300"/><circle cx="12" cy="12" r="1.300"/><circle cx="19" cy="12" r="1.300"/>',
}

# nombre del acceso -> (icono, qué abre, si carga o cambia algo)
CATALOGO = {
    "Ver el pliego": ("doc", "El documento original, tal como se cargó", False),
    "Ver la matriz": ("grid", "Los requisitos que se evalúan, por tipo", False),
    "Documentos": ("folder", "Pliego, anexos y circulares cargados", False),
    "Subir archivo": ("up", "Agregar un documento del pliego", True),
    "Tomar del Portal": ("portal", "Traer los documentos publicados", True),
    "Subir una circular": ("circ", "Agregar una circular al procedimiento", True),
    "Pedir la propuesta de la matriz": ("plus", "El sistema propone los requisitos", True),
    "Validar la matriz": ("check", "Revisar la propuesta y dejarla vigente", True),
    "Abrir una versión nueva": ("plus", "Cambiar la matriz sin perder la vigente", True),
    "Versiones de la matriz": ("hist", "Historial de versiones y cuál rige", False),
    "Cuadro de cumplimiento": ("tabla", "Cada requisito contra cada oferta", False),
    "Fichas opcionales": ("doc", "Las fichas de las ofertas", False),
    "Anexos y hojas de compliance": ("folder", "Anexos técnicos y controles de la Comisión", False),
    "Circulares": ("circ", "Las circulares del procedimiento", False),
    "Ofertas y sus documentos": ("ojo", "Qué presentó cada oferente", False),
    "Agregar una oferta": ("up", "Subir los archivos de una oferta", True),
    "Agregar oferta del acta del Portal": ("portal", "Tomar una oferta del acta de apertura", True),
    "Informe técnico": ("doc", "Lo que dice el informe del área", False),
    "Observaciones": ("lupa", "Lo que el sistema observa de cada oferta", False),
    "Dictamen": ("sello", "El dictamen y sus versiones", False),
    "Exportar": ("down", "Descargar la evaluación", False),
    "Segunda lectura": ("ojo", "Puntos con una segunda lectura", False),
    "Segunda lectura de los «Cumple»": ("check", "Control de los puntos que cumplen", False),
    "Más detalle": ("mas", "Todo lo demás de esta sección", False),
}

# El más usado de cada sección: va primero, en oscuro y al doble de ancho.
PRINCIPAL = {"pliego": "Ver la matriz", "ofertas": "Ofertas y sus documentos",
             "evaluacion": "Cuadro de cumplimiento"}


@dataclass(frozen=True)
class Mosaico:
    nombre: str
    url: str
    icono: str
    ayuda: str
    accion: bool
    principal: bool


def _par(acceso):
    """`(nombre, url)` de un acceso, venga como objeto, como diccionario o como par."""
    if isinstance(acceso, dict):
        return acceso["nombre"], acceso["url"]
    if isinstance(acceso, (tuple, list)):
        return acceso[0], acceso[1]
    return acceso.nombre, acceso.url


def build(accesos, seccion):
    """Los mosaicos de una sección, con el principal primero y el resto en el orden recibido."""
    principal = PRINCIPAL.get(seccion)
    mosaicos = []
    for acceso in accesos:
        nombre, url = _par(acceso)
        icono, ayuda, accion = CATALOGO.get(nombre, ("doc", "", False))
        mosaicos.append(Mosaico(nombre, url, mark_safe(ICONS[icono]), ayuda, accion, nombre == principal))  # noqa: S308
    return sorted(mosaicos, key=lambda m: not m.principal)
