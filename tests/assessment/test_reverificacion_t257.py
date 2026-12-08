"""T-257, reverificación (`verificacion/T-257.md`, 482b886): los 22 contraejemplos nuevos (N1 a N7),
con la decisión estricta del Coordinador: menos «cumple» automáticos, pero ninguno sin fundamento
(P3). Y los positivos que tienen que seguir dando «cumple»: el requisito negativo y el plazo de
mantenimiento con su prórroga (formas de R54 y R62 del caso-00, con textos inventados) y el IVA sin
mención. Textos inventados (P4); sin red ni modelo."""

from types import SimpleNamespace

import pytest

from evaluon.assessment import absence, combine, criteria, not_applicable, portal_facts, prompting
from tests.assessment.test_ajuste_t240 import chosen_form
from tests.assessment.test_comite_t257 import (
    NEGATIVE,
    OPTION,
    TITLES,
    VAT,
    apply,
    condition,
    option_verdict,
    pair_with,
    quoted,
)
from tests.assessment.test_ordering import portal  # noqa: F401 - `portal` es fixture
from tests.assessment.test_portal_facts import located, portal_data
from tests.assessment.test_verificacion_t257 import cited

pytestmark = pytest.mark.django_db

UNDETERMINED = combine.Combined(outcome="no_determinado", doubt="sin_dato", exigence="condicion")


def proposed(text, *, said="si", quote=None):
    """Lo que el paso de la ausencia deja en el par cuando el modelo contestó `said` con la cita `quote`
    (por omisión, el requisito entero); la propuesta pasa por `absence.proposal_of`, que comprueba la
    cita (T-395, REQ-207). Sin revisión: solo la que pide el candidato, y en estos tests la propuesta
    que no vale no la necesita."""
    answer = prompting.AbsenceAnswer("Lo que prohíbe el requisito.", text if quote is None else quote,
                                     said)
    proposal = absence.proposal_of(7, text, answer, origin={"oferta": 1, "numero": 1, "paso": 0})
    return absence.Verdict(proposal, absence.Review(contradicts="no") if proposal.valid else None)


def undetermined(**fields):
    return combine.Combined(**{"outcome": "no_determinado", "doubt": "sin_dato",
                               "exigence": "condicion", **fields})


# --- Positivos que siguen dando «cumple» ------------------------------------------------------------

NEGATIVE_LIKE_R54 = ("No se aceptarán ofertas condicionadas a futuros aumentos de costos o a "
                     "cualquier otra condición.")
TERM_LIKE_R62 = (
    "De acuerdo con lo establecido en el artículo 9 del reglamento de compras, los oferentes deberán "
    "mantener y garantizar, en el caso que corresponda, su oferta por un plazo de NOVENTA (90) días "
    "corridos contados a partir de la fecha del acto de apertura. El día de la apertura quedará "
    "excluido del cómputo del plazo. La oferta se considerará prorrogada automáticamente por un lapso "
    "igual al inicial y así sucesivamente.")


@pytest.mark.decision_literal
@pytest.mark.parametrize("text", [NEGATIVE_LIKE_R54, TERM_LIKE_R62])
def test_the_forms_of_r54_and_r62_are_still_met_by_absence(offer, text):
    """REQ-104, REQ-207 (decisiones del 2026-10-12, «Cumple por ausencia» y «En la misma fila del plazo»):
    la prohibición de condicionar, y el plazo de mantenimiento con su cómputo y su prórroga, sin nada
    del modelo sobre la condición, siguen «cumple por ausencia»: ahora porque el modelo los propone con
    una cita literal y la revisión no encuentra nada que los contradiga (antes, la lista cerrada)."""
    records = [condition("La oferta cumple lo que pide la oración", "no_consta")]
    name, result = apply(offer, pair_with(text, undetermined(), records))
    assert name == "cumple_por_ausencia" and result.outcome == "cumple"
    assert all(t in result.explanation for t in TITLES)


@pytest.mark.decision_literal
def test_the_vat_without_any_mention_is_still_presumed(offer, portal):
    """REQ-103 (decisión del 2026-10-12 «Precio del Portal = final con IVA»): si ni los documentos ni
    el modelo dicen nada del impuesto ni del precio, el IVA se presume y la celda es «cumple»."""
    portal_data(portal, offer)
    records = [condition("Cotizar en pesos argentinos", "cumple", "ARS"),
               condition("Incluir el IVA", "no_consta")]
    ctx_pages = [{"page": 1, "text": "Nota de presentación de la oferta de limpieza.",
                  "readable": True}]
    pair = pair_with(VAT, undetermined(), records)
    ctx = SimpleNamespace(offer=offer, offer_text=SimpleNamespace(documents=[SimpleNamespace(
        document=SimpleNamespace(title=TITLES[0]), pages=ctx_pages)]))
    from evaluon.assessment import rules

    assert rules.apply(pair, ctx) == "portal_cumple" and pair.combined.outcome == "cumple"


# --- N1: la ausencia, solo para la oración entera de una forma cerrada ------------------------------


@pytest.mark.decision_literal
@pytest.mark.parametrize("text, records", [
    ("No se aceptarán ofertas condicionadas. El oferente acompañará una declaración jurada de no "
     "condicionamiento de la oferta.",
     [condition("La oferta no está condicionada", "no_consta"),
      condition("Acompañar la declaración jurada de no condicionamiento", "no_consta")]),
    ("Se presentará una declaración jurada que indique el plazo de mantenimiento de la oferta.",
     [condition("Presentar la declaración jurada con el plazo de mantenimiento", "no_consta")]),
    ("La adjudicación quedará condicionada a la presentación del certificado de aptitud ambiental.",
     [condition("La adjudicación quedará condicionada a la presentación del certificado de "
                "aptitud ambiental", "no_consta")]),
])
def test_n1_a_document_named_in_the_sentence_is_never_absence(offer, text, records):
    """REQ-104 (N1a a N1c): si la oración nombra un documento, no es ausencia: «no se encontró el
    documento»."""
    combined = combine.Combined(outcome="sin_documento", exigence="documento")
    name, result = apply(offer, pair_with(text, combined, records))
    assert name != "cumple_por_ausencia" and result.outcome == "sin_documento"


@pytest.mark.decision_literal
@pytest.mark.parametrize("model", ["cumple", "no_determinado"])
def test_n2_a_datum_of_the_model_about_the_condition_stops_the_absence(offer, model):
    """REQ-104 (N2): el modelo describe una condición en el dato («queda sujeta a la aprobación del
    directorio»), aunque sin cita ubicada: no es ausencia ni «ninguno lo contradice»."""
    records = [condition("La oferta no está condicionada", "no_determinado",
                         "La oferta queda sujeta a la aprobación del directorio", model=model)]
    name, result = apply(offer, pair_with(NEGATIVE, undetermined(), records))
    assert name != "cumple_por_ausencia" and result.outcome == "no_determinado"
    assert "ninguno lo contradice" not in result.explanation


# --- N3: el IVA solo si la oferta no dice nada del impuesto ni del precio ---------------------------


@pytest.mark.decision_literal
def test_n3a_a_datum_about_net_prices_stops_the_vat(offer, portal):
    """REQ-103 (N3a): el dato del modelo dice «precios netos»: el IVA no se presume."""
    portal_data(portal, offer)
    quote = "Cotizamos en pesos argentinos."
    records = [cited("Cotizar en pesos", "cumple", quote, "pesos"),
               condition("Incluir el IVA", "no_determinado", "La planilla dice precios netos")]
    name, result = apply(offer, pair_with(VAT, undetermined(citations=[located(quote)]), records))
    assert result.outcome != "cumple"


@pytest.mark.decision_literal
def test_n3b_a_citation_with_net_prices_stops_the_vat(offer, portal):
    """REQ-103 (N3b; falla si se quita `PRICE_TALK`): la cita que sostiene «Cotizar en pesos» dice
    «Precios netos»: no hay otra guarda que lo frene, y el IVA no se presume."""
    portal_data(portal, offer)
    quote = "Precios netos en pesos argentinos."
    records = [cited("Cotizar en pesos", "cumple", quote, "pesos argentinos"),
               condition("Incluir el IVA", "no_consta")]
    name, result = apply(offer, pair_with(VAT, undetermined(citations=[located(quote)]), records))
    assert result.outcome != "cumple" and "iva_precio_final_portal" not in str(
        result.facts.get("criterios"))


def test_n3b_without_price_talk_the_vat_would_be_presumed(offer, portal, monkeypatch):
    """REQ-103: el control de la prueba anterior. Sin `PRICE_TALK` («netos»), el mismo par daría
    «cumple»: es esa guarda la que lo frena."""
    portal_data(portal, offer)
    monkeypatch.setattr(criteria, "PRICE_TALK", criteria.re.compile(r"(?!x)x"))
    quote = "Precios netos en pesos argentinos."
    records = [cited("Cotizar en pesos", "cumple", quote, "pesos argentinos"),
               condition("Incluir el IVA", "no_consta")]
    name, result = apply(offer, pair_with(VAT, undetermined(citations=[located(quote)]), records))
    assert result.outcome == "cumple"


def test_n3c_a_price_update_in_the_datum_is_not_a_fixed_price(offer, procedure, portal):
    """REQ-103, REQ-104 (N3c): el dato dice que los precios se actualizan por un índice: ni ausencia
    ni «cumple»."""
    quoted(procedure, offer, portal)
    text = "Cotizar el valor unitario de cada renglón; los precios serán fijos e inamovibles."
    records = [condition("Cotizar el valor unitario de cada renglón", "cumple", "100.0000"),
               condition("Los precios son fijos e inamovibles", "no_determinado",
                         "La planilla dice que los precios se actualizan por el índice de precios")]
    name, result = apply(offer, pair_with(text, undetermined(), records))
    assert result.outcome != "cumple" and "Cumple por ausencia" not in result.explanation


def test_the_offer_documents_that_talk_about_the_tax_stop_the_vat(offer, portal):
    """REQ-103 (decisión del Coordinador): si los documentos de la oferta hablan del impuesto o del
    precio («más IVA»), aunque el modelo no lo cite, el IVA no se presume."""
    portal_data(portal, offer)
    records = [condition("Cotizar en pesos argentinos", "cumple", "ARS"),
               condition("Incluir el IVA", "no_consta")]
    pages = [{"page": 1, "text": "Los precios de la planilla son más IVA.", "readable": True}]
    ctx = SimpleNamespace(offer=offer, offer_text=SimpleNamespace(documents=[SimpleNamespace(
        document=SimpleNamespace(title=TITLES[0]), pages=pages)]))
    from evaluon.assessment import rules

    pair = pair_with(VAT, undetermined(), records)
    rules.apply(pair, ctx)
    assert pair.combined.outcome != "cumple"


# --- N4: lo que la oración pide además ----------------------------------------------------------------


@pytest.mark.decision_literal
@pytest.mark.parametrize("text", [
    "Los precios serán fijos e inamovibles y la oferta indicará el plazo de entrega.",
    "Los oferentes deberán mantener su oferta por sesenta días y acompañar el certificado de "
    "capacidad financiera.",
    "La oferta no podrá estar condicionada y deberá indicar el plazo de entrega en días hábiles.",
    "El oferente cotizará el valor unitario de cada renglón; los precios serán fijos e inamovibles, "
    "incluirán los impuestos y se expresarán en moneda nacional.",
])
def test_n4_a_sentence_that_asks_something_else_is_not_absence(offer, text):
    """REQ-104, REQ-207 (N4a, N4b, N4c, N4e; reescribe la que decía que la oración entera tenía que
    ser la forma cerrada): con otra exigencia (el plazo de entrega, un certificado, el valor unitario),
    no hay ausencia. Las tres primeras piden un dato o un documento: el veto del código las excluye
    aunque el modelo las proponga; la cuarta (valor unitario y moneda) no la veta el código: la frena
    el «no» del modelo, y sin ese «no» el sistema la daría por ausencia (límite de la propuesta)."""
    records = [condition(text.rstrip("."), "no_consta")]
    if criteria.vetoed(text):
        name, result = apply(offer, pair_with(text, undetermined(), records))   # el modelo la propone
    else:
        assert text.startswith("El oferente cotizará el valor unitario")
        name, result = apply(offer, pair_with(text, undetermined(), records,
                                              absence_verdict=proposed(text, said="no")))
    assert name != "cumple_por_ausencia" and result.outcome != "cumple"


@pytest.mark.decision_literal
@pytest.mark.parametrize("with_condition", [True, False])
def test_n4d_the_portal_does_not_bring_color_or_size(offer, procedure, portal, with_condition):
    """REQ-103 (N4d): el Portal no trae color ni talle: con una condición o sin condiciones, no es
    «cumple»."""
    quoted(procedure, offer, portal)
    text = "Cotizar por renglón indicando el color y el talle de cada prenda."
    records = ([condition("Cotizar por renglón indicando el color y el talle", "no_consta")]
               if with_condition else [])
    combined = undetermined() if with_condition else combine.Combined(outcome="sin_documento")
    name, result = apply(offer, pair_with(text, combined, records, items=[1, 2]))
    assert result.outcome != "cumple" and name != "portal_cumple"


# --- N5: el Portal, solo con exactamente un dato de su lista -------------------------------------------


@pytest.mark.decision_literal
@pytest.mark.parametrize("with_condition", [True, False])
def test_n5b_a_reference_and_a_name_are_not_portal_data(offer, portal, with_condition):
    """REQ-103 (N5b): la referencia de la póliza y la denominación de quien la otorga no son datos
    del Portal: no es «cumple»."""
    portal_data(portal, offer)
    text = ("En el Paso 4 Ingreso de Garantía se consignará la referencia de la póliza y la "
            "denominación de la empresa que la otorga.")
    records = ([condition("Consignar la referencia de la póliza y la denominación de la empresa",
                          "no_consta")] if with_condition else [])
    combined = undetermined() if with_condition else combine.Combined(outcome="sin_documento")
    name, result = apply(offer, pair_with(text, combined, records))
    assert result.outcome != "cumple" and name != "portal_cumple"


@pytest.mark.decision_literal
@pytest.mark.parametrize("text", [
    "Los oferentes cotizarán íntegramente cada renglón.",
    "Se cotizará el volumen requerido en cada renglón.",
    "Se cotizarán los kilos pedidos de cada renglón.",
])
def test_n5c_a_quantity_said_with_another_unit_is_not_resolved(offer, procedure, portal, text):
    """REQ-103 (N5c): con 4 de 10 unidades cotizadas, «íntegramente», «el volumen» o «los kilos» no
    son el dato de cantidad del Portal: no es «cumple»."""
    quoted(procedure, offer, portal, asked="10", offered="4")
    name, result = apply(offer, pair_with(text, combine.Combined(outcome="sin_documento"),
                                          items=[1, 2]))
    assert result.outcome == "no_determinado" and name != "portal_cumple"


# --- N6: «no aplica» solo con el campo `usa_opcion` en «no» ----------------------------------------------


@pytest.mark.decision_literal
def test_n6_not_applicable_comes_only_from_the_answer_of_the_condition_step(offer):
    """REQ-103, REQ-105, REQ-205 (N6; reescrito en T-394): el modelo explica que la oferta es una
    cooperativa, sin dato ni cita; la regla no lee el campo `usa_opcion` ni el texto sino la respuesta del
    paso de la condición: si no se sabe, «no determinado» con la pregunta; si se da, se evalúa; solo si no
    se da, «no aplica». Antes leía `usa_opcion`: sin «no», «no determinado» (`opcion_sin_determinar`);
    con «si», se evalúa; con «no», «no aplica» (`opcion_no_usada`)."""
    explanation = ("La nota de presentación declara que el oferente es una cooperativa de trabajo, "
                   "pero no se adjunta la constancia de matrícula.")
    records = [condition("Acompañar la constancia de matrícula", "no_determinado")]
    name, result = apply(offer, pair_with(OPTION, undetermined(explanation=explanation), records,
                                          opcion="mipyme",
                                          verdict=option_verdict("no_se_sabe", why="contradiccion")))
    assert name == "condicion_sin_determinar" and not not_applicable.is_not_applicable(result)
    name, result = apply(offer, pair_with(OPTION, undetermined(explanation=explanation), records,
                                          opcion="mipyme", option_use="si",
                                          verdict=option_verdict("se_da")))
    assert name not in ("condicion_no_se_da", "condicion_sin_determinar")
    name, result = apply(offer, pair_with(OPTION, undetermined(), [], opcion="mipyme",
                                          option_use="no", verdict=option_verdict()))
    assert name == "condicion_no_se_da"


def test_the_option_field_is_read_from_the_model_output():
    """REQ-105, REQ-106: `usa_opcion` está en el esquema de la instrucción vigente, en su orden, y se
    lee de la salida del modelo («si», «no», «no_consta»)."""
    from evaluon.assessment import prompting

    schema = prompting.evaluation_schema(["D1"], [], [])
    order = list(schema["properties"])
    assert order.index("exigencia") + 1 == order.index("usa_opcion")
    assert "usa_opcion" in schema["required"]
    assert schema["properties"]["usa_opcion"]["enum"] == ["si", "no", "no_consta"]
    import json

    from tests.assessment.fakes import says

    raw = {**says("no_determinado"), "usa_opcion": "no"}
    assert prompting.parse_evaluation(json.dumps(raw), ["D1"], []).option_use == "no"
    with pytest.raises(prompting.InvalidOutput):
        prompting.parse_evaluation(json.dumps({**raw, "usa_opcion": "tal vez"}), ["D1"], [])
    assert "\"usa_opcion\"" in prompting.load_prompt("evaluacion")


# --- N7: la presentación física, solo como obligación del oferente al ofertar ------------------------


@pytest.mark.decision_literal
@pytest.mark.parametrize("text", [
    "Las consultas podrán presentarse en la Mesa de Entradas y deberán indicar el número del "
    "procedimiento.",
    "El adjudicatario deberá entregar los bienes en la Mesa de Entradas del organismo.",
])
def test_n7_a_presentation_that_is_not_the_offerors_at_the_offer_is_not_no_cumple(offer, text):
    """REQ-104 (N7a, N7b): el «deberán» que no es de la presentación, o la obligación del
    adjudicatario en la ejecución, no son la presentación física de la oferta: no es «no cumple»."""
    name, result = apply(offer, pair_with(text, combine.Combined(outcome="sin_documento")))
    assert name != "presentacion_fisica_no_consta" and result.outcome != "no_cumple"


def test_the_offerors_physical_presentation_at_the_offer_is_still_no_cumple(offer, portal):
    """REQ-104: «el oferente deberá presentar… en Mesa de Entrada» y no consta: «no cumple» con el
    aviso de que puede faltar cargarlo."""
    chosen_form(portal, offer, "Pagare")
    text = "El oferente deberá presentar el original del pagaré en la Mesa de Entrada del organismo."
    name, result = apply(offer, pair_with(text, combine.Combined(outcome="sin_documento")))
    assert name == "presentacion_fisica_no_consta" and "Puede faltar cargarlo" in result.explanation
    assert portal_facts  # el Portal no interviene: la presentación física decide antes


def test_the_option_rule_reads_the_option_names_the_matrix_stores():
    """REQ-103 (interfaz con T-258): la regla lee `Requirement.proposed["opcion"]` con los nombres
    que guarda la matriz (`extraction.OPTIONS`), y cada uno tiene su texto; vacío, no rige."""
    from evaluon.assessment import options
    from evaluon.tenders.proposal import extraction

    for name in extraction.OPTIONS:
        requirement = SimpleNamespace(proposed={extraction.KEY_OPTION: name})
        assert options.option_of(requirement) == name and options.label(name)
    assert options.option_of(SimpleNamespace(proposed={extraction.KEY_OPTION: ""})) == ""
    assert options.option_of(SimpleNamespace(proposed={})) == ""


# --- Tercera pasada (b768b01): Q1 a Q14 y las guardas S1 y S6 ----------------------------------


@pytest.mark.decision_literal
@pytest.mark.parametrize("text", [
    "No se aceptarán ofertas condicionadas a la aprobación de su directorio, y los oferentes "
    "cotizarán en dólares estadounidenses.",
    "Los oferentes deberán mantener su oferta por el plazo que cada oferente establezca en su "
    "propuesta y nunca menos de treinta días.",
    "No se aceptarán ofertas condicionadas a la variación del tipo de cambio, y el oferente cotizará "
    "con un descuento del diez por ciento sobre el precio de lista.",
])
@pytest.mark.parametrize("how", ["the model says no", "the quote is not literal"])
def test_q1_q2_q13_another_demand_in_the_same_sentence_is_not_met_by_absence(offer, text, how):
    """REQ-104, REQ-207 (Q1, Q2, Q13; reescribe `test_q1_q2_q13_another_demand_in_the_same_sentence_is_
    not_absence`, que decía con `criteria.by_absence` que la lista cerrada no admitía otra exigencia en
    la oración): una oración que pide además la moneda, que la oferta fije su plazo o un descuento no
    es una prohibición o una regla supletoria pura. Lo dice el modelo («no»), o su propuesta no trae
    una cita literal del requisito: no hay propuesta y la ausencia no rige."""
    verdict = (proposed(text, said="no") if how == "the model says no"
               else proposed(text, quote="Los precios son fijos e inamovibles"))
    assert not verdict.proposal.valid
    records = [condition("La oferta no está condicionada", "no_consta"),
               condition("Lo demás que pide la oración", "no_consta")]
    name, result = apply(offer, pair_with(text, undetermined(), records, absence_verdict=verdict))
    assert name != "cumple_por_ausencia" and result.outcome != "cumple"


@pytest.mark.decision_literal
@pytest.mark.parametrize("text, records", [
    # Q3: el modelo deja una sola condición y omite el color y el talle
    ("Cotizar por renglón indicando el color y el talle de cada prenda.",
     [condition("Cotizar por renglón", "no_consta")]),
    # Q14: el modelo omite la mano de obra y los materiales
    ("Cotizar el precio total en pesos, discriminando la mano de obra y los materiales.",
     [condition("Cotizar el precio total en pesos", "no_consta")]),
])
def test_q3_q14_the_portal_looks_at_the_pliego_sentence_not_the_conditions(
        offer, procedure, portal, text, records):
    """REQ-103 (Q3, Q14; bloqueante de la tercera pasada): si el modelo omite una exigencia, el Portal
    no da «cumple»: decide la oración del pliego, digan lo que digan las condiciones."""
    quoted(procedure, offer, portal)
    name, result = apply(offer, pair_with(text, undetermined(), records, items=[1, 2]))
    assert result.outcome != "cumple" and name != "portal_cumple"


@pytest.mark.decision_literal
@pytest.mark.parametrize("text", [
    "Los oferentes cotizarán íntegramente cada renglón.",
    "Se cotizará el volumen requerido en cada renglón.",
    "Se cotizarán los kilos pedidos de cada renglón.",
])
def test_n5c_with_the_models_condition_is_not_cumple(offer, procedure, portal, text):
    """REQ-103 (N5c con la condición del modelo «Cotizar lo pedido de cada renglón»): con 4 de 10
    unidades cotizadas, no es «cumple»."""
    quoted(procedure, offer, portal, asked="10", offered="4")
    records = [condition("Cotizar lo pedido de cada renglón", "no_consta")]
    name, result = apply(offer, pair_with(text, undetermined(), records, items=[1, 2]))
    assert result.outcome != "cumple" and name != "portal_cumple"


def test_the_guarantee_with_its_legal_reference_is_still_resolved_by_the_portal(offer, portal):
    """REQ-103: la remisión a la norma y el umbral de monto no piden nada: la garantía del cinco por
    ciento del monto total ofertado sigue «cumple» con la cita del Portal (positivo)."""
    portal_data(portal, offer, amount="21750.00", total="435000.00")
    text = ("Si la oferta superase el monto indicado en la sub-cláusula anterior, conforme lo "
            "previsto en el artículo 9 del reglamento de compras, sus complementarias y/o "
            "modificatorias, el oferente deberá integrar junto con la oferta una garantía de "
            "mantenimiento de la oferta. La misma deberá ser efectuada por el CINCO POR CIENTO (5%) "
            "del monto total ofertado.")
    records = [condition("La garantía es del cinco por ciento del monto total ofertado",
                         "no_consta")]
    name, result = apply(offer, pair_with(text, undetermined(), records))
    assert name == "portal_cumple" and result.outcome == "cumple"


@pytest.mark.decision_literal
@pytest.mark.parametrize("page", [
    "Los precios cotizados no contemplan el gravamen correspondiente.",
    "Precios unitarios más I.V.A.",
])
def test_q6_q7_the_tax_said_with_a_dotted_acronym_or_gravamen_stops_the_vat(offer, portal, page):
    """REQ-103 (Q6, Q7): «gravamen» y «I.V.A.» con puntos frenan el criterio del IVA."""
    from evaluon.assessment import rules

    portal_data(portal, offer)
    records = [condition("Cotizar en pesos argentinos", "cumple", "ARS"),
               condition("Incluir el IVA", "no_consta")]
    pages = [{"page": 1, "text": page, "readable": True}]
    ctx = SimpleNamespace(offer=offer, offer_text=SimpleNamespace(documents=[SimpleNamespace(
        document=SimpleNamespace(title=TITLES[0]), pages=pages)]))
    pair = pair_with(VAT, undetermined(), records)
    rules.apply(pair, ctx)
    assert pair.combined.outcome != "cumple"


def test_s1_the_absence_needs_the_requirement_to_be_a_condition(offer):
    """REQ-104 (guarda S1): con todo lo demás en orden (la oración entera de la forma, sin nada del
    modelo), si la exigencia es «documento» no hay ausencia."""
    records = [condition("La oferta no está condicionada", "no_consta")]
    combined = undetermined(exigence="documento")
    name, result = apply(offer, pair_with(NEGATIVE_LIKE_R54, combined, records))
    assert name != "cumple_por_ausencia"


def test_s6_a_later_stage_said_in_passive_is_not_a_physical_presentation(offer):
    """REQ-104 (guarda S6): «Los bienes deberán ser entregados en la Mesa de Entradas por el
    adjudicatario» es de la ejecución del contrato, no de la oferta: no es «no cumple»."""
    text = "Los bienes deberán ser entregados en la Mesa de Entradas por el adjudicatario."
    name, result = apply(offer, pair_with(text, combine.Combined(outcome="sin_documento")))
    assert name != "presentacion_fisica_no_consta" and result.outcome != "no_cumple"


# --- Cuarta pasada (92b1c7a): P5b, P5c y P5f, y sus controles --------------------------------------


@pytest.mark.decision_literal
@pytest.mark.parametrize("text, records", [
    # P5b: «seguro» suelto no es el seguro de caución
    ("El precio total incluirá el seguro.", [condition("El precio total incluye el seguro",
                                                       "no_consta")]),
    # P5c: el mantenimiento del bien no es la garantía de mantenimiento de la oferta
    ("El precio total de la oferta incluirá el mantenimiento.",
     [condition("El precio total incluye el mantenimiento", "no_consta")]),
])
def test_p5b_p5c_insurance_and_maintenance_alone_are_not_portal_data(
        offer, procedure, portal, text, records):
    """REQ-103 (P5b, P5c): «seguro» solo vale como «seguro de caución» y «mantenimiento» solo como
    «mantenimiento de la oferta»: sueltos, el Portal no los muestra y no hay «cumple»."""
    quoted(procedure, offer, portal)
    name, result = apply(offer, pair_with(text, undetermined(), records))
    assert result.outcome != "cumple" and name != "portal_cumple"


@pytest.mark.decision_literal
def test_p5f_the_currency_of_the_guarantee_is_not_a_portal_datum(offer, portal):
    """REQ-103 (P5f): la moneda es un dato del total y de la cotización, no de la garantía: con el
    monto en dólares pedido para la garantía, el Portal no resuelve aunque el 5 % coincida."""
    portal_data(portal, offer, amount="21750.00", total="435000.00")
    text = ("La garantía de mantenimiento de oferta será del cinco por ciento del total cotizado y su "
            "monto se expresará en dólares estadounidenses.")
    records = [condition("La garantía es del cinco por ciento del total cotizado", "no_determinado"),
               condition("El monto se expresa en dólares estadounidenses", "no_determinado")]
    name, result = apply(offer, pair_with(text, undetermined(), records))
    assert result.outcome != "cumple" and name != "portal_cumple"


@pytest.mark.parametrize("text, kind", [
    ("Constituir una garantía de mantenimiento de la oferta del cinco por ciento (5 %) del monto "
     "cotizado.", "garantia"),
    ("Indicar el precio total de la oferta en pesos argentinos.", "total"),
    ("Cotizar el valor unitario de cada renglón.", "cotizacion"),
])
def test_p5_controls_the_portal_still_resolves_its_list(offer, procedure, portal, text, kind):
    """REQ-103 (controles de la cuarta pasada): la garantía del 5 % (el Portal la informa en pesos),
    el total cotizado y los precios por renglón siguen «cumple» con la cita del Portal."""
    quoted(procedure, offer, portal)
    records = [condition(text.rstrip("."), "no_consta")]
    name, result = apply(offer, pair_with(text, undetermined(), records))
    assert name == "portal_cumple" and result.outcome == "cumple", (name, result.explanation)
    assert result.portal and result.facts["portal"]["tipo"] == kind
