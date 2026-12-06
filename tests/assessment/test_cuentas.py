"""Las cuentas las hace el código (REQ-210; ADR-0091; T-391). Datos inventados (P4); sin modelo ni red.

Cada test arma un par con el texto del requisito, los textos ubicados de la oferta y, cuando hace
falta, los datos del Portal, y llama a `rules.apply`."""

from decimal import Decimal
from types import SimpleNamespace

import pytest

from evaluon.assessment import calculations, combine, portal_facts, rules
from evaluon.portal import models as pm
from tests.assessment.test_ordering import portal  # noqa: F401 - `portal` es fixture

pytestmark = pytest.mark.django_db

PERCENT_TEXT = ("La garantía de mantenimiento de la oferta será del 5 % del total cotizado de la "
                "oferta.")
TOTAL = "96387689.50"


def located(text, *, file="poliza.pdf", page=2):
    return SimpleNamespace(
        text=text, page=page, document=SimpleNamespace(pk=1, file_name=file),
        span=(1, 0, len(text)))


def pair_with(requirement_text, *offer_texts, outcome="no_determinado", doubt="sin_dato"):
    return SimpleNamespace(
        combined=combine.Combined(outcome=outcome, doubt=doubt),
        text=SimpleNamespace(text=requirement_text, opening=None), requirement=0,
        datos=[located(t) for t in offer_texts], groups=[])


def portal_total(offer, portal, total=TOTAL, currency="ARS"):
    return pm.PortalOfferData.objects.create(
        offer=offer, cuit="30-00000000-0", currency=currency, total=Decimal(total), item=portal)


def apply(pair, offer):
    return rules.apply(pair, SimpleNamespace(offer=offer))


def test_the_calculation_rule_goes_after_unreadable_and_before_the_portal():
    """REQ-210: el lugar de la regla es el que fijan las definiciones compartidas de la 028: después de
    «no se pudo leer» y antes del Portal."""
    order = list(rules.RULES)
    assert order.index(calculations.rule) == order.index(portal_facts.rule) - 1
    assert order[order.index(calculations.rule) - 1].__module__.endswith("unreadable")


# --- Tipo 1: porcentaje de la garantía sobre el total -----------------------------------------

def test_a_guarantee_that_is_the_percent_of_the_total_cumple_and_says_the_account(offer, portal):
    """REQ-210: el monto de la oferta es el 5 % del total del Portal; la explicación dice la cuenta con
    las cifras como están en el archivo, y la diferencia de un centavo de redondeo es cumplimiento
    (el 5 % exacto da 4.819.384,475)."""
    portal_total(offer, portal)
    pair = pair_with(PERCENT_TEXT, "La póliza asegura la suma de $ 4.819.384,48 a favor del organismo.")
    assert apply(pair, offer) == "cuenta_garantia_porcentaje"
    done = pair.combined
    assert done.outcome == "cumple"
    assert "4.819.384,48 es el 5 % de 96.387.689,50" in done.explanation
    cuenta = done.facts["cuenta"]
    assert cuenta["tipo"] == "porcentaje_garantia" and cuenta["resultado"] == "coincide"
    by_name = {f["nombre"]: f for f in cuenta["cifras"]}
    assert by_name["monto de la garantía"]["fuente"] == "oferta"
    assert by_name["monto de la garantía"]["literal"] == "4.819.384,48"
    assert "4.819.384,48" in by_name["monto de la garantía"]["cita"]["texto"]
    assert by_name["total ofertado"]["fuente"] == "portal"
    assert "96387689.50" in by_name["total ofertado"]["cita"]["text"]
    assert by_name["porcentaje de la garantía"]["fuente"] == "pliego"
    assert cuenta["operacion"] == "5 % de 96387689.50 = 4819384.475"
    assert done.facts["version_reglas"] == "reglas-v18" and done.facts["regla"] == cuenta_rule()
    assert done.citations and done.portal and done.question == ""
    assert combine.combined_problem(done) == ""


def cuenta_rule():
    return "cuenta_garantia_porcentaje"


def test_a_guarantee_that_is_not_the_percent_does_not_cumple(offer, portal):
    """REQ-210: un monto que no es el 5 % del total no cumple, con la cuenta y la diferencia."""
    portal_total(offer, portal)
    pair = pair_with(PERCENT_TEXT, "Suma asegurada: $ 4.000.000,00.")
    apply(pair, offer)
    done = pair.combined
    assert done.outcome == "no_cumple"
    assert "4.000.000,00 no es el 5 % de 96.387.689,50" in done.explanation
    assert "4.819.384,48" in done.explanation
    assert done.facts["cuenta"]["resultado"] == "difiere"
    assert combine.combined_problem(done) == ""


def test_the_premium_close_to_the_insured_amount_is_not_the_guarantee(offer, portal):
    """REQ-210 (error real: el sistema comparó el premio de una póliza con el 5 % del total): con el
    monto asegurado y el premio en el mismo texto, solo el asegurado es la garantía."""
    portal_total(offer, portal)
    text = "Monto asegurado: $ 4.819.384,48; Premio: $ 4.819.384,00. Sellado: $ 48.193,84."
    pair = pair_with(PERCENT_TEXT, text)
    apply(pair, offer)
    figure = {f["nombre"]: f for f in pair.combined.facts["cuenta"]["cifras"]}["monto de la garantía"]
    assert pair.combined.outcome == "cumple" and figure["literal"] == "4.819.384,48"


def test_a_premium_alone_is_not_the_amount_and_nothing_is_calculated(offer, portal):
    """REQ-210: si la única cifra del texto es el premio (igual al 5 %), no se calcula: sin determinar
    y la explicación dice que falta el monto de la garantía y por qué."""
    portal_total(offer, portal)
    pair = pair_with(PERCENT_TEXT, "Premio de la póliza: $ 4.819.384,48.")
    apply(pair, offer)
    done = pair.combined
    assert done.outcome == "no_determinado" and done.ask and done.question
    assert "falta el monto de la garantía" in done.explanation
    assert "prima, premio" in done.explanation
    assert done.facts["cuenta"]["resultado"] == "no_se_calculo"
    assert "monto de la garantía" in done.facts["cuenta"]["faltante"]
    assert combine.combined_problem(done) == ""


def test_policy_numbers_years_and_clause_numbers_are_not_amounts(offer, portal):
    """REQ-210: el número de póliza, el año, el de expediente y el de cláusula no son montos."""
    portal_total(offer, portal)
    text = ("Póliza N° 12.345.678, expediente EX-2026-00.123.456, emitida en 2026 conforme la "
            "cláusula 11.10 por la suma de $ 4.819.384,48.")
    pair = pair_with(PERCENT_TEXT, text)
    apply(pair, offer)
    assert pair.combined.outcome == "cumple"
    assert pair.combined.facts["cuenta"]["cifras"][-1]["literal"] == "4.819.384,48"
    only = pair_with(PERCENT_TEXT, "Póliza N° 12.345.678, expediente 2026, cláusula 11.10.")
    apply(only, offer)
    assert only.combined.outcome == "no_determinado"
    assert "falta el monto de la garantía" in only.combined.explanation


def test_more_than_one_amount_is_not_chosen(offer, portal):
    """REQ-210: dos montos posibles para la garantía: el sistema no elige uno."""
    portal_total(offer, portal)
    pair = pair_with(PERCENT_TEXT, "Suma asegurada $ 4.819.384,48.", "Suma asegurada $ 9.000.000,00.")
    apply(pair, offer)
    assert pair.combined.outcome == "no_determinado"
    assert "más de un monto" in pair.combined.explanation


def test_a_missing_total_is_named(offer):
    """REQ-210: sin el total del Portal no se calcula y la explicación dice cuál cifra falta."""
    pair = pair_with(PERCENT_TEXT, "Suma asegurada $ 4.819.384,48.")
    apply(pair, offer)
    done = pair.combined
    assert done.outcome == "no_determinado"
    assert "falta el total ofertado" in done.explanation
    assert [f["nombre"] for f in done.facts["cuenta"]["cifras"]] == [
        "porcentaje de la garantía", "monto de la garantía"]


def test_different_currencies_are_not_converted(offer, portal):
    """REQ-210: el monto en dólares contra un total en pesos no se calcula, y dice por qué."""
    portal_total(offer, portal)
    pair = pair_with(PERCENT_TEXT, "Suma asegurada USD 4.819.384,48.")
    apply(pair, offer)
    assert pair.combined.outcome == "no_determinado"
    assert "monedas distintas" in pair.combined.explanation


def test_a_guarantee_that_is_a_portal_datum_is_left_to_the_portal(offer, portal):
    """REQ-210: la garantía que informa el Portal la compara `portal_facts`, no esta regla."""
    data = portal_total(offer, portal)
    pm.PortalGuarantee.objects.create(
        offer_data=data, guarantee_type="Garantía de mantenimiento de oferta",
        guarantee_form="Póliza de caución", amount=Decimal("4819384.48"), item=portal)
    pair = pair_with(PERCENT_TEXT, "Suma asegurada $ 4.819.384,48.")
    assert calculations.rule(pair, SimpleNamespace(offer=offer)) is None
    assert apply(pair, offer) == "portal_cumple"


def test_a_requirement_with_another_base_or_a_limit_is_not_calculated(offer, portal):
    """REQ-210: el porcentaje sobre otra base, o un mínimo, no es el tipo 1: sigue como hoy."""
    portal_total(offer, portal)
    for text in ("La garantía de mantenimiento será del 5 % del monto del presupuesto oficial.",
                 "La garantía de mantenimiento de la oferta no será inferior al 5 % del total "
                 "cotizado de la oferta."):
        pair = pair_with(text, "Suma asegurada $ 4.819.384,48.")
        assert calculations.rule(pair, SimpleNamespace(offer=offer)) is None


def test_the_literal_amounts_match_the_portal_reader():
    """REQ-210: el lector de montos con su literal da los mismos valores que `portal_facts.amounts`
    sobre un texto sin números de póliza (no inventa ni pierde cifras)."""
    text = "Suma asegurada $ 4.819.384,48; premio $ 125.000,00; cláusula 11.10; plazo de 30 días."
    mine = [v for _, v, other, _ in calculations.read_amounts(text) if not other]
    assert mine == portal_facts.amounts(text, without_other_concepts=True)


# --- Tipo 2: tope en módulos del pagaré --------------------------------------------------------

MODULES_TEXT = ("El pagaré a la vista no podrá superar los 260 módulos, con un valor del módulo de "
                "$ 1.500,00.")


def test_a_promissory_note_within_the_module_cap_cumple(offer):
    """REQ-210: 260 módulos de 1.500,00 son 390.000,00; un pagaré de 300.000,00 está dentro."""
    pair = pair_with(MODULES_TEXT, "Pagaré a la vista por la suma de $ 300.000,00.")
    assert apply(pair, offer) == "cuenta_pagare_modulos"
    done = pair.combined
    assert done.outcome == "cumple"
    assert "260 módulos de 1.500,00 (390.000,00)" in done.explanation
    assert "260 x 1.500,00 es 390.000,00" in done.explanation
    cuenta = done.facts["cuenta"]
    assert cuenta["tipo"] == "tope_modulos_pagare" and cuenta["resultado"] == "coincide"
    assert {f["nombre"]: f["fuente"] for f in cuenta["cifras"]} == {
        "cantidad de módulos del tope": "pliego", "valor del módulo": "pliego",
        "monto del pagaré": "oferta"}
    assert combine.combined_problem(done) == ""


def test_a_promissory_note_over_the_module_cap_does_not_cumple(offer):
    """REQ-210: un pagaré de 400.000,00 supera el tope de 390.000,00."""
    pair = pair_with(MODULES_TEXT, "Pagaré a la vista por la suma de $ 400.000,00.")
    apply(pair, offer)
    done = pair.combined
    assert done.outcome == "no_cumple"
    assert "supera el tope de 260 módulos de 1.500,00 (390.000,00) en 10.000,00" in done.explanation
    assert combine.combined_problem(done) == ""


def test_without_a_cited_module_value_nothing_is_calculated(offer):
    """REQ-210 (`[A CONFIRMAR]` del plan): si el valor del módulo no está en el texto del pliego, no
    se calcula y la explicación dice que falta el valor del módulo."""
    pair = pair_with("El pagaré a la vista no podrá superar los 260 módulos.",
                     "Pagaré a la vista por la suma de $ 300.000,00.")
    apply(pair, offer)
    done = pair.combined
    assert done.outcome == "no_determinado" and done.question
    assert "falta el valor del módulo" in done.explanation
    assert done.facts["cuenta"]["resultado"] == "no_se_calculo"


def test_the_promissory_note_amount_missing_is_named(offer):
    """REQ-210: sin el monto del pagaré en los textos ubicados, falta esa cifra."""
    pair = pair_with(MODULES_TEXT, "Pagaré a la vista, firmado por el apoderado.")
    apply(pair, offer)
    assert pair.combined.outcome == "no_determinado"
    assert "falta el monto del pagaré" in pair.combined.explanation


def test_the_promissory_note_amount_comes_from_the_portal_when_it_has_it(offer, portal):
    """REQ-210: con una sola garantía en el Portal, el monto del pagaré sale de ahí, con su cita."""
    data = portal_total(offer, portal)
    pm.PortalGuarantee.objects.create(
        offer_data=data, guarantee_type="Garantía de mantenimiento de oferta",
        guarantee_form="Pagaré", amount=Decimal("300000.00"), item=portal)
    pair = pair_with(MODULES_TEXT)
    apply(pair, offer)
    done = pair.combined
    assert done.outcome == "cumple" and done.portal
    assert done.facts["cuenta"]["cifras"][-1]["fuente"] == "portal"


# --- Tipo 3: plazos en días --------------------------------------------------------------------

DAYS_TEXT = "El plazo de entrega será de 30 días corridos como máximo."


def test_a_delivery_within_the_maximum_days_cumple(offer):
    """REQ-210: 25 días corridos contra un máximo de 30 días corridos."""
    pair = pair_with(DAYS_TEXT, "La entrega se realizará en 25 días corridos desde la orden.")
    assert apply(pair, offer) == "cuenta_plazo_dias"
    done = pair.combined
    assert done.outcome == "cumple"
    assert "25 días corridos" in done.explanation and "máximo de 30 días corridos" in done.explanation
    cuenta = done.facts["cuenta"]
    assert cuenta["tipo"] == "plazo_en_dias" and cuenta["resultado"] == "coincide"
    assert [f["fuente"] for f in cuenta["cifras"]] == ["pliego", "oferta"]
    assert done.citations and combine.combined_problem(done) == ""


def test_a_delivery_over_the_maximum_days_does_not_cumple(offer):
    """REQ-210: 45 días corridos no respeta un máximo de 30."""
    pair = pair_with(DAYS_TEXT, "La entrega se realizará en 45 días corridos.")
    apply(pair, offer)
    assert pair.combined.outcome == "no_cumple"
    assert "no respeta el máximo de 30 días corridos" in pair.combined.explanation


def test_a_minimum_period_is_read_as_a_minimum(offer):
    """REQ-210: el mantenimiento de la oferta por 60 días como mínimo; 90 lo respeta y 30 no."""
    text = "El plazo mínimo de mantenimiento de la oferta es de 60 días corridos."
    good = pair_with(text, "Mantenemos la oferta por 90 días corridos.")
    apply(good, offer)
    bad = pair_with(text, "Mantenemos la oferta por 30 días corridos.")
    apply(bad, offer)
    assert (good.combined.outcome, bad.combined.outcome) == ("cumple", "no_cumple")


def test_calendar_days_against_business_days_are_not_converted(offer):
    """REQ-210: días corridos contra días hábiles no se convierten: no se calcula y se dice por qué."""
    pair = pair_with(DAYS_TEXT, "La entrega se realizará en 20 días hábiles.")
    apply(pair, offer)
    done = pair.combined
    assert done.outcome == "no_determinado"
    assert "unidades distintas, el sistema no las convierte" in done.explanation
    assert done.facts["cuenta"]["resultado"] == "no_se_calculo"
    assert combine.combined_problem(done) == ""


def test_a_period_whose_direction_is_unknown_is_not_concluded(offer):
    """REQ-210: sin saber si el plazo es máximo o mínimo y con cifras distintas no se concluye."""
    pair = pair_with("El plazo de la prestación es de 30 días corridos.", "Se ofrece 40 días corridos.")
    apply(pair, offer)
    assert pair.combined.outcome == "no_determinado"
    assert "máximo o un mínimo" in pair.combined.explanation


def test_without_an_offered_period_the_chain_goes_on_as_before(offer):
    """REQ-210: sin el plazo de la oferta en los textos citados (o con dos distintos) la regla no actúa:
    un plazo que la oferta no dice lo rige el pliego (cumple por ausencia, ADR-0058)."""
    for texts in (("La entrega se hará contra orden de compra.",),
                  ("Entrega en 20 días corridos.", "Entrega en 40 días corridos.")):
        pair = pair_with(DAYS_TEXT, *texts)
        assert calculations.rule(pair, SimpleNamespace(offer=offer)) is None


def test_a_requirement_of_no_type_follows_the_chain_as_before(offer):
    """REQ-210: un requisito que no es de ninguno de los tres tipos no lo toma la regla."""
    pair = pair_with("El oferente presentará el certificado de libre deuda.", "Certificado adjunto.")
    assert calculations.rule(pair, SimpleNamespace(offer=offer)) is None


def test_a_premium_is_not_the_guarantee_even_when_the_reading_concluded_cumple(offer, portal):
    """REQ-210 (error real): la lectura concluyó «cumple» comparando el premio con el 5 %; con solo el
    premio en los textos citados, la regla lo deja sin determinar y dice que falta el monto."""
    portal_total(offer, portal)
    pair = pair_with(PERCENT_TEXT, "Premio de la póliza: $ 4.819.384,48.", outcome="cumple", doubt="")
    assert apply(pair, offer) == "cuenta_garantia_porcentaje"
    assert pair.combined.outcome == "no_determinado"
    assert "falta el monto de la garantía" in pair.combined.explanation


def test_a_missing_figure_does_not_override_what_the_reading_already_decided(offer, portal):
    """REQ-210: sin el monto en los textos citados, una conclusión de la lectura o una duda de otra
    causa (lectura incompleta) no se pisan: la cadena sigue como hoy."""
    portal_total(offer, portal)
    for outcome, doubt in (("cumple", ""), ("no_determinado", "lectura_incompleta"),
                           ("no_determinado", "sin_cita")):
        pair = pair_with(PERCENT_TEXT, "La póliza se adjunta.", outcome=outcome, doubt=doubt)
        assert calculations.rule(pair, SimpleNamespace(offer=offer)) is None
