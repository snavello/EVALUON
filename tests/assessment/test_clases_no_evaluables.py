"""La evaluación no pide los requisitos que no se evalúan contra la oferta: los posteriores a la
adjudicación y los de la Administración (REQ-206; ADR-0088; T-393). Caso chico y textos
inventados (P4); el modelo es el doble con guion (`fakes.py`)."""

import pytest
from django.utils import timezone

from evaluon.assessment import models as am
from evaluon.assessment.services import evaluate
from evaluon.assessment.services import matrix as matrix_service
from evaluon.assessment.services import technical
from evaluon.offers.services import sheets
from evaluon.tenders import models as tm
from evaluon.tenders.services import validation
from tests.assessment.fakes import model  # noqa: F401 - es una fixture
from tests.assessment.test_evaluate import (  # noqa: F401
    cumple_declaration,
    results_of,
    run_all,
)

pytestmark = pytest.mark.django_db

A = tm.Applicability


def new_version(procedure, user, classes):
    """Una versión validada nueva con la clase de cada requisito (`{número: clase}`)."""
    draft = validation.open_new_version(user, procedure.pk)
    for number, applicability in classes.items():
        row = draft.requirements.get(number=number)
        row.applicability = applicability
        if applicability == A.CONDICIONAL:
            row.depends_on = "si la oferta cotiza en moneda extranjera"
        row.save(update_fields=["applicability", "depends_on"])
    draft.status = tm.VersionStatus.VALIDATED
    draft.validated_at, draft.validated_by = timezone.now(), user
    draft.save(update_fields=["status", "validated_at", "validated_by"])
    return draft


def evaluate_all(user, procedure, offer, model_script=cumple_declaration):
    return run_all(user, procedure, offers=[offer])


def numbers(requirements):
    return [r.number for r in requirements]


def page_numbers(user, procedure):
    page = matrix_service.matrix_page(user, procedure.pk)
    return page, numbers(page.requirements)


# --- Una matriz anterior se evalúa exactamente como antes ---------------------------------------

# Capturado con el código de la rama de integración ANTES de este cambio (matriz del caso chico, todos
# los requisitos con la clase por omisión, el modelo con el guion `cumple_declaration`).
BEFORE = {
    "results": {1: ("cumple", ""), 2: ("sin_documento", ""), 3: ("sin_documento", ""),
                4: ("sin_documento", ""), 5: ("sin_documento", ""), 6: ("sin_documento", ""),
                7: ("sin_documento", ""), 8: ("sin_documento", ""), 9: ("sin_documento", "")},
    "counts": {"pairs": 9, "by_outcome": {"cumple": 1, "sin_documento": 8}, "by_doubt": {},
               "questions": 8, "by_rule": {"sin_regla": 6, "tecnico_hechos": 3}},
    "grid": [1, 2, 3, 4, 5, 6, 7, 8, 9],
    "status": ({"sin_evaluar": 0, "propuesto": 9, "confirmado": 0, "corregido": 0,
                "rechazado": 0}, {"cumple": 1, "sin_documento": 8}),
}


def test_a_matrix_from_before_the_feature_is_evaluated_exactly_as_it_was(
        offer, operator_user, procedure, model):
    """REQ-206: con todos los requisitos en «obligatorio para todos» (la clase por omisión), una
    evaluación completa da lo mismo que antes de la feature: los mismos resultados, las mismas
    cuentas de la corrida y la misma grilla del Cuadro."""
    version = procedure.matrix_versions.get(number=1)
    assert set(version.requirements.values_list("applicability", flat=True)) == {A.TODOS}
    model.evaluates(cumple_declaration)
    _, runs = evaluate_all(operator_user, procedure, offer)
    run = runs[0]
    assert {n: (r.outcome, r.doubt) for n, r in sorted(results_of(run).items())} == BEFORE["results"]
    assert {k: run.counts[k] for k in BEFORE["counts"]} == BEFORE["counts"]
    page, grid = page_numbers(operator_user, procedure)
    assert grid == BEFORE["grid"] and len(page.cells) == 9
    status = page.statuses[0]
    assert (status.by_state, status.by_outcome) == BEFORE["status"]
    assert numbers(sheets.evaluable_requirements(version)) == numbers(
        sheets.firm_requirements(version))


# --- Una matriz con un requisito de cada clase ---------------------------------------------------


@pytest.fixture
def four_classes(procedure, operator_user):
    """La versión 2: el requisito 1 queda para todos, el 2 condicional, el 3 posterior a la
    adjudicación y el 4 de la Administración."""
    return new_version(procedure, operator_user,
                       {2: A.CONDICIONAL, 3: A.POSTERIOR, 4: A.ADMINISTRACION})


def test_one_requirement_of_each_class_evaluates_three_and_leaves_the_fourth_out(
        offer, operator_user, procedure, model, four_classes):
    """REQ-206: de cuatro requisitos, uno de cada clase, la evaluación pide los tres que se
    evalúan contra la oferta y deja afuera el posterior y el de la Administración; el pedido
    guarda solo los requisitos que se evalúan y la corrida cuenta solo esos puntos."""
    model.evaluates(cumple_declaration)
    request, runs = evaluate_all(operator_user, procedure, offer)
    assert request.matrix_version == four_classes
    evaluated = numbers(sheets.evaluable_requirements(four_classes))
    assert evaluated == [1, 2, 5, 6, 7, 8, 9]
    got = results_of(runs[0])
    assert sorted(got) == evaluated
    assert 3 not in got and 4 not in got
    assert runs[0].counts["pairs"] == 7


def test_the_two_classes_that_are_not_evaluated_are_not_sent_to_the_model(
        offer, operator_user, procedure, model, four_classes):
    """REQ-206: ninguna lectura del modelo nombra el texto de un requisito posterior o de la
    Administración."""
    skipped = []
    for number in (3, 4):
        row = four_classes.requirements.get(number=number)
        skipped.append(sheets.requirement_text(row))
    kept = sheets.requirement_text(four_classes.requirements.get(number=1))
    model.evaluates(cumple_declaration)
    evaluate_all(operator_user, procedure, offer)
    sent = [c.requirement for c in model.calls]
    assert any(kept in text or text in kept for text in sent)
    for text in skipped:
        assert text and not any(text in s for s in sent)


def test_a_request_that_names_a_requirement_of_those_classes_is_refused_with_a_reason(
        offer, operator_user, procedure, four_classes):
    """REQ-206: pedir expresamente un requisito posterior o de la Administración se rechaza, con
    su motivo y su hecho en el registro; uno de los que sí se evalúan se acepta."""
    for number in (3, 4):
        with pytest.raises(evaluate.EvaluationRefused) as refused:
            evaluate.request_evaluation(operator_user, procedure, offers=[offer],
                                        requirements=[four_classes.requirements.get(number=number)])
        assert refused.value.reason == "invalid_request"
        assert "no se evalúan contra la oferta" in str(refused.value)
    assert not am.Request.objects.exists()
    ok = evaluate.request_evaluation(operator_user, procedure, offers=[offer],
                                     requirements=[four_classes.requirements.get(number=1)])
    assert ok.request.requirements == [four_classes.requirements.get(number=1).pk]


def test_the_grid_and_the_totals_of_the_cuadro_are_those_of_the_evaluable_requirements(
        offer, operator_user, procedure, model, four_classes):
    """REQ-206: el Cuadro no tiene filas de los requisitos que no se evalúan y sus cuentas
    suman los puntos de los evaluables (siete de nueve); la ficha de la oferta sigue con los
    nueve firmes."""
    model.evaluates(cumple_declaration)
    evaluate_all(operator_user, procedure, offer)
    page, grid = page_numbers(operator_user, procedure)
    assert page.version == four_classes
    assert grid == [1, 2, 5, 6, 7, 8, 9] and len(page.cells) == 7
    status = page.statuses[0]
    assert sum(status.by_state.values()) == 7
    assert sum(status.by_outcome.values()) == 7
    assert numbers(sheets.firm_requirements(four_classes)) == [1, 2, 3, 4, 5, 6, 7, 8, 9]


def test_the_technical_rows_follow_the_same_definition(
        offer, operator_user, procedure, model):
    """REQ-206: una fila técnica por renglón que es posterior a la adjudicación no figura entre
    las filas técnicas de la oferta; las otras sí."""
    before = technical.item_rows(offer)
    assert sorted(r.number for r in before.values()) == [6, 7, 8]
    new_version(procedure, operator_user, {7: A.POSTERIOR})
    after = technical.item_rows(offer)
    assert sorted(r.number for r in after.values()) == [6, 8]


# --- Lo ya guardado cuando una versión nueva cambia la clase ------------------------------------


def test_results_already_saved_stay_when_a_requirement_changes_class_and_come_back(
        offer, operator_user, procedure, model):
    """REQ-206: una evaluación hecha antes conserva sus resultados. Cuando una versión nueva pasa
    el requisito a una clase que no se evalúa, el resultado queda guardado (de su corrida y de su
    versión) pero deja de ser el vigente del Cuadro de la versión nueva; cuando otra versión lo
    devuelve a «obligatorio para todos», vuelve a pedirse y su resultado vigente es el nuevo."""
    model.evaluates(cumple_declaration)
    _, first = evaluate_all(operator_user, procedure, offer)
    old = first[0].results.get(requirement__number=1)
    assert old.outcome == "cumple"
    page, grid = page_numbers(operator_user, procedure)
    assert 1 in grid and page.cells[(offer.pk, old.requirement_id)].result == old

    # Sentido 1: la versión nueva pasa el requisito 1 a «posterior»; todavía no se evaluó.
    v2 = new_version(procedure, operator_user, {1: A.POSTERIOR})
    page, grid = page_numbers(operator_user, procedure)
    assert page.version.number == 1 and page.newer_version == v2     # la grilla sigue en la 1
    assert page.cells[(offer.pk, old.requirement_id)].result == old   # vigente hasta evaluar

    _, second = evaluate_all(operator_user, procedure, offer)
    assert 1 not in results_of(second[0])
    page, grid = page_numbers(operator_user, procedure)
    assert page.version == v2 and 1 not in grid
    assert am.Result.objects.get(pk=old.pk).outcome == "cumple"       # sigue guardado
    assert am.Result.objects.filter(offer=offer, requirement__number=1).count() == 1
    assert all(cell.result is None or cell.result.requirement.number != 1
               for cell in page.cells.values())
    print("SENTIDO 1: guardado =", am.Result.objects.get(pk=old.pk).outcome,
          "| en el Cuadro de la v2: filas", grid)

    # Sentido 2: otra versión lo devuelve a «obligatorio para todos».
    v3 = new_version(procedure, operator_user, {1: A.TODOS})
    page, grid = page_numbers(operator_user, procedure)
    assert page.version == v2 and 1 not in grid and page.newer_version == v3
    _, third = evaluate_all(operator_user, procedure, offer)
    assert results_of(third[0])[1].outcome == "cumple"
    page, grid = page_numbers(operator_user, procedure)
    assert page.version == v3 and 1 in grid
    current = page.cells[(offer.pk, v3.requirements.get(number=1).pk)].result
    assert current.run == third[0] and current.pk != old.pk
    assert am.Result.objects.filter(offer=offer, requirement__number=1).count() == 2
    print("SENTIDO 2: vigente de la v3 =", current.outcome, "de la corrida", current.run.number,
          "| el de la v1 sigue guardado en la corrida", old.run.number)
