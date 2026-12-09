"""Volcado del texto de cada estado de la pantalla y del bloque, para compararlo con la maqueta aprobada
(verificación conjunta de T-430, T-431 y T-432). Sin `VERLOTE_OUT` no hace nada. Datos inventados (P4)."""

import os
import re
from decimal import Decimal
from pathlib import Path

import pytest
from django.conf import settings
from django.test import Client
from django.urls import reverse

from evaluon.second_pass import models as sp
from evaluon.tenders import jobs
from evaluon.tenders import models as tm
from tests.accounts.test_session import TEST_PASSWORD
from tests.journey.test_pantallas_028a import con_nse  # noqa: F401
from tests.second_pass.points_case import classified_case, classify_with, points_case  # noqa: F401
from tests.second_pass.proposals_case import propose
from tests.second_pass.test_verificacion_lote_030 import (  # noqa: F401
    block_of, classified, detail, form_of, on, plain, proc_url, tab)

pytestmark = [pytest.mark.django_db,
              pytest.mark.skipif(not os.environ.get("VERLOTE_OUT"), reason="sin carpeta de salida")]


def out():
    path = Path(os.environ["VERLOTE_OUT"]) / "estados"
    path.mkdir(parents=True, exist_ok=True)
    return path


def lines(html):
    """Texto de bloque por línea, como el de la maqueta."""
    html = re.sub(r"<(script|style)\b.*?</\1>", " ", html, flags=re.S | re.I)
    html = re.sub(r"</?(p|div|h\d|li|tr|section|article|details|summary|button|label|a|header)\b[^>]*>", "\n", html)
    import html as h
    text = h.unescape(re.sub(r"<[^>]+>", " ", html))
    return "\n".join(" ".join(l.split()) for l in text.split("\n") if l.strip())


def test_dump_screen_states(classified_case, monkeypatch):
    case = classified_case
    o = out()
    client = Client()
    assert client.login(username=case.operator.username, password=TEST_PASSWORD)
    (o / "02-operador.txt").write_text(lines(detail(client.get(tab(case)).content.decode())), encoding="utf-8")
    client.logout()
    assert client.login(username=case.user.username, password=TEST_PASSWORD)
    (o / "01-antes.txt").write_text(lines(detail(client.get(tab(case)).content.decode())), encoding="utf-8")
    job = jobs.enqueue(tm.JobKind.CLASSIFY_DOCUMENTS, procedure=case.procedure,
                       requested_by=case.user, target_id=case.procedure.pk)
    jobs.report(job, "Revisando", 21, 38, scope="Oferta 2")
    (o / "03-clasificando.txt").write_text(lines(detail(client.get(tab(case)).content.decode())), encoding="utf-8")
    tm.Job.objects.filter(pk=job.pk).update(status=tm.JobStatus.DONE)
    (o / "04-lista.txt").write_text(lines(detail(client.get(tab(case)).content.decode())), encoding="utf-8")
    form = form_of(client, case)
    monkeypatch.setattr(settings, "EXTERNAL_CASE_CAP_USD", Decimal("0.05"))
    (o / "05-tope.txt").write_text(lines(detail(client.get(tab(case)).content.decode())), encoding="utf-8")
    monkeypatch.setattr(settings, "EXTERNAL_CASE_CAP_USD", Decimal("2.00"))
    (o / "06-lista-cambio.txt").write_text(lines(detail(client.get(tab(case) + "?sl_motivo=lista_cambiada").content.decode())), encoding="utf-8")
    client.post(proc_url("autorizar", case), form)
    (o / "07-enviando.txt").write_text(lines(detail(client.get(tab(case)).content.decode())), encoding="utf-8")
    second = tm.Job.objects.get(kind="second_pass")
    authorization = sp.Authorization.objects.get()
    tm.Job.objects.filter(pk=second.pk).update(status=tm.JobStatus.RUNNING)
    for n, (offer, req) in enumerate([(case.a, case.f[0]), (case.a, case.f[1])]):
        sp.Proposal.objects.create(authorization=authorization, offer=offer, requirement=req,
                                   status="propuesta", outcome_model="cumple", outcome="cumple",
                                   citations=[], discarded=[])
    (o / "07b-enviando-avance.txt").write_text(lines(detail(client.get(tab(case)).content.decode())), encoding="utf-8")
    tm.Job.objects.filter(pk=second.pk).update(status=tm.JobStatus.DONE)
    (o / "08-terminado.txt").write_text(lines(detail(client.get(tab(case)).content.decode())), encoding="utf-8")
    tm.Job.objects.filter(pk=second.pk).update(status=tm.JobStatus.FAILED)
    (o / "09-sin-respuesta.txt").write_text(lines(detail(client.get(tab(case)).content.decode())), encoding="utf-8")


def test_dump_proposal_states(con_nse, client):
    o = out()
    assert client.login(username=con_nse.user.username, password=TEST_PASSWORD)
    offer, f = con_nse.offers[0], con_nse.formal
    cases = {
        "11-cumple": dict(),
        "12-no-aplica": dict(outcome="no_aplica"),
        "13-sin-cita": dict(outcome="no_determinado", outcome_model="cumple", citations=None),
        "13b-cita-descartada": dict(discarded=[{"tipo": "cita", "numero": 1, "texto": "x", "motivo": "no_ubicada"}]),
        "14-difiere-no-cumple": dict(outcome="no_cumple"),
        "16-sin-respuesta": dict(status="sin_respuesta"),
    }
    for idx, (name, extra) in enumerate(cases.items()):
        req = f[idx]
        base = con_nse.ra[req.pk]
        propose(con_nse, offer, req, base, **extra)
        page = client.get(reverse("expedientes:s4_par", args=[con_nse.procedure.pk, offer.pk, req.pk])).content.decode()
        (o / f"{name}.txt").write_text(lines(block_of(page)), encoding="utf-8")
