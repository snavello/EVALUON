"""Las consultas externas pendientes y las preguntas abiertas cuentan solo los requisitos que se
evalúan en la versión de la grilla del Cuadro (REQ-206; ADR-0088; T-409; hallazgo H1 de T-393).
Caso chico inventado (P4): un procedimiento de nueve requisitos y una oferta, con evaluaciones
guardadas a mano en cada versión de la matriz."""

import pytest
from django.utils import timezone

from evaluon.assessment import models as am
from evaluon.assessment.services import compliance, evaluate, grid, questions, review
from evaluon.assessment.services import matrix as matrix_service
from evaluon.offers.services import sheets
from evaluon.tenders import models as tm
from evaluon.tenders.services import validation
from tests.assessment.test_clases_no_evaluables import A, new_version
from tests.assessment.test_matrix import add_run

pytestmark = pytest.mark.django_db

EXTERNO = (am.Outcome.NO_DETERMINADO, am.Doubt.EXTERNO)
DUDA = (am.Outcome.NO_DETERMINADO, am.Doubt.DUDA)
CUMPLE = am.Outcome.CUMPLE


def row(version, number):
    return version.requirements.get(number=number)


def save(user, procedure, offer, version, outcomes):
    """Guarda una evaluación de la versión con `{número: resultado}`; devuelve `{número: res.}`."""
    saved = add_run(user, procedure, offer,
                    {row(version, n): wanted for n, wanted in outcomes.items()},
                    version=version)
    return {n: saved[row(version, n).pk] for n in outcomes}


def ask(procedure, offer, version, number, result):
    return am.Question.objects.create(
        procedure=procedure, requirement=row(version, number), offer=offer, result=result,
        text="¿El documento presentado está vigente?", reason="externo")


def open_numbers(user, procedure):
    return sorted(r.question.requirement.number for r in questions.question_list(user, procedure)
                  if r.is_open)


def pending_numbers(offer):
    return [r.requirement.number for r in compliance.external_results(offer)]


@pytest.fixture
def v1(procedure, offer, operator_user):
    """La versión 1 evaluada: el 2 y el 3 piden la hoja de compliance, el 4 queda en duda; hay
    una pregunta abierta en el 3 y otra en el 4."""
    version = procedure.matrix_versions.get(number=1)
    rest = {n: CUMPLE for n in (1, 5, 6, 7, 8, 9)}
    saved = save(operator_user, procedure, offer, version,
                 {2: EXTERNO, 3: EXTERNO, 4: DUDA, **rest})
    return type("V1", (), {
        "version": version, "saved": saved,
        "q3": ask(procedure, offer, version, 3, saved[3]),
        "q4": ask(procedure, offer, version, 4, saved[4])})()


def test_a_single_version_counts_what_the_old_code_counted(procedure, offer, operator_user, v1):
    """REQ-206: con una sola versión de la matriz, las consultas externas pendientes y las
    preguntas abiertas son las mismas que daba el código anterior (todos los resultados vigentes)."""
    legacy = sorted(r.requirement.number for r in evaluate.current_results([offer]).values()
                    if r.outcome == am.Outcome.NO_DETERMINADO and r.doubt == am.Doubt.EXTERNO)
    assert legacy == [2, 3] == pending_numbers(offer)
    assert open_numbers(operator_user, procedure) == [3, 4]
    page = matrix_service.matrix_page(operator_user, procedure.pk)
    assert page.statuses[0].externals_pending == 2
    assert len(questions.question_list(operator_user, procedure)) == 2


def test_a_new_version_without_class_changes_does_not_count_the_old_one(
        procedure, offer, operator_user, v1):
    """REQ-206 (la reproducción de H1): con una versión 2 sin cambiar ninguna clase y evaluada, lo
    que resolvió la versión 2 no deja externos pendientes ni preguntas abiertas por los
    resultados de la versión 1, que siguen guardados."""
    version2 = new_version(procedure, operator_user, {})
    save(operator_user, procedure, offer, version2, {n: CUMPLE for n in range(1, 10)})
    page = matrix_service.matrix_page(operator_user, procedure.pk)
    assert page.version == version2
    assert sum(1 for c in page.cells.values() if c.reason == am.Doubt.EXTERNO) == 0
    assert page.statuses[0].externals_pending == 0
    assert pending_numbers(offer) == []
    assert open_numbers(operator_user, procedure) == []
    # Nada guardado se borra: la pregunta y el resultado de la versión 1 siguen ahí.
    assert am.Question.objects.filter(procedure=procedure).count() == 2
    assert am.Result.objects.filter(offer=offer).count() == 18
    # El historial se ve: la lista trae solo las abiertas que cuentan; ninguna del pasado.
    assert [r.is_open for r in questions.question_list(operator_user, procedure)] == []


def test_a_requirement_that_becomes_posterior_stops_counting(
        procedure, offer, operator_user, evaluator_user, v1):
    """REQ-206: el requisito que pasa a «posterior» deja de contar en las consultas externas y en
    las preguntas abiertas (su pregunta no se lista como abierta ni su respuesta alcanza el
    punto); los demás siguen contando con el resultado de la versión nueva."""
    version2 = new_version(procedure, operator_user, {3: A.POSTERIOR})
    saved2 = save(operator_user, procedure, offer, version2,
                  {2: EXTERNO, 4: CUMPLE, **{n: CUMPLE for n in (1, 5, 6, 7, 8, 9)}})
    ask(procedure, offer, version2, 2, saved2[2])
    questions.answer(evaluator_user, v1.q3.pk, "Está vigente.", am.AnswerScope.PAR)
    page = matrix_service.matrix_page(operator_user, procedure.pk)
    assert 3 not in [r.number for r in page.requirements]
    assert page.statuses[0].externals_pending == 1
    assert pending_numbers(offer) == [2]
    assert open_numbers(operator_user, procedure) == [2]
    assert not any(r.question.pk == v1.q3.pk and r.is_open
                   for r in questions.question_list(operator_user, procedure))
    # La respuesta sobre el requisito que ya no se evalúa no pide evaluar de nuevo ese punto.
    assert [r.number for _, r, _ in questions.answered_pairs(procedure).pairs] == []
    assert am.Result.objects.get(pk=v1.saved[3].pk).outcome == am.Outcome.NO_DETERMINADO


def test_back_to_all_in_a_third_version_the_requirement_counts_again(
        procedure, offer, operator_user, v1):
    """REQ-206: si en la versión 3 el requisito vuelve a «todos» y se evalúa, vuelve a contar con el
    resultado nuevo (el de la versión 3), no con el de la versión 1."""
    version2 = new_version(procedure, operator_user, {3: A.POSTERIOR})
    save(operator_user, procedure, offer, version2, {n: CUMPLE for n in (1, 2, 4, 5, 6, 7, 8, 9)})
    assert pending_numbers(offer) == []
    version3 = new_version(procedure, operator_user, {3: A.TODOS})
    saved3 = save(operator_user, procedure, offer, version3,
                  {3: EXTERNO, **{n: CUMPLE for n in (1, 2, 4, 5, 6, 7, 8, 9)}})
    ask(procedure, offer, version3, 3, saved3[3])
    assert pending_numbers(offer) == [3]
    assert [r.pk for r in compliance.external_results(offer)] == [saved3[3].pk]
    assert open_numbers(operator_user, procedure) == [3]
    assert matrix_service.matrix_page(operator_user, procedure.pk).statuses[0].externals_pending == 1


def test_the_commission_can_still_decide_a_point_of_the_grid_version(
        procedure, offer, operator_user, evaluator_user, v1):
    """REQ-206: una decisión de la Comisión sobre un punto de la versión de la grilla se sigue
    pudiendo tomar y cambia lo que queda pendiente."""
    version2 = new_version(procedure, operator_user, {4: A.ADMINISTRACION})
    saved2 = save(operator_user, procedure, offer, version2,
                  {2: EXTERNO, 3: EXTERNO, **{n: CUMPLE for n in (1, 5, 6, 7, 8, 9)}})
    assert pending_numbers(offer) == [2, 3]
    review.decide(evaluator_user, saved2[2].pk, am.Action.CORREGIR,
                  outcome_after=am.Outcome.CUMPLE, note="Se trajo la constancia.")
    page = matrix_service.matrix_page(operator_user, procedure.pk)
    cell = page.cells[(offer.pk, row(version2, 2).pk)]
    assert cell.state == "corregido"
    assert pending_numbers(offer) == [3]
    assert tm.MatrixVersion.objects.filter(procedure=procedure).count() == 2


def _version_with_every_class_and_state(procedure, user):
    """Una versión validada con las 9 filas de siempre y 16 más (10 a 25), una por cada clase (4)
    y cada estado de requisito (4). Devuelve la versión y los números que deben evaluarse."""
    draft = validation.open_new_version(user, procedure.pk)
    base = draft.requirements.get(number=1)
    classes = [A.TODOS, A.CONDICIONAL, A.POSTERIOR, A.ADMINISTRACION]
    states = [tm.RequirementState.PROPUESTO, tm.RequirementState.CONFIRMADO,
              tm.RequirementState.SUGERIDO, tm.RequirementState.QUITADO]
    evaluated = [r.number for r in draft.requirements.all()]
    number = 10
    for state in states:
        for applicability in classes:
            clone = tm.Requirement.objects.get(pk=base.pk)
            clone.pk, clone.number = None, number
            clone.state, clone.applicability = state, applicability
            clone.depends_on = "si cotiza en moneda extranjera" if applicability == A.CONDICIONAL else ""
            clone.doubt_reason = "no_coinciden" if state == tm.RequirementState.SUGERIDO else ""
            clone.save()
            quote = base.quotes.get()
            quote.pk, quote.requirement = None, clone
            quote.save()
            if (state in (tm.RequirementState.PROPUESTO, tm.RequirementState.CONFIRMADO)
                    and applicability in (A.TODOS, A.CONDICIONAL)):
                evaluated.append(number)
            number += 1
    draft.status = tm.VersionStatus.VALIDATED
    draft.validated_at, draft.validated_by = timezone.now(), user
    draft.save(update_fields=["status", "validated_at", "validated_by"])
    return draft, sorted(evaluated)


def test_the_sql_rule_and_the_python_rule_say_the_same_for_every_class_and_state(
        procedure, offer, operator_user):
    """REQ-206: con una versión de las cuatro clases y los cuatro estados, un resultado «externo» y
    una pregunta abierta en cada requisito, lo que deja pasar la regla en SQL (`grid.in_grid`,
    por `question_list`, `external_results_by_offer` y la consulta directa) es exactamente lo que
    devuelve `sheets.evaluable_requirements`."""
    version, expected = _version_with_every_class_and_state(procedure, operator_user)
    rows = list(version.requirements.order_by("number"))
    saved = add_run(operator_user, procedure, offer, {r: EXTERNO for r in rows}, version=version)
    for r in rows:
        am.Question.objects.create(
            procedure=procedure, requirement=r, offer=offer, result=saved[r.pk],
            text="¿Está vigente?", reason="externo")
    assert [r.number for r in sheets.evaluable_requirements(version)] == expected
    assert len(expected) == 9 + 4 and len(rows) == 25
    offers = procedure.offers.all()
    assert sorted(tm.Requirement.objects.filter(
        version=version).filter(
        pk__in=am.Question.objects.filter(grid.in_grid(offers)).values("requirement")
    ).values_list("number", flat=True)) == expected
    assert sorted(r.requirement.number for r in am.Result.objects.filter(grid.in_grid(offers))
                  ) == expected
    assert open_numbers(operator_user, procedure) == expected
    assert [r.requirement.number for r in
            compliance.external_results_by_offer([offer])[offer.pk]] == expected


def test_a_pair_answer_of_a_requirement_that_is_no_longer_evaluated_offers_nothing(
        procedure, offer, operator_user, evaluator_user, v1):
    """REQ-206: con los alcances par y requisito, la respuesta a una pregunta
    de un requisito que la grilla ya no evalúa no ofrece evaluar de nuevo ese punto; con uno que
    sí se evalúa, el alcance «par» lo sigue ofreciendo."""
    version2 = new_version(procedure, operator_user, {3: A.POSTERIOR})
    saved2 = save(operator_user, procedure, offer, version2,
                  {2: EXTERNO, **{n: CUMPLE for n in (1, 4, 5, 6, 7, 8, 9)}})
    q2 = ask(procedure, offer, version2, 2, saved2[2])
    q3 = ask(procedure, offer, version2, 3, v1.saved[3])  # el 3 de la versión 2 es posterior
    for scope in (am.AnswerScope.PAR, am.AnswerScope.REQUISITO):
        answer = questions.answer(evaluator_user, q3.pk, "Sí.", scope).answer
        assert questions.affected_pairs(answer) == []
        assert questions.decided_pairs(answer) == []
    par = questions.answer(evaluator_user, q2.pk, "Sí.", am.AnswerScope.PAR).answer
    assert [(o.pk, r.number) for o, r in questions.affected_pairs(par)] == [(offer.pk, 2)]
