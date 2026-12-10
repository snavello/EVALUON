"""La pantalla «Segunda lectura de los «Cumple»» de Evaluación y dictamen (REQ-240, REQ-241, REQ-242,
REQ-244; plan 033, pieza F; T-484). Datos inventados (P4) del caso de `test_reading_plan.py`, con un TEXTO
CENTINELA por documento: ninguno de clase reservada puede aparecer en la pantalla. Sin red: el doble
`fake_external` registra todo lo que saldría y no sale nada. Los textos son los de las frases que aprobó el
responsable (`tasks.md` de la 033).
"""

import html as htmllib
import json
import re
from datetime import timedelta
from decimal import Decimal

import pytest
from django.conf import settings
from django.test import Client
from django.urls import reverse
from django.utils import timezone

from evaluon.audit.models import AuditEvent, EventType, Outcome
from evaluon.second_pass import models as sp
from evaluon.second_pass import reading_plan, reading_run, views_reading
from evaluon.second_pass.views_authorize import model_name, usd
from evaluon.tenders import jobs
from evaluon.tenders import models as tm
from tests.conftest import TEST_PASSWORD
from tests.offers.conftest import (  # noqa: F401 - fixtures de la 008 y la 003
    evaluator_user,
    expected,
    matrix,
    no_commission_user,
    operator_user,
    procedure,
)
from tests.second_pass.test_reading_plan import RESERVED, SENTINEL, case  # noqa: F401

pytestmark = pytest.mark.django_db

SI = json.dumps({"razonamiento": "Lo que dice la cita.", "sostiene": "si", "falta": ""})
NO = json.dumps({"razonamiento": "Lo que dice la cita.", "sostiene": "no",
                 "falta": "el precio unitario de cada renglón"})
ROUTES = ("lectura_preparar", "lectura_ver", "lectura_autorizar", "lectura_reintentar")


@pytest.fixture(autouse=True)
def on(case):  # noqa: F811
    """La función encendida y el doble del servicio contestando «sí»; nada sale de verdad."""
    case.fake.enable("verificador")
    case.fake.respond(SI)


# --- Ayudas --------------------------------------------------------------------------------------


def log_in(client, user):
    assert client.login(username=user.username, password=TEST_PASSWORD)


def tab(case):
    return reverse("expedientes:evaluacion", args=[case.procedure.pk])


def url(name, case):
    return reverse(f"second_pass:{name}", args=[case.procedure.pk])


def page(client, case, query=""):
    response = client.get(tab(case) + query)
    assert response.status_code == 200
    return response.content.decode()


def detail(text):
    """El detalle «Segunda lectura de los «Cumple»» (hasta el cierre de su <details>)."""
    start = text.index('id="segunda-lectura-cumple"')
    return text[start:text.index("</details>", start)]


def plain(text):
    return " ".join(htmllib.unescape(re.sub(r"<[^>]+>", " ", text)).split())


def screen(client, case, query=""):
    return plain(detail(page(client, case, query)))


def listing(case):
    return reading_plan.build(case.procedure)


def sha(case):
    return listing(case).list_sha256


def external_requests():
    return AuditEvent.objects.filter(event_type=EventType.EXTERNAL_REQUEST).count()


def authorizations():
    return sp.Authorization.objects.filter(stage="verificador").count()


def reading_jobs():
    return tm.Job.objects.filter(kind=tm.JobKind.SECOND_READING)


def authorize(client, case, huella=None):
    return client.post(url("lectura_autorizar", case), {"huella": huella or sha(case)})


def serve():
    job = jobs.run_next(kinds=tm.SECOND_PASS_JOB_KINDS)
    job.refresh_from_db()
    return job


# --- Función apagada -----------------------------------------------------------------------------


def test_the_function_off_has_no_tile_and_the_routes_do_not_exist(case, client, settings):  # noqa: F811
    """REQ-241: con la función apagada no hay mosaico ni detalle y las cuatro rutas responden 404 (con
    cualquier método), también para un evaluador; no se encola nada."""
    settings.EXTERNAL_ENABLED = False
    log_in(client, case.user)
    text = page(client, case)
    assert "d-segunda-lectura-cumple" not in text and "Segunda lectura de los «Cumple»" not in text
    assert views_reading.tile(case.user, case.procedure) is None
    for name in ROUTES:
        assert client.post(url(name, case)).status_code == 404
        assert client.get(url(name, case)).status_code == 404
    assert not reading_jobs().exists() and not authorizations()


def test_the_stage_in_local_also_turns_it_off(case, client, settings):  # noqa: F811
    """REQ-241: la etapa `verificador` en `local` apaga la pantalla aunque el interruptor esté encendido."""
    settings.EXTERNAL_STAGES = {**settings.EXTERNAL_STAGES, "verificador": "local"}
    log_in(client, case.user)
    assert "d-segunda-lectura-cumple" not in page(client, case)
    assert client.post(url("lectura_autorizar", case), {"huella": sha(case)}).status_code == 404


# --- Quién ve y quién puede ----------------------------------------------------------------------


@pytest.mark.parametrize("who", ["operator", "reader", "none"])
@pytest.mark.parametrize("name", ROUTES)
def test_a_post_from_anyone_but_an_evaluator_is_rejected_and_recorded(  # noqa: F811
        case, client, no_commission_user, read_user, who, name):
    """REQ-241: aunque no vea el botón, un POST de un operador, del rol de lectura o de alguien sin rol se
    rechaza (403) con el hecho `rejected`; no se guarda ni se encola nada ni sale nada."""
    user = {"operator": case.operator, "reader": read_user, "none": no_commission_user}[who]
    log_in(client, user)
    before = AuditEvent.objects.filter(event_type=EventType.REJECTED).count()
    response = client.post(url(name, case), {"huella": sha(case)})
    assert response.status_code == 403
    assert AuditEvent.objects.filter(event_type=EventType.REJECTED).count() == before + 1
    assert not authorizations() and not reading_jobs().exists()
    assert not tm.Job.objects.filter(kind=tm.JobKind.CLASSIFY_DOCUMENTS).exists()
    assert external_requests() == 0 and not case.fake.messages


@pytest.mark.parametrize("name", ROUTES)
def test_a_logged_out_post_does_not_reach_the_service(case, client, name):  # noqa: F811
    """REQ-241: sin sesión, nada se guarda ni se encola."""
    response = client.post(url(name, case), {"huella": sha(case)})
    assert response.status_code in (302, 401, 403)
    assert not authorizations() and not reading_jobs().exists()


@pytest.mark.parametrize("name", ROUTES)
def test_the_routes_only_take_post_and_authorizing_by_get_does_nothing(case, client, name):  # noqa: F811
    """REQ-241: las cuatro rutas son solo POST: un GET (un enlace, una imagen) responde 405 y no hace nada."""
    log_in(client, case.user)
    response = client.get(url(name, case), {"huella": sha(case)})
    assert response.status_code == 405
    assert not authorizations() and not reading_jobs().exists()
    assert not tm.Job.objects.filter(kind=tm.JobKind.CLASSIFY_DOCUMENTS).exists()


@pytest.mark.parametrize("name", ROUTES)
def test_the_routes_need_the_csrf_token(case, name):  # noqa: F811
    """REQ-241: sin la señal de seguridad de Django el POST se rechaza, aunque sea del evaluador y traiga
    la huella buena."""
    strict = Client(enforce_csrf_checks=True)
    log_in(strict, case.user)
    assert strict.post(url(name, case), {"huella": sha(case)}).status_code == 403
    assert not authorizations() and not reading_jobs().exists()


def test_the_forms_carry_the_csrf_token(case, client):  # noqa: F811
    """REQ-241: cada formulario de la pantalla lleva su señal de seguridad."""
    log_in(client, case.user)
    html = detail(page(client, case))
    forms = re.findall(r"<form .*?</form>", html, re.S)
    assert forms and all("csrfmiddlewaretoken" in form for form in forms)


@pytest.mark.parametrize("who", ["operator", "reader"])
def test_an_operator_and_a_reader_see_the_count_without_list_or_buttons(  # noqa: F811
        case, client, read_user, who):
    """REQ-241: el operador y el rol de lectura ven la cuenta y que la autoriza un evaluador, sin lista de
    archivos, sin formularios ni botones."""
    log_in(client, case.operator if who == "operator" else read_user)
    html = detail(page(client, case))
    assert "<form" not in html and "<button" not in html and "<table" not in html
    text = plain(html)
    assert ("Hay 3 puntos «Cumple» que una segunda lectura externa puede confirmar. Un modelo externo lee "
            "la cita de cada uno.") in text
    assert "Solo sale lo que usted autorice acá." not in text
    assert "La segunda lectura la autoriza un evaluador de la Comisión." in text
    assert "Autorizar el envío" not in text and "otro.pdf" not in text


# --- La lista ------------------------------------------------------------------------------------


def test_opening_and_walking_the_screen_leaves_no_request_and_no_job(case, client):  # noqa: F811
    """REQ-241 (criterio de aceptación): abrir y recorrer la pantalla sin autorizar deja 0 `external_request`,
    ningún pedido, ninguna autorización y ningún hecho de autorización."""
    log_in(client, case.user)
    page(client, case)
    page(client, case, "?slc_motivo=lista_cambiada")
    client.post(url("lectura_ver", case))
    assert external_requests() == 0 and not case.fake.messages and not case.fake.batches
    assert not authorizations() and not reading_jobs().exists()
    assert not AuditEvent.objects.filter(event_type=EventType.SECOND_PASS_AUTH).exists()


def test_the_evaluator_sees_the_count_the_list_the_notice_and_the_button(case, client):  # noqa: F811
    """REQ-241: la cuenta con su frase, por oferta lo que saldría (una tabla con el punto, el nombre como
    sale, el nombre de archivo, las páginas y la clase) y lo que no, el aviso, el destino con el costo y el
    botón; el aviso aparece antes del botón."""
    log_in(client, case.user)
    html = detail(page(client, case))
    text = plain(html)
    assert ("Hay 3 puntos «Cumple» que una segunda lectura externa puede confirmar. Un modelo externo lee "
            "la cita de cada uno. Solo sale lo que usted autorice acá.") in text
    a, b = case.a.number, case.b.number
    assert f"Oferta {a}: saldrían 2 puntos con 2 archivos. No salen 7 puntos." in text
    assert f"Oferta {b}: saldría 1 punto con 1 archivo. No salen 4 puntos." in text
    for header in ("Punto del pliego", "Nombre del archivo como sale", "Nombre de archivo", "Clase"):
        assert header in text
    assert "otro.pdf" in text and "otro2.pdf" in text and "b_otro.pdf" in text
    assert re.search(r"otro\.pdf · pág\. 1", text) and "Otro" in text
    assert text.index(views_reading.P6_AVISO) < text.index("Autorizar el envío")
    assert html.index(views_reading.P6_AVISO) < html.index("Autorizar el envío")
    assert "Ver qué saldría" in text


def test_every_reason_a_point_does_not_go_out_has_its_approved_sentence(case, client):  # noqa: F811
    """REQ-240, REQ-241: cada punto que no sale dice su motivo con la frase aprobada: identidad,
    tributario, previsional, sanciones, dudoso, sin clasificar, compliance, decidido por la Comisión y
    ya tuvo segunda lectura; y la línea de los que decide una regla."""
    log_in(client, case.user)
    text = screen(client, case)
    for sentence in (
            "No sale. Cita un documento que parece de identidad.",
            "No sale. Cita un documento que parece tributario.",
            "No sale. Cita un documento que parece previsional.",
            "No sale. Cita un documento que parece de sanciones.",
            "No sale. No pudimos decir con seguridad de qué trata el documento que cita.",
            "No sale. Todavía no se revisó de qué trata el documento que cita.",
            "No sale. Cita la hoja de compliance: nunca sale.",
            "No sale. La Comisión ya decidió este punto.",
            "No sale. Ya tuvo segunda lectura."):
        assert sentence in text, sentence
    assert "4 «Cumple» más se deciden por una regla y no tienen una cita para releer." in text
    assert set(views_reading.NOT_SENT) >= set(reading_plan.LISTED_REASONS)


def test_the_list_on_screen_is_the_one_of_the_service(case, client):  # noqa: F811
    """REQ-241: lo que la pantalla muestra es `reading_plan.build`: las filas de la tabla son los documentos
    de los puntos que salen, los puntos que no salen son los listados, y el formulario lleva la huella de
    esa lista."""
    log_in(client, case.user)
    html = detail(page(client, case))
    found = listing(case)
    rows = sum(len(p["documentos"]) for e in found.plan["ofertas"] for p in e["puntos"])
    assert len(re.findall(r"<tr>\s*<th scope=\"row\">", html)) == rows == 4
    blocked = sum(len(e["puntos_no_enviados"]) for e in found.plan["ofertas"])
    assert len(re.findall(r'<li><span><b>Requisito', html)) == blocked == found.not_sent == 11
    assert f'name="huella" value="{found.list_sha256}"' in html
    for entry in found.plan["ofertas"]:
        for item in entry["salen"]:
            assert item["archivo"] in html


def test_no_reserved_text_and_no_reserved_file_in_what_goes_out(case, client):  # noqa: F811
    """REQ-240: ningún texto centinela de un documento aparece en la pantalla (ni siquiera los que salen:
    la pantalla no muestra texto de documentos), y los archivos de clase reservada, dudosos, sin clasificar,
    de compliance y el informe técnico no están en la tabla de lo que sale."""
    log_in(client, case.user)
    html = detail(page(client, case))
    for key, marker in SENTINEL.items():
        assert marker not in html, key
    tables = "".join(re.findall(r"<table.*?</table>", html, re.S))
    for key in (*RESERVED, "sinclase", "hoja", "informe"):
        assert f"{key}.pdf" not in tables, key
    assert "identidad_b.pdf" not in tables and "informe_b.pdf" not in tables


def test_the_destination_and_the_cost_are_read_from_the_configuration_and_the_ledger(  # noqa: F811
        case, client, monkeypatch):
    """REQ-241, REQ-244: «Van a Anthropic (api.anthropic.com), con el modelo …» y el costo, el gasto y el
    tope salen de la configuración, de `Listing` y del libro de gasto, no del texto: cambiar el tope cambia
    el texto; todo en formato local (coma decimal)."""
    log_in(client, case.user)
    found = listing(case)
    text = screen(client, case)
    expected_model = model_name(settings.EXTERNAL_MODELS["verificador"])
    assert (f"Van a Anthropic (api.anthropic.com), con el modelo {expected_model}. Costo estimado: hasta "
            f"{usd(found.estimate_usd)}. Ya se gastó US$ 0,00 de los {usd(settings.EXTERNAL_CASE_CAP_USD)} "
            "de este procedimiento.") in text
    assert re.search(r"US\$ \d+,\d\d", text) and not re.search(r"US\$ \d+\.\d\d", text)
    with monkeypatch.context() as patched:
        patched.setattr(settings, "EXTERNAL_CASE_CAP_USD", Decimal("7.5"))
        assert "de los US$ 7,50 de este procedimiento" in screen(client, case)


def test_no_internal_names_and_the_word_is_observation_never_discard(case, client):  # noqa: F811
    """REQ-241: sin claves ni códigos a la vista, y nunca «descarte»."""
    log_in(client, case.user)
    text = screen(client, case)
    assert not re.search(r"\b(REQ|ADR)-\d|\bT-\d{3}|descarte|documento_[a-z_]+|sin_cita|decidid[ao]_por|"
                         r"\bpar\b", text, re.I)


def test_the_numbers_on_screen_match_the_service(case, client):  # noqa: F811
    """REQ-241: control de números de la pantalla contra `reading_plan.build`: la cuenta, lo que sale y lo
    que no por oferta, los archivos, los que decide una regla y las filas de cada lista. 0 diferencias."""
    log_in(client, case.user)
    text = screen(client, case)
    found = listing(case)
    shown = []
    assert (match := re.search(r"Hay (\d+) puntos «Cumple»", text))
    shown.append(("cuenta", int(match.group(1)), found.points))
    for entry in found.plan["ofertas"]:
        pattern = (rf"Oferta {entry['numero']}: saldr\w+ (\d+) puntos? con (\d+) archivos?\."
                   rf"(?: No salen? (\d+) puntos?\.)?")
        assert (match := re.search(pattern, text)), entry["numero"]
        shown.append((f"oferta {entry['numero']}: salen", int(match.group(1)), len(entry["puntos"])))
        shown.append((f"oferta {entry['numero']}: archivos", int(match.group(2)), len(entry["salen"])))
        shown.append((f"oferta {entry['numero']}: no salen", int(match.group(3) or 0),
                      len(entry["puntos_no_enviados"])))
    assert (match := re.search(r"(\d+) «Cumple» más se deciden", text))
    shown.append(("regla", int(match.group(1)), found.rule_count))
    differences = [(name, seen, real) for name, seen, real in shown if seen != real]
    assert not differences, differences
    assert len(shown) == 1 + 3 * 2 + 1


def test_no_points_says_so_and_offers_nothing_to_authorize(case, client):  # noqa: F811
    """REQ-241: sin «Cumple» que puedan salir, la frase de la cuenta es «No hay puntos «Cumple» para una
    segunda lectura.» y no hay botón de autorizar ni formulario con huella."""
    # La Comisión ya decidió todos los que salían: nada sale.
    from evaluon.assessment import models as am
    from evaluon.audit import services as audit
    from evaluon.audit.models import Channel
    for result in (case.ra[0], case.ra[1], case.rb[6]):
        event = audit.record(EventType.EVAL_DECISION, outcome=Outcome.OK, channel=Channel.SCREEN,
                             user=case.user)
        am.Decision.objects.create(result=result, action=am.Action.CONFIRMAR, user=case.user, event=event)
    log_in(client, case.user)
    html = detail(page(client, case))
    text = plain(html)
    assert listing(case).points == 0
    assert "No hay puntos «Cumple» para una segunda lectura." in text
    assert "Autorizar el envío" not in text and 'name="huella"' not in html


# --- Autorizar -----------------------------------------------------------------------------------


def test_authorizing_leaves_one_authorization_and_one_job_and_sends_nothing(case, client):  # noqa: F811
    """REQ-241, REQ-242: «Autorizar el envío» guarda una autorización de un evaluador y deja un pedido en
    la cola; no se lanza una evaluación, no sale nada, y la pantalla dice que el envío está en espera y no
    ofrece autorizar otra vez."""
    log_in(client, case.user)
    response = authorize(client, case)
    assert response.status_code == 302 and response["Location"].endswith("#d-segunda-lectura-cumple")
    assert authorizations() == 1 and reading_jobs().count() == 1
    job = reading_jobs().get()
    assert job.status == tm.JobStatus.QUEUED
    assert external_requests() == 0 and not case.fake.messages
    approved = sp.Authorization.objects.get()
    assert approved.user_id == case.user.pk
    text = plain(detail(page(client, case)))
    assert views_reading.EN_COLA in text
    assert "Autorizar el envío" not in text and 'name="huella"' not in detail(page(client, case))


def test_a_double_submit_makes_one_authorization_and_one_job(case, client):  # noqa: F811
    """REQ-241, REQ-244: enviar dos veces el mismo formulario deja una sola autorización y un solo pedido; el
    segundo vuelve a la pantalla sin crear nada."""
    log_in(client, case.user)
    huella = sha(case)
    first = authorize(client, case, huella)
    second = authorize(client, case, huella)
    assert first.status_code == second.status_code == 302
    assert "slc_motivo=autorizacion_vigente" in second["Location"]
    assert authorizations() == 1 and reading_jobs().count() == 1


def test_a_changed_list_is_refused_with_its_sentence_and_the_new_list_is_shown(case, client):  # noqa: F811
    """REQ-241: si la lista cambió entre mostrar y autorizar (huella vieja) se rechaza con la frase
    aprobada, no se guarda nada, queda el hecho `rejected` con el motivo y la pantalla muestra la lista
    nueva con su huella."""
    log_in(client, case.user)
    response = authorize(client, case, "0" * 64)
    assert response.status_code == 302 and "slc_motivo=lista_cambiada" in response["Location"]
    assert not authorizations() and not reading_jobs().exists()
    refused = AuditEvent.objects.get(event_type=EventType.SECOND_PASS_AUTH, outcome=Outcome.REJECTED)
    assert refused.detail["motivo"] == "lista_cambiada"
    html = detail(page(client, case, "?slc_motivo=lista_cambiada"))
    assert "La lista cambió mientras la miraba. Revísela de nuevo." in plain(html)
    assert f'name="huella" value="{sha(case)}"' in html and "0" * 64 not in html


def test_a_list_that_changes_between_the_view_and_the_post_is_refused(case, client):  # noqa: F811
    """REQ-241: la lista cambia de verdad (una decisión de la Comisión sobre uno de los puntos) entre la vista
    y el envío: la huella vieja se rechaza."""
    from evaluon.assessment import models as am
    from evaluon.audit import services as audit
    from evaluon.audit.models import Channel
    log_in(client, case.user)
    seen = sha(case)
    event = audit.record(EventType.EVAL_DECISION, outcome=Outcome.OK, channel=Channel.SCREEN,
                         user=case.user)
    am.Decision.objects.create(result=case.ra[0], action=am.Action.CONFIRMAR, user=case.user, event=event)
    assert sha(case) != seen
    response = authorize(client, case, seen)
    assert "slc_motivo=lista_cambiada" in response["Location"] and not authorizations()


def test_a_cost_over_the_cap_has_its_sentence_and_no_button_and_nothing_goes_out(  # noqa: F811
        case, client, monkeypatch):
    """REQ-244: si el costo estimado pasa el tope, la pantalla dice «Este envío pasaría el tope de US$ … de
    este procedimiento. No puede salir.» sin botón de autorizar, y un POST con la huella buena se rechaza
    (`tope_superado`) sin guardar nada."""
    log_in(client, case.user)
    with monkeypatch.context() as patched:
        patched.setattr(settings, "EXTERNAL_CASE_CAP_USD", Decimal("0.0001"))
        text = screen(client, case)
        assert "Este envío pasaría el tope de US$ 0,01 de este procedimiento. No puede salir." in text
        assert "Autorizar el envío" not in text
        response = authorize(client, case)
        assert "slc_motivo=tope_superado" in response["Location"]
    assert not authorizations() and not reading_jobs().exists() and external_requests() == 0


def test_the_button_is_not_offered_while_the_files_are_being_reviewed(case, client):  # noqa: F811
    """REQ-240: «Ver qué saldría» (con archivos sin revisar) pide una sola clasificación local y no manda
    nada; mientras corre, la pantalla dice «Estamos revisando de qué trata cada archivo citado…» con su
    avance y no ofrece autorizar."""
    log_in(client, case.user)
    assert "Ver qué saldría" in screen(client, case)
    response = client.post(url("lectura_preparar", case))
    assert response.status_code == 302 and response["Location"].endswith("#d-segunda-lectura-cumple")
    client.post(url("lectura_preparar", case))   # un segundo clic no encola otro
    job = tm.Job.objects.get(kind=tm.JobKind.CLASSIFY_DOCUMENTS)
    assert job.status == tm.JobStatus.QUEUED and external_requests() == 0
    jobs.report(job, "Revisando", 5, 12, scope="Oferta 1")
    text = screen(client, case)
    assert "Estamos revisando de qué trata cada archivo citado. Puede seguir trabajando." in text
    assert "Oferta 1 · 5 de 12 archivos revisados" in text
    assert "Autorizar el envío" not in text
    assert not authorizations() and not reading_jobs().exists()


def test_seeing_again_reloads_without_saving_anything(case, client):  # noqa: F811
    """REQ-241: «Ver qué saldría» sin nada que revisar solo recarga la pantalla: no encola ni guarda."""
    log_in(client, case.user)
    response = client.post(url("lectura_ver", case))
    assert response.status_code == 302 and response["Location"].endswith("#d-segunda-lectura-cumple")
    assert not authorizations() and not reading_jobs().exists()
    assert not tm.Job.objects.filter(kind=tm.JobKind.CLASSIFY_DOCUMENTS).exists()


# --- Los estados después de autorizar ------------------------------------------------------------


def test_a_request_that_waits_more_than_five_minutes_says_the_service_did_not_answer(  # noqa: F811
        case, client):
    """REQ-244: pasados 5 minutos en cola, la frase 11: «El servicio de envío no respondió. No salió nada y la
    evaluación local quedó como estaba.»"""
    log_in(client, case.user)
    authorize(client, case)
    assert views_reading.EN_COLA in screen(client, case)
    reading_jobs().update(requested_at=timezone.now() - timedelta(minutes=6))
    text = screen(client, case)
    assert ("El servicio de envío no respondió. No salió nada y la evaluación local quedó como estaba."
            in text)
    assert views_reading.EN_COLA not in text and "Autorizar el envío" not in text


def test_a_running_request_shows_the_point_it_is_reading(case, client):  # noqa: F811
    """REQ-242: en curso, «Leyendo el punto 2 de 3. La evaluación local no cambia hasta que termine.» y una
    barra con su avance; sin botón de autorizar."""
    log_in(client, case.user)
    authorize(client, case)
    job = reading_jobs().get()
    tm.Job.objects.filter(pk=job.pk).update(status=tm.JobStatus.RUNNING)
    job.refresh_from_db()
    jobs.report(job, "Mandando", 1, 3)
    html = detail(page(client, case))
    text = plain(html)
    assert "Leyendo el punto 2 de 3. La evaluación local no cambia hasta que termine." in text
    assert 'role="progressbar"' in html and 'aria-valuenow="30"' in html
    assert "Autorizar el envío" not in text and "Reintentar" not in text


def test_a_finished_reading_shows_its_figures(case, client):  # noqa: F811
    """REQ-243, REQ-244: terminada con todo confirmado: «La segunda lectura terminó. Confirmó 3 puntos. Costo:
    US$ …» con el costo real; sin «Reintentar»."""
    log_in(client, case.user)
    authorize(client, case)
    assert serve().status == tm.JobStatus.DONE
    state = reading_run.status_of(sp.Authorization.objects.get())
    assert state.status == reading_run.TERMINADA
    text = screen(client, case)
    assert (f"La segunda lectura terminó. Confirmó 3 puntos. Costo: "
            f"{usd(Decimal(str(state.counts['costo_usd'])))}.") in text
    assert "Reintentar" not in text and views_reading.EN_COLA not in text


def test_a_finished_reading_with_points_not_confirmed(case, client):  # noqa: F811
    """REQ-243: lo que la segunda lectura no confirma pasa a «Probablemente cumple»: la frase 10
    lo cuenta."""
    case.fake.respond(NO)
    log_in(client, case.user)
    authorize(client, case)
    serve()
    text = screen(client, case)
    assert ("La segunda lectura terminó. Confirmó 0 puntos. No confirmó 3: pasaron a «Probablemente cumple», "
            "con lo que dijo que falta. Costo: US$ ") in text


def test_the_text_of_a_finished_reading_with_changed_and_unanswered_points():
    """REQ-244: la frase 10, y a continuación, solo si son más que cero, los que cambiaron mientras tanto y
    los que quedaron sin respuesta; singular y plural; sin «a verificar»."""
    one = views_reading.finished_text({"confirmados": 6, "no_confirmados": 1, "sin_respuesta": 1,
                                       "cambiados_mientras_tanto": 1, "costo_usd": 0.13})
    assert one == ("La segunda lectura terminó. Confirmó 6 puntos. No confirmó 1: pasó a «Probablemente "
                   "cumple», con lo que dijo que falta. Costo: US$ 0,13. 1 punto cambió mientras se hacía "
                   "la segunda lectura y quedó como estaba. 1 punto quedó sin respuesta; se puede pedir de "
                   "nuevo con otra autorización.")
    many = views_reading.finished_text({"confirmados": 1, "no_confirmados": 0, "sin_respuesta": 2,
                                        "cambiados_mientras_tanto": 3, "costo_usd": 1234.5})
    assert many == ("La segunda lectura terminó. Confirmó 1 punto. Costo: US$ 1234,50. 3 puntos cambiaron "
                    "mientras se hacía la segunda lectura y quedaron como estaban. 2 puntos quedaron sin "
                    "respuesta; se pueden pedir de nuevo con otra autorización.")
    plain_end = views_reading.finished_text({"confirmados": 2, "costo_usd": 0})
    assert plain_end == "La segunda lectura terminó. Confirmó 2 puntos. Costo: US$ 0,00."
    assert "a verificar" not in one + many


def test_the_type_not_sent_has_its_sentence_and_an_offer_without_points_says_so(case, client):  # noqa: F811
    """REQ-240, REQ-241: el documento de un tipo que no se envía dice «No sale. Cita un documento de un tipo
    que no se envía.»; una oferta sin puntos que saldrían dice «no hay puntos para enviar» y no «saldrían 0»;
    sin puntos de ningún tipo no se dibuja."""
    log_in(client, case.user)
    text = screen(client, case)
    assert "No sale. Cita un documento de un tipo que no se envía." in text
    from evaluon.assessment import models as am
    from evaluon.audit import services as audit
    from evaluon.audit.models import Channel
    event = audit.record(EventType.EVAL_DECISION, outcome=Outcome.OK, channel=Channel.SCREEN, user=case.user)
    for result in (case.ra[0], case.ra[1]):
        am.Decision.objects.create(result=result, action=am.Action.CONFIRMAR, user=case.user, event=event)
    text = screen(client, case)
    assert f"Oferta {case.a.number}: no hay puntos para enviar. No salen 9 puntos." in text
    assert "saldrían 0" not in text
    boxes = views_reading._offers_of(listing(case))
    assert all(box.summary for box in boxes)


def test_the_direct_access_is_there_only_with_the_function_on(case, client, settings):  # noqa: F811
    """REQ-241: el acceso directo «Segunda lectura de los «Cumple»» está en Evaluación y dictamen con la función
    encendida y no con ella apagada."""
    log_in(client, case.user)
    link = '<a class="btn secundario" href="#d-segunda-lectura-cumple">Segunda lectura de los «Cumple»</a>'
    assert link in page(client, case)
    settings.EXTERNAL_ENABLED = False
    assert "#d-segunda-lectura-cumple" not in page(client, case)


def fail(job, reason):
    tm.Job.objects.filter(pk=job.pk).update(status=tm.JobStatus.FAILED,
                                            error=f"ReadingFailed: {reason}")


@pytest.mark.parametrize("reason, sentence", [
    ("fallo_el_guardado", views_reading.P12_GUARDADO),
    ("fallo_el_envio", views_reading.P11_SIN_RESPUESTA),
    ("interrumpido", views_reading.P11_SIN_RESPUESTA),
    ("configuracion", views_reading.FAILED_BEFORE_SENDING)])
def test_a_failed_request_says_why_and_offers_to_retry(case, client, reason, sentence):  # noqa: F811
    """REQ-244: fallida, la frase de su motivo (el guardado: «Las respuestas llegaron pero no se pudieron
    guardar. No cambió ningún resultado. Puede reintentar: no se paga de nuevo.») y el botón «Reintentar»;
    no se ofrece autorizar una lista nueva."""
    log_in(client, case.user)
    authorize(client, case)
    job = reading_jobs().get()
    if reason == "interrumpido":
        tm.Job.objects.filter(pk=job.pk).update(status=tm.JobStatus.FAILED, error=reason)
    else:
        fail(job, reason)
    html = detail(page(client, case))
    text = plain(html)
    assert sentence in text
    assert re.search(r'<button class="btn primario" type="submit">Reintentar</button>', html)
    assert "Autorizar el envío" not in text


def test_retrying_queues_one_job_on_the_same_authorization_and_pays_nothing_new(case, client):  # noqa: F811
    """REQ-244: «Reintentar» deja otro pedido sobre la misma autorización (no crea otra), registra su hecho
    y un segundo clic no encola más; no sale nada."""
    log_in(client, case.user)
    authorize(client, case)
    fail(reading_jobs().get(), "fallo_el_guardado")
    response = client.post(url("lectura_reintentar", case))
    assert response.status_code == 302 and response["Location"].endswith("#d-segunda-lectura-cumple")
    again = client.post(url("lectura_reintentar", case))
    assert "slc_motivo=pedido_abierto" in again["Location"]
    assert authorizations() == 1 and reading_jobs().count() == 2
    assert reading_jobs().filter(status=tm.JobStatus.QUEUED).count() == 1
    assert external_requests() == 0
    assert views_reading.EN_COLA in screen(client, case)
    assert AuditEvent.objects.filter(event_type=EventType.SECOND_PASS_AUTH, outcome=Outcome.OK,
                                     detail__accion="reintento").count() == 1


def test_a_retry_without_an_authorization_does_nothing(case, client):  # noqa: F811
    """REQ-244: «Reintentar» sin una autorización sin guardar no encola nada."""
    log_in(client, case.user)
    assert client.post(url("lectura_reintentar", case)).status_code == 302
    assert not reading_jobs().exists() and not authorizations()


def test_after_finishing_the_list_is_offered_again_with_what_is_left(case, client):  # noqa: F811
    """REQ-244: guardada la segunda lectura ya no hay una autorización sin guardar: la pantalla muestra las
    cifras de lo hecho y, si queda algún punto que pueda salir, vuelve a ofrecer autorizar."""
    case.fake.respond(NO)
    log_in(client, case.user)
    authorize(client, case)
    serve()
    assert reading_run.unsaved_authorization(case.procedure) is None
    html = detail(page(client, case))
    assert "La segunda lectura terminó." in plain(html)
    assert ("Autorizar el envío" in html) == (listing(case).can_authorize)


# --- El mosaico ----------------------------------------------------------------------------------


def test_the_tile_has_its_title_count_and_detail(case):  # noqa: F811
    """REQ-241: el mosaico «Segunda lectura de los «Cumple»» lleva la cuenta de puntos, abre su detalle y
    está en el registro de la sección; el de «Segunda lectura» sigue estando."""
    from evaluon.journey.sections import s4
    found = views_reading.tile(case.user, case.procedure)
    assert (found.title, found.big, found.unit, found.detail) == (
        "Segunda lectura de los «Cumple»", 3, "puntos", "d-segunda-lectura-cumple")
    assert found.sub == "Un modelo externo lee la cita de cada uno."
    titles = [tile.title for tile in s4.tiles(None, case.user, case.procedure, {})]
    assert "Segunda lectura de los «Cumple»" in titles
    details = [detail_.id for detail_ in s4.details(None, case.user, case.procedure, {})]
    assert "d-segunda-lectura-cumple" in details


def test_the_tile_says_the_state_after_authorizing(case, client):  # noqa: F811
    """REQ-241: la línea del mosaico cambia con el estado: en espera, leyendo y terminada."""
    log_in(client, case.user)
    authorize(client, case)
    assert views_reading.tile(case.user, case.procedure).sub == "El envío está en espera."
    serve()
    assert views_reading.tile(case.user, case.procedure).sub == "La segunda lectura terminó."


def test_the_screen_is_reached_from_the_evaluation_tab(case, client):  # noqa: F811
    """REQ-241: «Evaluación y dictamen» trae el detalle con su título, accesible por encabezado."""
    log_in(client, case.user)
    text = page(client, case)
    assert 'id="d-segunda-lectura-cumple"' in text and "Segunda lectura de los «Cumple»" in text


# --- Ajustes de la verificación (033-ajustes) ----------------------------------------------------


def test_a_cut_send_says_how_many_points_went_out(case, client, monkeypatch):  # noqa: F811
    """REQ-244: si el envío se corta con algo ya enviado, la pantalla lo cuenta («El envío se cortó. Salieron N
    de M puntos y no se guardó ningún resultado. Al reintentar no se vuelve a pagar lo que ya salió.»); sin
    nada enviado queda la frase de siempre; el guardado fallido con todo enviado conserva la frase 12."""
    from evaluon.assessment import verifier
    log_in(client, case.user)
    authorize(client, case)
    real = verifier.verify_many

    def cut_after_the_first_offer(work, **kwargs):
        real(work[:1], **kwargs)
        raise RuntimeError("corte simulado")

    with monkeypatch.context() as patched:
        patched.setattr(verifier, "verify_many", cut_after_the_first_offer)
        job = serve()
    assert job.error == "ReadingFailed: fallo_el_envio"
    authorization = sp.Authorization.objects.get()
    sent = reading_run.external_requests(authorization)
    assert sent == 2
    text = screen(client, case)
    assert (f"El envío se cortó. Salieron {sent} de 3 puntos y no se guardó ningún resultado. Al reintentar "
            "no se vuelve a pagar lo que ya salió.") in text
    assert "No salió nada" not in text and "Reintentar" in text


def test_the_text_of_a_cut_send_in_singular_and_the_other_cases():
    """REQ-244: «Salió 1 de M puntos…»; sin nada enviado, la frase de siempre; guardado fallido con todo enviado,
    la frase 12."""
    one = views_reading.cut_text("fallo_el_envio", views_reading.P11_SIN_RESPUESTA, 1, 3)
    assert one.startswith("El envío se cortó. Salió 1 de 3 puntos y no se guardó ningún resultado.")
    assert views_reading.cut_text("fallo_el_envio", views_reading.P11_SIN_RESPUESTA, 0, 3) == \
        views_reading.P11_SIN_RESPUESTA
    assert views_reading.cut_text("fallo_el_guardado", views_reading.P12_GUARDADO, 3, 3) == \
        views_reading.P12_GUARDADO
    assert "Salieron 2 de 3" in views_reading.cut_text("fallo_el_guardado", views_reading.P12_GUARDADO, 2, 3)


def test_a_post_without_the_hash_is_refused_as_a_changed_list(case, client):  # noqa: F811
    """REQ-241: autorizar sin el campo `huella` se rechaza como `lista_cambiada`: ni autorización ni pedido."""
    log_in(client, case.user)
    response = client.post(url("lectura_autorizar", case))
    assert response.status_code == 302 and "slc_motivo=lista_cambiada" in response["Location"]
    assert not authorizations() and not reading_jobs().exists()


def test_the_refusals_when_authorizing_have_their_sentences(case, client, monkeypatch):  # noqa: F811
    """REQ-241, REQ-244: sin puntos, sin precio o configuración inválida, y tope superado al autorizar, cada
    rechazo vuelve a la pantalla con su oración."""
    log_in(client, case.user)
    config = ("No puede salir: falta configurar el servicio de envío. Avise a quien administra el sistema.")
    for reason, sentence in (("sin_puntos", "No hay puntos para enviar."), ("sin_precio", config),
                             ("configuracion", config)):
        assert sentence in screen(client, case, f"?slc_motivo={reason}"), reason
    with monkeypatch.context() as patched:
        patched.setattr(settings, "EXTERNAL_CASE_CAP_USD", Decimal("0.0001"))
        response = authorize(client, case)
        assert "slc_motivo=tope_superado" in response["Location"]
        assert ("Este envío pasaría el tope de US$ 0,01 de este procedimiento. No puede salir."
                in screen(client, case, "?slc_motivo=tope_superado"))
    assert not authorizations()


def test_a_finished_reading_with_nothing_left_shows_only_the_finished_sentence(case, client):  # noqa: F811
    """REQ-243: terminada y sin nada más por enviar, no se dice «No hay puntos «Cumple»…» arriba de «La
    segunda lectura terminó…»."""
    case.fake.respond(NO)
    log_in(client, case.user)
    authorize(client, case)
    serve()
    assert listing(case).points == 0
    text = screen(client, case)
    assert "La segunda lectura terminó." in text
    assert "No hay puntos «Cumple» para una segunda lectura." not in text
