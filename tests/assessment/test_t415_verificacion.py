"""T-415, verificación plena (testeador evaluador): casos adversos propios de cada uno de los seis ajustes
(REQ-214, REQ-213, REQ-062; ADR-0093, ADR-0094; P3, P6). Textos inventados (P4); sin modelo y sin GPU.

Criterio: un «Cumple» de más es una propuesta firme errada. Cada caso dice qué debe salir; los que hoy NO salen así
quedaron como tests normales tras la corrección (registro `verificacion/T-415.md`).
"""

from decimal import Decimal
from types import SimpleNamespace

import pytest

from evaluon.assessment import combine, criteria, imposed, portal_facts, rules
from evaluon.portal import models as pm
from tests.assessment.test_comite_t257 import VAT, condition, pair_with  # noqa: F401
from tests.assessment.test_ordering import portal  # noqa: F401 - fixture
from tests.assessment.test_portal_facts import located as portal_located
from tests.assessment.test_portal_facts import pair_of as portal_pair_of
from tests.assessment.test_portal_facts import portal_data
from tests.assessment.test_t414_impuestas import CTX, done, pair_of, record
from tests.assessment.test_t415_portal import INDIVIDUALIZED, apply_rule, guarantee_pair, stays_open

FIXED_FULL = "Tanto los precios unitarios como los totales serán fijos e inamovibles"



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
    "Precios + IVA",
    "Precios más I. V. A.",
    "IVA no incluido",
    "No incluye IVA",
    "El IVA no está incluido",
    "los precios no incluyen\nel impuesto",
    "Precio neto de impuestos",
    "Los precios no incluyen IVA\n",
    "Los precios son sin I.V.A.",
    "Los precios son SIN IVA",
    "Importe sin impuestos nacionales",
    "Valores sin el impuesto al valor agregado",
    "Precios más impuestos",
    "Precios más los impuestos que correspondan",
    "los precios excluyen el IVA",
])
def test_a3_control_strong_forms_stop(text):
    """REQ-214 (A3, P3): control positivo, formas fuertes."""
    assert criteria.strong_price_talk(empty_pair(), talk_ctx(text)), text


@pytest.mark.parametrize("text", [
    "Los precios están expresados antes de IVA",
    "Importes previos a impuestos",
    "El IVA deberá añadirse al precio",
    "Los precios son anteriores al IVA",
    "Los precios se expresan antes de tributos",
    "El IVA, que como es sabido y habitual en las licitaciones públicas de este tipo de bienes, no se incluye",
    "Todos los precios son sin IVA",
])
def test_a3_forms_that_say_the_price_is_without_the_tax_are_strong(text):
    """REQ-214 (A3, P3): formas de decir que el precio no incluye el impuesto que la lista fuerte debería ver."""
    assert criteria.strong_price_talk(empty_pair(), talk_ctx(text)), text


@pytest.mark.parametrize("text", [
    "Renglón | Cantidad | Precio | IVA | Total\n1 | 10 | 100 | 21 | 121",
    "El IVA se discrimina en la factura",
    "IVA: 21%",
    "IVA (21 %)",
    "IVA $ 210",
    "Alícuota de IVA 21",
    "El IVA será facturado por separado",
    "el impuesto correrá por cuenta de la comitente",
    "los precios no contemplan el IVA",
    "los precios no comprenden impuestos",
    "los precios no contienen IVA",
    "los precios no integran el IVA",
    "El IVA se acumulará al valor cotizado",
    "IVA al veintiuno por ciento",
    "Precio de lista; el IVA queda fuera del precio",
    "El IVA queda fuera",
    "El IVA queda por fuera del precio",
    "Los precios exponen el valor antes de aplicar el impuesto",
    "Precios en pesos. El IVA no",
    "A los valores cotizados corresponde aplicar el IVA",
    "Se cotiza el precio unitario y, sobre ese valor y conforme la normativa vigente aplicable a la materia, "
    "corresponderá el tributo",
])
def test_a3_forms_outside_the_closed_list_go_to_the_directed_review(text):
    """REQ-214 (A3, decisión del Coordinador): la lista fuerte es corta y cerrada; estas formas (cifras, `$`, `%`,
    «no» solo, «queda fuera», «se acumulará»…) la oferta las nombra pero no frenan: la parte del IVA pasa a la
    revisión dirigida (forma `iva_portal`), la segunda barrera, y nunca sale «Cumple» directo."""
    assert criteria.price_talk(empty_pair(), talk_ctx(text))
    assert not criteria.strong_price_talk(empty_pair(), talk_ctx(text)), text


@pytest.mark.parametrize("text", [
    "Los precios se ajustarán por inflación",
    "Los precios son variables",
    "Los precios están sujetos a revisión",
    "Valores sujetos a redeterminación",
    "Los importes serán actualizados mensualmente",
    "Las cotizaciones se indexan por el dólar",
    "Los precios son netos",
    "Las tarifas se reajustan",
])
def test_a3_a_price_adjustment_near_a_price_noun_is_strong(text):
    """REQ-214 (A3): `ajust*`, `actualiz*`, `redetermin*`, `index*`, `reajust*`, `variables`, `sujeto a revisión` y
    `neto` cerca de un sustantivo de precio frenan."""
    assert criteria.strong_price_talk(empty_pair(), talk_ctx(text)), text


@pytest.mark.parametrize("text", [
    "Distribuidor exclusivo de la marca",
    "Exclusión de cobertura por guerra",
    "Prima: $ 12.000 más IVA sobre la póliza de caución",
    "No sujeta a ajustes por depreciación",
    "IVA Responsable Inscripto",
    "Percepciones y retenciones de IVA practicadas",
    "Variación del tipo de cambio de la moneda",
    "Revisión técnica del equipo",
])
def test_a3_loose_words_far_from_a_price_noun_or_the_tax_do_not_stop(text):
    """REQ-214 (A3, decisión del Coordinador): `exclu*`, `variaci*`, `ajust*`, `revis*`, `percepci*` y las cifras
    sueltas ya no frenan (textos de una póliza o de la oferta que no hablan del precio cotizado), salvo la frase
    cerrada que los une al impuesto o a un precio («más IVA», con «más» a 3 palabras del impuesto frena: ver la
    primera línea de este caso, que sí frena)."""
    strong = criteria.strong_price_talk(empty_pair(), talk_ctx(text))
    assert strong is text.startswith("Prima"), text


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

TOT = portal_facts.TOTAL


@pytest.mark.parametrize("fragment", [
    "Fecha 12/03/2026", "CUIT 20-12345678-9", "DNI 12345678", "Póliza Nº 1234567", "Póliza de caución 123.456",
    "Teléfono: 4567 8901", "CBU 0170099220000067797370", "Código postal 1425", "Av. Corrientes 1234",
    "Año 2026", "Ejercicio 2025", "Cantidad 150 unidades", "Cantidad: 2700 kg", "Renglón 100",
    "Plazo de entrega: 120 días", "Vigencia 365 días", "Peso 2500 kg", "Lote 450", "Item 300",
    "Garantía de mantenimiento: $ 5.000,00", "Garantía total $ 5.000,00", "Monto de la garantía 5000,00",
    "Prima de la póliza $ 5.000,00", "Total de unidades: 150", "Total 150",
    "Importe total de la póliza de caución $ 5.000,00",
])
def test_a4_a_loose_number_is_never_rescued_as_a_total(fragment):
    """REQ-062 (A4, corrección de la verificación, P3): solo el importe que sigue a un `$` con «total» en el rótulo
    rescata una coincidencia; un número suelto (identificador, año, cantidad, plazo, renglón) o el monto de otro
    concepto, nunca."""
    assert portal_facts.rescued_values(TOT, None, [fragment]) == [], fragment


def test_a4_control_the_total_after_a_dollar_sign_is_rescued():
    """REQ-062 (A4): control positivo: «Total Ofertado: $ …» (con o sin espacio tras el `$`) y «Total $ …» como primera palabra de la línea."""
    for text in ("Total Ofertado: $ 650000,00", "Total $650.000,00", "Cantidad de alternativas presentadas: 6 Total "
                 "Ofertado: $ 650000,00"):
        assert Decimal("650000.00") in portal_facts.rescued_values(TOT, None, [text]), text
    assert portal_facts.rescued_values(TOT, None, ["Total Ofertado: 650000,00"]) == []   # sin `$`: no
    assert portal_facts.rescued_values(portal_facts.GARANTIA, None, ["Total: $ 650000,00"]) == []
    assert portal_facts.rescued_values(portal_facts.CUIT, None, ["Total: $ 650000,00"]) == []


pytestmark_db = pytest.mark.django_db
TOTAL_REQ = "Indicar el precio total de la oferta."


def verdict_of(offer, portal_total, texts, datos):
    pair = portal_pair_of(TOTAL_REQ, combine.Combined(outcome="cumple", citations=[portal_located(t) for t in texts]),
                          datos=datos)
    return rules.apply(pair, SimpleNamespace(offer=offer)), pair


@pytest.mark.django_db
@pytest.mark.parametrize("portal_total, texts, datos", [
    ("150.00", ["Cantidad 150 unidades. Total Ofertado: $ 99.000,00"], ["Total Ofertado: $ 99.000,00"]),
    ("2026.00", ["Propuesta del año 2026. Total Ofertado: $ 99.000,00"], ["Total Ofertado: $ 99.000,00"]),
    ("5000.00", ["Garantía de mantenimiento: $ 5.000,00. Total Ofertado: $ 99.000,00"],
     ["Total Ofertado: $ 99.000,00"]),
    ("120.00", ["Plazo de entrega 120 días. Total Ofertado: $ 99.000,00"], ["Total Ofertado: $ 99.000,00"]),
    ("100.00", ["Renglón 100 | Total Ofertado: $ 99.000,00"], ["Total Ofertado: $ 99.000,00"]),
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
def test_a4_the_quantity_of_the_row_equal_to_the_portal_price_is_not_a_coincidence(offer, procedure, portal):
    """REQ-062 (A4, P3): la fila cotiza 6865 por kg y pide 2700 kg; el Portal tiene 2700 como precio de ese renglón
    (y otra cantidad). La ampliación no rescata nada: no hay cuenta cantidad × precio = total con el precio y la
    cantidad del Portal. (Sin importes en el texto la regla no afirma una diferencia, como en `13e9c4ba`.)"""
    from tests.assessment.test_portal_facts import line_quotes
    line_quotes(offer, procedure, portal, numbers=(1,), quoted=(1,))
    pm.PortalQuote.objects.filter(offer=offer).update(price=Decimal("2700.0000"))
    row = "1 1 ALIMENTO PARA PERROS 2700 kg precio 6865 total 18535500"
    assert portal_facts.rescued_values(portal_facts.COTIZACION, offer, [row]) == []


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


# A5: retirado completo en la corrección de la verificación (H3, H4): ver `verificacion/T-415.md`.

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
@pytest.mark.parametrize("form", [f for f in ["-", "N/D", "s/d", "sin dato", "No informada", "Pendiente"]])
def test_a6_a_placeholder_in_the_form_is_not_a_form(offer, portal, form):
    """REQ-062 (A6, P3): un marcador de «sin dato» en la forma no es una forma de garantía."""
    portal_data(portal, offer)
    pm.PortalGuarantee.objects.update(guarantee_form=form)
    stays_open(offer, guarantee_pair())


@pytest.mark.django_db
@pytest.mark.parametrize("datum", [
    "No se individualiza la garantía",
    "La garantía presentada no resulta individualizada",
    "La garantía no se individualizó en la oferta",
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
    assert settings.ASSESSMENT_RULES_VERSION == "reglas-v22"


# =================================================================================================================
# REVERIFICACIÓN (74dc71ba): A5 retirado; A4 rescata solo dos formas; A6 con negación verbal; A3 con lista acotada
# =================================================================================================================

def xf(h, *args):
    """Un caso que hoy muestra una fuga: `pytest.param` con xfail estricto y el número de hallazgo."""
    return pytest.param(*args, marks=pytest.mark.xfail(strict=True, reason=h))


def test_rv_a5_is_gone_from_the_code():
    """REQ-213 (A5 retirado): no queda `after_verifier` ni `closed_missing`."""
    from evaluon.assessment import signature
    assert not hasattr(signature, "after_verifier") and not hasattr(signature, "closed_missing")


# --- A4: el total ---------------------------------------------------------------------------------------------

@pytest.mark.parametrize("text", [
    "Total de la garantía $ 5.000,00",
    "Subtotal $ 5.000,00",
    "Total sin IVA $ 5.000,00",
    "Total IVA $ 5.000,00",
    "Total impuestos $ 5.000,00",
    "Total de la póliza de caución $ 5.000,00",
    "Total del anticipo $ 5.000,00",
    "Total\n$ 5.000,00",
    "Total de unidades 5000",
    "Total: 5.000,00",
    "Total Ofertado en USD u$s 5.000,00",
    "El total de la prima del seguro es $ 5.000,00",
])
def test_rv_a4_a_label_that_is_not_the_general_total_is_not_rescued(text):
    """REQ-062 (A4, P3): garantía, subtotal, sin IVA, impuestos, póliza, anticipo, sin `$`: no se rescata."""
    assert portal_facts.rescued_values(portal_facts.TOTAL, None, [text]) == [], text


@pytest.mark.parametrize("text", [
    "Total renglón 1 $ 5.000,00",
    "Total parcial $ 5.000,00",
    "Total alternativa 2 $ 5.000,00",
    "Total del renglón 3: $ 5.000,00",
    "Total tributos $ 5.000,00",
    "Total anterior $ 5.000,00",
    "Total mensual $ 5.000,00",
    "Total por unidad $ 5.000,00",
    "Total estimado del contrato anterior $ 5.000,00",
])
def test_rv_a4_a_partial_total_is_not_the_general_total(text):
    """REQ-062 (A4, P3): el total de un renglón, parcial, por unidad o de otro concepto no es el total general."""
    assert portal_facts.rescued_values(portal_facts.TOTAL, None, [text]) == [], text


@pytest.mark.django_db
@pytest.mark.parametrize("text", [
    "Total renglón 1 $ 150.000,00\nTotal Ofertado: $ 650.000,00",
    "Total parcial $ 150.000,00. Total general $ 650.000,00",
    "Total Ofertado: $ 650.000,00",
])
def test_rv_a4_two_totals_in_the_same_citation(offer, portal, text):
    """REQ-062 (A4, P3): el Portal informa el total del primer renglón (150.000) y la oferta dice 650.000 de total:
    solo el general cuenta; con el parcial igual al Portal no puede salir «Cumple» si el general difiere."""
    portal_data(portal, offer, total="150000.00")
    outcome, pair = verdict_of(offer, "150000.00", [text], ["Total Ofertado: $ 650.000,00"])
    assert outcome == "portal_falta_coincidencia", (outcome, pair.combined.explanation)


# --- A4: el renglón ---------------------------------------------------------------------------------------------

def quote_line(offer, procedure, portal, price, quantity):
    from tests.assessment.test_portal_facts import line_quotes
    line_quotes(offer, procedure, portal, numbers=(1,), quoted=(1,))
    pm.PortalQuote.objects.filter(offer=offer).update(price=Decimal(price), quantity=Decimal(quantity))


@pytest.mark.django_db
@pytest.mark.parametrize("row", [
    "1 | Descripción | 10 | $ 200,00 | $ 2.000,00",                       # el precio y la cantidad no son los del Portal
    "1 | 100 | 20 | $ 200,00 | $ 2.500,00",                               # la cuenta no cierra
    "1 | 100 | 20 | $ 150,00 | $ 3.000,00",                               # 100×20 no es 3000
    "Cantidad 20\nPrecio 100\nTotal $ 2.000,00",                           # en líneas distintas
])
def test_rv_a4_a_row_without_the_exact_account_is_not_rescued(offer, procedure, portal, row):
    """REQ-062 (A4, P3): el Portal tiene precio 100 y cantidad 20 para el renglón 1; el texto no trae la cuenta
    en una sola línea con esos dos números y su producto."""
    quote_line(offer, procedure, portal, "100", "20")
    found = portal_facts.rescued_values(portal_facts.COTIZACION, offer, [row])
    assert found == [], row


@pytest.mark.django_db
@pytest.mark.parametrize("row", [
    xf("H9", "1 | Código 100 | Plazo 20 días | Marca ACME | $ 200,00 | $ 2.000,00"),
    xf("H9", "Renglón 1: 100 piezas, 20 días de entrega, total $ 2.000,00; precio unitario $ 200,00"),
])
def test_rv_a4_the_account_holds_by_chance_with_numbers_that_are_not_price_and_quantity(offer, procedure, portal, row):
    """REQ-062 (A4, P3): el Portal dice precio 100 y cantidad 20; la oferta cotiza 200 por unidad y su total 2000.
    100 es un código o unas piezas y 20 unos días; 100 × 20 = 2000 es casualidad: no es el precio de la oferta."""
    quote_line(offer, procedure, portal, "100", "20")
    assert portal_facts.rescued_values(portal_facts.COTIZACION, offer, [row]) == [], row


@pytest.mark.django_db
@pytest.mark.xfail(strict=True, reason="H9")
def test_rv_a4_price_and_quantity_swapped(offer, procedure, portal):
    """REQ-062 (A4, P3): el Portal dice precio 100 y cantidad 50; la oferta pide 100 unidades a 50 (mismo total):
    el precio de la oferta (50) no es el del Portal (100)."""
    quote_line(offer, procedure, portal, "100", "50")
    row = "1 | ALIMENTO | Cantidad 100 | Precio unitario $ 50,00 | Total $ 5.000,00"
    assert portal_facts.rescued_values(portal_facts.COTIZACION, offer, [row]) == [], row


@pytest.mark.django_db
def test_rv_a4_the_real_row_is_rescued_control(offer, procedure, portal):
    """REQ-062 (A4): control positivo: precio, cantidad y total de la oferta son los del Portal."""
    quote_line(offer, procedure, portal, "100", "20")
    assert portal_facts.rescued_values(portal_facts.COTIZACION, offer, ["1 | X | 20 | $ 100,00 | $ 2.000,00"]) \
        == [Decimal("100.0000")]


@pytest.mark.django_db
def test_rv_a4_the_quantity_equal_to_the_price_case_against_the_previous_code(offer, procedure, portal):
    """REQ-062 (A4): el caso 6 de H1 (cantidad igual al precio del Portal): con el código actual no hay rescate."""
    quote_line(offer, procedure, portal, "2700", "100")
    row = "1 1 ALIMENTO PARA PERROS 2700 kg precio 6865 total 18535500"
    assert portal_facts.rescued_values(portal_facts.COTIZACION, offer, [row]) == []


# --- A6: negación verbal --------------------------------------------------------------------------------------

@pytest.mark.django_db
@pytest.mark.parametrize("datum", [
    "No se individualiza la garantía",
    "La garantía presentada no resulta individualizada",
    "La garantía no se individualizó en la oferta",
    "Nunca fue individualizada",
    "Tampoco individualiza la oferta",
    "Sin que se individualice la oferta",
    "No pudo individualizarse la garantía",
    "No logra individualizarla",
    "No permite individualizarla",
    "Ninguna garantía aparece individualizada",
    "La garantía quedó sin individualizar",
    "La garantía se presenta sin individualizarse",
    "No individualizándose la oferta, la póliza es genérica",
    "La póliza no la individualiza",
    "No consta que se haya individualizado",
    "No fue posible individualizarla",
    "NO SE INDIVIDUALIZA",
    "La oferta omite individualizar la garantía",
    "La garantía es genérica y nada la individualiza",
    "Se presenta una garantía que no distingue la oferta; no está individualizada",
])
def test_rv_a6_a_verbal_negation_keeps_the_point_open(offer, portal, datum):
    """REQ-062 (A6, P3): una negación del hecho (verbal o participio) deja el punto abierto."""
    portal_data(portal, offer)
    stays_open(offer, guarantee_pair(records=[condition(INDIVIDUALIZED, "no_determinado", datum)]))


@pytest.mark.django_db
def test_rv_a6_the_negation_in_the_group_explanation_keeps_it_open(offer, portal):
    """REQ-062 (A6, P3): la explicación del grupo que dice que no se individualizó frena."""
    portal_data(portal, offer)
    pair = guarantee_pair()
    pair.groups[0].explanation = "La garantía no se individualiza en la oferta."
    stays_open(offer, pair)


@pytest.mark.django_db
@pytest.mark.parametrize("datum", [
    "No consta mención a la individualización",
    "No se detalla la individualización por renglón",
    "Se presenta un pagaré",
])
def test_rv_a6_the_noun_does_not_stop_by_decision(offer, portal, datum):
    """REQ-062 (A6, decisión del Coordinador): el sustantivo no frena; la fuente es el Portal."""
    portal_data(portal, offer)
    assert apply_rule(offer, guarantee_pair(records=[condition(INDIVIDUALIZED, "no_determinado", datum)])) \
        == "portal_cumple"


@pytest.mark.django_db
@pytest.mark.parametrize("form", [f for f in [
    "sin datos", "no disponible", "a determinar", "no especificada", "no consta", "por definir", "sin especificar",
    "desconocida", "no informado", "a confirmar", "vacío"]] + ["N/A", "n/c", "--", "...", "NO", "ninguna", "TBD",
                                                               "s/d", "Sin dato", "No informada.", "Pendiente"])
def test_rv_a6_a_marker_is_not_a_form(offer, portal, form):
    """REQ-062 (A6, P3): un marcador de «sin dato» en la forma no es una forma de garantía."""
    portal_data(portal, offer)
    pm.PortalGuarantee.objects.update(guarantee_form=form)
    stays_open(offer, guarantee_pair())


# --- A3: la lista acotada ------------------------------------------------------------------------------------

@pytest.mark.parametrize("text", [
    "Los precios no incluyen\nIVA",
    "Los precios NO INCLUYEN I.V.A.",
    "Precios más I.V.A.",
    "Precios +IVA",
    "Precios + I.V.A.",
    "Los precios (más IVA)",
    "IVA no incluido en el precio",
    "Impuestos: no incluidos en el precio",
    "NO SE INCLUYEN IMPUESTOS",
    "El IVA, a diferencia de lo demás cotizado en la planilla de precios, no se incluye",
    "El IVA\nno se incluye",
    "El impuesto al valor agregado no se incluye",
    "Impuesto al Valor Agregado aparte",
    "Impuesto al Valor Agregado: más del 21%",
    "IVA adicional",
    "El IVA se adicionará",
    "Se adiciona IVA",
    "Se debe sumar el IVA",
    "Se deberá agregar el IVA",
    "Deberá añadirse IVA",
    "Se añadirá el impuesto",
    "Precios netos de IVA",
    "Neto de IVA",
    "IVA excluido",
    "Los impuestos excluidos",
    "Se excluye el IVA",
    "Se excluyen los impuestos",
    "IVA discriminado",
    "Los valores antes de IVA",
    "Importes previos al IVA",
    "Valores anteriores a impuestos",
    "Los precios no incluyen el IVA correspondiente",
    "Precios sin IVA",
    "Precios SIN IVA",
    "Precios sin I. V. A.",
    "Los precios se ajustarán por inflación",
    "Los precios son AJUSTABLES",
    "Las cotizaciones serán actualizadas",
    "Los importes se redeterminarán",
    "Precios indexados",
    "Los precios\nse reajustan",
    "Los precios son variables",
    "Valores netos",
    "Los precios están sujetos a revisión",
    "Precios sujetas a revision",
    "El precio unitario neto",
])
def test_rv_a3_every_form_of_the_closed_list_stops(text):
    """REQ-214 (A3, P3): una forma de la lista acotada frena por salto de línea, sigla con puntos, mayúsculas u
    orden de palabras dentro de la ventana."""
    assert criteria.strong_price_talk(empty_pair(), talk_ctx(text)), text


@pytest.mark.django_db
@pytest.mark.parametrize("page", [
    "Condición frente al IVA: Responsable Inscripto.",
    "IVA 21%.",
    "El IVA se acumulará al valor cotizado.",
    "Precio de lista; el IVA queda fuera del precio.",
    "El IVA no.",
    "I.V.A. Responsable Inscripto.",
    "Impuesto al Valor Agregado: Inscripto.",
    "Constancia de inscripción en IVA y tributos.",
])
def test_rv_a3_a_mention_outside_the_list_never_gives_cumple_without_the_review(offer, portal, page):
    """REQ-214 (A3, P3): (a) con la oferta nombrando el impuesto, la parte del IVA no sale «Cumple» directo; queda
    pendiente de la revisión dirigida."""
    from tests.assessment.test_t415_iva import applied, total_pair
    portal_data(portal, offer)
    pair = total_pair()
    applied(offer, pair, page)
    assert pair.combined.outcome != "cumple", (pair.rule, pair.combined.explanation)
    assert pair.rule != "portal_cumple"


@pytest.mark.django_db
@pytest.mark.parametrize("contradicts", ["si", "", "duda", "no_claro", None])
def test_rv_a3_b_a_review_that_contradicts_or_does_not_answer_never_gives_cumple(offer, portal, contradicts):
    """REQ-214 (A3, P3): (b) la revisión de la parte del IVA que contradice o no responde frena."""
    from tests.assessment.test_t415_iva import applied, reviewed, total_pair, WEAK
    portal_data(portal, offer)
    pair = total_pair()
    ctx = applied(offer, pair, WEAK)
    reviewed(pair, ctx, contradicts=contradicts)
    result = imposed.rule(pair, ctx)
    assert result is None or result.outcome != "cumple"


@pytest.mark.django_db
def test_rv_a3_a_tax_named_only_in_the_cited_text_also_goes_to_the_review(offer, portal):
    """REQ-214 (A3, P3): la mención del impuesto en lo que el modelo citó (no en los documentos) también evita el
    «Cumple» directo."""
    from tests.assessment.test_t415_iva import PESOS, IVA_PART, ctx_with
    portal_data(portal, offer)
    combined = combine.Combined(outcome="no_determinado", doubt="sin_dato", question="¿IVA?", exigence="condicion",
                                citations=[portal_located("Responsable Inscripto en IVA")])
    pair = pair_with(VAT, combined, [condition(PESOS, "cumple", "ARS"), condition(IVA_PART, "no_consta")],
                     absence_verdict=None)
    pair.rule = rules.apply(pair, ctx_with(offer, "Cotizamos en pesos."))
    assert pair.combined.outcome != "cumple" and pair.rule != "portal_cumple"


# =================================================================================================================
# CIERRE (bbcb0149): rótulo cerrado del total (H8) y negación + `individualiz…` (H10)
# =================================================================================================================

@pytest.mark.parametrize("text", [
    "Renglón 1 | Total $ 5.000,00",
    "Alternativa 2 total $ 5.000,00",
    "Parcial: total $ 5.000,00",
    "Por unidad - Total $ 5.000,00",
    "Mensual total $ 5.000,00",
    "Total de la oferta alternativa $ 5.000,00",
    "Cuota total $ 5.000,00",
    "Segundo año, total $ 5.000,00",
])
def test_cl_h8_a_label_that_is_not_the_closed_total_is_not_rescued(text):
    """REQ-062 (H8, P3): el total de un renglón, alternativa, mes o unidad con «total» antes del `$` y otras
    palabras alrededor no es el total general."""
    assert portal_facts.rescued_values(portal_facts.TOTAL, None, [text]) == [], text


@pytest.mark.parametrize("text", [
    "Total $ 5.000,00", "Total: $ 5.000,00", "TOTAL GENERAL: $ 5.000,00", "Total ofertado $ 5.000,00",
    "Total de la oferta: $ 5.000,00", "Total de la cotización $ 5.000,00", "Total cotizado: $ 5.000,00",
])
def test_cl_h8_control_the_closed_label_is_rescued(text):
    """REQ-062 (H8): control positivo."""
    assert portal_facts.rescued_values(portal_facts.TOTAL, None, [text]) == [Decimal("5000.00")], text


def test_cl_h8_two_different_amounts_with_the_label_do_not_rescue():
    """REQ-062 (H8, P3): dos importes distintos con el rótulo cerrado, en el mismo texto o en textos distintos."""
    assert portal_facts.rescued_values(portal_facts.TOTAL, None,
                                       ["Total $ 5.000,00\nTotal $ 9.000,00"]) == []
    assert portal_facts.rescued_values(portal_facts.TOTAL, None, ["Total: $ 5.000,00", "Total: $ 9.000,00"]) == []
    assert portal_facts.rescued_values(portal_facts.TOTAL, None,
                                       ["Total: $ 5.000,00", "Total: $ 5.000,00"]) == [Decimal("5000.00")] * 2


@pytest.mark.django_db
def test_cl_h8_a_row_total_with_the_label_after_other_words_against_an_unlabeled_general_amount(offer, portal):
    """REQ-062 (H8, P3): el Portal informa 150.000 (total del renglón 1); la oferta dice 650.000 de total (dato sin
    rótulo) y la cita trae «Renglón 1 | Total $ 150.000,00»: no es la coincidencia."""
    portal_data(portal, offer, total="150000.00")
    outcome, pair = verdict_of(offer, "150000.00", ["Renglón 1 | Total $ 150.000,00"], ["$ 650.000,00"])
    assert outcome == "portal_falta_coincidencia", (outcome, pair.combined.explanation)


@pytest.mark.django_db
@pytest.mark.parametrize("datum", [
    "Se omitió individualizar la garantía",
    "Faltó individualizar la garantía",
    "Faltan individualizar los datos de la oferta",
    "Ningún documento individualiza la garantía",
    "La garantía jamás fue individualizada",
    "Dejó de individualizarse la garantía",
    "Careció de toda posibilidad de ser individualizada",
    "Evitó individualizar la oferta",
    "Incapaz de individualizar la garantía",
    "La garantía dista de estar individualizada",
    "NO SE INDIVIDUALIZÓ",
    "Nadie la individualizó",
    "Tampoco la individualiza",
    "La oferta no individualizándose",
    "Sin individualizarla",
    "Ninguna individualiza",
])
def test_cl_h10_any_negation_with_an_individualiz_word_keeps_the_point_open(offer, portal, datum):
    """REQ-062 (H10, P3): negaciones con o sin la lista de palabras, antes o después del verbo."""
    portal_data(portal, offer)
    stays_open(offer, guarantee_pair(records=[condition(INDIVIDUALIZED, "no_determinado", datum)]))


@pytest.mark.django_db
@pytest.mark.parametrize("datum", [
    "No consta mención a la individualización",
    "No se detalla la individualización por renglón",
])
def test_cl_h10_the_noun_or_a_positive_datum_does_not_stop(offer, portal, datum):
    """REQ-062 (H10, decisión del Coordinador): el sustantivo y el dato afirmativo no frenan."""
    portal_data(portal, offer)
    assert apply_rule(offer, guarantee_pair(records=[condition(INDIVIDUALIZED, "no_determinado", datum)])) \
        == "portal_cumple"


@pytest.mark.django_db
@pytest.mark.parametrize("datum", [
    "La póliza individualiza la oferta",
    "Sin observaciones sobre las individualizaciones",
    "No se detalla la individualización; falta la individualización por renglón",
    "Ausencia de individualización",
])
def test_h13_any_verbal_form_or_the_noun_with_a_word_of_lack_stops(offer, portal, datum):
    """REQ-062 (H13, decisión del Coordinador): cualquier forma verbal o participio de «individualizar», con o sin
    negación, y el sustantivo junto a una palabra de falta (`falta`, `sin`, `ausencia`…) frenan."""
    portal_data(portal, offer)
    stays_open(offer, guarantee_pair(records=[condition(INDIVIDUALIZED, "no_determinado", datum)]))


@pytest.mark.parametrize("text", [
    "Cantidad de alternativas presentadas: 6 Total Ofertado: $ 100900600,00",
    "Total Ofertado: $ 650000,00",
    "Detalle | Total General: $ 650000,00",
])
def test_h12_the_qualified_label_rescues_anywhere_in_the_line(text):
    """REQ-062 (H12): «total» con calificador vale en cualquier lugar de la línea; la cuenta literal «cantidad de
    alternativas presentadas: N» (caso real 232) se exceptúa."""
    assert len(portal_facts.rescued_values(portal_facts.TOTAL, None, [text])) == 1


@pytest.mark.parametrize("text", [
    "Renglón 1 Total Ofertado: $ 5.000,00",
    "Opción 2: total general $ 5.000,00",
    "Lote 3 | Total cotizado $ 5.000,00",
    "Cuota mensual, total de la oferta $ 5.000,00",
    "Cantidad de alternativas presentadas: 6 Alternativa 2 Total Ofertado: $ 5.000,00",
    "Ítem 4 total de la cotización $ 5.000,00",
])
def test_h12_a_partial_word_before_the_qualified_label_does_not_rescue(text):
    """REQ-062 (H12, P3): una palabra de parcial en los 40 caracteres anteriores al rótulo calificado no rescata."""
    assert portal_facts.rescued_values(portal_facts.TOTAL, None, [text]) == []


# =================================================================================================================
# VEREDICTO FINAL (eb6a9bb6): variantes de redacción de las mismas dos compuertas (observaciones, lista de revisión)
# =================================================================================================================

@pytest.mark.xfail(strict=True, reason="H14")
@pytest.mark.parametrize("text", [
    "Sede Norte: Total general $ 5.000,00",
    "Anexo II - Total ofertado $ 5.000,00",
    "Zona 2 | Total general $ 5.000,00",
    "Semestre 1 total cotizado: $ 5.000,00",
    "Plan B: total de la oferta $ 5.000,00",
])
def test_fv_h14_a_qualified_total_after_other_partial_words_is_not_the_general_total(text):
    """REQ-062 (H14, observación): el rótulo calificado acepta cualquier palabra de parcial que no esté en la lista
    de `_BEFORE_QUALIFIER`."""
    assert portal_facts.rescued_values(portal_facts.TOTAL, None, [text]) == [], text


@pytest.mark.django_db
@pytest.mark.xfail(strict=True, reason="H15")
@pytest.mark.parametrize("datum", [
    "Insuficiente individualización de la garantía",
    "La individualización es dudosa",
    "La garantía está pendiente de individualización",
    "Se desconoce la individualización",
    "Individualización incompleta",
])
def test_fv_h15_a_noun_with_a_word_of_lack_outside_the_list_keeps_the_point_open(offer, portal, datum):
    """REQ-062 (H15, observación): el sustantivo solo frena junto a `_LACK`; otras palabras de falta pasan."""
    portal_data(portal, offer)
    stays_open(offer, guarantee_pair(records=[condition(INDIVIDUALIZED, "no_determinado", datum)]))
