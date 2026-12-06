"""Las tres marcas (el pliego pide, la oferta dice, el sistema propone) en el detalle de la propuesta
y en el fundamento de los descartes (feature 024, REQ-184). Desde la feature 026 (T-380, REQ-195) lo
del sistema es «Opinión del sistema» (`<section class="op …">`), va primero y trae su porqué y su
evidencia; las cajas del pliego y de la oferta quedan con el texto puro. Los resultados se guardan
directo, sin el modelo; todo el material es inventado (P4)."""

import re

import pytest

from evaluon.assessment import models as am
from tests.assessment.test_matrix import add_run, evaluated, requirement  # noqa: F401 - fixtures
from tests.assessment.test_matrix import three  # noqa: F401 - fixture
from tests.assessment.test_result_fundamento import portal  # noqa: F401 - fixture
from tests.journey.temas.test_s4_condiciones import CONDITIONS, save_result
from tests.journey.temas.test_s4_fundamento_pantallas import cite_portal, section
from tests.journey.temas.test_s4_propuesta import decide_url, log_in, page
from tests.offers.conftest import make_offer

pytestmark = pytest.mark.django_db

OLD_PREFIX = "Explicación del sistema (no es texto"
LABELS = ("El pliego pide", "La oferta dice", "Opinión del sistema")


def box(html, kind):
    """El HTML de cada caja `.fte-<kind>` de `html`, sin las cajas vecinas; `sistema` es la opinión
    del sistema (feature 026)."""
    if kind == "sistema":
        parts = re.split(r'(?=<section class="op )', html)
        return [p.split("</section>")[0] for p in parts if p.startswith('<section class="op ')]
    parts = re.split(r'(?=<section class="fte )', html)
    return [p.split("</section>")[0] for p in parts if p.startswith(f'<section class="fte fte-{kind}')]


def detail(html, number):
    return section(html, f"ev-det-{number}", '<tr class="fila-req"') if f'id="ev-det-{number + 1}"' \
        not in html else section(html, f"ev-det-{number}", f'id="ev-{number + 1}"')


def pair(html, offer, requirement_):
    return section(html, f"par-{offer.number}-{requirement_.number}", 'class="par-oferta"')


def test_the_requirement_detail_has_the_three_marks_in_their_boxes(
        client, evaluated, procedure, operator_user):  # noqa: F811
    """REQ-184, REQ-195: el detalle de un requisito tiene el rótulo del pliego una vez y los de la
    oferta y de la opinión del sistema una vez por cada oferta evaluada; el punto del pliego va en la
    caja del pliego, la cita de la oferta en la de la oferta, y la explicación en la opinión, que
    también cita la oferta como evidencia y no repite que decide la Comisión."""
    declaration = requirement(procedure, "declaración jurada")
    log_in(client, operator_user)
    html = page(client, procedure)
    det = section(html, f"ev-det-{declaration.number}", "</tr>")
    for label in LABELS:
        assert det.count(f'aria-label="{label}"') == (1 if label == LABELS[0] else 3)
        assert det.count(f">{label}</span>") == (1 if label == LABELS[0] else 3)
    (pliego,) = box(det, "pliego")
    assert "Presentar la declaración jurada" in pliego
    for mine in evaluated:
        one = pair(det, mine, declaration)
        (offer_box,) = box(one, "oferta")
        (system_box,) = box(one, "sistema")
        assert "Declaro ba" in offer_box and "página 1" in offer_box
        assert "Lo dice el texto." in system_box and "decide la Comisión" not in system_box
        assert "Declaro ba" in system_box and "Lo dice el texto." not in offer_box
    assert OLD_PREFIX not in html


def test_the_conditions_one_by_one_go_in_the_system_box(
        client, three, procedure, operator_user):  # noqa: F811
    """REQ-184: la lista de condiciones una por una sale en la caja del sistema, con su título, y
    no en la de la oferta. Un punto que el sistema no afirma (T-382, REQ-199) dice en «Qué falta»
    solo las condiciones que no cumplen."""
    declaration = requirement(procedure, "declaración jurada")
    save_result(operator_user, procedure, three[0], declaration, "cumple",
                {"condiciones": CONDITIONS})
    save_result(operator_user, procedure, three[1], declaration, "no_determinado",
                {"condiciones": CONDITIONS})
    log_in(client, operator_user)
    det = section(page(client, procedure), f"ev-det-{declaration.number}", "</tr>")
    one = pair(det, three[0], declaration)
    (system_box,) = box(one, "sistema")
    assert "lista-condiciones" in system_box and "sin dato" in system_box
    assert "Condiciones del requisito, una por una" in system_box
    assert "La cotización incluye IVA" in system_box
    assert "lista-condiciones" not in box(one, "oferta")[0]
    assert '<section class="op r-cumple"' in one
    other = pair(det, three[1], declaration)
    (missing_box,) = box(other, "sistema")
    assert "Qué falta" in missing_box and "La cotización incluye IVA" in missing_box
    assert "lista-condiciones" not in missing_box
    assert "La cotización se realiza en pesos argentinos" not in missing_box  # esa cumple


def test_the_system_box_tint_follows_the_proposed_result_not_the_correction(
        client, evaluated, procedure, evaluator_user):  # noqa: F811
    """REQ-184: la caja del sistema se tiñe con el resultado que propuso (cumple: r-cumple), aunque
    la Comisión lo corrija a «no cumple»; y el resultado de otra oferta tiñe la suya."""
    declaration = requirement(procedure, "declaración jurada")
    a, b, _ = evaluated
    result = am.Result.objects.get(offer=a, requirement=declaration)
    log_in(client, evaluator_user)
    client.post(decide_url(procedure, result), {
        "action": "corregir", "outcome_after": "no_cumple", "note": "No firma."})
    det = section(page(client, procedure), f"ev-det-{declaration.number}", "</tr>")
    assert "Corregido por" in pair(det, a, declaration)
    assert '<section class="op r-cumple"' in pair(det, a, declaration)
    assert '<section class="op r-nocumple"' in pair(det, b, declaration)
    # La opinión dice el resultado propuesto con su ícono, no el corregido (arriba figura «No
    # cumple»).
    (system_box,) = box(pair(det, a, declaration), "sistema")
    assert "op-res" in system_box and "<b>Cumple</b>" in system_box
    assert "No cumple" not in system_box
    assert 'aria-label="Cumple"' in system_box


def test_a_pair_without_text_keeps_its_message_and_a_pair_not_evaluated_has_no_boxes(
        client, evaluated, procedure, operator_user):  # noqa: F811
    """REQ-184, REQ-193: un par sin texto de la oferta lo dice dentro de la caja de la oferta y la
    opinión dice qué archivos se leyeron (aquí, que no quedó registrado); un par sin evaluar sigue
    diciendo «Todavía no se evaluó.» y no tiene cajas."""
    declaration = requirement(procedure, "declaración jurada")
    registry = requirement(procedure, "constancia de inscripción")
    _, _, c = evaluated
    d = make_offer(procedure, operator_user, "Oferente D", {"oferta.pdf": ["Texto inventado."]})
    log_in(client, operator_user)
    html = page(client, procedure)
    no_text = pair(section(html, f"ev-det-{registry.number}", "</tr>"), c, registry)
    assert "No hay un texto de la oferta que responda a este requisito." in box(no_text, "oferta")[0]
    assert "No quedó registrado qué archivos se leyeron." in box(no_text, "sistema")[0]
    unrated = pair(section(html, f"ev-det-{declaration.number}", "</tr>"), d, declaration)
    assert "Todavía no se evaluó." in unrated
    assert 'class="fte ' not in unrated.split('class="par-oferta"')[0]


def test_the_actions_stay_under_the_boxes(client, evaluated, procedure, evaluator_user):  # noqa: F811
    """REQ-184, REQ-195: confirmar, corregir y rechazar siguen, debajo de la opinión y del texto
    completo, en «Decisión de la Comisión», con sus textos."""
    declaration = requirement(procedure, "declaración jurada")
    log_in(client, evaluator_user)
    det = section(page(client, procedure), f"ev-det-{declaration.number}", "</tr>")
    one = pair(det, evaluated[1], declaration)
    assert one.index('<section class="op ') < one.index('<details class="op-puro"') < \
        one.index("acciones-fila") < one.index("Decisión de la Comisión") < \
        one.index("Estado, historial y registro")
    for text in ("Abrir el detalle", "Confirmar", "Corregir", "Rechazar"):
        assert text in one


@pytest.fixture
def two_grounds(three, procedure, operator_user, portal):  # noqa: F811
    """La oferta B con dos motivos de descarte en una misma evaluación: uno con texto de la oferta y
    otro sin texto, con un dato del Portal."""
    b = three[1]
    version = procedure.matrix_versions.get(number=1)
    request = am.Request.objects.create(
        procedure=procedure, matrix_version=version, offers=[b.pk], requirements=None,
        cause=am.Cause.MATRIZ, requested_by=operator_user)
    run = am.Run.objects.create(
        request=request, offer=b, matrix_version=version, number=1, channel=am.Channel.SCREEN,
        documents=[], norms={}, models_used={}, parameters={}, prompt_versions={})
    results = []
    for needle in ("declaración jurada", "constancia de inscripción"):
        results.append(am.Result.objects.create(
            run=run, offer=b, requirement=requirement(procedure, needle), outcome="no_cumple",
            exigence=am.Exigence.CONDICION, explanation="Inventado: no figura."))
    document = b.documents.first()
    reading = document.readings.get()
    am.Citation.objects.create(
        result=results[0], order=1, kind=am.CitationKind.OFERTA, document=document,
        reading=reading, page=1, char_start=0, char_end=30, text=reading.canonical_text[:30])
    cite_portal(results[1], 1, portal)
    return b


def test_each_discard_ground_has_the_three_marks_and_keeps_its_content(
        client, two_grounds, procedure, operator_user):  # noqa: F811
    """REQ-184, REQ-195: cada motivo de «Observaciones» trae su título, el enlace al detalle, y las
    tres partes bajo sus rótulos, en orden: la opinión del sistema (con la evidencia: la cita de la
    oferta o los archivos leídos, y el dato del Portal con su fuente), y después el pliego y la
    oferta, puros."""
    log_in(client, operator_user)
    row = section(page(client, procedure), f"desc-{two_grounds.number}", "</tr>")
    motivos = row.split('<div class="motivo">')[1:]
    assert len(motivos) == 2
    for motivo in motivos:
        marks = [motivo.index(f'aria-label="{label}"') for label in
                 (LABELS[2], LABELS[0], LABELS[1])]
        assert marks == sorted(marks)
        assert "ver el detalle" in motivo and "Requisito " in motivo
        assert "decide la Comisión" not in motivo and OLD_PREFIX not in motivo
    with_text = next(m for m in motivos if "No hay un texto de la oferta" not in m)
    without = next(m for m in motivos if "No hay un texto de la oferta" in m)
    assert "Declaro ba" in box(with_text, "oferta")[0]
    assert "<b>Del Portal de Compras</b>" in box(without, "sistema")[0]
    assert "página del Portal" in box(without, "sistema")[0]
    assert ("No hay un texto de la oferta que responda a este requisito."
            in box(without, "oferta")[0])
    assert '<section class="op r-nocumple"' in without
    assert "No hay un texto" not in box(with_text, "pliego")[0]


def test_the_consequence_goes_in_the_pliego_part(client, evaluated, procedure, operator_user):  # noqa: F811
    """REQ-184, REQ-195: la consecuencia prevista sale de la matriz de requisitos y va con el título
    del motivo (lo que se observa), antes de la opinión; no en las cajas."""
    b = evaluated[1]
    log_in(client, operator_user)
    row = section(page(client, procedure), f"desc-{b.number}", "</tr>")
    title = re.search(r'<p class="motivo-tit">.*?</p>', row, re.S).group(0)
    assert "consecuencia prevista:" in title
    assert "consecuencia prevista" not in box(row, "pliego")[0].lower()
    assert "consecuencia prevista" not in box(row, "sistema")[0].lower()


def test_the_discard_system_part_has_the_result_and_not_the_explanation(
        client, two_grounds, procedure, operator_user):  # noqa: F811
    """REQ-195 (antes REQ-184): la opinión del sistema de un motivo dice el resultado propuesto con
    su ícono y su nombre y, desde la feature 026, por qué: qué observa, por qué y con qué evidencia."""
    log_in(client, operator_user)
    row = section(page(client, procedure), f"desc-{two_grounds.number}", "</tr>")
    boxes = box(row, "sistema")
    assert boxes, "el motivo no tiene la opinión del sistema"
    for system_box in boxes:
        assert "op-res" in system_box and "<b>No cumple</b>" in system_box
        assert 'aria-label="No cumple"' in system_box
        assert "Inventado: no figura." in system_box


def test_the_pliego_box_stands_out_on_the_grey_background_of_both_blocks():
    """REQ-184: sobre el fondo gris de la propuesta y de los descartes, la caja del pliego usa el
    gris más hondo (`--tile-h`), con una regla más específica que la de `fuentes.css`."""
    from pathlib import Path
    base = Path(__file__).resolve().parents[3] / "evaluon" / "static" / "journey"
    for sheet, prefix in (("s4_propuesta.css", ".s4-prop"), ("s4_descartes.css", ".s4-desc")):
        css = (base / sheet).read_text(encoding="utf-8")
        rule = re.search(re.escape(prefix) + r"[^{}]*\.fte\.fte-pliego\s*\{([^}]*)\}", css)
        assert rule and "background: var(--tile-h)" in rule.group(1), sheet
