"""T-417 (REQ-214): la parte «Las cotizaciones deberán incluir IVA» llega a la revisión dirigida en los dos puntos del
caso real que T-416 no cerró. Textos inventados con la forma de los datos reales (P4); sin modelo.

1. Un grupo concluyó «cumple» y otro quedó «no determinado»: la unión de los grupos (`combine.combine`) la llama `duda`
   y `criteria_doubt` la tomaba como duda dura, así que la parte del IVA no recibía la marca `iva_portal`.
2. El dato del modelo con la cola «salvo … no consta» TERMINADA EN PUNTO: la cola solo se quitaba sin el punto final y
   el veto (d) frenaba el dato por «salvo» y «no».
"""

import pytest

from evaluon.assessment import combine, imposed, rules
from tests.assessment.test_comite_t257 import VAT, condition, pair_with
from tests.assessment.test_ordering import portal  # noqa: F401 - fixture
from tests.assessment.test_portal_facts import located, portal_data
from tests.assessment.test_t416_filtro import IVA_PART, NEUTRAL, PESOS, ctx_with, reviewed

pytestmark = pytest.mark.django_db

TAIL = ("los precios del Portal se consideran finales e incluyen impuestos salvo indicación contraria, que no "
        "consta en la oferta.")


def mixed_point(offer, portal_item, *, first="cumple", second="no_determinado", page=NEUTRAL, cites=NEUTRAL,
                iva_record=None):
    """El punto del total con dos grupos (cada uno leyó otros documentos): el primero concluyó, el segundo dejó la
    condición del IVA sin determinar; la unión queda «no determinado» con la duda `duda`."""
    portal_data(portal_item, offer)
    groups = [combine.GroupResult(0, first, exigence="condicion", citations=[located(cites)] if first == "cumple" else []),
              combine.GroupResult(1, second, doubt="sin_dato", exigence="condicion")]
    combined = combine.combine(groups, unread=[])
    records = [condition(PESOS, "cumple", "ARS"), iva_record or condition(IVA_PART, "no_determinado")]
    pair = pair_with(VAT, combined, records, absence_verdict=None)
    pair.groups = groups
    pair.conditions = {0: [dict(r) for r in records], 1: [dict(r) for r in records]}
    ctx = ctx_with(offer, page)
    pair.rule = rules.apply(pair, ctx)
    pair.imposed = None
    return pair, ctx, combined


def test_point1_one_group_cumple_and_another_undetermined_still_gets_the_mark_and_reaches_the_review(offer, portal):
    """REQ-214 (punto 1, forma real del resultado de la oferta 3): la unión es `duda`, con el criterio del IVA
    aplicable y sin forma fuerte: la parte queda marcada `iva_portal`, es candidata y, con la revisión sin hallazgos,
    el punto sale «Cumple» con los dos criterios."""
    pair, ctx, combined = mixed_point(offer, portal)
    assert combined.doubt == "duda"
    assert pair.rule == "portal_cubre_parte"
    assert pair.combined.facts["condiciones"][1]["forma_impuesta"] == "iva_portal"
    assert imposed.candidate(pair, ctx) == [(IVA_PART, "iva_portal")]
    reviewed(pair, ctx)
    done = imposed.rule(pair, ctx)
    assert done.outcome == "cumple" and [c["nombre"] for c in done.facts["criterios"]] == [
        "iva_precio_final_portal", "parte_impuesta_verificada"]


def test_point1_the_direct_criterion_does_not_rule_with_the_mixed_doubt(offer, portal):
    """REQ-103 (punto 1): la `duda` sigue frenando el criterio directo: nunca «Cumple» sin la revisión."""
    pair, _, _ = mixed_point(offer, portal)
    assert pair.rule != "portal_cumple" and pair.combined.outcome == "no_determinado"


@pytest.mark.parametrize("kwargs", [
    {"second": "no_cumple"},                                       # otro grupo concluyó «no cumple»
    {"first": "no_cumple", "second": "no_determinado"},            # el que concluyó es «no cumple»
    {"page": "Los precios son más IVA."},                          # la oferta trae una forma fuerte real
    {"page": "Los precios no incluyen IVA"},
    {"cites": "Los precios se ajustarán por inflación"},           # el grupo citó una forma fuerte
])
def test_point1_against_a_real_conflict_or_a_strong_form_there_is_no_mark_and_no_candidate(offer, portal, kwargs):
    """REQ-214 (punto 1, contra): un grupo con «no cumple», o una forma fuerte en la oferta o en lo citado, deja todo
    como antes: sin marca y sin candidato."""
    pair, ctx, _ = mixed_point(offer, portal, **kwargs)
    assert "forma_impuesta" not in pair.combined.facts.get("condiciones", [{}, {}])[1]
    assert imposed.candidate(pair, ctx) is None


def test_point1_two_conclusions_that_contradict_each_other_are_still_a_hard_doubt(offer, portal):
    """REQ-214 (punto 1, contra): un grupo «cumple» y otro «no cumple» (`contradiccion`) no se toca."""
    portal_data(portal, offer)
    groups = [combine.GroupResult(0, "cumple", exigence="condicion", citations=[located(NEUTRAL)]),
              combine.GroupResult(1, "no_cumple", exigence="condicion", citations=[located(NEUTRAL)])]
    combined = combine.combine(groups, unread=[])
    records = [condition(PESOS, "cumple", "ARS"), condition(IVA_PART, "no_determinado")]
    pair = pair_with(VAT, combined, records, absence_verdict=None)
    pair.groups = groups
    ctx = ctx_with(offer)
    pair.rule = rules.apply(pair, ctx)
    assert imposed.candidate(pair, ctx) is None


def test_point1_an_incomplete_reading_with_the_mixed_doubt_is_not_a_candidate(offer, portal):
    """REQ-214 (punto 1, contra): la lectura incompleta sigue frenando."""
    pair, ctx, _ = mixed_point(offer, portal)
    pair.combined = pair.combined.__class__(**{**pair.combined.__dict__, "unread_warning": True})
    assert imposed.candidate(pair, ctx) is None


# --- Punto 2: la cola «salvo … no consta.» con punto final ----------------------------------------------------------


def cumple_without_citation():
    return {**condition(IVA_PART, "no_determinado", TAIL), "resultado_modelo": "cumple"}


def test_point2_the_tail_with_a_final_period_is_not_vetoed(offer, portal):
    """REQ-214 (punto 2, forma real del resultado de la oferta 2): «cumple» sin cita con un dato que cuenta el criterio
    y termina en «salvo indicación contraria, que no consta …» CON punto final: no se veta y la parte es candidata."""
    assert imposed.datum_veto(cumple_without_citation(), None) == ""
    pair, ctx, _ = mixed_point(offer, portal, first="cumple", second="cumple", iva_record=cumple_without_citation())
    assert pair.combined.facts["condiciones"][1]["forma_impuesta"] == "iva_portal"
    assert imposed.candidate(pair, ctx) == [(IVA_PART, "iva_portal")]


@pytest.mark.parametrize("datum", [
    "Los precios son fijos salvo en algún renglón.",
    "Los precios del Portal son finales salvo indicación contraria, pero hay una cláusula de ajuste.",
    "Los precios son finales salvo indicación contraria que consta en el anexo.",
    "Los precios son finales pero la oferta los condiciona al dólar.",
    "Salvo indicación contraria, que no consta; los precios más IVA.",
])
def test_point2_a_reserve_that_is_not_closed_by_a_negated_say_still_vetoes(datum):
    """REQ-214 (punto 2, contra): una reserva («salvo», «pero») que no termina en un «no consta» sigue vetada, con o
    sin punto final."""
    assert imposed.datum_veto({"condicion": IVA_PART, "dato": datum}, None) != "", datum


def test_point2_the_same_tail_followed_by_other_content_is_still_vetoed():
    """REQ-214 (punto 2, contra): la cola solo se quita si llega hasta el final: si sigue otra oración con contenido, no."""
    datum = "Los precios son finales salvo indicación contraria, que no consta. El IVA se factura aparte."
    assert imposed.datum_veto({"condicion": IVA_PART, "dato": datum}, None) != ""
