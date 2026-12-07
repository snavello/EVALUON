"""T-415, ajustes A4 y A6 de la regla del Portal (REQ-062; plan 004, «El Portal como fuente»; spec 028). Textos y
números inventados con la misma forma que los de la medición (P4); sin modelo.

A4. La falta de coincidencia con el Portal se mira contra todos los importes de los textos citados de la oferta (con
    o sin separador de miles) y no toma por importe un código, un CUIT, una fecha, un DNI ni un número de póliza.
A6. La garantía que el pliego pide individualizada ya está en el Portal con su tipo, su forma y su monto.
"""

from decimal import Decimal
from types import SimpleNamespace

import pytest

from evaluon.assessment import combine, portal_facts, rules
from evaluon.portal import models as pm
from tests.assessment.test_comite_t257 import condition, pair_with
from tests.assessment.test_ordering import portal  # noqa: F401 - `portal` es fixture
from tests.assessment.test_portal_facts import PER_LINE_REQ, line_quotes, located, pair_of, portal_data

pytestmark = pytest.mark.django_db

TOTAL_REQ = "Indicar el precio total de la oferta."
TABLE = ("Detalle de oferta por renglón\nRenglón | Código | Descripción | Cantidad | Precio Unitario | Precio Total\n"
         "1 | 3.1.4-1234.567890 | ALIMENTO PARA GATOS | 100 | $ 1.500,00 | $ 150.000,00 |\n"
         "2 | 3.1.4-1234.567890 | ALIMENTO PARA GATOS | 200 | $ 2.500,00 | $ 500.000,00 |\n"
         "Cantidad de alternativas presentadas: 2 Total Ofertado: $ 650000,00")

# --- A4: los importes de los textos citados --------------------------------------------------------------------


def test_a4_the_total_at_the_end_of_the_cited_table_coincides_with_the_portal(offer, portal):
    """REQ-062 (A4): el Portal informa el total; los `datos` del modelo son las dos celdas del primer renglón y la
    cita de la oferta es la tabla que termina en «Total Ofertado: $ 650000,00» (sin separador de miles): coincide,
    no es falta de coincidencia."""
    portal_data(portal, offer, total="650000.00")
    pair = pair_of(TOTAL_REQ, combine.Combined(outcome="cumple", citations=[located(TABLE)]),
                   datos=["$ 1.500,00 | $ 150.000,00"])
    assert rules.apply(pair, SimpleNamespace(offer=offer)) == "portal_cumple"
    assert pair.combined.doubt != "falta_coincidencia"


def test_a4_a_total_that_is_in_no_cited_text_is_still_a_lack_of_coincidence(offer, portal):
    """REQ-062 (A4, P3): los textos citados traen importes del mismo tipo y ninguno coincide: falta coincidencia,
    como antes."""
    portal_data(portal, offer, total="999999.00")
    pair = pair_of(TOTAL_REQ, combine.Combined(outcome="cumple", citations=[located(TABLE)]),
                   datos=["$ 1.500,00 | $ 150.000,00"])
    assert rules.apply(pair, SimpleNamespace(offer=offer)) == "portal_falta_coincidencia"
    assert "150000.00" in pair.combined.explanation


@pytest.mark.parametrize("citation", [
    "Total Ofertado: $ 650000,00",
    "Total Ofertado: $ 650.000,00",
    "Total Ofertado: 650000.00",
    "Total Ofertado: $ 650000",
])
def test_a4_the_total_with_or_without_thousands_and_with_comma_or_point_coincides(offer, portal, citation):
    """REQ-062 (A4): con o sin separador de miles, con coma o punto decimal."""
    portal_data(portal, offer, total="650000.00")
    pair = pair_of(TOTAL_REQ, combine.Combined(outcome="cumple", citations=[located(citation)]),
                   datos=["$ 1.500,00 | $ 150.000,00"])
    assert rules.apply(pair, SimpleNamespace(offer=offer)) == "portal_cumple", citation


def test_a4_the_dni_of_the_representative_is_not_an_amount(offer, procedure, portal):
    """REQ-062 (A4): el DNI de quien firma («DNI 12.345.678») no es un importe: con la fila de la oferta que trae
    el precio sin separador de miles, no hay valor para comparar y no hay falta de coincidencia."""
    line_quotes(offer, procedure, portal, numbers=(1,), quoted=(1,))
    pm.PortalQuote.objects.filter(offer=offer).update(price=Decimal("6865.0000"))
    row = "1 1 2.1.2- 2875.802088 ALIMENTO PARA PERROS 2700 2700 kg 6865 18535500"
    person = "MARIANA PEREZ, DNI 12.345.678 y domiciliada en la calle Falsa 123, piso 3, de esta Ciudad"
    pair = pair_of(PER_LINE_REQ, combine.Combined(outcome="cumple", citations=[located(row)]),
                   datos=[row, person])
    assert rules.apply(pair, SimpleNamespace(offer=offer)) == "portal_cumple"
    assert pair.combined.doubt != "falta_coincidencia"


@pytest.mark.parametrize("fragment", [
    "Póliza de Seguro de Caución N° 356.116",
    "expediente 123.456.789",
    "CUIT 20-20817049-0",
    "Teléfono 4321-5678",
    "Fecha de apertura 03/12/2025 16:00",
])
def test_a4_an_identifier_a_date_or_a_cuit_is_not_an_amount(fragment):
    """REQ-062 (A4): un número de póliza, de expediente, un CUIT, un teléfono o una fecha no son importes."""
    assert portal_facts.offered_values(portal_facts.COTIZACION, [fragment]) == []
    assert portal_facts.wide_values(portal_facts.COTIZACION, [fragment]) == []


def test_a4_a_number_that_is_part_of_a_code_is_not_an_amount():
    """REQ-062 (A4): «2.1.2-2875.802088» y «ABC6865» son códigos, no importes; «6865» suelto sí lo es."""
    assert portal_facts.wide_values(portal_facts.COTIZACION, ["2.1.2-2875.802088 y ABC6865 y 2.1.2-6865"]) == []
    assert portal_facts.wide_values(portal_facts.COTIZACION, ["precio 6865 por kg"]) == [Decimal("6865")]


@pytest.mark.parametrize("texts, expected", [
    (["$ 7.390,00 | $ 19.953.000,00"], [Decimal("7390.00"), Decimal("19953000.00")]),
    (["Total Ofertado: $ 100900600,00"], [Decimal("100900600.00")]),
    (["1 1 2.1.2- 2875.802088 ALIMENTO 2700 2700 kg 6865 18535500"],
     [Decimal("2700"), Decimal("6865"), Decimal("18535500")]),
])
def test_a4_all_the_amounts_of_the_text_are_read(texts, expected):
    """REQ-062 (A4): todos los importes del texto, con o sin separador de miles."""
    assert portal_facts.wide_values(portal_facts.COTIZACION, texts) == expected


def test_a4_a_number_labeled_as_identifier_does_not_hide_a_real_difference(offer, portal):
    """REQ-062 (A4, P3): que el número de póliza coincida con el total del Portal no oculta la diferencia: la póliza
    no cuenta, y el otro importe del texto sigue sin coincidir."""
    portal_data(portal, offer, total="356116.00")
    cite = located("Póliza de Seguro de Caución N° 356116. Total: $ 100,00")
    pair = pair_of(TOTAL_REQ, combine.Combined(outcome="cumple", citations=[cite]),
                   datos=["Total: $ 100,00"])
    assert rules.apply(pair, SimpleNamespace(offer=offer)) == "portal_falta_coincidencia"


def test_a4_the_unit_price_inside_a_code_does_not_make_a_coincidence(offer, procedure, portal):
    """REQ-062 (A4, P3): un precio del Portal que solo aparece pegado a un código («2.1.2-6865») no coincide."""
    line_quotes(offer, procedure, portal, numbers=(1,), quoted=(1,))
    pm.PortalQuote.objects.filter(offer=offer).update(price=Decimal("6865.0000"))
    cite = located("Código 2.1.2-6865 ALIMENTO $ 100,00")
    pair = pair_of(PER_LINE_REQ, combine.Combined(outcome="cumple", citations=[cite]),
                   datos=["$ 100,00"])
    assert rules.apply(pair, SimpleNamespace(offer=offer)) == "portal_falta_coincidencia"


def test_a4_a_wrong_cuit_is_still_a_lack_of_coincidence(offer, portal):
    """REQ-062 (A4): el CUIT sigue comparándose como antes (el ajuste no lo toca)."""
    portal_data(portal, offer, cuit="30-00000000-0")
    pair = pair_of("Informar el CUIT del oferente.", combine.Combined(
        outcome="cumple", citations=[located("CUIT 20-11111111-1")]), datos=["CUIT 20-11111111-1"])
    assert rules.apply(pair, SimpleNamespace(offer=offer)) == "portal_falta_coincidencia"


# --- A6: la garantía individualizada que ya está en el Portal -------------------------------------------------

INDIVIDUALIZED = "La garantía de mantenimiento de la oferta deberá ser individualizada en ocasión de presentarse la oferta"
INDIVIDUALIZED_REQ = (f"{INDIVIDUALIZED}. El incumplimiento de dicho requisito provocará la desestimación de la "
                      "oferta sin posibilidad de subsanación.")
CITE = {"tipo": "oferta", "documento": "pagare.pdf", "pagina": 1, "texto": "El día pagaré sin protesto por la suma"}


def guarantee_pair(*, records=None, text=INDIVIDUALIZED_REQ, outcome="no_determinado"):
    records = records if records is not None else [
        {**condition(INDIVIDUALIZED, "no_determinado", "Se presenta un pagaré; no se detalla la individualización "
                                                          "por renglón"), "cita": CITE}]
    combined = combine.Combined(outcome=outcome, doubt="sin_dato", question="¿Individualizada?",
                                exigence="condicion", citations=[located(CITE["texto"])])
    return pair_with(text, combined, records, absence_verdict=None)


def apply_rule(offer, pair):
    return rules.apply(pair, SimpleNamespace(offer=offer, offer_text=None))


def test_a6_the_guarantee_the_portal_already_has_individualizes_it(offer, portal):
    """REQ-062 (A6): el Portal trae la garantía de la oferta con su tipo, su forma y su monto: la condición queda
    cubierta, el punto sale `portal_cumple` citando el dato del Portal y conserva las citas de la oferta."""
    portal_data(portal, offer, amount="5045030.00")
    pair = guarantee_pair()
    assert apply_rule(offer, pair) == "portal_cumple"
    result = pair.combined
    assert result.outcome == "cumple" and result.portal and result.citations
    assert result.facts["condiciones"][0]["cubierta_por"] == "portal"
    assert "Fuente: Portal" in result.explanation and "5045030.00" in result.explanation
    assert result.facts["comparacion"]["estado"] == "coincide"
    assert combine.cell_problem("cumple", has_citation=True, facts=result.facts, explanation=result.explanation) == ""


@pytest.mark.parametrize("variant", [
    "La garantía de mantenimiento de la oferta será individualizada al presentar la oferta",
    "La garantía de mantenimiento de oferta deberá ser individualizada en la oferta",
    "La garantía deberá ser individualizada al presentarse la oferta",
    "La garantía de mantenimiento deberá ser individualizada en ocasión de presentarse la oferta",
])
def test_a6_the_closed_variants_of_the_condition_are_covered(offer, portal, variant):
    """REQ-062 (A6): «deberá ser / será individualizada (en ocasión de presentarse la oferta | al presentar la
    oferta | en la oferta)»."""
    portal_data(portal, offer)
    pair = guarantee_pair(records=[condition(variant, "no_determinado")], text=f"{variant}.")
    assert apply_rule(offer, pair) == "portal_cumple", variant


def stays_open(offer, pair):
    name = apply_rule(offer, pair)
    assert name != "portal_cumple" and pair.combined.outcome != "cumple", pair.combined.explanation


def test_a6_another_type_of_guarantee_does_not_cover_it(offer, portal):
    """REQ-062 (A6, P3): el Portal trae solo una garantía de otro tipo: sin garantía de la oferta, queda como hoy."""
    portal_data(portal, offer)
    pm.PortalGuarantee.objects.update(guarantee_type="Garantía de cumplimiento de contrato")
    stays_open(offer, guarantee_pair())


@pytest.mark.parametrize("change", [{"amount": Decimal("0.00")}, {"guarantee_form": ""}, {"guarantee_form": "  "}])
def test_a6_the_portal_needs_the_three_data(offer, portal, change):
    """REQ-062 (A6, P3): sin forma o con un monto que no es mayor que cero, no se cubre."""
    portal_data(portal, offer)
    pm.PortalGuarantee.objects.update(**change)
    stays_open(offer, guarantee_pair())


def test_a6_without_the_portal_data_of_the_offer_nothing_changes(offer):
    """REQ-062 (A6): sin datos del Portal para la oferta, la regla no rige."""
    pair = guarantee_pair()
    assert apply_rule(offer, pair) is None
    assert pair.combined.outcome == "no_determinado"


@pytest.mark.parametrize("records", [
    # otra condición sin dato que no es la individualización
    [condition(INDIVIDUALIZED, "no_determinado"), condition("Presentar la póliza firmada", "no_consta")],
    # la condición de otra forma
    [condition("La garantía de mantenimiento de la oferta deberá ser individualizada por renglón", "no_determinado")],
    [condition("La garantía deberá ser individualizada en ocasión de presentarse la oferta y firmada", "no_determinado")],
    # el modelo la dio por «no cumple»
    [condition(INDIVIDUALIZED, "no_cumple", "no está individualizada")],
    # el modelo dice que no está individualizada
    [condition(INDIVIDUALIZED, "no_determinado", "La garantía no está individualizada en la oferta")],
    [condition(INDIVIDUALIZED, "no_determinado", "Sin individualizar")],
    # sin condiciones del modelo
    [],
])
def test_a6_conditions_that_are_not_the_closed_form_keep_the_point_open(offer, portal, records):
    """REQ-062 (A6, P3): otra condición pendiente, otra forma, un «no cumple» o un dato que dice que no está
    individualizada, o sin condiciones: el punto queda como hoy."""
    portal_data(portal, offer)
    stays_open(offer, guarantee_pair(records=records))


@pytest.mark.parametrize("text", [
    f"{INDIVIDUALIZED}. Además deberá presentarse firmada por el oferente.",
    f"{INDIVIDUALIZED}, con firma certificada.",
    "La garantía de mantenimiento de la oferta deberá ser constituida en pesos.",
])
def test_a6_a_requirement_with_something_more_is_not_covered(offer, portal, text):
    """REQ-062 (A6, P3): el requisito entero tiene que ser de la forma cerrada (con a lo sumo su consecuencia)."""
    portal_data(portal, offer)
    stays_open(offer, guarantee_pair(text=text))


def test_a6_a_conclusion_of_no_cumple_of_a_group_keeps_the_point_open(offer, portal):
    """REQ-062 (A6, P3): si algún grupo concluyó «no cumple», no se cubre."""
    portal_data(portal, offer)
    pair = guarantee_pair()
    pair.groups[0].result = "no_cumple"
    stays_open(offer, pair)


def test_a6_the_offer_that_already_concluded_keeps_its_conclusion(offer, portal):
    """REQ-062 (A6): si la oferta ya concluyó con su propio texto, queda y se agrega la cita del Portal (como
    antes)."""
    portal_data(portal, offer)
    pair = guarantee_pair(outcome="cumple")
    assert apply_rule(offer, pair) == "portal_cita_agregada"
