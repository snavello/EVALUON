"""`matriz_evaluacion.counts` es público y `compute` da el mismo estado y los textos de «Por hacer»
(REQ-145; T-342; feature 025, T-377: las cuentas son las de `por_hacer`, con «punto» como unidad y
sin las preguntas como pendiente aparte, REQ-190). Caso chico inventado (P4)."""

import pytest

from evaluon.assessment import models as am
from evaluon.journey import memo
from evaluon.journey.stages import base, matriz_evaluacion
from tests.assessment.test_matrix import add_run, decide, requirement

pytestmark = pytest.mark.django_db


def test_counts_sin_evaluacion(procedure, two_offers, operator_user):
    """REQ-145: sin evaluación todas las cuentas son cero."""
    page = memo.matrix_page(operator_user, procedure.pk)
    assert tuple(matriz_evaluacion.counts(page)) == (0, 0, 0)


def test_counts_y_compute_coinciden(procedure, offer, operator_user, evaluator_user):
    """REQ-145: las cuentas públicas suman lo que `compute` informa y el texto no cambia."""
    declaration = requirement(procedure, "declaración jurada")
    registry = requirement(procedure, "constancia de inscripción")
    saved = add_run(operator_user, procedure, offer,
                    {declaration: "cumple", registry: "cumple"})
    found = matriz_evaluacion.counts(memo.matrix_page(operator_user, procedure.pk))
    # T-442 (REQ-226): lo que el sistema propone como «cumple» no es «para revisar»: es una sugerencia.
    assert found.points == 0 and found.pending == 0
    stage = matriz_evaluacion.compute(operator_user, procedure)
    assert stage.state == base.A_DECIDIR and stage.pending == found.pending == 0
    assert stage.suggestions == 2
    assert stage.detail == "Por hacer: 2 propuestos por el sistema, sin confirmar."

    decide(evaluator_user, saved[declaration.pk], am.Action.CONFIRMAR)
    found = matriz_evaluacion.counts(memo.matrix_page(operator_user, procedure.pk))
    stage = matriz_evaluacion.compute(operator_user, procedure)
    assert found.pending == stage.pending == 0 and stage.suggestions == 1
    assert stage.detail == "Por hacer: 1 propuesto por el sistema, sin confirmar."


# --- Los otros tres tipos de cuenta (hallazgo 2 del testeador) -------------------------------
# Los textos son los que `compute` ya daba en main; se corrieron contra main antes de fijarlos.

from django.utils import timezone  # noqa: E402

from evaluon.assessment.services import technical  # noqa: E402
from evaluon.tenders import models as m  # noqa: E402
from tests.assessment.test_matrix import open_matrix  # noqa: E402
from tests.journey.test_stage_matriz_evaluacion import (  # noqa: E402,F401
    ask,
    declaration,
    registry,
    technical_offer,
)


def _page(user, procedure):
    return memo.matrix_page(user, procedure.pk)


def test_preguntas_abiertas(procedure, offer, operator_user, evaluator_user, declaration):  # noqa: F811
    """REQ-190: una pregunta abierta de un punto ya decidido NO suma a `pending`: la etapa queda
    lista (la pregunta se sigue viendo en su punto, pero no es un pendiente aparte)."""
    saved = add_run(operator_user, procedure, offer, {declaration: "cumple"})
    result = saved[declaration.pk]
    decide(evaluator_user, result, am.Action.CONFIRMAR)
    ask(procedure, offer, declaration, result)
    found = matriz_evaluacion.counts(_page(operator_user, procedure))
    assert tuple(found) == (0, 0, 0) and found.pending == 0
    stage = matriz_evaluacion.compute(operator_user, procedure)
    assert (stage.state, stage.pending) == (base.LISTA, 0)
    assert stage.detail == "No queda nada por hacer."


def test_ok_tecnico_pendiente(procedure, technical_offer, declaration,  # noqa: F811
                              operator_user, evaluator_user):
    """REQ-145: las filas técnicas sin ok cuentan una vez por oferta en `reports`."""
    _, saved = technical_offer
    decide(evaluator_user, saved[declaration.pk], am.Action.CONFIRMAR)
    found = matriz_evaluacion.counts(_page(operator_user, procedure))
    assert tuple(found) == (0, 1, 0) and found.pending == 1
    stage = matriz_evaluacion.compute(operator_user, procedure)
    assert (stage.state, stage.pending) == (base.A_DECIDIR, 1)
    assert stage.detail == "Por hacer: 1 informe técnico por cargar."


def test_descarte_propuesto(procedure, offer, operator_user, declaration):  # noqa: F811
    """REQ-145: un descarte propuesto sin decidir suma a `discards`, junto con su punto."""
    open_matrix()
    m.Consequence.objects.create(
        requirement=declaration, consequence_type="desestimacion", grounds=[],
        origin="persona", chosen=True, chosen_by=operator_user, chosen_at=timezone.now(),
        chosen_note="El pliego desestima sin subsanar.")
    add_run(operator_user, procedure, offer, {declaration: "no_cumple"})
    found = matriz_evaluacion.counts(_page(operator_user, procedure))
    assert tuple(found) == (0, 0, 1) and found.pending == 1
    stage = matriz_evaluacion.compute(operator_user, procedure)
    assert (stage.state, stage.pending, stage.suggestions) == (base.A_DECIDIR, 1, 1)
    assert stage.detail == ("Por hacer: 1 observación por decidir; 1 propuesto por el sistema, "
                            "sin confirmar.")


def test_los_tipos_juntos(procedure, technical_offer, offer, declaration,  # noqa: F811
                          operator_user, evaluator_user):
    """REQ-145, REQ-190: la suma de `pending` es la de las tres cuentas; la pregunta abierta de un
    punto por decidir no suma aparte (el punto cuenta una vez)."""
    other = add_run(operator_user, procedure, offer, {declaration: "cumple"})
    ask(procedure, offer, declaration, other[declaration.pk])
    found = matriz_evaluacion.counts(_page(evaluator_user, procedure))
    assert tuple(found) == (0, 1, 0) and found.pending == 1
    assert matriz_evaluacion.compute(evaluator_user, procedure).pending == 1
