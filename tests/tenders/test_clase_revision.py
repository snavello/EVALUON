"""La Comisión corrige la clase del requisito y la valida con el resto de la matriz (T-389;
REQ-206; plan 028, «REQ-206 · Clase del requisito»; ADR-0088; principios P3 y P6).

Pliego sintético de tres renglones (`scripted.py`); sin datos reales (P4).
"""

import pytest

from evaluon.accounts.permissions import RoleRejected
from evaluon.audit.models import AuditEvent, EventType, Outcome
from evaluon.tenders import models as m
from evaluon.tenders.services import review
from evaluon.tenders.services import validation as service
from tests.tenders.scripted import GARANTIA, PAGO, script  # noqa: F401  (fixture)
from tests.tenders.test_review import case, rejected, req  # noqa: F401  (fixture y ayudas)
from tests.tenders.test_validation import finish_review

pytestmark = pytest.mark.django_db


def saved(requirement):
    requirement.refresh_from_db()
    return requirement.applicability, requirement.depends_on


def test_changing_the_class_leaves_history_and_the_fact(evaluator_user, case):
    """REQ-206: cambiar la clase deja la fila de historial con antes y después, el hecho
    `requirement_change`, y vuelve a propuesto un requisito confirmado."""
    requirement = req(case, PAGO)
    m.Requirement.objects.filter(pk=requirement.pk).update(state="confirmado")
    before_events = AuditEvent.objects.filter(event_type=EventType.REQUIREMENT_CHANGE).count()

    done = review.correct(evaluator_user, requirement.pk, applicability="posterior")

    assert saved(requirement) == ("posterior", "")
    assert requirement.state == "propuesto"
    change = m.RequirementChange.objects.get(requirement=requirement)
    assert change.action == "corregir" and change.user == evaluator_user
    assert change.before["applicability"] == "todos"
    assert change.after["applicability"] == "posterior"
    assert change.before["depends_on"] == "" and change.after["depends_on"] == ""
    assert change.before["state"] == "confirmado" and change.after["state"] == "propuesto"
    event = done.events[0]
    assert change.event == event and event.event_type == EventType.REQUIREMENT_CHANGE
    assert event.outcome == Outcome.OK and event.user == evaluator_user
    assert event.detail["action"] == "corregir"
    assert event.detail["before"]["applicability"] == "todos"
    assert event.detail["after"]["applicability"] == "posterior"
    assert AuditEvent.objects.filter(
        event_type=EventType.REQUIREMENT_CHANGE).count() == before_events + 1
    print("HISTORIAL", change.before, "->", change.after)
    print("HECHO", event.detail["action"], event.detail["before"]["applicability"], "->",
          event.detail["after"]["applicability"], event.outcome)


def test_a_conditional_row_keeps_a_literal_depends_on(evaluator_user, case):
    """REQ-206: una fila condicional guarda de qué depende, si es un tramo literal de su
    cita; los espacios y los saltos de línea valen por un espacio."""
    requirement = req(case, GARANTIA)
    quote = requirement.quotes.get().text
    piece = " ".join(quote.split())[:30]

    review.correct(evaluator_user, requirement.pk, applicability="condicional",
                   depends_on=piece)

    assert saved(requirement) == ("condicional", piece)
    change = m.RequirementChange.objects.get(requirement=requirement)
    assert change.after["depends_on"] == piece and change.before["depends_on"] == ""


def test_a_depends_on_that_is_not_literal_is_refused(evaluator_user, case):
    """REQ-206: un «depende de» que no está en la cita se rechaza, deja el hecho `rejected` y
    no cambia nada."""
    requirement = req(case, GARANTIA)
    changes = m.RequirementChange.objects.count()

    with pytest.raises(review.ReviewRefused) as error:
        review.correct(evaluator_user, requirement.pk, applicability="condicional",
                       depends_on="si el oferente es una cooperativa de trabajo")

    assert error.value.reason == "depends_on_not_literal" and error.value.field == "depends_on"
    assert saved(requirement) == ("todos", "")
    assert m.RequirementChange.objects.count() == changes
    assert rejected("depends_on_not_literal").count() == 1
    print("MENSAJE", str(error.value))


def test_depends_on_only_goes_with_the_conditional_class(evaluator_user, case):
    """REQ-206: un «depende de» sin la clase condicional se rechaza; al salir de la clase
    condicional se borra."""
    requirement = req(case, GARANTIA)
    piece = " ".join(requirement.quotes.get().text.split())[:20]
    with pytest.raises(review.ReviewRefused) as error:
        review.correct(evaluator_user, requirement.pk, applicability="posterior",
                       depends_on=piece)
    assert error.value.reason == "depends_on_not_conditional"
    assert saved(requirement) == ("todos", "")

    review.correct(evaluator_user, requirement.pk, applicability="condicional",
                   depends_on=piece)
    review.correct(evaluator_user, requirement.pk, applicability="administracion")
    assert saved(requirement) == ("administracion", "")
    last = m.RequirementChange.objects.filter(requirement=requirement).order_by("-pk").first()
    assert last.before["depends_on"] == piece and last.after["depends_on"] == ""


def test_the_depends_on_of_a_conditional_row_can_change_alone(evaluator_user, case):
    """REQ-206: sobre una fila ya condicional se cambia solo el «depende de»."""
    requirement = req(case, GARANTIA)
    text = " ".join(requirement.quotes.get().text.split())
    review.correct(evaluator_user, requirement.pk, applicability="condicional",
                   depends_on=text[:20])
    review.correct(evaluator_user, requirement.pk, depends_on=text[10:40])
    assert saved(requirement) == ("condicional", text[10:40])


def test_a_class_that_does_not_exist_is_refused(evaluator_user, case):
    """REQ-206: un valor que no es una de las cuatro clases se rechaza con su motivo."""
    requirement = req(case, GARANTIA)
    with pytest.raises(review.ReviewRefused) as error:
        review.correct(evaluator_user, requirement.pk, applicability="inventada")
    assert error.value.reason == "bad_applicability"
    assert saved(requirement) == ("todos", "")
    assert rejected("bad_applicability").count() == 1


def test_the_same_class_is_nothing_to_change(evaluator_user, case):
    """REQ-206: pedir la clase que ya tiene no cambia nada ni deja un historial vacío."""
    requirement = req(case, GARANTIA)
    with pytest.raises(review.ReviewRefused) as error:
        review.correct(evaluator_user, requirement.pk, applicability="todos")
    assert error.value.reason == "nothing_to_change"
    assert not m.RequirementChange.objects.filter(requirement=requirement).exists()


def test_a_technical_row_keeps_its_class(evaluator_user, case):
    """REQ-206: las filas técnicas quedan «obligatorio para todos»: la clase no se corrige."""
    technical = req(case, category="tecnico")
    with pytest.raises(review.ReviewRefused) as error:
        review.correct(evaluator_user, technical.pk, applicability="posterior")
    assert error.value.reason == "technical_class_fixed"
    assert saved(technical) == ("todos", "")


def test_without_the_evaluator_role_it_is_rejected_and_recorded(operator_user, case):
    """REQ-206 y P3: sin el rol de evaluador no se cambia la clase y el rechazo queda
    registrado."""
    requirement = req(case, GARANTIA)
    with pytest.raises(RoleRejected):
        review.correct(operator_user, requirement.pk, applicability="posterior")
    assert saved(requirement) == ("todos", "")
    assert not m.RequirementChange.objects.filter(requirement=requirement).exists()
    event = AuditEvent.objects.filter(outcome=Outcome.REJECTED).order_by("-pk").first()
    assert event is not None and event.user == operator_user
    print("RECHAZO", event.event_type, event.outcome, event.detail)


def test_a_validated_version_is_not_changed(evaluator_user, case):
    """REQ-206: una versión validada no se cambia; la clase se corrige en la versión en
    revisión."""
    finish_review(evaluator_user, case)
    service.validate(evaluator_user, case.pk)
    requirement = req(case, GARANTIA)
    with pytest.raises(review.ReviewRefused) as error:
        review.correct(evaluator_user, requirement.pk, applicability="posterior")
    assert error.value.reason == "version_not_draft"
    assert saved(requirement) == ("todos", "")
    assert rejected("version_not_draft").count() >= 1


def test_validate_counts_by_class(evaluator_user, case):
    """REQ-206: `validate` suma `by_applicability` al hecho `matrix_validation`, con cada fila
    de la versión (también las quitadas, como `by_class`)."""
    review.correct(evaluator_user, req(case, GARANTIA).pk, applicability="posterior")
    review.correct(evaluator_user, req(case, PAGO).pk, applicability="administracion")
    finish_review(evaluator_user, case)
    total = case.requirements.count()

    service.validate(evaluator_user, case.pk)

    event = AuditEvent.objects.get(event_type=EventType.MATRIX_VALIDATION,
                                   detail__version=case.pk)
    counts = event.detail["by_applicability"]
    assert counts["posterior"] == 1 and counts["administracion"] == 1
    assert counts["todos"] == total - 2
    assert sum(counts.values()) == total
    assert event.detail["by_class"]  # lo que ya se contaba no cambia
    print("by_applicability", counts)


def test_a_version_opened_on_a_validated_one_copies_the_class(evaluator_user, case):
    """REQ-206: la versión nueva abierta sobre una validada hereda la clase y su «depende
    de» (la copia ya lo hace; se comprueba para que no se pierda)."""
    requirement = req(case, GARANTIA)
    piece = " ".join(requirement.quotes.get().text.split())[:20]
    review.correct(evaluator_user, requirement.pk, applicability="condicional",
                   depends_on=piece)
    finish_review(evaluator_user, case)
    service.validate(evaluator_user, case.pk)
    new = service.open_new_version(evaluator_user, case.procedure_id)
    copy = new.requirements.get(number=requirement.number)
    assert (copy.applicability, copy.depends_on) == ("condicional", piece)


def test_the_four_class_names_have_a_single_definition():
    """REQ-206: los cuatro nombres salen de las etiquetas del modelo, sin un segundo juego."""
    assert review.APPLICABILITY_NAMES == dict(m.Applicability.choices)
    assert review.APPLICABILITY_NAMES == {
        "todos": "Obligatorio para todos", "condicional": "Condicional",
        "posterior": "Posterior a la adjudicación", "administracion": "De la Administración"}
