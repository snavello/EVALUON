"""La cola de la segunda pasada: tipos nuevos, manejadores registrados y quién los toma (REQ-216,
REQ-221; plan 030, «Modelo de datos»; ADR-0099; T-423)."""

from io import StringIO
from types import SimpleNamespace

import pytest
from django.core.management import call_command

from evaluon.tenders import jobs
from evaluon.tenders import models as m

pytestmark = pytest.mark.django_db


def test_the_new_job_kinds_exist_and_second_pass_is_not_for_the_worker():
    """REQ-216: `classify_documents` y `second_pass` son tipos de pedido; `SECOND_PASS_JOB_KINDS`
    nombra solo el que atiende el servicio con clave."""
    assert m.JobKind.CLASSIFY_DOCUMENTS == "classify_documents"
    assert m.JobKind.SECOND_PASS == "second_pass"
    # Feature 033 (T-479): suma `second_reading`, que también atiende solo ese servicio.
    assert m.SECOND_PASS_JOB_KINDS == (m.JobKind.SECOND_PASS, m.JobKind.SECOND_READING)
    assert max(len(k) for k in m.JobKind.values) <= 20


def test_both_handlers_are_registered_by_path_and_run_the_real_modules():
    """REQ-216: los dos manejadores están en `HANDLERS` por su ruta y resolverlos no falla; los dos
    existen (la clasificación, T-426, `tests/second_pass/test_classify.py`; la segunda lectura, T-428,
    `tests/second_pass/test_run.py`) y llegan a su módulo."""
    from evaluon.second_pass import classify, run

    for kind in (m.JobKind.CLASSIFY_DOCUMENTS, m.JobKind.SECOND_PASS):
        assert isinstance(jobs.HANDLERS[kind], str)
        assert callable(jobs._handler(kind))
    with pytest.raises(ValueError):   # sin una autorización del pedido, el manejador real falla cerrado
        jobs._handler(m.JobKind.SECOND_PASS)(SimpleNamespace(target_id=None, procedure_id=None))
    assert classify.run_classify_documents and run.run_second_pass


def test_the_new_kinds_are_enqueued(procedure, evaluator_user):
    """REQ-216: un pedido de cada tipo nuevo se encola en espera."""
    for kind in (m.JobKind.CLASSIFY_DOCUMENTS, m.JobKind.SECOND_PASS):
        job = jobs.enqueue(kind, procedure=procedure, requested_by=evaluator_user)
        assert job.status == m.JobStatus.QUEUED and job.kind == kind


def test_the_worker_does_not_take_second_pass_jobs(procedure, evaluator_user):
    """REQ-221, ADR-0099: `procesar_pedidos` no toma `second_pass`: lo deja en espera; el de
    clasificación local sí lo toma y, con un procedimiento sin ofertas, lo termina (T-426)."""
    second = jobs.enqueue(m.JobKind.SECOND_PASS, procedure=procedure, requested_by=evaluator_user)
    classify = jobs.enqueue(m.JobKind.CLASSIFY_DOCUMENTS, procedure=procedure,
                            requested_by=evaluator_user)
    call_command("procesar_pedidos", "--hasta-vaciar", stdout=StringIO())
    second.refresh_from_db()
    classify.refresh_from_db()
    assert second.status == m.JobStatus.QUEUED
    assert classify.status == m.JobStatus.DONE


def test_the_worker_does_not_mark_a_running_second_pass_job_as_interrupted(
        procedure, evaluator_user):
    """REQ-221: al arrancar, el `worker` no pasa a «interrumpido» un `second_pass` en curso (es del
    otro servicio)."""
    job = jobs.enqueue(m.JobKind.SECOND_PASS, procedure=procedure, requested_by=evaluator_user)
    job.status = m.JobStatus.RUNNING
    job.save(update_fields=["status"])
    call_command("procesar_pedidos", "--hasta-vaciar", stdout=StringIO())
    job.refresh_from_db()
    assert job.status == m.JobStatus.RUNNING


# --- T-479 (spec 033): el pedido de la segunda lectura de los «Cumple» ------------------------


def test_second_reading_is_a_valid_job_kind_for_the_service_with_exit():
    """REQ-242: `second_reading` es un tipo de pedido válido y lo atiende solo el servicio con
    salida; `second_pass` sigue siendo otro tipo."""
    assert m.JobKind.SECOND_READING == "second_reading"
    assert m.JobKind.SECOND_PASS == "second_pass"
    assert m.SECOND_PASS_JOB_KINDS == (m.JobKind.SECOND_PASS, m.JobKind.SECOND_READING)
    assert max(len(k) for k in m.JobKind.values) <= 20


def test_second_reading_is_registered_by_path_and_a_missing_handler_fails_the_job_cleanly(
        procedure, evaluator_user):
    """REQ-242: `HANDLERS` apunta a `second_pass.handlers.run_second_reading` (lo escribe T-483);
    mientras no exista, el pedido queda `failed` con su motivo y no tira al servicio."""
    assert jobs.HANDLERS[m.JobKind.SECOND_READING] == \
        "evaluon.second_pass.handlers.run_second_reading"
    job = jobs.enqueue(m.JobKind.SECOND_READING, procedure=procedure, requested_by=evaluator_user)
    assert job.status == m.JobStatus.QUEUED and job.kind == "second_reading"
    from evaluon.second_pass import handlers

    if hasattr(handlers, "run_second_reading"):
        pytest.skip("el manejador ya existe (T-483)")
    jobs.run(job)
    job.refresh_from_db()
    assert job.status == m.JobStatus.FAILED and "second_reading" in job.error


def test_the_registered_second_reading_handler_is_called_with_the_job(
        procedure, evaluator_user, monkeypatch, settings):
    """REQ-242: con un doble del manejador, el pedido llega con el `Job` y termina `done`."""
    settings.EXTERNAL_ENABLED = True
    settings.EXTERNAL_STAGES = {**settings.EXTERNAL_STAGES, "relectura": "externo"}
    monkeypatch.setenv("ANTHROPIC_API_KEY", "clave-de-prueba-no-real")
    seen = []
    monkeypatch.setitem(jobs.HANDLERS, m.JobKind.SECOND_READING, seen.append)
    job = jobs.enqueue(m.JobKind.SECOND_READING, procedure=procedure, requested_by=evaluator_user)
    call_command("procesar_segunda_pasada", "--hasta-vaciar", stdout=StringIO())
    job.refresh_from_db()
    assert seen == [job] or [j.pk for j in seen] == [job.pk]
    assert job.status == m.JobStatus.DONE


def test_the_common_worker_never_takes_second_reading(procedure, evaluator_user, monkeypatch):
    """REQ-242: `procesar_pedidos` (el `worker` que lee ofertas) no toma `second_reading`, ni lo
    marca «interrumpido» si está en curso; solo lo toma `procesar_segunda_pasada`."""
    called = []
    monkeypatch.setitem(jobs.HANDLERS, m.JobKind.SECOND_READING, called.append)
    waiting = jobs.enqueue(m.JobKind.SECOND_READING, procedure=procedure,
                           requested_by=evaluator_user)
    running = jobs.enqueue(m.JobKind.SECOND_READING, procedure=procedure,
                           requested_by=evaluator_user)
    running.status = m.JobStatus.RUNNING
    running.save(update_fields=["status"])
    call_command("procesar_pedidos", "--hasta-vaciar", stdout=StringIO())
    waiting.refresh_from_db()
    running.refresh_from_db()
    assert called == []
    assert waiting.status == m.JobStatus.QUEUED and running.status == m.JobStatus.RUNNING
    assert jobs.claim(exclude=(*m.PORTAL_JOB_KINDS, *m.SECOND_PASS_JOB_KINDS)) is None
