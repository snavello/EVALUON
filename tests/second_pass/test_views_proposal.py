"""La propuesta externa en el punto: el bloque «Segunda lectura con un modelo externo (propuesta)» y
sus dos acciones (REQ-218, REQ-221; T-432).

Cada estado de la maqueta aprobada (`entregables/2026-12-08/maqueta-segunda-lectura.html`, estados 11 a
15) con sus oraciones literales, en las pantallas donde se muestra el punto: el panel del Cuadro de
cumplimiento, la página del punto y la ficha de «Por hacer». Solo el evaluador ve los botones y las
vistas comprueban el rol del lado del servidor; apagada la función, el bloque no se dibuja y las rutas
responden 404. Datos inventados (P4)."""

import re
from html import unescape

import pytest
from django.conf import settings
from django.urls import reverse

from evaluon.assessment import models as am
from evaluon.assessment.services import review
from evaluon.audit.models import AuditEvent, EventType
from evaluon.second_pass import models as sp
from tests.accounts.test_session import TEST_PASSWORD
from tests.journey.test_pantallas_028a import con_nse  # noqa: F401  (fixture)
from tests.second_pass.proposals_case import CITE_TEXT, RATIONALE, propose
from tests.second_pass.test_authorize import on  # noqa: F401  (fixture)

pytestmark = pytest.mark.django_db

TITLE = "Segunda lectura con un modelo externo (propuesta)"
STAYS = "Esto es una propuesta: decide la Comisión. El resultado de arriba sigue vigente hasta que la Comisión decida."
ACCEPT, REJECT = "Aceptar la propuesta", "Rechazar la propuesta"


def log_in(client, user):
    assert client.login(username=user.username, password=TEST_PASSWORD)


def text_of(html):
    html = re.sub(r"<(script|style)\b.*?</\1>", " ", html, flags=re.S | re.I)
    return " ".join(unescape(re.sub(r"<[^>]+>", " ", html)).split())


def block_of(html):
    """El HTML del bloque (de su `<section>` a su cierre), o `""`."""
    start = html.find(f'aria-label="{TITLE}"')
    if start < 0:
        return ""
    return html[html.rfind("<section", 0, start):html.index("</section>", start)]


def screens(case, offer, requirement):
    """Las direcciones donde se muestra el punto: el panel del Cuadro, la página del punto y la lista
    «Por hacer» de la pestaña de evaluación."""
    pk = case.procedure.pk
    return {
        "cuadro": reverse("expedientes:cuadro", args=[pk]) + f"?celda={offer.pk}-{requirement.pk}",
        "punto": reverse("expedientes:s4_par", args=[pk, offer.pk, requirement.pk]),
        "por_hacer": reverse("expedientes:evaluacion", args=[pk]),
    }


def get_block(client, url):
    response = client.get(url)
    assert response.status_code == 200
    return block_of(response.content.decode())


def point(con_nse, index=0):
    return con_nse.offers[0], con_nse.formal[index], con_nse.ra[con_nse.formal[index].pk]


def test_a_cumple_proposal_with_a_quote_reads_like_the_mockup_in_every_screen_of_the_point(
        client, con_nse, on):
    """REQ-218 (maqueta, estado 11): origen, resultado propuesto, por qué, dónde lo dice con archivo y
    página, la frase fija y los dos botones, debajo de la «Opinión del sistema», en el Cuadro, la página
    del punto y la ficha de «Por hacer»."""
    offer, req, base = point(con_nse)
    proposal = propose(con_nse, offer, req, base)
    log_in(client, con_nse.user)
    for name, url in screens(con_nse, offer, req).items():
        html = client.get(url).content.decode()
        block = block_of(html)
        assert block, name
        shown = text_of(block)
        assert re.search(r"Claude Opus 5\.5, el \d{1,2}/\d{1,2}, autorizada por "
                         + con_nse.user.username + r"\.", shown), name
        assert "El modelo externo propone: Cumple." in shown, name
        assert f"Por qué {RATIONALE}" in shown, name
        assert f"Dónde lo dice «{CITE_TEXT}» ({offer.documents.first().file_name}, página 12)" in shown
        assert STAYS in shown, name
        assert ACCEPT in shown and REJECT in shown and "Motivo del rechazo" in shown, name
        assert ("Si la acepta, queda como decisión de la Comisión, con el fundamento y la cita en la "
                "nota.") in shown
        assert reverse("second_pass:propuesta_aceptar", args=[proposal.pk]) in block, name
        # Debajo de la opinión del sistema, que no cambia.
        assert html.index('aria-label="Opinión del sistema"') < html.index(f'aria-label="{TITLE}"')
        assert "Esta propuesta no se puede aceptar" not in shown
    assert 'href="/static/journey/segunda_lectura_propuesta.css"' in html or \
        "segunda_lectura_propuesta.css" in html


def test_showing_the_block_does_not_change_the_current_result_of_the_point(client, con_nse, on):
    """REQ-218: el resultado vigente del punto es el mismo antes y después de mostrar el bloque."""
    offer, req, base = point(con_nse)
    log_in(client, con_nse.user)
    url = screens(con_nse, offer, req)["punto"]
    before = client.get(url).content.decode()
    propose(con_nse, offer, req, base)
    after = client.get(url).content.decode()
    assert block_of(after) and not block_of(before)
    assert review.effective_outcome(base) == am.Outcome.NO_DETERMINADO
    assert not am.Decision.objects.filter(result=base).exists()
    assert am.Result.objects.filter(offer=offer, requirement=req).count() == 1
    opinion_before = before[before.index('aria-label="Opinión del sistema"'):]
    opinion_before = opinion_before[:opinion_before.index("</section>")]
    opinion_after = after[after.index('aria-label="Opinión del sistema"'):]
    assert opinion_after.startswith(opinion_before)


def test_a_not_applicable_proposal_shows_its_ground_and_quote_without_accept(client, con_nse, on):
    """REQ-218 (maqueta, estado 12; decisión del responsable, 2026-12-08): «No aplica» con su
    fundamento y su cita, sin botón de aceptar ni de rechazar y con la oración de la maqueta."""
    offer, req, base = point(con_nse)
    propose(con_nse, offer, req, base, outcome="no_aplica")
    log_in(client, con_nse.user)
    for name, url in screens(con_nse, offer, req).items():
        shown = text_of(get_block(client, url))
        assert "El modelo externo propone: No aplica." in shown, name
        assert ("Esta propuesta no se puede aceptar desde acá. La Comisión resuelve el punto con las "
                "opciones de siempre.") in shown, name
        assert RATIONALE in shown and CITE_TEXT in shown, name
        assert ACCEPT not in shown and REJECT not in shown, name
        assert "Esto es una propuesta: decide la Comisión." in shown, name


def test_a_cumple_without_a_checkable_quote_shows_as_probably_cumple_with_the_sentence(
        client, con_nse, on):
    """REQ-218, REQ-224 (ADR-0084, punto 1; decisión del 2026-12-08): el modelo dijo «Cumple» sin cita
    que se pueda comprobar: se muestra «probablemente cumple» y que verifique el archivo, sin
    botones."""
    offer, req, base = point(con_nse)
    propose(con_nse, offer, req, base, outcome="no_determinado", outcome_model="cumple",
            citations=None, rationale="Según el modelo, las constancias están en el plan de trabajo.")
    log_in(client, con_nse.user)
    for name, url in screens(con_nse, offer, req).items():
        shown = text_of(get_block(client, url))
        assert "El modelo externo propone: probablemente cumple." in shown, name
        assert "No dio una cita que se pueda comprobar; verifíquelo en el archivo." in shown, name
        assert "Queda como No determinado" not in shown, name
        assert "No hay una cita que se pueda comprobar." in shown, name
        assert ACCEPT not in shown and REJECT not in shown, name
        assert "no se puede aceptar desde acá" not in shown, name


def test_a_no_cumple_without_a_checkable_quote_shows_as_probably_no_cumple(client, con_nse, on):
    """REQ-224: lo mismo con «No cumple»: «probablemente no cumple», sin botones."""
    offer, req, base = point(con_nse)
    propose(con_nse, offer, req, base, outcome="no_determinado", outcome_model="no_cumple",
            citations=None, rationale="Según el modelo, la oferta no trae el anexo.")
    log_in(client, con_nse.user)
    for name, url in screens(con_nse, offer, req).items():
        shown = text_of(get_block(client, url))
        assert "El modelo externo propone: probablemente no cumple." in shown, name
        assert "No dio una cita que se pueda comprobar; verifíquelo en el archivo." in shown, name
        assert ACCEPT not in shown and REJECT not in shown, name


def test_discarded_quotes_are_counted_by_type_and_notes_are_said_apart(client, con_nse, on):
    """REQ-218 (maqueta, estado 13/14): «Se descartó una cita…» cuenta solo las entradas de `tipo`
    cita; las notas de remisiones del pliego van aparte, con una oración llana."""
    offer, req, base = point(con_nse)
    one = [{"tipo": "cita", "numero": 3, "texto": "inventada", "motivo": "no_esta_en_el_texto"},
           {"tipo": "nota_subclausula", "referencia": "punto 4", "motivo": "no_encontrada"},
           {"tipo": "tope", "motivo": "tope"}]
    proposal = propose(con_nse, offer, req, base, discarded=one)
    log_in(client, con_nse.user)
    url = screens(con_nse, offer, req)["cuadro"]
    shown = text_of(get_block(client, url))
    assert "Se descartó una cita porque no es texto de los archivos enviados." in shown
    assert ("No se pudo traer completo el texto de una remisión del pliego: el modelo externo leyó el "
            "punto con lo que había.") in shown
    assert CITE_TEXT in shown and ACCEPT in shown
    two = propose(con_nse, offer, req, base, discarded=[one[0], {**one[0], "numero": 4},
                                                         one[1], {**one[1], "referencia": "otro"}])
    shown = text_of(get_block(client, url))
    assert two.pk > proposal.pk
    assert "Se descartaron 2 citas porque no son texto de los archivos enviados." in shown
    assert "No se pudo traer completo el texto de 2 remisiones del pliego" in shown
    shown_none = propose(con_nse, offer, req, base, discarded=[one[1], one[2]])
    shown = text_of(get_block(client, url))
    assert shown_none.pk > two.pk and "Se descart" not in shown


def test_a_proposal_that_differs_from_the_local_reading_says_so(client, con_nse, on):
    """REQ-218 (maqueta, estado 14): «No cumple» donde el sistema no pudo decidir se marca con
    «Difiere de la lectura del sistema…»; «Cumple» sobre un punto sin determinar no (es lo esperado)."""
    offer, req, base = point(con_nse)
    propose(con_nse, offer, req, base, outcome="no_cumple")
    log_in(client, con_nse.user)
    url = screens(con_nse, offer, req)["cuadro"]
    shown = text_of(get_block(client, url))
    assert "El modelo externo propone: No cumple." in shown
    assert "Difiere de la lectura del sistema, que no pudo decidir este punto. Léala y decida." in shown
    assert ACCEPT in shown
    propose(con_nse, offer, req, base, outcome="cumple")
    assert "Difiere" not in text_of(get_block(client, url))
    # Contra un resultado que el sistema sí dio.
    offer, req5, no_cumple = point(con_nse, 5)
    propose(con_nse, offer, req5, no_cumple, outcome="cumple")
    shown = text_of(get_block(client, screens(con_nse, offer, req5)["punto"]))
    assert "Difiere de la lectura del sistema, que dice «No cumple». Léala y decida." in shown


@pytest.mark.parametrize("status,sentence", [
    ("sin_respuesta", "No hubo respuesta del modelo externo para este punto. El punto quedó como estaba."),
    ("bloqueada", "Este punto no se envió al modelo externo: el pedido no cumplía las condiciones para salir. El punto quedó como estaba."),
    ("tope", "Este punto no se envió al modelo externo porque el gasto habría pasado el tope de este procedimiento. El punto quedó como estaba.")])
def test_a_proposal_that_did_not_arrive_says_what_happened_in_one_plain_sentence(
        client, con_nse, on, status, sentence):
    """REQ-218: sin respuesta, bloqueada o detenida por el tope: una oración llana, sin datos técnicos
    ni botones."""
    offer, req, base = point(con_nse)
    propose(con_nse, offer, req, base, status=status)
    log_in(client, con_nse.user)
    for name, url in screens(con_nse, offer, req).items():
        shown = text_of(get_block(client, url))
        assert sentence in shown, name
        assert ACCEPT not in shown and "El modelo externo propone" not in shown, name
        assert "Esto es una propuesta" not in shown, name


def test_with_more_than_one_proposal_the_last_is_shown_and_the_earlier_ones_are_counted(
        client, con_nse, on):
    """REQ-218: se muestra la última propuesta del punto y se dice cuántas hubo antes."""
    offer, req, base = point(con_nse)
    propose(con_nse, offer, req, base, rationale="Primera lectura inventada.")
    log_in(client, con_nse.user)
    url = screens(con_nse, offer, req)["punto"]
    assert "Antes hubo" not in text_of(get_block(client, url))
    propose(con_nse, offer, req, base, rationale="Segunda lectura inventada.")
    shown = text_of(get_block(client, url))
    assert "Segunda lectura inventada." in shown and "Primera lectura inventada." not in shown
    assert "Antes hubo otra propuesta para este punto; esta es la última." in shown
    propose(con_nse, offer, req, base, rationale="Tercera lectura inventada.")
    shown = text_of(get_block(client, url))
    assert "Antes hubo 2 propuestas para este punto; esta es la última." in shown


def test_accepting_from_each_screen_records_the_decision_and_shows_it_accepted(
        client, con_nse, on):
    """REQ-218 (maqueta, estado 15): aceptar deja la decisión de la Comisión con la nota, vuelve a la
    pantalla de donde se hizo con su aviso y el bloque pasa a «Aceptada por…», sin botones."""
    offer, req, base = point(con_nse)
    proposal = propose(con_nse, offer, req, base)
    log_in(client, con_nse.user)
    action = reverse("second_pass:propuesta_aceptar", args=[proposal.pk])
    response = client.post(action, {"desde": "cuadro", "filtro": "todos"})
    assert response.status_code == 302
    assert f"celda={offer.pk}-{req.pk}" in response["Location"] and "aviso=" in response["Location"]
    correction = review.current_decision(base)
    assert correction.action == am.Action.CORREGIR and correction.outcome_after == "cumple"
    assert "Propuesta externa 1" in correction.note and CITE_TEXT in correction.note
    # La lista «Por hacer» ya no trae el punto: lo decidió la Comisión.
    urls = screens(con_nse, offer, req)
    assert not block_of(client.get(urls["por_hacer"]).content.decode())
    for name in ("cuadro", "punto"):
        shown = text_of(get_block(client, urls[name]))
        assert re.search(r"Aceptada por " + con_nse.user.username + r", el \d{1,2}/\d{1,2}\. Quedó "
                         r"como decisión de la Comisión: Cumple\. El fundamento y la cita están en la "
                         r"nota de la decisión\.", shown), name
        assert ACCEPT not in shown and REJECT not in shown, name
    # Una segunda vez no se acepta: el aviso lo dice y no hay otra decisión.
    again = client.post(action, {"desde": "par"})
    assert again.status_code == 302
    assert am.Decision.objects.filter(result=base).count() == 1
    assert sp.Decision.objects.count() == 1


def test_accepting_from_the_list_and_the_point_page_goes_back_where_it_was(client, con_nse, on):
    """REQ-218: el regreso es el de las acciones de siempre: la lista «Por hacer» (a su aviso) o la
    página del punto."""
    offer, req, base = point(con_nse)
    other_offer, other_req, other_base = point(con_nse, 1)
    first = propose(con_nse, offer, req, base)
    second = propose(con_nse, other_offer, other_req, other_base)
    log_in(client, con_nse.user)
    back = client.post(reverse("second_pass:propuesta_aceptar", args=[first.pk]),
                       {"desde": "por-hacer"})["Location"]
    assert back.startswith(reverse("expedientes:evaluacion", args=[con_nse.procedure.pk]) + "?aviso=")
    assert back.endswith("#por-hacer-aviso")
    back = client.post(reverse("second_pass:propuesta_rechazar", args=[second.pk]),
                       {"desde": "par", "note": "No sirve."})["Location"]
    assert back.startswith(reverse("expedientes:s4_par", args=[
        con_nse.procedure.pk, other_offer.pk, other_req.pk]))


def test_rejecting_asks_for_the_reason_and_leaves_the_result_as_it_was(client, con_nse, on):
    """REQ-218: «Rechazar la propuesta» sin motivo no guarda nada; con motivo, deja el rechazo
    registrado, el bloque lo dice y el resultado del punto no cambia."""
    offer, req, base = point(con_nse)
    proposal = propose(con_nse, offer, req, base)
    log_in(client, con_nse.user)
    action = reverse("second_pass:propuesta_rechazar", args=[proposal.pk])
    client.post(action, {"desde": "par", "note": "  "})
    assert not sp.Decision.objects.exists()
    client.post(action, {"desde": "par", "note": "No coincide con el pliego."})
    saved = sp.Decision.objects.get()
    assert saved.action == "rechazar" and saved.note == "No coincide con el pliego."
    assert not am.Decision.objects.filter(result=base).exists()
    assert review.effective_outcome(base) == am.Outcome.NO_DETERMINADO
    shown = text_of(get_block(client, screens(con_nse, offer, req)["punto"]))
    assert re.search(r"Rechazada por \w+, el \d{1,2}/\d{1,2}\. El resultado del punto no cambió\. "
                     r"Motivo: No coincide con el pliego\.", shown)
    assert ACCEPT not in shown and REJECT not in shown


def test_the_operator_sees_the_block_without_buttons_and_cannot_post(client, con_nse, operator_user,
                                                                      on):
    """REQ-218: el operador ve el bloque sin botones; su POST se rechaza (403) del lado del servidor y
    queda el hecho `rejected`; no cambia nada."""
    offer, req, base = point(con_nse)
    proposal = propose(con_nse, offer, req, base)
    log_in(client, operator_user)
    for name, url in screens(con_nse, offer, req).items():
        response = client.get(url)
        assert response.status_code == 200, name
        shown = text_of(block_of(response.content.decode()))
        assert "El modelo externo propone: Cumple." in shown, name
        assert ACCEPT not in shown and REJECT not in shown and "Motivo del rechazo" not in shown, name
    before = AuditEvent.objects.filter(event_type=EventType.REJECTED).count()
    for name in ("propuesta_aceptar", "propuesta_rechazar"):
        response = client.post(reverse(f"second_pass:{name}", args=[proposal.pk]),
                               {"note": "Motivo.", "desde": "par"})
        assert response.status_code == 403
    assert AuditEvent.objects.filter(event_type=EventType.REJECTED).count() == before + 2
    assert not sp.Decision.objects.exists() and not am.Decision.objects.filter(result=base).exists()


def test_a_user_without_a_commission_role_cannot_post_either(client, con_nse, no_commission_user,
                                                              on):
    """REQ-218: quien no tiene rol de la Comisión (el rol de lectura) tampoco acepta ni rechaza."""
    offer, req, base = point(con_nse)
    proposal = propose(con_nse, offer, req, base)
    log_in(client, no_commission_user)
    for name in ("propuesta_aceptar", "propuesta_rechazar"):
        response = client.post(reverse(f"second_pass:{name}", args=[proposal.pk]), {"note": "x"})
        assert response.status_code == 403
    assert not sp.Decision.objects.exists()


def test_the_routes_accept_only_post_and_a_missing_proposal_is_404(client, con_nse, on):
    """REQ-218: las rutas solo aceptan POST; una propuesta que no existe responde 404."""
    offer, req, base = point(con_nse)
    proposal = propose(con_nse, offer, req, base)
    log_in(client, con_nse.user)
    assert client.get(reverse("second_pass:propuesta_aceptar", args=[proposal.pk])).status_code == 405
    assert client.post(reverse("second_pass:propuesta_aceptar", args=[proposal.pk + 999])
                       ).status_code == 404


def _normalized(html):
    return re.sub(r'name="csrfmiddlewaretoken" value="[^"]*"', "", html)


def test_with_the_function_off_the_block_is_not_drawn_and_the_routes_answer_404(
        client, con_nse, monkeypatch):
    """REQ-221: apagada la función, el bloque no se dibuja aunque haya propuestas guardadas, la
    pantalla del punto es idéntica a la de antes de la propuesta y las rutas responden 404."""
    monkeypatch.setattr(settings, "EXTERNAL_ENABLED", False)
    offer, req, base = point(con_nse)
    log_in(client, con_nse.user)
    urls = screens(con_nse, offer, req)
    for url in urls.values():
        client.get(url)  # el aviso de pedidos terminados se muestra una sola vez
    before = {name: _normalized(client.get(url).content.decode()) for name, url in urls.items()}
    proposal = propose(con_nse, offer, req, base)
    for name, url in urls.items():
        html = client.get(url).content.decode()
        assert TITLE not in html and "segunda_lectura_propuesta" not in html, name
        assert _normalized(html) == before[name], name
    for name in ("propuesta_aceptar", "propuesta_rechazar"):
        assert client.post(reverse(f"second_pass:{name}", args=[proposal.pk]),
                           {"note": "x"}).status_code == 404
    assert not sp.Decision.objects.exists()
    # La etapa en «local» con el interruptor general encendido: lo mismo.
    monkeypatch.setattr(settings, "EXTERNAL_ENABLED", True)
    monkeypatch.setitem(settings.EXTERNAL_STAGES, "relectura", "local")
    assert TITLE not in client.get(urls["punto"]).content.decode()
    assert client.post(reverse("second_pass:propuesta_aceptar", args=[proposal.pk])).status_code == 404


def test_the_block_shows_no_internal_codes_or_field_names(client, con_nse, on):
    """REQ-218: nada de códigos internos ni nombres de campos en pantalla, ni la palabra «descarte»
    para ofertas."""
    offer, req, base = point(con_nse)
    propose(con_nse, offer, req, base, outcome="no_determinado", outcome_model="no_cumple",
            citations=None, discarded=[{"tipo": "cita", "numero": 1, "texto": "x", "motivo": "m"},
                                       {"tipo": "nota_subclausula", "referencia": "r",
                                        "motivo": "no_encontrada"}])
    log_in(client, con_nse.user)
    shown = text_of(get_block(client, screens(con_nse, offer, req)["punto"]))
    assert "El modelo externo propone: probablemente no cumple." in shown
    for forbidden in ("T-4", "REQ-", "ADR-", "no_determinado", "no_cumple", "outcome", "no_encontrada",
                      "nota_subclausula", "claude-", "descarte", "Descarte", "None"):
        assert forbidden not in shown, forbidden
    assert re.search(r"(?<![A-Za-z])(T|REQ|ADR|D|H)-\d+", shown) is None
