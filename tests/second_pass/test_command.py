"""`procesar_segunda_pasada`: solo toma pedidos `second_pass`, y solo encendido y con clave
(REQ-216, REQ-221; plan 030, «Componentes»; ADR-0099; T-430). Sin red: el manejador es de prueba."""

from io import StringIO

import pytest
from django.core.management import call_command

from evaluon.tenders import jobs
from evaluon.tenders import models as m

pytestmark = pytest.mark.django_db

SECRET = "clave-de-prueba-no-real"


@pytest.fixture
def on(settings, monkeypatch):
    """Función encendida: interruptor, etapa en `externo` y clave en el entorno."""
    settings.EXTERNAL_ENABLED = True
    settings.EXTERNAL_STAGES = {**settings.EXTERNAL_STAGES, "relectura": "externo"}
    monkeypatch.setenv("ANTHROPIC_API_KEY", SECRET)


@pytest.fixture
def seen(monkeypatch):
    """Manejador de prueba de `second_pass`: anota los pedidos que atiende."""
    taken = []

    def handler(job):
        taken.append(job.pk)

    monkeypatch.setitem(jobs.HANDLERS, m.JobKind.SECOND_PASS, handler)
    return taken


def run_command():
    out = StringIO()
    call_command("procesar_segunda_pasada", "--hasta-vaciar", stdout=out)
    return out.getvalue()


def enqueue(kind, procedure, user):
    return jobs.enqueue(kind, procedure=procedure, requested_by=user)


def test_takes_only_second_pass_jobs(on, seen, procedure, evaluator_user):
    """REQ-216: atiende `second_pass` y deja en espera los demás tipos."""
    mine = enqueue(m.JobKind.SECOND_PASS, procedure, evaluator_user)
    other = enqueue(m.JobKind.CLASSIFY_DOCUMENTS, procedure, evaluator_user)
    run_command()
    mine.refresh_from_db()
    other.refresh_from_db()
    assert seen == [mine.pk]
    assert mine.status == m.JobStatus.DONE
    assert other.status == m.JobStatus.QUEUED


@pytest.mark.parametrize("setting", ["disabled", "local"])
def test_off_takes_nothing(setting, seen, settings, monkeypatch, procedure, evaluator_user):
    """REQ-221: con el interruptor apagado o la etapa en `local`, no toma pedidos ni los marca
    fallidos, y lo dice."""
    settings.EXTERNAL_ENABLED = setting != "disabled"
    settings.EXTERNAL_STAGES = {**settings.EXTERNAL_STAGES, "relectura": "local"}
    monkeypatch.setenv("ANTHROPIC_API_KEY", SECRET)
    job = enqueue(m.JobKind.SECOND_PASS, procedure, evaluator_user)
    out = run_command()
    job.refresh_from_db()
    assert seen == [] and job.status == m.JobStatus.QUEUED
    assert "sin atender pedidos" in out and SECRET not in out


def test_without_the_key_takes_nothing(on, seen, monkeypatch, procedure, evaluator_user):
    """REQ-221, P4: sin `ANTHROPIC_API_KEY` en el entorno no toma nada, no falla y no la nombra."""
    monkeypatch.delenv("ANTHROPIC_API_KEY")
    job = enqueue(m.JobKind.SECOND_PASS, procedure, evaluator_user)
    out = run_command()
    job.refresh_from_db()
    assert seen == [] and job.status == m.JobStatus.QUEUED
    assert "falta la clave" in out


def test_a_failing_job_is_left_failed_and_the_next_is_served(on, seen, procedure, evaluator_user):
    """Un pedido que falla queda fallido con su error y el siguiente se atiende."""
    first = enqueue(m.JobKind.SECOND_PASS, procedure, evaluator_user)
    second = enqueue(m.JobKind.SECOND_PASS, procedure, evaluator_user)
    original = jobs.HANDLERS[m.JobKind.SECOND_PASS]

    calls = []

    def handler(job):
        calls.append(job.pk)
        if job.pk == first.pk:
            raise ValueError("se rompió")
        original(job)

    jobs.HANDLERS[m.JobKind.SECOND_PASS] = handler
    out = run_command()
    first.refresh_from_db()
    second.refresh_from_db()
    assert calls == [first.pk, second.pk]
    assert first.status == m.JobStatus.FAILED and "se rompió" in first.error
    assert second.status == m.JobStatus.DONE
    assert "failed" in out and SECRET not in out


def test_running_second_pass_jobs_are_interrupted_at_start_and_others_are_not(
        on, seen, procedure, evaluator_user):
    """Al arrancar pasa a «interrumpido» solo sus pedidos en curso."""
    mine = enqueue(m.JobKind.SECOND_PASS, procedure, evaluator_user)
    other = enqueue(m.JobKind.CLASSIFY_DOCUMENTS, procedure, evaluator_user)
    m.Job.objects.filter(pk__in=[mine.pk, other.pk]).update(status=m.JobStatus.RUNNING)
    run_command()
    mine.refresh_from_db()
    other.refresh_from_db()
    assert mine.status == m.JobStatus.FAILED and mine.error == jobs.INTERRUPTED
    assert other.status == m.JobStatus.RUNNING
    assert seen == []


def test_the_worker_does_not_take_them(procedure, evaluator_user):
    """ADR-0099: `procesar_pedidos` sigue sin tomar `second_pass`."""
    mine = enqueue(m.JobKind.SECOND_PASS, procedure, evaluator_user)
    call_command("procesar_pedidos", "--hasta-vaciar", stdout=StringIO())
    mine.refresh_from_db()
    assert mine.status == m.JobStatus.QUEUED
