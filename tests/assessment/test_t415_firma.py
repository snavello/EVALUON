"""T-415, ajuste A5: la segunda lectura de control que solo objeta la firma (REQ-213; ADR-0093; spec 028; P3, P6).
Textos inventados (P4); el modelo local y el verificador externo son dobles con guion (`fakes.py`, `conftest.py`),
sin GPU ni red.

El verificador respondió `parcial` y lo único que dice que falta es la evidencia de la firma: el punto que el modelo
local dio por «cumple» con el documento citado queda «Cumple» con el aviso de mirar la firma en el original
(`facts.regla = cumple_firma_sin_comprobar`, `facts.firma.origen = verificador`). Con cualquier otra cosa, el
verificador pasa el punto a «no determinado» `sin_corroborar` como siempre.
"""

import json
from types import SimpleNamespace

import pytest

from evaluon.assessment import combine, signature, verifier
from evaluon.assessment import models as am
from evaluon.assessment.services import evaluate, review
from tests.assessment.fakes import model, says  # noqa: F401 - `model` es fixture
from tests.assessment.test_evaluate import DECLARATION, requirement_of, results_of, run_all
from tests.assessment.test_firma import DOC_CONDITION, SIGN_CONDITION, declaration_call

MISSING = "no contiene evidencia de que estén suscritos/firmados por el oferente"
REQUIREMENT = "Presentar la declaración jurada de habilidad para contratar, firmada por el oferente."


def cite(text=DECLARATION, title="declaracion.pdf", page=2):
    return {"tipo": "oferta", "documento": title, "pagina": page, "texto": text}


def record(condition, result="cumple", *, datum=DECLARATION, cita="default", model_result=None, **extra):
    return {"condicion": condition, "dato": datum, "resultado": result,
            "resultado_modelo": model_result or result, "cita": cite() if cita == "default" else cita, **extra}


def located(title="declaracion.pdf", page=2, text=DECLARATION):
    return SimpleNamespace(document=SimpleNamespace(pk=1, title=title), page=page, text=text, reading=None,
                           span=(title, page))


def make_cell(records=None, *, explanation="Cumple: la declaración está.", facts=None, text=REQUIREMENT,
              outcome="cumple", citations="default"):
    records = [record(DOC_CONDITION), record(SIGN_CONDITION)] if records is None else records
    combined = combine.Combined(
        outcome=outcome, exigence="condicion", explanation=explanation, facts=dict(facts or {}),
        citations=[located()] if citations == "default" else citations)
    return verifier.Cell(requirement=SimpleNamespace(pk=1, number=7),
                         text=SimpleNamespace(context=text, text=text, quotes=[]), combined=combined,
                         conditions=tuple(records))


# --- La compuerta de lo que falta ---------------------------------------------------------------------


@pytest.mark.parametrize("missing", [
    "no contiene evidencia de que estén suscritos/firmados por el oferente",
    "No se evidencia que el documento esté firmado por el oferente",
    "no consta la firma del oferente",
])
def test_a5_the_closed_vocabulary_names_the_signature(missing):
    """REQ-213 (A5): lo que falta nombra la firma con una forma de `SIGNATURE_FORMS` y no tiene otra palabra de
    contenido que las del vocabulario cerrado."""
    assert signature.closed_missing(missing) is True, missing


@pytest.mark.parametrize("missing", [
    "",
    "   ",
    "no se evidencia que todos los anexos requeridos estén presentes y suscritos",
    "no contiene evidencia de que estén firmados por el oferente y con fecha",
    "falta la firma del oferente",
    "el documento está sin firma",
    "no está firmado por el oferente",
    "no contiene evidencia del monto ni de la firma del oferente",
    "no contiene evidencia de que estén firmados por el representante legal",
    "faltan los anexos",
    "Falta constancia de firma del oferente en el documento",
    "no contiene evidencia de que el documento esté completo",
])
def test_a5_anything_else_does_not_pass_the_gate(missing):
    """REQ-213 (A5, P3): vacío, otra palabra de contenido («presentes», «todos», «completo», «fecha», «monto»,
    «representante»), que el documento está sin firma o que falta otra cosa: no rige."""
    assert signature.closed_missing(missing) is False, missing


# --- `verifier.decide` ------------------------------------------------------------------------------------------


def test_a5_the_signature_as_the_only_objection_leaves_cumple_with_the_warning():
    """REQ-213 (A5): `parcial` con «no contiene evidencia de que estén suscritos/firmados…», un «cumple» sin
    regla con todas las condiciones cumplidas con su cita de la oferta: «Cumple» con la regla de la firma,
    `facts.firma` con `origen: verificador` y el registro del verificador como está."""
    cell = make_cell()
    after, used = verifier.decide(cell, "parcial", reasoning="La cita no muestra la firma.", missing=MISSING,
                                  event_id=3, version="verificador-v3")
    assert after.outcome == "cumple" and after.doubt == "" and not after.question and not after.ask
    assert after.facts["regla"] == signature.RULE and after.facts["version_reglas"]
    firma = after.facts["firma"]
    assert firma["origen"] == "verificador" and firma["falta"] == MISSING
    assert firma["documentos"] == [{"archivo": "declaracion.pdf", "pagina": 2}]
    assert firma["condiciones"] == [SIGN_CONDITION] and firma["lectura"] == "Cumple: la declaración está."
    assert "hay que mirarla en el original" in after.explanation and "«declaracion.pdf», página 2" in after.explanation
    assert after.citations == cell.combined.citations
    record_ = after.facts["verificador"]
    assert record_["respuesta"] == "parcial" and record_["falta"] == MISSING and record_["hecho"] == 3
    assert record_["antes"] == {"resultado": "cumple", "motivo": ""}
    assert record_["despues"] == {"resultado": "cumple", "motivo": ""} and used is False
    assert combine.cell_problem("cumple", has_citation=True, facts=after.facts, explanation=after.explanation) == ""


def test_a5_without_a_condition_that_names_the_signature_the_requirement_text_does():
    """REQ-213 (A5): si ninguna condición nombra la firma pero el requisito sí, rige y `facts.firma` dice lo que
    el verificador dijo que falta."""
    cell = make_cell([record(DOC_CONDITION)])
    after, _ = verifier.decide(cell, "parcial", missing=MISSING)
    assert after.facts["regla"] == signature.RULE and after.facts["firma"]["condiciones"] == [MISSING]


def unchanged(cell, answer="parcial", missing=MISSING, reasoning="No alcanza."):
    after, _ = verifier.decide(cell, answer, missing=missing, reasoning=reasoning)
    assert after.outcome == "no_determinado" and after.doubt == "sin_corroborar", after.facts
    assert after.facts.get("regla") != signature.RULE and "firma" not in after.facts
    assert after.proposed == "cumple"


def test_a5_no_is_never_softened():
    """REQ-213 (A5, P3): con `no`, el verificador pasa el punto a «no determinado» aunque lo que falte sea la
    firma."""
    unchanged(make_cell(), answer="no")


@pytest.mark.parametrize("cell", [
    # una condición sin cita
    make_cell([record(DOC_CONDITION), record(SIGN_CONDITION, cita=None)]),
    # una condición no cumplida
    make_cell([record(DOC_CONDITION), record(SIGN_CONDITION, "no_determinado")]),
    # una condición que el modelo dio por «no cumple» y el sistema bajó
    make_cell([record(DOC_CONDITION), record(SIGN_CONDITION, "cumple", model_result="no_cumple")]),
    # una cita no ubicada
    make_cell([record(DOC_CONDITION), record(SIGN_CONDITION, cita_no_ubicada=True)]),
    # la cita es del Portal y no de la oferta
    make_cell([record(DOC_CONDITION), record(SIGN_CONDITION, cita={"tipo": "portal", "texto": "x"})]),
    # el dato de una condición dice que está sin firma
    make_cell([record(DOC_CONDITION), record(SIGN_CONDITION, datum="El documento está sin firma")]),
    # la cita dice que no está firmado
    make_cell([record(DOC_CONDITION), record(SIGN_CONDITION, cita=cite("El documento no está firmado"))]),
    # la explicación local dice que no está firmado
    make_cell(explanation="La declaración está pero no está firmada."),
    # el punto ya tenía una regla o un criterio
    make_cell(facts={"regla": "portal_cita_agregada"}),
    make_cell(facts={"criterios": [{"nombre": "x"}]}),
    # sin condiciones del modelo
    make_cell([]),
    # sin citas en el resultado
    make_cell(citations=[]),
    # ni el requisito ni las condiciones piden la firma
    make_cell([record(DOC_CONDITION), record("La declaración indica la fecha")],
              text="Presentar la declaración jurada de habilidad para contratar."),
])
def test_a5_every_other_state_of_the_point_stays_undetermined(cell):
    """REQ-213 (A5, P3): sin cita, con una condición sin cumplir, dada por «no cumple», con la cita no ubicada o
    del Portal, con un dato, una cita o una explicación que dicen que está sin firma, con regla previa, sin
    condiciones o sin citas, o sin firma pedida: el verificador pasa el punto a «no determinado»."""
    unchanged(cell)


@pytest.mark.parametrize("missing", [
    "no se evidencia que todos los anexos requeridos estén presentes y suscritos",
    "el documento no está firmado por el oferente",
    "falta la firma del oferente y la fecha",
    "",
])
def test_a5_what_the_verifier_says_is_missing_must_be_closed(missing):
    """REQ-213 (A5, P3): lo que falta con otra cosa, sin firma o vacío: «no determinado»."""
    unchanged(make_cell(), missing=missing)


def test_a5_a_reasoning_that_says_the_document_is_not_signed_stops_it():
    """REQ-213 (A5, P3): si el razonamiento del verificador dice que el documento está sin firma, no rige."""
    unchanged(make_cell(), reasoning="El documento está sin firma y no se ve rúbrica.")


def test_a5_an_undetermined_point_never_becomes_cumple():
    """REQ-124 (P3): el ajuste no cambia que un «no determinado» nunca pase a «cumple»."""
    cell = make_cell(outcome="no_determinado")
    cell.combined.doubt = "sin_dato"
    after, _ = verifier.decide(cell, "parcial", missing=MISSING)
    assert after.outcome == "no_determinado"


def test_a5_si_keeps_the_cell_as_before():
    """REQ-124: con `si` la celda queda, sin regla de firma."""
    after, _ = verifier.decide(make_cell(), "si")
    assert after.outcome == "cumple" and "regla" not in after.facts


# --- De punta a punta, con el modelo local y el verificador de guion ------------------------------------------


def local_cumple(call):
    if not declaration_call(call):
        return None
    alias = call.alias_with(DECLARATION)
    return says("cumple", (alias, DECLARATION), explanation="La declaración está en la oferta.",
                conditions=[(DOC_CONDITION, DECLARATION, 1, "cumple"), (SIGN_CONDITION, DECLARATION, 1, "cumple")])


def evaluate_with(operator_user, procedure, model, fake_external, offer, missing, sostiene="parcial"):
    fake_external.enable(verifier.STAGE)
    number = requirement_of(procedure, "declaración jurada")
    fake_external.respond(json.dumps({"razonamiento": "La cita no muestra la firma.", "sostiene": "si", "falta": ""}))
    fake_external.respond(json.dumps({"razonamiento": "La cita no muestra la firma.", "sostiene": sostiene,
                                      "falta": missing}), verifier.custom_id_of(offer, number))
    model.evaluates(local_cumple)
    _, runs = run_all(operator_user, procedure)
    return runs[0], results_of(runs[0])[number.number]


def test_a5_end_to_end_the_only_objection_is_the_signature(
        offer, operator_user, procedure, model, fake_external):
    """REQ-213 (A5): el modelo local dice «cumple» con la declaración citada, el verificador dice `parcial` y lo
    único que falta es la evidencia de la firma: el punto guardado es «Cumple» con la regla, el aviso, el registro
    del verificador y sin pregunta; no entra en la confirmación en bloque; el recuento por regla lo cuenta."""
    run, result = evaluate_with(operator_user, procedure, model, fake_external, offer, MISSING)
    assert result.outcome == "cumple" and result.facts["regla"] == signature.RULE
    assert result.facts["firma"]["origen"] == "verificador"
    assert result.facts["verificador"]["respuesta"] == "parcial"
    assert result.citations.filter(kind="oferta").exists()
    assert not am.Question.objects.filter(result=result).exists()
    check = review.block_checks([result], offer_id=offer.pk)[result.pk]
    assert not check.confirmable and check.reason == "signature"
    assert run.counts["by_rule"][signature.RULE] == 1
    assert run.counts["externo"]["verificador"]["a_no_determinado"] == 0
    assert evaluate.current_result(offer, requirement_of(procedure, "declaración jurada")).pk == result.pk


def test_a5_end_to_end_another_thing_missing_stays_undetermined(
        offer, operator_user, procedure, model, fake_external):
    """REQ-213 (A5, P3): lo que falta con otra cosa («presentes», «completo»): «no determinado» `sin_corroborar`."""
    run, result = evaluate_with(operator_user, procedure, model, fake_external, offer,
                                "no se evidencia que todos los anexos requeridos estén presentes y suscritos")
    assert (result.outcome, result.doubt) == ("no_determinado", "sin_corroborar")
    assert result.facts.get("regla") != signature.RULE
    assert run.counts["externo"]["verificador"]["a_no_determinado"] == 1
