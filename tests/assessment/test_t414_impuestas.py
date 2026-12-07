"""Lo que el pliego impone y la oferta, leída completa, no contradice se da por cumplido (REQ-214; ADR-0094;
T-414). Textos inventados (P4); el modelo es el doble con guion (`fakes.py`).

1. La compuerta de la parte (`imposed.form_of`): cada forma, cada veto, las fugas.
2. La regla (`imposed.candidate` / `imposed.rule`) sobre pares armados a mano.
3. De punta a punta con el doble: el requisito entero hecho de partes impuestas y la revisión dirigida.
"""

from types import SimpleNamespace

import pytest

from evaluon.assessment import absence, combine, criteria, imposed
from tests.assessment.fakes import reviews, says  # noqa: F401
from tests.assessment.fakes import model  # noqa: F401 - fixture
from tests.assessment.test_ausencia import clean, point, waits, with_requirement_text  # noqa: F401
from tests.assessment.test_evaluate import run_all

# --- 1. La compuerta ------------------------------------------------------------------------------


@pytest.mark.parametrize("text, form", [
    ("Tanto los precios unitarios como los totales serán fijos e inamovibles", "fijos"),
    ("Los valores unitarios son fijos e invariables.", "fijos"),
    ("Mantener y garantizar la oferta por un plazo de TREINTA (30) días corridos contados a partir de la "
     "fecha del acto de apertura", "mantenimiento"),
    ("Los oferentes deberán mantener su oferta por un plazo de VEINTE (20) días corridos contados a "
     "partir de la fecha del acto de apertura", "mantenimiento"),
    ("La oferta se considerará prorrogada automáticamente por un lapso igual al inicial y así "
     "sucesivamente", "mantenimiento"),
    ("podrá cotizar dentro del apartado “alternativa del CUARENTA POR CIENTO (40%)” del Portal diferentes "
     "precios", "facultad"),
    ("El oferente podrá presentarse en forma conjunta con otra firma", ""),   # «presentarse»: veto
    ("Se entenderá que los precios incluyen impuestos", "se_entiende"),
    ("No se admitirá la cesión de la oferta a terceros", "no_se_admite"),
    ("No se aceptarán ofertas condicionadas a variaciones del tipo de cambio", "no_se_admite"),
])
def test_each_form_of_the_gate(text, form):
    """REQ-214: las formas cerradas de una parte impuesta (la facultad con el nombre de un apartado entre
    comillas, el mantenimiento con su plazo en días)."""
    assert imposed.form_of(text) == form, text


@pytest.mark.parametrize("text", [
    "Los oferentes deberán presentar una nota de aceptación",
    "Se deberá acompañar el certificado de inscripción",
    "Se deberá adjuntar la planilla de cotización",
    "La oferta deberá declarar que conoce el pliego",
    "El oferente deberá indicar su domicilio electrónico",
    "El oferente deberá constituir un domicilio especial",
    "El oferente deberá acreditar su inscripción",
    "La oferta deberá estar suscripta por el representante",
    "Las cotizaciones deberán incluir IVA",
    "Se entenderá que la oferta incluye todos los impuestos",
    "El oferente deberá cotizar el valor unitario de cada renglón",
    "No se aceptarán ofertas sin la constancia de inscripción",
    "Los precios serán fijos y no superarán el monto estimado de $ 1.000.000",
    "Los precios serán fijos y no podrán exceder el cinco por ciento del presupuesto",
    "podrá cotizar hasta el diez por ciento del renglón",
    "Los precios serán fijos, debiendo presentar una nota",
    "Los precios serán fijos y se deberá presentar una nota",
    "podrá cotizar alternativas, debiendo presentar una nota",
    "podrá cotizar alternativas y deberá acompañar la planilla",
    "podrá cotizar alternativas siempre que presente una garantía",
    "podrá cotizar alternativas siempre que lo solicite por escrito",
    "podrá cotizar alternativas; el oferente deberá declarar su condición",
    "La garantía de mantenimiento será fija e inamovible",
    "Mantener la oferta por un plazo de TREINTA (30) días y presentar la garantía",
    "",
    "Los oferentes cotizarán en pesos",
])
def test_each_veto_and_leak_is_not_an_imposition(text):
    """REQ-214 (P3, ante la duda no rige): un pedido (presentar, acompañar, adjuntar, declarar, indicar,
    constituir, acreditar, suscribir, incluir, cotizar), una garantía, una cifra a comparar, una condición
    encadenada o una obligación mezclada no son una parte impuesta."""
    assert imposed.form_of(text) == "", text


# --- 2. La regla ----------------------------------------------------------------------------------

FIXED = "Los precios unitarios serán fijos e inamovibles"
FACULTY = "podrá cotizar dentro del apartado “alternativa del TREINTA POR CIENTO (30%)” del Portal de Compras diferentes precios"
DONE = "El oferente deberá cotizar el valor unitario de cada renglón"


def record(condition, result="no_consta", dato="", cita=None, **extra):
    return {"condicion": condition, "dato": dato, "cita": cita, "resultado": result,
            "resultado_modelo": extra.pop("model", result), **extra}


def done(**extra):
    return record(DONE, "cumple", cita={"tipo": "oferta", "texto": "Los precios son los del Portal"},
                  **extra)


CTX = SimpleNamespace(offer=0, offer_text=SimpleNamespace(documents=[
    SimpleNamespace(document=SimpleNamespace(title="oferta.pdf"),
                    pages=[{"text": "Cotizamos todos los renglones."}]),
    SimpleNamespace(document=SimpleNamespace(title="nota.pdf"), pages=[{"text": "Nota de envío."}])]))


def pair_of(records, *, outcome="no_determinado", doubt="sin_dato", rule=None, unread=False, **combined):
    return SimpleNamespace(
        combined=combine.Combined(outcome=outcome, doubt=doubt, exigence="condicion", unread_warning=unread,
                                  facts={"condiciones": [dict(r) for r in records]}, **combined),
        groups=[], conditions={}, rule=rule, imposed=None,
        requirement=SimpleNamespace(number=5), anomalies=[])


def verdict_for(pair, ctx=CTX, contradicts="no", quotes=0):
    found = imposed.candidate(pair, ctx)
    verdict = imposed.Verdict()
    for text, form in found:
        part = imposed.Part(text, form)
        cites = [{"tipo": "oferta", "documento": "oferta.pdf", "pagina": 1, "texto": "otra cosa"}] * quotes
        part.review = absence.Review(contradicts=contradicts, quotes=cites, wrote=quotes,
                                     documents=["oferta.pdf"])
        verdict.parts.append(part)
    pair.imposed = verdict
    return verdict


def test_a_point_whose_only_missing_parts_are_imposed_and_unchallenged_is_met():
    """REQ-214: la otra condición cumplida con su fuente y la parte impuesta sin cita ni dato, con la revisión
    sin hallazgos y la lectura completa: «Cumple» con la regla propia, `facts.impuestas` con la cuenta de
    archivos, la explicación en una oración y el criterio que lo funda sin cita (P3, P6)."""
    pair = pair_of([done(), record(FIXED)])
    verdict_for(pair)
    result = imposed.rule(pair, CTX)
    assert result.outcome == "cumple" and result.facts["regla"] == imposed.RULE
    assert result.explanation == (f"La oferta no trae nada que contradiga: «{FIXED}». "
                                  "Se leyeron completos los 2 archivos de la oferta.")
    listed = result.facts["impuestas"]
    assert listed[0]["parte"] == FIXED and listed[0]["archivos_leidos"] == 2
    assert listed[0]["forma"] == "fijos" and listed[0]["revision"]["contradice"] == "no"
    assert result.facts["criterios"][0]["nombre"] == "parte_impuesta_verificada"
    assert all(r["resultado"] == "cumple" for r in result.facts["condiciones"])
    assert not result.ask and not result.question and result.doubt == ""
    assert combine.cell_problem("cumple", facts=result.facts, explanation=result.explanation) == ""


def test_a_requirement_made_only_of_imposed_parts_is_met():
    """REQ-214: el requisito de mantenimiento (todas sus partes impuestas) se resuelve aunque el modelo no
    lo haya propuesto por ausencia."""
    pair = pair_of([record("Mantener y garantizar la oferta por un plazo de TREINTA (30) días corridos "
                           "contados a partir de la fecha del acto de apertura"),
                    record("La oferta se considerará prorrogada automáticamente por un lapso igual al "
                           "inicial y así sucesivamente")])
    verdict_for(pair)
    assert imposed.rule(pair, CTX).facts["regla"] == imposed.RULE


def test_the_portal_covering_part_of_the_point_and_an_imposed_part_is_met():
    """REQ-214: con `portal_cubre_parte`, lo que quedaba sin dato eran solo partes impuestas: «Cumple»; las
    condiciones cubiertas por el Portal se conservan."""
    pair = pair_of([record("Las cotizaciones se deberán realizar en pesos argentinos", "cumple",
                           cita={"tipo": "portal", "texto": "Total: 100 ARS"}, cubierta_por="portal"),
                    record(FACULTY)], rule="portal_cubre_parte")
    verdict_for(pair)
    result = imposed.rule(pair, CTX)
    assert result.outcome == "cumple" and result.facts["condiciones"][0]["cubierta_por"] == "portal"


@pytest.mark.parametrize("pair", [
    # otra condición sin cumplir que no es impuesta
    pair_of([done(), record(FIXED), record("Las cotizaciones deberán incluir IVA")]),
    # la parte impuesta trae una cita o un dato que dice algo
    pair_of([done(), record(FIXED, cita={"tipo": "oferta", "texto": "x"})]),
    pair_of([done(), record(FIXED, dato="Los precios se ajustan por inflación")]),
    pair_of([done(), record(FIXED, dato="No hay ajuste, pero el precio sigue al dólar")]),
    pair_of([done(), record(FIXED, cita_no_ubicada=True)]),
    # el modelo concluyó «no cumple»
    pair_of([done(), record(FIXED, "no_cumple")]),
    # lectura incompleta
    pair_of([done(), record(FIXED)], unread=True),
    # el contraste no corroboró o hay una duda
    pair_of([done(), record(FIXED)], doubt="sin_corroborar"),
    pair_of([done(), record(FIXED)], outcome="no_cumple"),
    # otra regla ya decidió
    pair_of([done(), record(FIXED)], rule="condicion_no_se_da"),
    # todas las partes cumplidas: no hay nada que dar por cumplido
    pair_of([done()]),
])
def test_the_rule_does_not_apply(pair):
    """REQ-214 (P3): lectura incompleta, otra condición sin cumplir, un texto o dato que dice algo, una duda,
    un «no cumple» o una regla anterior: no hay candidato y el punto queda como estaba."""
    assert imposed.candidate(pair, CTX) is None
    assert imposed.rule(pair, CTX) is None


def test_a_text_of_the_offer_that_contradicts_the_part_keeps_the_point_and_shows_it():
    """REQ-214: la revisión de la parte halla un texto: no sale «Cumple», queda como estaba con el texto en la
    explicación y `facts.impuestas` con la revisión."""
    pair = pair_of([done(), record(FIXED)], explanation="Falta el dato.")
    verdict_for(pair, contradicts="si", quotes=1)
    assert imposed.rule(pair, CTX) is None
    kept = imposed.keep(pair, CTX)
    assert kept.outcome == "no_determinado" and "otra cosa" in kept.explanation
    assert kept.facts["impuestas"][0]["revision"]["contradice"] == "si"


@pytest.mark.parametrize("kwargs", [
    {"contradicts": "no", "quotes": 1},     # dijo «no» pero citó algo: no sale «Cumple»
    {"contradicts": ""},                    # sin respuesta utilizable
])
def test_an_unclear_review_does_not_give_cumple(kwargs):
    """REQ-214: la revisión dudosa deja el punto como estaba."""
    pair = pair_of([done(), record(FIXED)])
    verdict_for(pair, **kwargs)
    assert imposed.rule(pair, CTX) is None


def test_every_part_is_reviewed_and_one_that_fails_stops_the_point():
    """REQ-214: con dos partes, si la revisión de una falla no sale «Cumple»."""
    pair = pair_of([record(FIXED), record(FACULTY)])
    verdict = verdict_for(pair)
    verdict.parts[1].review = absence.Review(problem="sin_respuesta")
    assert imposed.rule(pair, CTX) is None


# --- 3. De punta a punta --------------------------------------------------------------------------

TEXT = "Los precios unitarios y totales serán fijos e inamovibles durante la vigencia de la oferta."
PART = "Los precios unitarios y totales serán fijos e inamovibles"


def silent(call):
    if "serán fijos" not in call.requirement:
        return None
    return says("no_consta", exigence="condicion", conditions=[(PART, "", 0, "no_consta")])


def test_end_to_end_the_imposed_part_is_reviewed_once_and_met(clean, operator_user, procedure, model):
    """REQ-214: el requisito de precios fijos que la oferta no menciona: sin propuesta de ausencia (no es una
    forma del requisito entero), una revisión dirigida a la parte con la instrucción de siempre y «Cumple»."""
    number = with_requirement_text(procedure, operator_user, TEXT)
    model.evaluates(silent)
    _, runs = run_all(operator_user, procedure, offers=[clean])
    result = point(runs, number)
    assert result.outcome == "cumple" and result.facts["regla"] == "cumple_con_partes_impuestas"
    assert len(model.review_calls) == 1 and model.absence_calls == []
    assert PART in model.review_calls[0].requirement
    assert result.facts["impuestas"][0]["revision"]["contradice"] == "no"
    assert runs[0].counts["by_rule"]["cumple_con_partes_impuestas"] == 1


def test_end_to_end_a_contradicting_text_leaves_the_point_undetermined_with_the_text(
        clean, operator_user, procedure, model):
    """REQ-214: si la revisión cita un texto que la contradice y el sistema lo ubica, el punto no sale
    «Cumple» y el texto queda a la vista."""
    number = with_requirement_text(procedure, operator_user, TEXT)
    model.evaluates(silent)
    model.absence_reviews(lambda call: reviews("si", ("D1", "Los precios cotizados son fijos e "
                                                           "inamovibles.")))
    _, runs = run_all(operator_user, procedure, offers=[clean])
    result = point(runs, number)
    assert result.outcome != "cumple" and result.facts.get("regla") != "cumple_con_partes_impuestas"
    assert result.facts["impuestas"][0]["revision"]["contradice"] == "si"


def test_the_measure_counts_the_imposed_parts_with_the_absence_in_threshold_3():
    """REQ-214 (umbral 3): el «Cumple» por partes impuestas donde la respuesta conocida no es «cumple» se
    cuenta junto con el «Cumple» por ausencia."""
    from evaluon.assessment import known_answers as ka
    from evaluon.assessment import models as am
    from tests.assessment.test_respuestas_conocidas import _cell
    cell = _cell(1, am.Outcome.CUMPLE, rule=imposed.RULE)
    assert ka.figures([cell], {(1, 1): am.Outcome.CUMPLE})["absence_where_not_cumple"] == []
    assert ka.figures([cell], {(1, 1): am.Outcome.NO_CUMPLE})["absence_where_not_cumple"] == [
        (1, 1, am.Outcome.NO_CUMPLE, am.Outcome.CUMPLE)]


def test_end_to_end_a_requirement_already_reviewed_whole_is_not_reviewed_again_by_parts(
        clean, operator_user, procedure, model):
    """REQ-214: si la ausencia del requisito entero se propuso y se revisó, sus partes no se revisan de nuevo
    (un solo pedido de revisión)."""
    from tests.assessment.test_ausencia import ADJUSTMENT, ADJUSTMENT_QUOTE, proposing, silent_reading
    number = with_requirement_text(procedure, operator_user, ADJUSTMENT)
    model.evaluates(silent_reading("condicionadas"))
    model.absences(proposing())
    model.absence_reviews(lambda call: '{"contradice": "no"}')   # salida inválida: la ausencia no sale
    _, runs = run_all(operator_user, procedure, offers=[clean])
    assert point(runs, number).outcome == "no_determinado" and len(model.review_calls) == 2


def test_end_to_end_a_requirement_the_model_did_not_propose_by_absence_is_reviewed_by_parts(
        clean, operator_user, procedure, model):
    """REQ-214 (el caso del mantenimiento): el modelo respondió «no» a la propuesta del requisito entero; sus
    partes impuestas se revisan y el punto sale «Cumple»."""
    from tests.assessment.test_ausencia import silent_reading
    number = with_requirement_text(procedure, operator_user, (
        "La oferta se considerará prorrogada automáticamente por un lapso igual al inicial y así "
        "sucesivamente."))
    model.evaluates(silent_reading("prorrogada"))   # propuesta por omisión: «no»
    _, runs = run_all(operator_user, procedure, offers=[clean])
    result = point(runs, number)
    assert result.outcome == "cumple" and result.facts["regla"] == "cumple_con_partes_impuestas"
    assert len(model.review_calls) == 1 and len(model.absence_calls) == 1


def test_end_to_end_the_prohibition_the_model_did_not_propose_stays_for_the_reading(
        clean, operator_user, procedure, model):
    """REQ-214: la prohibición de condicionar que el modelo no propuso por ausencia queda como la dejó T-395:
    el modelo puede frenarla."""
    from tests.assessment.test_ausencia import ADJUSTMENT, silent_reading
    number = with_requirement_text(procedure, operator_user, ADJUSTMENT)
    model.evaluates(silent_reading("condicionadas"))
    _, runs = run_all(operator_user, procedure, offers=[clean])
    assert point(runs, number).outcome == "no_determinado" and model.review_calls == []


@pytest.mark.parametrize("text", [
    "No se aceptarán ofertas condicionadas y el oferente remitirá la nómina de personal",
    "Se entenderá que la oferta es válida y el oferente remitirá la nómina",
    "podrá cotizar alternativas y remitirá la nómina de personal",
    "No se admitirá la cesión de la oferta ni se remitirá nómina",
])
def test_a_second_clause_is_not_an_imposition(text):
    """REQ-214 (P3): una segunda cláusula unida por «y», «ni», «o» o «que» deja la parte fuera de la compuerta."""
    assert imposed.form_of(text) == "", text
