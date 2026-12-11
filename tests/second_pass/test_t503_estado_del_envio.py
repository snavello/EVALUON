"""T-503 (REQ-242): el envío de la segunda lectura muestra un indicador animado con el paso en curso y se
actualiza solo. La ruta `lectura_estado` es de solo lectura, solo para el evaluador, y no lleva texto de
documentos. Datos inventados (P4); mismo caso que `test_views_reading.py`."""

import json
from datetime import timedelta

import pytest
from django.urls import reverse
from django.utils import timezone

from evaluon.audit.models import AuditEvent
from evaluon.second_pass import models as sp
from evaluon.tenders import jobs
from evaluon.tenders import models as tm
from tests.offers.conftest import (  # noqa: F401
    evaluator_user,
    expected,
    matrix,
    no_commission_user,
    operator_user,
    procedure,
)
from tests.second_pass.test_reading_plan import SENTINEL, case  # noqa: F401
from tests.second_pass.test_views_reading import (  # noqa: F401
    SI,
    authorize,
    detail,
    fail,
    log_in,
    page,
    reading_jobs,
    serve,
    url,
)

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def on(case):  # noqa: F811
    case.fake.enable("verificador")
    case.fake.respond(SI)


def state(client, case):
    response = client.get(url("lectura_estado", case))
    assert response.status_code == 200
    return json.loads(response.content)


def counts():
    return (tm.Job.objects.count(), sp.Authorization.objects.count(), AuditEvent.objects.count())


def running(case, done=None, total=3):
    job = reading_jobs().get()
    tm.Job.objects.filter(pk=job.pk).update(status=tm.JobStatus.RUNNING)
    job.refresh_from_db()
    if done is not None:
        jobs.report(job, "Mandando", done, total)
    return job


def steps(data):
    return {p["key"]: p["state"] for p in data["steps"]}


def test_the_route_tells_the_queued_state(case, client):  # noqa: F811
    """REQ-242: en cola, el paso actual es «En cola», con el tiempo desde el pedido y sin barra."""
    log_in(client, case.user)
    authorize(client, case)
    reading_jobs().update(requested_at=timezone.now() - timedelta(seconds=75))
    data = state(client, case)
    assert data["kind"] == "en_espera" and data["step"] == "cola"
    assert steps(data) == {"cola": "actual", "leyendo": "pendiente", "guardando": "pendiente",
                           "termino": "pendiente"}
    assert data["seconds"] >= 75 and data["elapsed"] == "Hace 1 min" and not data["can_retry"]
    assert data["headline"] and data["clasificando"] is None


def test_the_route_tells_the_reading_state(case, client):  # noqa: F811
    """REQ-242: leyendo el punto 2 de 3, con porcentaje y rótulo; luego, con todo leído, «Guardando»."""
    log_in(client, case.user)
    authorize(client, case)
    running(case, done=1)
    data = state(client, case)
    assert data["kind"] == "leyendo" and data["step"] == "leyendo" and data["percent"] == 30
    assert data["progress_label"] == "1 de 3 puntos leídos"
    assert steps(data)["cola"] == "hecho" and steps(data)["leyendo"] == "actual"
    assert [p["label"] for p in data["steps"]][1] == "Leyendo los puntos (2 de 3)"
    jobs.report(reading_jobs().get(), "Mandando", 3, 3)
    data = state(client, case)
    assert data["step"] == "guardando" and steps(data)["leyendo"] == "hecho"
    assert data["headline"].startswith("Guardando el resultado.")
    assert data["elapsed"].startswith("Hace ")


def test_the_route_tells_failed(case, client):  # noqa: F811
    """REQ-242: falló, con «Reintentar» disponible."""
    log_in(client, case.user)
    authorize(client, case)
    fail(reading_jobs().get(), "fallo_el_envio")
    data = state(client, case)
    assert data["kind"] == "fallo" and data["can_retry"] is True and data["elapsed"] == ""


def test_the_route_tells_finished(case, client):  # noqa: F811
    """REQ-242: terminó, sin tiempo ni «Reintentar»."""
    log_in(client, case.user)
    authorize(client, case)
    assert serve().status == tm.JobStatus.DONE
    data = state(client, case)
    assert data["kind"] == "termino" and data["elapsed"] == "" and data["can_retry"] is False


def test_without_authorization_the_kind_is_null(case, client):  # noqa: F811
    """REQ-242: sin autorización, `{"kind": null}`."""
    log_in(client, case.user)
    assert state(client, case)["kind"] is None


def test_the_route_carries_no_document_text_or_names(case, client):  # noqa: F811
    """REQ-242, P4: el JSON no trae el texto centinela de los documentos ni nombres de archivo u oferente."""
    log_in(client, case.user)
    authorize(client, case)
    running(case, done=1)
    raw = client.get(url("lectura_estado", case)).content.decode()
    assert all(str(text) not in raw for text in SENTINEL.values())
    from evaluon.offers.models import Document as OfferDocument
    for doc in OfferDocument.objects.all():
        assert doc.file_name not in raw
    for offer in case.procedure.offers.all():
        assert offer.bidder not in raw


@pytest.mark.parametrize("who", ["operator", "none"])
def test_another_role_gets_403(case, client, no_commission_user, who):  # noqa: F811
    """REQ-242: otro rol recibe 403."""
    log_in(client, case.operator if who == "operator" else no_commission_user)
    assert client.get(url("lectura_estado", case)).status_code == 403


def test_with_the_function_off_the_route_is_404(case, client, settings):  # noqa: F811
    """REQ-242: con la función apagada, 404."""
    log_in(client, case.user)
    settings.EXTERNAL_ENABLED = False
    assert client.get(url("lectura_estado", case)).status_code == 404


def test_the_route_only_takes_get(case, client):  # noqa: F811
    """REQ-242: solo GET."""
    log_in(client, case.user)
    assert client.post(url("lectura_estado", case)).status_code == 405


def test_the_route_writes_nothing(case, client):  # noqa: F811
    """REQ-242: consultar no crea ni cambia pedidos, autorizaciones ni hechos de auditoría."""
    log_in(client, case.user)
    authorize(client, case)
    running(case, done=1)
    before = counts()
    for _ in range(3):
        state(client, case)
    assert counts() == before


def test_the_screen_in_flight_has_indicator_steps_update_link_and_script(case, client):  # noqa: F811
    """REQ-242: en curso, la pantalla trae el indicador, los pasos con el actual marcado, «Actualizar», la
    ruta de estado y el script externo; sin estilos ni scripts en línea."""
    log_in(client, case.user)
    authorize(client, case)
    running(case, done=1)
    html = detail(page(client, case))
    assert 'class="slc-icono slc-reloj"' in html
    for label in ("En cola", "Leyendo los puntos (2 de 3)", "Guardando el resultado", "Terminó"):
        assert f">{label}</li>" in html
    assert 'slc-paso-actual" data-slc-paso="leyendo" aria-current="step"' in html
    assert 'slc-paso-hecho" data-slc-paso="cola"' in html
    assert "Hace " in html and ">Actualizar</a>" in html and "#d-segunda-lectura-cumple" in html
    assert url("lectura_estado", case) in html
    assert 'src="/static/second_pass/lectura_estado.js"' in html or "second_pass/lectura_estado.js" in html
    assert "style=" not in html and "<script>" not in html


def test_the_screen_failed_has_no_animation(case, client):  # noqa: F811
    """REQ-242: fallida, sin reloj ni script, con «Reintentar»."""
    log_in(client, case.user)
    authorize(client, case)
    fail(reading_jobs().get(), "fallo_el_envio")
    html = detail(page(client, case))
    assert "slc-reloj" not in html and "lectura_estado.js" not in html and "Reintentar" in html
    assert "slc-fallo" in html and "slc-paso" not in html


def test_the_screen_finished_has_no_animation(case, client):  # noqa: F811
    """REQ-242: terminada, sin reloj ni script ni pasos, con el tono de terminado."""
    log_in(client, case.user)
    authorize(client, case)
    serve()
    html = detail(page(client, case))
    assert "slc-reloj" not in html and "lectura_estado.js" not in html and "slc-termino" in html
    assert "slc-paso" not in html


def test_the_classifying_block_uses_the_same_route(case, client):  # noqa: F811
    """REQ-242: la revisión de archivos en curso lleva el indicador y la ruta devuelve su avance."""
    log_in(client, case.user)
    job = jobs.enqueue(tm.JobKind.CLASSIFY_DOCUMENTS, procedure=case.procedure, requested_by=case.user,
                       target_id=case.procedure.pk)
    tm.Job.objects.filter(pk=job.pk).update(progress={"done": 1, "total": 4})
    html = detail(page(client, case))
    assert 'data-slc-modo="clasif"' in html and "slc-reloj" in html and ">Actualizar</a>" in html
    assert "lectura_estado.js" in html
    data = state(client, case)
    assert data["kind"] is None and data["clasificando"]["percent"] == 25
    assert data["clasificando"]["progress_label"].endswith("1 de 4 archivos revisados")
