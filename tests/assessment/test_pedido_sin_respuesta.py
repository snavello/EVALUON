"""Un pedido al modelo que no responde se reintenta una vez y, si vuelve a fallar, deja solo ese
punto sin determinar (REQ-211; ADR-0092; T-392). Caso chico y textos inventados (P4); el modelo es
el doble con guion (`fakes.py`): nunca el modelo real. La espera entre intentos se sustituye."""

import pytest

from evaluon.ai import InputTooLongError, ServiceTimeoutError, ServiceUnavailableError
from evaluon.assessment import combine, evaluation
from evaluon.assessment import models as am
from evaluon.assessment.services import evaluate
from tests.assessment.fakes import model, says  # noqa: F401 - `model` es una fixture
from tests.assessment.test_evaluate import (  # noqa: F401
    DECLARATION,
    number_of,
    results_of,
    run_all,
)

pytestmark = pytest.mark.django_db

TIMEOUT = ServiceTimeoutError("generation: sin respuesta en 300 s", service="generation")
UNAVAILABLE = ServiceUnavailableError("generation: no responde", service="generation")
EXPLANATION = ("No se pudo evaluar este requisito: el pedido al modelo no respondió a tiempo "
               "(dos intentos).")


@pytest.fixture(autouse=True)
def waits(monkeypatch):
    """La espera entre intentos no se hace: se anota lo que se pidió esperar."""
    asked = []
    monkeypatch.setattr(evaluate, "_wait", asked.append)
    return asked


def failing(*needles, times, error=TIMEOUT, otherwise=None):
    """Un guion de lectura: el pedido de un requisito que nombra alguna de `needles` falla las
    primeras `times` veces con `error`; el resto, como `otherwise` (o el guion por omisión)."""
    seen = {}

    def script(call):
        for needle in needles:
            if needle in call.requirement:
                seen[needle] = seen.get(needle, 0) + 1
                if seen[needle] <= times:
                    raise error
        return otherwise(call) if otherwise else None

    script.seen = seen
    return script


def cumple_declaration(call):
    if "declaración jurada" in call.requirement:
        return says("cumple", call.quote(DECLARATION), exigence="condicion")
    return None


def steps_of(run, requirement=None):
    found = run.steps.order_by("pk")
    return [s for s in found if requirement is None or s.requirement == requirement]


def unanswered(run):
    return [a for a in run.anomalies if a["type"] == "pedido_sin_respuesta"]


# --- 1. Falla una vez: se reintenta y sale bien ---------------------------------------------------


def test_a_request_that_fails_once_is_retried_and_the_point_comes_out_normal(
        offer, operator_user, procedure, model, waits, settings):
    """REQ-211: un pedido sin respuesta se reintenta una vez; si el segundo responde, el punto
    sale como si nada, y el intento fallido queda como un paso con su anomalía."""
    settings.ASSESSMENT_RETRY_WAIT_SECONDS = 7
    model.evaluates(failing("declaración jurada", times=1, otherwise=cumple_declaration))
    _, runs = run_all(operator_user, procedure, offers=[offer])
    run = runs[0]
    number = number_of(procedure, "declaración jurada")
    result = results_of(run)[number]
    assert result.outcome == "cumple" and result.doubt == ""
    assert waits == [7]                              # esperó lo que dice la configuración
    failed = [s for s in steps_of(run) if any(a["type"] == "pedido_sin_respuesta"
                                              for a in s.anomalies)]
    assert len(failed) == 1 and failed[0].requirement.number == number
    assert failed[0].purpose == am.Purpose.GRUPO and failed[0].request  # lo que se envió (P6)
    attempt = failed[0].anomalies[0]
    assert attempt["reason"] == "timeout" and attempt["attempt"] == 1
    assert run.counts["no_se_pudo_evaluar"]["pairs"] == 0
    assert unanswered(run) == []                     # no quedó ningún punto sin evaluar


def test_a_service_that_is_unavailable_is_retried_too(offer, operator_user, procedure, model):
    """REQ-211: `ServiceUnavailableError` se trata como el tiempo vencido."""
    model.evaluates(failing("declaración jurada", times=1, error=UNAVAILABLE,
                            otherwise=cumple_declaration))
    _, runs = run_all(operator_user, procedure, offers=[offer])
    result = results_of(runs[0])[number_of(procedure, "declaración jurada")]
    assert result.outcome == "cumple"
    reasons = [a["reason"] for s in steps_of(runs[0]) for a in s.anomalies
               if a["type"] == "pedido_sin_respuesta"]
    assert reasons == ["service_unavailable"]


def test_an_input_too_long_is_not_retried_as_unanswered(offer, operator_user, procedure, model):
    """REQ-211: lo que no entra en el contexto no es un pedido sin respuesta: sigue su camino de
    siempre (no se reintenta ni se cuenta como tal)."""
    error = InputTooLongError("generation: entrada larga", service="generation")
    script = failing("declaración jurada", times=99, error=error)
    model.evaluates(script)
    _, runs = run_all(operator_user, procedure, offers=[offer])
    assert unanswered(runs[0]) == [] and runs[0].counts["no_se_pudo_evaluar"]["pairs"] == 0


# --- 2. Falla dos veces: solo ese punto queda sin evaluar ----------------------------------------


def test_a_request_that_fails_twice_leaves_only_that_point_undetermined(
        offer, operator_user, procedure, model):
    """REQ-211: si el segundo intento también falla, ese punto queda «no se pudo evaluar» con su
    explicación y su pregunta; los demás puntos de la oferta se evalúan normal y la oferta se
    guarda."""
    model.evaluates(failing("declaración jurada", times=2))
    _, runs = run_all(operator_user, procedure, offers=[offer])
    run = runs[0]
    results = results_of(run)
    number = number_of(procedure, "declaración jurada")
    broken = results[number]
    assert broken.outcome == "no_determinado" and broken.doubt == "no_se_pudo_evaluar"
    assert broken.explanation == EXPLANATION
    question = am.Question.objects.get(result=broken).text
    closing = question.splitlines()[-1]
    assert "Comisión" in closing and not combine.addresses_offeror(closing), question
    assert broken.facts["no_se_pudo_evaluar"]["intentos"] == 2
    assert broken.facts["no_se_pudo_evaluar"]["motivo"] == "timeout"
    # Los demás puntos: leídos, no afectados (sin el motivo nuevo) y la corrida entera guardada.
    others = [r for n, r in results.items() if n != number]
    assert others and all(r.doubt != "no_se_pudo_evaluar" for r in others)
    assert len(results) == run.counts["pairs"]


def test_the_failed_attempts_and_the_affected_points_are_in_the_run_record(
        offer, operator_user, procedure, model):
    """REQ-211, P6: cada intento fallido es un paso con la anomalía; la corrida lista los puntos
    afectados en `counts` y en `anomalies`."""
    model.evaluates(failing("declaración jurada", times=2))
    _, runs = run_all(operator_user, procedure, offers=[offer])
    run = runs[0]
    requirement = results_of(run)[number_of(procedure, "declaración jurada")].requirement
    mine = steps_of(run, requirement)
    failed = [s for s in mine if any(a["type"] == "pedido_sin_respuesta" for a in s.anomalies)]
    assert len(failed) == 2 and all(s.request for s in failed)
    assert [s.anomalies[0]["attempt"] for s in failed] == [1, 2] or \
        sorted(s.anomalies[0]["attempt"] for s in failed) == [1, 2]
    listed = unanswered(run)
    assert [a["requirement"] for a in listed] == [requirement.number]
    assert listed[0]["attempts"] == 2 and listed[0]["reason"] == "timeout"
    assert run.counts["no_se_pudo_evaluar"] == {"pairs": 1, "requirements": [requirement.number]}
    assert run.counts["by_doubt"]["no_se_pudo_evaluar"] == 1
    assert run.counts["model_requests"] >= 2


# --- 3. Falla el contraste -------------------------------------------------------------------------


def test_a_contrast_that_does_not_answer_leaves_only_that_point_undetermined(
        offer, operator_user, procedure, model):
    """REQ-211: el pedido del contraste de un «cumple» que no responde (dos veces) deja ese punto
    «no se pudo evaluar»; el resto de la oferta sigue."""
    model.evaluates(cumple_declaration)
    calls = []

    def contrast(call):
        calls.append(call)
        raise TIMEOUT

    model.contrasts(contrast)
    _, runs = run_all(operator_user, procedure, offers=[offer])
    run = runs[0]
    result = results_of(run)[number_of(procedure, "declaración jurada")]
    assert result.outcome == "no_determinado" and result.doubt == "no_se_pudo_evaluar"
    assert result.explanation == EXPLANATION
    assert result.facts["no_se_pudo_evaluar"]["paso"] == "contraste"
    assert len(calls) == 2                           # un intento y un reintento
    assert run.counts["no_se_pudo_evaluar"]["pairs"] == 1
    purposes = {s.purpose for s in steps_of(run, result.requirement)
                if any(a["type"] == "pedido_sin_respuesta" for a in s.anomalies)}
    assert purposes == {am.Purpose.CONTRASTE}


# --- 4. Tres seguidos: el motor está caído -------------------------------------------------------


def test_three_points_in_a_row_cut_the_offer_as_before(offer, operator_user, procedure, model):
    """REQ-211: si fallan tres puntos seguidos, la oferta falla como hoy: no se guarda nada y la
    falla es la del servicio."""
    model.evaluates(lambda call: (_ for _ in ()).throw(TIMEOUT))
    with pytest.raises(evaluate.EvaluationFailed, match="ServiceTimeoutError"):
        run_all(operator_user, procedure, offers=[offer])
    assert not am.Run.objects.filter(offer=offer).exists()
    assert not am.Result.objects.filter(offer=offer).exists()
    assert len(model.calls) == 6                     # tres puntos, dos intentos cada uno


def test_failures_that_are_not_in_a_row_do_not_cut_the_offer(
        offer, operator_user, procedure, model, settings):
    """REQ-211: un punto que responde en el medio corta la cuenta: los fallos separados no
    cortan la oferta."""
    settings.ASSESSMENT_CONSECUTIVE_FAILURES_CUT = 2
    # Falla el primer punto (dos intentos), responde el segundo, falla el tercero (dos intentos).
    state = {"points": []}

    def alternate(call):
        key = " ".join(call.requirement.split())
        if key not in state["points"]:
            state["points"].append(key)
        index = state["points"].index(key)
        if index % 2 == 0:
            raise TIMEOUT
        return None

    model.evaluates(alternate)
    _, runs = run_all(operator_user, procedure, offers=[offer])
    run = runs[0]
    assert run.counts["no_se_pudo_evaluar"]["pairs"] >= 2
    assert len(results_of(run)) == run.counts["pairs"]


# --- 5. Las tres salidas ------------------------------------------------------------------------


def test_every_cell_of_a_run_with_a_point_that_did_not_answer_has_one_of_the_three_outputs(
        offer, operator_user, procedure, model):
    """REQ-120, REQ-211: el motivo nuevo no rompe la invariante de las tres salidas: la celda
    «no se pudo evaluar» lleva su explicación y su pregunta a la Comisión."""
    model.evaluates(failing("declaración jurada", times=2))
    _, runs = run_all(operator_user, procedure, offers=[offer])
    found = evaluation.three_outputs(runs[0])
    assert not (found["sin_documento_sin_pregunta"] or found["no_determinado_sin_nombrar"]
                or found["problems"]), found


def test_the_combine_module_knows_the_new_reason():
    """REQ-211: la explicación fija, `_default_ask` y `cell_problem` conocen el motivo."""
    assert combine.NOT_EVALUATED_NOTE == EXPLANATION
    undetermined = combine.Combined(outcome="no_determinado", doubt=combine.NOT_EVALUATED,
                                    explanation=EXPLANATION)
    asked = combine.compose_question(3, "Texto del requisito.", undetermined)
    assert asked and "Comisión" in asked.splitlines()[-1]
    assert not combine.addresses_offeror(asked.splitlines()[-1])
    assert combine.cell_problem("no_determinado", doubt=combine.NOT_EVALUATED,
                                has_question=True, explanation=EXPLANATION) == ""
    assert combine.cell_problem("no_determinado", doubt=combine.NOT_EVALUATED,
                                has_question=False, explanation=EXPLANATION) != ""


def test_the_wait_between_attempts_is_a_setting_and_can_be_zero(
        offer, operator_user, procedure, model, waits, settings):
    """REQ-211: la espera sale de `settings.ASSESSMENT_RETRY_WAIT_SECONDS`; en cero no se espera."""
    settings.ASSESSMENT_RETRY_WAIT_SECONDS = 0
    model.evaluates(failing("declaración jurada", times=1))
    run_all(operator_user, procedure, offers=[offer])
    assert waits in ([], [0])


@pytest.mark.parametrize("failure", [TimeoutError("timed out"),
                                     __import__("urllib.error").error.URLError(TimeoutError("t"))])
def test_an_expired_wait_of_the_engine_reaches_the_evaluation_as_service_timeout(
        monkeypatch, failure):
    """REQ-211 (punto a confirmar del plan): un tiempo de espera vencido del motor de lotes llega a
    `evaluate` como `ServiceTimeoutError` (`ai.post_json` lo traduce), que es lo que el reintento
    captura."""
    import urllib.request

    from evaluon import ai
    from evaluon.ai import generation

    def expired(request, timeout=None):
        raise failure

    monkeypatch.setattr(urllib.request, "urlopen", expired)
    with pytest.raises(ai.ServiceTimeoutError, match="sin respuesta en 300 s"):
        generation.generate_batch([{"role": "user", "content": "x"}], {"type": "object",
                                  "properties": {}}, max_tokens=10, timeout=300)


def test_the_two_counts_of_the_points_not_evaluated_agree_when_a_fixed_rule_decides_after():
    """REQ-211: `counts["no_se_pudo_evaluar"]` cuenta por el resultado final del par: un par que
    quedó sin respuesta y una regla fija resolvió después (conserva los `facts`, pero su motivo ya
    es otro) no figura, igual que en `by_doubt`."""
    from types import SimpleNamespace

    def pair(number, doubt, facts):
        combined = combine.Combined(outcome="no_determinado", doubt=doubt, facts=facts,
                                    citations=[], portal=[])
        return SimpleNamespace(requirement=SimpleNamespace(number=number), combined=combined,
                               rule=None)

    marked = {"no_se_pudo_evaluar": {"paso": "lectura"}}
    pairs = [pair(1, combine.NOT_EVALUATED, marked),
             pair(2, "pendiente_informe_tecnico", marked),   # lo decidió después una regla fija
             pair(3, "duda", {})]
    counts = evaluate._counts(pairs, [])
    assert counts["no_se_pudo_evaluar"] == {"pairs": 1, "requirements": [1]}
    assert counts["by_doubt"]["no_se_pudo_evaluar"] == counts["no_se_pudo_evaluar"]["pairs"]


def test_when_the_engine_stops_answering_the_offers_that_are_left_are_not_tried(
        offer, operator_user, procedure, model):
    """REQ-211: tres ofertas; la primera se evalúa y queda guardada, en la segunda el motor deja
    de responder (corte de tres puntos seguidos) y la tercera no hace ningún pedido al modelo."""
    from tests.offers.conftest import make_offer

    broken = make_offer(procedure, operator_user, "Oferta con el motor caído", {
        "x.pdf": ["BOOM del servicio."]})
    last = make_offer(procedure, operator_user, "Oferta que no se intenta", {
        "y.pdf": ["Texto de la tercera oferta, ZETA."]})

    def script(call):
        if "BOOM" in "".join(call.documents.values()):
            raise TIMEOUT

    model.evaluates(script)
    requested = evaluate.request_evaluation(operator_user, procedure,
                                            offers=[offer, broken, last])
    with pytest.raises(evaluate.EvaluationFailed) as failed:
        evaluate.execute(requested.request, operator_user, channel=am.Channel.SCREEN,
                         audit_channel=evaluate.Channel.SCREEN, job=requested.job)
    message = str(failed.value)
    assert f"oferta {broken.number}: ServiceTimeoutError" in message
    assert ("El motor de IA no responde: se cortó la evaluación después de 6 pedidos seguidos "
            f"sin respuesta en la oferta {broken.number}; las ofertas que faltaban no se "
            f"intentaron ({last.number})") in message
    assert am.Run.objects.filter(offer=offer).count() == 1          # la primera quedó guardada
    assert not am.Run.objects.filter(offer=broken).exists()
    assert not am.Run.objects.filter(offer=last).exists()
    assert not any("ZETA" in "".join(c.documents.values()) for c in model.calls)


def _three_offers(procedure, operator_user, offer):
    from tests.offers.conftest import make_offer

    broken = make_offer(procedure, operator_user, "Oferta que falla por otra causa", {
        "x.pdf": ["BOOM del servicio."]})
    last = make_offer(procedure, operator_user, "Oferta que sigue", {
        "y.pdf": ["Texto de la tercera oferta, ZETA."]})
    return broken, last


def test_an_offer_that_fails_for_another_cause_does_not_stop_the_ones_that_are_left(
        offer, operator_user, procedure, model):
    """REQ-211: solo el corte por el motor que no responde frena a las ofertas que faltan; una
    oferta que falla por otra causa (una excepción ajena) se informa y las
    siguientes se evalúan y se guardan."""
    broken, last = _three_offers(procedure, operator_user, offer)
    cause = RuntimeError("falla ajena al motor")

    def script(call):
        if "BOOM" in "".join(call.documents.values()):
            raise cause

    model.evaluates(script)
    requested = evaluate.request_evaluation(operator_user, procedure,
                                            offers=[offer, broken, last])
    with pytest.raises(evaluate.EvaluationFailed) as failed:
        evaluate.execute(requested.request, operator_user, channel=am.Channel.SCREEN,
                         audit_channel=evaluate.Channel.SCREEN, job=requested.job)
    assert "El motor de IA no responde" not in str(failed.value)
    assert am.Run.objects.filter(offer=offer).count() == 1
    assert am.Run.objects.filter(offer=last).count() == 1       # la que seguía se evaluó


def test_the_engine_cut_mark_travels_with_the_request_unanswered_not_with_a_shared_exception(
        offer, operator_user, procedure, model):
    """REQ-211: la marca del corte por motor caído la lleva `RequestUnanswered`, declarada; una
    excepción compartida (la misma instancia lanzada en otra oferta, sin corte) no arrastra la
    marca de un corte anterior y no frena a las demás ofertas."""
    assert evaluate.RequestUnanswered.engine_cut == 0
    from tests.offers.conftest import make_offer

    first = make_offer(procedure, operator_user, "Oferta con el motor caído", {
        "x.pdf": ["BOOM del servicio."]})
    second = make_offer(procedure, operator_user, "Oferta con un solo punto sin respuesta", {
        "z.pdf": ["Texto con un solo fallo, ALFA."]})
    third = make_offer(procedure, operator_user, "Oferta que sigue", {
        "y.pdf": ["Texto de la última oferta, ZETA."]})
    shared = ServiceTimeoutError("generation: sin respuesta", service="generation")
    seen = {"alfa": 0}

    def script(call):
        text = "".join(call.documents.values())
        if "BOOM" in text:
            raise shared
        if "ALFA" in text and "declaración jurada" in call.requirement:
            seen["alfa"] += 1
            raise shared                    # la misma instancia, pero un punto solo: no corta

    model.evaluates(script)
    requested = evaluate.request_evaluation(operator_user, procedure, offers=[first])
    with pytest.raises(evaluate.EvaluationFailed):
        evaluate.execute(requested.request, operator_user, channel=am.Channel.SCREEN,
                         audit_channel=evaluate.Channel.SCREEN, job=requested.job)
    assert not hasattr(shared, "engine_cut")        # la marca no queda en la instancia ajena
    model.calls.clear()
    from evaluon.tenders.models import Job
    Job.objects.all().update(status="done")
    again = evaluate.request_evaluation(operator_user, procedure, offers=[second, third])
    evaluate.execute(again.request, operator_user, channel=am.Channel.SCREEN,
                     audit_channel=evaluate.Channel.SCREEN, job=again.job)
    assert seen["alfa"] >= 2
    assert am.Run.objects.filter(offer=second).count() == 1
    assert am.Run.objects.filter(offer=third).count() == 1
