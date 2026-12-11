"""Verificación conjunta de T-430, T-431 y T-432 (REQ-215, REQ-216, REQ-217, REQ-218, REQ-220, REQ-221;
plan 030, «Pantallas» y «Seguridad»; ADR-0099 y ADR-0100).

Escrita para romper lo que dicen las tres tareas, no para confirmarlo: permisos del lado del servidor
en las cinco rutas nuevas, un formulario de autorización manipulado, aceptar y rechazar en condiciones
raras, el apagado, lo que se lee en pantalla, el comando del servicio y su compose. Datos inventados
(P4); sin red (`fake_external`) y sin GPU.
"""

import ast
import html as htmllib
import inspect
import re
from decimal import Decimal
from pathlib import Path

import pytest
import yaml
from django.conf import settings
from django.core.management import call_command
from django.test import Client
from django.urls import reverse
from io import StringIO

from evaluon.assessment import models as am
from evaluon.assessment.services import review
from evaluon.audit.models import AuditEvent, EventType, Outcome
from evaluon.second_pass import authorize, decide, plan, views_authorize
from evaluon.second_pass import models as sp
from evaluon.tenders import jobs
from evaluon.tenders import models as tm
from tests.accounts.test_session import TEST_PASSWORD
from tests.journey.test_pantallas_028a import con_nse  # noqa: F401  (fixture)
from tests.second_pass.points_case import classified_case, classify_with, points_case  # noqa: F401
from tests.second_pass.proposals_case import CITE_TEXT, propose

pytestmark = pytest.mark.django_db

ROOT = Path(settings.BASE_DIR)
TITLE = "Segunda lectura con un modelo externo (propuesta)"


@pytest.fixture(autouse=True)
def on(monkeypatch):
    """La función encendida: el interruptor y la etapa `relectura` en `externo` (sin clave: `app` no la tiene)."""
    monkeypatch.setattr(settings, "EXTERNAL_ENABLED", True)
    monkeypatch.setitem(settings.EXTERNAL_STAGES, "relectura", "externo")


# --- Ayudas ---------------------------------------------------------------------------------------


def log_in(client, user):
    assert client.login(username=user.username, password=TEST_PASSWORD)


def plain(text):
    text = re.sub(r"<(script|style)\b.*?</\1>", " ", text, flags=re.S | re.I)
    return " ".join(htmllib.unescape(re.sub(r"<[^>]+>", " ", text)).split())


def tab(case):
    return reverse("expedientes:evaluacion", args=[case.procedure.pk])


def proc_url(name, case_or_id):
    pk = getattr(getattr(case_or_id, "procedure", None), "pk", case_or_id)
    return reverse(f"second_pass:{name}", args=[pk])


def detail(text):
    start = text.index('id="d-segunda-lectura"')
    ends = [text.find(mark, start + 10) for mark in ('class="inline-detail"', 'id="seccion-detalle"')]
    return text[start:min(e for e in ends if e > 0)]


def block_of(html):
    """El HTML del bloque de la propuesta (de su `<section>` a su cierre), o `""`."""
    start = html.find(f'aria-label="{TITLE}"')
    if start < 0:
        return ""
    return html[html.rfind("<section", 0, start):html.index("</section>", start)]


def state():
    """Todo lo que una ruta podría dejar guardado o encolado (sin contar los hechos `rejected`)."""
    return {
        "jobs": tm.Job.objects.count(), "authorizations": sp.Authorization.objects.count(),
        "proposals": sp.Proposal.objects.count(), "sp_decisions": sp.Decision.objects.count(),
        "decisions": am.Decision.objects.count(), "results": am.Result.objects.count(),
        "classes": sp.DocumentClass.objects.count(),
        "external": AuditEvent.objects.filter(event_type=EventType.EXTERNAL_REQUEST).count(),
        "auth_events": AuditEvent.objects.filter(event_type=EventType.SECOND_PASS_AUTH,
                                                 outcome=Outcome.OK).count(),
        "decide_events": AuditEvent.objects.filter(event_type=EventType.SECOND_PASS_DECIDE,
                                                   outcome=Outcome.OK).count(),
    }


def classified(case):
    job = jobs.enqueue(tm.JobKind.CLASSIFY_DOCUMENTS, procedure=case.procedure,
                       requested_by=case.user, target_id=case.procedure.pk)
    tm.Job.objects.filter(pk=job.pk).update(status=tm.JobStatus.DONE)
    return job


def form_of(client, case, query=""):
    text = detail(client.get(tab(case) + query).content.decode())
    return {"huella": re.search(r'name="huella" value="([0-9a-f]{64})"', text).group(1),
            "visto": re.findall(r'name="visto" value="(\d+)"', text),
            "sale": re.findall(r'name="sale" value="(\d+)"[^>]* checked', text)}


def users(case, no_commission_user):
    return {"operator": case.operator, "reader": no_commission_user}


# =====================================================================================================
# 1. Permisos del lado del servidor en las cinco rutas
# =====================================================================================================


@pytest.mark.parametrize("name", ["preparar", "ver", "autorizar"])
@pytest.mark.parametrize("who", ["anonimo", "lectura", "operador", "evaluador_inactivo"])
def test_procedure_routes_do_nothing_without_the_evaluator_role(
        classified_case, no_commission_user, name, who):
    """REQ-216: sin sesión, con rol de lectura, con operador o con un evaluador dado de baja, un POST a
    las rutas del procedimiento no guarda ni encola nada ni manda nada afuera (con la lista de verdad
    y su huella, para que solo el rol lo detenga)."""
    case = classified_case
    classified(case)
    huella = plan.build(case.user, case.procedure).list_sha256
    client = Client()
    if who == "lectura":
        log_in(client, no_commission_user)
    elif who == "operador":
        log_in(client, case.operator)
    elif who == "evaluador_inactivo":
        log_in(client, case.user)
        case.user.is_active = False
        case.user.save()
    before = state()
    response = client.post(proc_url(name, case), {"huella": huella})
    assert response.status_code in ((302,) if who in ("anonimo", "evaluador_inactivo") else (403,))
    if response.status_code == 302:
        assert response["Location"].startswith(reverse(settings.LOGIN_URL)), response["Location"]
    assert state() == before


@pytest.mark.parametrize("name", ["preparar", "ver", "autorizar"])
@pytest.mark.parametrize("who", ["anonimo", "evaluador"])
def test_procedure_routes_have_no_effect_on_a_get(classified_case, name, who):
    """REQ-216: un GET (con parámetros que imitan un formulario) a una ruta con efecto no hace nada:
    405 para quien tiene sesión y al ingreso para quien no."""
    case = classified_case
    classified(case)
    client = Client()
    if who == "evaluador":
        log_in(client, case.user)
    before = state()
    response = client.get(proc_url(name, case), {"huella": "0" * 64, "visto": [1]})
    assert response.status_code == (405 if who == "evaluador" else 302)
    assert state() == before


@pytest.mark.parametrize("name", ["preparar", "ver", "autorizar"])
def test_procedure_routes_need_the_csrf_token(classified_case, name):
    """REQ-216: sin el token CSRF un POST de un evaluador con sesión se rechaza (403) y no deja nada."""
    case = classified_case
    classified(case)
    huella = plan.build(case.user, case.procedure).list_sha256
    client = Client(enforce_csrf_checks=True)
    log_in(client, case.user)
    before = state()
    assert client.post(proc_url(name, case), {"huella": huella}).status_code == 403
    assert state() == before


@pytest.mark.parametrize("name", ["preparar", "ver", "autorizar"])
@pytest.mark.parametrize("pk", [987654321, 10 ** 30])
def test_procedure_routes_of_a_missing_procedure_are_404(classified_case, name, pk):
    """REQ-216: un procedimiento que no existe (también uno con un número desmesurado) responde 404, no
    500, y no deja nada."""
    case = classified_case
    client = Client()
    log_in(client, case.user)
    before = state()
    assert client.post(proc_url(name, pk), {"huella": "0" * 64}).status_code == 404
    assert state() == before


@pytest.mark.parametrize("name", ["propuesta_aceptar", "propuesta_rechazar"])
@pytest.mark.parametrize("who", ["anonimo", "lectura", "operador", "evaluador_inactivo"])
def test_proposal_routes_do_nothing_without_the_evaluator_role(con_nse, no_commission_user,
                                                                operator_user, name, who):
    """REQ-218: sin sesión, con rol de lectura, con operador o con un evaluador dado de baja, aceptar y
    rechazar no dejan ninguna decisión; solo el hecho `rejected` cuando hay una persona identificada."""
    offer, req = con_nse.offers[0], con_nse.formal[0]
    proposal = propose(con_nse, offer, req, con_nse.ra[req.pk])
    client = Client()
    if who == "lectura":
        log_in(client, no_commission_user)
    elif who == "operador":
        log_in(client, operator_user)
    elif who == "evaluador_inactivo":
        log_in(client, con_nse.user)
        con_nse.user.is_active = False
        con_nse.user.save()
    before = state()
    response = client.post(reverse(f"second_pass:{name}", args=[proposal.pk]),
                           {"note": "Motivo.", "desde": "par"})
    assert response.status_code == (403 if who in ("lectura", "operador") else 302)
    assert state() == before


@pytest.mark.parametrize("name", ["propuesta_aceptar", "propuesta_rechazar"])
def test_proposal_routes_have_no_effect_on_a_get_and_need_the_csrf_token(con_nse, name):
    """REQ-218: un GET no decide nada (405) y un POST sin token CSRF se rechaza (403)."""
    offer, req = con_nse.offers[0], con_nse.formal[0]
    proposal = propose(con_nse, offer, req, con_nse.ra[req.pk])
    url = reverse(f"second_pass:{name}", args=[proposal.pk])
    client = Client(enforce_csrf_checks=True)
    log_in(client, con_nse.user)
    before = state()
    assert client.get(url, {"note": "Motivo."}).status_code == 405
    assert client.post(url, {"note": "Motivo.", "desde": "par"}).status_code == 403
    assert state() == before


@pytest.mark.parametrize("name", ["propuesta_aceptar", "propuesta_rechazar"])
@pytest.mark.parametrize("pk", [987654321, 10 ** 30])
def test_proposal_routes_of_a_missing_proposal_are_404(con_nse, name, pk):
    """REQ-218: una propuesta que no existe (también con un número desmesurado) responde 404, no 500."""
    client = Client()
    log_in(client, con_nse.user)
    before = state()
    response = client.post(reverse(f"second_pass:{name}", args=[pk]), {"note": "x"})
    assert response.status_code == 404
    assert state() == before


def test_no_view_of_the_feature_has_an_effect_on_a_get():
    """REQ-216, REQ-218: toda ruta que hace algo está detrás de `require_POST`; las pantallas de lectura
    (la sección y el punto) no escriben."""
    from evaluon.second_pass import urls_authorize, urls_proposal, views_proposal
    for pattern in (*urls_authorize.urlpatterns, *urls_proposal.urlpatterns):
        if pattern.name == "estado":   # T-504: GET de solo lectura (`test_t504_estado_segunda_lectura.py`)
            assert re.search(r"@require_GET\s+def state_view\b",
                             inspect.getsource(inspect.getmodule(pattern.callback)))
            continue
        view = pattern.callback
        source = inspect.getsource(inspect.getmodule(view))
        name = view.__name__
        # `require_POST` envuelve la función con ese nombre: se mira el código fuente de su definición.
        assert re.search(rf"@require_POST\s+def {name}\b", source), name
    assert views_proposal.accept and views_proposal.reject


# =====================================================================================================
# 2. «Autorizar el envío» con el formulario manipulado
# =====================================================================================================


def saved_files(authorization):
    return {(o["oferta"], i["documento"]) for o in authorization.plan["ofertas"] for i in o["salen"]}


def listed_files(case):
    listing = plan.build(case.user, case.procedure)
    return {(e["oferta"], i["documento"]) for e in listing.entries for i in e["salen"]}


def excluded_ids(case):
    d = case.documents
    return [d[n].pk for n in ("tributaria.pdf", "identidad.pdf", "hoja.pdf", "informe.pdf",
                              "dudosa.pdf", "sin-lectura.pdf", "copia.pdf")]


def test_a_forged_form_never_makes_an_excluded_file_go_out(classified_case):
    """REQ-217: ids de archivos excluidos, de otra oferta, de otro procedimiento, inexistentes, no
    numéricos y desmesurados, mandados como «visto» o como «sale» a mano, no cambian lo que sale: lo
    guardado es la lista armada por el sistema menos lo que el evaluador quitó, y nada más."""
    case = classified_case
    classified(case)
    client = Client()
    log_in(client, case.user)
    form = form_of(client, case)
    seen_legit = {int(i) for i in form["visto"]}
    outside = classified_case.b.documents.get().pk  # un documento legítimo de otra oferta del mismo procedimiento
    forged = {**form,
              "visto": form["visto"] + [str(i) for i in excluded_ids(case)] + [
                  "999999999", "abc", "", "1e3", "-5", str(10 ** 30), "0"],
              "sale": form["sale"] + [str(i) for i in excluded_ids(case)] + ["777777777", "x"]}
    listed = listed_files(case)
    response = client.post(proc_url("autorizar", case), forged)
    assert response.status_code == 302, response.content[:300]
    authorization = sp.Authorization.objects.get()
    assert saved_files(authorization) == listed  # nada más y nada menos
    assert not saved_files(authorization) & {(o["oferta"], d) for o in authorization.plan["ofertas"]
                                             for d in excluded_ids(case)}
    assert {d for _, d in saved_files(authorization)} <= seen_legit | {outside}
    assert external_count() == 0


def external_count():
    return AuditEvent.objects.filter(event_type=EventType.EXTERNAL_REQUEST).count()


def test_excluded_ids_posted_only_as_a_checked_box_are_ignored(classified_case):
    """REQ-217: marcar a mano (con «sale») un archivo excluido que nunca estuvo en la lista no lo hace
    salir."""
    case = classified_case
    classified(case)
    client = Client()
    log_in(client, case.user)
    form = form_of(client, case)
    form["sale"] = form["sale"] + [str(i) for i in excluded_ids(case)]
    form["visto"] = []  # sin lo visto: nada se quita
    client.post(proc_url("autorizar", case), form)
    authorization = sp.Authorization.objects.get()
    assert saved_files(authorization) == listed_files(case)


def test_what_is_saved_is_what_the_evaluator_saw_minus_what_he_took_off(classified_case):
    """REQ-216: quitar un archivo que sí estaba en la lista lo saca de lo guardado, lo registra en
    «quitados» y lo deja entre los que no salen con su motivo; lo demás queda igual."""
    case = classified_case
    classified(case)
    client = Client()
    log_in(client, case.user)
    form = form_of(client, case)
    tecnica = case.documents["tecnica.pdf"].pk
    form["sale"] = [i for i in form["sale"] if i != str(tecnica)]
    listed = listed_files(case)
    client.post(proc_url("autorizar", case), form)
    authorization = sp.Authorization.objects.get()
    assert saved_files(authorization) == listed - {(case.a.pk, tecnica)}
    entry = next(o for o in authorization.plan["ofertas"] if o["oferta"] == case.a.pk)
    assert entry["quitados"] == [tecnica]
    assert {"documento": tecnica, "motivo": plan.QUITADO} in [
        {"documento": i["documento"], "motivo": i["motivo"]} for i in entry["no_salen"]]


@pytest.mark.parametrize("huella", ["", "0" * 64, "x" * 5000, None])
def test_an_old_or_missing_fingerprint_saves_nothing(classified_case, huella):
    """REQ-216: una huella vieja, vacía, absurda o ausente: «lista cambiada», sin guardar ni encolar."""
    case = classified_case
    classified(case)
    client = Client()
    log_in(client, case.user)
    form = form_of(client, case)
    if huella is None:
        del form["huella"]
    else:
        form["huella"] = huella
    before = state()
    response = client.post(proc_url("autorizar", case), form)
    assert response.status_code == 302 and "sl_motivo=lista_cambiada" in response["Location"]
    assert state() == before


def test_an_empty_form_with_the_right_fingerprint_sends_the_listed_files_and_an_empty_one_nothing(
        classified_case):
    """REQ-216: un formulario sin «visto» ni «sale» (lista vacía) no quita nada y manda exactamente la
    lista del sistema; quitar todas las casillas no deja salir ningún archivo y se rechaza."""
    case = classified_case
    classified(case)
    client = Client()
    log_in(client, case.user)
    form = form_of(client, case)
    removed_all = {"huella": form["huella"], "visto": form["visto"], "sale": []}
    before = state()
    response = client.post(proc_url("autorizar", case), removed_all)
    assert "sl_motivo=sin_archivos" in response["Location"] and state() == before
    client.post(proc_url("autorizar", case), {"huella": form["huella"]})
    assert saved_files(sp.Authorization.objects.get()) == listed_files(case)


def test_more_than_five_hundred_ids_are_cut_not_followed(classified_case):
    """REQ-217: una lista de cientos de ids no rompe la pantalla ni quita de más."""
    case = classified_case
    classified(case)
    client = Client()
    log_in(client, case.user)
    form = form_of(client, case)
    response = client.post(proc_url("ver", case), {"visto": [str(i) for i in range(1, 900)],
                                                   "sale": []})
    assert response.status_code == 302
    page = client.get(response["Location"])
    assert page.status_code == 200
    huge = client.get(tab(case) + "?" + "&".join(f"sl_quitar={i}" for i in range(1, 900)))
    assert huge.status_code == 200
    overflow = client.get(tab(case) + "?sl_quitar=" + str(10 ** 30) + "&sl_quitar=x&sl_motivo=<script>x</script>")
    assert overflow.status_code == 200
    assert "<script>x</script>" not in overflow.content.decode()
    assert sp.Authorization.objects.count() == 0 and form


def test_the_two_clicks_authorize_only_once(classified_case):
    """REQ-216: dos envíos seguidos del formulario guardan una sola autorización y un solo pedido."""
    case = classified_case
    classified(case)
    client = Client()
    log_in(client, case.user)
    form = form_of(client, case)
    client.post(proc_url("autorizar", case), form)
    second = client.post(proc_url("autorizar", case), form)
    assert "sl_motivo=pedido_en_curso" in second["Location"]
    assert sp.Authorization.objects.count() == 1
    assert tm.Job.objects.filter(kind="second_pass").count() == 1


def test_authorization_does_not_use_stale_classes_after_a_reclassification(classified_case):
    """REQ-217: si un archivo pasa a una clase excluida entre la vista y el clic, la huella cambia y no se
    autoriza."""
    case = classified_case
    classified(case)
    client = Client()
    log_in(client, case.user)
    form = form_of(client, case)
    classify_with(case.documents["tecnica.pdf"], "identidad")
    before = state()
    response = client.post(proc_url("autorizar", case), form)
    assert "sl_motivo=lista_cambiada" in response["Location"] and state() == before


def test_the_views_never_build_requests_or_call_the_provider():
    """REQ-216: ni las vistas ni sus plantillas ni la etiqueta del bloque importan el cliente, la puerta,
    el sello del pedido, el armado ni la ejecución del pedido, y de `ledger` solo leen el gasto y el
    tope."""
    forbidden_modules = {"evaluon.ai.external.client", "evaluon.ai.external.guard",
                         "evaluon.ai.external.payload", "evaluon.second_pass.request",
                         "evaluon.second_pass.run"}
    forbidden_names = {"client", "guard", "payload", "request", "run", "ExternalPayload"}
    files = [ROOT / "evaluon/second_pass" / name for name in (
        "views_authorize.py", "views_proposal.py", "proposal_block.py", "urls_authorize.py",
        "urls_proposal.py", "templatetags/second_pass_tags.py", "templatetags/segunda_lectura.py")]
    for path in files:
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom):
                module = node.module or ""
                assert module not in forbidden_modules, (path.name, module)
                for alias in node.names:
                    assert f"{module}.{alias.name}" not in forbidden_modules, (path.name, alias.name)
                    if module in ("evaluon.ai.external", "evaluon.second_pass"):
                        assert alias.name not in forbidden_names, (path.name, alias.name)
            if isinstance(node, ast.Import):
                for alias in node.names:
                    assert alias.name not in forbidden_modules, (path.name, alias.name)
            if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name) \
                    and node.value.id == "ledger":
                assert node.attr in {"spent_case", "case_cap"}, (path.name, node.attr)
    for template in (ROOT / "evaluon/templates/second_pass").glob("*.html"):
        text = template.read_text(encoding="utf-8")
        assert not re.search(r"external|ExternalPayload|ledger|guard\.|send_message", text), template.name


# =====================================================================================================
# 3. Aceptar y rechazar
# =====================================================================================================


def post_decision(client, name, proposal, **data):
    return client.post(reverse(f"second_pass:{name}", args=[proposal.pk]), {"desde": "par", **data})


def test_accepting_goes_through_review_decide_with_the_note_and_only_then_changes_the_result(con_nse):
    """REQ-218: antes de aceptar el resultado vigente es el de siempre; aceptar por la vista crea una
    corrección de la Comisión con la nota (propuesta, fundamento, cita) por `review.decide` y recién
    entonces el resultado efectivo cambia."""
    offer, req = con_nse.offers[0], con_nse.formal[0]
    base = con_nse.ra[req.pk]
    proposal = propose(con_nse, offer, req, base)
    assert review.effective_outcome(base) == am.Outcome.NO_DETERMINADO
    client = Client()
    log_in(client, con_nse.user)
    calls = []
    original = review.decide
    review.decide = lambda *a, **k: (calls.append((a, k)), original(*a, **k))[1]
    try:
        assert post_decision(client, "propuesta_aceptar", proposal).status_code == 302
    finally:
        review.decide = original
    assert len(calls) == 1
    decision = review.current_decision(base)
    assert decision.action == am.Action.CORREGIR and decision.outcome_after == "cumple"
    assert decision.note.startswith("Propuesta externa 1 (") and CITE_TEXT in decision.note
    assert review.effective_outcome(base) == "cumple"


def test_rejecting_keeps_the_result_and_records_who_and_why(con_nse):
    """REQ-218: rechazar no crea decisión de la Comisión ni cambia el resultado; guarda quién y por qué."""
    offer, req = con_nse.offers[0], con_nse.formal[0]
    base = con_nse.ra[req.pk]
    proposal = propose(con_nse, offer, req, base)
    client = Client()
    log_in(client, con_nse.user)
    before = state()
    post_decision(client, "propuesta_rechazar", proposal, note="No coincide.")
    after = state()
    assert after["decisions"] == before["decisions"] and after["sp_decisions"] == 1
    assert review.effective_outcome(base) == am.Outcome.NO_DETERMINADO
    saved = sp.Decision.objects.get()
    assert (saved.action, saved.user, saved.note) == ("rechazar", con_nse.user, "No coincide.")
    # sin motivo no se rechaza
    other = propose(con_nse, offer, con_nse.formal[1], con_nse.ra[con_nse.formal[1].pk])
    post_decision(client, "propuesta_rechazar", other, note="   ")
    assert sp.Decision.objects.count() == 1


@pytest.mark.parametrize("kind", ["no_aplica", "no_determinado", "sin_respuesta", "bloqueada", "tope"])
def test_a_proposal_that_is_not_cumple_or_no_cumple_cannot_be_decided(con_nse, kind):
    """REQ-218 (decisión del responsable): «No aplica», «No determinado» y las que no llegaron no se
    aceptan ni se rechazan; la vista no ofrece botón y el POST no deja nada."""
    offer, req = con_nse.offers[0], con_nse.formal[0]
    extra = ({"outcome": kind} if kind in ("no_aplica", "no_determinado") else {"status": kind})
    proposal = propose(con_nse, offer, req, con_nse.ra[req.pk], **extra)
    client = Client()
    log_in(client, con_nse.user)
    point = reverse("expedientes:s4_par", args=[con_nse.procedure.pk, offer.pk, req.pk])
    html = client.get(point).content.decode()
    assert TITLE in html
    shown = plain(block_of(html))
    assert "Aceptar la propuesta" not in shown and "Rechazar la propuesta" not in shown
    before = state()
    for name in ("propuesta_aceptar", "propuesta_rechazar"):
        post_decision(client, name, proposal, note="Motivo.")
    assert state() == before


def test_an_old_proposal_a_decided_one_and_a_decided_point_cannot_be_accepted(con_nse):
    """REQ-218: una propuesta vieja cuando hay otra más nueva, una ya decidida y un punto que la
    Comisión ya decidió se rechazan por la vista sin dejar nada."""
    offer, f = con_nse.offers[0], con_nse.formal
    base = con_nse.ra[f[0].pk]
    old = propose(con_nse, offer, f[0], base)
    new = propose(con_nse, offer, f[0], base)
    client = Client()
    log_in(client, con_nse.user)
    before = state()
    post_decision(client, "propuesta_aceptar", old)
    post_decision(client, "propuesta_rechazar", old, note="No.")
    assert state() == before
    post_decision(client, "propuesta_aceptar", new)
    assert state()["decisions"] == before["decisions"] + 1
    # ya decidida: ni aceptar ni rechazar de nuevo
    after = state()
    post_decision(client, "propuesta_aceptar", new)
    post_decision(client, "propuesta_rechazar", new, note="Ahora no.")
    assert state() == after
    # un punto que la Comisión decidió a mano
    other = propose(con_nse, offer, f[1], con_nse.ra[f[1].pk])
    review.decide(con_nse.user, con_nse.ra[f[1].pk].pk, am.Action.CORREGIR, outcome_after="cumple",
                  note="A mano.")
    mid = state()
    post_decision(client, "propuesta_aceptar", other)
    post_decision(client, "propuesta_rechazar", other, note="No.")
    assert state() == mid


def test_a_double_submit_leaves_one_decision(con_nse):
    """REQ-218: dos POST seguidos de «Aceptar» dejan una sola decisión de la Comisión, una sola de la
    segunda lectura y un solo hecho; dos de «Rechazar», una sola."""
    offer, f = con_nse.offers[0], con_nse.formal
    accepted = propose(con_nse, offer, f[0], con_nse.ra[f[0].pk])
    rejected = propose(con_nse, offer, f[1], con_nse.ra[f[1].pk])
    client = Client()
    log_in(client, con_nse.user)
    for _ in range(2):
        post_decision(client, "propuesta_aceptar", accepted)
        post_decision(client, "propuesta_rechazar", rejected, note="No.")
    assert am.Decision.objects.filter(result=con_nse.ra[f[0].pk]).count() == 1
    assert sp.Decision.objects.filter(proposal=accepted).count() == 1
    assert sp.Decision.objects.filter(proposal=rejected).count() == 1
    assert AuditEvent.objects.filter(event_type=EventType.SECOND_PASS_DECIDE, outcome=Outcome.OK).count() == 2
    # aceptar y después rechazar (o al revés) tampoco deja dos
    post_decision(client, "propuesta_rechazar", accepted, note="Tarde.")
    post_decision(client, "propuesta_aceptar", rejected)
    assert sp.Decision.objects.count() == 2


def test_a_newer_result_of_the_point_invalidates_the_acceptance_and_the_block_says_so(con_nse):
    """REQ-218: si el punto tiene un resultado más nuevo, aceptar no crea nada y el aviso lo dice con
    palabras llanas."""
    offer, f = con_nse.offers[0], con_nse.formal
    base = con_nse.ra[f[0].pk]
    proposal = propose(con_nse, offer, f[0], base)
    run = am.Run.objects.create(
        request=base.run.request, offer=offer, matrix_version=base.run.matrix_version, number=2,
        channel=am.Channel.SCREEN, documents=[], norms={}, models_used={}, parameters={},
        prompt_versions={})
    am.Result.objects.create(run=run, offer=offer, requirement=f[0], outcome=am.Outcome.CUMPLE,
                             exigence=am.Exigence.CONDICION, explanation="Más nueva.", facts={})
    client = Client()
    log_in(client, con_nse.user)
    before = state()
    response = post_decision(client, "propuesta_aceptar", proposal)
    assert response.status_code == 302 and state() == before
    page = client.get(response["Location"]).content.decode()
    assert not re.search(r"(?<![A-Za-z])(T|REQ|ADR)-\d+|Traceback|ReviewRefused", page)


def test_text_from_the_model_and_from_the_evaluator_is_escaped(con_nse):
    """REQ-218: el fundamento, la cita, el nombre de archivo y el motivo de rechazo se muestran como
    texto: nada de lo que escribe el modelo o la persona se interpreta como HTML."""
    offer, f = con_nse.offers[0], con_nse.formal
    document = offer.documents.first()
    bad = "<script>alert('x')</script>"
    proposal = propose(con_nse, offer, f[0], con_nse.ra[f[0].pk], rationale=bad,
                       citations=[{"documento": document.pk, "texto": bad, "nivel": 1, "pagina": 1,
                                   "archivo": "<b>a</b>.pdf"}])
    client = Client()
    log_in(client, con_nse.user)
    post_decision(client, "propuesta_rechazar", proposal, note="<img src=x onerror=alert(1)>")
    page = client.get(reverse("expedientes:s4_par",
                              args=[con_nse.procedure.pk, offer.pk, f[0].pk])).content.decode()
    block = block_of(page)
    assert block and "<script>alert" not in block and "<img src=x" not in block and "<b>a</b>" not in block
    assert "&lt;script&gt;" in block


# =====================================================================================================
# 4. Apagado
# =====================================================================================================


@pytest.mark.parametrize("off", ["interruptor", "etapa"])
def test_off_the_five_routes_are_404_for_any_method_and_the_screens_do_not_change(
        con_nse, monkeypatch, off):
    """REQ-221: apagada la función (o con la etapa en `local`) no hay mosaico ni bloque aunque haya
    propuestas y autorizaciones guardadas; las cinco rutas dan 404 con GET y con POST, y las pantallas
    son idénticas a las de antes."""
    case = con_nse
    client = Client()
    log_in(client, case.user)
    if off == "interruptor":
        monkeypatch.setattr(settings, "EXTERNAL_ENABLED", False)
    else:
        monkeypatch.setitem(settings.EXTERNAL_STAGES, "relectura", "local")
    client.get(tab(case))  # el aviso de pedidos terminados se muestra una sola vez
    page = client.get(tab(case)).content.decode()
    again = client.get(tab(case)).content.decode()
    strip = lambda t: re.sub(r'(csrfmiddlewaretoken" value=")[^"]*', r"\1", t)  # noqa: E731
    assert strip(page) == strip(again)
    assert "Segunda lectura" not in page and "m-segunda_lectura" not in page
    for name in ("preparar", "ver", "autorizar"):
        for method in (client.get, client.post):
            assert method(proc_url(name, case), {"huella": "0" * 64}).status_code == 404
    offer, req = con_nse.offers[0], con_nse.formal[0]
    stored = propose(con_nse, offer, req, con_nse.ra[req.pk])
    for name in ("propuesta_aceptar", "propuesta_rechazar"):
        assert client.post(reverse(f"second_pass:{name}", args=[stored.pk]),
                           {"note": "x"}).status_code == 404
    assert not sp.Decision.objects.exists()
    # aunque haya una propuesta guardada, el punto no dibuja el bloque
    page = client.get(reverse("expedientes:s4_par", args=[case.procedure.pk, offer.pk, req.pk]))
    assert page.status_code == 200 and TITLE not in page.content.decode()


# =====================================================================================================
# 5. Lo que se muestra
# =====================================================================================================

CODE = re.compile(r"(?<![A-Za-z])(T|REQ|ADR|D|H)-\d+")
KEYS = sorted({k for k in set(plan.REASONS) | set(authorize.REFUSALS) if "_" in k} | {
    "sugerido_compliance", "hoja_compliance", "informe_tecnico", "quitado_por_evaluador",
    "lista_cambiada", "tope_superado", "sin_archivos", "pedido_en_curso", "funcion_apagada",
    "no_ubicada", "nota_subclausula", "outcome", "second_pass", "classify_documents", "sl_motivo",
    "sl_quitar", "list_sha256", "no_cumple", "no_aplica", "no_determinado"})


def assert_clean(text, where):
    assert not CODE.search(text), (where, CODE.search(text))
    for key in KEYS:
        assert key not in text, (where, key)
    assert not re.search(r"\b[0-9a-f]{40,}\b", text), where
    assert not re.search(r"descarte|descartar", text, re.I), where
    assert "None" not in text and "{{" not in text and "{%" not in text, where


def test_every_state_of_the_screen_reads_without_codes(classified_case, client):
    """REQ-215, REQ-216, REQ-217, REQ-220: en cada estado de la pantalla, lo que se lee no trae códigos
    internos, claves de motivo, huellas ni la palabra «descarte» referida a ofertas."""
    case = classified_case
    log_in(client, case.operator)
    assert_clean(plain(detail(client.get(tab(case)).content.decode())), "operador")
    client.logout()
    log_in(client, case.user)
    assert_clean(plain(detail(client.get(tab(case)).content.decode())), "antes")
    job = jobs.enqueue(tm.JobKind.CLASSIFY_DOCUMENTS, procedure=case.procedure,
                       requested_by=case.user, target_id=case.procedure.pk)
    jobs.report(job, "Revisando", 3, 9, scope="Oferta 1")
    assert_clean(plain(detail(client.get(tab(case)).content.decode())), "clasificando")
    tm.Job.objects.filter(pk=job.pk).update(status=tm.JobStatus.DONE)
    text = detail(client.get(tab(case)).content.decode())
    assert_clean(plain(text), "lista")
    for reason in authorize.REFUSALS:
        shown = plain(detail(client.get(tab(case) + f"?sl_motivo={reason}").content.decode()))
        assert_clean(shown, f"motivo {reason}")
    form = form_of(client, case)
    client.post(proc_url("autorizar", case), form)
    assert_clean(plain(detail(client.get(tab(case)).content.decode())), "enviando")
    second = tm.Job.objects.get(kind="second_pass")
    for status in (tm.JobStatus.RUNNING, tm.JobStatus.DONE, tm.JobStatus.FAILED):
        tm.Job.objects.filter(pk=second.pk).update(status=status)
        assert_clean(plain(detail(client.get(tab(case)).content.decode())), status)


def test_each_reason_and_each_refusal_has_its_own_sentence():
    """REQ-217: ninguna clave de motivo cae en el texto genérico ni queda sin traducir: cada una tiene
    una oración propia y distinta; los rechazos de `authorize` también."""
    texts = [views_authorize.REASON_TEXT[reason] for reason in plan.REASONS]
    assert len(set(texts)) == len(plan.REASONS)  # ninguna comparte oración con otra
    generic = views_authorize.REASON_TEXT[plan.DUDOSO]
    assert [r for r in plan.REASONS if views_authorize.REASON_TEXT[r] == generic] == [plan.DUDOSO]
    sentences = [views_authorize.REFUSAL_TEXT[reason][:2] for reason in authorize.REFUSALS]
    assert len(set(sentences)) == len(authorize.REFUSALS)
    # lo que el servicio de decidir dice a la persona también está en español llano
    source = inspect.getsource(decide)
    for message in re.findall(r'ProposalRefused\(\s*"([^"]+)"', source):
        assert not re.search(r"[a-z]+_[a-z]+|REQ-|ADR-|T-\d", message), message


def test_the_proposal_block_sentences_are_the_ones_of_the_mockup(con_nse):
    """REQ-218: las oraciones del bloque salen literales de la maqueta aprobada."""
    offer, f = con_nse.offers[0], con_nse.formal
    cumple = propose(con_nse, offer, f[0], con_nse.ra[f[0].pk])
    nd = propose(con_nse, offer, f[1], con_nse.ra[f[1].pk], outcome="no_determinado",
                 outcome_model="cumple", citations=None,
                 discarded=[{"tipo": "cita", "numero": 1, "texto": "x", "motivo": "no_ubicada"}])
    client = Client()
    log_in(client, con_nse.user)

    def block(requirement):
        page = client.get(reverse("expedientes:s4_par", args=[
            con_nse.procedure.pk, offer.pk, requirement.pk])).content.decode()
        return plain(block_of(page))

    one = block(f[0])
    assert "El modelo externo propone: Cumple." in one
    assert ("Esto es una propuesta: decide la Comisión. El resultado de arriba sigue vigente hasta "
            "que la Comisión decida.") in one
    assert "Si la acepta, queda como decisión de la Comisión, con el fundamento y la cita en la nota." in one
    assert "Motivo del rechazo" in one and "Dónde lo dice" in one and "Por qué" in one
    two = block(f[1])
    assert "El modelo externo propone: probablemente cumple." in two
    assert "No dio una cita que se pueda comprobar; verifíquelo en el archivo." in two
    assert "No hay una cita que se pueda comprobar." in two
    assert "Se descartó una cita porque no es texto de los archivos enviados." in two
    assert cumple and nd


# =====================================================================================================
# 6. T-430: el comando y el compose
# =====================================================================================================

SENTINEL = "SENTINELA-clave-inventada-0123456789"


def run_command(*args):
    out, err = StringIO(), StringIO()
    call_command("procesar_segunda_pasada", *args, stdout=out, stderr=err)
    return out.getvalue() + err.getvalue()


def make_job(kind, user, procedure, status=tm.JobStatus.QUEUED, target=987654):
    job = jobs.enqueue(kind, procedure=procedure, requested_by=user, target_id=target)
    tm.Job.objects.filter(pk=job.pk).update(status=status)
    return job


def test_the_command_serves_only_second_pass_jobs_and_never_prints_the_key(
        procedure, evaluator_user, monkeypatch):
    """REQ-216, REQ-221: con la función encendida y la clave en el entorno toma solo `second_pass`; no
    toca `classify_documents`, `evaluate_offers` ni los del Portal; no imprime la clave ni variables
    del entorno."""
    monkeypatch.setenv("ANTHROPIC_API_KEY", SENTINEL)
    monkeypatch.setenv("POSTGRES_PASSWORD_VERLOTE", "OTRO-SECRETO-" + "9" * 12)
    mine = make_job(tm.JobKind.SECOND_PASS, evaluator_user, procedure)
    others = [make_job(kind, evaluator_user, procedure) for kind in (
        tm.JobKind.CLASSIFY_DOCUMENTS, tm.JobKind.EVALUATE_OFFERS, tm.JobKind.PORTAL_EXPLORE)]
    output = run_command("--hasta-vaciar")
    assert SENTINEL not in output and "OTRO-SECRETO" not in output and "POSTGRES" not in output
    mine.refresh_from_db()
    assert mine.status in (tm.JobStatus.FAILED, tm.JobStatus.DONE)
    for job in others:
        job.refresh_from_db()
        assert job.status == tm.JobStatus.QUEUED, job.kind
    assert SENTINEL not in (mine.error or "")


@pytest.mark.parametrize("why", ["apagado", "etapa_local", "sin_clave"])
def test_the_command_off_or_without_the_key_takes_and_marks_nothing(
        procedure, evaluator_user, monkeypatch, why):
    """REQ-221: apagado, con la etapa en `local` o sin clave no toma ningún pedido y no toca el que
    quedó en curso; lo dice en una línea sin datos del entorno."""
    monkeypatch.setenv("ANTHROPIC_API_KEY", SENTINEL)
    if why == "apagado":
        monkeypatch.setattr(settings, "EXTERNAL_ENABLED", False)
    elif why == "etapa_local":
        monkeypatch.setitem(settings.EXTERNAL_STAGES, "relectura", "local")
    else:
        monkeypatch.delenv("ANTHROPIC_API_KEY")
    waiting = make_job(tm.JobKind.SECOND_PASS, evaluator_user, procedure)
    running = make_job(tm.JobKind.SECOND_PASS, evaluator_user, procedure, tm.JobStatus.RUNNING)
    output = run_command("--hasta-vaciar")
    assert "sin atender pedidos" in output and SENTINEL not in output
    waiting.refresh_from_db()
    running.refresh_from_db()
    assert waiting.status == tm.JobStatus.QUEUED and running.status == tm.JobStatus.RUNNING
    assert not tm.Job.objects.filter(status=tm.JobStatus.FAILED).exists()
    assert AuditEvent.objects.filter(event_type=EventType.EXTERNAL_REQUEST).count() == 0


def compose_texts():
    base = (ROOT / "docker-compose.yml").read_text(encoding="utf-8")
    overlay_path = ROOT / "docker-compose.segunda-pasada.yml"
    if not overlay_path.is_file():
        pytest.skip("el complemento no está montado")
    return base, overlay_path.read_text(encoding="utf-8"), yaml.safe_load(base), yaml.safe_load(
        overlay_path.read_text(encoding="utf-8"))


def test_the_overlay_gives_the_key_and_the_exit_only_to_the_new_service():
    """P4, ADR-0099: leyendo los YAML, la clave (por nombre o por archivo) llega solo a
    `segunda_pasada_worker`; `egress` la usan solo `portal_worker` y ese servicio; el compose base no
    trae la clave, no la interpola y no cambió respecto de `main` en lo que toca a la clave."""
    base_text, overlay_text, base, overlay = compose_texts()
    assert set(overlay["services"]) == {"segunda_pasada_worker"}
    assert "ANTHROPIC" not in base_text
    service = overlay["services"]["segunda_pasada_worker"]
    assert service["env_file"] == [
        "${SEGUNDA_PASADA_ENV_FILE:?Falta SEGUNDA_PASADA_ENV_FILE (ruta de un archivo fuera del "
        "repositorio con ANTHROPIC_API_KEY)}"]
    assert "ANTHROPIC_API_KEY" not in yaml.safe_dump({k: v for k, v in service.items()
                                                      if k != "env_file"})
    assert set(service["networks"]) == {"internal", "egress"}
    assert "web" not in service["networks"] and "ports" not in service
    # lo que hereda por `extends` (el anclaje común del compose base) no publica puertos ni trae clave
    parent = base["services"][service["extends"]["service"]]
    assert "ports" not in parent and "env_file" not in parent
    assert "ANTHROPIC_API_KEY" not in yaml.safe_dump(parent)
    for name, other in base["services"].items():
        networks = other.get("networks", [])
        if name not in ("portal_worker",):
            assert "egress" not in networks, name
        assert "env_file" not in other, name
    assert not re.search(r"sk-ant|ANTHROPIC_API_KEY=[A-Za-z0-9_-]{8,}", overlay_text)


def test_the_runbook_has_no_secrets_and_matches_the_files():
    """ADR-0099: el runbook no trae claves y sus pasos nombran lo que existe: el complemento, la variable
    de ruta, el servicio, el comando y los interruptores."""
    text = (ROOT / "docs/runbook-segunda-pasada.md").read_text(encoding="utf-8")
    base_text, overlay_text, base, overlay = compose_texts()
    assert not re.search(r"sk-ant|ANTHROPIC_API_KEY=[A-Za-z0-9]", text)
    for name in ("docker-compose.segunda-pasada.yml", "SEGUNDA_PASADA_ENV_FILE", "segunda_pasada_worker",
                 "EXTERNAL_ENABLED=true", "EXTERNAL_STAGE_RELECTURA=externo"):
        assert name in text, name
    assert "SEGUNDA_PASADA_ENV_FILE" in overlay_text and "segunda_pasada_worker" in overlay_text
    assert "EXTERNAL_STAGE_RELECTURA" in base_text and "EXTERNAL_ENABLED" in base_text
    assert (ROOT / "docker-compose.segunda-pasada.yml").is_file()
    assert "procesar_segunda_pasada" in overlay_text
    assert "No correr `docker compose config`" in text


# =====================================================================================================
# 7. Quién ve qué (REQ-216): el operador y la lectura ven sin botones, el evaluador con botones
# =====================================================================================================


def test_only_the_evaluator_sees_buttons_on_the_screen(classified_case):
    """REQ-216, REQ-218: la pantalla de segunda lectura y el bloque del punto ofrecen sus botones solo al
    evaluador activo; el operador y la lectura ven lo mismo sin formularios."""
    case = classified_case
    classified(case)
    for who, expects in (("evaluador", True), ("operador", False)):
        client = Client()
        log_in(client, case.user if who == "evaluador" else case.operator)
        text = detail(client.get(tab(case)).content.decode())
        assert ("Autorizar el envío" in plain(text)) is expects, who
        assert ("<form" in text) is expects, who


# =====================================================================================================
# 8. Hallazgos de la verificación (H-LOTE-1 a 3, ya corregidos en T-433)
# =====================================================================================================


def test_h_lote_1_unchecking_a_file_beyond_the_five_hundredth_is_not_ignored():
    """REQ-216, REQ-217: lo guardado debe ser lo que el evaluador vio menos lo que quitó, sea cual sea
    el largo de la lista."""
    from django.http import QueryDict
    seen = [str(i) for i in range(1, 601)]
    post = QueryDict(mutable=True)
    post.setlist("visto", seen)
    post.setlist("sale", seen[:550])  # desmarcó los últimos cincuenta
    assert views_authorize._removed_from(post) == list(range(551, 601))


def test_a_proposal_over_a_missing_document_result_is_shown_and_can_be_accepted(classified_case):
    """REQ-215, REQ-218: un punto que el sistema dejó en «No se encontró el documento» también se
    consulta; su propuesta «Cumple» se muestra con la diferencia dicha en llano y, al aceptarla, queda
    como corrección de la Comisión."""
    case = classified_case
    requirement = case.f[1]
    base = case.ra[requirement.pk]
    assert base.outcome == am.Outcome.SIN_DOCUMENTO
    proposal = propose(case, case.a, requirement, base)
    client = Client()
    log_in(client, case.user)
    page = client.get(reverse("expedientes:s4_par", args=[case.procedure.pk, case.a.pk,
                                                          requirement.pk]))
    assert page.status_code == 200
    shown = plain(block_of(page.content.decode()))
    assert "El modelo externo propone: Cumple." in shown
    assert not CODE.search(shown) and "sin_documento" not in shown
    post_decision(client, "propuesta_aceptar", proposal)
    assert review.effective_outcome(base) == "cumple"


@pytest.mark.parametrize("name", ["propuesta_aceptar", "propuesta_rechazar"])
def test_h_lote_2_off_a_get_to_the_proposal_routes_answers_404(con_nse, monkeypatch, name):
    """REQ-221: apagada la función, las rutas no existen para ningún método (las del procedimiento ya
    responden 404 con GET; las de la propuesta, 405)."""
    monkeypatch.setattr(settings, "EXTERNAL_ENABLED", False)
    offer, req = con_nse.offers[0], con_nse.formal[0]
    stored = propose(con_nse, offer, req, con_nse.ra[req.pk])
    client = Client()
    log_in(client, con_nse.user)
    assert client.get(reverse(f"second_pass:{name}", args=[stored.pk])).status_code == 404


# =====================================================================================================
# 9. Dos envíos a la vez (con conexiones distintas)
# =====================================================================================================


def _at_the_same_time(calls):
    import threading
    from concurrent.futures import ThreadPoolExecutor

    from django.db import connection

    barrier = threading.Barrier(len(calls))

    def run(call):
        try:
            barrier.wait(timeout=10)
            return call()
        except Exception as error:  # noqa: BLE001 - se devuelve para contarlo
            return error
        finally:
            connection.close()

    with ThreadPoolExecutor(len(calls)) as pool:
        return list(pool.map(run, calls))


@pytest.mark.django_db(transaction=True)
def test_two_simultaneous_acceptances_leave_one_decision(con_nse):
    """REQ-218: dos «Aceptar» al mismo tiempo (dos conexiones) dejan una decisión de la Comisión y una
    de la segunda lectura; el otro se rechaza."""
    offer, f = con_nse.offers[0], con_nse.formal
    proposal = propose(con_nse, offer, f[0], con_nse.ra[f[0].pk])
    results = _at_the_same_time([lambda: decide.accept(con_nse.user, proposal.pk)] * 2)
    assert sum(isinstance(r, sp.Decision) for r in results) == 1, results
    assert am.Decision.objects.filter(result=con_nse.ra[f[0].pk]).count() == 1
    assert sp.Decision.objects.filter(proposal=proposal).count() == 1


@pytest.mark.django_db(transaction=True)
def test_two_simultaneous_authorizations_leave_one_authorization_and_one_job(classified_case):
    """REQ-216: dos «Autorizar el envío» al mismo tiempo guardan una sola autorización y encolan un solo
    pedido."""
    case = classified_case
    classified(case)
    huella = plan.build(case.user, case.procedure).list_sha256
    results = _at_the_same_time(
        [lambda: authorize.authorize(case.user, case.procedure, huella)] * 2)
    assert sum(isinstance(r, sp.Authorization) for r in results) == 1, results
    assert sp.Authorization.objects.count() == 1
    assert tm.Job.objects.filter(kind="second_pass").count() == 1


def _newer_result(case, offer, requirement, base):
    run = am.Run.objects.create(
        request=base.run.request, offer=offer, matrix_version=base.run.matrix_version, number=2,
        channel=am.Channel.SCREEN, documents=[], norms={}, models_used={}, parameters={},
        prompt_versions={})
    return am.Result.objects.create(run=run, offer=offer, requirement=requirement,
                                    outcome=am.Outcome.NO_DETERMINADO, doubt=am.Doubt.DUDA,
                                    exigence=am.Exigence.CONDICION, explanation="Más nueva.",
                                    facts={})


def test_h_lote_3_a_proposal_over_an_old_result_is_not_offered_for_acceptance(con_nse):
    """REQ-218: si el punto tiene un resultado más nuevo que el de la propuesta, la pantalla no ofrece
    aceptarla (el servicio igual la rechaza) y lo dice."""
    offer, f = con_nse.offers[0], con_nse.formal
    base = con_nse.ra[f[0].pk]
    propose(con_nse, offer, f[0], base)
    _newer_result(con_nse, offer, f[0], base)
    client = Client()
    log_in(client, con_nse.user)
    page = client.get(reverse("expedientes:s4_par", args=[con_nse.procedure.pk, offer.pk, f[0].pk]))
    shown = plain(block_of(page.content.decode()))
    assert TITLE in page.content.decode()
    assert "Aceptar la propuesta" not in shown and "Rechazar la propuesta" not in shown
    assert "Esta propuesta es de una evaluación anterior del punto. Ya no se puede aceptar." in shown


def test_every_state_of_the_proposal_block_reads_without_codes(con_nse):
    """REQ-218: en cada estado del bloque (cumple, no aplica, sin cita, cita descartada, difiere, sin
    respuesta, bloqueada, tope, aceptada y rechazada), lo que se lee no trae códigos, claves ni huellas."""
    offer, f = con_nse.offers[0], con_nse.formal
    variants = [
        {}, {"outcome": "no_aplica"},
        {"outcome": "no_determinado", "outcome_model": "no_cumple", "citations": None},
        {"discarded": [{"tipo": "cita", "numero": 1, "texto": "x", "motivo": "no_ubicada"},
                       {"tipo": "nota_subclausula", "referencia": "r", "motivo": "no_encontrada"}]},
        {"outcome": "no_cumple"}, {"status": "sin_respuesta"}, {"status": "bloqueada"},
        {"status": "tope"}, {}, {}]
    made = [propose(con_nse, offer, f[i], con_nse.ra[f[i].pk], **extra)
            for i, extra in enumerate(variants[:6])]
    made += [propose(con_nse, con_nse.offers[1], f[i], con_nse.rb[f[i].pk], **extra)
             for i, extra in enumerate(variants[6:], start=0)]
    client = Client()
    log_in(client, con_nse.user)
    post_decision(client, "propuesta_aceptar", made[0])
    post_decision(client, "propuesta_rechazar", made[4], note="No coincide con el pliego.")
    pairs = [(offer, f[i]) for i in range(6)] + [(con_nse.offers[1], f[i]) for i in range(4)]
    for (o, r) in pairs:
        page = client.get(reverse("expedientes:s4_par", args=[con_nse.procedure.pk, o.pk, r.pk]))
        shown = plain(block_of(page.content.decode()))
        assert shown, (o.pk, r.pk)
        assert_clean(shown, f"{o.pk}-{r.pk}")


# =====================================================================================================
# 10. Cierre del lote (T-433): el nombre de la persona y el orden del runbook
# =====================================================================================================


def test_the_origin_and_the_notices_name_the_person_by_full_name_or_by_user_name(con_nse, monkeypatch):
    """REQ-218: el origen de la propuesta («autorizada por X»), la nota de la decisión y quién aceptó
    muestran el nombre completo del usuario si lo tiene y, si no, su nombre de usuario."""
    from evaluon.accounts.models import User
    offer, req = con_nse.offers[0], con_nse.formal[0]
    proposal = propose(con_nse, offer, req, con_nse.ra[req.pk])
    client = Client()
    log_in(client, con_nse.user)
    point = reverse("expedientes:s4_par", args=[con_nse.procedure.pk, offer.pk, req.pk])
    shown = plain(block_of(client.get(point).content.decode()))
    assert f"autorizada por {con_nse.user.username}." in shown  # hoy el sistema guarda solo el usuario
    monkeypatch.setattr(User, "get_full_name", lambda self: " Ana Pérez ", raising=False)
    shown = plain(block_of(client.get(point).content.decode()))
    assert "autorizada por Ana Pérez." in shown and f"por {con_nse.user.username}." not in shown
    post_decision(client, "propuesta_aceptar", proposal)
    shown = plain(block_of(client.get(point).content.decode()))
    assert "Aceptada por Ana Pérez," in shown
    assert "autorizada por Ana Pérez)" in review.current_decision(con_nse.ra[req.pk]).note
    monkeypatch.setattr(User, "get_full_name", lambda self: "  ", raising=False)
    assert f"Aceptada por {con_nse.user.username}," in plain(
        block_of(client.get(point).content.decode()))


def test_the_runbook_starts_the_service_before_turning_the_switches_on():
    """ADR-0099: primero se levanta el servicio y después se encienden los interruptores; el runbook dice
    que, encendida la función sin el servicio, los pedidos quedan en espera."""
    text = (ROOT / "docs/runbook-segunda-pasada.md").read_text(encoding="utf-8")
    assert text.index("up -d segunda_pasada_worker") < text.index("EXTERNAL_ENABLED=true")
    assert re.search(r"2\. Levantar el servicio.*3\. Recién con el servicio en marcha", text, re.S)
    assert "queda encendida sin el servicio, los pedidos quedan en espera" in text
