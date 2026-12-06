"""Las opciones del pliego: los nombres con que la matriz ata un requisito a la condición de una opción
y la cotización parcial del Portal (REQ-103, REQ-105; spec 015, decisión del 2026-10-10: las
condiciones que solo valen si el oferente elige una opción entran «como condición de esa opción»;
T-257; T-394).

La matriz nombra la opción de la que depende una fila en `Requirement.proposed["opcion"]` (un nombre
corto: `mipyme`, `oferta_alternativa`, `descuento`, `subcontratacion`, `cotizacion_parcial`…; lo
guarda T-258). Hasta T-393 este módulo decidía «No aplica (opción no usada)» con la marca `usa_opcion`
del modelo (`rule`) y dejaba «no determinado» la marca sin opción (`marked_rule`). Desde T-394 las
decide `condition.py` (REQ-205, ADR-0087), para toda condición del pliego y no solo para esas cinco
opciones: la regla `condition.rule` ocupa el lugar de `rule` y `marked_rule` se retiró (el paso de la
condición la cubre). El campo `usa_opcion` sigue en el esquema de la lectura del requisito y ya no lo
lee ninguna regla; `combine` lo usa solo para decir que la condición de una opción no es un
documento faltante.

Lo que queda acá: el nombre y la etiqueta de la opción (`option_of`, `label`, `NAMES`) y la
cotización parcial del Portal (`_quotes_part`), que `condition.py` usa para decidir sin pedirle nada
al modelo cuando el Portal da una respuesta clara.
"""

from evaluon.portal.models import PortalLine, PortalQuote

NAMES = {"mipyme": "MiPyME", "oferta_alternativa": "oferta alternativa",
         "descuento": "descuento", "subcontratacion": "subcontratación",
         "cotizacion_parcial": "cotización parcial"}


def option_of(requirement):
    """El nombre corto de la opción de la que depende la fila, o `""`."""
    proposed = getattr(requirement, "proposed", None)
    name = proposed.get("opcion") if isinstance(proposed, dict) else None
    return name.strip() if isinstance(name, str) else ""


def label(name):
    if name in ("otra", "otro", "opcion"):
        # O-257-5: la opción «otra» de la matriz no tiene un nombre que decir.
        return "que nombra el requisito"
    return NAMES.get(name, name.replace("_", " "))


def _quotes_part(offer):
    """Si el Portal muestra que la oferta cotizó parte de lo pedido: un renglón sin precio o con una
    cantidad menor que la del procedimiento. `None` si el Portal no tiene los renglones del
    procedimiento (no se puede saber)."""
    lines = {line.number: line.quantity
             for line in PortalLine.objects.filter(procedure_id=offer.procedure_id)}
    if not lines:
        return None
    quotes = {q.line.number: q for q in PortalQuote.objects.filter(
        offer=offer, line__procedure_id=offer.procedure_id).select_related("line")}
    for number, wanted in lines.items():
        quote = quotes.get(number)
        if quote is None or quote.price is None:
            return True
        if wanted is not None and quote.quantity is not None and quote.quantity < wanted:
            return True
    return False
