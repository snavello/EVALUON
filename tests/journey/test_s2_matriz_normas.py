"""T-468 (spec 032, REQ-238): «Pliego y matriz» muestra, por requisito, los artículos de norma que
cita, con la frase aprobada de cada estado, deja leer el texto asociado y deja quitar cada uno
mientras la versión es borrador. Material inventado (P4)."""

import html as htmllib
import re

import pytest
from django.urls import reverse
from django.utils import timezone

from evaluon.tenders.models import MatrixVersion, Requirement
from tests.journey.temas.test_s2_matriz import (  # noqa: F401  (fixture y ayudas)
    log_in,
    page,
    rows_of,
    two_versions,
)

pytestmark = pytest.mark.django_db

ARTICLE_TEXT = "ARTICULO 7.- Los oferentes deberán acreditar su inscripción vigente."


def visible(response):
    """El texto que se ve: sin etiquetas, con una sola clase de espacio."""
    text = htmllib.unescape(re.sub(r"<[^>]+>", " ", response.content.decode()))
    return " ".join(text.split())


def entry(article, state="resuelta", inciso="", norma="Decreto 1100/2000", unit_id=None,
          quitada=False):
    return {"texto_citado": f"artículo {article} del {norma}", "norma": norma,
            "articulo": article, "inciso": inciso, "estado": state, "unit_id": unit_id,
            "corpus_version": "c-1", "quitada": quitada}


@pytest.fixture
def unit(make_norm, make_document, make_reading):
    norm = make_norm(norm_type="decreto", number="1100", year=2000)
    reading = make_reading(make_document(norm), [
        ("art-7", ARTICLE_TEXT), ("art-7/inc-m", "m) acreditar la inscripción.")])
    return reading.units_by_key["art-7"].pk


@pytest.fixture
def requirement(two_versions):  # noqa: F811
    draft, _ = two_versions
    return draft.requirements.exclude(state__in=("quitado", "sugerido")).order_by(
        "number").first()


def validate(requirement, user):
    """Pasa la versión del requisito a validada (con quién y cuándo, como exige la base)."""
    MatrixVersion.objects.filter(pk=requirement.version_id).update(
        status="validated", validated_by=user, validated_at=timezone.now())


def put(requirement, entries):
    Requirement.objects.filter(pk=requirement.pk).update(norm_citations=entries)


CASES = [
    ("resuelta con inciso", entry("7", inciso="m", norma="Disposición 32/2023"),
     ["Artículo asociado: art. 7, inciso m, de la Disposición 32/2023. El sistema lo tiene a "
      "la vista al evaluar."]),
    ("resuelta sin inciso, sin coma", entry("7"),
     ["Artículo asociado: art. 7 del Decreto 1100/2000. El sistema lo tiene a la vista al "
      "evaluar."]),
    ("norma no cargada, la", entry("7", "norma_no_cargada", norma="Ley 77/1999"),
     ["Este requisito cita la Ley 77/1999, que no está en la normativa del sistema: se "
      "evalúa sin ese texto."]),
    ("norma no cargada, el", entry("7", "norma_no_cargada", norma="Decreto 77/1999"),
     ["Este requisito cita el Decreto 77/1999, que no está en la normativa del sistema: se "
      "evalúa sin ese texto."]),
    ("artículo no hallado", entry("99", "articulo_no_hallado", norma="Resolución General 5/2020"),
     ["Cita el artículo 99 de la Resolución General 5/2020, pero el sistema no lo encontró "
      "en esa norma. Revise la cita."]),
    ("inciso no hallado", entry("7", "inciso_no_hallado", inciso="z",
                                norma="Decisión Administrativa 3/2021"),
     ["Artículo asociado: art. 7 de la Decisión Administrativa 3/2021. El sistema lo tiene a "
      "la vista al evaluar.",
      "Se asoció el artículo 7 completo: el inciso z no se pudo ubicar."]),
    ("con cambios", entry("7", "con_cambios"),
     ["El artículo 7 tiene modificaciones vigentes: se muestra, pero el sistema no lo usa al "
      "evaluar."]),
    # Frase pendiente de aprobación del responsable (`PHRASE_AMBIGUOUS_PENDING`).
    ("ambigua (frase propuesta)", entry("5", "ambigua", norma="Resolución 8/2019"),
     ["La cita del artículo 5 de la Resolución 8/2019 puede corresponder a más de un texto "
      "del sistema: no se asoció ninguno. Revise la cita."]),
    ("tipo fuera de la lista", entry("5", "articulo_no_hallado", norma="Circular 8/2019"),
     ["Cita el artículo 5 de la norma Circular 8/2019, pero el sistema no lo encontró en esa "
      "norma. Revise la cita."]),
    ("tipo fuera de la lista, norma no cargada", entry("5", "norma_no_cargada",
                                                      norma="Circular 8/2019"),
     ["Este requisito cita la norma Circular 8/2019, que no está en la normativa del "
      "sistema: se evalúa sin ese texto."]),
]


@pytest.mark.parametrize("name, cite, phrases", CASES, ids=[c[0] for c in CASES])
def test_each_state_shows_its_approved_phrase(client, procedure, requirement, evaluator_user,
                                              name, cite, phrases):
    """REQ-238: cada estado muestra su frase aprobada, tal cual, con el dato completado; ni el
    estado ni la clave interna se ven."""
    put(requirement, [cite])
    log_in(client, evaluator_user)
    text = visible(page(client, procedure))
    for phrase in phrases:
        assert phrase in text
    for internal in ("norma_no_cargada", "articulo_no_hallado", "inciso_no_hallado",
                     "con_cambios", "resuelta", "unit_id", "quitada"):
        assert internal not in text


def test_the_associated_article_text_can_be_opened(client, procedure, requirement, unit,
                                                   evaluator_user):
    """REQ-238: bajo la línea del artículo asociado hay un desplegable con el texto que recibe el
    modelo; una norma no cargada no tiene desplegable."""
    put(requirement, [entry("7", unit_id=unit), entry("8", "norma_no_cargada")])
    log_in(client, evaluator_user)
    html = htmllib.unescape(page(client, procedure).content.decode())
    block = html[html.index('id="norma-%d-0"' % requirement.number):]
    first = block[:block.index("</dd>")]
    assert "<details" in first and ARTICLE_TEXT in first
    second = block[block.index('id="norma-%d-1"' % requirement.number):]
    assert "<details" not in second[:second.index("</dd>")]


def test_the_evaluator_sees_quitar_in_a_draft_and_the_operator_does_not(
        client, procedure, requirement, evaluator_user, operator_user):
    """REQ-238: «Quitar» por artículo solo para quien corrige la matriz."""
    put(requirement, [entry("7"), entry("9")])
    log_in(client, evaluator_user)
    html = page(client, procedure).content.decode()
    assert html.count('name="norm_citation"') == 2
    assert 'aria-label="Quitar el artículo 7 del Decreto 1100/2000"' in html
    client.logout()
    log_in(client, operator_user)
    response = page(client, procedure)
    assert 'name="norm_citation"' not in response.content.decode()
    assert "Artículo asociado: art. 7 del Decreto" in visible(response)


def test_a_validated_matrix_shows_the_articles_without_quitar(client, procedure, requirement,
                                                              evaluator_user):
    """REQ-238: en una versión validada se leen los artículos y no hay botón."""
    put(requirement, [entry("7")])
    validate(requirement, evaluator_user)
    log_in(client, evaluator_user)
    response = page(client, procedure)
    assert "Artículo asociado: art. 7 del Decreto" in visible(response)
    assert 'name="norm_citation"' not in response.content.decode()


def test_quitar_removes_the_line_and_leaves_the_history(client, procedure, requirement,
                                                       evaluator_user):
    """REQ-238: quitar saca la línea de la matriz, avisa qué pasó y deja la fila de historial
    con el antes, el después, quién y cuándo."""
    put(requirement, [entry("7"), entry("9")])
    log_in(client, evaluator_user)
    response = client.post(
        reverse("expedientes:s2_quitar_norma", args=[procedure.pk, requirement.pk]),
        {"norm_citation": "0"})
    assert response.status_code == 302
    after = client.get(response["Location"])
    text = visible(after)
    assert "Se quitó el artículo citado del requisito" in text
    assert "art. 7 del Decreto" not in text and "art. 9 del Decreto" in text
    requirement.refresh_from_db()
    assert [c["quitada"] for c in requirement.norm_citations] == [True, False]
    change = requirement.changes.get(action="corregir")
    assert change.user == evaluator_user and change.at
    assert change.before["norm_citations"][0]["quitada"] is False
    assert change.after["norm_citations"][0]["quitada"] is True


def test_quitar_is_refused_for_the_operator_and_in_a_validated_version(
        client, procedure, requirement, evaluator_user, operator_user):
    """REQ-238: el operador recibe 403; en una versión validada el pedido directo se rechaza con
    el motivo y no cambia nada."""
    put(requirement, [entry("7")])
    url = reverse("expedientes:s2_quitar_norma", args=[procedure.pk, requirement.pk])
    log_in(client, operator_user)
    assert client.post(url, {"norm_citation": "0"}).status_code == 403
    client.logout()
    validate(requirement, evaluator_user)
    log_in(client, evaluator_user)
    response = client.post(url, {"norm_citation": "0"})
    assert "ya está validada" in visible(client.get(response["Location"]))
    requirement.refresh_from_db()
    assert requirement.norm_citations[0]["quitada"] is False
    assert not requirement.changes.exists()


def test_more_than_the_cap_says_how_many_the_model_will_not_get(client, procedure, requirement,
                                                                evaluator_user):
    """REQ-238: con 6 artículos asociados el modelo recibe los primeros 4 y la matriz dice que no
    usará 2; con 4 no hay aviso; los que no se asocian no cuentan; una quitada tampoco."""
    put(requirement, [entry(str(n)) for n in range(1, 7)])
    log_in(client, evaluator_user)
    text = visible(page(client, procedure))
    assert "Cita 6 artículos: al evaluar, el sistema usa los primeros 4 del texto y no usará 2." \
        in text
    put(requirement, [entry("1"), entry("2"), entry("3", "inciso_no_hallado", inciso="z"),
                      entry("4"), entry("5", "norma_no_cargada"), entry("6", quitada=True)])
    assert not re.search(r"Cita \d+ artículos", visible(page(client, procedure)))


def test_the_counts_and_filters_do_not_change(client, procedure, requirement, evaluator_user):
    """REQ-238: el resumen, los botones de filtro y las filas son los mismos con y sin artículos
    citados."""
    log_in(client, evaluator_user)
    before = page(client, procedure).content.decode()
    put(requirement, [entry("7"), entry("8", "norma_no_cargada")])
    after = page(client, procedure).content.decode()

    def counts(html):
        summary = re.search(r'<div class="resumen".*?</div>', html, re.S).group(0)
        buttons = re.search(r'<div class="contadores".*?</div>', html, re.S).group(0)
        return summary, buttons, rows_of(html)

    assert counts(before) == counts(after)


def test_the_cap_notice_counts_distinct_units_and_not_changed_ones(client, procedure, requirement,
                                                                  unit, evaluator_user):
    """REQ-238: dos citas al mismo artículo (misma unidad) cuentan una; una cita `con_cambios` no
    cuenta para el tope, porque el modelo no la recibe."""
    log_in(client, evaluator_user)
    notice = r"Cita \d+ artículos"
    same = [entry("7", unit_id=unit), entry("7", inciso="m", unit_id=unit)]
    others = [entry(str(n), unit_id=1000 + n) for n in range(1, 4)]
    put(requirement, same + others)  # 4 unidades distintas, 5 citas
    assert not re.search(notice, visible(page(client, procedure)))
    put(requirement, others + [entry("8", unit_id=2000), entry("9", unit_id=2001)])  # 5 distintas
    assert ("Cita 5 artículos: al evaluar, el sistema usa los primeros 4 del texto y no usará 1."
            in visible(page(client, procedure)))
    put(requirement, others + [entry("8", unit_id=2000), entry("9", "con_cambios", unit_id=2001)])
    assert not re.search(notice, visible(page(client, procedure)))


def test_a_get_to_quitar_is_not_allowed(client, procedure, requirement, evaluator_user):
    """REQ-238: «Quitar» solo se acepta por POST."""
    put(requirement, [entry("7")])
    log_in(client, evaluator_user)
    response = client.get(
        reverse("expedientes:s2_quitar_norma", args=[procedure.pk, requirement.pk]))
    assert response.status_code == 405
    requirement.refresh_from_db()
    assert requirement.norm_citations[0]["quitada"] is False
