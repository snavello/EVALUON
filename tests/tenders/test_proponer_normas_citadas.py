"""T-467 (spec 032, REQ-238): el comando `proponer_normas_citadas` llena los artículos citados de
un BORRADOR de versión nueva, se niega sobre una versión validada y se puede repetir. Normas y
pliegos inventados (P4)."""

from io import StringIO

import pytest
from django.core.management import call_command
from django.core.management.base import CommandError

from evaluon.accounts import permissions
from evaluon.audit.models import AuditEvent, EventType, Outcome
from evaluon.tenders import models as m
from evaluon.tenders.services import validation as service
from tests.conftest import TEST_PASSWORD
from tests.tenders.scripted import PAGO, script  # noqa: F401
from tests.tenders.test_validation import case, ready, requirement_with  # noqa: F401

pytestmark = pytest.mark.django_db

CITA = "Deberá cumplir el artículo 7, inciso m) del Decreto 1100/2000 en todo momento."


@pytest.fixture
def norm(make_norm, make_document, make_reading):
    decree = make_norm(norm_type="decreto", number="1100", year=2000)
    make_reading(make_document(decree, part="anexo"), [
        ("art-7", "ARTICULO 7.- Los oferentes deberán:"),
        ("art-7/inc-m", "m) acreditar la inscripción.")])
    return decree


@pytest.fixture(autouse=True)
def password(monkeypatch):
    monkeypatch.setattr(permissions, "read_password", lambda prompt: TEST_PASSWORD)


def run(procedure, user, *extra):
    out = StringIO()
    call_command("proponer_normas_citadas", procedure.number, "--usuario", user.username,
                 *extra, stdout=out)
    return out.getvalue()


def cite_in(version):
    row = m.Requirement.objects.filter(version=version).order_by("number").first()
    quote = row.quotes.first()
    m.RequirementQuote.objects.filter(pk=quote.pk).update(text=CITA)
    return row


def test_the_command_fills_the_draft_of_a_new_version_and_repeats(
        operator_user, evaluator_user, ready, norm):  # noqa: F811
    """REQ-238: sobre el borrador de una versión nueva llena el artículo citado, lo cuenta sin
    imprimir el pliego, deja el hecho y repetirlo no duplica."""
    validated = service.validate(evaluator_user, ready.pk)
    new = service.open_new_version(operator_user, validated.procedure_id)
    row = cite_in(new)

    printed = run(new.procedure, operator_user)

    row.refresh_from_db()
    [entry] = row.norm_citations
    assert entry["estado"] == "resuelta" and entry["inciso"] == "m" and entry["quitada"] is False
    assert "1 artículos citados (resuelta 1)" in printed and f"versión {new.number}" in printed
    assert "inscripción" not in printed and "Deberá" not in printed
    event = AuditEvent.objects.filter(event_type=EventType.MATRIX_VERSION,
                                      detail__action="normas_citadas").latest("id")
    assert event.user == operator_user and event.detail["citas"] == 1

    assert "0 requisitos actualizados" in run(new.procedure, operator_user)
    row.refresh_from_db()
    assert len(row.norm_citations) == 1


def test_the_command_does_not_overwrite_a_removed_citation(
        operator_user, evaluator_user, ready, norm):  # noqa: F811
    """REQ-238: una cita que la Comisión quitó sigue quitada al repetir el comando."""
    validated = service.validate(evaluator_user, ready.pk)
    new = service.open_new_version(operator_user, validated.procedure_id)
    row = cite_in(new)
    run(new.procedure, operator_user)
    row.refresh_from_db()
    m.Requirement.objects.filter(pk=row.pk).update(
        norm_citations=[{**row.norm_citations[0], "quitada": True}])
    run(new.procedure, operator_user)
    row.refresh_from_db()
    assert [e["quitada"] for e in row.norm_citations] == [True]


def test_the_command_refuses_a_validated_version(operator_user, evaluator_user, ready, norm):  # noqa: F811
    """REQ-238: una versión validada no se modifica: el comando se niega, con o sin
    `--numero-version`, deja el hecho `rejected` y no toca ningún requisito."""
    validated = service.validate(evaluator_user, ready.pk)
    before = list(m.Requirement.objects.filter(version=validated).values_list("pk", "norm_citations"))
    with pytest.raises(CommandError, match="abra una versión nueva"):
        run(validated.procedure, operator_user)
    with pytest.raises(CommandError, match="ya está validada"):
        run(validated.procedure, operator_user, "--numero-version", str(validated.number))
    assert AuditEvent.objects.filter(event_type=EventType.MATRIX_VERSION,
                                     outcome=Outcome.REJECTED,
                                     detail__reason="version_not_draft").exists()
    after = list(m.Requirement.objects.filter(version=validated).values_list("pk", "norm_citations"))
    assert before == after


def test_the_command_needs_a_commission_role(no_commission_user, ready):  # noqa: F811
    """REQ-238: sin rol de la Comisión se rechaza y no cambia nada."""
    row = cite_in(ready)
    with pytest.raises(CommandError):
        run(ready.procedure, no_commission_user)
    row.refresh_from_db()
    assert row.norm_citations == []
