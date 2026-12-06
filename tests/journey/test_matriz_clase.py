"""La clase de cada requisito en la matriz del recorrido: se ve, se filtra y se corrige (T-389;
REQ-206; plan 028, «REQ-206 · Clase del requisito»; ADR-0088). Material inventado (P4)."""

import html as htmllib
import re

import pytest
from django.contrib.staticfiles import finders
from django.urls import reverse

from evaluon.audit.models import AuditEvent, EventType, Outcome
from evaluon.journey.temas import s2_matriz
from evaluon.tenders.models import Requirement
from tests.journey.temas.test_s2_matriz import (  # noqa: F401  (fixture y ayudas)
    log_in,
    page,
    rows_of,
    two_versions,
)

pytestmark = pytest.mark.django_db

NAMES = ["Obligatorio para todos", "Condicional", "Posterior a la adjudicación",
         "De la Administración"]
NOTICE = ("Los requisitos posteriores a la adjudicación y los de la Administración no se "
          "evalúan contra las ofertas: no aparecen en el Cuadro de cumplimiento.")


def text_of(response):
    return htmllib.unescape(response.content.decode())


def visible(html):
    """El texto que se ve: sin etiquetas ni atributos (el valor interno de un campo no cuenta)."""
    return htmllib.unescape(re.sub(r"<[^>]+>", " ", html))


def live(draft):
    return list(draft.requirements.exclude(state__in=("quitado", "sugerido")).order_by("number"))


def literal_piece(requirement):
    return " ".join(requirement.quotes.order_by("order").first().text.split())[:25].strip()


@pytest.fixture
def classes(two_versions):  # noqa: F811
    """El borrador con una fila de cada clase: la 1.ª condicional (con su «depende de»), la 2.ª
    posterior, la 3.ª de la Administración; el resto, para todos."""
    draft, _ = two_versions
    rows = live(draft)
    piece = literal_piece(rows[0])
    Requirement.objects.filter(pk=rows[0].pk).update(applicability="condicional",
                                                     depends_on=piece)
    Requirement.objects.filter(pk=rows[1].pk).update(applicability="posterior")
    Requirement.objects.filter(pk=rows[2].pk).update(applicability="administracion")
    return draft, rows, piece


def test_an_old_matrix_shows_for_all_in_every_row(client, procedure, two_versions,
                                                  operator_user):
    """REQ-206: una matriz sin clases propuestas muestra «Obligatorio para todos» en todas sus
    filas, sin aviso y sin otro nombre."""
    draft, _ = two_versions
    log_in(client, operator_user)
    html = text_of(page(client, procedure))
    rows = rows_of(html)
    assert len(rows) == len(live(draft))
    assert len(re.findall(r'<span class="clase clase-todos">Obligatorio para todos</span>',
                          html)) == len(rows)
    assert "clase-condicional" not in html and "clase-posterior" not in html
    assert NOTICE not in html and 'id="m-clase-aviso"' not in html


def test_each_class_has_its_name_and_conditional_says_what_it_depends_on(
        client, procedure, classes, operator_user):
    """REQ-206: la fila muestra uno de los cuatro nombres; al lado de «Condicional», de qué
    depende; nunca el valor interno como texto."""
    _, rows, piece = classes
    log_in(client, operator_user)
    html = text_of(page(client, procedure))
    shown = re.findall(r'<span class="clase clase-(\w+)">(.*?)</span>', html, re.S)
    assert {v for v, _ in shown} == {"todos", "condicional", "posterior", "administracion"}
    by_value = {v: t for v, t in shown}
    assert by_value["condicional"] == f"Condicional · depende de «{piece}»"
    assert by_value["posterior"] == "Posterior a la adjudicación"
    assert by_value["administracion"] == "De la Administración"
    text = visible(html)
    for internal in ("administracion", "condicional "):
        assert internal not in text.replace("Condicional", "")


def test_the_notice_is_said_once_for_the_screen_not_per_row(client, procedure, classes,
                                                            operator_user):
    """REQ-206: el aviso de las dos clases que no se evalúan sale una sola vez, aunque haya
    varias filas de esas clases."""
    log_in(client, operator_user)
    html = text_of(page(client, procedure))
    assert html.count(NOTICE) == 1
    assert html.count('id="m-clase-aviso"') == 1


def test_the_filter_by_class_filters_and_counts(client, procedure, classes, operator_user):
    """REQ-206: el filtro por clase está junto a los demás, trae su cuenta por clase y deja
    solo las filas de esa clase; un valor inventado se ignora."""
    draft, rows, _ = classes
    log_in(client, operator_user)
    html = text_of(page(client, procedure))
    total = len(rows)
    assert f"Todas ({total})" in html
    assert "Posterior a la adjudicación (1)" in html and "Condicional (1)" in html
    assert f"Obligatorio para todos ({total - 3})" in html
    assert html.index('id="f-tipo"') < html.index('id="f-clase"') < html.index('id="f-txt"')
    shown = rows_of(text_of(page(client, procedure, "?clase=posterior")))
    assert shown == [str(rows[1].number)]
    shown = rows_of(text_of(page(client, procedure, "?clase=todos")))
    assert sorted(map(int, shown)) == sorted(r.number for r in rows[3:])
    assert len(rows_of(text_of(page(client, procedure, "?clase=inventada")))) == total
    # junto con los otros filtros
    both = rows_of(text_of(page(client, procedure, "?clase=administracion&filtro=falta")))
    assert both in ([str(rows[2].number)], [])


def test_the_evaluator_sees_the_form_and_the_operator_does_not(client, procedure, classes,
                                                               evaluator_user, operator_user):
    """REQ-206: el formulario de corrección ofrece los cuatro nombres y el «depende de» solo
    al evaluador y solo en una versión en revisión."""
    log_in(client, evaluator_user)
    html = text_of(page(client, procedure))
    form = html[html.index('name="applicability"'):]
    options = re.findall(r'<option value="\w+"(?: selected)?>([^<]+)</option>',
                         form[:form.index("</select>")])
    assert options == NAMES
    assert 'name="depends_on"' in html
    client.logout()
    log_in(client, operator_user)
    html = text_of(page(client, procedure))
    assert 'name="applicability"' not in html and 'name="depends_on"' not in html


def test_a_validated_matrix_offers_no_form(client, procedure, evaluator_user):
    """REQ-206: la matriz validada muestra la clase pero no ofrece cambiarla."""
    log_in(client, evaluator_user)
    html = text_of(page(client, procedure))
    assert 'name="applicability"' not in html
    assert 'class="clase clase-todos"' in html


def test_the_form_corrects_the_class_and_the_message_says_so(client, procedure, two_versions,
                                                             evaluator_user):
    """REQ-206: el formulario cambia la clase con motivo, deja el historial y el hecho, y el
    mensaje dice qué pasó."""
    draft, _ = two_versions
    requirement = live(draft)[0]
    log_in(client, evaluator_user)
    response = client.post(
        reverse("expedientes:s2_corregir", args=[procedure.pk, requirement.pk]),
        {"applicability": "posterior", "depends_on": "", "items": "", "category":
         requirement.category, "motive": "Se paga después de adjudicar."})
    assert response.status_code == 302
    after = text_of(client.get(response["Location"]))
    message = re.search(r'<p class="aviso aviso-ok"[^>]*>(.*?)</p>', after, re.S).group(1)
    assert ("La clase pasó de «Obligatorio para todos» a «Posterior a la adjudicación»."
            in message)
    print("MENSAJE", message)
    requirement.refresh_from_db()
    assert requirement.applicability == "posterior"
    change = requirement.changes.get(action="corregir")
    assert change.before["applicability"] == "todos"
    assert change.after["applicability"] == "posterior"
    assert AuditEvent.objects.filter(event_type=EventType.REQUIREMENT_CHANGE,
                                     detail__action="motivo",
                                     detail__requirement=requirement.pk).exists()
    assert NOTICE in after


def test_the_form_sets_a_conditional_with_a_literal_and_refuses_one_that_is_not(
        client, procedure, two_versions, evaluator_user):
    """REQ-206: «Condicional» con un tramo copiado de la cita se guarda; con un texto que no
    está en la cita el mensaje lo dice y no cambia nada."""
    draft, _ = two_versions
    requirement = live(draft)[0]
    url = reverse("expedientes:s2_corregir", args=[procedure.pk, requirement.pk])
    log_in(client, evaluator_user)
    data = {"applicability": "condicional", "items": "", "category": requirement.category,
            "motive": "Depende de la cláusula."}
    refused = client.post(url, {**data, "depends_on": "texto que el pliego no tiene"})
    message = re.search(r'<p class="aviso aviso-error"[^>]*>(.*?)</p>',
                        text_of(client.get(refused["Location"])), re.S).group(1)
    assert "tramo copiado tal cual de la cita" in message
    print("MENSAJE", message)
    requirement.refresh_from_db()
    assert (requirement.applicability, requirement.depends_on) == ("todos", "")
    piece = literal_piece(requirement)
    ok = client.post(url, {**data, "depends_on": piece})
    assert "aviso-ok" in text_of(client.get(ok["Location"]))
    requirement.refresh_from_db()
    assert (requirement.applicability, requirement.depends_on) == ("condicional", piece)
    html = text_of(page(client, procedure))
    assert f"Condicional · depende de «{piece}»" in html


def test_leaving_conditional_from_the_form_clears_the_depends_on(client, procedure, classes,
                                                                 evaluator_user):
    """REQ-206: el formulario reenvía el «depende de» de antes; al elegir otra clase, se borra
    sin error."""
    _, rows, piece = classes
    log_in(client, evaluator_user)
    response = client.post(
        reverse("expedientes:s2_corregir", args=[procedure.pk, rows[0].pk]),
        {"applicability": "todos", "depends_on": piece, "items": "",
         "category": rows[0].category, "motive": "No era condicional."})
    assert "aviso-ok" in text_of(client.get(response["Location"]))
    rows[0].refresh_from_db()
    assert (rows[0].applicability, rows[0].depends_on) == ("todos", "")


def test_the_operator_cannot_correct_the_class(client, procedure, two_versions, operator_user):
    """REQ-206 y P3: sin el rol de evaluador, 403, sin cambio y con el rechazo registrado."""
    draft, _ = two_versions
    requirement = live(draft)[0]
    log_in(client, operator_user)
    response = client.post(
        reverse("expedientes:s2_corregir", args=[procedure.pk, requirement.pk]),
        {"applicability": "posterior", "motive": "x"})
    assert response.status_code == 403
    requirement.refresh_from_db()
    assert requirement.applicability == "todos"
    assert AuditEvent.objects.filter(outcome=Outcome.REJECTED).exists()


def test_the_reason_the_system_gave_is_shown_only_if_there_is_one(client, procedure, classes,
                                                                   operator_user):
    """REQ-206: si el sistema propuso la clase, se ve su motivo; si no, no se muestra nada."""
    _, rows, _ = classes
    log_in(client, operator_user)
    assert "Motivo con que el sistema la propuso" not in text_of(page(client, procedure))
    Requirement.objects.filter(pk=rows[1].pk).update(
        proposed={"clase": {"origen": "modelo", "paso": 1,
                                    "motivo": "Habla de lo que se hace tras la adjudicación."}})
    Requirement.objects.filter(pk=rows[2].pk).update(
        proposed={"clase": {"origen": "opcion", "motivo": "Opción del pliego."}})
    html = text_of(page(client, procedure))
    assert html.count("Motivo con que el sistema la propuso") == 2
    assert "una opción que el oferente puede no usar" in html
    assert "Opción del pliego." not in html
    assert "Habla de lo que se hace tras la adjudicación." in html


def test_the_technical_row_shows_for_all_and_has_no_class_field(client, procedure, classes,
                                                                 evaluator_user):
    """REQ-206: las filas técnicas figuran «Obligatorio para todos» y su formulario no ofrece
    cambiar la clase."""
    draft, _ = classes[0], None
    log_in(client, evaluator_user)
    html = text_of(page(client, procedure))
    technical = [r for r in live(draft) if r.category == "tecnico"]
    assert technical, "el caso chico tiene filas técnicas"
    row = html[html.index(f'id="req-{technical[0].number}"'):]
    row = row[:row.index(f'id="detalle-{technical[0].number}"')]
    assert "Obligatorio para todos" in row
    detail = html[html.index(f'id="detalle-{technical[0].number}"'):]
    detail = detail[:detail.index("</tr>")]
    assert 'name="applicability"' not in detail


def test_the_styles_use_tokens_and_the_class_is_not_a_new_column():
    """REQ-206: la clase no suma una columna a la tabla y sus estilos usan los tokens del diseño
    (sin colores fijos), en la hoja que ya existe."""
    template = open(finders.find("journey/s2.css"), encoding="utf-8").read()
    block = template[template.index("Clase del requisito"):]
    assert not re.search(r"#[0-9a-fA-F]{3,8}\b|rgb\(", block)
    assert "var(--ev-" in block
    source = open("evaluon/templates/journey/temas/s2_matriz.html", encoding="utf-8").read()
    head = re.search(r'<thead><tr><th scope="col" class="c-abrir">.*?</tr></thead>', source)
    assert head and head.group(0).count("<th ") == 7
    assert s2_matriz.CLASS_NOTICE == NOTICE
