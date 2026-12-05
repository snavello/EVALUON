"""El fundamento de cada resultado, para las pantallas del expediente (P3, constitución 1.3; plan 015,
T-264).

Toda conclusión del sistema muestra su fundamento. Dos clases de fundamento necesitan algo más que
el texto en las pantallas:

- **La cita de la oferta sobre una página leída por visión** (ADR-0041): el texto es la
  transcripción que hizo el modelo mirando la imagen, no el del original. La pantalla la rotula
  «leída por visión», avisa que proviene de una página con dificultades de lectura y que conviene
  que la Comisión la vuelva a chequear, y enlaza a la imagen de la página
  (`journey/_cita_vision.html`; decisión del responsable, 2026-10-13).
- **El dato del Portal**: lleva el enlace a su página y la fecha en que se tomó
  (`portal/_fuente_dato.html`).

Este módulo trae las dos cosas **para todas las filas de una pantalla de una vez**: una consulta con
las citas de la oferta y del Portal de todos los resultados y una con las lecturas que tienen visión.
Nunca una consulta por fila ni por celda (T-223). Las citas de la oferta salen marcadas con
`by_vision` (la cuenta común está en `assessment/vision_citations.py`, que usa también la
exportación).
"""

from collections import defaultdict
from dataclasses import dataclass, field

from evaluon.assessment import vision_citations
from evaluon.assessment.models import Citation, CitationKind


def of_results(result_ids):
    """`(de la oferta, del Portal)`: `{id del resultado: [citas]}` de los resultados dados, en el
    orden de la evaluación.

    - Las citas de la oferta traen su documento y salen marcadas con `by_vision`.
    - Las del Portal traen la página y la propuesta del ítem de origen (el enlace y la fecha que
      muestra `portal/_fuente_dato.html`) y no la página bajada ni los datos del ítem: se
      repetirían en cada cita (como las lecturas, T-231).

    Una consulta para las dos clases de cita y una para la visión, sin importar cuántos
    resultados."""
    found = grounds_of(result_ids, kinds=(CitationKind.OFERTA, CitationKind.PORTAL))
    return found.offer, found.portal


@dataclass
class Grounds:
    """Las citas de muchos resultados por clase: `{id del resultado: [citas]}` cada una."""

    offer: dict = field(default_factory=lambda: defaultdict(list))
    portal: dict = field(default_factory=lambda: defaultdict(list))
    norm: dict = field(default_factory=lambda: defaultdict(list))
    answer: dict = field(default_factory=lambda: defaultdict(list))


ALL_KINDS = (CitationKind.OFERTA, CitationKind.PORTAL, CitationKind.NORMA, CitationKind.RESPUESTA)


def grounds_of(result_ids, kinds=ALL_KINDS):
    """Las citas de la oferta, del Portal, de la norma y de las respuestas de la Comisión de los
    resultados dados (feature 026, T-380: la opinión del sistema muestra todo su fundamento), con la
    misma consulta de `of_results` y la de la visión. Las respuestas traen quién respondió."""
    found = Grounds()
    ids = list(result_ids)
    if not ids:
        return found
    related = ["document", "portal_item__page", "portal_item__proposal"]
    if CitationKind.RESPUESTA in kinds:
        related.append("answer__answered_by")
    by_kind = {CitationKind.OFERTA: found.offer, CitationKind.PORTAL: found.portal,
               CitationKind.NORMA: found.norm, CitationKind.RESPUESTA: found.answer}
    for citation in (Citation.objects
                     .filter(result_id__in=ids, kind__in=kinds)
                     .select_related(*related)
                     .defer("portal_item__page__content", "portal_item__payload",
                            "portal_item__proposal__anomalies")
                     .order_by("order")):
        by_kind[citation.kind][citation.result_id].append(citation)
    vision_citations.mark(citation for group in found.offer.values() for citation in group)
    return found


def offer_quoted(result_ids):
    """Los ids de `result_ids` que tienen al menos una cita de la oferta, en una consulta (ninguna si
    no hay ids). Lo usan el nombre de un punto sin determinar (`por_hacer.cause`, REQ-198) y el
    historial de un punto (T-380)."""
    ids = list(result_ids)
    if not ids:
        return frozenset()
    return frozenset(Citation.objects.filter(result_id__in=ids, kind=CitationKind.OFERTA)
                     .values_list("result_id", flat=True).distinct())
