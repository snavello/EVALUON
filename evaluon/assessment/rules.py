"""Lo que se decide sin el modelo, y en qué orden (plan 004, "Qué se decide sin el modelo y en
qué orden"; ADR-0043; REQ-061 a REQ-064; T-166).

`evaluate.py` llama a `apply(pair, ctx)` **después** de unir los grupos y del contraste y
**antes** de guardar. La función aplica la primera regla de `RULES` que corresponde al par y deja
en `facts` cuál fue (`regla`) y con qué versión (`version_reglas`, `ASSESSMENT_RULES_VERSION`):
con eso se reconstruye por qué un par quedó como quedó (P6). Lo que no entra en ninguna regla
sigue el flujo de la 004 (cumple, no cumple, "no se encontró el documento", "no determinado" con
su motivo).

Orden (cada regla es una función `(pair, ctx) -> Combined | None` en su módulo):

1. forma de garantía no elegida (`guarantee_form.py`, T-240): el requisito de una forma de
   garantía no aplica a la oferta que eligió otra («Requisito de la forma elegida», decisión del
   2026-10-10). Va antes que la de externos (T-257, H-C2-1): un requisito de la póliza que el
   catálogo marca externo (la Superintendencia) no aplica a la oferta con pagaré;
2. condición que no se da (`condition.py`, T-394, REQ-205; antes la opción no usada de `options.py`,
   T-257): el requisito condicional cuya condición el pliego pone y la oferta no cumple no aplica,
   con la doble llave; si no se sabe si se da, «no determinado» con la pregunta que nombra la
   condición;
3. presentación física (`presentation.py`, T-257, decisión del 2026-10-12): lo que hay que
   presentar en la Mesa de Entrada y no consta es «no cumple», con el aviso de que puede faltar
   cargarlo;
4. externo (`externals.py`, REQ-063): siempre "falta la hoja de compliance"; con la hoja cargada el punto
   ya se leyó solo con ella (T-507, `evaluate._read_sheet`) y esta regla solo dice que la hoja no trata
   el chequeo (`externals._sheet_gap`);
5. técnico (`technical.py`, REQ-061): hechos y «pendiente del informe técnico» (T-167);
6. no se pudo leer (`unreadable.py`, REQ-064);
7. cuentas (`calculations.py`, REQ-210, T-391): porcentaje de la garantía sobre el total y tope en
   módulos del pagaré, con las dos cifras citadas (los plazos en días están apagados:
   `calculations.ACTIVE_TYPES`); va antes del Portal y no pisa lo que este compara con sus datos;
8. Portal (`portal_facts.py`, REQ-062): T-169, con los criterios del 2026-10-12 (T-257);
9. cumple con aviso de firma (`signature.py`, T-412, REQ-213, ADR-0093): el documento está con sus
   citas y lo único que falta es ver la firma, que no está en el texto; va después de todas las que
   deciden por otra causa;
10. cumple por ausencia (`absence.py`, T-257, decisión del 2026-10-12): el requisito negativo o
   supletorio que nada de la oferta contradice.

`options.marked_rule` (T-285, H-285-1) se retiró en T-394: el paso de la condición la cubre.

Una regla nueva se suma en su lugar de la lista, nada más.

Tres salidas (REQ-120; T-277, `reglas-v13`): lo que cualquiera de estas reglas deja es «cumple» con
fundamento, «no cumple» con cita (o decidido por la regla) o «no determinado» con la pregunta a la
Comisión o el documento que falta nombrado. Las reglas del Portal (`portal_facts.py`) que dejan
condiciones abiertas (`portal_cubre_parte`, `portal_falta_coincidencia`) escriben una pregunta que
nombra la condición y el dato del Portal que sí hay; el resto de los «no determinado» sin pregunta
la recibe de `combine.compose_question`. `combine.cell_problem` comprueba la forma de cada celda.
"""

from django.conf import settings

from evaluon.assessment import (
    absence,
    calculations,
    condition,
    externals,
    guarantee_form,
    portal_facts,
    presentation,
    signature,
    technical,
    unreadable,
)

RULES = (
    guarantee_form.rule,
    condition.rule,
    presentation.rule,
    externals.rule,
    technical.rule,
    unreadable.rule,
    calculations.rule,
    portal_facts.rule,
    signature.rule,
    absence.rule,
)


def apply(pair, ctx):
    """Aplica la primera regla que corresponde y deja el resultado en `pair.combined`.
    Devuelve el nombre de la regla (`facts["regla"]`) o `None` si ninguna rigió. REQ-237: la marca
    del modelo sobre una consulta externa que el catálogo no conoce queda como nota en `facts`."""
    name = _apply(pair, ctx)
    nota = externals.note(pair)
    if nota and pair.combined is not None:
        pair.combined.facts = {**pair.combined.facts, **nota}
    return name


def _apply(pair, ctx):
    for rule in RULES:
        decided = rule(pair, ctx)
        if decided is None:
            continue
        decided.facts = {**decided.facts, "version_reglas": settings.ASSESSMENT_RULES_VERSION}
        pair.combined = decided
        return decided.facts["regla"]
    return None
