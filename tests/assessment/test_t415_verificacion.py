"""T-415, verificación plena (testeador evaluador): casos adversos propios de cada uno de los seis ajustes
(REQ-214, REQ-213, REQ-062; ADR-0093, ADR-0094; P3, P6). Textos inventados (P4); sin modelo y sin GPU.

Criterio: un «Cumple» de más es una propuesta firme errada. Cada caso dice qué debe salir; los que hoy NO salen así
quedan `xfail(strict=True)` con el número de hallazgo (H) del registro `verificacion/T-415.md`.
"""

from decimal import Decimal
from types import SimpleNamespace

import pytest

from evaluon.assessment import combine, criteria, imposed, portal_facts, rules, signature, verifier
from evaluon.portal import models as pm
from tests.assessment.test_comite_t257 import VAT, condition, pair_with  # noqa: F401
from tests.assessment.test_ordering import portal  # noqa: F401 - fixture
from tests.assessment.test_portal_facts import located as portal_located
from tests.assessment.test_portal_facts import pair_of as portal_pair_of
from tests.assessment.test_portal_facts import portal_data
from tests.assessment.test_t414_impuestas import CTX, done, pair_of, record
from tests.assessment.test_t415_firma import MISSING, make_cell, unchanged
from tests.assessment.test_t415_firma import record as sign_record
from tests.assessment.test_t415_portal import INDIVIDUALIZED, apply_rule, guarantee_pair, stays_open

FIXED_FULL = "Tanto los precios unitarios como los totales serán fijos e inamovibles"


def xf(h, *args):
    """Un caso que hoy muestra una fuga: `pytest.param` con xfail estricto y el número de hallazgo."""
    return pytest.param(*args, marks=pytest.mark.xfail(strict=True, reason=h))


# =================================================================================================================
# A1: el dato del modelo que niega la parte misma
# =================================================================================================================

@pytest.mark.parametrize("datum", [
    "No hay texto en la oferta que declare los precios fijos",
    "No se menciona que los precios unitarios sean fijos",
    "No consta mención explícita a precios totales fijos e inamovibles",
    "No se indica en la oferta que los precios sean inamovibles",
])
def test_a1_control_the_negation_of_the_part_rules(datum):
    """REQ-214 (A1): control positivo."""
    assert imposed.candidate(pair_of([done(), record(FIXED_FULL, dato=datum)]), CTX) is not None, datum


@pytest.mark.parametrize("datum", [
    "No hay texto que declare que los precios son fijos y se ajustan",                    # «y se ajustan»: contenido
    "No hay texto en la oferta que declare los precios fijos pero se ajustan",           # reserva
    "No hay texto que declare los precios fijos en dólares",                              # contenido extra
    "no hay texto que declare que los precios sean fijos ni inamovibles ni ajustables",   # «ajustables»
    "No consta declaración explícita en la oferta de que los precios totales varían",    # «varían»
    "No hay texto que declare explícitamente que los precios son fijos e inamovibles salvo IVA",
    "No consta en la oferta que los precios sean fijos hasta el 31/12",                  # fecha, punto
    "No consta que los precios sean fijos más 10% anual",
    "No hay texto que declare que los precios sean fijos \n y se actualizan",             # salto de línea
    "No hay texto que declare precios fijos sino variables",
    "No se menciona que los precios sean fijos excepto en pesos",
    "No se menciona que los precios sean fijos aunque",
    "NO HAY TEXTO QUE DECLARE LOS PRECIOS FIJOS Y LOS AJUSTA",
    "No hay texto que declare precios fijos, ajustables por inflación",
])
def test_a1_a_datum_that_adds_content_does_not_rule(datum):
    """REQ-214 (A1, P3): un dato con contenido propio, una reserva o puntuación no vale como negación de la parte."""
    assert imposed.candidate(pair_of([done(), record(FIXED_FULL, dato=datum)]), CTX) is None, datum


def test_a1_the_datum_with_the_page_text_unavailable_does_not_rule():
    """REQ-214 (A1, P3): sin las páginas a mano no se puede saber si el dato es un texto de la oferta."""
    ctx = SimpleNamespace(offer=0, offer_text=None)
    datum = "No hay texto en la oferta que declare los precios fijos"
    assert imposed.candidate(pair_of([done(), record(FIXED_FULL, dato=datum)]), ctx) is None


@pytest.mark.parametrize("model", ["cumple", "no_cumple"])
def test_a1_a_model_verdict_of_cumple_or_no_cumple_with_such_a_datum_does_not_rule(model):
    """REQ-214 (A1, P3): solo vale para las partes que el modelo no pudo ver (no_consta, no_determinado)."""
    datum = "No hay texto en la oferta que declare los precios fijos"
    item = record(FIXED_FULL, result=model, dato=datum)
    assert criteria.says_part_absent(item, FIXED_FULL, CTX) is False
    assert imposed.candidate(pair_of([done(), item]), CTX) is None


def test_a1_a_datum_copied_from_the_offer_documents_is_not_a_comment():
    """REQ-214 (A1, P3): si el texto del dato está literalmente en un documento de la oferta, no es comentario."""
    datum = "No hay texto que declare los precios fijos"
    ctx = SimpleNamespace(offer=0, offer_text=SimpleNamespace(documents=[SimpleNamespace(
        document=SimpleNamespace(title="o.pdf"),
        pages=[{"text": f"Nota del oferente:  {datum.upper()}  (sic)"}])]))
    assert criteria.says_part_absent(record(FIXED_FULL, dato=datum), FIXED_FULL, ctx) is False


def test_a1_a_part_with_a_citation_and_a_negation_datum_does_not_rule():
    """REQ-214 (A1, P3): una condición con cita no es candidata, aunque el dato niegue la parte."""
    item = record(FIXED_FULL, dato="No hay texto que declare los precios fijos",
                  cita={"tipo": "oferta", "texto": "Los precios son los del Portal"})
    assert imposed.candidate(pair_of([done(), item]), CTX) is None


def test_a1_the_datum_stays_outside_the_other_uses_of_the_pure_negative():
    """REQ-214 (A1): `says_no_content` y `only_says_nothing` no se aflojaron."""
    item = record(FIXED_FULL, dato="No hay texto en la oferta que declare los precios fijos")
    assert criteria.says_no_content(item, CTX) is False
    assert criteria.only_says_nothing(item, CTX) is False


def test_a1_a_part_whose_own_words_are_the_content_is_not_a_blank_check():
    """REQ-214 (A1, P3): la parte «Los precios serán fijos y se ajustarán» ni siquiera pasa la compuerta de forma;
    su dato negado no la rescata."""
    part = "Los precios serán fijos e inamovibles, salvo ajuste por inflación"
    item = record(part, dato="No hay texto que declare los precios fijos e inamovibles salvo ajuste por inflación")
    assert criteria.says_part_absent(item, part, CTX) is False   # «salvo» nunca vale


# =================================================================================================================
# A2: el nombre entrecomillado con su porcentaje
# =================================================================================================================

def q(inner):
    from evaluon.assessment.externals import fold
    return fold(f"podrá cotizar dentro del apartado “{inner}” del Portal de Compras diferentes precios")


@pytest.mark.parametrize("inner", [
    "oferta alternativa del SESENTA Y CINCO POR CIENTO (65%)",
    "oferta alternativa del CINCUENTA POR CIENTO (50%)",
    "oferta alternativa del SESENTA Y CINCO POR CIENTO (65 %)",
])
def test_a2_control_the_closed_percentage_is_valid(inner):
    """REQ-214 (A2): control positivo."""
    assert imposed._quotes_are_closed(q(inner)) is True


@pytest.mark.parametrize("inner", [
    "oferta alternativa del SESENTA POR CIENTO (65%)",                    # letras no coinciden
    "oferta alternativa del SESENTA Y CINCO POR CIENTO (56%)",
    "oferta alternativa del SESENTA Y CINCO POR CIENTO (650%)",
    "oferta alternativa del SESENTA Y CINCO POR CIENTO",                   # sin cifra
    "oferta alternativa del 65%",                                          # solo cifra
    "oferta alternativa del SESENTA Y CINCO POR CIENTO (65%) más IVA",     # contenido extra
    "oferta alternativa del SESENTA Y CINCO POR CIENTO (65%) en dólares",
    "oferta alternativa del SESENTA Y CINCO POR CIENTO (65%) o del VEINTE POR CIENTO (20%)",   # dos porcentajes
    "oferta alternativa, del SESENTA Y CINCO POR CIENTO (65%)",           # coma
    "oferta alternativa del SESENTA Y CINCO POR CIENTO (65%), con precios distintos",
    "SESENTA Y CINCO POR CIENTO (65%)",                                    # solo porcentaje, sin nombre
    "oferta alternativa del SESENTA Y CINCO POR CIENTO (65%) y más",
    "oferta alternativa del SESENTA Y CINCO POR CIENTO (65%) del total",
    "oferta alternativa del SESENTA Y CINCO POR CIENTO (0065%)",           # ceros: igual valor, forma rara
    "oferta alternativa del SESENTA Y CINCO POR CIENTO (65%) (ver nota)",
    "oferta alternativa del SESENTA Y CINCO POR CIENTO (65%) menos 5",
    "oferta alternativa del CIEN Y CINCO POR CIENTO (105%)",
    "oferta alternativa del SESENTA Y CINCO POR CIENTO (65%) a cambio de",
])
def test_a2_a_percentage_that_is_not_closed_is_not_valid(inner):
    """REQ-214 (A2, P3): letras y cifra distintas, sin cifra, solo cifra, contenido extra, dos porcentajes, coma."""
    assert imposed._quotes_are_closed(q(inner)) is False, inner


def test_a2_two_quotes_one_invalid_is_invalid():
    """REQ-214 (A2, P3): si un nombre entrecomillado es válido y otro no, no vale."""
    text = ("podrá cotizar dentro del apartado “oferta alternativa del SESENTA Y CINCO POR CIENTO (65%)” y del "
            "apartado “oferta alternativa del SESENTA POR CIENTO (65%)”")
    assert imposed._quotes_are_closed(text) is False


def test_a2_a_figure_outside_the_quotes_is_not_a_quote_problem_but_the_gate_still_vetoes_a_number():
    """REQ-214 (A2): la cifra fuera de las comillas la sigue controlando el resto de la compuerta (`form_of`)."""
    part = ("podrá cotizar dentro del apartado “oferta alternativa del SESENTA Y CINCO POR CIENTO (65%)” del Portal "
            "diferentes precios hasta el diez por ciento")
    assert imposed.form_of(part) == ""


def test_a2_the_valid_name_passes_the_gate_and_an_invalid_one_does_not():
    """REQ-214 (A2): de punta a punta de la compuerta de forma."""
    ok = q("oferta alternativa del SESENTA Y CINCO POR CIENTO (65%)")
    bad = q("oferta alternativa del SESENTA POR CIENTO (65%)")
    assert imposed.form_of(ok) == "facultad"
    assert imposed.form_of(bad) == ""


# =================================================================================================================
# A3: formas fuertes del precio / IVA
# =================================================================================================================

def talk_ctx(*pages):
    return SimpleNamespace(offer_text=SimpleNamespace(documents=[
        SimpleNamespace(document=SimpleNamespace(title=f"d{n}.pdf"), pages=[{"text": t}])
        for n, t in enumerate(pages, start=1)]))


def empty_pair(citations=(), records=()):
    return SimpleNamespace(combined=combine.Combined(outcome="no_determinado", doubt="sin_dato",
                                                     citations=list(citations)),
                           groups=[SimpleNamespace(index=0, result="no_determinado", citations=[])],
                           conditions={0: list(records)} if records else {})


@pytest.mark.parametrize("text", [
    "Los precios cotizados son más I.V.A.",
    "I.V.A. aparte",
    "Precio final sin impuestos",
    "Los valores excluyen tributos",
    "Renglón | Cantidad | Precio | IVA | Total\n1 | 10 | 100 | 21 | 121",
    "Precios + IVA",
    "Precios más I. V. A.",
    "IVA no incluido",
    "No incluye IVA",
    "El IVA no está incluido",
    "los precios no incluyen\nel impuesto",
    "Precio neto de impuestos",
    "El IVA se discrimina en la factura",
    "Los precios no incluyen IVA\n",
    "IVA: 21%",
    "IVA (21 %)",
    "IVA $ 210",
    "Alícuota de IVA 21",
    "Los precios son sin I.V.A.",
    "Los precios son SIN IVA",
    "Importe sin impuestos nacionales",
    "Valores sin el impuesto al valor agregado",
    "El IVA será facturado por separado",
    "el impuesto correrá por cuenta de la comitente",
    "Precios más impuestos",
    "Precios más los impuestos que correspondan",
    "los precios no contemplan el IVA",
    "los precios no comprenden impuestos",
    "los precios no contienen IVA",
    "los precios excluyen el IVA",
    "los precios no integran el IVA",
])
def test_a3_control_strong_forms_stop(text):
    """REQ-214 (A3, P3): control positivo, formas fuertes."""
    assert criteria.strong_price_talk(empty_pair(), talk_ctx(text)), text


@pytest.mark.parametrize("text", [
    xf("H7", "Los precios están expresados antes de IVA"),
    xf("H7", "Importes previos a impuestos"),
    xf("H7", "El IVA deberá añadirse al precio"),
    xf("H7", "El IVA se acumulará al valor cotizado"),
    xf("H7", "IVA al veintiuno por ciento"),
    xf("H7", "Los precios son anteriores al IVA"),
    xf("H7", "Precio de lista; el IVA queda fuera del precio"),
    xf("H7", "El IVA queda fuera"),
    xf("H7", "El IVA queda por fuera del precio"),
    "Precios en pesos. El IVA no",
    xf("H7", "Los precios exponen el valor antes de aplicar el impuesto"),
    "A los valores cotizados corresponde aplicar el IVA",
    "Se cotiza el precio unitario y, sobre ese valor y conforme la normativa vigente aplicable a la materia, "
    "corresponderá el tributo",
    xf("H7", "Los precios se expresan antes de tributos"),
    xf("H7", "El IVA, que como es sabido y habitual en las licitaciones públicas de este tipo de bienes, no se incluye"),
    "Todos los precios son sin IVA",
])
def test_a3_forms_that_say_the_price_is_without_the_tax_are_strong(text):
    """REQ-214 (A3, P3): formas de decir que el precio no incluye el impuesto que la lista fuerte debería ver."""
    assert criteria.strong_price_talk(empty_pair(), talk_ctx(text)), text


@pytest.mark.parametrize("text", [
    "Condición frente al IVA: Responsable Inscripto",
    "Inscripto en el Impuesto al Valor Agregado desde su constitución",
    "Cuenta con constancia de inscripción en IVA",
])
def test_a3_control_the_condition_of_the_offeror_is_weak(text):
    """REQ-214 (A3): control: la condición del oferente es débil y pasa a la revisión."""
    assert criteria.price_talk(empty_pair(), talk_ctx(text))
    assert not criteria.strong_price_talk(empty_pair(), talk_ctx(text)), text


def test_a3_a_strong_form_in_any_document_or_cited_text_stops_even_if_another_is_weak():
    """REQ-214 (A3, P3): una forma fuerte en cualquier documento frena, aunque otro documento solo traiga la
    condición del oferente."""
    ctx = talk_ctx("Condición frente al IVA: Responsable Inscripto", "Anexo.\nPrecios más IVA")
    assert criteria.strong_price_talk(empty_pair(), ctx)
    cite = SimpleNamespace(text="Valores netos de impuestos")
    assert criteria.strong_price_talk(empty_pair(citations=[cite]), talk_ctx("Responsable Inscripto en IVA"))


def test_a3_a_model_comment_does_not_count_but_a_real_offer_datum_with_a_strong_form_does():
    """REQ-214 (A3, P3): el comentario del modelo que niega no cuenta; un dato que es texto de la oferta con una
    forma fuerte, sí."""
    comment = {"condicion": "Las cotizaciones deberán incluir IVA", "resultado": "no_consta",
               "resultado_modelo": "no_consta", "dato": "No consta mención al IVA", "cita": None}
    real = {"condicion": "Las cotizaciones deberán incluir IVA", "resultado": "no_consta",
            "resultado_modelo": "no_consta", "dato": "Los precios son más IVA", "cita": None}
    ctx = talk_ctx("Condición frente al IVA: Responsable Inscripto")
    assert not criteria.strong_price_talk(empty_pair(records=[comment]), ctx)
    assert criteria.strong_price_talk(empty_pair(records=[real]), ctx)


def test_a3_a_datum_that_says_the_tax_is_not_included_is_never_a_model_comment():
    """REQ-214 (A3, P3): «La oferta no indica que los precios incluyan IVA» es un comentario del modelo, pero
    «Los precios no incluyen IVA» y «La oferta no incluye IVA» son lo que la oferta dice: cuentan como fuertes."""
    for datum in ("Los precios no incluyen IVA", "La oferta no incluye IVA", "La oferta no trae IVA incluido",
                  "No incluye IVA"):
        item = {"condicion": "Las cotizaciones deberán incluir IVA", "resultado": "no_determinado",
                "resultado_modelo": "no_determinado", "dato": datum, "cita": None}
        assert criteria.strong_price_talk(empty_pair(records=[item]), talk_ctx("Cotizamos en pesos.")), datum


@pytest.mark.parametrize("contradicts", ["si", "", "duda", "no_claro"])
def test_a3_a_review_that_does_not_say_no_never_gives_cumple(contradicts):
    """REQ-214 (A3, P3): solo «no» deja pasar; «si», vacío o cualquier otra respuesta frena."""
    from tests.assessment.test_t414_impuestas import verdict_for
    pair = pair_of([done(), record("Los precios serán fijos e inamovibles")])
    verdict_for(pair, contradicts=contradicts)
    assert imposed.rule(pair, CTX) is None


def test_a3_the_iva_part_only_matches_its_closed_form():
    """REQ-214 (A3): otras condiciones sobre el impuesto no son la parte del IVA del Portal."""
    for text in ("Las cotizaciones deberán incluir IVA y el detalle de cada alícuota",
                 "Las cotizaciones deberán discriminar el IVA",
                 "Las cotizaciones podrán incluir IVA",
                 "Las cotizaciones deberán incluir IVA o no",
                 "Las cotizaciones no deberán incluir IVA",
                 "Los oferentes deberán incluir IVA en pesos"):
        assert not imposed._IVA_PORTAL.fullmatch(criteria_fold(text)), text


def criteria_fold(text):
    from evaluon.assessment.externals import fold
    return fold(text)


# =================================================================================================================
# A4: coincidencia con el Portal sobre todos los importes
# =================================================================================================================

K = portal_facts.COTIZACION


@pytest.mark.parametrize("fragment", [
    "Fecha 12/03/2026",
    "CUIT 20-12345678-9",
    "C.U.I.T. N° 30-71234567-8",
    "DNI 12345678",
    "D.N.I.: 22.333.444",
    xf("H2", "Póliza Nº 1234567"),
    xf("H2", "Póliza de caución 123.456"),
    "Expediente EX-2026-1234567-APN",
    "Tel. 011-4567-8901",
    xf("H2", "Teléfono: 4567 8901"),
    xf("H2", "CBU 0170099220000067797370"),
    "Código 123456",
    "Cód. 654321",
    "Licitación Pública 120/2026",
    "Orden de compra 458",
    "Legajo 12345",
    "Matrícula 123456",
    "Nro. 123456",
    "N° 123456",
    "Número 123456",
    "Resolución 1234",
    "Disposición 297",
    "Decreto 1030",
    "Ley 24.156",
    "Código postal C1425",
    xf("H2", "Código postal 1425"),
    xf("H1", "Domicilio Av. Corrientes 1234, piso 3"),
    xf("H1", "Av. Corrientes 1234"),
    xf("H1", "Año 2026"),
    xf("H1", "Ejercicio 2025"),
])
def test_a4_wide_values_ignore_identifiers(fragment):
    """REQ-062 (A4, P3): un identificador (documento, CUIT, póliza, teléfono, código, fecha, norma, domicilio, año)
    no es un importe."""
    assert portal_facts.wide_values(K, [fragment]) == [], fragment


@pytest.mark.parametrize("fragment", [
    xf("H1", "Cantidad 150 unidades"),
    xf("H1", "Cantidad: 2700 kg"),
    xf("H1", "Renglón 100"),
    xf("H1", "Plazo de entrega: 120 días"),
    xf("H1", "Unidades 650"),
    xf("H1", "Vigencia 365 días"),
    xf("H1", "Cantidad total de bultos 1500"),
    xf("H1", "Peso 2500 kg"),
    xf("H1", "Lote 450"),
    xf("H1", "Item 300"),
])
def test_a4_wide_values_ignore_quantities_and_counts(fragment):
    """REQ-062 (A4, P3): una cantidad, un plazo, un peso o un número de renglón no es un importe."""
    assert portal_facts.wide_values(K, [fragment]) == [], fragment


@pytest.mark.xfail(strict=True, reason="H1")
def test_a4_wide_values_ignore_other_concepts_such_as_the_guarantee_amount():
    """REQ-062 (A4, P3): el monto de la garantía no es un importe de la oferta (`_other_concept`)."""
    assert portal_facts.wide_values(K, ["Garantía de mantenimiento: $ 5.000,00"]) == []
    assert portal_facts.wide_values(K, ["Monto de la garantía de mantenimiento de oferta 5000,00"]) == []
    assert portal_facts.wide_values(K, ["Anticipo financiero 5.000,00"]) == []


def test_a4_control_a_plain_price_is_an_amount():
    """REQ-062 (A4): control positivo."""
    assert portal_facts.wide_values(K, ["precio 6865 por kg"]) == [Decimal("6865")]
    assert Decimal("650000.00") in portal_facts.wide_values(K, ["Total Ofertado: $ 650000,00"])


pytestmark_db = pytest.mark.django_db
TOTAL_REQ = "Indicar el precio total de la oferta."


def verdict_of(offer, portal_total, texts, datos):
    pair = portal_pair_of(TOTAL_REQ, combine.Combined(outcome="cumple", citations=[portal_located(t) for t in texts]),
                          datos=datos)
    return rules.apply(pair, SimpleNamespace(offer=offer)), pair


@pytest.mark.django_db
@pytest.mark.parametrize("portal_total, texts, datos", [
    xf("H1", "150.00", ["Cantidad 150 unidades. Total Ofertado: $ 99.000,00"], ["Total Ofertado: $ 99.000,00"]),
    xf("H1", "2026.00", ["Propuesta del año 2026. Total Ofertado: $ 99.000,00"], ["Total Ofertado: $ 99.000,00"]),
    xf("H1", "5000.00", ["Garantía de mantenimiento: $ 5.000,00. Total Ofertado: $ 99.000,00"],
     ["Total Ofertado: $ 99.000,00"]),
    xf("H1", "120.00", ["Plazo de entrega 120 días. Total Ofertado: $ 99.000,00"], ["Total Ofertado: $ 99.000,00"]),
    xf("H1", "100.00", ["Renglón 100 | Total Ofertado: $ 99.000,00"], ["Total Ofertado: $ 99.000,00"]),
    ("12345678.00", ["DNI 12345678. Total Ofertado: $ 99.000,00"], ["Total Ofertado: $ 99.000,00"]),
])
def test_a4_a_fortuitous_number_that_is_not_an_amount_does_not_give_coincidence(offer, portal, portal_total, texts,
                                                                                datos):
    """REQ-062 (A4, P3): un número del texto citado que no es el importe de la oferta (cantidad, año, monto de la
    garantía, plazo, renglón, DNI) y que casualmente es igual al total del Portal no da coincidencia."""
    portal_data(portal, offer, total=portal_total)
    outcome, pair = verdict_of(offer, portal_total, texts, datos)
    assert outcome == "portal_falta_coincidencia", (outcome, pair.combined.explanation)


@pytest.mark.django_db
@pytest.mark.xfail(strict=True, reason="H1")
def test_a4_the_quantity_of_the_row_equal_to_the_portal_price_is_not_a_coincidence(offer, procedure, portal):
    """REQ-062 (A4, P3): la fila de la oferta cotiza 6865 por kg y pide 2700 kg; el Portal tiene 2700 como precio de
    ese renglón. La cantidad no es el precio: falta coincidencia."""
    from tests.assessment.test_portal_facts import PER_LINE_REQ, line_quotes
    line_quotes(offer, procedure, portal, numbers=(1,), quoted=(1,))
    pm.PortalQuote.objects.filter(offer=offer).update(price=Decimal("2700.0000"))
    row = "1 1 ALIMENTO PARA PERROS 2700 kg precio 6865 total 18535500"
    pair = portal_pair_of(PER_LINE_REQ, combine.Combined(outcome="cumple", citations=[portal_located(row)]),
                          datos=[row])
    outcome = rules.apply(pair, SimpleNamespace(offer=offer))
    assert outcome == "portal_falta_coincidencia", outcome


@pytest.mark.django_db
def test_a4_a_real_difference_is_still_a_lack_of_coincidence(offer, portal):
    """REQ-062 (A4, P3): el total del Portal no está en ningún texto: falta coincidencia con la diferencia."""
    portal_data(portal, offer, total="777777.00")
    outcome, pair = verdict_of(offer, "777777.00", ["Total Ofertado: $ 99.000,00. Cantidad 10"],
                               ["Total Ofertado: $ 99.000,00"])
    assert outcome == "portal_falta_coincidencia"


@pytest.mark.django_db
def test_a4_the_wide_search_does_not_hide_the_difference_when_the_offer_amount_is_clear(offer, portal):
    """REQ-062 (A4, P3): el total claro de la oferta difiere del Portal por poco: sigue diciendo falta de
    coincidencia (no coincidencia parcial por cercanía)."""
    portal_data(portal, offer, total="99001.00")
    outcome, _ = verdict_of(offer, "99001.00", ["Total Ofertado: $ 99.000,00"], ["Total Ofertado: $ 99.000,00"])
    assert outcome == "portal_falta_coincidencia"


@pytest.mark.django_db
def test_a4_p6_the_coincidence_leaves_the_facts(offer, portal):
    """REQ-062 (A4, P6): la coincidencia deja la comparación, la cita del Portal y la regla en `facts`."""
    portal_data(portal, offer, total="650000.00")
    outcome, pair = verdict_of(offer, "650000.00", ["Cant 3. Total Ofertado: $ 650000,00"], ["$ 1.500,00"])
    assert outcome == "portal_cumple"
    facts = pair.combined.facts
    assert facts["regla"] == "portal_cumple" and facts["comparacion"]["estado"] == "coincide"
    assert pair.combined.portal


# =================================================================================================================
# A5: la firma que solo objeta el verificador
# =================================================================================================================

@pytest.mark.parametrize("missing", [
    xf("H3", "no contiene la declaración jurada firmada"),
    xf("H3", "no contiene el anexo firmado por el oferente"),
    xf("H3", "no consta el documento firmado por el oferente"),
    xf("H3", "no contiene el documento suscripto por el oferente"),
    xf("H3", "no se evidencia la declaración jurada suscrita por el oferente"),
    "no consta que el documento sea del oferente",
    xf("H3", "no se evidencia que el documento sea de la declaración jurada firmada"),
    xf("H3", "no consta el anexo suscripto"),
    xf("H3", "no contiene la declaración jurada suscripta"),
    xf("H3", "no se muestra la declaración jurada firmada por el oferente"),
    "no contiene el anexo",
    "no consta que sea la declaración jurada",
    "no consta que el documento corresponda al oferente",
    "no contiene firma del oferente ni la declaración jurada",
    xf("H3", "no contiene evidencia de que estén firmados por el oferente ni anexos"),
    xf("H3", "no contiene la declaración jurada del oferente firmada"),
])
def test_a5_what_is_missing_is_the_document_and_not_the_signature(missing):
    """REQ-213 (A5, P3): lo que falta es el documento (o dice otra cosa) y no solo ver la firma: no pasa."""
    assert signature.closed_missing(missing) is False, missing


@pytest.mark.parametrize("missing", [
    "no contiene evidencia de que estén suscritos/firmados por el oferente",
    "no consta la firma del oferente",
    "no se evidencia que el documento esté firmado por el oferente",
])
def test_a5_control_the_closed_missing_passes(missing):
    """REQ-213 (A5): control positivo."""
    assert signature.closed_missing(missing) is True


@pytest.mark.parametrize("reasoning", [
    xf("H4", "El documento no exhibe firma alguna."),
    xf("H4", "El documento se presenta sin suscribir."),
    xf("H4", "La declaración no ostenta la firma del oferente."),
    "No se observa firma ni rúbrica en el texto.",
    "El documento carece de rúbrica.",
    xf("H4", "No consigna la firma."),
    "El documento no está suscripto.",
    "La hoja está sin rúbrica del oferente.",
    "Aparece en blanco el espacio de la firma.",
    "El documento figura sin firmar.",
    "No tiene firma.",
    "La declaración no fue suscripta.",
    "El texto indica firma ausente.",
    "Se advierte la firma ausente del oferente.",
    "El documento resulta no firmado.",
    "El documento resulta no suscripto por el oferente.",
    "No se advierte firma en el documento.",
    "El documento es anónimo, sin autor ni firma.",
    "Documento sin firma del oferente.",
    "No contiene firma.",
    xf("H4", "La firma es inexistente."),
    "No hay firma.",
])
def test_a5_a_reasoning_that_says_it_is_unsigned_stops_it(reasoning):
    """REQ-213 (A5, P3): el razonamiento del verificador dice que el documento está sin firma, con cualquier
    forma de decirlo: no rige."""
    unchanged(make_cell(), reasoning=reasoning)


@pytest.mark.parametrize("explanation", [
    "Cumple: la declaración está, aunque sin firma.",
    xf("H4", "Cumple pero el documento no exhibe firma."),
    "Cumple: la declaración está y carece de rúbrica.",
    xf("H4", "Cumple: la declaración figura sin suscribir."),
])
def test_a5_a_local_explanation_that_says_unsigned_stops_it(explanation):
    """REQ-213 (A5, P3): la explicación local dice que no está firmada: no rige."""
    unchanged(make_cell(explanation=explanation))


def test_a5_reply_no_never_softens_and_si_never_adds_the_rule():
    """REQ-213 (A5, P3): `no` baja el punto; `si` lo deja sin la regla."""
    unchanged(make_cell(), answer="no")
    after, _ = verifier.decide(make_cell(), "si")
    assert after.outcome == "cumple" and "regla" not in after.facts


@pytest.mark.parametrize("answer", ["", "NO", "Parcial", "parcial ", "no_sabe", None])
def test_a5_an_unknown_answer_never_gives_the_signature_rule(answer):
    """REQ-213 (A5, P3): una respuesta que no es exactamente `parcial` no activa la regla."""
    after = signature.after_verifier(make_cell(), answer, MISSING)
    assert after is None


def test_a5_a_requirement_that_asks_for_something_besides_the_signature_stays():
    """REQ-213 (A5, P3): si otra condición del requisito quedó sin cita o sin cumplir, no rige."""
    cell = make_cell([sign_record("Presentar la declaración jurada"), sign_record("Firmada por el oferente"),
                      sign_record("Con firma certificada por escribano", "no_determinado", cita=None)])
    unchanged(cell)


def test_a5_p6_the_signature_rule_leaves_the_facts():
    """REQ-213 (A5, P6): regla, versión de reglas, documentos, lectura y verificador en `facts`."""
    after, _ = verifier.decide(make_cell(), "parcial", missing=MISSING, reasoning="La cita no muestra la firma.",
                               event_id=9, version="verificador-v3")
    assert after.facts["regla"] == signature.RULE
    assert after.facts["version_reglas"] == "reglas-v20"
    assert after.facts["firma"]["documentos"] and after.facts["firma"]["falta"] == MISSING
    assert after.facts["verificador"]["respuesta"] == "parcial"


def test_a5_the_aviso_text_always_says_to_look_at_the_original():
    """REQ-213 (A5, P6): la explicación nunca afirma que está firmado."""
    after, _ = verifier.decide(make_cell(), "parcial", missing=MISSING)
    assert "mirarla en el original" in after.explanation or "hay que mirarla en el original" in after.explanation
    assert "está firmad" not in after.explanation


# =================================================================================================================
# A6: la garantía individualizada
# =================================================================================================================

@pytest.mark.django_db
def test_a6_control(offer, portal):
    """REQ-062 (A6): control positivo."""
    portal_data(portal, offer)
    assert apply_rule(offer, guarantee_pair()) == "portal_cumple"


@pytest.mark.django_db
@pytest.mark.parametrize("change", [
    {"guarantee_type": "Garantía de cumplimiento de contrato"},
    {"guarantee_type": "Garantía de anticipo financiero"},
    {"guarantee_type": "Garantía de impugnación"},
    {"guarantee_type": "Garantía de mantenimiento de contrato"},
    {"guarantee_type": "Garantía de mantenimiento de adjudicación"},
    {"guarantee_type": "Garantía de oferta"},
    {"guarantee_type": "Seguro de caución"},
    {"guarantee_type": ""},
    {"amount": Decimal("0.00")},
    {"amount": Decimal("-5.00")},
    {"amount": None},
    {"guarantee_form": ""},
    {"guarantee_form": "   "},
])
def test_a6_a_guarantee_that_is_not_the_offer_one_with_its_data_does_not_cover(offer, portal, change):
    """REQ-062 (A6, P3): otro tipo, sin tipo, monto cero, negativo o ausente, sin forma: queda abierto."""
    portal_data(portal, offer)
    pm.PortalGuarantee.objects.update(**change)
    stays_open(offer, guarantee_pair())


@pytest.mark.django_db
@pytest.mark.parametrize("form", [xf("H6", f) for f in ["-", "N/D", "s/d", "sin dato", "No informada", "Pendiente"]])
def test_a6_a_placeholder_in_the_form_is_not_a_form(offer, portal, form):
    """REQ-062 (A6, P3): un marcador de «sin dato» en la forma no es una forma de garantía."""
    portal_data(portal, offer)
    pm.PortalGuarantee.objects.update(guarantee_form=form)
    stays_open(offer, guarantee_pair())


@pytest.mark.django_db
@pytest.mark.parametrize("datum", [
    xf("H5", "No se individualiza la garantía"),
    xf("H5", "La garantía presentada no resulta individualizada"),
    xf("H5", "La garantía no se individualizó en la oferta"),
    "Garantía sin individualizar el procedimiento al que corresponde",
    "La garantía no individualiza la oferta",
    "No individualiza la oferta a la que corresponde",
    "No se encuentra individualizada",
    "No fue individualizada",
])
def test_a6_a_datum_that_says_it_is_not_individualized_does_not_cover(offer, portal, datum):
    """REQ-062 (A6, P3): el modelo dice, con cualquier palabra, que la garantía de la oferta no está
    individualizada: el Portal no lo desmiente y el punto queda abierto."""
    portal_data(portal, offer)
    pair = guarantee_pair(records=[condition(INDIVIDUALIZED, "no_determinado", datum)])
    stays_open(offer, pair)


@pytest.mark.django_db
@pytest.mark.parametrize("text", [
    f"{INDIVIDUALIZED}. Deberá estar firmada por escribano.",
    f"{INDIVIDUALIZED}. La garantía será del cinco por ciento.",
    f"{INDIVIDUALIZED} y por renglón.",
    f"{INDIVIDUALIZED} y deberá ser de al menos el diez por ciento del total.",
    f"{INDIVIDUALIZED}. El incumplimiento de dicho requisito provocará la desestimación de la oferta. "
    "Además deberá constituirse en pesos.",
    "La garantía de mantenimiento de la oferta deberá ser individualizada en ocasión de presentarse la oferta o "
    "constituirse en efectivo.",
    "La garantía de cumplimiento del contrato deberá ser individualizada en ocasión de presentarse la oferta",
    "La garantía de anticipo deberá ser individualizada en ocasión de presentarse la oferta",
])
def test_a6_a_requirement_with_another_demand_is_not_covered(offer, portal, text):
    """REQ-062 (A6, P3): el requisito pide algo más (o de otra garantía): queda abierto."""
    portal_data(portal, offer)
    stays_open(offer, guarantee_pair(text=text))


@pytest.mark.django_db
def test_a6_a_condition_that_names_another_guarantee_is_not_the_closed_form(offer, portal):
    """REQ-062 (A6, P3): la condición de otra garantía no se cubre con la de la oferta."""
    portal_data(portal, offer)
    other = "La garantía de cumplimiento deberá ser individualizada en ocasión de presentarse la oferta"
    stays_open(offer, guarantee_pair(records=[condition(other, "no_determinado")]))


@pytest.mark.django_db
def test_a6_p6_the_coverage_leaves_the_facts(offer, portal):
    """REQ-062 (A6, P6): regla, comparación y condición cubierta por el Portal en `facts`; la cita del Portal."""
    portal_data(portal, offer)
    pair = guarantee_pair()
    assert apply_rule(offer, pair) == "portal_cumple"
    facts = pair.combined.facts
    assert facts["regla"] == "portal_cumple" and facts["comparacion"]["estado"] == "coincide"
    assert [c for c in facts["condiciones"] if c.get("cubierta_por") == "portal"]
    assert pair.combined.portal


# =================================================================================================================
# P6 transversal
# =================================================================================================================

def test_p6_the_rules_version_is_v20():
    """P6: la versión de las reglas cambió con el cambio de lo que deciden."""
    from django.conf import settings
    assert settings.ASSESSMENT_RULES_VERSION == "reglas-v20"
