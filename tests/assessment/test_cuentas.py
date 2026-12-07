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


@pytest.fixture
def days_on(monkeypatch):
    """El tipo de plazos está apagado por omisión (`ACTIVE_TYPES`): estos tests lo activan para seguir
    protegiendo su código hasta que se reactive."""
    monkeypatch.setattr(calculations, "ACTIVE_TYPES", (*calculations.ACTIVE_TYPES, calculations.TYPE_DAYS))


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
    assert done.facts["version_reglas"] == "reglas-v20" and done.facts["regla"] == cuenta_rule()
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
            "cláusula 11.10: la aseguradora garantiza la suma de $ 4.819.384,48.")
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
    assert "más de un importe" in pair.combined.explanation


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
    mine = [a.value for a in calculations.read_amounts(text) if not a.other]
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


@pytest.mark.usefixtures("days_on")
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


@pytest.mark.usefixtures("days_on")
def test_a_delivery_over_the_maximum_days_does_not_cumple(offer):
    """REQ-210: 45 días corridos no respeta un máximo de 30."""
    pair = pair_with(DAYS_TEXT, "La entrega se realizará en 45 días corridos.")
    apply(pair, offer)
    assert pair.combined.outcome == "no_cumple"
    assert "no respeta el máximo de 30 días corridos" in pair.combined.explanation


@pytest.mark.usefixtures("days_on")
def test_a_minimum_period_is_read_as_a_minimum(offer):
    """REQ-210: el mantenimiento de la oferta por 60 días como mínimo; 90 lo respeta y 30 no."""
    text = "El plazo de mantenimiento de la oferta no será menor a 60 días corridos."
    good = pair_with(text, "Mantenemos la oferta por 90 días corridos.")
    apply(good, offer)
    bad = pair_with(text, "Mantenemos la oferta por 30 días corridos.")
    apply(bad, offer)
    assert (good.combined.outcome, bad.combined.outcome) == ("cumple", "no_cumple")


@pytest.mark.usefixtures("days_on")
def test_calendar_days_against_business_days_are_not_converted(offer):
    """REQ-210: días corridos contra días hábiles no se convierten: no se calcula y se dice por qué."""
    pair = pair_with(DAYS_TEXT, "La entrega se realizará en 20 días hábiles.")
    apply(pair, offer)
    done = pair.combined
    assert done.outcome == "no_determinado"
    assert "unidades distintas, el sistema no las convierte" in done.explanation
    assert done.facts["cuenta"]["resultado"] == "no_se_calculo"
    assert combine.combined_problem(done) == ""


@pytest.mark.usefixtures("days_on")
def test_a_period_whose_direction_is_unknown_is_not_concluded(offer):
    """REQ-210: sin saber si el plazo es máximo o mínimo y con cifras distintas no se concluye."""
    pair = pair_with("El plazo de entrega es de 30 días corridos.",
                     "La entrega se ofrece en 40 días corridos.")
    apply(pair, offer)
    assert pair.combined.outcome == "no_determinado"
    assert "máximo o un mínimo" in pair.combined.explanation


@pytest.mark.usefixtures("days_on")
def test_without_an_offered_period_the_chain_goes_on_as_before(offer):
    """REQ-210: sin el plazo de la oferta en los textos citados la regla no actúa: un plazo que la
    oferta no dice lo rige el pliego (cumple por ausencia, ADR-0058)."""
    pair = pair_with(DAYS_TEXT, "La entrega se hará contra orden de compra.")
    assert calculations.rule(pair, SimpleNamespace(offer=offer)) is None
    assert "cuenta" not in pair.combined.facts


@pytest.mark.usefixtures("days_on")
def test_two_different_periods_of_the_same_concept_are_not_chosen(offer):
    """REQ-210: dos plazos distintos del mismo concepto: no se calcula y lo dice."""
    pair = pair_with(DAYS_TEXT, "Entrega en 20 días corridos.", "Entrega en 40 días corridos.")
    apply(pair, offer)
    assert pair.combined.outcome == "no_determinado"
    assert "más de un plazo" in pair.combined.explanation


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


# --- T-391, segunda vuelta: identificación positiva de las cifras (hallazgos 1 a 9 de la verificación) --

def run(requirement, offer, *texts, outcome="no_determinado", doubt="sin_dato"):
    pair = pair_with(requirement, *texts, outcome=outcome, doubt=doubt)
    apply(pair, offer)
    return pair.combined


GOOD_FIGURE = [
    # (caso, texto de la oferta)
    ("p01", "Suma asegurada: $ 4.819.384,48; Prima: $ 52.000,00; Premio: $ 60.000,00; "
            "Sellado: $ 1.200,00; Impuestos: $ 3.000,00."),
    ("p02", "Suma asegurada: $ 4.819.384,48. Deducible: $ 100.000,00."),
    ("p03", "Suma asegurada: $ 4.819.384,48. Total a pagar: $ 63.000,00."),
    ("p05", "Suma asegurada: pesos cuatro millones ochocientos diecinueve mil trescientos ochenta y "
            "cuatro con 48/100 ($ 4.819.384,48)."),
    ("p10", "Suma asegurada: 4819384,48 pesos."),
    ("p11", "Suma asegurada: ARS 4.819.384,48."),
    ("p15", "Póliza Nº 1.234.567; suma asegurada $ 4.819.384,48."),
    ("p29", "Suma asegurada $ 4.819.384,48; capital asegurado $ 4.819.384,48."),
    ("q08", "Monto asegurado: $ 4.819.384,48, equivalente al 5 % del total."),
    ("fechas", "Emitida el 15/12/2026, CUIT 30-71234567-9, teléfono (011) 4343-5678. Monto de la "
               "garantía: $ 4.819.384,48."),
]


@pytest.mark.parametrize("case,text", GOOD_FIGURE, ids=[c for c, _ in GOOD_FIGURE])
def test_a_labelled_guarantee_amount_is_the_one_taken(offer, portal, case, text):
    """REQ-210: los casos que ya salían bien siguen bien: la cifra con rótulo de garantía se toma y las
    de prima, premio, sellado, impuestos, deducible o total a pagar, no."""
    portal_total(offer, portal)
    done = run(PERCENT_TEXT, offer, text)
    assert done.outcome == "cumple", done.explanation
    taken = {f["nombre"]: f for f in done.facts["cuenta"]["cifras"]}["monto de la garantía"]
    assert taken["literal"] in ("4.819.384,48", "4819384,48")


def test_two_policies_with_the_same_sum_are_one_amount(offer, portal):
    """REQ-210 (p06): dos pólizas con la misma suma son un solo valor."""
    portal_total(offer, portal)
    done = run(PERCENT_TEXT, offer, "Póliza 1: suma asegurada $ 4.819.384,48.",
               "Póliza 2: suma asegurada $ 4.819.384,48.")
    assert done.outcome == "cumple"


NOT_A_GUARANTEE = [
    # (caso, texto de la oferta, ¿hay solo importes de otro concepto?)
    ("p04", "Premio total: $ 4.819.384,48.", True),
    ("p13", "La garantía equivale al 5 % de la oferta de $ 96.387.689,50.", False),
    ("p14", "Póliza de Caución Nº 1.234.567 emitida por Aseguradora SA.", False),
    ("p18", "Se ofrecen 1.500 unidades según artículo 18.", False),
    ("p20", "Cuota del seguro: $ 52.000,00.", True),
    ("p21", "Costo del seguro $ 52.000,00.", True),
    ("p22", "Importe a abonar: $ 63.000,00.", True),
    ("p30", "Prima total $ 52.000,00.", True),
    ("p31", "Gastos administrativos $ 5.000,00.", True),
    ("p32", "Franquicia $ 5.000,00.", True),
    ("q01", "Resolución General 4.000.", False),
    ("q02", "Ley de Mipymes 25.300.", False),
    ("q03", "Decreto 1.030/2016, art. 1.109.", False),
    ("q05", "Nº 12.345.678.", False),
    ("q10", "Suma asegurada $ 4,8 millones.", False),
    ("garantia-y-premio", "Suma asegurada y premio: $ 52.000,00.", True),
]


@pytest.mark.parametrize("case,text,other", NOT_A_GUARANTEE, ids=[c for c, _, _ in NOT_A_GUARANTEE])
def test_a_figure_without_a_positive_label_is_not_the_guarantee(offer, portal, case, text, other):
    """REQ-210 (hallazgos 1 y 5): una cifra sin rótulo de garantía (el premio y la prima aunque digan
    «total», la cuota, el costo, el total ofertado, números de póliza, de norma o de artículo,
    cantidades, magnitudes) no es el monto: no se calcula y el punto dice que falta."""
    portal_total(offer, portal)
    done = run(PERCENT_TEXT, offer, text)
    assert done.outcome == "no_determinado" and done.facts["cuenta"]["resultado"] == "no_se_calculo"
    assert "falta el monto de la garantía" in done.explanation
    # Con la lectura ya concluida: si solo hay importes de otro concepto, el sistema no deja pasar un
    # «cumple» que pudo salir del premio; si no, el resultado de la lectura queda y se guarda la huella.
    kept = run(PERCENT_TEXT, offer, text, outcome="cumple", doubt="")
    if other:
        assert kept.outcome == "no_determinado"
    else:
        assert kept.outcome == "cumple" and kept.facts["cuenta"]["resultado"] == "no_se_calculo"
        assert "falta el monto de la garantía" in kept.facts["cuenta"]["faltante"]


def test_two_labelled_amounts_with_different_values_are_not_chosen(offer, portal):
    """REQ-210 (p07, p08, p09): dos importes con rótulo de garantía y valores distintos (dos pólizas, un
    endoso, otro proceso): no se calcula y lo dice; con la lectura en «cumple», su resultado queda con
    la huella de que la cuenta no se hizo."""
    portal_total(offer, portal)
    texts = ("Suma asegurada $ 4.819.384,48.", "Suma asegurada $ 9.000.000,00.")
    done = run(PERCENT_TEXT, offer, *texts)
    assert done.outcome == "no_determinado" and "más de un importe" in done.explanation
    kept = run(PERCENT_TEXT, offer, *texts, outcome="cumple", doubt="")
    assert kept.outcome == "cumple"
    assert kept.facts["cuenta"]["resultado"] == "no_se_calculo"
    assert "más de un importe" in kept.facts["cuenta"]["faltante"]


def test_when_the_rule_cannot_calculate_the_chain_goes_on_with_the_trace(offer, portal):
    """REQ-210 (hallazgo 6): sobre una lectura que ya concluyó, la regla no devuelve resultado (la cadena
    sigue como hoy), pero deja `facts["cuenta"]` en el par para que la pantalla diga que no hubo cuenta."""
    portal_total(offer, portal)
    pair = pair_with(PERCENT_TEXT, "Se adjunta la póliza.", outcome="cumple", doubt="")
    assert calculations.rule(pair, SimpleNamespace(offer=offer)) is None
    assert pair.combined.outcome == "cumple"
    assert pair.combined.facts["cuenta"]["resultado"] == "no_se_calculo"


def test_the_total_is_not_taken_as_the_guarantee_even_with_a_guarantee_label(offer, portal):
    """REQ-210 (p13): un importe igual al total ofertado no es la garantía."""
    portal_total(offer, portal)
    done = run(PERCENT_TEXT, offer, "Garantía por la suma de $ 96.387.689,50.")
    assert done.outcome == "no_determinado" and "total ofertado" in done.explanation


@pytest.mark.parametrize("amount,outcome", [
    ("5.000,00", "cumple"), ("5.000,01", "cumple"), ("4.999,99", "cumple"),
    ("5.000,02", "no_cumple"), ("4.999,98", "no_cumple")])
def test_the_tolerance_is_exactly_one_cent(offer, portal, amount, outcome):
    """REQ-210: con total de 100.000,00 el 5 % es 5.000,00; hasta un centavo cumple, dos no."""
    portal_total(offer, portal, total="100000.00")
    done = run(PERCENT_TEXT, offer, f"Suma asegurada: $ {amount}.")
    assert done.outcome == outcome


def test_the_requirement_cite_has_the_figure_when_the_clause_is_long(offer, portal):
    """REQ-210 (hallazgo 8): el recorte de la cita del pliego se arma alrededor de la cifra."""
    portal_total(offer, portal)
    long_text = ("Las ofertas deberán presentarse en la forma y en los plazos que fija este pliego, con "
                 "la documentación completa, firmada en todas sus hojas por el representante legal, y "
                 "acompañada de las constancias que acrediten la personería de quien firma. " * 2
                 + PERCENT_TEXT.replace("será del 5 %", "será, a todo evento y sin excepción, del 5 %")
                 + " Cualquier otra condición accesoria se resolverá según la normativa aplicable "
                 "y las circulares que se emitan durante el proceso de contratación respectivo.")
    assert len(long_text) > 600
    done = run(long_text, offer, "Suma asegurada: $ 4.819.384,48.")
    cite = {f["nombre"]: f for f in done.facts["cuenta"]["cifras"]}["porcentaje de la garantía"]["cita"]
    assert "5 %" in cite["texto"] and len(cite["texto"]) <= calculations.CLIP + 4


# --- Tope en módulos: forma de garantía y dirección --------------------------------------------

@pytest.mark.parametrize("amount,outcome", [
    ("390.000,00", "cumple"), ("390.000,01", "no_cumple"), ("389.999,99", "cumple")])
def test_the_promissory_note_equal_to_the_cap_is_inside(offer, amount, outcome):
    """REQ-210: el tope es «menor o igual»: 390.000,00 cumple y un centavo más no."""
    done = run(MODULES_TEXT, offer, f"Pagaré a la vista por la suma de $ {amount}.")
    assert done.outcome == outcome


@pytest.mark.parametrize("text", [
    "El pagaré será de al menos 260 módulos, con un valor del módulo de $ 1.500,00. La garantía rige "
    "hasta la adjudicación.",
    "El pagaré no será inferior a 260 módulos, con un valor del módulo de $ 1.500,00. Vigente hasta "
    "el acto de apertura."])
def test_a_minimum_of_modules_is_not_a_cap(offer, text):
    """REQ-210 (hallazgo 4): «al menos N módulos» es un mínimo y un «hasta» de otra frase no lo vuelve
    tope: no se calcula."""
    done = run(text, offer, "Pagaré a la vista por la suma de $ 100.000,00.")
    assert done.outcome == "no_determinado" and "mínimo" in done.explanation
    kept = run(text, offer, "Pagaré a la vista por la suma de $ 100.000,00.", outcome="cumple",
               doubt="")
    assert kept.outcome == "cumple" and kept.facts["cuenta"]["resultado"] == "no_se_calculo"


def test_a_policy_is_not_compared_with_the_promissory_note_cap(offer):
    """REQ-210 (hallazgo 4): una póliza de caución no se compara contra el tope del pagaré."""
    done = run(MODULES_TEXT, offer, "Póliza de caución por la suma de $ 100.000,00.")
    assert done.outcome == "no_determinado" and "falta el monto del pagaré" in done.explanation


def test_the_portal_guarantee_is_used_only_when_it_is_a_promissory_note(offer, portal):
    """REQ-210 (hallazgo 7): la póliza del Portal no es el monto del pagaré; se lee el texto de la oferta."""
    data = portal_total(offer, portal)
    pm.PortalGuarantee.objects.create(
        offer_data=data, guarantee_type="Garantía de mantenimiento de oferta",
        guarantee_form="Póliza de caución", amount=Decimal("1000.00"), item=portal)
    done = run(MODULES_TEXT, offer, "Pagaré a la vista por la suma de $ 400.000,00.")
    assert done.outcome == "no_cumple"
    assert done.facts["cuenta"]["cifras"][-1]["fuente"] == "oferta"


# --- Plazos: dirección explícita y concepto ----------------------------------------------------

@pytest.mark.usefixtures("days_on")
@pytest.mark.parametrize("requirement,offered,outcome", [
    ("El plazo de entrega no será menor a 30 días corridos.", "20", "no_cumple"),
    ("El plazo de entrega no será menor a 30 días corridos.", "40", "cumple"),
    ("El plazo de entrega no podrá ser inferior a 30 días corridos.", "20", "no_cumple"),
    ("El plazo de entrega será de hasta 30 días corridos.", "20", "cumple"),
    ("La entrega se hará dentro de los 30 días corridos.", "45", "no_cumple"),
    ("El plazo de entrega no podrá exceder 30 días corridos.", "45", "no_cumple"),
    ("El plazo de entrega será de al menos 30 días corridos.", "20", "no_cumple"),
])
def test_the_direction_comes_only_from_an_explicit_expression(offer, requirement, offered, outcome):
    """REQ-210 (hallazgo 2): «no será menor a» o «no podrá ser inferior a» son mínimos aunque diga
    «plazo de entrega»; «hasta», «dentro de los» y «no podrá exceder» son máximos."""
    done = run(requirement, offer, f"La entrega se realizará en {offered} días corridos.")
    assert done.outcome == outcome


@pytest.mark.usefixtures("days_on")
def test_delivery_alone_is_not_a_maximum(offer):
    """REQ-210 (hallazgo 2): «plazo de entrega» sin expresión de máximo o mínimo y cifras distintas: no se
    calcula."""
    text = "El plazo de entrega será de 30 días corridos."
    done = run(text, offer, "La entrega se realizará en 20 días corridos.")
    assert done.outcome == "no_determinado" and "máximo o" in done.explanation
    kept = run(text, offer, "La entrega se realizará en 20 días corridos.", outcome="cumple", doubt="")
    assert kept.outcome == "cumple" and kept.facts["cuenta"]["resultado"] == "no_se_calculo"


@pytest.mark.usefixtures("days_on")
@pytest.mark.parametrize("requirement,offer_text", [
    ("El plazo para presentar la garantía es de 5 días hábiles.", "Entrega en 5 días hábiles."),
    ("El plazo de entrega será de 30 días corridos como máximo.", "Validez de la oferta: 60 días corridos."),
    ("El plazo de entrega será de 30 días corridos como máximo.", "Pago a 30 días corridos."),
])
def test_a_period_of_another_concept_is_not_a_candidate(offer, requirement, offer_text):
    """REQ-210 (hallazgo 3): el «N días» de la oferta cuenta solo si nombra el mismo concepto."""
    pair = pair_with(requirement, offer_text)
    assert calculations.rule(pair, SimpleNamespace(offer=offer)) is None
    assert pair.combined.outcome == "no_determinado" and "cuenta" not in pair.combined.facts


# --- T-391, tercera vuelta: plazos con sujeto exacto; clase de garantía; palabra detrás del importe ----

MORE_NOT_A_GUARANTEE = [
    # (caso, texto de la oferta, ¿solo importes de otro concepto?)
    ("n07", "Garantía de cumplimiento de contrato: $ 9.638.768,95.", False),
    ("n09", "Suma asegurada: premio $ 52.000,00.", True),
    ("n10", "Suma asegurada de la póliza emitida por la aseguradora a favor del organismo contratante en "
            "el marco del presente proceso de compra: $ 4.819.384,48.", False),
    ("n24", "Suma asegurada: ver anexo 3. Premio: $ 52.000,00.", True),
    ("n25", "Garantía: importe a abonar $ 52.000,00.", True),
    ("n26", "Garantía de la oferta presentada: $ 52.000,00 (costo).", True),
    ("n27", "Garantía de la oferta mediante póliza por $ 52.000,00 de premio.", True),
]


@pytest.mark.parametrize("case,text,other", MORE_NOT_A_GUARANTEE,
                         ids=[c for c, _, _ in MORE_NOT_A_GUARANTEE])
def test_a_label_of_another_class_or_a_word_behind_the_amount_is_not_the_guarantee(
        offer, portal, case, text, other):
    """REQ-210 (n07, n26, n27 y n09, n10, n24, n25): un rótulo que nombra otra clase de garantía (de
    cumplimiento de contrato), una palabra de otro concepto detrás del importe («de premio», «(costo)»),
    entre el rótulo y el importe o un rótulo a más de 40 caracteres no hacen del importe la garantía."""
    portal_total(offer, portal)
    done = run(PERCENT_TEXT, offer, text)
    assert done.outcome == "no_determinado" and "falta el monto de la garantía" in done.explanation
    kept = run(PERCENT_TEXT, offer, text, outcome="cumple", doubt="")
    assert kept.outcome == ("no_determinado" if other else "cumple")
    assert kept.facts["cuenta"]["resultado"] == "no_se_calculo"


def test_a_generic_label_is_still_valid_and_the_next_label_is_not_a_descriptor(offer, portal):
    """REQ-210 (n02): «suma asegurada» sin clase vale; «Premio $ …» a continuación es el rótulo del
    importe siguiente, no una palabra que describa el primero."""
    portal_total(offer, portal)
    done = run(PERCENT_TEXT, offer, "Suma asegurada $ 4.819.384,48 Premio $ 52.000,00")
    assert done.outcome == "cumple"


DAYS_CASES = [
    # (caso, requisito, texto de la oferta)
    ("e02", "La garantía de mantenimiento de oferta tendrá una vigencia de 365 días corridos.",
     "Garantía técnica de los bienes: 365 días corridos."),
    ("e02b", "La garantía de mantenimiento de oferta tendrá una vigencia de al menos 60 días corridos.",
     "Garantía técnica de los bienes: 365 días corridos."),
    ("f04", "La garantía técnica será de 365 días corridos como mínimo.",
     "Garantía de mantenimiento de oferta: 60 días corridos."),
    ("e05", "Las ofertas se presentarán dentro de 5 días corridos.",
     "Presentamos la garantía en 5 días corridos."),
    ("e05b", "Las ofertas se presentarán dentro de 5 días corridos.",
     "Presentamos la garantía en 9 días corridos."),
    ("f05", "El plazo para la firma del contrato será de 5 días corridos como máximo.",
     "La firma ofrece entrega en 9 días corridos."),
    ("f06", "Presentar la garantía de cumplimiento dentro de 5 días corridos de la orden de compra.",
     "Entrega en 12 días corridos tras la orden de compra."),
    ("f07", "La entrega se hará dentro de 30 días corridos de la orden de compra.",
     "Pago a 60 días corridos desde la orden de compra."),
    ("f08", "La impugnación se presentará dentro de 3 días corridos de la notificación.",
     "La notificación de la adjudicación se hará en 10 días corridos."),
    ("f01", "Plazo mínimo de entrega 30 días corridos, no mayor a 60 días corridos.",
     "Entrega en 70 días corridos."),
    ("rango", "La entrega será entre 10 y 30 días corridos.", "Entrega en 30 días corridos."),
    ("vigencia-de-la-garantia", "El plazo de mantenimiento de la oferta no será menor a 60 días corridos.",
     "La garantía de mantenimiento de oferta tendrá vigencia de 30 días corridos."),
    ("dos-sujetos", "El plazo de entrega será de 30 días corridos como máximo.",
     "Mantenemos la oferta y la entrega en 20 días corridos."),
    ("dos-cifras", "El plazo de entrega será de 30 días corridos como máximo.",
     "Entrega en 20 días corridos, o en 25 días corridos con pago anticipado."),
    ("pago-contra-entrega", "El plazo de entrega será de 30 días corridos.", "Pago a 30 días corridos."),
    ("e07", "El plazo será de 30 días corridos.", "Entrega en 30 días corridos."),
]


@pytest.mark.usefixtures("days_on")
@pytest.mark.parametrize("case,requirement,offer_text", DAYS_CASES, ids=[c for c, _, _ in DAYS_CASES])
def test_a_period_of_another_subject_is_never_calculated(offer, case, requirement, offer_text):
    """REQ-210: solo se calculan dos sujetos (entrega y mantenimiento de la oferta), con la frase del
    sujeto pegada a la única cifra de días de su oración, en el requisito y en la oferta y del mismo
    sujeto. Garantía técnica, presentación, firma del contrato, orden de compra, notificación, vigencia
    de la garantía, rangos, dos cifras en una oración y dos sujetos no se calculan: la regla no actúa."""
    pair = pair_with(requirement, offer_text)
    assert calculations.rule(pair, SimpleNamespace(offer=offer)) is None
    assert pair.combined.outcome == "no_determinado" and "cuenta" not in pair.combined.facts


@pytest.mark.usefixtures("days_on")
def test_two_direction_expressions_in_the_requirement_are_not_calculated(offer):
    """REQ-210 (f03): «entre un mínimo de 10 y un máximo de 30 días» trae dos expresiones de dirección:
    no se calcula, ni siquiera con cifras iguales."""
    text = "El plazo de entrega será de un mínimo de 10 y un máximo de 30 días corridos."
    for offered in ("5", "30"):
        done = run(text, offer, f"Entrega en {offered} días corridos.")
        assert done.outcome == "no_determinado" and "máximo o" in done.explanation


@pytest.mark.usefixtures("days_on")
@pytest.mark.parametrize("offered,outcome", [("10 (diez)", "cumple"), ("20 (veinte)", "no_cumple")])
def test_the_period_with_the_number_in_letters_is_read(offer, offered, outcome):
    """REQ-210: «plazo máximo de entrega de 15 días corridos» contra «Plazo de entrega: 10 (diez) días
    corridos» cumple y contra «20 (veinte)» no cumple."""
    done = run("El plazo máximo de entrega será de 15 días corridos.", offer,
               f"Plazo de entrega: {offered} días corridos.")
    assert done.outcome == outcome
    assert [f["fuente"] for f in done.facts["cuenta"]["cifras"]] == ["pliego", "oferta"]


@pytest.mark.usefixtures("days_on")
def test_the_same_subject_is_calculated_and_equal_figures_without_direction_cumple(offer):
    """REQ-210 (decisión C): cifras iguales sin dirección cumplen solo con el mismo sujeto exacto."""
    same = run("El plazo de entrega será de 30 días corridos.", offer, "Plazo de entrega: 30 días corridos.")
    assert same.outcome == "cumple"
    other = pair_with("El plazo de entrega será de 30 días corridos.", "Plazo de pago: 30 días corridos.")
    assert calculations.rule(other, SimpleNamespace(offer=offer)) is None


@pytest.mark.usefixtures("days_on")
@pytest.mark.parametrize("requirement,offer_text,outcome", [
    ("El plazo de mantenimiento de la oferta no será menor a 60 días corridos.",
     "Mantenemos la oferta por 90 días corridos.", "cumple"),
    ("La validez de la oferta no será menor a 60 días corridos.",
     "Validez de la oferta: 45 días corridos.", "no_cumple"),
    ("La vigencia de la oferta será de al menos 60 días corridos.",
     "Vigencia de la oferta: 60 días corridos.", "cumple"),
])
def test_the_offer_maintenance_period_is_a_subject(offer, requirement, offer_text, outcome):
    """REQ-210: mantenimiento, validez y vigencia de la oferta son el segundo sujeto."""
    assert run(requirement, offer, offer_text).outcome == outcome


# --- T-391, cuarta vuelta: plazos apagados; el calificativo de la garantía se reconoce, no se excluye --

PERIOD_REQUIREMENTS = [
    ("El plazo máximo de entrega será de 15 días corridos.", "Plazo de entrega: 10 (diez) días corridos."),
    ("El plazo máximo de entrega será de 15 días corridos.", "Plazo de entrega: 20 (veinte) días corridos."),
    ("El plazo de entrega será de 30 días corridos como máximo.", "La entrega se realizará en 25 días corridos."),
    ("El plazo de entrega no será menor a 30 días corridos.", "La entrega se realizará en 20 días corridos."),
    ("El plazo de mantenimiento de la oferta no será menor a 60 días corridos.",
     "Mantenemos la oferta por 90 días corridos."),
    ("La entrega de muestras será dentro de 5 días corridos.", "Entrega de los bienes en 20 días corridos."),
    ("El pedido mínimo por lote, con entrega en 30 días corridos.", "Entrega en 20 días corridos."),
    *[(requirement, offer_text) for _, requirement, offer_text in DAYS_CASES],
]


def test_the_period_type_is_off_by_default():
    """REQ-210 (decisión del Coordinador, 2026-12-06): los plazos en días no se calculan en esta feature;
    pasan a la lista de revisión (`verificacion/T-391.md`). Solo están activos el porcentaje de la
    garantía y el tope del pagaré."""
    assert calculations.ACTIVE_TYPES == (calculations.TYPE_PERCENT, calculations.TYPE_MODULES)
    assert calculations.TYPE_DAYS not in calculations.ACTIVE_TYPES


@pytest.mark.parametrize("requirement,offer_text", PERIOD_REQUIREMENTS)
@pytest.mark.parametrize("outcome,doubt", [("no_determinado", "sin_dato"), ("cumple", "")])
def test_a_period_requirement_is_not_touched_while_the_type_is_off(offer, requirement, offer_text,
                                                                    outcome, doubt):
    """REQ-210: con el tipo apagado la regla no concluye, no cambia el resultado de la lectura y no deja
    `facts["cuenta"]` ni `regla` en un requisito de plazo, con la lectura sin determinar o ya concluida."""
    pair = pair_with(requirement, offer_text, outcome=outcome, doubt=doubt)
    before = pair.combined
    assert apply(pair, offer) is None
    assert pair.combined is before and pair.combined.facts == {}


@pytest.mark.parametrize("label", [
    "Contragarantía por $ 1.000.000,00.",
    "Contragarantía: $ 1.000.000,00.",
    "Contra garantía por $ 1.000.000,00.",
    "Garantía del contrato por $ 9.638.768,95.",
    "Garantía de fiel cumplimiento por $ 9.638.768,95.",
    "Monto de la garantía de la impugnación: $ 52.000,00.",
    "Garantía de sustitución del fondo de reparo por $ 9.638.768,95.",
    "Garantía técnica por $ 9.638.768,95.",
    "Garantía de adjudicación por $ 9.638.768,95.",
    "Garantía de cumplimiento de contrato: $ 9.638.768,95.",
    "Garantía de cualquier otra clase por $ 9.638.768,95.",
])
def test_a_guarantee_qualifier_that_is_not_the_requested_one_is_not_a_candidate(offer, portal, label):
    """REQ-210 (hallazgo 3): para un requisito de mantenimiento de oferta, «garantía» con un calificativo
    que no se reconoce como el de la oferta no es candidata: «contragarantía» (también «contra garantía»),
    «del contrato», «de fiel cumplimiento», «de la impugnación», «de sustitución del fondo de reparo»,
    técnica, de adjudicación, de cumplimiento. No se calculó: sin determinar y, con la lectura ya
    concluida, el resultado queda con la huella `no_se_calculo`."""
    portal_total(offer, portal)
    done = run(PERCENT_TEXT, offer, label)
    assert done.outcome == "no_determinado" and "falta el monto de la garantía" in done.explanation
    kept = run(PERCENT_TEXT, offer, label, outcome="cumple", doubt="")
    assert kept.outcome == "cumple" and kept.facts["cuenta"]["resultado"] == "no_se_calculo"


@pytest.mark.parametrize("label", [
    "Garantía de oferta por $ 4.819.384,48.",
    "Garantía de la oferta por $ 4.819.384,48.",
    "Garantía de mantenimiento: $ 4.819.384,48.",
    "Garantía de mantenimiento de la oferta: $ 4.819.384,48.",
    "Garantía de mantenimiento de oferta mediante póliza por $ 4.819.384,48.",
    "Monto de la garantía: $ 4.819.384,48.",
    "Garantía por la suma de $ 4.819.384,48.",
    "Suma asegurada $ 4.819.384,48.",
])
def test_the_qualifier_of_the_requested_guarantee_and_the_bare_labels_are_valid(offer, portal, label):
    """REQ-210: «de oferta», «de mantenimiento (de la oferta)» y los rótulos sin calificativo valen."""
    portal_total(offer, portal)
    assert run(PERCENT_TEXT, offer, label).outcome == "cumple"


PERFORMANCE_TEXT = ("La garantía de mantenimiento de la oferta o de cumplimiento del contrato será del "
                    "5 % del total cotizado de la oferta.")


@pytest.mark.parametrize("label", [
    "Garantía de fiel cumplimiento por $ 4.819.384,48.",
    "Garantía de cumplimiento del contrato: $ 4.819.384,48.",
    "Garantía de cumplimiento de contrato: $ 4.819.384,48.",
    "Garantía del contrato por $ 4.819.384,48.",
    "Garantía de cumplimiento: $ 4.819.384,48.",
    "Garantía de la oferta por $ 4.819.384,48.",
    "Monto de la garantía de cumplimiento: $ 4.819.384,48.",
    "Suma asegurada de la póliza de cumplimiento $ 4.819.384,48.",
])
def test_the_performance_qualifiers_are_valid_when_the_requirement_names_them(offer, portal, label):
    """REQ-210: con un requisito que nombra el cumplimiento, sus calificativos valen."""
    portal_total(offer, portal)
    assert run(PERFORMANCE_TEXT, offer, label).outcome == "cumple"


@pytest.mark.parametrize("label", [
    "Contragarantía por $ 4.819.384,48.", "Contra garantía por $ 4.819.384,48.",
    "Garantía técnica por $ 4.819.384,48.", "Monto de la garantía de la impugnación: $ 4.819.384,48.",
    "Garantía de sustitución del fondo de reparo por $ 4.819.384,48.",
])
def test_a_counter_guarantee_never_matches_as_a_guarantee(offer, portal, label):
    """REQ-210: «contragarantía» nunca coincide como «garantía», ni con un requisito de cumplimiento."""
    portal_total(offer, portal)
    assert run(PERFORMANCE_TEXT, offer, label).outcome == "no_determinado"
