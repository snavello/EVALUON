"""Pendientes y sugerencias agrupados por tipo cuando son muchos (REQ-098; T-222).
Material inventado (P4)."""

import functools

import pytest

from evaluon.journey.sections import base, sections_for
from evaluon.journey.sections.base import Item, group_items
from tests.journey.temas.test_s4_preguntas import asked, tab  # noqa: F401  (fixtures y ayudas)
from tests.journey.temas.test_s4_preguntas import (  # noqa: F401
    evaluated,
    log_in,
    requirement,
    simulate,
    three,
)

pytestmark = pytest.mark.django_db


def pairs(n):
    return [Item(f"Oferta {i} · requisito 1: cumple propuesto, sin decidir", f"/x#ev-{i}", 1,
                 "Resolver", kind="par", noun="puntos por decidir", group_url="/x?ver=abiertas")
            for i in range(n)]


def test_up_to_the_limit_items_stay_one_by_one():
    """REQ-098: con 8 o menos del mismo tipo, se muestran uno por uno."""
    items = pairs(8)
    assert group_items(items) == items


def test_many_items_become_one_line_with_count_and_filtered_access():
    """REQ-098: más de 8 del mismo tipo: una línea con la cuenta, la acción y el bloque filtrado;
    la suma de `count` no cambia (sigue coincidiendo con la barra)."""
    other = Item("Otra cosa", "/y", 1)
    items = pairs(138) + [other]
    grouped = group_items(items)
    assert len(grouped) == 2 and other in grouped
    line = grouped[0]
    assert line.text == "138 puntos por decidir" and line.url == "/x?ver=abiertas"
    assert line.action == "Revisar"
    assert sum(i.count for i in grouped) == sum(i.count for i in items)


def test_kinds_are_grouped_independently():
    items = pairs(9) + [Item(f"q{i}", "/q", 1, kind="pregunta", noun="preguntas abiertas",
                             group_url="/q?preg=abiertas", group_action="Responder")
                        for i in range(3)]
    grouped = group_items(items)
    assert len(grouped) == 1 + 3


def test_section_groups_and_count_matches_the_bar(monkeypatch, procedure, evaluated, asked,
                                                  evaluator_user):
    """REQ-098: en la sección, agrupar no cambia la cuenta; el acceso lleva al filtro."""
    monkeypatch.setattr(base, "group_items", functools.partial(group_items, limit=10_000))
    before = sections_for(evaluator_user, procedure).get("evaluacion")
    monkeypatch.setattr(base, "group_items", functools.partial(group_items, limit=0))
    after = sections_for(evaluator_user, procedure).get("evaluacion")
    assert after.pending == before.pending
    assert sum(i.count for i in after.pending_items) == sum(i.count for i in before.pending_items)
    assert len(after.pending_items) < len(before.pending_items)
    urls = {i.url for i in after.pending_items}
    assert any(u.endswith("#lista") for u in urls)  # T-442: los puntos para revisar, a la lista


def test_old_questions_filter_opens_the_list_and_hides_nothing(client, procedure, asked,
                                                                evaluator_user):
    """REQ-098, REQ-191: `?preg=abiertas` (la dirección vieja del bloque de preguntas) abre la lista
    «Por hacer»; la lista ya no se filtra: la pregunta abierta y la respondida siguen a la vista."""
    log_in(client, evaluator_user)
    html = client.get(tab(procedure) + "?preg=abiertas").content.decode()
    assert 'id="x-d-pendientes" open' in html  # T-442: «Más detalle» abre el detalle «Por hacer»
    assert "¿La garantía está vigente?" in html and "¿La firma es del apoderado?" in html
    assert 'id="preg-filtro"' not in html
    full = client.get(tab(procedure)).content.decode()
    assert "¿La firma es del apoderado?" in full and 'id="x-d-pendientes" open' not in full


def test_missing_of_the_same_kind_group_when_more_than_three():
    """REQ-098: más de 3 faltantes del mismo tipo, una línea con la cuenta y la acción."""
    from evaluon.journey.sections.base import Missing, group_missing
    one = [Missing(f"Oferta {i}: falta el informe", "/inf", "Subir informe técnico",
                   kind="inf", noun="ofertas sin informe técnico") for i in range(6)]
    assert group_missing(one[:3]) == one[:3]
    assert group_missing(one) == [Missing("6 ofertas sin informe técnico", "/inf",
                                          "Subir informe técnico")]


def test_technical_report_pending_group_above_three():
    """REQ-098: los pendientes del informe técnico se agrupan con más de 3."""
    many = [Item(f"Oferta {i}: falta subir el informe técnico", "/i", 1, "Resolver",
                 kind="informe_falta", noun="ofertas sin informe técnico", group_url="/inf",
                 group_action="Subir", limit=3) for i in range(4)]
    assert [i.text for i in group_items(many)] == ["4 ofertas sin informe técnico"]
    assert group_items(many[:3]) == many[:3]


def test_grouped_count_is_the_sum_of_count_not_the_number_of_lines():
    """REQ-098: «N ofertas…» cuenta renglones; la cuenta de la sección es la suma de `count`."""
    items = [Item(f"Oferta {i}: {i + 2} filas", "/o", i + 2, "Resolver", kind="ficha",
                  noun="ofertas con filas por confirmar", group_url="/f") for i in range(9)]
    (line,) = group_items(items)
    assert line.text == "9 ofertas con filas por confirmar"
    assert line.count == sum(i + 2 for i in range(9)) != 9


def test_pairs_filter_shows_exactly_the_counted_pairs(client, procedure, evaluated,
                                                      evaluator_user):
    """REQ-098: `?ver=sin-decidir` muestra los puntos de «Por hacer»; `?ver=abiertas` sigue aparte."""
    log_in(client, evaluator_user)
    stage_pending = sections_for(evaluator_user, procedure).get("evaluacion")
    # T-442: los puntos por decidir son los de «para revisar» (pendientes) y los propuestos (sugerencias).
    counted = sum(i.count for i in (*stage_pending.pending_items, *stage_pending.suggestion_items)
                  if "#punto-" in (i.url or "") or (i.url or "").endswith("#lista"))
    html = client.get(tab(procedure) + "?ver=sin-decidir").content.decode()
    body = html[html.index("<tbody>", html.index('id="t-eval"')):html.index("</tbody>", html.index('id="t-eval"'))]
    assert body.count("<small>") == counted > 0
    assert "Solo los puntos por decidir" in html


def test_old_questions_filter_keeps_the_remedies_in_the_list(client, procedure, asked,
                                                              evaluator_user):
    """REQ-098, REQ-191: con la dirección vieja la lista conserva las subsanaciones: cada ficha del
    punto lleva su subsanación o su pregunta en «Qué le pregunta a la Comisión» (feature 026)."""
    log_in(client, evaluator_user)
    full = client.get(tab(procedure)).content.decode()
    filtered = client.get(tab(procedure) + "?preg=abiertas").content.decode()
    for html in (full, filtered):
        assert 'class="op-q op-q-sub' in html and html.count('<div class="op-q" id="preg-') >= 1
