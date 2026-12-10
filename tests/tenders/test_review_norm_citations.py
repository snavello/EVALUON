"""T-468 (spec 032, REQ-238; ADR-0104 decisión 8, ADR-0105): quitar un artículo de norma citado
por un requisito. Pasa por `review.correct` con `norm_citations_removed`, solo en borrador y solo
el evaluador; queda en el historial con el antes, el después, quién y cuándo; la versión nueva
conserva lo quitado. Datos inventados (P4)."""

import pytest
from django.utils import timezone

from evaluon.accounts.permissions import RoleRejected
from evaluon.tenders import models as m
from evaluon.tenders.services import review
from evaluon.tenders.services import validation as service
from tests.tenders.scripted import PAGO, script  # noqa: F401
from tests.tenders.test_review import case, counts, rejected, req, validate  # noqa: F401
from tests.tenders.test_validation import ready, requirement_with  # noqa: F401,F811

pytestmark = pytest.mark.django_db


def cite(article, inciso="", state="resuelta", norma="Decreto 1/2000", unit_id=None,
         quitada=False):
    return {"texto_citado": f"artículo {article} del {norma}", "norma": norma,
            "articulo": article, "inciso": inciso, "estado": state, "unit_id": unit_id,
            "corpus_version": "c-1", "quitada": quitada}


def with_citations(requirement, entries):
    m.Requirement.objects.filter(pk=requirement.pk).update(norm_citations=entries)
    requirement.refresh_from_db()
    return requirement


def test_removing_a_citation_marks_it_and_keeps_the_rest(evaluator_user, case):  # noqa: F811
    """REQ-238: quitar el índice 1 marca solo esa cita `quitada`; las demás y el resto del
    requisito quedan como estaban; la entrada no se borra."""
    requirement = with_citations(req(case, PAGO), [cite("7", "m"), cite("9"), cite("3")])
    review.correct(evaluator_user, requirement.pk, norm_citations_removed=[1])
    requirement.refresh_from_db()
    assert [c["quitada"] for c in requirement.norm_citations] == [False, True, False]
    assert [c["articulo"] for c in requirement.norm_citations] == ["7", "9", "3"]
    assert requirement.category == "economico"


def test_the_removal_is_in_the_history_with_before_after_who_and_when(  # noqa: F811
        evaluator_user, case):
    """REQ-238: el cambio guarda el antes y el después de la lista, quién y cuándo, como una
    corrección; el hecho de auditoría lo registra."""
    requirement = with_citations(req(case, PAGO), [cite("7", "m"), cite("9")])
    started = timezone.now()
    done = review.correct(evaluator_user, requirement.pk, norm_citations_removed=[0])
    change = m.RequirementChange.objects.get(requirement=requirement)
    assert change.action == "corregir" and change.user == evaluator_user
    assert change.at >= started and change.event == done.events[0]
    assert [c["quitada"] for c in change.before["norm_citations"]] == [False, False]
    assert [c["quitada"] for c in change.after["norm_citations"]] == [True, False]
    assert done.events[0].detail["after"]["norm_citations"][0]["quitada"] is True
    page = review.history(evaluator_user, requirement.pk)
    assert page.current["norm_citations"][0]["quitada"] is True


def test_several_at_once_and_an_already_removed_one_is_refused(evaluator_user, case):  # noqa: F811
    """REQ-238: se pueden quitar varias juntas; quitar una ya quitada, o un índice que no existe,
    se rechaza sin cambiar nada y deja el rechazo registrado."""
    requirement = with_citations(req(case, PAGO), [cite("7"), cite("9"), cite("3")])
    review.correct(evaluator_user, requirement.pk, norm_citations_removed=["0", 2])
    requirement.refresh_from_db()
    assert [c["quitada"] for c in requirement.norm_citations] == [True, False, True]
    before = counts()
    with pytest.raises(review.ReviewRefused) as error:
        review.correct(evaluator_user, requirement.pk, norm_citations_removed=[0])
    assert error.value.reason == "norm_citation_already_removed"
    for bad in ([5], ["x"], [-1], ["²"], ["١"]):
        with pytest.raises(review.ReviewRefused) as error:
            review.correct(evaluator_user, requirement.pk, norm_citations_removed=bad)
        assert error.value.reason == "norm_citation_unknown"
    assert counts() == before
    assert rejected("norm_citation_unknown").count() == 5
    requirement.refresh_from_db()
    assert [c["quitada"] for c in requirement.norm_citations] == [True, False, True]


def test_nothing_to_remove_changes_nothing(evaluator_user, case):  # noqa: F811
    """REQ-238: sin índices y sin otro cambio no hay corrección (como hoy)."""
    requirement = with_citations(req(case, PAGO), [cite("7")])
    with pytest.raises(review.ReviewRefused) as error:
        review.correct(evaluator_user, requirement.pk, norm_citations_removed=[])
    assert error.value.reason == "nothing_to_change"


def test_a_confirmed_requirement_goes_back_to_proposed(evaluator_user, case):  # noqa: F811
    """REQ-238: quitar un artículo es una corrección: un requisito confirmado vuelve a quedar
    sin confirmar, como con cualquier otra corrección."""
    requirement = with_citations(req(case, PAGO), [cite("7")])
    m.Requirement.objects.filter(pk=requirement.pk).update(state="confirmado")
    review.correct(evaluator_user, requirement.pk, norm_citations_removed=[0])
    requirement.refresh_from_db()
    assert requirement.state == "propuesto"


def test_a_validated_version_refuses_the_removal(evaluator_user, case):  # noqa: F811
    """REQ-238: en una versión validada no se quita nada: se rechaza antes de escribir y el
    rechazo queda registrado."""
    requirement = with_citations(req(case, PAGO), [cite("7")])
    validate(case, evaluator_user)
    before = counts()
    with pytest.raises(review.ReviewRefused) as error:
        review.correct(evaluator_user, requirement.pk, norm_citations_removed=[0])
    assert error.value.reason == "version_not_draft"
    assert counts() == before and rejected("version_not_draft").count() == 1
    requirement.refresh_from_db()
    assert requirement.norm_citations[0]["quitada"] is False


def test_the_operator_cannot_remove_it(operator_user, case):  # noqa: F811
    """REQ-238: quitar es del evaluador de la Comisión; el operador recibe el rechazo de rol y
    no cambia nada."""
    requirement = with_citations(req(case, PAGO), [cite("7")])
    before = counts()
    with pytest.raises(RoleRejected):
        review.correct(operator_user, requirement.pk, norm_citations_removed=[0])
    assert counts() == before
    requirement.refresh_from_db()
    assert requirement.norm_citations[0]["quitada"] is False


def test_a_new_version_keeps_what_was_removed(operator_user, evaluator_user, ready):  # noqa: F811
    """REQ-238: lo que se quitó en el borrador sigue quitado en la versión validada y en la
    nueva; lo que quedó sin tocar vale como confirmado y llega igual."""
    pago = with_citations(requirement_with(ready, PAGO), [cite("7", "m"), cite("9")])
    review.correct(evaluator_user, pago.pk, norm_citations_removed=[1])
    validated = service.validate(evaluator_user, ready.pk)
    expected = [cite("7", "m"), cite("9", quitada=True)]
    assert validated.requirements.get(number=pago.number).norm_citations == expected
    new = service.open_new_version(operator_user, validated.procedure_id)
    assert new.requirements.get(number=pago.number).norm_citations == expected
