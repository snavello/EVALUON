"""T-504 (REQ-216): la pantalla «Segunda lectura» muestra el envío y la revisión de archivos en curso con el
mismo indicador animado que «Segunda lectura de los «Cumple»» y se actualiza sola. La ruta `estado` es de
solo lectura, solo para el evaluador y no lleva texto de documentos. Datos inventados (P4)."""

import json
import re
from datetime import timedelta

import pytest
from django.conf import settings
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
from tests.second_pass import test_views_reading as vr
from tests.second_pass.points_case import classified_case, classify_with, points_case  # noqa: F401
from tests.second_pass.test_reading_plan import case  # noqa: F401
from tests.second_pass.test_views_authorize import (  # noqa: F401
    authorization_form,
    classified,
    detail,
    log_in,
    page,
    plain,
    url,
)

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def on(monkeypatch):
    """La función encendida: el interruptor y la etapa `relectura` en `externo`."""
    monkeypatch.setattr(settings, "EXTERNAL_ENABLED", True)
    monkeypatch.setitem(settings.EXTERNAL_STAGES, "relectura", "externo")


def state(client, case):
    response = client.get(url("estado", case))
    assert response.status_code == 200
    return json.loads(response.content)


def counts():
    return (tm.Job.objects.count(), sp.Authorization.objects.count(), AuditEvent.objects.count())


def authorized(client, case):
    classified(case)
    log_in(client, case.user)
    client.post(url("autorizar", case), authorization_form(client, case))
    return tm.Job.objects.get(kind="second_pass"), sp.Authorization.objects.get()


def total_of(authorization):
    return sum(len(o["puntos"]) for o in authorization.plan["ofertas"])


def steps(data):
    return {p["key"]: p["state"] for p in data["steps"]}


def read(authorization, n, case):
    for requirement in case.f[:n]:
        sp.Proposal.objects.create(
            authorization=authorization, offer=case.a, requirement=requirement,
            status=sp.ProposalStatus.PROPUESTA, outcome_model="", outcome="", citations=[], discarded=[])


def test_the_route_tells_the_queued_state(classified_case, client):
    """REQ-216: en cola, el paso actual es «En cola», con el tiempo desde el pedido."""
    case = classified_case
    job, _ = authorized(client, case)
    tm.Job.objects.filter(pk=job.pk).update(requested_at=timezone.now() - timedelta(seconds=75))
    data = state(client, case)
    assert data["kind"] == "en_espera" and data["step"] == "cola"
    assert steps(data) == {"cola": "actual", "leyendo": "pendiente", "guardando": "pendiente",
                           "termino": "pendiente"}
    assert data["headline"].startswith("El envío está en espera.") and data["clasificando"] is None
    assert data["elapsed"] == "Hace 1 min" and data["can_retry"] is False


def test_the_route_tells_the_reading_and_saving_states(classified_case, client):
    """REQ-216: leyendo el punto N de M, con porcentaje y rótulo; con todo leído, «Guardando el resultado»."""
    case = classified_case
    job, authorization = authorized(client, case)
    tm.Job.objects.filter(pk=job.pk).update(status=tm.JobStatus.RUNNING)
    total = total_of(authorization)
    data = state(client, case)
    assert data["kind"] == "leyendo" and data["step"] == "leyendo" and data["percent"] == 0
    assert data["headline"].startswith(f"Leyendo el punto 1 de {total}.")
    assert data["progress_label"] == f"0 de {total} puntos leídos"
    assert [p["label"] for p in data["steps"]][1] == f"Leyendo los puntos (1 de {total})"
    read(authorization, 2, case)
    data = state(client, case)
    assert data["percent"] > 0 and steps(data)["cola"] == "hecho"
    read_all = total - 2
    for requirement in case.f[2:2 + read_all]:
        sp.Proposal.objects.create(
            authorization=authorization, offer=case.a, requirement=requirement,
            status=sp.ProposalStatus.PROPUESTA, outcome_model="", outcome="", citations=[], discarded=[])
    if sp.Proposal.objects.filter(authorization=authorization).count() >= total:
        data = state(client, case)
        assert data["step"] == "guardando" and steps(data)["leyendo"] == "hecho"
        assert data["headline"].startswith("Guardando el resultado.")


def test_the_route_tells_the_classifying_state(classified_case, client):
    """REQ-216: la revisión de archivos en curso devuelve su avance y `kind` nulo."""
    case = classified_case
    log_in(client, case.user)
    job = jobs.enqueue(tm.JobKind.CLASSIFY_DOCUMENTS, procedure=case.procedure, requested_by=case.user,
                       target_id=case.procedure.pk)
    tm.Job.objects.filter(pk=job.pk).update(progress={"done": 1, "total": 4})
    data = state(client, case)
    assert data["kind"] is None and data["clasificando"]["percent"] == 25
    assert data["clasificando"]["progress_label"].endswith("1 de 4 archivos revisados")


def test_the_route_tells_finished_and_failed_as_not_in_flight(classified_case, client):
    """REQ-216: terminado o fallado, `kind` nulo y sin avance: la pantalla se recarga sola."""
    case = classified_case
    job, _ = authorized(client, case)
    for status in (tm.JobStatus.DONE, tm.JobStatus.FAILED):
        tm.Job.objects.filter(pk=job.pk).update(status=status)
        assert state(client, case) == {"kind": None, "clasificando": None}


def test_without_authorization_the_kind_is_null(classified_case, client):
    """REQ-216: sin autorización, `{"kind": null}`."""
    log_in(client, classified_case.user)
    assert state(client, classified_case)["kind"] is None


def test_the_route_carries_no_document_text_or_names(classified_case, client):
    """REQ-216, P4: el JSON no trae nombres de archivo ni de oferente."""
    case = classified_case
    job, _ = authorized(client, case)
    tm.Job.objects.filter(pk=job.pk).update(status=tm.JobStatus.RUNNING)
    raw = client.get(url("estado", case)).content.decode()
    from evaluon.offers.models import Document as OfferDocument
    for doc in OfferDocument.objects.all():
        assert doc.file_name not in raw
    for offer in case.procedure.offers.all():
        assert offer.bidder not in raw


@pytest.mark.parametrize("who", ["operator", "reader"])
def test_another_role_gets_403(classified_case, client, no_commission_user, who):
    """REQ-216: otro rol recibe 403."""
    case = classified_case
    log_in(client, case.operator if who == "operator" else no_commission_user)
    assert client.get(url("estado", case)).status_code == 403


@pytest.mark.parametrize("off", ["interruptor", "etapa"])
def test_with_the_function_off_the_route_is_404(classified_case, client, monkeypatch, off):
    """REQ-216, REQ-221: con la función apagada, 404."""
    log_in(client, classified_case.user)
    with monkeypatch.context() as m:
        if off == "interruptor":
            m.setattr(settings, "EXTERNAL_ENABLED", False)
        else:
            m.setitem(settings.EXTERNAL_STAGES, "relectura", "local")
        assert client.get(url("estado", classified_case)).status_code == 404


def test_the_route_only_takes_get(classified_case, client):
    """REQ-216: solo GET."""
    log_in(client, classified_case.user)
    assert client.post(url("estado", classified_case)).status_code == 405


def test_the_route_writes_nothing(classified_case, client):
    """REQ-216: consultar no crea ni cambia pedidos, autorizaciones ni hechos de auditoría."""
    case = classified_case
    job, _ = authorized(client, case)
    tm.Job.objects.filter(pk=job.pk).update(status=tm.JobStatus.RUNNING)
    before = counts()
    for _ in range(3):
        state(client, case)
    assert counts() == before


def test_the_screen_sending_has_indicator_steps_update_link_and_script(classified_case, client):
    """REQ-216: en curso, la pantalla trae el indicador, los pasos con el actual marcado, «Actualizar», la
    ruta de estado y el script externo; sin estilos ni scripts en línea; la frase de siempre."""
    case = classified_case
    job, authorization = authorized(client, case)
    tm.Job.objects.filter(pk=job.pk).update(status=tm.JobStatus.RUNNING)
    total = total_of(authorization)
    html = detail(page(client, case))
    assert 'class="slc-icono slc-reloj"' in html and 'data-slc-modo="envio"' in html
    for label in ("En cola", f"Leyendo los puntos (1 de {total})", "Guardando el resultado", "Terminó"):
        assert f">{label}</li>" in html
    assert 'slc-paso-actual" data-slc-paso="leyendo" aria-current="step"' in html
    assert 'slc-paso-hecho" data-slc-paso="cola"' in html
    assert ">Actualizar</a>" in html and 'data-slc-ancla="d-segunda-lectura"' in html
    assert url("estado", case) in html and "second_pass/lectura_estado.js" in html
    assert f"Leyendo el punto 1 de {total}. La evaluación local no cambia." in plain(html)
    assert "style=" not in html and "<script>" not in html


def test_the_screen_queued_marks_the_first_step_and_hides_the_bar(classified_case, client):
    """REQ-216: en cola, «En cola» es el paso actual y la barra va oculta."""
    case = classified_case
    authorized(client, case)
    html = detail(page(client, case))
    assert 'slc-paso-actual" data-slc-paso="cola" aria-current="step"' in html
    assert 'hidden data-slc="avance"' in html
    assert "El envío está en espera. La evaluación local no cambia." in plain(html)


def test_the_screen_classifying_has_the_indicator(classified_case, client):
    """REQ-216: clasificando archivos: reloj, frase, barra, «Actualizar» y script."""
    case = classified_case
    log_in(client, case.user)
    job = jobs.enqueue(tm.JobKind.CLASSIFY_DOCUMENTS, procedure=case.procedure, requested_by=case.user,
                       target_id=case.procedure.pk)
    tm.Job.objects.filter(pk=job.pk).update(progress={"done": 1, "total": 4})
    html = detail(page(client, case))
    assert 'data-slc-modo="clasif"' in html and "slc-reloj" in html and ">Actualizar</a>" in html
    assert "lectura_estado.js" in html and "Estamos revisando de qué trata cada archivo." in plain(html)
    assert "1 de 4 archivos revisados" in html


def test_the_screen_finished_has_no_animation(classified_case, client):
    """REQ-216: terminada, sin reloj ni script ni pasos, con su tono y su texto."""
    case = classified_case
    job, _ = authorized(client, case)
    tm.Job.objects.filter(pk=job.pk).update(status=tm.JobStatus.DONE)
    html = detail(page(client, case))
    assert "slc-termino" in html and "slc-reloj" not in html and "lectura_estado.js" not in html
    assert "slc-paso" not in html and "La segunda lectura terminó." in plain(html)
    assert "Ir a los puntos" not in html


def test_the_screen_failed_has_no_animation_and_can_retry(classified_case, client):
    """REQ-216: fallada, sin animación, con su tono y el botón para volver a ver qué saldría."""
    case = classified_case
    job, _ = authorized(client, case)
    tm.Job.objects.filter(pk=job.pk).update(status=tm.JobStatus.FAILED)
    html = detail(page(client, case))
    assert "slc-fallo" in html and "slc-reloj" not in html and "lectura_estado.js" not in html
    assert "slc-paso" not in html
    assert "El servicio externo no respondió. La evaluación local quedó como estaba." in plain(html)
    assert "Ver qué saldría" in html


def test_both_screens_in_flight_on_one_page_do_not_clash(case, client):  # noqa: F811
    """REQ-216, REQ-242: con las dos pantallas en curso en la misma página no hay ids repetidos, cada caja
    lleva su ruta y su ancla, y el script (que recorre todas las cajas) se puede cargar dos veces sin
    duplicar consultas."""
    case.fake.enable("verificador")
    case.fake.respond(vr.SI)
    log_in(client, case.user)
    vr.authorize(client, case)   # «Segunda lectura de los «Cumple»» con su envío en cola
    jobs.enqueue(tm.JobKind.CLASSIFY_DOCUMENTS, procedure=case.procedure, requested_by=case.user,
                 target_id=case.procedure.pk)   # y «Segunda lectura» revisando archivos
    full = vr.page(client, case)
    boxes = re.findall(r'<div class="[^"]*slc-estado[^"]*"[^>]*data-slc-url="([^"]+)"[^>]*'
                       r'data-slc-ancla="([^"]+)"', full)
    anchors = {ancla for _, ancla in boxes}
    assert {"d-segunda-lectura", "d-segunda-lectura-cumple"} <= anchors
    assert (url("estado", case), "d-segunda-lectura") in boxes
    assert (vr.url("lectura_estado", case), "d-segunda-lectura-cumple") in boxes
    ids = re.findall(r'\sid="([^"]+)"', full)
    assert len(ids) == len(set(ids)) and "slc-estado" not in ids
    js = (settings.BASE_DIR / "evaluon" / "static" / "second_pass/lectura_estado.js").read_text(encoding="utf-8")
    assert "getElementById" not in js and "__slcEstadoActivo" in js and "querySelectorAll" in js
