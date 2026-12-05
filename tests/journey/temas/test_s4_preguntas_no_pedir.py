"""«No pedir» una subsanación desde la lista «Por hacer» de Evaluación y dictamen (REQ-090; T-225; la
lista reemplaza al bloque de preguntas y subsanaciones en la feature 025, T-378, REQ-191). Resultados guardados directo, sin el modelo; todo el
material es inventado (P4)."""

import re

import pytest
from django.urls import reverse

from evaluon.assessment.services import remedy
from evaluon.audit.models import AuditEvent, EventType
from evaluon.audit.models import Outcome as AuditOutcome
from tests.assessment.test_matrix import evaluated, three  # noqa: F401  (fixtures)
from tests.journey.temas.test_s4_preguntas import block, log_in, missing, notice

pytestmark = pytest.mark.django_db


def decline_url(procedure, result):
    return reverse("expedientes:s4_no_pedir_subsanacion", args=[procedure.pk, result.pk])


def test_the_evaluator_sees_no_pedir_next_to_pedir_and_the_operator_does_not(
        client, evaluated, procedure, evaluator_user, operator_user):
    """REQ-090: la subsanación por decidir tiene «Pedir que se subsane» y «No pedir» (con su
    motivo obligatorio) para el evaluador; el operador no ve ninguno."""
    result = missing(evaluated, procedure)
    log_in(client, evaluator_user)
    html = block(client, procedure)
    assert "No pedir" in html and decline_url(procedure, result) in html
    assert "Motivo para no pedirla (obligatorio)" in html
    client.logout()
    log_in(client, operator_user)
    html = block(client, procedure)
    assert "No pedir" not in html and decline_url(procedure, result) not in html


def test_declining_returns_to_the_tab_with_notice_and_the_pending_disappears(
        client, evaluated, procedure, evaluator_user):
    """REQ-090, REQ-190: no pedir vuelve a la lista con el aviso; la subsanación deja de estar por
    decidir y muestra quién, cuándo y el motivo; el punto sigue por decidir (la subsanación es parte de
    su punto: la cuenta de «Puntos por decidir» no cambia)."""
    result = missing(evaluated, procedure)
    log_in(client, evaluator_user)
    before = block(client, procedure)
    to_decide = int(re.search(r'<span class="ph-n[^"]*">(\d+)</span>', before).group(1))
    ok, text = notice(client, client.post(decline_url(procedure, result),
                                          {"note": "El faltante no es esencial."}))
    assert ok and "no pedir la subsanación" in text
    assert f"oferta {result.offer.number}" in text
    html = block(client, procedure)
    row = html[html.index(f'id="sub-{result.pk}"'):]
    row = row[:row.index("</article>")]
    assert "No se pide" in row and "Por decidir" not in row
    assert f"Se decidió no pedirla: {evaluator_user.username} el " in row
    assert "motivo: El faltante no es esencial." in row
    assert "Pedir que se subsane" not in row and "No pedir" not in row
    assert f'<span class="ph-n">{to_decide}</span>' in html
    event = AuditEvent.objects.get(event_type=EventType.EVAL_DECISION,
                                   detail__action=remedy.DECLINE_ACTION,
                                   outcome=AuditOutcome.OK)
    assert event.user == evaluator_user and event.channel == "screen"


def test_declining_without_a_reason_changes_nothing_and_says_why(
        client, evaluated, procedure, evaluator_user):
    """REQ-090: sin motivo no se registra la decisión y el aviso lo dice."""
    result = missing(evaluated, procedure)
    log_in(client, evaluator_user)
    ok, text = notice(client, client.post(decline_url(procedure, result), {"note": " "}))
    assert not ok and "motivo" in text.lower()
    assert remedy.state(result).declined is None


def test_the_operator_cannot_decline_and_the_refusal_is_recorded(
        client, evaluated, procedure, operator_user):
    """P3, P6: sin el rol de evaluador da 403 y queda el rechazo."""
    result = missing(evaluated, procedure)
    log_in(client, operator_user)
    before = AuditEvent.objects.filter(outcome=AuditOutcome.REJECTED).count()
    response = client.post(decline_url(procedure, result), {"note": "No es esencial."})
    assert response.status_code == 403
    assert remedy.state(result).declined is None
    assert AuditEvent.objects.filter(outcome=AuditOutcome.REJECTED).count() == before + 1


def revert_url(procedure, result):
    return reverse("expedientes:s4_revertir_no_pedir", args=[procedure.pk, result.pk])


def test_the_decline_is_reverted_from_the_tab_with_a_reason(
        client, evaluated, procedure, evaluator_user, operator_user):
    """REQ-090: la fila «No se pide» ofrece «Revertir» al evaluador, con motivo obligatorio; al
    revertir vuelve a estar por decidir y queda quién, cuándo y por qué en la fila; el operador no
    ve el botón y su pedido da 403."""
    result = missing(evaluated, procedure)
    log_in(client, evaluator_user)
    client.post(decline_url(procedure, result), {"note": "No es esencial."})
    html = block(client, procedure)
    row = html[html.index(f'id="sub-{result.pk}"'):]
    row = row[:row.index("</article>")]
    assert "Revertir" in row and revert_url(procedure, result) in row
    ok, text = notice(client, client.post(revert_url(procedure, result), {"note": " "}))
    assert not ok and "motivo" in text.lower()
    ok, text = notice(client, client.post(revert_url(procedure, result),
                                          {"note": "Era esencial."}))
    assert ok and "revirtió" in text
    html = block(client, procedure)
    row = html[html.index(f'id="sub-{result.pk}"'):]
    row = row[:row.index("</article>")]
    assert "Pedir que se subsane" in row and "No pedir" in row
    assert f"Se revirtió «no pedir»: {evaluator_user.username} el " in row
    assert "motivo: Era esencial." in row
    client.logout()
    log_in(client, operator_user)
    assert revert_url(procedure, result) not in block(client, procedure)
    assert client.post(revert_url(procedure, result), {"note": "x"}).status_code == 403
