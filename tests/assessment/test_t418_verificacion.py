"""Verificación plena de T-418 (feature 028; REQ-213; ADR-0093; P3, P6): intentos de abrir un «Cumple»
indebido por el contraste. Datos inventados (P4); el modelo es un guion (`fakes.py`), sin GPU.

Los casos que fallan sin marca son hallazgos que abren un «Cumple» indebido (devuelven la tarea)."""

import json
from types import SimpleNamespace

import pytest

from evaluon.assessment import combine, prompting, rules, signature
from evaluon.assessment.services import evaluate, review
from tests.assessment.fakes import model, says  # noqa: F401  (`model` es una fixture)
from tests.assessment.test_evaluate import (
    DECLARATION,
    number_of,
    requirement_of,
    results_of,
    run_all,
)
from tests.assessment.test_firma import DOC_OK, make_pair, record

pytestmark = pytest.mark.django_db

CTX = SimpleNamespace(offer=0)
ONLY_SIGN = {"documento_presente": "si", "objecion": ["firma_no_verificable"]}
SIGN = "La declaración debe estar firmada por el oferente"
DOC = "Presentar la declaración jurada de habilidad para contratar."
INSTRUCTION = {"nombre": "contraste", "version": "contraste-v6", "sha256": "x"}


def located(title="anexos.pdf", page=3):
    return SimpleNamespace(document=SimpleNamespace(title=title), page=page, text="Se adjuntan.",
                           span=(title, page))


def pair_of(conditions=(DOC, SIGN), *, category="formal", citations=None, facts=None,
            outcome=combine.OUT_CUMPLE, proposed="", text="Presentar la declaración firmada.",
            keep_conditions=True):
    combined = combine.Combined(
        outcome=outcome, doubt="", exigence="condicion", explanation="Los anexos están.",
        question="", ask=False, proposed=proposed,
        citations=[located()] if citations is None else citations, facts=dict(facts or {}))
    records = [{"condicion": c, "dato": "Se adjuntan.", "resultado": "cumple",
                "resultado_modelo": "cumple", "cita": None} for c in conditions]
    return SimpleNamespace(combined=combined, text=SimpleNamespace(text=text),
                           requirement=SimpleNamespace(category=category),
                           conditions={0: records} if records and keep_conditions else {})


def apply(pair, answer="parcial", detail=ONLY_SIGN):
    return signature.contrast_rule(pair, pair.combined, answer, "libre", detail, INSTRUCTION)


# --- 1. Cada combinación en contra queda sin «Cumple» --------------------------------------------


@pytest.mark.parametrize("objection", [
    ["firma_no_verificable", "otra"], ["firma_no_verificable", "falta_documento"],
    ["firma_no_verificable", "contenido_incompleto"], ["firma_no_verificable", "no_firmado"],
    ["otra", "firma_no_verificable"], ["no_firmado"], ["ninguna"], ["otra"], ["falta_documento"],
    ["contenido_incompleto"], ["ninguna", "firma_no_verificable"], ["firma_no_verificable", "ninguna"],
    ["firma_no_verificable", "firma_no_verificable"], [], ["FIRMA_NO_VERIFICABLE"],
    ["firma_no_verificable "], ["inventada"], [None], [1], "firma_no_verificable", None,
    {"firma_no_verificable": True}, True])
def test_a_bad_objection_never_opens_a_cumple(objection):
    """REQ-213: solo la lista exactamente `["firma_no_verificable"]` habilita; todo lo demás, no."""
    assert apply(pair_of(), detail={"documento_presente": "si", "objecion": objection}) is None


@pytest.mark.parametrize("present", ["no", "no_consta", "", None, "Si", "sí", "SI", True, 1, ["si"]])
def test_a_document_not_present_never_opens_a_cumple(present):
    """REQ-213: `documento_presente` distinto de «si», exacto."""
    assert apply(pair_of(), detail={"documento_presente": present,
                                    "objecion": ["firma_no_verificable"]}) is None


@pytest.mark.parametrize("detail", [None, {}, {"objecion": ["firma_no_verificable"]},
                                    {"documento_presente": "si"}])
def test_missing_fields_never_open_a_cumple(detail):
    assert apply(pair_of(), detail=detail) is None


@pytest.mark.parametrize("answer", ["no", None, "", "SI", "sí", "cumple", "parcial "])
def test_a_bad_answer_never_opens_a_cumple(answer):
    assert apply(pair_of(), answer=answer) is None


@pytest.mark.parametrize("content", [
    "no json", "[]", "null", "", json.dumps({"respuesta": "parcial", "razonamiento": "x"}),
    json.dumps({"razonamiento": "x", "documento_presente": "si", "objecion": []}),
    json.dumps({"razonamiento": "x", "documento_presente": "si", "objecion": "firma_no_verificable"}),
    json.dumps({"razonamiento": "x", "documento_presente": "si", "objecion": ["otra", "ninguna"]}),
    json.dumps({"razonamiento": "x", "documento_presente": "talvez", "objecion": ["ninguna"]}),
    json.dumps({"razonamiento": "x", "documento_presente": ["si"], "objecion": ["ninguna"]}),
    json.dumps({"razonamiento": "x", "documento_presente": "si", "objecion": [["otra"]]}),
    json.dumps({"razonamiento": "x", "documento_presente": "si", "objecion": [{"a": 1}]}),
    json.dumps({"razonamiento": "x", "documento_presente": "si", "objecion": None})])
def test_contrast_detail_rejects_the_malformed(content):
    assert prompting.contrast_detail(content) is None


def test_contrast_detail_accepts_the_closed_form_and_copies_the_list():
    content = json.dumps({"razonamiento": "x", "documento_presente": "si",
                          "objecion": ["firma_no_verificable", "otra"], "respuesta": "parcial"})
    assert prompting.contrast_detail(content) == {
        "documento_presente": "si", "objecion": ["firma_no_verificable", "otra"]}


def test_parse_contrast_still_rejects_unknown_keys_and_a_bad_answer():
    """El parser no acepta claves nuevas fuera de las dos declaradas: una salida con otra clave es inválida
    (y por eso no genera `detail`)."""
    base = {"razonamiento": "x", "respuesta": "si"}
    assert prompting.parse_contrast(json.dumps(base)) == ("si", "x")
    for bad in ({**base, "extra": 1}, {**base, "respuesta": "tal vez"}, {"razonamiento": "x"}):
        with pytest.raises(prompting.InvalidOutput):
            prompting.parse_contrast(json.dumps(bad))


# --- 2. Cuándo no rige --------------------------------------------------------------------------


@pytest.mark.parametrize("outcome", [combine.OUT_NO_CUMPLE, combine.OUT_NO_DETERMINADO])
def test_a_first_reading_that_is_not_cumple_does_not_apply(outcome):
    assert apply(pair_of(outcome=outcome)) is None


def test_without_a_located_citation_of_the_offer_does_not_apply():
    assert apply(pair_of(citations=[])) is None


def test_with_another_rule_already_applied_does_not_apply():
    assert apply(pair_of(facts={"regla": "portal_cumple"})) is None
    assert apply(pair_of(facts={"regla": signature.RULE})) is None


def test_with_a_proposal_pending_does_not_apply():
    assert apply(pair_of(proposed="cumple")) is None


def test_a_technical_requirement_does_not_apply():
    assert apply(pair_of(category="tecnico")) is None


def test_a_requirement_without_a_signature_form_does_not_apply():
    assert apply(pair_of(("Presentar la constancia de inscripción", "Vigente a la fecha"),
                         text="Presentar la constancia de inscripción")) is None


def test_with_no_conditions_and_no_signature_in_the_requirement_text_does_not_apply():
    assert apply(pair_of(keep_conditions=False, text="Presentar el anexo II")) is None


def test_the_signature_condition_must_come_from_the_tender_text():
    """HALLAZGO H-418-2: la condición que nombra la firma sale de lo que el
    modelo escribió en la lectura (`pair.conditions[..]["condicion"]`), que el sistema no controla
    contra el texto del pliego: si la lectura inventa una condición «firmada» para un requisito que no
    pide firma, y el contraste dice `firma_no_verificable`, la regla rige. Esperado: no rige porque el
    texto del requisito no nombra la firma."""
    pair = pair_of((DOC, "El anexo debe estar firmado"), text="Presentar la constancia de inscripción")
    assert apply(pair) is None


# --- 3. «suscribir» no abre un «Cumple» por la primera lectura ni por el contraste ---------------


NOT_A_SIGNATURE = [
    "El adjudicatario deberá suscribir un contrato de seguro de caución",
    "Suscribir una póliza de caución a favor del organismo",
    "Suscribirse al registro de proveedores",
    "Suscribir un convenio con la universidad",
    "Suscribir la garantía a favor del organismo",
    "El oferente se compromete a suscribir un seguro",
    "Deberá suscribir acciones del capital",
    "Contrato a suscribirse con el adjudicatario",
]


@pytest.mark.parametrize("text", NOT_A_SIGNATURE)
def test_suscribir_without_a_document_signature_is_not_a_signature_form(text):
    """HALLAZGO H-418-1: «suscribir» en el sentido de contratar, afiliarse o tomar un seguro o acciones
    no es la firma de un documento; solo se excluye «suscribir el/la/los/las contrato|convenio|orden|
    acta». Esperado: `names_signature` falso."""
    assert not signature.names_signature(text)


@pytest.mark.parametrize("text", [
    "La suscripción al registro de proveedores deberá estar vigente",
    "La firma adjudicataria deberá presentar el anexo",
    "La firma oferente deberá presentar la constancia",
    "Suscribir el contrato dentro de los 5 días",
])
def test_the_known_non_signatures_stay_out(text):
    assert not signature.names_signature(text)


@pytest.mark.parametrize("policy", NOT_A_SIGNATURE[:2])
def test_first_reading_rule_does_not_open_a_cumple_for_a_subscription_that_is_not_signature(policy):
    """HALLAZGO H-418-1 (T-412): con «suscribir» como forma de firma, una condición «suscribir una
    póliza…» sin dato (no se comprobó) más un documento citado hace regir `signature.rule` y el punto
    queda «Cumple» con aviso de firma, aunque lo que falta no es ninguna firma. Esperado: la regla de
    la primera lectura no rige (el punto queda sin determinar, como antes de T-418)."""
    pair = make_pair([DOC_OK, record(policy, "no_determinado")])
    assert rules.apply(pair, CTX) is None
    assert pair.combined.outcome == "no_determinado"


@pytest.mark.parametrize("policy", NOT_A_SIGNATURE[:3])
def test_contrast_rule_does_not_open_a_cumple_for_a_subscription_that_is_not_signature(policy):
    """HALLAZGO H-418-1 (contraste): lo mismo por el contraste: la condición «suscribir una póliza…»
    cuenta como firma y el punto queda «Cumple» con aviso de firma si el contraste dice
    `firma_no_verificable`. Esperado: sin condición de firma, no rige."""
    assert apply(pair_of((DOC, policy), text=policy)) is None


def test_the_previous_signature_forms_still_apply():
    for text in ("firmada por el oferente", "firmar el anexo", "suscripto por el representante",
                 "con firma ológrafa", "firma y aclaración", "rubricada"):
        assert signature.names_signature(text), text


# --- 4. Lo que queda cuando rige: aviso, bloque, registro ----------------------------------------


def test_the_result_when_it_applies_says_what_was_and_was_not_checked_and_keeps_the_record():
    pair = pair_of()
    cite = pair.combined.citations[0]
    out = apply(pair)
    assert out.outcome == "cumple" and out.doubt == "" and out.question == "" and out.ask is False
    assert out.citations == [cite]
    text = out.explanation
    assert "anexos.pdf" in text and "página 3" in text
    assert "la firma no se puede comprobar leyendo el texto" in text
    assert "mirarla en el original" in text and SIGN in text
    assert "está firmad" not in text and "firmado correctamente" not in text
    firma = out.facts["firma"]
    assert out.facts["regla"] == signature.RULE and firma["origen"] == "contraste"
    assert firma["contraste"] == {"respuesta": "parcial", "razonamiento": "libre",
                                  "documento_presente": "si", "objecion": ["firma_no_verificable"],
                                  "instruccion": INSTRUCTION}
    json.dumps(out.facts)      # serializable (se guarda en la base)
    assert combine.combined_problem(out) == ""


def test_the_input_pair_is_not_mutated_and_the_detail_list_is_copied():
    detail = {"documento_presente": "si", "objecion": ["firma_no_verificable"]}
    pair = pair_of()
    out = apply(pair, detail=detail)
    out.facts["firma"]["contraste"]["objecion"].append("x")
    assert detail["objecion"] == ["firma_no_verificable"] and pair.combined.facts == {}


# --- 5. De punta a punta ---------------------------------------------------------------------------


def reading_says_cumple(call):
    return says("cumple", (call.alias_with(DECLARATION), DECLARATION), conditions=[
        (DOC, DECLARATION, 1, "cumple"), (SIGN, DECLARATION, 1, "cumple")],
        explanation="La declaración está en la oferta.") if "declaración jurada" in call.requirement \
        else None


def contrast_says(detail, answer="parcial"):
    def script(call):
        if "declaración jurada" not in call.user:
            return None
        return {"razonamiento": "Motivo.", **detail, "respuesta": answer}
    return script


def declaration_result(runs, procedure):
    return results_of(runs[0])[number_of(procedure, "declaración jurada")]


@pytest.mark.parametrize("detail,answer,expected_outcome,expected_doubt", [
    ({"documento_presente": "si", "objecion": ["ninguna"]}, "si", "cumple", ""),
    ({"documento_presente": "si", "objecion": ["ninguna"]}, "parcial", "no_determinado", "sin_corroborar"),
    ({"documento_presente": "no_consta", "objecion": ["otra"]}, "no", "no_determinado", "sin_corroborar"),
    ({"documento_presente": "si", "objecion": ["firma_no_verificable"]}, "no", "no_determinado",
     "sin_corroborar"),
    ({"documento_presente": "si", "objecion": ["firma_no_verificable", "ninguna"]}, "parcial",
     "no_determinado", "sin_corroborar"),
    ({"documento_presente": "si", "objecion": ["contenido_incompleto"]}, "parcial", "no_determinado",
     "sin_corroborar"),
])
def test_end_to_end_the_unchanged_contrast_outcomes(offer, operator_user, procedure, model, detail,
                                                    answer, expected_outcome, expected_doubt):
    """REQ-213: un contraste que corrobora (`si`, ninguna) y uno que no (`no`, `parcial` sin firma sola)
    dan lo mismo que antes: sin `regla` de firma."""
    model.evaluates(reading_says_cumple)
    model.contrasts(contrast_says(detail, answer))
    _, runs = run_all(operator_user, procedure)
    result = declaration_result(runs, procedure)
    assert (result.outcome, result.doubt) == (expected_outcome, expected_doubt)
    assert (result.facts or {}).get("regla") != signature.RULE
    assert "firma" not in (result.facts or {})


def test_end_to_end_the_facts_and_the_audit_of_a_signature_cumple(offer, operator_user, procedure,
                                                                  model):
    """P6: el punto resuelto guarda en `facts` el contraste, la versión de la instrucción y la versión
    de reglas; el paso del contraste guarda lo devuelto; no entra en bloque."""
    model.evaluates(reading_says_cumple)
    model.contrasts(contrast_says(ONLY_SIGN))
    _, runs = run_all(operator_user, procedure)
    result = declaration_result(runs, procedure)
    assert result.outcome == "cumple" and result.facts["regla"] == signature.RULE
    contrast = result.facts["firma"]["contraste"]
    assert contrast["instruccion"]["version"] == "contraste-v6"
    assert contrast["documento_presente"] == "si" and contrast["objecion"] == ["firma_no_verificable"]
    # OBSERVACION O-418-1: a diferencia de `rules.apply`, `absence` e `imposed`, esta ruta no deja
    # `facts.version_reglas`; la versión (reglas-v23) queda en el registro de la corrida (P6).
    assert "version_reglas" not in result.facts
    current = evaluate.current_result(result.offer, requirement_of(procedure, "declaración jurada"))
    check = review.block_checks([current], offer_id=result.offer_id)[current.pk]
    assert not check.confirmable and check.reason == "signature"
    steps = [s for s in result.run.steps.all() if s.purpose == "contraste"
             and s.requirement_id == result.requirement_id]
    assert steps and steps[0].parsed["objecion"] == ["firma_no_verificable"]
    assert steps[0].parsed["documento_presente"] == "si"


def test_end_to_end_a_corroborating_contrast_stays_confirmable_in_block(offer, operator_user,
                                                                        procedure, model):
    """Lo que ya funcionaba no cambia: un «Cumple» corroborado (si, ninguna) sigue entrando en bloque."""
    model.evaluates(reading_says_cumple)
    model.contrasts(contrast_says({"documento_presente": "si", "objecion": ["ninguna"]}, "si"))
    _, runs = run_all(operator_user, procedure)
    result = declaration_result(runs, procedure)
    current = evaluate.current_result(result.offer, requirement_of(procedure, "declaración jurada"))
    check = review.block_checks([current], offer_id=result.offer_id)[current.pk]
    assert check.confirmable
