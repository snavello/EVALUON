"""«Cumple» con aviso cuando el contraste solo objeta que la firma no se puede comprobar (feature 028,
T-418; REQ-213; ADR-0093; P3, P6). Textos inventados (P4); el modelo es un guion (`fakes.py`), sin GPU.

La decisión se apoya en datos cerrados: la forma de firma del texto de la condición del pliego
(`signature.SIGNATURE_FORMS`) y los campos `documento_presente` y `objecion` de `contraste-v6`; nunca en
el texto libre del razonamiento."""

import json
from types import SimpleNamespace

import pytest

from evaluon.assessment import combine, prompting, signature
from evaluon.assessment.services import evaluate, review
from tests.assessment.fakes import model, says  # noqa: F401  (`model` es una fixture)
from tests.assessment.test_evaluate import (
    DECLARATION,
    number_of,
    requirement_of,
    results_of,
    run_all,
)

pytestmark = pytest.mark.django_db

MIXED = "El oferente deberá suscribir y adjuntar escaneados todos los anexos requeridos"
SIGN_CONDITION = "La declaración debe estar firmada por el oferente"
DOC_CONDITION = "Presentar la declaración jurada de habilidad para contratar."
ONLY_SIGN = {"documento_presente": "si", "objecion": ["firma_no_verificable"]}
INSTRUCTION = {"nombre": "contraste", "version": "contraste-v6", "sha256": "x"}


def located(title="anexos.pdf", page=3):
    return SimpleNamespace(document=SimpleNamespace(title=title), page=page, text="Se adjuntan.",
                           span=(title, page))


def pair_of(*conditions, category="formal", citations=None, facts=None, text="Anexos firmados.",
            outcome=combine.OUT_CUMPLE):
    combined = combine.Combined(
        outcome=outcome, doubt="", exigence="condicion", explanation="Los anexos están.",
        question="", ask=False, proposed="",
        citations=[located()] if citations is None else citations, facts=dict(facts or {}))
    records = [{"condicion": c, "dato": "Se adjuntan.", "resultado": "cumple",
                "resultado_modelo": "cumple", "cita": None} for c in conditions]
    return SimpleNamespace(combined=combined, text=SimpleNamespace(text=text),
                           requirement=SimpleNamespace(category=category),
                           conditions={0: records} if records else {})


def apply(pair, answer="parcial", detail=ONLY_SIGN, reason="Motivo libre del contraste."):
    return signature.contrast_rule(pair, pair.combined, answer, reason, detail, INSTRUCTION)


# --- La forma observada: solo falta ver la firma ---------------------------------------------------


@pytest.mark.parametrize("conditions", [
    (MIXED,),                                        # una condición mixta «suscribir y adjuntar»
    (DOC_CONDITION, SIGN_CONDITION),                 # el documento y la firma, por separado
])
@pytest.mark.parametrize("answer", ["parcial", "si"])
def test_only_the_signature_not_verifiable_makes_a_cumple_with_the_warning(conditions, answer):
    """REQ-213: el documento está y la única objeción del contraste es `firma_no_verificable`:
    «Cumple» con la regla, el aviso, las citas conservadas, sin pregunta y con lo que devolvió el
    contraste y la versión de la instrucción en `facts.firma`."""
    pair = pair_of(*conditions)
    cite = pair.combined.citations[0]
    combined = apply(pair, answer)
    assert combined.outcome == "cumple" and combined.doubt == "" and combined.question == ""
    assert combined.ask is False and combined.proposed == "" and combined.citations == [cite]
    assert combined.facts["regla"] == signature.RULE
    assert "mirarla en el original" in combined.explanation
    firma = combined.facts["firma"]
    assert firma["condiciones"] == [c for c in conditions if signature.names_signature(c)]
    assert firma["documentos"] == [{"archivo": "anexos.pdf", "pagina": 3}]
    assert firma["origen"] == "contraste" and firma["lectura"] == "Los anexos están."
    assert firma["contraste"]["documento_presente"] == "si"
    assert firma["contraste"]["objecion"] == ["firma_no_verificable"]
    assert firma["contraste"]["instruccion"]["version"] == "contraste-v6"


def test_the_free_text_of_the_contrast_does_not_decide():
    """REQ-213: el razonamiento puede decir cualquier cosa (o nada de la firma): decide el campo
    cerrado."""
    assert apply(pair_of(MIXED), reason="")
    assert apply(pair_of(MIXED), reason="Falta el anexo II y no está firmado.")


# --- Los casos que siguen como hoy -----------------------------------------------------------------


@pytest.mark.parametrize("detail", [
    {"documento_presente": "si", "objecion": ["firma_no_verificable", "contenido_incompleto"]},
    {"documento_presente": "si", "objecion": ["firma_no_verificable", "otra"]},
    {"documento_presente": "si", "objecion": ["no_firmado"]},
    {"documento_presente": "si", "objecion": ["firma_no_verificable", "no_firmado"]},
    {"documento_presente": "si", "objecion": ["falta_documento"]},
    {"documento_presente": "si", "objecion": ["otra"]},
    {"documento_presente": "si", "objecion": ["ninguna"]},
    {"documento_presente": "no", "objecion": ["firma_no_verificable"]},
    {"documento_presente": "no_consta", "objecion": ["firma_no_verificable"]},
    None,                                            # sin los campos (contraste-v5) o inválida
    {},
])
def test_any_other_combination_stays_as_it_was(detail):
    """REQ-213: otra objeción además de la firma, `no_firmado`, un documento que no está o no consta,
    o una respuesta sin los campos cerrados: la regla no rige."""
    assert apply(pair_of(MIXED), detail=detail) is None


def test_a_requirement_without_a_signature_condition_stays():
    """REQ-213: sin una condición con forma de firma en el pliego, el contraste no puede inventarla."""
    assert apply(pair_of("El oferente deberá adjuntar la lista de anexos.",
                         "Elegir el anexo que corresponda")) is None


def test_the_signature_is_taken_from_the_tender_condition_not_from_the_contrast():
    """REQ-213: la forma de firma se busca en el texto del pliego; «contratar con firma extranjera» no
    es la firma del documento."""
    assert apply(pair_of("No contratar con una firma extranjera")) is None


def test_a_no_from_the_contrast_stays():
    """REQ-213: si el contraste contesta «no» (el texto no trata del requisito), no es solo la firma."""
    assert apply(pair_of(MIXED), answer="no") is None


@pytest.mark.parametrize("change", [
    {"citations": []},                                # sin cita de la oferta ubicada
    {"category": "tecnico"},
    {"facts": {"regla": "portal_cita_agregada"}},     # otra regla ya decidió el punto
    {"outcome": combine.OUT_NO_CUMPLE},
    {"outcome": combine.OUT_NO_DETERMINADO},
])
def test_a_first_reading_that_is_not_a_cumple_with_a_located_citation_stays(change):
    """REQ-213: la primera lectura tiene que haber dado «cumple» con su cita ubicada, sin otra regla."""
    assert apply(pair_of(MIXED, **change)) is None


def test_no_conditions_in_the_reading_uses_the_requirement_text():
    """REQ-213: sin condiciones de la lectura, vale el texto del requisito del pliego."""
    assert apply(pair_of(text="Los anexos deberán ser firmados por el oferente.")) is not None
    assert apply(pair_of(text="Los anexos deberán adjuntarse.")) is None


# --- La salida del contraste ---------------------------------------------------------------------


def test_the_schema_and_the_parser_know_the_closed_fields():
    """REQ-213 (ADR-0055): el esquema pide el razonamiento primero, después los campos cerrados y al
    final la respuesta; el parser sigue devolviendo `(respuesta, motivo)`."""
    schema = prompting.CONTRAST_SCHEMA
    assert list(schema["properties"]) == ["razonamiento", "documento_presente", "objecion",
                                          "respuesta"]
    assert schema["required"] == list(schema["properties"])
    assert schema["properties"]["objecion"]["items"]["enum"] == [
        "ninguna", "firma_no_verificable", "no_firmado", "falta_documento", "contenido_incompleto",
        "otra"]
    out = json.dumps({"razonamiento": "x", "documento_presente": "si",
                      "objecion": ["firma_no_verificable"], "respuesta": "parcial"})
    assert prompting.parse_contrast(out) == ("parcial", "x")
    assert prompting.contrast_detail(out) == ONLY_SIGN


@pytest.mark.parametrize("content", [
    "no es json",
    json.dumps({"razonamiento": "x", "respuesta": "parcial"}),                      # v5
    json.dumps({"razonamiento": "x", "documento_presente": "tal vez", "objecion": ["otra"],
                "respuesta": "si"}),
    json.dumps({"razonamiento": "x", "documento_presente": "si", "objecion": [],
                "respuesta": "si"}),
    json.dumps({"razonamiento": "x", "documento_presente": "si", "objecion": "otra",
                "respuesta": "si"}),
    json.dumps({"razonamiento": "x", "documento_presente": "si", "objecion": ["inventada"],
                "respuesta": "si"}),
    json.dumps({"razonamiento": "x", "documento_presente": "si",
                "objecion": ["ninguna", "otra"], "respuesta": "si"}),
    json.dumps({"razonamiento": "x", "documento_presente": "si",
                "objecion": ["otra", "otra"], "respuesta": "si"}),
    "[]",
])
def test_an_invalid_or_old_contrast_output_has_no_detail(content):
    """REQ-213: una respuesta de `contraste-v5`, con un valor fuera de la lista o vacía no da detalle."""
    assert prompting.contrast_detail(content) is None


def test_the_current_contrast_instruction_is_v6_and_says_the_signature_rule():
    """REQ-213, REQ-106: la vigente es `contraste-v6` y dice que la firma no se comprueba leyendo texto
    y que se informa como `firma_no_verificable` sin dejar de evaluar el resto."""
    from django.conf import settings
    assert settings.ASSESSMENT_PROMPT_VERSIONS["contraste"] == "contraste-v6"
    body = prompting.load_prompt("contraste")
    assert "Una firma no se puede comprobar leyendo texto" in body
    assert '"firma_no_verificable" y evaluá el resto como siempre' in body
    assert settings.ASSESSMENT_RULES_VERSION == "reglas-v24"


# --- De punta a punta, con el modelo de guion -----------------------------------------------------


def declaration_call(call):
    return "declaración jurada" in call.requirement


def reading_says_cumple(call):
    return says("cumple", (call.alias_with(DECLARATION), DECLARATION), conditions=[
        (DOC_CONDITION, DECLARATION, 1, "cumple"), (SIGN_CONDITION, DECLARATION, 1, "cumple")],
        explanation="La declaración está en la oferta.") if declaration_call(call) else None


def contrast_says(detail, answer="parcial"):
    def script(call):
        if "declaración jurada" not in call.user:
            return None
        return {"razonamiento": "No se ve la firma en el texto.", **detail, "respuesta": answer}
    return script


def declaration_result(runs, procedure):
    return results_of(runs[0])[number_of(procedure, "declaración jurada")]


def test_end_to_end_the_contrast_that_only_cannot_see_the_signature_is_cumple_with_the_warning(
        offer, operator_user, procedure, model):
    """REQ-213: la primera lectura da «cumple»; el contraste dice que el documento está y que solo la
    firma no se puede verificar: queda «Cumple» con la regla, sin pregunta, con lo que devolvió el
    contraste y la versión de su instrucción, y no entra en la confirmación en bloque."""
    model.evaluates(reading_says_cumple)
    model.contrasts(contrast_says(ONLY_SIGN))
    _, runs = run_all(operator_user, procedure)
    result = declaration_result(runs, procedure)
    assert result.outcome == "cumple" and result.doubt == ""
    assert result.facts["regla"] == signature.RULE
    firma = result.facts["firma"]
    assert firma["contraste"]["objecion"] == ["firma_no_verificable"]
    assert firma["contraste"]["instruccion"]["version"] == "contraste-v6"
    assert firma["condiciones"] == [SIGN_CONDITION]
    assert "mirarla en el original" in result.explanation
    current = evaluate.current_result(
        result.offer, requirement_of(procedure, "declaración jurada"))
    check = review.block_checks([current], offer_id=result.offer_id)[current.pk]
    assert not check.confirmable and check.reason == "signature"


@pytest.mark.parametrize("detail", [
    {"documento_presente": "si", "objecion": ["firma_no_verificable", "falta_documento"]},
    {"documento_presente": "si", "objecion": ["no_firmado"]},
    {"documento_presente": "no", "objecion": ["firma_no_verificable"]},
])
def test_end_to_end_any_other_objection_stays_without_corroboration(
        offer, operator_user, procedure, model, detail):
    """REQ-213: otra objeción, que el documento no está o que no está firmado: el punto queda «no
    determinado» `sin_corroborar`, como hoy."""
    model.evaluates(reading_says_cumple)
    model.contrasts(contrast_says(detail))
    _, runs = run_all(operator_user, procedure)
    result = declaration_result(runs, procedure)
    assert result.outcome == "no_determinado" and result.doubt == "sin_corroborar"
    assert result.facts.get("regla") != signature.RULE


@pytest.mark.parametrize("answer", [
    {"razonamiento": "No se ve la firma en el texto.", "respuesta": "parcial"},   # contraste-v5
    "no es un objeto json",
])
def test_end_to_end_a_contrast_without_the_fields_or_invalid_stays_without_corroboration(
        offer, operator_user, procedure, model, answer):
    """REQ-213: una respuesta sin los campos cerrados, o inválida, no habilita la regla."""
    model.evaluates(reading_says_cumple)
    model.contrasts(lambda call: answer if "declaración jurada" in call.user else None)
    _, runs = run_all(operator_user, procedure)
    result = declaration_result(runs, procedure)
    assert result.outcome == "no_determinado"
    assert result.facts.get("regla") != signature.RULE


@pytest.mark.parametrize("text", [
    "El oferente deberá suscribir y adjuntar los anexos",
    "Deberá suscribirlos y presentarlos escaneados",
])
def test_suscribir_names_the_signature_of_the_document(text):
    """REQ-213: «suscribir» es una forma de firma del documento (T-418: «suscribir y adjuntar»)."""
    assert signature.names_signature(text)


def test_subscribing_the_contract_is_a_later_act():
    """REQ-213: «suscribir el contrato» es un acto posterior a la oferta, no la firma del documento."""
    assert not signature.names_signature("El adjudicatario deberá suscribir el contrato")


@pytest.mark.parametrize("text, expected", [
    ("Suscribir y adjuntar los anexos", True),
    ("Adjuntar y suscribir la documentación", True),
    ("Deberá suscribir los anexos de la oferta", True),
    ("Suscribir la declaración jurada", True),
    ("Los anexos suscriptos por el oferente", True),
    ("Suscribir una póliza de caución a favor del organismo", False),
    ("Suscribirse al registro de proveedores", False),
    ("Suscribir un convenio con la universidad", False),
    ("Suscribir acciones del capital", False),
])
def test_subscribe_counts_only_in_the_closed_forms_with_a_document(text, expected):
    """REQ-213 (H-418-1): «suscribir» es firma solo coordinado con adjuntar/presentar o con un documento
    de la oferta como objeto."""
    assert signature.names_signature(text) is expected


def test_the_tender_text_itself_must_name_the_signature():
    """REQ-213 (H-418-2): una condición de firma que solo aparece en la lectura no alcanza."""
    assert apply(pair_of(MIXED, text="Presentar la constancia de inscripción")) is None
