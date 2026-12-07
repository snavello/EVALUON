"""T-416 (REQ-214, REQ-062): el comentario libre del modelo (`dato`) deja de ser filtro de las partes impuestas; decide
la revisión dirigida (`ausencia-revision-v1`, sin cambios), salvo un veto cerrado (`imposed.datum_veto`). Textos
inventados (P4); sin modelo.

Formas 1 a 5 (las que midió la segunda vuelta con el caso real), un test por cada veto (a) a (e), los casos en contra
y P6 (`facts.impuestas` deja el dato del modelo tal cual y que no se usó de filtro).
"""

from types import SimpleNamespace

import pytest

from evaluon.assessment import absence, combine, imposed, rules
from tests.assessment.test_comite_t257 import VAT, condition, pair_with
from tests.assessment.test_ordering import portal  # noqa: F401 - fixture
from tests.assessment.test_portal_facts import located, portal_data
from tests.assessment.test_t414_impuestas import CTX, done, pair_of, record, verdict_for
from tests.assessment.test_t415_portal import (
    CITE,
    INDIVIDUALIZED,
    apply_rule,
    guarantee_pair,
    stays_open,
)

pytestmark = pytest.mark.django_db

IVA_PART = "Las cotizaciones deberán incluir IVA"
PESOS = "Las cotizaciones se deberán realizar en pesos argentinos"
NEUTRAL = "Detalle de oferta por renglón: alimento para perros, 2700 kg."
FIXED = "Tanto los precios unitarios como los totales serán fijos e inamovibles"
FACULTY_65 = ("podrá cotizar dentro del apartado “oferta alternativa del SESENTA Y CINCO POR CIENTO (65%)” del "
              "Portal de Compras diferentes precios considerando los diferentes porcentajes de adjudicación posibles")
MAINTAIN = ("Mantener y garantizar la oferta por un plazo de TREINTA (30) días corridos contados a partir de la "
            "fecha del acto de apertura")


def ctx_with(offer, *pages):
    documents = [SimpleNamespace(document=SimpleNamespace(title=f"doc{n}.pdf"), pages=[{"text": text}])
                 for n, text in enumerate(pages or (NEUTRAL,), start=1)]
    return SimpleNamespace(offer=offer, offer_text=SimpleNamespace(documents=documents))


def total_point(offer, portal_item, iva_record, *, stray=True, page=NEUTRAL):
    """El punto del total de la medición: el Portal informa el total, la condición del pesos la cubre el Portal, la
    del IVA queda sin dato; el modelo citó una tabla de la oferta que no sostiene ninguna condición (`stray`)."""
    portal_data(portal_item, offer)
    combined = combine.Combined(outcome="no_determinado", doubt="sin_dato", question="¿IVA?", exigence="condicion",
                                citations=[located(NEUTRAL)] if stray else [])
    pair = pair_with(VAT, combined, [condition(PESOS, "cumple", "ARS"), iva_record], absence_verdict=None)
    ctx = ctx_with(offer, page)
    pair.rule = rules.apply(pair, ctx)
    pair.imposed = None
    return pair, ctx


def reviewed(pair, ctx, contradicts="no"):
    verdict = imposed.Verdict()
    for text, form in imposed.candidate(pair, ctx):
        part = imposed.Part(text, form)
        part.review = absence.Review(contradicts=contradicts, quotes=[], wrote=0, documents=["doc1.pdf"])
        verdict.parts.append(part)
    pair.imposed = verdict
    return verdict


# --- Forma 1: la marca del IVA con un texto citado suelto ---------------------------------------------------


@pytest.mark.parametrize("result", ["no_consta", "no_determinado"])
def test_form1_a_stray_citation_does_not_stop_the_mark_and_the_point_reaches_the_review(offer, portal, result):
    """REQ-214 (forma 1; causa: `criteria_doubt` contaba como duda el texto de la oferta que el modelo citó sin que
    sostuviera una condición, y sin la marca la parte del IVA nunca era candidata): con el criterio aplicable, sin
    forma fuerte y con un texto citado suelto, la parte queda marcada `iva_portal`, es candidata y, con la revisión
    sin hallazgos, el punto sale «Cumple» con los dos criterios y el dato vacío."""
    pair, ctx = total_point(offer, portal, condition(IVA_PART, result))
    assert pair.rule == "portal_cubre_parte"
    assert pair.combined.facts["condiciones"][1]["forma_impuesta"] == "iva_portal"
    assert imposed.candidate(pair, ctx) == [(IVA_PART, "iva_portal")]
    reviewed(pair, ctx)
    done_ = imposed.rule(pair, ctx)
    assert done_.outcome == "cumple" and [c["nombre"] for c in done_.facts["criterios"]] == [
        "iva_precio_final_portal", "parte_impuesta_verificada"]


def test_form1_the_direct_criterion_still_needs_no_doubt(offer, portal):
    """REQ-103 (forma 1): el criterio directo (`portal_cumple`) sigue sin darse con un texto citado suelto: va a la
    revisión dirigida."""
    pair, _ = total_point(offer, portal, condition(IVA_PART, "no_consta"))
    assert pair.rule != "portal_cumple" and pair.combined.outcome == "no_determinado"


def test_form1_without_the_stray_citation_the_direct_criterion_rules_as_before(offer, portal):
    """REQ-103 (forma 1): sin texto citado suelto ni mención, el criterio cubre directo, como antes."""
    pair, _ = total_point(offer, portal, condition(IVA_PART, "no_consta"), stray=False)
    assert pair.rule == "portal_cumple"


def test_form1_a_stray_citation_with_a_strong_form_stops_everything(offer, portal):
    """REQ-214 (forma 1, contra): si el texto citado suelto dice «más IVA», ni marca ni candidato."""
    portal_data(portal, offer)
    combined = combine.Combined(outcome="no_determinado", doubt="sin_dato", exigence="condicion",
                                citations=[located("Los precios cotizados son más IVA")])
    pair = pair_with(VAT, combined, [condition(PESOS, "cumple", "ARS"), condition(IVA_PART, "no_consta")],
                     absence_verdict=None)
    ctx = ctx_with(offer)
    pair.rule = rules.apply(pair, ctx)
    assert "forma_impuesta" not in pair.combined.facts["condiciones"][1]
    assert imposed.candidate(pair, ctx) is None


@pytest.mark.parametrize("page", ["Precios más IVA.", "Los precios no incluyen IVA", "Precios sujetos a ajuste"])
def test_form1_against_the_offer_that_says_it_is_not_final_there_is_no_candidate(offer, portal, page):
    """REQ-214 (forma 1, contra): la oferta inventada dice «más IVA», «no incluyen IVA» o «precios sujetos a ajuste»:
    la parte del IVA no pasa."""
    pair, ctx = total_point(offer, portal, condition(IVA_PART, "no_consta"), page=page)
    assert imposed.candidate(pair, ctx) is None


# --- Forma 2: «cumple» sin cita ---------------------------------------------------------------------------


def test_form2_a_cumple_of_the_model_without_citation_is_a_candidate_and_the_review_decides(offer, portal):
    """REQ-214 (forma 2): el modelo respondió «cumple» sin cita con un dato que cuenta el criterio de la Comisión: la
    parte (marcada) es candidata y la decide la revisión dirigida."""
    datum = ("los precios del Portal se consideran finales e incluyen impuestos salvo indicación contraria, que no "
             "consta")
    lowered = {**condition(IVA_PART, "no_determinado", datum), "resultado_modelo": "cumple"}
    pair, ctx = total_point(offer, portal, lowered)
    assert imposed.candidate(pair, ctx) == [(IVA_PART, "iva_portal")]
    reviewed(pair, ctx)
    assert imposed.rule(pair, ctx).outcome == "cumple"
    reviewed(pair, ctx, contradicts="si")
    assert imposed.rule(pair, ctx) is None


def test_form2_a_cumple_with_a_citation_or_a_no_cumple_does_not_enter():
    """REQ-214 (forma 2, contra): «cumple» con cita o con «no cumple» no entra, como hoy."""
    with_cite = {**record(FIXED, model="cumple"), "cita": {"tipo": "oferta", "texto": "x"}}
    no_cumple = {**record(FIXED, model="no_cumple"), "resultado": "no_cumple"}
    assert imposed.candidate(pair_of([done(), with_cite]), CTX) is None
    assert imposed.candidate(pair_of([done(), no_cumple]), CTX) is None
    assert imposed.candidate(pair_of([done(), record(FIXED, "no_determinado", model="cumple")]), CTX) == [
        (FIXED, "fijos")]


# --- Formas 3 y 4: comentarios que la lista cerrada rechazaba --------------------------------------------------


@pytest.mark.parametrize("datum", [
    "No hay texto en la oferta que declare explícitamente que los precios son fijos e inamovibles",
    "No consta cláusula explícita de inamovilidad en los documentos presentados",
])
def test_form3_fixed_prices_with_the_free_comment_pass_to_the_review(datum):
    """REQ-214 (forma 3): «…serán fijos e inamovibles» con el comentario libre del modelo."""
    assert imposed.candidate(pair_of([done(), record(FIXED, dato=datum)]), CTX) == [(FIXED, "fijos")]


def test_form3_the_tax_part_with_its_comment_passes_to_the_review(offer, portal):
    """REQ-214 (forma 3): «Deberán incluir impuestos» (marcada) con «No consta mención explícita de inclusión de
    impuestos en los precios»."""
    portal_data(portal, offer)
    pair = pair_with(VAT.replace("el IVA", "impuestos"), combine.Combined(
        outcome="no_determinado", doubt="sin_dato", exigence="condicion", citations=[located(NEUTRAL)]),
        [condition(PESOS, "cumple", "ARS"), condition(
            "Deberán incluir impuestos", "no_consta",
            "No consta mención explícita de inclusión de impuestos en los precios")], absence_verdict=None)
    ctx = ctx_with(offer)
    pair.rule = rules.apply(pair, ctx)
    assert imposed.candidate(pair, ctx) == [("Deberán incluir impuestos", "iva_portal")]


def test_form4_the_alternative_apartment_comment_passes_to_the_review():
    """REQ-214 (forma 4): el comentario «No consta en los documentos si se presentó cotización en el apartado de
    oferta alternativa del 65%»."""
    datum = "No consta en los documentos si se presentó cotización en el apartado de oferta alternativa del 65%"
    assert imposed.candidate(pair_of([done(), record(FACULTY_65, dato=datum)]), CTX) == [(FACULTY_65, "facultad")]


# --- Forma 5: la garantía individualizada --------------------------------------------------------------------


def test_form5_the_lack_of_detail_of_the_individualization_does_not_stop_the_portal_guarantee(offer, portal):
    """REQ-062 (forma 5, D): con tipo, forma y monto en el Portal, el comentario del modelo sobre la falta de detalle de
    la individualización no frena; la explicación del grupo tampoco."""
    portal_data(portal, offer, amount="5045030.00")
    datum = ("Se presenta una póliza de caución por $5.045.030 y el Portal la registra como garantía de "
             "mantenimiento, pero no se detalla la individualización por renglón ni la forma de individualización")
    pair = guarantee_pair(records=[{**condition(INDIVIDUALIZED, "no_determinado", datum), "cita": CITE}])
    pair.groups[0].explanation = "No consta en los documentos la individualización de la garantía exigida."
    assert apply_rule(offer, pair) == "portal_cumple"


@pytest.mark.parametrize("datum", [
    "La garantía no se presentó con la oferta",
    "No se constituyó la póliza de caución",
    "No se acompañó el pagaré",
    "Falta la garantía de mantenimiento",
    "Sin garantía en los documentos",
    "Se presenta una póliza por $ 1.000,00",
    "Se presenta un pagaré",
    "Se presenta un aval bancario",
])
def test_form5_a_guarantee_not_presented_or_with_another_amount_or_form_stops(offer, portal, datum):
    """REQ-062 (D): frena si dice que la garantía no se presentó, constituyó o acompañó, o da un monto o una forma
    distintos de los del Portal (póliza de caución, 21750,00)."""
    portal_data(portal, offer)
    stays_open(offer, guarantee_pair(records=[condition(INDIVIDUALIZED, "no_determinado", datum)]))


def test_form5_a_not_presented_in_the_group_explanation_also_stops(offer, portal):
    """REQ-062 (D): la explicación del grupo que dice que no se presentó frena."""
    portal_data(portal, offer)
    pair = guarantee_pair()
    pair.groups[0].explanation = "La garantía no se presentó."
    stays_open(offer, pair)


def test_form5_the_noun_and_the_negation_of_the_individualization_do_not_stop(offer, portal):
    """REQ-062 (D): «no está individualizada» ya no frena: lo cumple el registro del Portal."""
    portal_data(portal, offer)
    pair = guarantee_pair(records=[condition(INDIVIDUALIZED, "no_determinado", "La garantía no está individualizada")])
    assert apply_rule(offer, pair) == "portal_cumple"


# --- Los vetos (a) a (e) ---------------------------------------------------------------------------------------


def veto(datum, part=FIXED):
    return imposed.datum_veto(record(part, dato=datum), CTX)


@pytest.mark.parametrize("datum", [
    "No hay texto que declare que los precios se ajustan por inflación",
    "Los precios son más IVA",
    "No consta que los precios sean variables",
    "Se aplica actualización mensual",
    "Los precios varían según el dólar",
])
def test_veto_a_a_strong_form_or_a_price_movement_word(datum):
    """(a) forma fuerte de `criteria._strong_text` o palabra de movimiento del precio."""
    assert veto(datum) == "a", datum


@pytest.mark.parametrize("datum", [
    "No hay texto que declare «los precios se mantienen hasta la entrega»",
    "La nota «Cotizamos a precio de lista de enero» es lo único",
])
def test_veto_b_a_quotation_of_three_or_more_words_that_is_not_the_condition(datum):
    """(b) texto entre comillas de 3 o más palabras que no es de la condición misma (atribuido a la oferta)."""
    assert veto(datum) == "b", datum


def test_veto_b_a_quotation_of_the_condition_itself_or_short_passes():
    """(b) lo citado que es de la condición misma, o de menos de 3 palabras, no frena."""
    assert veto("No consta «precios unitarios como los totales serán fijos»") == ""
    assert veto("No consta «fijos e inamovibles»") == ""
    assert veto("No consta «inamovible»") == ""


@pytest.mark.parametrize("datum", [
    "No hay texto que declare precios fijos por 90 días",
    "No consta fijación en dólares",
    "No hay texto que declare precios fijos con un 10",
    "No consta mil unidades",
])
def test_veto_c_a_figure_or_currency_that_is_not_in_the_condition(datum):
    """(c) cifra, porcentaje, monto o plazo que no está en la condición."""
    assert veto(datum) == "c", datum


def test_veto_c_a_figure_that_is_in_the_condition_passes():
    """(c) la cifra de la propia condición no frena (el 30 del mantenimiento)."""
    assert imposed.datum_veto(record(MAINTAIN, dato="No consta que la oferta se mantenga por 30 días"), CTX) == ""
    assert imposed.datum_veto(record(MAINTAIN, dato="La oferta se mantiene 10 días"), CTX) == "c"


@pytest.mark.parametrize("datum", [
    "No hay texto que declare precios fijos pero sí ofertas alternativas",
    "Los precios son fijos salvo en algún renglón",
    "No consta cláusula de inamovilidad sino otra de precio libre",
    "Sin texto que declare precios fijos",
])
def test_veto_d_a_reserve_or_negation_of_not_from_part(datum):
    """(d) reserva o negación de `criteria._NOT_FROM_PART` («pero», «salvo», «sino», «sin»), fuera del comienzo de
    negación de decir y de la cola «salvo … no consta»."""
    assert veto(datum) == "d", datum


@pytest.mark.parametrize("datum", [
    "La oferta declara que los precios son fijos",
    "La oferta establece precios fijos",
    "El oferente ofrece mantener precios",
    "Se ofrece una alternativa de precios",
    "La propuesta condiciona los precios al dólar",
    "Los documentos proponen cotizar aparte",
])
def test_veto_e_an_affirmation_that_the_offer_says_offers_sets_conditions_or_proposes(datum):
    """(e) afirma que la oferta dice, ofrece, establece, condiciona o propone algo (`_OFFER_SAYS`, `_PASSIVE_SAYS`)."""
    assert veto(datum) in ("a", "e"), datum


def test_veto_e_the_same_verbs_after_a_negation_or_a_conditional_pass():
    """(e) sin afirmación (negación o «si» antes del verbo en la oración): no frena."""
    assert veto("No hay texto en la oferta que declare explícitamente que los precios son fijos") == ""
    assert veto("No consta que la oferta establezca precios fijos") == ""
    assert veto("Si la oferta establece precios fijos") == ""
    assert veto("") == ""


@pytest.mark.parametrize("datum, expected", [
    ("La oferta declara que los precios son fijos", "e"),
    ("No consta que los precios sean variables", "a"),
])
def test_the_vetoed_datum_leaves_the_point_as_today(datum, expected):
    """REQ-214: un dato vetado deja la parte fuera: sin candidato."""
    assert veto(datum) == expected
    assert imposed.candidate(pair_of([done(), record(FIXED, dato=datum)]), CTX) is None


# --- Contra: la oferta inventada dice lo contrario ---------------------------------------------------------------


def test_against_a_stray_text_that_says_prices_are_adjusted_there_is_no_candidate():
    """REQ-214 (contra): el modelo citó suelto «los precios se ajustarán…»: la parte de precios fijos no pasa."""
    pair = pair_of([done(), record(FIXED)],
                   citations=[located("Los precios se ajustarán por inflación cada trimestre")])
    assert imposed.candidate(pair, CTX) is None


def test_against_a_review_that_finds_the_offer_saying_ten_days_the_point_is_not_met():
    """REQ-214 (contra): «la oferta se mantiene 10 días»: con la revisión que encuentra el texto, no sale «Cumple»."""
    pair = pair_of([done(), record(MAINTAIN, dato="No consta plazo de mantenimiento distinto")])
    verdict_for(pair, contradicts="si", quotes=1)
    assert imposed.rule(pair, CTX) is None
    assert imposed.keep(pair, CTX).outcome == "no_determinado"


def test_against_an_incomplete_reading_there_is_no_candidate_whatever_the_comment():
    """REQ-214 (contra): lectura incompleta."""
    pair = pair_of([done(), record(FIXED, dato="No hay texto que declare precios fijos")], unread=True)
    assert imposed.candidate(pair, CTX) is None


# --- P6 ---------------------------------------------------------------------------------------------------------


def test_p6_the_model_datum_stays_verbatim_and_is_marked_as_not_used_as_a_filter():
    """REQ-214 (P6): `facts.impuestas` deja, de cada parte, el dato del modelo tal cual y que no se usó de filtro."""
    datum = "No hay texto en la oferta que declare explícitamente que los precios son fijos e inamovibles"
    pair = pair_of([done(), record(FIXED, dato=datum)])
    verdict_for(pair)
    result = imposed.rule(pair, CTX)
    entry = result.facts["impuestas"][0]
    assert entry["dato_modelo"] == datum and entry["dato_usado_como_filtro"] is False
    contradicted = pair_of([done(), record(FIXED, dato=datum)])
    verdict_for(contradicted, contradicts="si", quotes=1)
    kept = imposed.keep(contradicted, CTX)
    assert kept.facts["impuestas"][0]["dato_modelo"] == datum


def test_p6_the_rules_version_is_v21():
    """P6: la versión de las reglas es `reglas-v21`."""
    from django.conf import settings
    assert settings.ASSESSMENT_RULES_VERSION == "reglas-v21"


@pytest.mark.parametrize("amount", ["$5.045.030", "5045030", "5.045.030,00", "$ 5.045.030,00"])
def test_form5_the_same_amount_of_the_portal_written_in_any_way_does_not_stop(offer, portal, amount):
    """REQ-062 (D, corrección): «$5.045.030», «5045030» y «5.045.030,00» son el mismo monto del Portal."""
    portal_data(portal, offer, amount="5045030.00")
    datum = f"Se presenta una póliza de caución por {amount} y el Portal la registra como garantía de mantenimiento"
    assert apply_rule(offer, guarantee_pair(records=[condition(INDIVIDUALIZED, "no_determinado", datum)])) \
        == "portal_cumple"


def test_veto_e_a_negation_in_another_clause_does_not_exempt_the_verb():
    """REQ-214 (H1): la negación tiene que estar en la misma cláusula que el verbo («y», «pero», «,» la cortan)."""
    assert veto("No consta declaración explícita y la oferta condiciona los precios al dólar") != ""
    assert veto("No hay texto, la oferta propone precios provisorios") != ""
    assert veto("No consta que la oferta establezca precios fijos") == ""
