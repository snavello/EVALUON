"""La versión de la matriz y los requisitos que usa la grilla del Cuadro (REQ-206; T-409).

Es la única definición de «qué versión muestra la grilla» y «qué requisitos se evalúan en ella»:
la usan `matrix_page` y todo lo que cuenta resultados o preguntas del procedimiento (las
consultas externas pendientes, las preguntas abiertas y los pares respondidos), para que den el
número del Cuadro. Solo lee: lo ya guardado de otras versiones no se toca, sigue en el historial.
"""

from django.db.models import OuterRef, Q, Subquery

from evaluon.assessment.models import Result
from evaluon.offers.services import sheets
from evaluon.tenders.services.validation import latest_validated


def grid_version(procedure, offers):
    """La versión de la matriz que muestra la grilla: la de la evaluación más reciente; si
    nunca se evaluó, la validada vigente."""
    latest = (Result.objects.filter(offer__in=offers).select_related("run__matrix_version")
              .order_by("-run__matrix_version__number", "-run__number", "-pk").first())
    return latest.run.matrix_version if latest else latest_validated(procedure)


def grid_requirements(procedure, offers):
    """Los requisitos que se evalúan en la versión de la grilla (`evaluable_requirements`)."""
    version = grid_version(procedure, offers)
    return sheets.evaluable_requirements(version) if version else []


def grid_version_id(offers):
    """La misma versión de `grid_version` como subconsulta (id de la versión), para filtrar en la
    misma consulta sin pedir la versión aparte. Vacía si ninguna oferta se evaluó nunca."""
    return Subquery(Result.objects.filter(offer__in=offers)
                    .order_by("-run__matrix_version__number", "-run__number", "-pk")
                    .values("run__matrix_version_id")[:1])


def in_grid(offers):
    """El filtro de los registros con un `requirement` que la grilla evalúa: es de la versión de
    la grilla, es firme y no es posterior ni de la Administración (la regla de
    `sheets.evaluable_requirements`, con sus mismas constantes), para un modelo con el campo `requirement`."""
    return (Q(requirement__version_id=grid_version_id(offers),
              requirement__state__in=sheets.FIRM_STATES)
            & ~Q(requirement__applicability__in=sheets.NOT_EVALUATED_CLASSES))
