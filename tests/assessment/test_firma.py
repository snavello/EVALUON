"""«Cumple» con aviso cuando lo único que falta es ver la firma, y esos puntos no entran en la
confirmación en bloque (feature 028, T-412; REQ-213; ADR-0093; P3, P6). Textos inventados (P4); el
modelo es un guion (`fakes.py`), sin GPU."""

from types import SimpleNamespace

import pytest

from evaluon.assessment import combine, rules, signature
from evaluon.assessment import models as am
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

CTX = SimpleNamespace(offer=0)
DOC_CONDITION = "Presentar la declaración jurada de habilidad para contratar."
SIGN_CONDITION = "La declaración debe estar firmada por el oferente"
DATE_CONDITION = "La declaración indica la fecha de emisión."


# --- A nivel de la regla --------------------------------------------------------------------------


def located(title="declaracion.pdf", page=2, text=DECLARATION):
    return SimpleNamespace(document=SimpleNamespace(title=title), page=page, text=text,
                           span=(title, page))


def record(condition, result, *, datum="", cite=None, model_result=None):
    return {"condicion": condition, "dato": datum, "resultado": result,
            "resultado_modelo": model_result or result, "cita": cite}


def offer_cite(title="declaracion.pdf", page=2):
    return {"tipo": "oferta", "documento": title, "pagina": page, "texto": DECLARATION}


DOC_OK = record(DOC_CONDITION, "cumple", datum=DECLARATION, cite=offer_cite())
SIGN_OPEN = record(SIGN_CONDITION, "no_determinado")

NOTE = ("La oferta contiene el texto de la declaración jurada requerida, pero no consta la firma "
        "del oferente.")


def make_pair(records, *, explanation=NOTE, doubt="sin_dato", outcome="no_determinado",
              citations=None, category="formal", groups=None, facts=None, proposed="",
              extra_records=None):
    """Un par como lo deja `evaluate` antes de `rules.apply`: un grupo «no determinado» con sus
    condiciones ya controladas."""
    group = combine.GroupResult(0, "no_determinado", doubt=doubt, explanation=explanation)
    combined = combine.Combined(
        outcome=outcome, doubt=doubt, exigence="condicion", explanation=explanation,
        question="¿Cómo resuelve la Comisión la condición?", ask=True, proposed=proposed,
        citations=[located()] if citations is None else citations, facts=dict(facts or {}))
    return SimpleNamespace(
        combined=combined, text=SimpleNamespace(text="Presentar la declaración jurada firmada."),
        requirement=SimpleNamespace(category=category), groups=groups or [group],
        conditions={0: list(records), **(extra_records or {})})


def test_the_example_case_is_cumple_with_the_warning_and_the_record():
    """REQ-213: el documento está y lo único que falta es la firma (sin dato): «Cumple» con la regla,
    las citas conservadas, `facts.firma` con la condición y el archivo y la página, y una
    explicación que dice qué se comprobó y qué no, sin pregunta."""
    pair = make_pair([DOC_OK, SIGN_OPEN])
    cite = pair.combined.citations[0]
    assert rules.apply(pair, CTX) == "cumple_firma_sin_comprobar"
    combined = pair.combined
    assert combined.outcome == "cumple" and combined.doubt == "" and combined.question == ""
    assert combined.ask is False and combined.proposed == ""
    assert combined.citations == [cite]
    assert combined.facts["regla"] == "cumple_firma_sin_comprobar"
    assert combined.facts["firma"] == {
        "condiciones": [SIGN_CONDITION],
        "documentos": [{"archivo": "declaracion.pdf", "pagina": 2}], "lectura": NOTE}
    assert combined.facts["version_reglas"]
    text = combined.explanation
    assert "declaracion.pdf" in text and "página 2" in text
    assert "la firma no se puede comprobar leyendo el texto" in text
    assert "mirarla en el original" in text and SIGN_CONDITION in text
    assert combine.combined_problem(combined) == ""     # las tres salidas: «cumple» con fundamento


def test_the_data_without_the_sentence_form_is_also_cumple_with_the_warning():
    """REQ-213: la otra forma de la lectura: la condición de firma tiene un dato de la lectura sin la
    oración de la oferta que lo muestre (resultado «no determinado», dato escrito, sin cita)."""
    short = record("Firmada por el oferente", "no_determinado", datum="No consta la firma en el texto extraído.",
                   model_result="cumple")
    pair = make_pair([DOC_OK, short], explanation="La condición «Firmada por el oferente» tiene un "
                     "dato de la lectura sin la oración de la oferta que lo muestre.")
    assert rules.apply(pair, CTX) == "cumple_firma_sin_comprobar"
    assert pair.combined.facts["firma"]["condiciones"] == ["Firmada por el oferente"]


def test_a_signature_only_requirement_does_not_apply_even_with_a_citation():
    """REQ-213 (H-412-3): «el documento está» exige una condición del requisito, que no es de firma, que
    quedó «cumple» con su cita: un requisito solo de firma no dispara la regla aunque el punto tenga
    alguna cita de la oferta."""
    pair = make_pair([SIGN_OPEN])
    assert rules.apply(pair, CTX) is None and pair.combined.outcome == "no_determinado"


def test_a_signature_condition_met_with_its_citation_is_not_missing_and_alone_does_not_apply():
    """REQ-213: si la firma ya está comprobada con su cita no hay nada que avisar: la regla no
    rige (no hay condición de firma sin dato)."""
    done = record(SIGN_CONDITION, "cumple", datum="Firmado: Juan", cite=offer_cite())
    assert rules.apply(make_pair([DOC_OK, done]), CTX) is None


@pytest.mark.parametrize("other", [
    record(DATE_CONDITION, "no_determinado"),                                  # falta la fecha
    record(DATE_CONDITION, "no_consta"),
    record(DATE_CONDITION, "cumple", datum="12/12/2026"),                      # cumple sin cita
])
def test_if_something_else_is_missing_the_point_stays_as_it_was(other):
    """REQ-213: falta la firma Y otra condición (la fecha, sin dato, sin cita o sin resultado): queda
    sin determinar, como hoy."""
    pair = make_pair([DOC_OK, SIGN_OPEN, other])
    before = pair.combined
    assert rules.apply(pair, CTX) is None
    assert pair.combined is before and before.outcome == "no_determinado"


def test_a_condition_met_with_a_portal_datum_counts_as_met():
    """REQ-213: una condición cumplida con un dato del Portal vale como cumplida."""
    portal = record("El oferente está inscripto.", "cumple", datum="Inscripto",
                    cite={"tipo": "portal", "texto": "El Portal informa la inscripción."})
    assert rules.apply(make_pair([DOC_OK, portal, SIGN_OPEN]), CTX) == "cumple_firma_sin_comprobar"


@pytest.mark.parametrize("sign", [
    record(SIGN_CONDITION, "no_cumple", datum="El documento no tiene firma."),
    record(SIGN_CONDITION, "no_determinado", model_result="no_cumple"),   # el sistema la bajó
    record(SIGN_CONDITION, "no_determinado", datum="Sin firma al pie de la declaración."),
    record(SIGN_CONDITION, "no_determinado", datum="El documento no está firmado."),
    record(SIGN_CONDITION, "no_consta", datum="Carece de firma del oferente."),
    record(SIGN_CONDITION, "no_determinado", datum="Falta la firma del representante."),
    record(SIGN_CONDITION, "no_determinado", datum="La declaración no lleva firma."),
])
def test_if_the_model_says_the_document_is_not_signed_the_rule_does_not_apply(sign):
    """REQ-213: la condición de firma con «no cumple» (también la que el sistema bajó por falta de
    cita), o un dato que dice que falta la firma, no es «no se puede comprobar»: no rige."""
    assert rules.apply(make_pair([DOC_OK, sign]), CTX) is None


@pytest.mark.parametrize("explanation", [
    "La declaración no está firmada por el oferente.",
    "El documento está sin firmar.",
    "Carece de firma.",
])
def test_an_explanation_that_says_it_is_not_signed_stops_the_rule(explanation):
    """REQ-213: lo mismo cuando lo dice la explicación del modelo."""
    assert rules.apply(make_pair([DOC_OK, SIGN_OPEN], explanation=explanation), CTX) is None


@pytest.mark.parametrize("says_cannot_see", [
    "No consta la firma del oferente.",
    "No consta en los documentos leídos la firma del oferente.",
    "No se puede verificar visualmente la firma a partir del texto extraído.",
    "No se puede comprobar la firma leyendo el texto.",
    "No es posible verificar la firma.",
    "No se puede ver la firma en el texto.",
    "No surge del texto la firma del oferente.",
    "Del texto extraído no se puede apreciar la firma.",
    "No se pudo determinar si está la firma.",
])
def test_saying_the_signature_is_not_in_the_text_does_not_stop_the_rule(says_cannot_see):
    """REQ-213 (H-412-1): la lista cerrada de frases que habilitan: lo que dice que la firma no se puede
    comprobar con el texto (en el dato de la condición y en la explicación): la regla rige."""
    sign = record(SIGN_CONDITION, "no_determinado", datum=says_cannot_see)
    pair = make_pair([DOC_OK, sign], explanation=NOTE + " " + says_cannot_see)
    assert rules.apply(pair, CTX) == "cumple_firma_sin_comprobar"
    assert pair.combined.facts["firma"]["lectura"].endswith(says_cannot_see)


def test_a_signature_condition_with_a_citation_that_was_not_found_stays():
    """REQ-213: si el modelo citó para la firma un texto que no está en la oferta (`cita_no_ubicada`),
    la lectura no es de fiar: el punto queda como estaba."""
    lost = {**record(SIGN_CONDITION, "no_determinado"), "cita_no_ubicada": True}
    assert rules.apply(make_pair([DOC_OK, lost]), CTX) is None


def test_without_a_located_citation_of_the_offer_the_point_stays():
    """REQ-213: sin ninguna cita de la oferta ubicada, el documento no está: no rige."""
    pair = make_pair([DOC_OK, SIGN_OPEN], citations=[])
    assert rules.apply(pair, CTX) is None
    assert pair.combined.outcome == "no_determinado"


def test_a_conclusion_of_no_cumple_stays():
    """REQ-213: el modelo concluyó «no cumple» (la condición de otra cosa, o el punto): queda."""
    failing = record(DATE_CONDITION, "no_cumple", datum="Sin fecha", cite=offer_cite())
    assert rules.apply(make_pair([DOC_OK, SIGN_OPEN, failing]), CTX) is None
    no_cumple = make_pair([DOC_OK, SIGN_OPEN], outcome="no_cumple", doubt="")
    assert rules.apply(no_cumple, CTX) is None
    group = combine.GroupResult(0, "no_cumple", explanation="No cumple.")
    other = make_pair([DOC_OK, SIGN_OPEN], groups=[
        combine.GroupResult(0, "no_determinado", doubt="sin_dato", explanation=NOTE), group])
    other.combined.proposed = "no_cumple"
    assert rules.apply(other, CTX) is None


def test_a_point_that_is_already_cumple_is_not_touched():
    """REQ-213: el punto ya es «cumple»: la regla no lo toca."""
    pair = make_pair([DOC_OK, SIGN_OPEN], outcome="cumple", doubt="")
    before = pair.combined
    assert rules.apply(pair, CTX) is None and pair.combined is before


@pytest.mark.parametrize("doubt", ["no_se_pudo_evaluar", "no_se_pudo_leer", "externo",
                                   "lectura_incompleta", "sin_cita", "sin_corroborar",
                                   "contradiccion", "duda", "pendiente_informe_tecnico",
                                   "falta_coincidencia", "en_portal"])
def test_only_the_missing_data_doubt_applies(doubt):
    """REQ-213: no rige con otro motivo de no determinado (no se pudo evaluar, no se pudo leer,
    externo, lectura incompleta, sin cita, sin corroborar, contradicción, duda, informe técnico,
    sin coincidencia, en el Portal)."""
    pair = make_pair([DOC_OK, SIGN_OPEN], doubt=doubt)
    assert signature.rule(pair, CTX) is None


def test_a_technical_row_and_a_point_decided_by_another_rule_are_not_touched():
    """REQ-213: una fila técnica y un punto que otra regla ya decidió (`facts.regla`) quedan."""
    assert signature.rule(make_pair([DOC_OK, SIGN_OPEN], category="tecnico"), CTX) is None
    decided = make_pair([DOC_OK, SIGN_OPEN], facts={"regla": "externo_catalogo"})
    assert signature.rule(decided, CTX) is None


def test_a_missing_document_and_a_pair_without_conditions_are_not_touched():
    """REQ-213: sin documento, o sin condiciones del modelo (una salida anterior), no rige."""
    assert signature.rule(make_pair([DOC_OK, SIGN_OPEN], outcome="sin_documento", doubt=""),
                          CTX) is None
    assert signature.rule(make_pair([]), CTX) is None


def test_every_doubtful_group_must_meet_the_conditions():
    """REQ-213: con dos grupos sin determinar, a los dos les alcanza solo la firma; si en otro falta
    otra cosa, no rige."""
    second = combine.GroupResult(1, "no_determinado", doubt="sin_dato", explanation=NOTE)
    first = combine.GroupResult(0, "no_determinado", doubt="sin_dato", explanation=NOTE)
    good = make_pair([DOC_OK, SIGN_OPEN], groups=[first, second],
                     extra_records={1: [DOC_OK, SIGN_OPEN]})
    assert signature.rule(good, CTX) is not None
    bad = make_pair([DOC_OK, SIGN_OPEN], groups=[first, second],
                    extra_records={1: [DOC_OK, record(DATE_CONDITION, "no_determinado")]})
    assert signature.rule(bad, CTX) is None


@pytest.mark.parametrize("text", [
    "La declaración debe estar firmada por el oferente",
    "Firmado por el representante legal",
    "Declaraciones firmadas por los socios",
    "Firmas del representante",
    "Debe ser firmada digitalmente",
    "Debe firmar la declaración",
    "Los firmantes de la nota",
    "Suscripto por el oferente",
    "Declaración suscripta por el apoderado",
    "Declaración suscrito por el titular",
    "Nota suscrita",
    "Con rúbrica del oferente",
    "Rubricado en cada hoja",
    "Hojas rubricadas",
    "Con firma del oferente",
    "Con firma y aclaración",
    "Firma y aclaración del representante",
    "Con firma ológrafa en cada folio",
    "Firma digital del representante legal",
    "Debe llevar su firma",
    "Debe llevar su firma al pie.",
    "FIRMADA POR EL OFERENTE",
    "Firma del oferente",
])
def test_each_form_of_the_closed_list_names_the_signature(text):
    """REQ-213: cada forma de la lista cerrada (firma, firmado/a/os/as, suscripto/a, suscrito/a,
    rúbrica, rubricado/a, «con firma», «firma y aclaración»), con o sin tildes y mayúsculas."""
    assert signature.names_signature(text)


@pytest.mark.parametrize("text", [
    "El oferente confirma que está inscripto",
    "El oferente afirma que no tiene deudas",
    "La firma oferente cotizó el renglón",
    "Las firmas oferentes presentaron la garantía",
    "Contratar con firma extranjera",
    "La firma digital del certificado de la póliza",
    "La oferta está confirmada por el Portal",
    "Declaración afirmada bajo juramento",
    "Debe presentar la declaración jurada de habilidad",
    "La firma de la empresa fue constituida en 2020",
    "Su firma proveedora está inscripta",
])
def test_the_false_friends_do_not_name_the_signature(text):
    """REQ-213: «confirma», «afirma», «la firma oferente» (la firma como empresa), «firma digital del
    certificado» y las demás palabras que se parecen no son una condición de firma."""
    assert not signature.names_signature(text)


def test_a_false_friend_condition_that_is_missing_does_not_trigger_the_rule():
    """REQ-213: una condición que falta y no es de firma (aunque se le parezca) frena la regla."""
    other = record("El oferente confirma que no tiene deudas.", "no_determinado")
    assert rules.apply(make_pair([DOC_OK, other]), CTX) is None
    company = record("Contratar con la firma oferente.", "no_determinado")
    assert rules.apply(make_pair([DOC_OK, company]), CTX) is None


TESTER_PHRASES = [
    "Firma ausente.", "Se observa el espacio de firma en blanco.", "No obra firma.",
    "No obra firma del oferente.", "No hay firma.", "Ausencia de firma.", "Firma en blanco.",
    "No aparece firmada.", "No cuenta con firma.", "Sin sello ni firma.", "Careciendo de firma.",
    "Firma incompleta.", "La firma es ilegible.", "La firma no coincide con la del oferente.",
    "No se observa firma.", "No presenta rúbrica.", "El documento no está suscripto.",
    "Sin la firma.", "No está rubricada.", "No ha sido firmada.", "Está sin firmar.",
    "Falta firma del oferente.", "No tiene la firma.", "No contiene la firma.",
    "No se encuentra firmada.", "Nulo por falta de firma.", "Falta la firma.",
    "No figura la firma del oferente.", "No se ve la firma.", "Firmada por otra persona.",
]


@pytest.mark.parametrize("phrase", TESTER_PHRASES)
def test_any_other_thing_said_about_the_signature_in_the_datum_stops_the_rule(phrase):
    """REQ-213 (H-412-1): la regla rige solo si lo que dice el modelo es «no se puede comprobar»; con
    cualquier otra frase sobre la firma en el dato de la condición, o una que no se reconoce, no."""
    sign = record(SIGN_CONDITION, "no_determinado", datum=phrase)
    assert rules.apply(make_pair([DOC_OK, sign]), CTX) is None


@pytest.mark.parametrize("phrase", TESTER_PHRASES)
def test_any_other_thing_said_about_the_signature_in_the_explanation_stops_the_rule(phrase):
    """REQ-213 (H-412-1): lo mismo cuando está en la explicación del grupo o del punto."""
    assert rules.apply(make_pair([DOC_OK, SIGN_OPEN], explanation=NOTE + " " + phrase), CTX) is None
    group = combine.GroupResult(0, "no_determinado", doubt="sin_dato", explanation=phrase)
    pair = make_pair([DOC_OK, SIGN_OPEN], groups=[group])
    assert rules.apply(pair, CTX) is None


def test_a_signature_condition_without_datum_and_a_silent_explanation_applies():
    """REQ-213 (H-412-1): la condición de firma sin dato alguno habilita, también con una explicación
    que no dice nada de la firma."""
    pair = make_pair([DOC_OK, SIGN_OPEN], explanation="La oferta trae la declaración jurada.")
    assert rules.apply(pair, CTX) == "cumple_firma_sin_comprobar"


def test_the_system_notes_do_not_count_as_what_the_model_said():
    """REQ-213 (H-412-1): las notas que arma el sistema («Falta el dato de la condición…», «tiene un dato
    de la lectura sin la oración…») nombran la condición y no frenan la regla."""
    note = (NOTE + " Falta el dato de la condición: «La declaración debe estar firmada por el "
            "oferente». La condición «Firmada por el oferente» tiene un dato de la lectura sin la "
            "oración de la oferta que lo muestre, o que no alcanza para decidir.")
    assert rules.apply(make_pair([DOC_OK, SIGN_OPEN], explanation=note), CTX) == (
        "cumple_firma_sin_comprobar")


@pytest.mark.parametrize("dato", ["Declaración sin firma", "El documento no está firmado",
                                  "Firma ausente al pie"])
def test_a_datum_of_another_condition_that_says_unsigned_stops_the_rule(dato):
    """REQ-213 (H-412-2): el dato de cualquier condición del punto, no solo el de la de firma, que dice
    que el documento está sin firma, frena la regla."""
    other = record(DOC_CONDITION, "cumple", datum=dato, cite=offer_cite())
    assert rules.apply(make_pair([other, SIGN_OPEN]), CTX) is None


def test_a_citation_text_of_another_condition_that_says_unsigned_stops_the_rule():
    """REQ-213 (H-412-2): lo mismo con el texto de la cita de otra condición."""
    cite = {**offer_cite(), "texto": "Declaración sin firma del oferente."}
    other = record(DOC_CONDITION, "cumple", datum=DECLARATION, cite=cite)
    assert rules.apply(make_pair([other, SIGN_OPEN]), CTX) is None


@pytest.mark.parametrize("explanation", [
    "Falta el anexo II y no consta la firma del oferente.",
    "No consta la firma del oferente. No cumple con el plazo.",
])
def test_an_explanation_that_says_something_else_is_missing_stops_the_rule(explanation):
    """REQ-213 (H-412-2): la explicación del modelo no se pierde: si dice que falta otra cosa, la regla
    no rige."""
    assert rules.apply(make_pair([DOC_OK, SIGN_OPEN], explanation=explanation), CTX) is None


def test_the_original_explanation_is_kept_in_the_record():
    """REQ-213 (H-412-2, P6): si rige, la explicación original del modelo queda en `facts.firma.lectura`,
    además del texto fijo."""
    pair = make_pair([DOC_OK, SIGN_OPEN])
    rules.apply(pair, CTX)
    assert pair.combined.facts["firma"]["lectura"] == NOTE
    assert pair.combined.explanation != NOTE


def test_the_document_is_the_citation_of_a_met_condition_not_any_citation():
    """REQ-213 (H-412-3): el punto tiene una cita de la oferta pero ninguna condición que no es de firma
    quedó «cumple» con ella: no rige. El archivo de `facts.firma` es el de esa condición."""
    assert rules.apply(make_pair([SIGN_OPEN]), CTX) is None
    pair = make_pair([DOC_OK, SIGN_OPEN], citations=[located("otro.pdf", 7)])
    rules.apply(pair, CTX)
    assert pair.combined.facts["firma"]["documentos"] == [
        {"archivo": "declaracion.pdf", "pagina": 2}]
    assert "otro.pdf" not in pair.combined.explanation


def test_a_signature_condition_with_a_not_applicable_datum_stops_the_rule():
    """REQ-213 (aviso A-412-2): un dato «No aplica…» en la condición de firma no es «no se puede
    comprobar»."""
    sign = record(SIGN_CONDITION, "no_determinado", datum="No aplica: la oferta eligió otra forma.",
                  model_result="cumple")
    assert rules.apply(make_pair([DOC_OK, sign]), CTX) is None


@pytest.mark.parametrize("text", ["Deberá firmar el contrato el adjudicatario",
                                  "La firma del contrato se hará en 10 días",
                                  "Firmar el convenio marco", "Firma de la orden de compra"])
def test_signing_the_contract_is_a_later_act_not_the_signature_of_the_document(text):
    """REQ-213 (aviso A-412-2): «firmar el contrato» o «firma del contrato» no es una condición de
    firma del documento."""
    assert not signature.names_signature(text)
    assert rules.apply(make_pair([DOC_OK, record(text, "no_determinado")]), CTX) is None


# --- El orden de la cadena -----------------------------------------------------------------------


def test_the_rule_goes_right_before_the_absence_rule_and_after_all_the_others():
    """REQ-213: entra en `rules.RULES` justo antes de `absence.rule`, después de todas las demás."""
    names = [rule.__module__.rsplit(".", 1)[-1] for rule in rules.RULES]
    assert names[-2:] == ["signature", "absence"]
    assert names.index("signature") == len(names) - 2 and names.count("signature") == 1


# --- De punta a punta, con el modelo de guion ----------------------------------------------------


def declaration_call(call):
    return "declaración jurada" in call.requirement


def model_says(call, conditions, explanation=NOTE, result="no_determinado"):
    return says(result, (call.alias_with(DECLARATION), DECLARATION), conditions=conditions,
                explanation=explanation)


def doc_condition():
    return (DOC_CONDITION, DECLARATION, 1, "cumple")


def declaration_result(runs, procedure):
    return results_of(runs[0])[number_of(procedure, "declaración jurada")]


def test_end_to_end_the_missing_data_form_is_cumple_with_the_warning(
        offer, operator_user, procedure, model):
    """REQ-213: el caso inventado de punta a punta: el modelo encuentra la declaración, la cita y deja
    la condición de firma sin dato. El resultado guardado es «Cumple» con la regla, la cita de la
    oferta conservada (con su archivo y página), `facts.firma`, sin pregunta a la Comisión y con la
    versión de las reglas."""
    model.evaluates(lambda call: model_says(call, [
        doc_condition(), (SIGN_CONDITION, "", 0, "no_determinado")])
        if declaration_call(call) else None)
    _, runs = run_all(operator_user, procedure)
    result = declaration_result(runs, procedure)
    assert result.outcome == "cumple" and result.doubt == ""
    assert result.facts["regla"] == "cumple_firma_sin_comprobar"
    assert result.facts["version_reglas"]
    cites = list(result.citations.filter(kind="oferta"))
    assert cites and cites[0].text.startswith(DECLARATION)
    firma = result.facts["firma"]
    assert firma["condiciones"] == [SIGN_CONDITION]
    assert firma["documentos"] == [{"archivo": cites[0].document.title, "pagina": cites[0].page}]
    assert "mirarla en el original" in result.explanation
    assert not am.Question.objects.filter(result=result).exists()
    assert len(model.contrast_calls) == 0


def test_end_to_end_the_data_without_a_sentence_form_is_cumple_with_the_warning(
        offer, operator_user, procedure, model):
    """REQ-213: la otra forma: la condición «Firmada por el oferente» trae un dato de la lectura sin
    la oración de la oferta que lo muestre."""
    model.evaluates(lambda call: model_says(call, [
        doc_condition(), ("Firmada por el oferente", "No consta la firma en el texto extraído.", 0, "cumple")],
        explanation="La condición «Firmada por el oferente» tiene un dato de la lectura sin la "
                    "oración de la oferta que lo muestre.")
        if declaration_call(call) else None)
    _, runs = run_all(operator_user, procedure)
    result = declaration_result(runs, procedure)
    assert result.outcome == "cumple"
    assert result.facts["regla"] == "cumple_firma_sin_comprobar"
    assert result.facts["firma"]["condiciones"] == ["Firmada por el oferente"]


def test_end_to_end_a_missing_date_next_to_the_signature_stays_undetermined(
        offer, operator_user, procedure, model):
    """REQ-213: falta la firma y también otra condición: el punto queda como estaba."""
    model.evaluates(lambda call: model_says(call, [
        doc_condition(), (SIGN_CONDITION, "", 0, "no_determinado"),
        (DATE_CONDITION, "", 0, "no_determinado")]) if declaration_call(call) else None)
    _, runs = run_all(operator_user, procedure)
    result = declaration_result(runs, procedure)
    assert result.outcome == "no_determinado"
    assert result.facts.get("regla") != "cumple_firma_sin_comprobar"


def test_end_to_end_a_signature_the_model_says_is_missing_stays_undetermined(
        offer, operator_user, procedure, model):
    """REQ-213: la condición de firma con «no cumple» del modelo: el punto no es «Cumple»."""
    model.evaluates(lambda call: model_says(call, [
        doc_condition(), (SIGN_CONDITION, "El documento no tiene firma.", 1, "no_cumple")],
        explanation="El documento no está firmado.", result="no_cumple")
        if declaration_call(call) else None)
    _, runs = run_all(operator_user, procedure)
    result = declaration_result(runs, procedure)
    assert result.outcome != "cumple"
    assert result.facts.get("regla") != "cumple_firma_sin_comprobar"


# --- La confirmación en bloque -------------------------------------------------------------------


@pytest.fixture
def signature_point(offer, operator_user, procedure, model):
    """El resultado vigente del requisito de la declaración, «Cumple» con aviso de firma."""
    model.evaluates(lambda call: model_says(call, [
        doc_condition(), (SIGN_CONDITION, "", 0, "no_determinado")])
        if declaration_call(call) else None)
    run_all(operator_user, procedure)
    result = evaluate.current_result(offer, requirement_of(procedure, "declaración jurada"))
    assert result.facts["regla"] == signature.RULE
    return result


def test_a_point_with_the_signature_warning_is_not_confirmable_in_block(signature_point, offer):
    """REQ-213: `block_checks` no lo da por confirmable y dice por qué, con el motivo propio."""
    check = review.block_checks([signature_point], offer_id=offer.pk)[signature_point.pk]
    assert not check.confirmable and check.reason == "signature"
    assert "hay que mirar la firma en el original" in check.message
    assert review.BLOCK_REASONS["signature"] == (
        "hay que mirar la firma en el original: se confirma de a uno")


def test_the_server_refuses_the_signature_point_sent_by_hand_to_confirm_many(
        signature_point, offer, evaluator_user):
    """REQ-213: un id de esos mandado a mano a `confirm_many` no se confirma: no queda ninguna
    decisión y el rechazo dice cuál punto y por qué."""
    with pytest.raises(review.ReviewRefused) as error:
        review.confirm_many(evaluator_user, [signature_point.pk], offer_id=offer.pk)
    assert "hay que mirar la firma en el original" in str(error.value)
    assert error.value.detail["refused"] == [{"result": signature_point.pk, "reason": "signature"}]
    assert not am.Decision.objects.filter(result=signature_point).exists()


def test_the_individual_confirmation_of_the_signature_point_works(signature_point, evaluator_user):
    """REQ-213: la confirmación de a uno no cambia: la Comisión lo confirma después de mirar el
    original."""
    review.confirm(evaluator_user, signature_point.pk)
    assert review.state_of(signature_point) == "confirmado"
    assert review.effective_outcome(signature_point) == "cumple"



def test_end_to_end_a_signature_citation_that_was_not_found_stays_undetermined(
        offer, operator_user, procedure, model):
    """REQ-213: el modelo dice que la declaración está firmada con una cita que no está en la oferta
    (no se ubicó): el punto queda sin determinar."""
    def function(call):
        if not declaration_call(call):
            return None
        alias = call.alias_with(DECLARATION)
        return says("no_determinado", (alias, DECLARATION), (alias, "Un texto que no está."),
                    conditions=[doc_condition(),
                                (SIGN_CONDITION, "La declaración está firmada", 2, "cumple")],
                    explanation=NOTE)

    model.evaluates(function)
    _, runs = run_all(operator_user, procedure)
    result = declaration_result(runs, procedure)
    assert result.outcome == "no_determinado"
    assert result.facts.get("regla") != "cumple_firma_sin_comprobar"


def test_end_to_end_a_signature_condition_with_a_not_applicable_datum_stays_undetermined(
        offer, operator_user, procedure, model):
    """REQ-213: la condición de firma con el dato «No aplica…» no habilita la regla."""
    model.evaluates(lambda call: model_says(call, [
        doc_condition(), (SIGN_CONDITION, "No aplica: la oferta eligió otra forma.", 1, "cumple")])
        if declaration_call(call) else None)
    _, runs = run_all(operator_user, procedure)
    result = declaration_result(runs, procedure)
    assert result.outcome == "no_determinado"
    assert result.facts.get("regla") != "cumple_firma_sin_comprobar"


def test_end_to_end_a_model_that_says_the_signature_is_absent_stays_undetermined(
        offer, operator_user, procedure, model):
    """REQ-213 (H-412-1): «firma ausente» en el dato y «no obra firma» en la explicación."""
    model.evaluates(lambda call: model_says(call, [
        doc_condition(), (SIGN_CONDITION, "Firma ausente", 0, "no_consta")],
        explanation="No obra firma del oferente.") if declaration_call(call) else None)
    _, runs = run_all(operator_user, procedure)
    result = declaration_result(runs, procedure)
    assert result.outcome == "no_determinado"
