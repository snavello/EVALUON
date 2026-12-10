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
    # T-483: las dos etapas de la segunda lectura en `local` (el entorno de pruebas no las decide).
    settings.EXTERNAL_STAGES = {**settings.EXTERNAL_STAGES, "relectura": "local",
                                "verificador": "local"}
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


# --- T-483: la segunda lectura de los «Cumple» (`second_reading`) -----------------------------------------------


@pytest.fixture
def only_verifier(settings, monkeypatch):
    """Solo la etapa `verificador` en `externo` (la de la relectura en `local`) y la clave en el entorno."""
    settings.EXTERNAL_ENABLED = True
    settings.EXTERNAL_STAGES = {**settings.EXTERNAL_STAGES, "relectura": "local",
                                "verificador": "externo"}
    monkeypatch.setenv("ANTHROPIC_API_KEY", SECRET)


def test_takes_second_reading_jobs_with_only_that_stage_on(only_verifier, procedure, evaluator_user,
                                                           monkeypatch):
    """REQ-242: con solo la etapa `verificador` encendida atiende `second_reading` (no queda en espera) y deja
    en espera los pedidos de otros servicios; no usa `worker`."""
    taken = []
    monkeypatch.setitem(jobs.HANDLERS, m.JobKind.SECOND_READING, lambda job: taken.append(job.pk))
    mine = enqueue(m.JobKind.SECOND_READING, procedure, evaluator_user)
    other = enqueue(m.JobKind.CLASSIFY_DOCUMENTS, procedure, evaluator_user)

    out = run_command()

    mine.refresh_from_db()
    other.refresh_from_db()
    assert taken == [mine.pk] and mine.status == m.JobStatus.DONE
    assert other.status == m.JobStatus.QUEUED and SECRET not in out


def test_the_worker_does_not_take_second_reading_jobs(procedure, evaluator_user):
    """REQ-242: `procesar_pedidos` no toma `second_reading`: solo el servicio con salida."""
    mine = enqueue(m.JobKind.SECOND_READING, procedure, evaluator_user)
    call_command("procesar_pedidos", "--hasta-vaciar", stdout=StringIO())
    mine.refresh_from_db()
    assert mine.status == m.JobStatus.QUEUED


def test_a_second_reading_job_left_running_is_interrupted_with_its_audit_fact(
        only_verifier, procedure, evaluator_user):
    """REQ-244, P6: un `second_reading` que quedó en curso pasa a «interrumpido» al arrancar y deja su hecho
    `second_pass_prop` (sin texto), para que la pantalla ofrezca reintentar."""
    from evaluon.audit.models import AuditEvent, EventType, Outcome

    mine = enqueue(m.JobKind.SECOND_READING, procedure, evaluator_user)
    m.Job.objects.filter(pk=mine.pk).update(status=m.JobStatus.RUNNING)

    run_command()

    mine.refresh_from_db()
    assert mine.status == m.JobStatus.FAILED and mine.error == jobs.INTERRUPTED
    (fact,) = AuditEvent.objects.filter(event_type=EventType.SECOND_PASS_PROP)
    assert fact.outcome == Outcome.FAILED
    assert (fact.detail["etapa"], fact.detail["motivo"], fact.detail["pedido"]) == (
        "verificador", "interrumpido", mine.pk)


def test_why_off_looks_at_both_stages(settings, monkeypatch):
    """REQ-242: `why_off()` mira las dos etapas: apagado si ninguna está en `externo`, encendido si alguna lo
    está (con la clave en el entorno)."""
    from evaluon.second_pass.management.commands import procesar_segunda_pasada as command

    settings.EXTERNAL_ENABLED = True
    monkeypatch.setenv("ANTHROPIC_API_KEY", SECRET)
    for relectura, verificador, off in (("local", "local", True), ("externo", "local", False),
                                        ("local", "externo", False)):
        settings.EXTERNAL_STAGES = {**settings.EXTERNAL_STAGES, "relectura": relectura,
                                    "verificador": verificador}
        reason = command.why_off()
        assert (reason is not None) is off
        assert not off or "etapas" in reason
