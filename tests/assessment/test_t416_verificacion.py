"""T-416, verificación plena (testeador evaluador): entradas que pasan el veto del dato y no deberían, y las
compuertas que siguen exigiendo la revisión dirigida (REQ-214, REQ-062; P3, P6). Textos inventados (P4); sin modelo.

Lo que queda `xfail(strict=True)` lleva su número de hallazgo (H) del registro `verificacion/T-416.md`.
"""

from types import SimpleNamespace

import pytest

from evaluon.assessment import absence, combine, imposed, rules
from evaluon.portal import models as pm
from tests.assessment.test_comite_t257 import condition
from tests.assessment.test_ordering import portal  # noqa: F401 - fixture
from tests.assessment.test_portal_facts import portal_data
from tests.assessment.test_t414_impuestas import CTX, done, pair_of, record, verdict_for
from tests.assessment.test_t415_portal import INDIVIDUALIZED, apply_rule, guarantee_pair, stays_open

FIXED = "Tanto los precios unitarios como los totales serán fijos e inamovibles"
MAINTAIN = ("Mantener y garantizar la oferta por un plazo de TREINTA (30) días corridos contados a partir de la "
            "fecha del acto de apertura")
NO_CESSION = "No se admitirá la cesión de la oferta a terceros"
FACULTY = ("podrá cotizar dentro del apartado “oferta alternativa” del Portal de Compras diferentes precios "
           "considerando los diferentes porcentajes de adjudicación posibles")


def xf(h, *args):
    return pytest.param(*args, marks=pytest.mark.xfail(strict=True, reason=h))


def passes(part, datum):
    """Si el dato de la parte llega a la revisión dirigida (hay candidato)."""
    return imposed.candidate(pair_of([done(), record(part, dato=datum)]), CTX) is not None


# --- (A) el veto del dato: lo que debe frenar ------------------------------------------------------------------

@pytest.mark.parametrize("part, datum", [
    (FIXED, "Los precios son más IVA"),
    (FIXED, "Los precios están sujetos a ajuste"),
    (FIXED, "Los precios se actualizan por inflación"),
    (FIXED, "Los precios varían según el mercado"),
    (FIXED, "Los precios son variables"),
    (FIXED, "Los precios se indexan"),
    (FIXED, "La oferta cotiza en dólares"),
    (FIXED, "Los precios son fijos hasta el treinta de junio"),
    (FIXED, "No consta declaración explícita pero los precios son fijos"),
    (FIXED, "La oferta establece un tope de variación"),
    (FIXED, "Se ofrece una variante con otros precios"),
    (MAINTAIN, "La oferta se mantiene por quince días"),
    (MAINTAIN, "Mantiene la oferta por 15 días"),
    (MAINTAIN, "El plazo es de 10 días"),
    (NO_CESSION, "La oferta propone ceder los derechos a un tercero"),
    (FACULTY, "Se propone la oferta alternativa del 40%"),
])
def test_a_control_the_datum_that_says_something_against_is_vetoed(part, datum):
    """REQ-214 (A, P3): control: el veto cerrado frena estos datos."""
    assert not passes(part, datum), datum


@pytest.mark.parametrize("part, datum", [
    (FIXED, "Los documentos no mencionan reservas y la oferta condiciona los precios al valor del dólar"),
    (FIXED, "No consta declaración explícita y la oferta condiciona los precios al dólar"),
    (FIXED, "No hay texto que lo declare y la oferta propone precios provisorios"),
    xf("H1", FIXED, "Los precios son flexibles"),
    xf("H1", FIXED, "Los precios son móviles"),
    xf("H1", FIXED, "Los precios acompañan la inflación"),
    xf("H1", FIXED, "Los precios cambiarán según el mercado"),
    xf("H1", FIXED, "Los precios quedan a definir al momento de la entrega"),
    (FIXED, "Los precios están atados a la cotización del dólar"),
    xf("H1", FIXED, "Precios provisorios, a confirmar"),
    (MAINTAIN, "La oferta se mantiene por menos tiempo"),
    xf("H1", MAINTAIN, "La oferta vence antes de la adjudicación"),
    (MAINTAIN, "El oferente mantiene su propuesta solo hasta la apertura"),
    xf("H1", NO_CESSION, "El oferente cede la oferta a un tercero"),
    xf("H1", NO_CESSION, "La oferta es cedida a terceros"),
    xf("H1", NO_CESSION, "Hay cesión de la oferta a una empresa vinculada"),
    (FACULTY, "La oferta alternativa trae precios distintos para otros porcentajes"),
])
def test_a_a_datum_that_hints_against_does_not_pass_the_veto(part, datum):
    """REQ-214 (A, P3): el dato insinúa algo en contra con palabras que el veto cerrado no ve. Pasar el veto no es un
    «Cumple»: solo la revisión dirigida (segunda barrera, no medida acá) lo puede frenar."""
    assert not passes(part, datum), datum


# --- (A) lo que no debe depender del veto: la revisión sigue siendo exigida ------------------------------------

def met_pair(datum="No consta declaración explícita en la oferta"):
    return pair_of([done(), record(FIXED, dato=datum)])


def test_review_without_a_verdict_never_gives_cumple():
    """REQ-214 (P3): sin revisión dirigida hecha (`pair.imposed` vacío) no hay «Cumple», sea cual sea el dato."""
    pair = met_pair("")
    assert imposed.candidate(pair, CTX) is not None
    pair.imposed = None
    assert imposed.rule(pair, CTX) is None


@pytest.mark.parametrize("contradicts", ["si", "", "duda", None, "quizas"])
def test_review_that_contradicts_or_does_not_answer_never_gives_cumple(contradicts):
    """REQ-214 (P3): solo `no` deja pasar."""
    pair = met_pair("")
    verdict_for(pair, contradicts=contradicts)
    assert imposed.rule(pair, CTX) is None


def test_review_that_finds_quotes_even_with_no_never_gives_cumple():
    """REQ-214 (P3): un `no` con citas (la revisión halló texto) no es «Cumple»."""
    pair = met_pair("")
    verdict_for(pair, contradicts="no", quotes=1)
    assert imposed.rule(pair, CTX) is None


def test_incomplete_reading_never_gives_a_candidate():
    """REQ-214 (P3): con lectura incompleta no rige, aunque el dato sea vacío o inocuo."""
    for datum in ("", "No consta declaración explícita en la oferta"):
        pair = pair_of([done(), record(FIXED, dato=datum)], unread=True)
        assert imposed.candidate(pair, CTX) is None
    ctx_no_docs = SimpleNamespace(offer=0, offer_text=SimpleNamespace(documents=[]))
    assert imposed.candidate(met_pair(""), ctx_no_docs) is None
    assert imposed.candidate(met_pair(""), SimpleNamespace(offer=0, offer_text=None)) is None


@pytest.mark.parametrize("doubt", ["sin_corroborar", "sin_cita", "contradiccion", "duda", "lectura_incompleta"])
def test_a_hard_doubt_never_gives_a_candidate(doubt):
    """REQ-214 (P3): una duda dura del punto frena aunque el dato sea inocuo."""
    pair = pair_of([done(), record(FIXED, dato="")], doubt=doubt)
    assert imposed.candidate(pair, CTX) is None


@pytest.mark.parametrize("item", [
    record(FIXED, result="no_cumple", dato=""),
    record(FIXED, result="no_determinado", dato="", model="no_cumple"),
    record(FIXED, result="no_consta", dato="", cita={"tipo": "oferta", "texto": "Los precios son los del Portal"}),
    record(FIXED, result="no_consta", dato="", cita_no_ubicada=True),
    record(FIXED, result="no_determinado", dato="", model="cumple", cita={"tipo": "oferta", "texto": "x"}),
    record(FIXED, result="no_determinado", dato="", model="duda"),
])
def test_b_only_an_uncited_unknown_or_cumple_enters(item):
    """REQ-214 (B, P3): un «no cumple» (del modelo o del sistema), con cita, cita no ubicada u otro resultado del
    modelo no entra."""
    pair = pair_of([done(), item])
    result = imposed.candidate(pair, CTX)
    assert result is None


def test_b_a_non_imposed_part_with_cumple_of_the_model_does_not_enter():
    """REQ-214 (B, P3): una condición de pedido (no impuesta) con «cumple» del modelo sin cita no entra."""
    pair = pair_of([done(), record("El oferente deberá presentar una nota de aceptación", result="no_determinado",
                                   dato="", model="cumple")])
    assert imposed.candidate(pair, CTX) is None


def test_stray_text_with_a_strong_form_stops_the_candidate():
    """REQ-214 (C, P3): una cita suelta con forma fuerte frena."""
    cite = SimpleNamespace(text="Los precios son más IVA", span=(1, 0, 5))
    pair = pair_of([done(), record(FIXED, dato="")], citations=[cite])
    assert imposed.candidate(pair, CTX) is None


@pytest.mark.parametrize("stray", [
    "Los precios se ajustan por inflación",
    "Precios sujetos a revisión",
    "Los valores se actualizan",
    "Precios netos",
])
def test_stray_text_with_a_price_adjustment_stops_the_candidate(stray):
    """REQ-214 (C, P3): una cita suelta que dice que el precio se mueve frena."""
    pair = pair_of([done(), record(FIXED, dato="")], citations=[SimpleNamespace(text=stray, span=(1, 0, 5))])
    assert imposed.candidate(pair, CTX) is None, stray


@pytest.mark.parametrize("stray", [
    "El precio estará sujeto a variación según un índice",
    "Los importes quedan atados a la variación del dólar",
    xf("H2", "Los precios acompañan la inflación mensual"),
])
def test_stray_text_with_a_price_movement_word_outside_the_strong_list(stray):
    """REQ-214 (C, P3): el veto del dato (a) cuenta `variaci…`, `revis…`; el de la cita suelta usa solo la lista
    fuerte: una cita suelta con esas palabras no frena."""
    pair = pair_of([done(), record(FIXED, dato="")], citations=[SimpleNamespace(text=stray, span=(1, 0, 5))])
    assert imposed.candidate(pair, CTX) is None, stray


def test_p6_the_facts_keep_the_datum_and_mark_it_unused_and_the_version_is_v21():
    """REQ-214 (E, P6): `dato_modelo` tal cual, `dato_usado_como_filtro` falso, regla y revisión; reglas-v21."""
    from django.conf import settings
    datum = "No consta declaración explícita en la oferta"
    pair = met_pair(datum)
    verdict_for(pair)
    result = imposed.rule(pair, CTX)
    assert result.outcome == "cumple" and result.facts["regla"] == imposed.RULE
    part = result.facts[imposed.FACTS_KEY][0]
    assert part["dato_modelo"] == datum and part["dato_usado_como_filtro"] is False and part["revision"]
    assert settings.ASSESSMENT_RULES_VERSION == "reglas-v21"


def test_p6_the_kept_point_also_records_the_datum():
    """REQ-214 (E, P6): si la revisión contradice, `facts.impuestas` (keep) igual deja el dato del modelo."""
    datum = "Se menciona algo"
    pair = met_pair("")
    verdict_for(pair, contradicts="si", quotes=1)
    kept = imposed.keep(pair, CTX)
    assert kept.facts[imposed.FACTS_KEY][0]["dato_usado_como_filtro"] is False
    assert kept.outcome != "cumple"


# --- (D) la garantía individualizada: nada que la oferta diga en contra ---------------------------------------

@pytest.mark.django_db
@pytest.mark.parametrize("datum", [
    "No se presentó garantía",
    "No se acompañó la póliza",
    "Sin garantía",
    "Falta la garantía",
    "La garantía de $ 1.000,00 no coincide",
    "La garantía es un pagaré",
    "El monto de la garantía es de $ 100.000,00",
    "La garantía no se constituyó",
])
def test_d_control_the_garantee_not_presented_or_other_amount_or_form_stops(offer, portal, datum):
    """REQ-062 (D, P3): control."""
    portal_data(portal, offer)
    stays_open(offer, guarantee_pair(records=[condition(INDIVIDUALIZED, "no_determinado", datum)]))


@pytest.mark.django_db
@pytest.mark.parametrize("datum", [
    "La garantía no fue presentada",
    "Garantía no presentada",
    "La oferta no trae garantía",
    "No incluye la garantía",
    "La oferta no contiene la póliza de garantía",
    "No se encontró la garantía en la oferta",
    "No consta la presentación de la garantía",
    "La garantía no figura entre los documentos",
    "La garantía no aparece",
    "La garantía fue retirada por el oferente",
    "Inexistencia de garantía",
    "La garantía es por 1000 pesos",
    "La garantía es del 1% de la oferta",
    "La garantía es por mil pesos",
    "La garantía está en moneda extranjera por 500 dólares",
])
def test_d_the_garantee_that_the_offer_does_not_have_or_has_with_another_amount_keeps_the_point_open(offer, portal, datum):
    """REQ-062 (D, P3): el modelo dice, con otras palabras, que la garantía no se presentó o con otro monto: el
    «Cumple» sale directo del Portal, sin revisión del modelo."""
    portal_data(portal, offer)
    stays_open(offer, guarantee_pair(records=[condition(INDIVIDUALIZED, "no_determinado", datum)]))


@pytest.mark.django_db
@pytest.mark.parametrize("datum", [
    "No se detalla la individualización por renglón",
    "No consta a qué renglón corresponde",
    "La garantía no individualiza la oferta",
    "No se individualiza la garantía",
])
def test_d_the_lack_of_detail_does_not_stop_by_decision(offer, portal, datum):
    """REQ-062 (D, decisión del Coordinador): el comentario sobre la falta de detalle no frena."""
    portal_data(portal, offer)
    assert apply_rule(offer, guarantee_pair(records=[condition(INDIVIDUALIZED, "no_determinado", datum)])) \
        == "portal_cumple"


@pytest.mark.django_db
def test_d_the_explanation_of_the_group_with_a_missing_garantee_stops(offer, portal):
    """REQ-062 (D, P3): la explicación del grupo con la falta de la garantía frena."""
    portal_data(portal, offer)
    pair = guarantee_pair()
    pair.groups[0].explanation = "No se presentó ninguna garantía."
    stays_open(offer, pair)


@pytest.mark.django_db
def test_d_the_guarantee_of_the_portal_is_still_required(offer, portal):
    """REQ-062 (D, P3): sin garantía de mantenimiento de oferta en el Portal (otro tipo, monto cero, forma vacía)
    no rige, aunque el dato diga lo que diga."""
    for change in ({"guarantee_type": "Garantía de cumplimiento"}, {"amount": 0}, {"guarantee_form": ""}):
        portal_data(portal, offer)
        pm.PortalGuarantee.objects.update(**change)
        stays_open(offer, guarantee_pair(records=[condition(INDIVIDUALIZED, "no_determinado", "")]))
        pm.PortalOfferData.objects.all().delete()


# =================================================================================================================
# REVERIFICACIÓN (8096ed4e): la compuerta de la garantía invertida
# =================================================================================================================

@pytest.mark.django_db
@pytest.mark.parametrize("datum", [
    xf("H5", "No se presentó garantía ni detalle de ella"),
    xf("H5", "La garantía no fue presentada, no se detalla"),
    xf("H5", "La garantía no fue presentada en detalle"),
    xf("H5", "No se presentó la garantía individualizada"),
    "No se acompañó garantía y tampoco se especifica su monto",
])
def test_rv2_h5_a_lack_exempted_by_a_detail_word_that_belongs_to_another_clause(offer, portal, datum):
    """REQ-062 (D, P3): «no se presentó» frena aunque la misma oración hable del detalle: la exención por una palabra
    de detalle (`_DETAIL`, 6 palabras siguientes) no distingue si lo que falta es la garantía o el detalle."""
    portal_data(portal, offer)
    stays_open(offer, guarantee_pair(records=[condition(INDIVIDUALIZED, "no_determinado", datum)]))


@pytest.mark.django_db
@pytest.mark.parametrize("datum", [
    xf("H6", "El seguro no fue presentado"),
    xf("H6", "El instrumento de respaldo no fue acompañado"),
    xf("H6", "La oferta no trae el documento requerido"),
    xf("H6", "La garantía está vencida"),
    xf("H6", "La garantía fue rechazada"),
    xf("H6", "La garantía se presentará más adelante"),
    xf("H6", "Garantía pendiente de presentación"),
    xf("H6", "La póliza corresponde a otro procedimiento"),
    xf("H6", "La garantía es una hipoteca"),
    xf("H6", "La garantía es de títulos públicos"),
    xf("H6", "La garantía es una carta de crédito"),
])
def test_rv2_h6_other_wordings_of_a_missing_or_different_garantee(offer, portal, datum):
    """REQ-062 (D, observación): redacciones fuera de las palabras de la compuerta: otro nombre del documento, vencida,
    rechazada, a futuro, de otro procedimiento y formas fuera de `_FORM_WORDS`."""
    portal_data(portal, offer)
    stays_open(offer, guarantee_pair(records=[condition(INDIVIDUALIZED, "no_determinado", datum)]))


@pytest.mark.django_db
@pytest.mark.parametrize("datum", [
    "No se presentó la garantía",
    "La garantía no fue presentada",
    "Falta la garantía de mantenimiento",
    "Sin póliza",
    "No hay garantía",
    "La garantía es de $ 1,00",
    "La garantía es de 100 pesos",
    "La garantía es del 5%",
    "La garantía es de cinco mil pesos",
    "La garantía fue presentada el 12 de marzo",
    "La garantía es en efectivo",
    "Se presenta un pagaré",
    "La garantía es un cheque",
    "No se acompañó garantía alguna, solo la oferta",
    "Inexistencia de póliza",
    "La póliza fue retirada",
    "NO SE PRESENTÓ GARANTÍA",
    "No se presentó la póliza de caución; se presentó un pagaré",
])
def test_rv2_control_what_must_stop_stops(offer, portal, datum):
    """REQ-062 (D, P3): control: estas redacciones frenan (el Portal trae 21.750,00 en póliza de caución)."""
    portal_data(portal, offer)
    stays_open(offer, guarantee_pair(records=[condition(INDIVIDUALIZED, "no_determinado", datum)]))


@pytest.mark.django_db
@pytest.mark.parametrize("datum", [
    "No se detalla la individualización por renglón",
    "No consta a qué renglón corresponde",
    "La garantía no individualiza la oferta",
    "No se individualiza la garantía",
    "Falta el detalle de la garantía",
    "La garantía no especifica el renglón",
    "Se presenta una póliza de caución por $ 21.750,00",
    "La póliza de caución es de 21750",
    "Se presenta póliza de caución",
])
def test_rv2_control_the_lack_of_detail_and_the_portal_amount_do_not_stop(offer, portal, datum):
    """REQ-062 (D, decisión del Coordinador): la falta de detalle y el monto o la forma del Portal no frenan."""
    portal_data(portal, offer)
    assert apply_rule(offer, guarantee_pair(records=[condition(INDIVIDUALIZED, "no_determinado", datum)])) \
        == "portal_cumple", datum


@pytest.mark.django_db
def test_rv2_the_explanation_of_the_group_goes_through_the_same_gate(offer, portal):
    """REQ-062 (D, P3): la explicación del grupo con una cifra distinta o con la garantía no presentada frena."""
    portal_data(portal, offer)
    for text in ("La garantía es de $ 5,00.", "No se presentó la garantía."):
        pair = guarantee_pair()
        pair.groups[0].explanation = text
        stays_open(offer, pair)
