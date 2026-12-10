"""Etapa 6, Matriz de evaluación (REQ-066, REQ-068, REQ-069, REQ-072; plan 013; feature 025, T-377).

No tiene pedidos propios: las decisiones son de personas. Todo sale de
`assessment.services.matrix.matrix_page`, que ya calcula el estado de cada punto (definición
única de "vigente", ADR-0039), y las cuentas, de `journey/por_hacer.py`, la definición única de lo
que hay por hacer (REQ-189); la etapa no las redefine:

- Pendiente: no hay ninguna evaluación.
- A decidir: puntos para revisar (los que el sistema no pudo decidir solo y los que esperan la hoja
  de compliance), ofertas con filas técnicas sin el ok del informe técnico y observaciones propuestas
  sin decidir (REQ-091: el descarte lo decide la Comisión). `pending` es la suma de las tres y el
  detalle las nombra por separado. Lo que el sistema propone como «Cumple», «No cumple» o «No aplica»
  y la Comisión no confirmó no se suma a `pending`: son `suggestions` («propuestos por el sistema,
  sin confirmar», feature 031, REQ-226), y mientras haya alguno la etapa sigue «a decidir» (P3). Las preguntas del sistema y las
  subsanaciones por decidir son parte de su punto y no se cuentan aparte (REQ-190). Los puntos de
  las filas técnicas (con el ok pendiente o ya dado) no se cuentan también como puntos por
  decidir: la decisión de esas filas es el ok, no confirmar el punto.
- Lista: ningún punto por atender (ni para revisar ni propuesto), ningún ok técnico pendiente y
  ninguna observación sin decidir.

El descarte propuesto es una decisión pendiente, no una sugerencia (T-210; antes REQ-072 lo contaba
aparte).

La etapa solo lee. Los enlaces son la matriz (`assessment:matrix`); solo el evaluador recibe el de
decidir.
"""

from typing import NamedTuple

from django.urls import reverse

from evaluon.journey import memo, por_hacer
from evaluon.journey.stages import base

KEY = "matriz_evaluacion"
LABEL = "Matriz de evaluación"


def _technical_pending_offer_statuses(page):
    """Los estados de las ofertas con alguna fila técnica ya evaluada y sin ok vigente."""
    return por_hacer.informes_pendientes(page)


def _technical_pending_offers(page):
    """Cuántas ofertas tienen alguna fila técnica ya evaluada y sin ok vigente del informe."""
    return len(_technical_pending_offer_statuses(page))


class Counts(NamedTuple):
    """Lo que espera una decisión en la matriz, por clase de «Por hacer» (T-342, REQ-145; T-377)."""

    points: int  # para revisar, probables y los que esperan la hoja de compliance (sin los propuestos)
    reports: int
    discards: int

    @property
    def pending(self):
        return self.points + self.reports + self.discards


def counts(page):
    """Puntos por decidir, ofertas con el informe técnico por cargar o su ok pendiente y
    observaciones propuestas: las cuentas de `compute`, tomadas de `por_hacer`."""
    found = por_hacer.de(page)
    # T-492 (REQ-249, D-4): los probables hay que verificarlos: suman a lo que hay por hacer.
    return Counts(points=found.para_revisar + found.probables + found.esperan_hoja,
                  reports=found.n_informes_por_cargar + found.n_informes_sin_ok,
                  discards=found.n_observaciones)


def compute(user, procedure):
    page = memo.matrix_page(user, procedure.pk)
    view_url = reverse("expedientes:evaluacion", args=[procedure.pk])
    common = {"key": KEY, "label": LABEL, "view_url": view_url}
    hint = ""

    if not any(status.evaluated for status in page.statuses):
        return base.Stage(state=base.PENDIENTE, suggestions=0,
                          detail="Todavía no hay ninguna evaluación." + hint, **common,
                          decide_url=view_url if base.is_evaluator(user) else None)

    found = counts(page)
    pending = found.pending
    decide_url = view_url if base.is_evaluator(user) else None

    suggestions = por_hacer.de(page).propuestos  # sin confirmar: no suman a `pending`
    if pending == 0 and not suggestions:
        return base.Stage(state=base.LISTA, suggestions=0, decide_url=decide_url,
                          detail="No queda nada por hacer." + hint, **common)

    todo = por_hacer.de(page)
    parts = []
    # Los mismos nombres del resumen (feature 031, T-453). Los números son los que suman el número del
    # menú (`por_hacer`), que no cambia.
    if todo.para_revisar:
        parts.append(f"{todo.para_revisar} para revisar")
    if todo.probables:
        parts.append(f"{por_hacer.plural(todo.probables, 'probable', 'probables')} por verificar")
    if todo.esperan_hoja:
        parts.append(f"{por_hacer.plural(todo.esperan_hoja, 'espera', 'esperan')} un documento "
                     "(la hoja de compliance)")
    if todo.n_informes_por_cargar:
        parts.append(por_hacer.plural(todo.n_informes_por_cargar, "informe técnico por cargar",
                                      "informes técnicos por cargar"))
    if todo.n_informes_sin_ok:
        parts.append(por_hacer.plural(todo.n_informes_sin_ok, "oferta", "ofertas")
                     + " con el ok del informe técnico pendiente")
    if todo.n_observaciones:
        parts.append(por_hacer.plural(todo.n_observaciones, "observación por decidir",
                                      "observaciones por decidir"))
    if suggestions:
        parts.append(f"{por_hacer.plural(suggestions, 'propuesto', 'propuestos')} por el sistema, "
                     "sin confirmar")
    return base.Stage(state=base.A_DECIDIR, pending=pending, suggestions=suggestions,
                      decide_url=decide_url, detail=f"{por_hacer.POR_HACER}: " + "; ".join(parts)
                      + "." + hint, **common)
