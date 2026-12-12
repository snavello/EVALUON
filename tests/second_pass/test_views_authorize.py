"""La pantalla «Segunda lectura» de Evaluación y dictamen (REQ-215, REQ-216, REQ-217, REQ-220,
REQ-221; plan 030, pantalla 1; T-431). Datos inventados (P4); sin red (la pantalla nunca llama al
proveedor). Los textos son los de la maqueta aprobada."""

import html as htmllib
import re
from decimal import Decimal

import pytest
from django.conf import settings
from django.urls import reverse

from evaluon.audit.models import AuditEvent, EventType
from evaluon.second_pass import authorize, plan, views_authorize
from evaluon.second_pass import models as sp
from evaluon.tenders import jobs
from evaluon.tenders import models as tm
from tests.accounts.test_session import TEST_PASSWORD
from tests.second_pass.points_case import classified_case, classify_with, points_case  # noqa: F401

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def on(monkeypatch):
    """La función encendida: el interruptor y la etapa `relectura` en `externo`."""
    monkeypatch.setattr(settings, "EXTERNAL_ENABLED", True)
    monkeypatch.setitem(settings.EXTERNAL_STAGES, "relectura", "externo")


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
    """El detalle «Segunda lectura» del tablero (hasta el detalle que sigue o el fin de la zona)."""
    start = text.index('id="d-segunda-lectura"')
    ends = [text.find(mark, start + 10) for mark in ('class="inline-detail"', 'id="seccion-detalle"')]
    return text[start:min(e for e in ends if e > 0)]


def plain(text):
    return " ".join(htmllib.unescape(re.sub(r"<[^>]+>", " ", text)).split())


def classified(case):
    """El pedido de clasificación terminado (el que atiende `worker`)."""
    job = jobs.enqueue(tm.JobKind.CLASSIFY_DOCUMENTS, procedure=case.procedure,
                       requested_by=case.user, target_id=case.procedure.pk)
    tm.Job.objects.filter(pk=job.pk).update(status=tm.JobStatus.DONE)
    return job


def external_requests():
    return AuditEvent.objects.filter(event_type=EventType.EXTERNAL_REQUEST).count()


# --- Función apagada (REQ-221) -------------------------------------------------------------------


@pytest.mark.parametrize("off", ["interruptor", "etapa"])
def test_the_function_off_has_no_tile_and_the_routes_do_not_exist(classified_case, client,
                                                                  monkeypatch, off):
    """REQ-221: con la función apagada no hay mosaico ni detalle y las tres rutas responden 404 (con
    cualquier método), también para un evaluador."""
    case = classified_case
    if off == "interruptor":
        monkeypatch.setattr(settings, "EXTERNAL_ENABLED", False)
    else:
        monkeypatch.setitem(settings.EXTERNAL_STAGES, "relectura", "local")
    log_in(client, case.user)
    text = page(client, case)
    assert "Segunda lectura" not in text and "d-segunda-lectura" not in text
    for name in ("preparar", "ver", "autorizar"):
        assert client.post(url(name, case)).status_code == 404
        assert client.get(url(name, case)).status_code == 404
    assert not tm.Job.objects.filter(kind__in=["classify_documents", "second_pass"]).exists()


# --- Quién ve y quién puede (REQ-216) ------------------------------------------------------------


def test_the_evaluator_sees_the_count_and_the_button_before_asking(classified_case, client):
    """REQ-215: la cuenta con sus oraciones literales (los consultables y los que no se consultan,
    con su número y su motivo) y el botón «Ver qué saldría»; nada para autorizar todavía."""
    case = classified_case
    log_in(client, case.user)
    text = page(client, case)
    # T-442 (feature 031): la pantalla ya no dibuja el mosaico; hay un acceso directo a este detalle.
    assert '>Segunda lectura</a>' in text and 'id="d-segunda-lectura"' in text
    from evaluon.second_pass import views_authorize
    mosaico = views_authorize.tile(case.user, case.procedure)
    assert mosaico.big == 6 and mosaico.unit == "puntos"
    sl = plain(detail(text))
    assert ("Hay 6 puntos que dependen de la lectura de las ofertas. Un modelo externo puede "
            "leerlos otra vez. Solo sale lo que usted autorice acá.") in sl
    assert ("Otros 2 no se consultan: 1 ya tiene un criterio de la Comisión y 1 depende de una "
            "consulta externa.") in sl
    assert "Ver qué saldría" in sl
    assert "Todavía no sale nada: primero le mostramos qué archivos saldrían." in sl
    assert "Autorizar el envío" not in sl


@pytest.mark.parametrize("who", ["operator", "reader"])
def test_an_operator_and_a_reader_see_the_count_without_buttons(classified_case, client,
                                                                no_commission_user, who):
    """REQ-216: el operador y el rol de lectura ven la cuenta y que la autoriza un evaluador, sin
    botones ni formularios."""
    case = classified_case
    log_in(client, case.operator if who == "operator" else no_commission_user)
    sl = detail(page(client, case))
    assert "<form" not in sl and "<button" not in sl
    text = plain(sl)
    assert "Hay 6 puntos que dependen de la lectura de las ofertas." in text
    assert "La segunda lectura la autoriza un evaluador de la Comisión." in text
    assert "Ver qué saldría" not in text and "Autorizar el envío" not in text


@pytest.mark.parametrize("who", ["operator", "reader"])
@pytest.mark.parametrize("name", ["preparar", "ver", "autorizar"])
def test_a_post_from_an_operator_or_a_reader_is_rejected_and_recorded(
        classified_case, client, no_commission_user, who, name):
    """REQ-216: aunque no vea el botón, un POST de un operador o del rol de lectura se rechaza (403)
    con el hecho `rejected`; no se guarda ni se encola nada ni sale nada."""
    case = classified_case
    sha = plan.build(case.user, case.procedure).list_sha256
    log_in(client, case.operator if who == "operator" else no_commission_user)
    before = AuditEvent.objects.filter(event_type=EventType.REJECTED).count()
    response = client.post(url(name, case), {"huella": sha})
    assert response.status_code == 403
    assert AuditEvent.objects.filter(event_type=EventType.REJECTED).count() == before + 1
    assert sp.Authorization.objects.count() == 0
    assert not tm.Job.objects.filter(kind__in=["classify_documents", "second_pass"]).exists()
    assert external_requests() == 0


def test_a_logged_out_post_does_not_reach_the_service(classified_case, client):
    """REQ-216: sin sesión, nada se guarda ni se encola."""
    case = classified_case
    response = client.post(url("autorizar", case), {"huella": "0" * 64})
    assert response.status_code in (302, 401, 403)
    assert sp.Authorization.objects.count() == 0
    assert not tm.Job.objects.filter(kind__in=["classify_documents", "second_pass"]).exists()


# --- Pedir la lista y esperar --------------------------------------------------------------------


def test_the_evaluator_asks_for_the_list_and_sees_the_wait(classified_case, client):
    """REQ-216: «Ver qué saldría» encola un solo pedido de clasificación (no manda nada afuera) y la
    pantalla dice «Estamos revisando de qué trata cada archivo. Puede seguir trabajando.» con el
    avance que anota el pedido."""
    case = classified_case
    log_in(client, case.user)
    response = client.post(url("preparar", case))
    assert response.status_code == 302 and response["Location"].endswith("#d-segunda-lectura")
    client.post(url("preparar", case))  # un segundo clic no encola otro
    job = tm.Job.objects.get(kind="classify_documents")
    assert job.status == tm.JobStatus.QUEUED and external_requests() == 0
    jobs.report(job, "Revisando", 21, 38, scope="Oferta 2")
    sl = plain(detail(page(client, case)))
    assert "Estamos revisando de qué trata cada archivo. Puede seguir trabajando." in sl
    assert "Oferta 2 · 21 de 38 archivos revisados" in sl
    assert "Ver qué saldría" not in sl and "Autorizar el envío" not in sl


# --- La lista ------------------------------------------------------------------------------------


MOTIVES = {
    "Hoja de compliance: nunca sale.": "hoja.pdf",
    "Informe técnico del área: nunca sale.": "informe.pdf",
    "Parece un documento tributario: no sale.": "tributaria.pdf",
    "Parece un documento de identidad: no sale.": "identidad.pdf",
    "No pudimos decir con seguridad de qué trata: no sale.": "dudosa.pdf",
    "No se pudo leer lo que dice: no sale.": "sin-lectura.pdf",
    "Es una copia de otro archivo que ya sale.": "copia.pdf",
}


def test_every_reason_of_the_service_has_a_plain_sentence():
    """REQ-217: cada clave de motivo de la lista tiene su oración, sin claves ni códigos."""
    assert set(plan.REASONS) <= set(views_authorize.REASON_TEXT)
    for text in views_authorize.REASON_TEXT.values():
        assert text.endswith(".") and not re.search(r"[a-z]+_[a-z]+|REQ-|ADR-|T-\d", text)


def test_the_list_shows_what_goes_and_each_reason_it_does_not(classified_case, client):
    """REQ-217: los archivos que salen tienen casilla (marcada); los que no salen no, y cada uno dice
    su motivo con una oración llana; las clases excluidas, la hoja de compliance, el informe técnico,
    el sin lectura, el dudoso y la copia, todos con su motivo."""
    case = classified_case
    classified(case)
    log_in(client, case.user)
    html = detail(page(client, case))
    sl = plain(html)
    assert len(re.findall(r'<input type="checkbox" name="sale"[^>]* checked', html)) == 3
    for text, name in MOTIVES.items():
        assert text in sl
        assert f'aria-label="Enviar {name}"' not in html  # sin casilla
    for name in ("economica.pdf", "tecnica.pdf", "propuesta.pdf"):
        assert f'aria-label="Enviar {name}"' in html
    assert "Los puntos que se consultarían" in sl and "Los archivos de cada oferta" in sl
    assert "Estos son los archivos que saldrían y los que no. Los que no salen no se pueden agregar." in sl
    assert "Oferta A inventado" not in sl  # el oferente se muestra con su nombre, sin códigos
    assert "Autorizar el envío" in sl and "Ver qué saldría" in sl
    assert not re.search(r"\b(REQ|ADR)-\d|\bT-\d{3}|descarte|\bpar\b", sl, re.I)


def test_the_destination_and_the_cost_are_the_ones_of_the_service(classified_case, client):
    """REQ-220: el destino con el nombre legible del modelo y el costo con el gasto y el tope, de
    `Listing` y de `plan.destination()`."""
    case = classified_case
    classified(case)
    log_in(client, case.user)
    listing = plan.build(case.user, case.procedure)
    sl = plain(detail(page(client, case)))
    assert ("Los archivos van a Anthropic (api.anthropic.com), con el modelo Claude Opus 5.5. "
            "Salen tal cual, sin ocultar datos. El proveedor los borra dentro de los 30 días y "
            "no los usa para entrenar.") in sl
    estimate = views_authorize.usd(listing.estimate_usd)
    cap = views_authorize.usd(settings.EXTERNAL_CASE_CAP_USD)  # el tope sale de la configuración
    assert cap == "US$ 5,00"
    assert (f"Costo estimado: hasta {estimate}. Ya se gastó US$ 0,00 de los {cap} "
            "de este procedimiento.") in sl


def test_the_cap_shown_is_the_configured_one_not_a_fixed_text(classified_case, client, monkeypatch):
    """REQ-220: el tope que se lee en la pantalla sale de la configuración (hoy 5 USD): cambiarlo cambia
    el texto, y no queda un «2,00» fijo."""
    case = classified_case
    classified(case)
    log_in(client, case.user)
    assert "de los US$ 5,00 de este procedimiento" in plain(detail(page(client, case)))
    monkeypatch.setattr(settings, "EXTERNAL_CASE_CAP_USD", Decimal("7.5"))
    sl = plain(detail(page(client, case)))
    assert "de los US$ 7,50 de este procedimiento" in sl and "2,00" not in sl


def test_taking_a_file_off_and_putting_it_back(classified_case, client):
    """REQ-217: destildar y «Ver qué saldría» recarga la pantalla con el archivo quitado (conserva su
    casilla, desmarcada, con «Lo quitó usted.») y la cuenta de la oferta; volver a marcarlo lo
    restituye. Nada se guarda ni se encola."""
    case = classified_case
    classified(case)
    log_in(client, case.user)
    html = detail(page(client, case))
    seen = re.findall(r'name="visto" value="(\d+)"', html)
    tecnica = case.documents["tecnica.pdf"].pk
    assert str(tecnica) in seen and len(seen) == 3
    keep = [i for i in seen if i != str(tecnica)]
    response = client.post(url("ver", case), {"visto": seen, "sale": keep})
    assert response.status_code == 302 and f"sl_quitar={tecnica}" in response["Location"]
    again = detail(client.get(response["Location"]).content.decode())
    assert re.search(rf'name="sale" value="{tecnica}"(?![^>]* checked)', again)  # casilla desmarcada
    sl = plain(again)
    assert "Lo quitó usted." in sl
    assert "Oferta 1: saldría 1 archivo y no salen 8." in sl  # 7 que no salen + la quitada
    assert sp.Authorization.objects.count() == 0 and external_requests() == 0
    back = client.post(url("ver", case), {"visto": seen, "sale": seen})
    restored = detail(client.get(back["Location"]).content.decode())
    assert "Lo quitó usted." not in plain(restored)
    assert re.search(rf'name="sale" value="{tecnica}"[^>]* checked', restored)


# --- Autorizar -----------------------------------------------------------------------------------


def authorization_form(client, case, query=""):
    html = detail(page(client, case, query))
    return {"huella": re.search(r'name="huella" value="([0-9a-f]{64})"', html).group(1),
            "visto": re.findall(r'name="visto" value="(\d+)"', html),
            "sale": re.findall(r'name="sale" value="(\d+)"[^>]* checked', html)}


def test_the_evaluator_authorizes_what_he_saw_minus_what_he_took_off(classified_case, client):
    """REQ-216, REQ-217: «Autorizar el envío» guarda la lista que se mostró menos lo quitado y encola
    un solo pedido; la pantalla pasa a «Leyendo el punto N de M. La evaluación local no cambia.»; no
    sale ningún pedido afuera."""
    case = classified_case
    classified(case)
    log_in(client, case.user)
    form = authorization_form(client, case)
    tecnica = str(case.documents["tecnica.pdf"].pk)
    form["sale"] = [i for i in form["sale"] if i != tecnica]
    response = client.post(url("autorizar", case), form)
    assert response.status_code == 302 and response["Location"].endswith("#d-segunda-lectura")
    authorization = sp.Authorization.objects.get()
    assert authorization.user == case.user and authorization.list_sha256 == form["huella"]
    offer = next(o for o in authorization.plan["ofertas"] if o["oferta"] == case.a.pk)
    assert offer["quitados"] == [int(tecnica)]
    assert tecnica not in [str(i["documento"]) for i in offer["salen"]]
    job = tm.Job.objects.get(kind="second_pass")
    assert job.target_id == authorization.pk and external_requests() == 0
    sl = plain(detail(page(client, case)))
    assert "El envío está en espera. La evaluación local no cambia." in sl
    tm.Job.objects.filter(pk=job.pk).update(status=tm.JobStatus.RUNNING)
    total = sum(len(o["puntos"]) for o in authorization.plan["ofertas"])
    sl = plain(detail(page(client, case)))
    assert f"Leyendo el punto 1 de {total}. La evaluación local no cambia." in sl
    assert f"0 de {total} puntos leídos" in sl
    assert "Autorizar el envío" not in sl and "Ver qué saldría" not in sl


def test_a_changed_list_says_so_and_saves_nothing(classified_case, client):
    """REQ-216: si la lista cambió mientras se miraba (otra huella), no se guarda nada y la pantalla
    dice «La lista cambió mientras la miraba. Revísela de nuevo.» con la lista nueva."""
    case = classified_case
    classified(case)
    log_in(client, case.user)
    form = authorization_form(client, case)
    classify_with(case.documents["dudosa.pdf"], "otro")  # cambia la lista
    response = client.post(url("autorizar", case), form)
    assert response.status_code == 302 and "sl_motivo=lista_cambiada" in response["Location"]
    sl = plain(detail(client.get(response["Location"]).content.decode()))
    assert "La lista cambió mientras la miraba. Revísela de nuevo." in sl
    assert "Autorizar el envío" in sl  # con la lista nueva, para volver a mirarla
    assert sp.Authorization.objects.count() == 0
    assert not tm.Job.objects.filter(kind="second_pass").exists()


def test_a_list_over_the_cap_cannot_be_authorized(classified_case, client, monkeypatch):
    """REQ-220: si el estimado más lo ya gastado pasa el tope, la pantalla lo dice y no ofrece el
    botón; un POST igual se rechaza sin guardar nada."""
    case = classified_case
    classified(case)
    log_in(client, case.user)
    form = authorization_form(client, case)
    monkeypatch.setattr(settings, "EXTERNAL_CASE_CAP_USD", Decimal("0.05"))
    text = detail(page(client, case))
    sl = plain(text)
    assert "Este envío pasaría el tope de US$ 0,05 de este procedimiento. No puede salir." in sl
    assert "Autorizar el envío" not in sl and "Ver qué saldría" in sl
    response = client.post(url("autorizar", case), form)
    assert response.status_code == 302 and "sl_motivo=tope_superado" in response["Location"]
    assert sp.Authorization.objects.count() == 0 and not tm.Job.objects.filter(
        kind="second_pass").exists()


@pytest.mark.parametrize("reason", sorted(authorize.REFUSALS))
def test_every_refusal_of_the_service_has_its_sentence(reason):
    """REQ-216: cada rechazo del servicio tiene su oración (conclusión y qué hacer), sin códigos."""
    title, rest, tone = views_authorize.REFUSAL_TEXT[reason]
    assert title.endswith(".") and rest.endswith(".") and tone in ("nd", "no")
    assert not re.search(r"[a-z]+_[a-z]+|REQ-|ADR-|T-\d", title + rest)


def test_a_pending_request_refuses_a_second_authorization(classified_case, client):
    """REQ-216: con un envío en curso no se autoriza otro: «pedido en curso» con su oración."""
    case = classified_case
    classified(case)
    log_in(client, case.user)
    form = authorization_form(client, case)
    client.post(url("autorizar", case), form)
    response = client.post(url("autorizar", case), form)
    assert "sl_motivo=pedido_en_curso" in response["Location"]
    assert sp.Authorization.objects.count() == 1
    sl = plain(detail(client.get(response["Location"]).content.decode()))
    assert "Ya hay una segunda lectura en marcha para este procedimiento." in sl


# --- Terminado y sin respuesta -------------------------------------------------------------------


def finished(client, case, status):
    classified(case)
    log_in(client, case.user)
    client.post(url("autorizar", case), authorization_form(client, case))
    job = tm.Job.objects.get(kind="second_pass")
    tm.Job.objects.filter(pk=job.pk).update(status=status)
    return sp.Authorization.objects.get()


def test_the_summary_when_it_finished(classified_case, client):
    """REQ-216: terminado, cuenta las propuestas por estado y el costo contra el tope, y dice que no
    cambia ningún resultado."""
    case = classified_case
    authorization = finished(client, case, tm.JobStatus.DONE)
    requirement = case.f[0]
    for number, status in enumerate((sp.ProposalStatus.PROPUESTA, sp.ProposalStatus.PROPUESTA,
                                     sp.ProposalStatus.SIN_RESPUESTA)):
        sp.Proposal.objects.create(
            authorization=authorization, offer=case.a, requirement=case.f[number],
            status=status, outcome_model="", outcome="", citations=[], discarded=[])
    sl = plain(detail(page(client, case)))
    assert ("La segunda lectura terminó. El modelo externo hizo 2 propuestas. A 1 punto no se pudo "
            f"responder. Costo: US$ 0,00 de los {views_authorize.usd(settings.EXTERNAL_CASE_CAP_USD)} de este "
            "procedimiento.") in sl
    assert ("Cada propuesta está en su punto, marcada como del modelo externo. No cambia ningún "
            "resultado: decide la Comisión.") in sl
    assert "Ir a los puntos" not in sl and requirement is not None


def test_the_service_that_did_not_answer(classified_case, client):
    """REQ-216: si el pedido falló, «El servicio externo no respondió. La evaluación local quedó
    como estaba.» y un botón para volver a ver qué saldría."""
    case = classified_case
    finished(client, case, tm.JobStatus.FAILED)
    sl = plain(detail(page(client, case)))
    assert "El servicio externo no respondió. La evaluación local quedó como estaba." in sl
    assert "Ver qué saldría" in sl and "Autorizar el envío" not in sl


# --- Sin puntos ----------------------------------------------------------------------------------


def test_without_points_it_says_so(matrix, evaluator_user, client):
    """REQ-215: sin puntos que dependan de la lectura, «No hay puntos para una segunda lectura.», el
    mosaico con cero y ningún botón."""
    case = type("Case", (), {"procedure": matrix.procedure, "user": evaluator_user})()
    log_in(client, evaluator_user)
    text = page(client, case)
    sl = plain(detail(text))
    assert "No hay puntos para una segunda lectura." in sl
    from evaluon.second_pass import views_authorize
    assert views_authorize.tile(case.user, case.procedure).big == 0  # T-442: sin mosaico en pantalla
    assert "Ver qué saldría" not in sl


# --- Las oraciones sueltas -----------------------------------------------------------------------


def test_the_literal_sentences():
    """REQ-215, REQ-220: el nombre del modelo, el dinero y la oración de lo que no se consulta."""
    assert views_authorize.model_name("claude-opus-5-5") == "Claude Opus 5.5"
    assert views_authorize.usd(Decimal("0.7981")) == "US$ 0,80"
    assert views_authorize.usd(Decimal("2")) == "US$ 2,00"
    assert views_authorize.usd(0) == "US$ 0,00"
    sentence = views_authorize.not_consulted_sentence
    assert sentence({"criterio_de_la_comision": 1, "consulta_externa": 1, "sin_archivos": 0}) == (
        "Otros 2 no se consultan: 1 ya tiene un criterio de la Comisión y 1 depende de una "
        "consulta externa.")
    assert sentence({"criterio_de_la_comision": 0, "consulta_externa": 0, "sin_archivos": 0}) == ""
    assert sentence({"criterio_de_la_comision": 3, "consulta_externa": 0, "sin_archivos": 0}) == (
        "Otros 3 no se consultan: 3 ya tienen un criterio de la Comisión.")
    assert sentence({"criterio_de_la_comision": 0, "consulta_externa": 0, "sin_archivos": 1}) == (
        "Otro 1 no se consulta: 1 es de una oferta sin archivos que puedan salir.")


def test_the_count_matches_the_one_of_the_service(classified_case, client):
    """REQ-215: el número de la pantalla es el de `eligibility.counts` (el mismo para el mosaico y
    para el detalle), antes y después de revisar los archivos."""
    case = classified_case
    log_in(client, case.user)
    text = page(client, case)
    assert "Hay 6 puntos" in plain(detail(text))
    classified(case)
    listing = plan.build(case.user, case.procedure)
    text = page(client, case)
    assert f"Hay {listing.counts['consultables']} puntos" in plain(detail(text))
    assert f"Los puntos que se consultarían {listing.points}" in plain(detail(text))
