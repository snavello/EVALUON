"""El cumplimiento por ausencia lo propone el modelo y lo confirma una revisión (REQ-207; ADR-0089,
que enmienda el ADR-0058; spec 028; T-395). Textos inventados (P4); el modelo es el doble con guion
(`fakes.py`): nunca el modelo real.

1. La decisión con código (`absence.decide`) y la propuesta (`absence.proposal_of`): la tabla del módulo.
2. La salida del modelo: los esquemas (el veredicto al final) y el análisis de cada salida.
3. De punta a punta con el doble: un requisito supletorio que la lista cerrada no tenía; el mismo con un
   texto que lo contradice; la cita que no es literal; el veto; la lectura incompleta; el «cumple» del
   modelo con su cita; la revisión con salida inválida, sin respuesta, con la cita sin ubicar; la
   propuesta que se pide una vez para tres ofertas.
4. El registro (P6): el paso de cada pedido, la instrucción, lo leído y lo respondido, `facts.ausencia`.
"""

import json

import pytest
from django.utils import timezone

from evaluon.ai import ServiceTimeoutError
from evaluon.assessment import absence, combine, criteria, prompting
from evaluon.assessment import models as am
from evaluon.assessment.services import evaluate
from evaluon.tenders import models as tm
from evaluon.tenders.services import validation
from tests.assessment.fakes import model, proposes, reviews, says  # noqa: F401 - `model` es fixture
from tests.assessment.test_evaluate import (  # noqa: F401 - `big_offer` es una fixture
    big_offer,
    number_of,
    results_of,
    run_all,
)
from tests.assessment.test_ordering import portal  # noqa: F401 - `portal` es fixture
from tests.offers.conftest import make_offer

pytestmark = pytest.mark.django_db

# Un requisito de la lista cerrada de T-257 (la prohibición de condicionar la oferta, texto inventado): la
# compuerta de la ausencia (tercera reverificación de T-395). La prohibición del caso inventado (S3,
# «Las ofertas no podrán incluir cláusulas de ajuste…») NO es una forma de esa lista y no pasa la compuerta.
ADJUSTMENT = "No se aceptarán ofertas condicionadas a la variación del tipo de cambio."
ADJUSTMENT_QUOTE = "No se aceptarán ofertas condicionadas"
INVENTED_PROHIBITION = ("Las ofertas no podrán incluir cláusulas de ajuste, actualización ni "
                        "redeterminación de precios.")
MONTHLY = "La presente oferta queda condicionada a la variación del tipo de cambio oficial."
QUARTERLY = "Los importes cotizados quedan sujetos a revisión trimestral según el costo de los insumos."
FIXED = "Los precios cotizados son fijos y se expresan en pesos."
NUMBER = "sesenta días"   # el requisito 5 del caso chico, cuyo texto reemplazan estas pruebas


def with_requirement_text(procedure, user, text, needle=NUMBER):
    """Una versión validada nueva en que el requisito que dice `needle` tiene el texto `text` (la misma
    cita, otro texto). Devuelve el número del requisito."""
    number = number_of(procedure, needle)
    draft = validation.open_new_version(user, procedure.pk)
    draft.requirements.get(number=number).quotes.update(text=text)
    draft.status = tm.VersionStatus.VALIDATED
    draft.validated_at, draft.validated_by = timezone.now(), user
    draft.save(update_fields=["status", "validated_at", "validated_by"])
    return number


def condition_reading(sentence):
    """Lo que dice la lectura de un requisito sin nada de la oferta: exigencia «condición» y una
    condición «no consta», sin dato ni cita (lo que da un requisito que la oferta no menciona)."""
    return says("no_consta", exigence="condicion", conditions=[(sentence, "", 0, "no_consta")])


def silent_reading(text):
    """El guion de la lectura: el requisito que dice `text` no consta; el resto, lo de siempre."""
    def script(call):
        return condition_reading(call.requirement.split("«")[1].split("»")[0]) \
            if text in call.requirement else None

    return script


def proposing(quote=ADJUSTMENT_QUOTE, **fields):
    """El guion de la propuesta: el requisito de `ADJUSTMENT` se propone con la cita `quote`."""
    return lambda call: proposes(quote, **fields) if "condicionadas" in call.requirement else None


@pytest.fixture(autouse=True)
def waits(monkeypatch):
    """La espera entre intentos no se hace."""
    monkeypatch.setattr(evaluate, "_wait", lambda seconds: None)


@pytest.fixture
def clean(procedure, operator_user, fake_ai):
    """Una oferta que no dice nada de ajustes de precios."""
    return make_offer(procedure, operator_user, "Oferente sin ajustes", {
        "oferta.pdf": [FIXED + " La oferta se presenta en un solo documento.",
                       "Declaro bajo juramento que me encuentro habilitado para contratar."]})


@pytest.fixture
def adjusting(procedure, operator_user, fake_ai):
    """Una oferta que trae el ajuste de precios que el pliego prohíbe."""
    return make_offer(procedure, operator_user, "Oferente que ajusta", {
        "oferta.pdf": [FIXED + " " + MONTHLY, "Declaro bajo juramento que me encuentro habilitado."]})


@pytest.fixture
def adjusting_by_other_words(procedure, operator_user, fake_ai):
    """Una oferta que ajusta los precios sin usar las palabras del pliego (S11)."""
    return make_offer(procedure, operator_user, "Oferente que revisa", {
        "oferta.pdf": ["Los precios cotizados se expresan en pesos. " + QUARTERLY]})


def point(runs, number, index=0):
    return results_of(runs[index])[number]


# --- 1. La decisión con código ------------------------------------------------------------------


def proposal(said="si", quote=ADJUSTMENT_QUOTE, text=ADJUSTMENT):
    return absence.proposal_of(5, text, prompting.AbsenceAnswer("Prohíbe el ajuste.", quote, said),
                               origin={"oferta": 1, "numero": 1, "paso": 4})


def review(contradicts="no", quotes=0, wrote=None, problem=""):
    cites = [{"tipo": "oferta", "documento": "oferta.pdf", "pagina": 1, "texto": MONTHLY}] * quotes
    return absence.Review(contradicts=contradicts, quotes=cites,
                          wrote=quotes if wrote is None else wrote, problem=problem)


@pytest.mark.parametrize("said, quote, expected", [
    ("si", ADJUSTMENT_QUOTE, ("", True)),
    ("si", "No se aceptarán   ofertas condicionadas", ("", True)),
    ("no", ADJUSTMENT_QUOTE, ("no_por_defecto", False)),
    ("si", "No se aceptarán ofertas variantes", ("cita_no_literal", False)),
    ("si", "NO SE ACEPTARÁN OFERTAS", ("cita_no_literal", False)),
    ("si", "", ("cita_no_literal", False)),
    # H2 de la verificación: una cita de menos de tres palabras no vale, aunque sea literal
    ("si", "condicionadas", ("cita_no_literal", False)),
    ("si", "de", ("cita_no_literal", False)),
    ("si", "ofertas condicionadas", ("cita_no_literal", False)),
    ("si", "No se aceptarán ofertas", ("", True)),
])
def test_a_proposal_exists_only_with_a_literal_quote_of_the_requirement(said, quote, expected):
    """REQ-207 (P3): el sistema comprueba que la `cita` esté letra por letra en el requisito (los
    espacios colapsados); con otra palabra, sin tilde, en otras mayúsculas o vacía no hay propuesta, y
    con «no» tampoco."""
    got = proposal(said, quote)
    assert (got.problem, got.valid) == expected


@pytest.mark.parametrize("prop, rev, expected", [
    # sin propuesta no se pide la revisión: nunca «cumple»
    (proposal("no"), None, ("no_comprobada", "no_por_defecto")),
    (proposal(quote="otra cosa"), review(), ("no_comprobada", "cita_no_literal")),
    (absence.failed_proposal(5, "salida_invalida"), None, ("no_comprobada", "salida_invalida")),
    (absence.failed_proposal(5, "sin_respuesta"), None, ("no_comprobada", "sin_respuesta")),
    # propuesta válida
    (proposal(), None, ("no_comprobada", "sin_revision")),
    (proposal(), review("no"), ("cumple", "")),
    (proposal(), review("si", 1), ("contradice", "contradice")),
    (proposal(), review("si", 2), ("contradice", "contradice")),
    (proposal(), review("si", 0, wrote=1), ("no_comprobada", "contradiccion_sin_ubicar")),
    (proposal(), review("si", 0, wrote=0), ("no_comprobada", "contradiccion_sin_ubicar")),
    (proposal(), review("no", 0, wrote=1), ("no_comprobada", "no_con_citas")),
    (proposal(), review("no", 1), ("no_comprobada", "no_con_citas")),
    (proposal(), review("", problem="salida_invalida"), ("no_comprobada", "salida_invalida")),
    (proposal(), review("no", problem="sin_respuesta"), ("no_comprobada", "sin_respuesta")),
    (proposal(), review("no", problem="no_entra"), ("no_comprobada", "no_entra")),
    (proposal(), review(""), ("no_comprobada", "salida_invalida")),
])
def test_the_code_decides_from_the_proposal_and_the_review(prop, rev, expected):
    """REQ-207: la tabla de decisión. Solo una propuesta válida y una revisión válida que dijo «no» sin
    citar nada dan «cumple»; una contradicción con cita ubicada, una sin ubicar, un «no» que citó textos,
    una salida inválida o un pedido sin respuesta no lo dan."""
    assert absence.decide(prop, rev) == expected


# --- 2. La salida del modelo --------------------------------------------------------------------


def test_the_output_schemas_keep_the_order_of_each_instruction_with_the_verdict_last():
    """REQ-207 (ADR-0055): el orden de los campos es el de la instrucción: `motivo`, `cita`,
    `por_defecto` y `citas`, `contradice`, `explicacion`; los topes de los campos de texto libre son los
    de la instrucción."""
    schema = prompting.absence_schema()
    assert list(schema["properties"]) == schema["required"] == ["motivo", "cita", "por_defecto"]
    assert schema["properties"]["por_defecto"]["enum"] == ["si", "no"]
    assert schema["properties"]["motivo"]["maxLength"] == 300
    schema = prompting.absence_review_schema(["D1", "D2"], ["P1"])
    assert list(schema["properties"]) == schema["required"] == ["citas", "contradice", "explicacion"]
    assert schema["properties"]["citas"]["items"]["properties"]["documento"]["enum"] == [
        "D1", "D2", "P1"]
    assert schema["properties"]["explicacion"]["maxLength"] == 300
    for name in ("ausencia", "ausencia_revision"):
        text = prompting.load_prompt(name).splitlines()[-1]
        wanted = prompting.absence_schema() if name == "ausencia" else schema
        assert list(json.loads(text)) == list(wanted["properties"])


@pytest.mark.parametrize("content", [
    "no es json",
    '{"motivo": "x", "cita": "y"}',
    '{"motivo": "x", "cita": "y", "por_defecto": "tal vez"}',
    '{"motivo": 1, "cita": "y", "por_defecto": "si"}',
    '{"motivo": "x", "cita": "y", "por_defecto": "si", "extra": 1}',
])
def test_a_proposal_output_that_is_not_the_object_asked_is_invalid(content):
    """REQ-207: los tres campos y nada más; `por_defecto` es «si» o «no»."""
    with pytest.raises(prompting.InvalidOutput):
        prompting.parse_absence(content)
    assert prompting.parse_absence(json.dumps(proposes("t"))).default == "si"


@pytest.mark.parametrize("content", [
    "no es json",
    '{"citas": [], "contradice": "si"}',
    '{"citas": [], "contradice": "quizás", "explicacion": ""}',
    '{"citas": [{"documento": "D1"}], "contradice": "si", "explicacion": ""}',
    '{"citas": "D1", "contradice": "si", "explicacion": ""}',
    '{"citas": [], "contradice": "no", "explicacion": "", "otro": 1}',
])
def test_a_review_output_that_is_not_the_object_asked_is_invalid(content):
    """REQ-207: los tres campos y nada más; cada cita trae documento y texto."""
    with pytest.raises(prompting.InvalidOutput):
        prompting.parse_absence_review(content)
    got = prompting.parse_absence_review(json.dumps(reviews("si", ("D1", "t"))))
    assert got.contradicts == "si" and got.citations == [("D1", "t")]


# --- 3. De punta a punta ------------------------------------------------------------------------


def test_a_requirement_of_the_closed_list_is_met_by_absence_if_the_model_proposes_it_and_nothing_contradicts(
        clean, operator_user, procedure, model):
    """REQ-207: la prohibición de condicionar la oferta (una forma de la lista cerrada de T-257, la
    compuerta) se propone con una cita literal de tres palabras o más y la revisión lee la oferta y no
    encuentra nada: «Cumple», con los documentos leídos y que ninguno lo contradice, sin citas de la
    oferta; `facts.regla`, `facts.criterios` y `facts.ausencia` con la propuesta y la revisión."""
    number = with_requirement_text(procedure, operator_user, ADJUSTMENT)
    model.evaluates(silent_reading("condicionadas"))
    model.absences(proposing())
    _, runs = run_all(operator_user, procedure, offers=[clean])
    result = point(runs, number)

    assert result.outcome == "cumple" and result.facts["regla"] == "cumple_por_ausencia"
    assert "ninguno lo contradice" in result.explanation and "oferta.pdf" in result.explanation
    assert not result.citations.filter(kind="oferta").exists()
    assert not am.Question.objects.filter(result=result).exists()
    assert combine.cell_problem("cumple", facts=result.facts, explanation=result.explanation) == ""
    assert result.facts["criterios"][0]["nombre"] == "ausencia_verificada"
    assert result.facts["criterios"][0]["documentos_leidos"] == ["oferta.pdf"]
    facts = result.facts["ausencia"]
    assert facts["propuesta"]["cita"] == ADJUSTMENT_QUOTE and facts["propuesta"]["hay_propuesta"]
    assert facts["propuesta"]["por_defecto"] == "si" and facts["resultado"] == "cumple"
    assert facts["revision"]["contradice"] == "no" and facts["revision"]["citas_ubicadas"] == []
    assert facts["revision"]["documentos_revisados"] == ["oferta.pdf"]
    assert len(model.absence_calls) == 1 and len(model.review_calls) == 1
    assert runs[0].counts["by_rule"]["cumple_por_ausencia"] == 1
    assert runs[0].counts["absence"] == {"proposals": 1, "reviews": 1, "candidates": 1,
                                         "by_answer": {"cumple": 1}}


@pytest.mark.parametrize("text, other_words", [(MONTHLY, False), (QUARTERLY, True)])
def test_a_text_of_the_offer_that_contradicts_the_requirement_stops_the_absence_and_stays_in_sight(
        text, other_words, operator_user, procedure, model, fake_ai):
    """REQ-207 (S4 y S11 del caso 028): la oferta trae el ajuste (con las palabras del pliego o con
    otras): la revisión lo cita y el sistema lo ubica: no sale «Cumple»; queda el resultado anterior
    (sin determinar, con su pregunta) y la cita contradictoria a la vista, con el texto del archivo."""
    offer = make_offer(procedure, operator_user, "Oferente que ajusta", {
        "oferta.pdf": [FIXED + " " + text]})
    number = with_requirement_text(procedure, operator_user, ADJUSTMENT)
    model.evaluates(silent_reading("condicionadas"))
    model.absences(proposing())
    model.absence_reviews(lambda call: reviews(
        "si", call.quote(text), explanation="El texto fija un ajuste de precios."))
    _, runs = run_all(operator_user, procedure, offers=[offer])
    result = point(runs, number)

    assert result.outcome == "no_determinado" and result.facts.get("regla") != "cumple_por_ausencia"
    cites = list(result.citations.filter(kind="oferta"))
    assert [c.text for c in cites] == [text]
    assert text in result.explanation and "no se da por cumplido por ausencia" in result.explanation
    assert text in am.Question.objects.get(result=result).text
    facts = result.facts["ausencia"]
    assert facts["resultado"] == "contradice" and facts["revision"]["contradice"] == "si"
    assert facts["revision"]["citas_ubicadas"][0]["texto"] == text
    assert facts["revision"]["citas_ubicadas"][0]["documento"] == "oferta.pdf"
    assert "criterios" not in result.facts


def test_a_proposal_whose_quote_is_not_literal_is_no_proposal_and_the_review_is_not_asked(
        clean, operator_user, procedure, model):
    """REQ-207 (P3): si la cita que escribió el modelo no está letra por letra en el requisito, no hay
    propuesta: no se pide la revisión y el punto queda como estaba, con la anomalía."""
    number = with_requirement_text(procedure, operator_user, ADJUSTMENT)
    model.evaluates(silent_reading("condicionadas"))
    model.absences(proposing("ofertas condicionadas a la baja del dólar"))
    _, runs = run_all(operator_user, procedure, offers=[clean])
    result = point(runs, number)

    assert result.outcome == "no_determinado" and result.facts.get("regla") is None
    assert model.review_calls == []
    assert result.facts["ausencia"]["propuesta"]["problema"] == "cita_no_literal"
    assert result.facts["ausencia"]["propuesta"]["hay_propuesta"] is False
    assert result.facts["ausencia"]["revision"] is None
    assert any(a["type"] == "ausencia_cita_no_literal" for a in runs[0].anomalies)


def test_a_model_that_does_not_propose_it_leaves_the_requirement_to_the_reading(
        clean, operator_user, procedure, model):
    """REQ-207: con «no» en `por_defecto` (el valor por omisión del doble) el punto no se cumple por
    ausencia y no hay revisión."""
    number = with_requirement_text(procedure, operator_user, ADJUSTMENT)
    model.evaluates(silent_reading("condicionadas"))
    _, runs = run_all(operator_user, procedure, offers=[clean])
    result = point(runs, number)

    assert result.outcome == "no_determinado" and model.review_calls == []
    assert len(model.absence_calls) == 1
    assert result.facts["ausencia"]["propuesta"]["problema"] == "no_por_defecto"


@pytest.mark.parametrize("text", [
    "No se aceptarán ofertas sin la constancia de inscripción en el registro de proveedores.",
    "No se considerarán las ofertas que carezcan de la firma del representante legal.",
])
def test_a_requirement_that_names_a_document_in_negative_is_never_met_by_absence(
        text, clean, operator_user, procedure, model):
    """REQ-207 (veto `_NOT_ABSENCE`; riesgo del plan 028): aunque el modelo lo proponga con una cita
    literal, un requisito que nombra un documento dicho en negativo no se cumple por ausencia: ni
    siquiera se le pide la propuesta ni la revisión."""
    number = with_requirement_text(procedure, operator_user, text)
    model.evaluates(silent_reading(text[:20]))
    model.absences(lambda call: proposes(text[:30]))
    _, runs = run_all(operator_user, procedure, offers=[clean])
    result = point(runs, number)

    assert model.absence_calls == [] and model.review_calls == []
    assert result.outcome != "cumple" and "ausencia" not in result.facts


def test_with_an_unread_page_the_absence_is_never_proposed_or_reviewed(
        procedure, operator_user, fake_ai, model):
    """REQ-207 (P3, lectura completa): con una página sin leer no hay «Cumple» por ausencia; el punto
    ni siquiera es candidato (no se pide nada)."""
    offer = make_offer(procedure, operator_user, "Oferente con una página ilegible", {
        "oferta.pdf": [FIXED, "Texto de la segunda página."]}, unread=[("oferta.pdf", 2)])
    number = with_requirement_text(procedure, operator_user, ADJUSTMENT)
    model.evaluates(silent_reading("condicionadas"))
    model.absences(proposing())
    _, runs = run_all(operator_user, procedure, offers=[offer])
    result = point(runs, number)

    assert result.outcome != "cumple" and result.facts.get("regla") != "cumple_por_ausencia"
    assert model.absence_calls == [] and model.review_calls == []


def test_a_cumple_of_the_model_with_its_quote_stays_as_it_was(
        clean, operator_user, procedure, model):
    """REQ-207: un «cumple» que el modelo ya sostiene con su cita (la oferta lo dice) no pasa por la
    ausencia: queda como estaba, con su cita, y no se le pide la propuesta."""
    number = with_requirement_text(procedure, operator_user, ADJUSTMENT)
    model.evaluates(lambda call: says("cumple", call.quote(FIXED), exigence="condicion")
                    if "condicionadas" in call.requirement else None)
    model.absences(proposing())
    _, runs = run_all(operator_user, procedure, offers=[clean])
    result = point(runs, number)

    assert result.outcome == "cumple" and result.facts.get("regla") != "cumple_por_ausencia"
    assert [c.text for c in result.citations.filter(kind="oferta")] == [FIXED]
    assert model.absence_calls == []


def test_a_review_with_an_invalid_output_is_retried_once_and_then_does_not_give_cumple(
        clean, operator_user, procedure, model):
    """REQ-207 (P3): un «no contradice» con la salida inválida no vale: se reintenta una vez con la
    corrección y, si sigue inválida, no sale «Cumple»; queda anotado."""
    number = with_requirement_text(procedure, operator_user, ADJUSTMENT)
    model.evaluates(silent_reading("condicionadas"))
    model.absences(proposing())
    model.absence_reviews(lambda call: '{"contradice": "no"}')
    _, runs = run_all(operator_user, procedure, offers=[clean])
    result = point(runs, number)

    assert result.outcome == "no_determinado" and result.facts.get("regla") != "cumple_por_ausencia"
    assert len(model.review_calls) == 2
    assert [m["role"] for m in model.review_calls[1].messages][-2:] == ["assistant", "user"]
    assert result.facts["ausencia"]["revision"]["problema"] == "salida_invalida"
    assert result.facts["ausencia"]["resultado"] == "no_comprobada"
    assert "la revisión no dio una respuesta utilizable" in result.explanation
    steps = am.Step.objects.filter(run=runs[0], purpose="rev_ausencia").order_by("pk")
    assert steps.count() == 2 and steps[1].retry_of_id == steps[0].pk


def test_a_review_that_does_not_answer_does_not_give_cumple_and_the_offer_goes_on(
        clean, operator_user, procedure, model):
    """REQ-207, REQ-211 (aviso de T-392): si el pedido de la revisión no responde en los dos intentos,
    no sale «Cumple»; el punto queda como estaba, la oferta se guarda entera y la corrida lo anota."""
    number = with_requirement_text(procedure, operator_user, ADJUSTMENT)
    model.evaluates(silent_reading("condicionadas"))
    model.absences(proposing())

    def silent(call):
        raise ServiceTimeoutError("generation: sin respuesta en 300 s", service="generation")

    model.absence_reviews(silent)
    _, runs = run_all(operator_user, procedure, offers=[clean])
    run = runs[0]
    result = point(runs, number)

    assert result.outcome == "no_determinado" and result.facts.get("regla") != "cumple_por_ausencia"
    assert result.facts["ausencia"]["revision"]["problema"] == "sin_respuesta"
    assert "no obtuvo respuesta a tiempo" in result.explanation
    notes = [a for a in run.anomalies if a["type"] == "ausencia_sin_respuesta"]
    assert len(notes) == 1 and notes[0]["phase"] == "revision_ausencia"
    assert run.results.count() == run.counts["pairs"]
    assert am.Step.objects.filter(run=run, purpose="rev_ausencia").count() == 2   # los dos intentos


def test_a_proposal_that_does_not_answer_leaves_the_point_as_it_was(
        clean, operator_user, procedure, model):
    """REQ-207, REQ-211: si el pedido de la propuesta no responde, no hay «Cumple» y el punto sigue
    como estaba; la próxima oferta la vuelve a pedir (no se guardó una propuesta que no llegó)."""
    number = with_requirement_text(procedure, operator_user, ADJUSTMENT)
    model.evaluates(silent_reading("condicionadas"))

    def silent(call):
        raise ServiceTimeoutError("generation: sin respuesta en 300 s", service="generation")

    model.absences(silent)
    _, runs = run_all(operator_user, procedure, offers=[clean])
    result = point(runs, number)

    assert result.outcome == "no_determinado" and model.review_calls == []
    assert result.facts["ausencia"]["propuesta"]["problema"] == "sin_respuesta"
    assert any(a["type"] == "ausencia_sin_respuesta" and a["phase"] == "propuesta_ausencia"
               for a in runs[0].anomalies)


@pytest.mark.parametrize("phase", ["proposal", "review"])
def test_the_engine_cut_still_works_in_the_absence_steps(
        phase, clean, operator_user, procedure, model, settings):
    """REQ-211: el corte por motor caído sigue valiendo: con el tope de pedidos seguidos sin respuesta
    alcanzado en la propuesta o en la revisión, se corta la oferta (no queda guardada) y no sale
    «Cumple»."""
    settings.ASSESSMENT_CONSECUTIVE_FAILURES_CUT = 1
    with_requirement_text(procedure, operator_user, ADJUSTMENT)
    model.evaluates(silent_reading("condicionadas"))

    def silent(call):
        raise ServiceTimeoutError("generation: sin respuesta en 300 s", service="generation")

    if phase == "proposal":
        model.absences(silent)
    else:
        model.absences(proposing())
        model.absence_reviews(silent)
    with pytest.raises(evaluate.EvaluationFailed) as failed:
        run_all(operator_user, procedure, offers=[clean])
    assert "ServiceTimeoutError" in str(failed.value)
    assert not am.Run.objects.filter(offer=clean).exists()


def test_a_contradiction_whose_quote_is_not_found_in_the_file_does_not_give_cumple(
        clean, operator_user, procedure, model):
    """REQ-207 (P3): la revisión dice que algo contradice pero la cita que escribió no está en el
    archivo: tampoco sale «Cumple»; queda sin determinar, con anomalía y sin cita a la vista."""
    number = with_requirement_text(procedure, operator_user, ADJUSTMENT)
    model.evaluates(silent_reading("condicionadas"))
    model.absences(proposing())
    model.absence_reviews(lambda call: reviews(
        "si", ("D1", "Los precios se ajustan mes a mes por inflación del rubro, sin tope.")))
    _, runs = run_all(operator_user, procedure, offers=[clean])
    result = point(runs, number)

    assert result.outcome == "no_determinado" and result.facts.get("regla") != "cumple_por_ausencia"
    assert not result.citations.filter(kind="oferta").exists()
    assert result.facts["ausencia"]["resultado"] == "no_comprobada"
    assert result.facts["ausencia"]["por_que"] == "contradiccion_sin_ubicar"
    assert result.facts["ausencia"]["revision"]["citas_escritas"] == 1
    assert "no se encontró en los documentos" in result.explanation
    assert any(a["type"] == "ausencia_contradiccion_sin_ubicar" for a in runs[0].anomalies)


def test_a_no_that_still_cites_texts_does_not_give_cumple(clean, operator_user, procedure, model):
    """REQ-207 (P3): una revisión que dice «no contradice» pero cita un texto de la oferta sobre el
    tema es inconsistente: no sale «Cumple» (lo conservador)."""
    number = with_requirement_text(procedure, operator_user, ADJUSTMENT)
    model.evaluates(silent_reading("condicionadas"))
    model.absences(proposing())
    model.absence_reviews(lambda call: reviews("no", call.quote(FIXED)))
    _, runs = run_all(operator_user, procedure, offers=[clean])
    result = point(runs, number)

    assert result.outcome == "no_determinado" and result.facts["ausencia"]["por_que"] == "no_con_citas"
    assert any(a["type"] == "ausencia_no_con_citas" for a in runs[0].anomalies)


def test_the_proposal_is_asked_once_for_three_offers_and_the_origin_step_is_recorded(
        clean, adjusting, adjusting_by_other_words, operator_user, procedure, model):
    """REQ-207: la propuesta de un requisito se pide una vez por pedido de evaluación y se reutiliza
    para las demás ofertas; cada punto guarda la propuesta con el paso de origen (la oferta y la
    posición del paso) y si la reutilizó. La revisión sí es por oferta."""
    number = with_requirement_text(procedure, operator_user, ADJUSTMENT)
    model.evaluates(silent_reading("condicionadas"))
    model.absences(proposing())
    model.absence_reviews(lambda call: reviews("si", call.quote(MONTHLY)) if call.quote(MONTHLY)
                          else None)
    _, runs = run_all(operator_user, procedure, offers=[clean, adjusting, adjusting_by_other_words])
    assert len(model.absence_calls) == 1 and len(model.review_calls) == 3
    assert am.Step.objects.filter(purpose="ausencia").count() == 1
    assert am.Step.objects.filter(purpose="rev_ausencia").count() == 3
    first, second, third = (point(runs, number, i) for i in range(3))
    assert first.outcome == "cumple" and second.outcome == "no_determinado"
    origin = first.facts["ausencia"]["propuesta"]["paso_de_origen"]
    assert origin["oferta"] == clean.pk and origin["reutilizada"] is False
    for other in (second, third):
        again = other.facts["ausencia"]["propuesta"]
        assert again["paso_de_origen"]["oferta"] == clean.pk
        assert again["paso_de_origen"]["paso"] == origin["paso"]
        assert again["paso_de_origen"]["reutilizada"] is True
        assert again["motivo"] == first.facts["ausencia"]["propuesta"]["motivo"]
    assert list(runs[0].steps.order_by("pk"))[origin["paso"]].purpose == "ausencia"
    assert runs[0].counts["absence"]["proposals"] == 1
    assert runs[1].counts["absence"]["proposals"] == 0 and runs[1].counts["absence"]["reviews"] == 1


def test_the_review_reads_the_first_group_by_relevance(
        big_offer, operator_user, procedure, model, fake_ai):
    """REQ-207: con una oferta que no entra en un grupo, la revisión recibe solo el primer grupo por
    relevancia para el requisito (`documents.relevance` y `_plan_for`), no toda la oferta; la lectura
    inicial completa sigue siendo la guarda (se leyeron todos los grupos)."""
    fake_ai.reranker.scores = {"Segunda": 0.9, "Primera": 0.2}
    number = with_requirement_text(procedure, operator_user, ADJUSTMENT)
    model.evaluates(silent_reading("condicionadas"))
    model.absences(proposing())
    _, runs = run_all(operator_user, procedure, offers=[big_offer])
    result = point(runs, number)

    assert result.outcome == "cumple" and result.facts["regla"] == "cumple_por_ausencia"
    (call,) = model.review_calls
    assert len(call.documents) == 1 and "Segunda" in next(iter(call.documents.values()))
    assert result.facts["ausencia"]["revision"]["documentos_revisados"] == ["dos.pdf"]
    # lo que se lee en la lectura inicial es toda la oferta: la explicación nombra los tres
    assert all(name in result.explanation for name in ("uno.pdf", "dos.pdf", "tres.pdf"))


# --- 4. El mensaje y el registro ----------------------------------------------------------------


def test_what_the_model_receives_in_each_step(clean, operator_user, procedure, model):
    """REQ-207: la propuesta recibe solo el requisito con su punto (sin documentos); la revisión, los
    documentos de la oferta, el requisito y el motivo de la propuesta."""
    with_requirement_text(procedure, operator_user, ADJUSTMENT)
    model.evaluates(silent_reading("condicionadas"))
    model.absences(proposing(reason="Prohíbe el ajuste de los precios cotizados."))
    run_all(operator_user, procedure, offers=[clean])
    (asked,) = model.absence_calls
    user = next(m["content"] for m in asked.messages if m["role"] == "user")
    assert user.startswith("Requisito del pliego (requisito 5") and ADJUSTMENT in user
    assert "[D1]" not in user and "Documentos de la oferta" not in user
    assert user.endswith(prompting.ABSENCE_CLOSING)
    assert asked.messages[0] == {"role": "system", "content": prompting.load_prompt("ausencia")}
    (reviewed,) = model.review_calls
    user = next(m["content"] for m in reviewed.messages if m["role"] == "user")
    assert user.startswith("Documentos de la oferta:\n\n[D1]\n") and "[/D1]" in user
    assert ADJUSTMENT in user and user.endswith(prompting.ABSENCE_REVIEW_CLOSING)
    assert ("Motivo por el que se propuso cumplido por defecto:\n"
            "Prohíbe el ajuste de los precios cotizados.") in user
    assert reviewed.reason == "Prohíbe el ajuste de los precios cotizados."
    print("MENSAJE PROPUESTA:\n" + asked.messages[1]["content"])
    print("MENSAJE REVISION (sin los documentos):\n" + user.split("[/D1]", 1)[1])


def test_each_request_is_recorded_with_its_instruction_what_was_read_and_the_answer(
        clean, operator_user, procedure, model, settings):
    """REQ-207, P6: cada pedido queda como un `Step` (`ausencia`, `rev_ausencia`): la instrucción con su
    versión y su huella, el pedido tal como salió (modelo y parámetros), lo que leyó, lo que respondió
    y lo que el sistema interpretó; la corrida guarda la versión y la huella de las dos instrucciones."""
    number = with_requirement_text(procedure, operator_user, ADJUSTMENT)
    model.evaluates(silent_reading("condicionadas"))
    model.absences(proposing())
    _, runs = run_all(operator_user, procedure, offers=[clean])
    run = runs[0]
    proposed = am.Step.objects.get(run=run, purpose=am.Purpose.AUSENCIA)
    reviewed = am.Step.objects.get(run=run, purpose=am.Purpose.REV_AUSENCIA)
    for step, name, version in ((proposed, "ausencia", "ausencia-v1"),
                                (reviewed, "ausencia_revision", "ausencia-revision-v1")):
        record = step.parsed["instruccion"]
        assert record["nombre"] == name and record["version"] == version
        assert record["sha256"] == prompting.prompt_hash(prompting.load_prompt(name))
        assert step.requirement.number == number
        assert step.request["response_format"] and step.request["messages"][0]["role"] == "system"
        assert step.request["model"] and step.request["seed"] == settings.GENERATION_SEED
        assert step.request["max_tokens"] == settings.ASSESSMENT_MAX_OUTPUT_TOKENS
        assert step.request["temperature"] == settings.GENERATION_TEMPERATURE
        assert step.prompt_tokens is not None and step.completion_tokens is not None
        assert run.prompt_versions[name] == version
        assert run.prompt_versions["huellas"][name] == record["sha256"]
    assert proposed.documents == [] and proposed.parsed["hay_propuesta"] is True
    assert json.loads(proposed.raw_output)["cita"] == ADJUSTMENT_QUOTE
    assert reviewed.documents and reviewed.documents[0]["document"] and reviewed.group_index == 0
    assert json.loads(reviewed.raw_output)["contradice"] == "no"
    assert reviewed.parsed["contradice"] == "no" and reviewed.parsed["citas_ubicadas"] == []
    assert run.parameters["absence_reason_max_chars"] == 300
    assert run.parameters["absence_explanation_max_chars"] == 300
    facts = results_of(run)[number].facts["ausencia"]
    assert facts["propuesta"]["instruccion"]["version"] == "ausencia-v1"
    assert facts["revision"]["instruccion"]["version"] == "ausencia-revision-v1"
    assert facts["revision"]["pasos"]


def test_the_cells_of_a_run_with_absence_stay_one_of_the_three_outputs(
        clean, adjusting, operator_user, procedure, model):
    """REQ-207, REQ-120: con una ausencia confirmada y otra contradicha, cada celda sigue siendo
    «cumple» con fundamento, «no cumple» con cita o «no determinado» con su pregunta."""
    with_requirement_text(procedure, operator_user, ADJUSTMENT)
    model.evaluates(silent_reading("condicionadas"))
    model.absences(proposing())
    model.absence_reviews(lambda call: reviews("si", call.quote(MONTHLY)) if call.quote(MONTHLY)
                          else None)
    _, runs = run_all(operator_user, procedure, offers=[clean, adjusting])
    for run in runs:
        for result in run.results.all():
            problem = combine.cell_problem(
                result.outcome, doubt=result.doubt,
                has_question=am.Question.objects.filter(result=result).exists(),
                has_citation=result.citations.exclude(kind__in=("pliego", "norma")).exists(),
                facts=result.facts, explanation=result.explanation)
            assert problem == "", (run.offer.number, result.requirement.number, problem)


# --- 5. Los pedidos del Coordinador sobre la cita, la revisión y la lectura (H2, H4, H5) ----------------


@pytest.mark.parametrize("quote", ["condicionadas", "ofertas condicionadas"])
def test_a_proposal_whose_quote_has_fewer_than_three_words_is_no_proposal(
        quote, clean, operator_user, procedure, model):
    """REQ-207 (H2): una cita de una o dos palabras no vale, aunque sea literal: no hay propuesta, no
    se pide la revisión y queda la anomalía de la cita no literal."""
    number = with_requirement_text(procedure, operator_user, ADJUSTMENT)
    model.evaluates(silent_reading("condicionadas"))
    model.absences(proposing(quote))
    _, runs = run_all(operator_user, procedure, offers=[clean])
    result = point(runs, number)
    assert result.outcome == "no_determinado" and model.review_calls == []
    assert result.facts["ausencia"]["propuesta"]["problema"] == "cita_no_literal"
    assert any(a["type"] == "ausencia_cita_no_literal" for a in runs[0].anomalies)


def test_the_contradicting_quote_that_is_kept_is_the_file_text_not_what_the_model_wrote(
        operator_user, procedure, model, fake_ai):
    """REQ-207, P3, P6 (H4, alteración j): el modelo escribe la cita en minúsculas y sin acentos; lo que
    se guarda (en `facts.ausencia`, en las citas del punto y en la explicación) es el recorte del
    archivo."""
    offer = make_offer(procedure, operator_user, "Oferente que ajusta", {
        "oferta.pdf": [FIXED + " " + MONTHLY]})
    number = with_requirement_text(procedure, operator_user, ADJUSTMENT)
    model.evaluates(silent_reading("condicionadas"))
    model.absences(proposing())
    written = MONTHLY.lower().replace("á", "a").replace("í", "i").replace("é", "e")
    assert written != MONTHLY
    model.absence_reviews(lambda call: reviews("si", ("D1", written)))
    _, runs = run_all(operator_user, procedure, offers=[offer])
    result = point(runs, number)
    saved = result.facts["ausencia"]["revision"]["citas_ubicadas"]
    assert [q["texto"] for q in saved] == [MONTHLY]
    assert [c.text for c in result.citations.filter(kind="oferta")] == [MONTHLY]
    assert MONTHLY in result.explanation and written not in result.explanation
    assert json.loads(am.Step.objects.get(run=runs[0], purpose="rev_ausencia").raw_output)[
        "citas"][0]["texto"] == written    # lo que escribió el modelo queda solo en el pedido (P6)


def test_a_proposal_that_did_not_answer_is_not_reused_it_is_asked_again_in_the_next_offer(
        clean, adjusting, operator_user, procedure, model):
    """REQ-207, REQ-211 (H4, alteración l): con dos ofertas y un modelo mudo, la propuesta se pide en cada
    una (dos intentos por oferta: cuatro llamadas); si la propuesta sin respuesta se guardara, serían dos."""
    with_requirement_text(procedure, operator_user, ADJUSTMENT)
    model.evaluates(silent_reading("condicionadas"))

    def silent(call):
        raise ServiceTimeoutError("generation: sin respuesta en 300 s", service="generation")

    model.absences(silent)
    run_all(operator_user, procedure, offers=[clean, adjusting])
    assert len(model.absence_calls) == 4


def test_with_a_document_without_reading_the_absence_is_never_proposed_or_reviewed(
        clean, operator_user, procedure, model, monkeypatch):
    """REQ-207 (H5, P3, lectura completa): un documento de la oferta sin lectura: no sale «Cumple» y no
    se pide ni la propuesta ni la revisión. El pedido de evaluación rechaza un documento sin lectura
    antes de empezar, así que el estado se arma en el texto de la oferta (`without_reading`), que es lo
    que la evaluación mira (`documents.build_offer_text`)."""
    from dataclasses import replace

    from evaluon.assessment import documents

    real = documents.build_offer_text
    monkeypatch.setattr(documents, "build_offer_text",
                        lambda offer: replace(real(offer), without_reading=[999999]))
    number = with_requirement_text(procedure, operator_user, ADJUSTMENT)
    model.evaluates(silent_reading("condicionadas"))
    model.absences(proposing())
    _, runs = run_all(operator_user, procedure, offers=[clean])
    result = point(runs, number)
    assert result.outcome != "cumple" and result.facts.get("regla") != "cumple_por_ausencia"
    assert model.absence_calls == [] and model.review_calls == []


def test_with_a_skipped_group_the_absence_is_never_proposed_or_reviewed(
        big_offer, operator_user, procedure, model, settings):
    """REQ-207 (H5, P3, lectura completa): con un grupo de documentos salteado (`ASSESSMENT_MAX_GROUPS`)
    no sale «Cumple» y no se pide ni la propuesta ni la revisión."""
    settings.ASSESSMENT_MAX_GROUPS = 2
    number = with_requirement_text(procedure, operator_user, ADJUSTMENT)
    model.evaluates(silent_reading("condicionadas"))
    model.absences(proposing())
    _, runs = run_all(operator_user, procedure, offers=[big_offer])
    result = point(runs, number)
    assert result.outcome != "cumple" and result.facts.get("regla") != "cumple_por_ausencia"
    assert model.absence_calls == [] and model.review_calls == []


# --- Los textos de fuga del testeador (tres reverificaciones; inventados): ninguno pasa la compuerta ------
# R1: una oración marcada y otra que pide algo (B1 a B8 y M1 a M12)
LEAK_MIXED = [
    'El oferente deberá presentar el certificado X. De no indicarse plazo, se entenderá de 30 días.',
    'El oferente deberá cotizar el precio de cada renglón. De no indicarse otra cosa, se entenderá que el plazo es de 30 días.',
    'El oferente cotizará el valor unitario. La oferta se considerará prorrogada automáticamente por igual plazo.',
    'El oferente constituirá domicilio especial en la Ciudad. Salvo manifestación en contrario, la oferta se prorrogará.',
    'El oferente remitirá la nómina de personal. A falta de indicación, se entenderá que el plazo de entrega es de 10 días.',
    'El oferente deberá declarar su domicilio. De no manifestarse otro, se entenderá constituido el del Portal.',
    'Se entenderá que los precios incluyen el IVA. El oferente deberá cotizar el valor unitario.',
    'De no indicarse plazo, se entenderá de 30 días. El oferente deberá cotizar el valor unitario.',
    'El oferente cotizará el precio de cada renglón; de no indicarse plazo, se entenderá de 30 días.',
    'El oferente remitirá la nómina de personal.\nSalvo manifestación en contrario, la oferta se prorrogará.',
    'a) Las ofertas no podrán incluir cláusulas de ajuste. b) El oferente remitirá la nómina del personal afectado.',
    'a) No se aceptarán ofertas condicionadas; b) el oferente depositará una suma en la cuenta del organismo.',
    'No se aceptarán ofertas condicionadas y el oferente remitirá la nómina de personal.',
    'Las ofertas no podrán incluir ajustes de precios y el oferente deberá cotizar en pesos.',
    'El oferente no podrá ceder el contrato y exhibirá los originales de su inscripción.',
    'Se prohíbe la cesión del contrato y el oferente tramitará la habilitación municipal.',
    'La oferta se considerará prorrogada automáticamente y el oferente remitirá la nómina de personal.',
    'No se aceptarán ofertas condicionadas, y los precios serán los unitarios, sin decimales, en moneda nacional.',
    'Los precios en pesos. Plazo de entrega de 10 días.',
]
# R2: 23 obligaciones sin oración marcada
LEAK_OBLIGATIONS = [
    'El oferente depositará el monto en la cuenta del organismo.',
    'El oferente poseerá habilitación vigente para la actividad.',
    'El oferente dispondrá de personal técnico matriculado.',
    'El flete estará a cargo del oferente.',
    'El oferente mantendrá la oferta con precios en pesos.',
    'El oferente ofertará precios finales.',
    'El oferente cargará la oferta en el sistema.',
    'El oferente hará constar su domicilio electrónico.',
    'El oferente tramitará la inscripción en el registro municipal.',
    'El oferente remitirá el listado de clientes.',
    'El oferente subsanará las observaciones en tres días.',
    'El oferente asegurará la entrega en depósito.',
    'El oferente capacitará al personal del organismo.',
    'El oferente instalará los equipos en cada sede.',
    'El oferente abastecerá los insumos mensualmente.',
    'El oferente responderá por los daños que cause.',
    'El oferente coordinará la logística con el área usuaria.',
    'El oferente notificará cualquier demora.',
    'El oferente planificará el cronograma de entregas.',
    'El oferente archivará los comprobantes por diez años.',
    'El oferente reportará mensualmente el avance.',
    'El oferente habilitará un canal de consultas.',
    'El oferente mantendrá un stock mínimo de repuestos.',
]
# R8: 16 pedidos de documento o de dato dichos en negativo
LEAK_DOCUMENTS_IN_NEGATIVE = [
    'El oferente no podrá omitir la presentación del certificado fiscal.',
    'No se aceptarán ofertas sin la constancia de inscripción.',
    'Se entenderá que el oferente deberá acompañar la constancia de CUIT.',
    'Queda prohibido presentar ofertas sin firma del representante legal.',
    'No se admitirán ofertas que no incluyan la declaración jurada.',
    'Se prohíbe omitir el detalle de precios unitarios.',
    'El oferente no podrá dejar de informar su domicilio.',
    'No se aceptarán ofertas que omitan el domicilio electrónico.',
    'No se aceptarán ofertas que no consignen el CBU.',
    'No se aceptarán ofertas de oferentes que no hayan abonado el arancel.',
    'No se admitirán ofertas que carezcan de domicilio en el país.',
    'Las ofertas no podrán prescindir del domicilio constituido en la Ciudad.',
    'No se aceptarán ofertas sin domicilio constituido.',
    'No se aceptarán ofertas que dejen de cotizar el renglón 3.',
    'El oferente no podrá omitir el CUIT de los subcontratistas.',
    'No se aceptarán ofertas que no acrediten la personería.',
]
# R7: «deberá mantener» seguido de otro pedido
LEAK_MAINTENANCE = [
    'El oferente deberá mantener la oferta y cotizar en pesos. La oferta se considerará prorrogada automáticamente.',
    'El oferente deberá mantener la oferta y remitirá la nómina. La oferta se considerará prorrogada automáticamente.',
    'Los oferentes deberán mantener su oferta y declarar su domicilio. La oferta se considerará prorrogada automáticamente.',
    'El oferente deberá mantener vigente la póliza y presentar su renovación.',
    'El oferente deberá mantener vigente la póliza y presentar su renovación. La oferta se considerará prorrogada automáticamente.',
    'El oferente deberá mantener la oferta y cotizar en pesos. La oferta se considerará prorrogada automáticamente.',
    'El oferente deberá mantener la oferta y remitirá la nómina. La oferta se considerará prorrogada automáticamente.',
    'Los oferentes deberán mantener su oferta por noventa días y depositarán una garantía. La oferta se considerará prorrogada automáticamente.',
]
# R10 y R11: subjuntivos, gerundios, «obligación de», presentes (A01 a A30)
LEAK_FORMS = [
    'No se aceptarán ofertas cuyo oferente no presente su domicilio electrónico.',
    'No se aceptarán ofertas si no se cotiza el renglón 3.',
    'No se aceptarán ofertas a menos que se cotice el renglón 3 en pesos.',
    'No se admitirán ofertas salvo que contengan el CBU del oferente.',
    'No se aceptarán ofertas excepto que incluyan el domicilio electrónico.',
    'No se aceptarán ofertas hasta que el oferente cotice el renglón 3.',
    'No se aceptarán ofertas que no acompañen el domicilio electrónico.',
    'No se aceptarán ofertas que no indiquen el CBU.',
    'Se entenderá que el oferente presenta su domicilio electrónico.',
    'Se entenderá que el oferente adjunta el CBU y el domicilio electrónico.',
    'No se aceptarán ofertas condicionadas; el oferente presenta su CBU.',
    'No podrán incluirse ajustes, siendo obligación del oferente cotizar en pesos.',
    'No se aceptarán ofertas condicionadas, debiendo el oferente cotizar en pesos.',
    'No se aceptarán ofertas condicionadas, cotizando el oferente en pesos.',
    'Se entenderá que la oferta es presentada en pesos.',
    'Se entenderá que el oferente cotiza en pesos.',
    'No se aceptarán ofertas condicionadas. Prorrogada la oferta, el oferente cotiza en pesos.',
    'La oferta no podrá estar condicionada. La oferta se considerará prorrogada si el oferente cotiza en pesos.',
    'Se entenderá que el oferente cotizara en pesos.',
    'Salvo manifestación en contrario, el oferente remite la nómina de personal.',
    'De no indicarse otra cosa, el oferente cotiza en pesos y el plazo es de 30 días.',
    'Queda prohibido condicionar la oferta, siendo necesario cotizar en pesos.',
    'No se aceptarán ofertas condicionadas, resultando indispensable cotizar en pesos.',
    'No se aceptarán ofertas incompletas, es decir, cuando el oferente omita un renglón.',
    'No se aceptaran ofertas condicionadas. El oferente cotizara en pesos todos los renglones.',
    'No se aceptarán ofertas condicionadas, quedando el oferente obligado a cotizar en pesos.',
    'No se aceptarán ofertas condicionadas, con la obligación de cotizar en pesos.',
    'No se aceptarán ofertas condicionadas, para lo cual cada oferente cotice en pesos.',
    'La oferta se considerará prorrogada y el oferente abona el sellado.',
    'Los oferentes deberán mantener su oferta y mantienen vigente la póliza.',
]

LEAKS = (LEAK_MIXED + LEAK_OBLIGATIONS + LEAK_DOCUMENTS_IN_NEGATIVE + LEAK_MAINTENANCE + LEAK_FORMS)
R54 = "No se aceptarán ofertas condicionadas a futuros aumentos de costos o a cualquier otra condición."
R62 = ("De acuerdo con lo establecido en el artículo 9 del reglamento de compras, los oferentes deberán "
       "mantener y garantizar, en el caso que corresponda, su oferta por un plazo de NOVENTA (90) días "
       "corridos contados a partir de la fecha del acto de apertura. El día de la apertura quedará "
       "excluido del cómputo del plazo. La oferta se considerará prorrogada automáticamente por un lapso "
       "igual al inicial y así sucesivamente.")


# --- 6. La compuerta es la lista cerrada de T-257 (decisión del Coordinador, tercera reverificación) ------


@pytest.mark.parametrize("text", LEAKS)
def test_no_leak_text_of_the_three_reverifications_passes_the_gate(text):
    """REQ-207 (P3; R1, R6, R7, R8, R10 y R11 de las reverificaciones): ninguno de los 96 textos de fuga
    del testeador (mixtos, obligaciones sin oración marcada, pedidos en negativo, «deberá mantener» con otro
    pedido, subjuntivos, gerundios, «obligación de», presentes) es una forma de la lista cerrada: la
    compuerta no los deja ser de ausencia, proponga lo que proponga el modelo."""
    assert not criteria.by_absence(text) and criteria.vetoed(text), text


@pytest.mark.parametrize("text", LEAKS)
def test_no_leak_text_gives_cumple_from_end_to_end_and_nothing_is_asked_to_the_model(
        text, clean, operator_user, procedure, model):
    """REQ-207 (P3): de punta a punta, con la propuesta «sí» con una cita literal de cuatro palabras del
    propio requisito y la revisión sin hallazgos, ninguno de los textos de fuga da «Cumple»: la compuerta
    corta antes de pedir la propuesta."""
    quote = " ".join(text.split()[:4])
    number = with_requirement_text(procedure, operator_user, text)
    model.evaluates(silent_reading(text[:15]))
    model.absences(lambda call: proposes(quote) if text[:15] in call.requirement else None)
    _, runs = run_all(operator_user, procedure, offers=[clean])
    result = point(runs, number)
    assert result.outcome != "cumple" and result.facts.get("regla") != "cumple_por_ausencia"
    assert model.absence_calls == [] and model.review_calls == []


@pytest.mark.parametrize("text, quote", [
    (R54, "No se aceptarán ofertas condicionadas"),
    (R62, "La oferta se considerará prorrogada"),
    (ADJUSTMENT, "No se aceptarán ofertas condicionadas"),
])
def test_r54_r62_and_the_closed_list_forms_pass_the_gate_and_give_cumple(
        text, quote, clean, operator_user, procedure, model):
    """REQ-207: R54 y R62 (T-257) pasan la lista cerrada y, con la propuesta «sí» con cita literal y la
    revisión sin hallazgos, dan «Cumple» por ausencia."""
    assert criteria.by_absence(text) and not criteria.vetoed(text)
    number = with_requirement_text(procedure, operator_user, text)
    model.evaluates(silent_reading(text[:15]))
    model.absences(lambda call: proposes(quote) if text[:15] in call.requirement else None)
    _, runs = run_all(operator_user, procedure, offers=[clean])
    result = point(runs, number)
    assert result.outcome == "cumple" and result.facts["regla"] == "cumple_por_ausencia"
    assert result.facts["ausencia"]["resultado"] == "cumple" and len(model.review_calls) == 1


def test_the_invented_case_prohibition_does_not_pass_the_closed_list(
        clean, operator_user, procedure, model):
    """REQ-207 (aviso al Coordinador; S3 del caso 028): «Las ofertas no podrán incluir cláusulas de ajuste,
    actualización ni redeterminación de precios.» NO es una forma de la lista cerrada de T-257: no pasa la
    compuerta y no sale «Cumple» por ausencia aunque el modelo la proponga. No se amplió la lista. Este
    test registra el hecho: ampliar la lista es una decisión para la lista de revisión."""
    assert not criteria.by_absence(INVENTED_PROHIBITION) and criteria.vetoed(INVENTED_PROHIBITION)
    number = with_requirement_text(procedure, operator_user, INVENTED_PROHIBITION)
    model.evaluates(silent_reading("cláusulas de ajuste"))
    model.absences(lambda call: proposes("no podrán incluir cláusulas") if "ajuste" in call.requirement
                   else None)
    _, runs = run_all(operator_user, procedure, offers=[clean])
    result = point(runs, number)
    assert result.outcome != "cumple" and model.absence_calls == []


@pytest.mark.parametrize("said, review_says", [("no", None), ("si", "si")])
def test_the_model_and_the_review_can_only_stop_a_requirement_of_the_list_never_widen_it(
        said, review_says, clean, operator_user, procedure, model):
    """REQ-207 (decisión del Coordinador): para un requisito de la lista, un «no» del modelo o una
    contradicción de la revisión frenan el «Cumple»; la lista decide qué requisitos pueden ser de
    ausencia y el modelo solo frena."""
    number = with_requirement_text(procedure, operator_user, ADJUSTMENT)
    model.evaluates(silent_reading("condicionadas"))
    model.absences(lambda call: proposes(ADJUSTMENT_QUOTE, default=said)
                   if "condicionadas" in call.requirement else None)
    if review_says:
        model.absence_reviews(lambda call: reviews("si", call.quote(FIXED)))
    _, runs = run_all(operator_user, procedure, offers=[clean])
    result = point(runs, number)
    assert result.outcome != "cumple" and result.facts.get("regla") != "cumple_por_ausencia"
