"""T-417, verificación plena (testeador evaluador): la marca `iva_portal` con grupos mixtos y el recorte del dato del
modelo (REQ-214; P3, P6). Textos inventados (P4); sin modelo.

Lo que queda `xfail(strict=True)` es una observación que depende de la revisión dirigida (segunda barrera).
"""

from types import SimpleNamespace

import pytest

from evaluon.assessment import combine, imposed, portal_facts, rules
from tests.assessment.test_comite_t257 import VAT, condition, pair_with
from tests.assessment.test_ordering import portal  # noqa: F401 - fixture
from tests.assessment.test_portal_facts import located, portal_data
from tests.assessment.test_t414_impuestas import CTX, pair_of, record, verdict_for
from tests.assessment.test_t416_filtro import IVA_PART, NEUTRAL, PESOS, ctx_with, reviewed
from tests.assessment.test_t417_iva import TAIL, mixed_point

FIXED = "Tanto los precios unitarios como los totales serán fijos e inamovibles"


def xf(h, *args):
    return pytest.param(*args, marks=pytest.mark.xfail(strict=True, reason=h))


# --- Punto 1: los grupos mixtos solo relajan la marca ------------------------------------------------------------

@pytest.mark.django_db
def test_p1_the_mixed_groups_never_give_cumple_without_the_review(offer, portal):
    """REQ-214 (P3): con grupos mixtos el punto queda «no determinado»; solo `imposed.rule` con la revisión sin
    hallazgos da «Cumple», y sin revisión o con revisión que contradice no."""
    pair, ctx, _ = mixed_point(offer, portal)
    assert pair.combined.outcome == "no_determinado" and pair.rule == "portal_cubre_parte"
    assert imposed.rule(pair, ctx) is None
    for contradicts in ("si", "", "duda", None):
        reviewed(pair, ctx, contradicts=contradicts)
        assert imposed.rule(pair, ctx) is None, contradicts


@pytest.mark.django_db
def test_p1_a_strong_form_in_the_citation_of_the_undetermined_group_stops(offer, portal):
    """REQ-214 (P3): la forma fuerte citada por el grupo «no determinado» (no el que concluyó) frena."""
    portal_data(portal, offer)
    groups = [combine.GroupResult(0, "cumple", exigence="condicion", citations=[located(NEUTRAL)]),
              combine.GroupResult(1, "no_determinado", doubt="sin_dato", exigence="condicion",
                                  citations=[located("Los precios son más IVA")])]
    combined = combine.combine(groups, unread=[])
    records = [condition(PESOS, "cumple", "ARS"), condition(IVA_PART, "no_determinado")]
    pair = pair_with(VAT, combined, records, absence_verdict=None)
    pair.groups = groups
    pair.conditions = {0: [dict(r) for r in records], 1: [dict(r) for r in records]}
    ctx = ctx_with(offer, NEUTRAL)
    pair.rule = rules.apply(pair, ctx)
    assert "forma_impuesta" not in pair.combined.facts["condiciones"][1]
    assert imposed.candidate(pair, ctx) is None


@pytest.mark.django_db
@pytest.mark.parametrize("pages", [
    (NEUTRAL, "Anexo: los precios no incluyen IVA"),
    ("Precios netos de IVA", NEUTRAL),
    (NEUTRAL, NEUTRAL, "Los precios se ajustarán por inflación"),
])
def test_p1_a_strong_form_in_any_page_stops(offer, portal, pages):
    """REQ-214 (P3): una forma fuerte en cualquier página de cualquier documento frena."""
    pair, ctx, _ = mixed_point(offer, portal)
    ctx = ctx_with(offer, *pages)
    pair.rule = None
    pair.rule = rules.apply(pair, ctx)
    assert imposed.candidate(pair, ctx) is None


@pytest.mark.django_db
@pytest.mark.parametrize("kwargs", [
    {"first": "no_determinado", "second": "no_determinado"},   # ningún grupo concluyó
    {"first": "cumple", "second": "cumple"},                    # todos concluyeron «cumple»
])
def test_p1_the_mixed_relaxation_needs_a_cumple_and_an_undetermined(offer, portal, kwargs):
    """REQ-214 (P3): la relajación exige un grupo «cumple» y otro «no determinado»."""
    portal_data(portal, offer)
    groups = [combine.GroupResult(0, kwargs["first"], exigence="condicion", doubt="sin_dato",
                                  citations=[located(NEUTRAL)] if kwargs["first"] == "cumple" else []),
              combine.GroupResult(1, kwargs["second"], exigence="condicion", doubt="sin_dato",
                                  citations=[located(NEUTRAL)] if kwargs["second"] == "cumple" else [])]
    combined = combine.combine(groups, unread=[])
    pair = SimpleNamespace(combined=combined, groups=groups)
    assert portal_facts._mixed_groups(pair) is False


@pytest.mark.django_db
@pytest.mark.parametrize("results", [
    ["cumple", "no_determinado", "no_cumple"],
    ["cumple", "no_consta"],
    ["cumple", "no_determinado", "externo"],
    [],
])
def test_p1_mixed_groups_helper_is_closed(results):
    """REQ-214 (P3): `_mixed_groups` solo da verdadero con resultados `cumple` y `no_determinado`."""
    groups = [SimpleNamespace(result=r) for r in results]
    combined = combine.Combined(outcome="no_determinado", doubt=combine.DOUBT)
    assert portal_facts._mixed_groups(SimpleNamespace(combined=combined, groups=groups)) is False


@pytest.mark.django_db
def test_p1_other_doubts_with_the_same_groups_are_not_relaxed(offer, portal):
    """REQ-214 (P3): `sin_corroborar`, `contradiccion`, `sin_cita` y `lectura_incompleta` con grupos mixtos siguen
    frenando la marca; una propuesta del contraste también."""
    groups = [SimpleNamespace(index=0, result="cumple", citations=[]),
              SimpleNamespace(index=1, result="no_determinado", citations=[])]
    for doubt in ("sin_corroborar", "contradiccion", "sin_cita", "lectura_incompleta"):
        combined = combine.Combined(outcome="no_determinado", doubt=doubt)
        pair = SimpleNamespace(combined=combined, groups=groups)
        assert portal_facts.criteria_doubt(pair, [], mixed=True) != "", doubt
    combined = combine.Combined(outcome="no_determinado", doubt=combine.DOUBT, proposed="cumple")
    assert portal_facts.criteria_doubt(SimpleNamespace(combined=combined, groups=groups), [], mixed=True) != ""
    combined = combine.Combined(outcome="no_determinado", doubt=combine.DOUBT)
    pair = SimpleNamespace(combined=combined, groups=groups)
    assert portal_facts.criteria_doubt(pair, [], mixed=True, strays=False) == ""
    assert portal_facts.criteria_doubt(pair, []) != ""          # sin `mixed`, igual que antes


@pytest.mark.django_db
def test_p1_a_model_no_cumple_for_the_tax_part_still_stops(offer, portal):
    """REQ-214 (P3): con grupos mixtos, otra condición pendiente que no es impuesta, o la del IVA dada «no cumple» por
    el modelo, no es candidata."""
    pair, ctx, _ = mixed_point(offer, portal, iva_record={**condition(IVA_PART, "no_determinado"),
                                                          "resultado_modelo": "no_cumple"})
    assert imposed.candidate(pair, ctx) is None


@pytest.mark.django_db
def test_p1_another_pending_condition_that_is_not_imposed_stops(offer, portal):
    """REQ-214 (P3): otra condición pendiente que no es impuesta frena."""
    pair2, ctx2, _ = mixed_point(offer, portal)
    pair2.combined.facts["condiciones"].append(condition("El oferente deberá presentar la nota de envío",
                                                         "no_consta"))
    assert imposed.candidate(pair2, ctx2) is None


@pytest.mark.django_db
def test_p1_the_mixed_mark_does_not_apply_to_other_kinds_of_requirement(offer, portal):
    """REQ-062 (P3): el cambio es solo del IVA: un requisito de garantía con grupos mixtos y `duda` no cubre la
    garantía por el Portal."""
    from tests.assessment.test_t415_portal import INDIVIDUALIZED_REQ, guarantee_pair
    portal_data(portal, offer)
    pair = guarantee_pair()
    groups = [SimpleNamespace(index=0, result="cumple", citations=[], portal=[], unreadable=None, external=False),
              SimpleNamespace(index=1, result="no_determinado", citations=[], portal=[], unreadable=None,
                              external=False)]
    pair.groups = groups
    pair.combined.doubt = combine.DOUBT
    name = rules.apply(pair, SimpleNamespace(offer=offer, offer_text=None))
    assert name != "portal_cumple" and pair.combined.outcome != "cumple"


# --- Punto 2: el recorte del dato ---------------------------------------------------------------------------------

def veto(datum, part=IVA_PART):
    return imposed.datum_veto({"condicion": part, "dato": datum}, None)


@pytest.mark.parametrize("datum", [
    "Los precios son fijos salvo en el renglón 3.",
    "Los precios son fijos excepto IVA.",
    "Los precios son fijos pero más IVA;",
    "Los precios son fijos salvo IVA.",
    "Los precios son fijos pero hay un anexo de excepciones.",
    "Los precios son finales salvo recargo por zona.",
    "Los precios son finales, aunque con descuento.",
    "Precios finales. La oferta ofrece un recargo por entrega.",
    "Los precios son finales. Salvo en Tierra del Fuego.",
    "Los precios son finales; pero sujetos a ajuste.",
    "Los precios son finales salvo indicación contraria, que no consta. El IVA se factura aparte.",
    "No consta indicación. Salvo IVA.",
    "Los precios son finales salvo indicación contraria que figura en el anexo.",
    "Los precios son finales salvo indicación contraria, que no consta, y ofrece un descuento del 10%.",
])
def test_p2_a_real_reserve_with_a_final_dot_or_semicolon_still_vetoes(datum):
    """REQ-214 (P3): el recorte de espacios, puntos y `;` finales no deja pasar una reserva real."""
    assert veto(datum) != "", datum


@pytest.mark.parametrize("datum", [
    TAIL,
    TAIL.rstrip("."),
    TAIL + " ",
    TAIL + ";",
    "  " + TAIL + "  ",
    "No consta indicación contraria.",
])
def test_p2_control_the_closed_tail_passes(datum):
    """REQ-214 (P2): control: la cola cerrada pasa con o sin punto, `;` o espacios."""
    assert veto(datum) == "", datum


@pytest.mark.parametrize("datum", [
    xf("H1", "Los precios son finales salvo un recargo por entrega y no hay otra reserva."),
    xf("H1", "Los precios son fijos salvo un recargo por zona, y no existe otra mención."),
    xf("H1", "Salvo indicación contraria, que no consta, los precios son más caros por entrega."),
])
def test_p2_the_tail_that_swallows_a_real_reserve_before_the_negated_say(datum):
    """REQ-214 (observación): la cola «salvo … no consta» se quita desde «salvo» hasta el final aunque entre medio
    haya una reserva real; con el punto final recortado ahora también rige con un punto final. Pasa el veto; solo la
    revisión dirigida puede frenarlo."""
    assert veto(datum) != "", datum


def test_p2_the_trimmed_datum_does_not_change_the_other_vetoes():
    """REQ-214: las cifras, las comillas y las formas fuertes se vetan igual con o sin punto final."""
    for datum in ("Los precios son más IVA.", "Los precios se ajustan.", "Cotiza 15 días.",
                  "Dice «precios sujetos a otra cosa distinta»."):
        assert veto(datum) != "", datum
        assert veto(datum.rstrip(".")) != "", datum


def test_p2_in_the_candidate_the_trimmed_datum_of_a_real_part_reaches_the_review_only_once_closed():
    """REQ-214 (P3): de punta a punta con la parte de precios fijos."""
    ok = pair_of([record("La oferta mantiene la oferta", "no_consta", dato="")])
    assert imposed.candidate(ok, CTX) is None   # no es de forma impuesta: no entra por el recorte
    pair = pair_of([record(FIXED, dato=TAIL)])
    assert imposed.candidate(pair, CTX) is not None
    bad = pair_of([record(FIXED, dato="Los precios son fijos salvo en el renglón 3.")])
    assert imposed.candidate(bad, CTX) is None


def test_p6_the_version_is_v22():
    """P6: reglas-v22."""
    from django.conf import settings
    assert settings.ASSESSMENT_RULES_VERSION == "reglas-v25"
