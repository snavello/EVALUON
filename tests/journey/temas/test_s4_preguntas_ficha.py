"""Cada pregunta o pedido de subsanación es una ficha que separa lo que pide el pliego, lo que dice la
oferta y lo que propone el sistema (feature 024, T-372; REQ-181, REQ-182, REQ-183).

Resultados y citas guardados directo, sin el modelo; todo el material es inventado (P4)."""

import re

import pytest
from django.urls import reverse

from evaluon.assessment import models as am
from tests.assessment.test_matrix import evaluated, three  # noqa: F401  (fixtures)
from tests.assessment.test_result_fundamento import (  # noqa: F401  (`portal` es fixture)
    PAGE_URL,
    SHOWN,
    portal,
)
from tests.assessment.test_technical_report import offers  # noqa: F401  (fixture)
from tests.journey.conftest import make_run
from tests.journey.temas.test_s4_fundamento_pantallas import cite_offer, cite_portal, vision_reading
from tests.journey.temas.test_s4_preguntas import (  # noqa: F401  (fixtures y ayudas)
    asked,
    block,
    log_in,
    missing,
    requirement,
    result_of,
)

pytestmark = pytest.mark.django_db

CONCLUSION = "Conclusión del sistema: no se pudo comprobar la vigencia."
OFFER_TEXT = "Texto de la oferta: «Póliza inventada» (documento inventado, página 2)."
HEAD = "Requisito 7: «Mantener la garantía inventada»."
FOUR_LINES = "\n".join([HEAD, CONCLUSION, OFFER_TEXT,
                         "¿La garantía está vigente? Falta la fecha de la póliza."])
EXPLANATION = ("Explicación completa e inventada del resultado de origen: la póliza no dice hasta "
               "cuándo rige y el sistema no puede afirmarlo ni negarlo con lo leído.")


def ficha(html, anchor):
    """La ficha con ese ancla (`preg-N` o `sub-N`)."""
    found = re.search(rf'<article class="dec"[^>]*id="{anchor}".*?</article>', html, re.S)
    assert found, f"no hay ficha {anchor}"
    return found.group(0)


def plain(fragment):
    return " ".join(re.sub(r"<[^>]+>", " ", fragment).split())


def new_question(evaluated, procedure, user, *, outcome=am.Outcome.NO_DETERMINADO,
                 doubt=am.Doubt.SIN_DATO, text=FOUR_LINES, cites=(), documents=()):
    """Una pregunta de la oferta C sobre la declaración jurada, con un resultado nuevo (las filas se
    guardan una sola vez: no se modifican) y las citas dadas: `("oferta", lectura, página)` o
    `("portal", ítem, texto)`."""
    declaration = requirement(procedure, "declaración jurada")
    offer = evaluated[2]
    version = procedure.matrix_versions.get(number=1)
    request = am.Request.objects.create(
        procedure=procedure, matrix_version=version, offers=[offer.pk], requirements=None,
        cause=am.Cause.MATRIZ, requested_by=user)
    run = make_run(request, offer, version)
    if documents:  # la corrida guarda los documentos que analizó (`Run.documents`)
        run = am.Run.objects.create(
            request=request, offer=offer, matrix_version=version, number=run.number + 1,
            channel=am.Channel.SCREEN, documents=list(documents), norms={}, models_used={},
            parameters={}, prompt_versions={})
    result = am.Result.objects.create(
        run=run, offer=offer, requirement=declaration,
        outcome=outcome, doubt=doubt, exigence=am.Exigence.CONDICION, explanation=EXPLANATION)
    for order, cite in enumerate(cites, start=1):
        if cite[0] == "oferta":
            cite_offer(result, order, cite[1], cite[2])
        else:
            cite_portal(result, order, cite[1], text=cite[2])
    return am.Question.objects.create(procedure=procedure, requirement=declaration, offer=offer,
                                      result=result, text=text)


@pytest.fixture
def full(asked, portal, evaluated, procedure, evaluator_user, client):  # noqa: F811
    """La pregunta abierta con el texto de cuatro renglones, una cita legible, una por visión, cinco
    datos del Portal de una misma fuente y el resultado de origen «no determinado: falta un dato»;
    y la respondida de `asked` (texto de un solo renglón)."""
    _, done, _ = asked
    document = evaluated[2].documents.first()
    cites = [("oferta", document.readings.get(), 1), ("oferta", vision_reading(document), 2)]
    cites += [("portal", portal, f"Garantía inventada número {n}") for n in range(12, 17)]
    open_ = new_question(evaluated, procedure, evaluator_user, cites=cites)
    log_in(client, evaluator_user)
    return open_, done


# --- REQ-181: tres cajas con su rótulo ------------------------------------------------------------


def test_each_ficha_has_the_three_labels_once(client, full, procedure):
    """REQ-181: cada ficha lleva «El pliego pide», «La oferta dice» y «El sistema propone» una sola
    vez, cada rótulo con su ícono en línea oculto a los lectores de pantalla."""
    open_, done = full
    html = block(client, procedure)
    for question in (open_, done):
        mine = ficha(html, f"preg-{question.pk}")
        for cls, text in (("m-pliego", "El pliego pide"), ("m-oferta", "La oferta dice"),
                          ("m-sistema", "El sistema propone")):
            assert mine.count(f'class="marca {cls}"') == 1, cls
            assert len(re.findall(rf">{text}</span>", mine)) == 1, text
        assert mine.count('<svg viewBox="0 0 16 16" aria-hidden="true"') == 3
    # La leyenda del comienzo del bloque nombra las tres marcas fuera de las fichas.
    legend = html[:html.index("<article")]
    assert legend.count('class="marca m-') == 3


def test_the_header_has_the_kind_the_where_and_the_state_with_its_icon(client, full, procedure):
    """REQ-181: el encabezado dice el tipo, «Oferta N · oferente / Requisito N» y el estado con su
    ícono."""
    open_, _ = full
    head = re.search(r'<header class="dec-cab">.*?</header>',
                     ficha(block(client, procedure), f"preg-{open_.pk}"), re.S).group(0)
    assert "Pregunta" in head and f"Oferta {open_.offer.number}" in head
    assert open_.offer.bidder in head and f"Requisito {open_.requirement.number}" in head
    assert 'class="est nodet"' in head and "Abierta" in head


def test_the_question_is_the_title_without_the_unions_of_the_stored_text(client, full, procedure):
    """REQ-181: el título es el último renglón del texto guardado hasta el primer «?»; el resto va
    como nota; la conclusión, el texto de la oferta y el encabezado de unión no se repiten."""
    open_, _ = full
    html = block(client, procedure)
    mine = ficha(html, f"preg-{open_.pk}")
    assert re.search(r"<h4[^>]*>¿La garantía está vigente\?</h4>", mine)
    assert "Se le pregunta a la Comisión" in mine
    assert "Falta la fecha de la póliza." in re.search(r'<p class="dec-nota">(.*?)</p>', mine).group(1)
    for union in ("Conclusión del sistema:", "Texto de la oferta:", HEAD):
        assert union not in html
    assert am.Question.objects.get(pk=open_.pk).text == FOUR_LINES  # lo guardado no cambia


def test_a_text_without_the_four_line_format_is_the_whole_title(client, full, procedure):
    """REQ-181: sin saltos de renglón, el texto entero es el título y no hay nota."""
    _, done = full
    mine = ficha(block(client, procedure), f"preg-{done.pk}")
    assert re.search(r"<h4[^>]*>¿La firma es del apoderado\?</h4>", mine)
    assert 'class="dec-nota"' not in mine


def test_a_remedy_is_titled_with_what_is_missing_and_the_decision_asked(
        client, evaluated, procedure, evaluator_user):
    """REQ-181: la subsanación va bajo «Decide la Comisión», con qué falta y la decisión que se
    pide; las cerradas conservan su asunto."""
    result = missing(evaluated, procedure)
    log_in(client, evaluator_user)
    html = block(client, procedure)
    mine = ficha(html, f"sub-{result.pk}")
    assert "Decide la Comisión" in mine and "Subsanación" in mine
    assert re.search(r"<h4[^>]*>Falta el documento: ¿se le pide al oferente que subsane\?</h4>",
                     mine)
    assert "Se le pregunta a la Comisión" not in mine


# --- REQ-182: el pliego y la oferta, sin perder nada ---------------------------------------------


def test_the_pliego_box_has_the_whole_point_and_the_offer_box_its_citations(
        client, full, procedure):
    """REQ-182: el punto completo del pliego en su caja; las citas de la oferta con documento,
    página, enlace al original y la marca de visión, en la suya."""
    open_, _ = full
    mine = ficha(block(client, procedure), f"preg-{open_.pk}")
    pliego = re.search(r'<section class="fte fte-pliego".*?</section>', mine, re.S).group(0)
    oferta = re.search(r'<section class="fte fte-oferta".*?</section>', mine, re.S).group(0)
    assert 'class="punto-pliego"' in pliego and "<mark>" in pliego
    document = open_.offer.documents.first()
    assert f"{document.title} · página 1" in plain(oferta)
    assert f'href="{reverse("offers:document_original", args=[document.pk])}#page=2"' in oferta
    assert oferta.count("leída por visión") == 1
    assert "No hay un texto de la oferta" not in oferta


def test_the_portal_data_are_grouped_by_source_with_three_in_view_and_the_rest_folded(
        client, full, procedure):
    """REQ-182, P3: los datos del Portal se agrupan por fuente: «Dato del Portal de Compras», tres a
    la vista, el resto plegado con «Ver los N datos», y la fuente con enlace y fecha una vez."""
    open_, _ = full
    oferta = re.search(r'<section class="fte fte-oferta".*?</section>',
                       ficha(block(client, procedure), f"preg-{open_.pk}"), re.S).group(0)
    assert oferta.count("Dato del Portal de Compras") == 1
    group = re.search(r'<div class="fte-portal">.*?</div>', oferta, re.S).group(0)
    folded = re.search(r'<details class="fte-mas"><summary>(.*?)</summary>(.*?)</details>', group,
                       re.S)
    assert folded and folded.group(1) == "Ver los 5 datos"
    assert group.index("número 12") < group.index("<details") and "número 14" in group[:folded.start()]
    assert "número 15" in folded.group(2) and "número 16" in folded.group(2)
    assert oferta.count(f'<a href="{PAGE_URL}">página del Portal</a>') == 1
    assert oferta.count(f"página consultada el {SHOWN}") == 1


def test_without_a_citation_it_says_so_and_folds_the_documents_read(
        client, evaluated, procedure, evaluator_user):
    """REQ-182: sin cita de la oferta dice que no hay texto que responda al requisito, y la lista de
    documentos leídos va plegada con su cantidad."""
    documents = [{"document": 900 + n, "title": f"Documento inventado {n}", "pages": 3}
                 for n in range(1, 4)]
    question = new_question(evaluated, procedure, evaluator_user, documents=documents)
    log_in(client, evaluator_user)
    oferta = re.search(r'<section class="fte fte-oferta".*?</section>',
                       ficha(block(client, procedure), f"preg-{question.pk}"), re.S).group(0)
    assert "No hay un texto de la oferta que responda a este requisito." in oferta
    folded = re.search(r'<details class="fte-mas"><summary>(.*?)</summary>(.*?)</details>', oferta,
                       re.S)
    assert folded and "3 documentos" in folded.group(1)
    for n in range(1, 4):
        assert f"<li>«Documento inventado {n}» (3 páginas)</li>" in folded.group(2)
    assert "<blockquote" not in oferta


# --- REQ-183: el sistema propone ----------------------------------------------------------------


def test_the_system_box_has_the_notice_the_motive_by_name_and_the_whole_explanation(
        client, full, procedure):
    """REQ-183: el aviso, el resultado con su ícono, el motivo con su nombre (no el código) y la
    explicación completa del resultado de origen; la caja se tiñe según el resultado."""
    open_, _ = full
    mine = ficha(block(client, procedure), f"preg-{open_.pk}")
    sistema = re.search(r'<section class="fte fte-sistema[^"]*".*?</section>', mine, re.S).group(0)
    assert "No es texto del pliego ni de la oferta. Decide la Comisión." in sistema
    assert "No determinado" in sistema and 'class="est nodet"' in sistema
    assert "Falta un dato" in sistema and "sin_dato" not in sistema
    assert EXPLANATION in sistema
    assert 'class="fte fte-sistema r-nodet"' in sistema


def test_the_box_takes_the_tint_of_the_result(client, evaluated, procedure, evaluator_user):
    """REQ-183: «cumple» tiñe con `r-cumple` y «no cumple» con `r-nocumple`; el color no es lo único
    que lo dice: el nombre y el ícono van igual."""
    log_in(client, evaluator_user)
    for outcome, cls, name in ((am.Outcome.CUMPLE, "r-cumple", "Cumple"),
                               (am.Outcome.NO_CUMPLE, "r-nocumple", "No cumple")):
        question = new_question(evaluated, procedure, evaluator_user, outcome=outcome, doubt="")
        sistema = re.search(r'<section class="fte fte-sistema[^"]*".*?</section>',
                            ficha(block(client, procedure), f"preg-{question.pk}"), re.S).group(0)
        assert f"fte-sistema {cls}" in sistema and f"<b>{name}</b>" in sistema


# --- Nada se pierde -----------------------------------------------------------------------------


def test_nothing_is_lost_the_registered_answer_the_actions_and_the_anchors(
        client, full, procedure, evaluator_user):
    """REQ-181, REQ-182: la respuesta registrada, todas las acciones con sus formularios y las
    anclas siguen estando en la ficha."""
    open_, done = full
    html = block(client, procedure)
    assert html.startswith('id="s4-preguntas"')
    assert f'id="preg-{open_.pk}"' in html and f'id="preg-{done.pk}"' in html
    mine = ficha(html, f"preg-{done.pk}")
    assert "Sí, figura en el poder." in mine and evaluator_user.username in mine
    assert "Responder de nuevo" in mine and 'name="scope"' in mine
    answer = reverse("expedientes:s4_responder", args=[procedure.pk, open_.pk])
    assert f'action="{answer}"' in ficha(html, f"preg-{open_.pk}")
    assert "<table" not in html


def test_the_operator_sees_the_ficha_without_forms_and_with_the_note(
        client, full, procedure, operator_user):
    """REQ-181: el operador ve la ficha sin formularios y con «Lo decide un evaluador.» en la
    pregunta abierta."""
    client.logout()
    log_in(client, operator_user)
    html = block(client, procedure)
    assert "<form" not in html and "Lo decide un evaluador" in html
    assert html.count('class="marca m-pliego"') >= 2
