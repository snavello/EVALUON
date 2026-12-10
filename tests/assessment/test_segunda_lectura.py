"""La segunda lectura de los «Cumple» con decisión previa, autorización y guardado parcial (T-481;
REQ-240, REQ-243, REQ-244, REQ-245; ADR-0107, ADR-0108; plan 033, pieza D).

Datos inventados (P4) con un TEXTO CENTINELA por documento de clase reservada, doble del cliente externo
(`fake_external`): ninguna llamada real. Comprueba que sin autorización no se arma ningún pedido, que con ella
solo salen los puntos y documentos autorizados, que lo reservado no sale, que un punto con decisión de la
Comisión no se envía y que una decisión que aparece entre el envío y el guardado no se pisa, la forma de la
evaluación derivada parcial y que las cuentas de las pantallas siguen cerrando, el todo o nada del guardado y
el reintento sin pagar de nuevo, la evaluación completa sin envíos y el arnés retirado.
"""

import json
from io import StringIO

import pytest
from django.core.management import call_command
from django.core.management.base import CommandError

from evaluon.ai.external import guard
from evaluon.assessment import models as am
from evaluon.assessment import verifier
from evaluon.assessment.services import evaluate, review
from evaluon.audit import services as audit
from evaluon.audit.models import AuditEvent, EventType, Outcome
from evaluon.audit.models import Channel as AuditChannel
from evaluon.journey import cuenta, memo
from evaluon.second_pass import reading_gate
from tests.assessment.fakes import model  # noqa: F401 - fixture del motor local
from tests.assessment.test_evaluate import results_of, run_all
from tests.assessment.test_verifier import (  # noqa: F401 - fixtures y ayudas de la etapa
    DECLARATION,
    PRICES,
    REGISTRY,
    SI,
    answer,
    authorize,
    authorize_jobs,
    classify_documents,
    derived_of,
    evaluate_saved,
    external_requests,
    local_script,
    numbers,
    payload_text,
    real_cell,
    second_reading,
)
from tests.offers.conftest import make_offer

pytestmark = pytest.mark.django_db

KINDS = ("identidad", "tributario", "previsional", "sanciones", "dudoso", None)
REASON = {"identidad": "documento_identidad", "tributario": "documento_tributario",
          "previsional": "documento_previsional", "sanciones": "documento_sanciones",
          "dudoso": "documento_dudoso", None: "documento_sin_clasificar"}


def sentinel(kind):
    return f"CENTINELA-{(kind or 'sinclasificar').upper()}-QUELZORTAN"


@pytest.fixture
def reserved_case(procedure, operator_user, numbers, fake_external, fake_ai):  # noqa: F811
    """Una oferta con un documento común (`otro`) y uno por cada clase reservada o sin clasificar, cada uno
    con su centinela; una celda por documento (el requisito de la moneda cita el común, el de la declaración
    el reservado de turno)."""
    names = {"comun.pdf": [PRICES, DECLARATION]}
    for kind in KINDS:
        names[f"{kind or 'sinclasificar'}.pdf"] = [f"Texto inventado. {sentinel(kind)}"]
    offer = make_offer(procedure, operator_user, "Oferente inventado", names)
    docs = {d.file_name: d for d in om_documents(offer)}
    classify_documents(offer, "otro", only={"comun.pdf"})
    for kind in KINDS:
        if kind is not None:
            classify_documents(offer, kind, only={f"{kind}.pdf"})
    fake_external.enable(verifier.STAGE)
    fake_external.respond(SI)
    return offer, docs


def om_documents(offer):
    from evaluon.offers import models as om

    return list(om.Document.objects.filter(offer=offer))


def cells_for(numbers, docs, kind):  # noqa: F811
    """La celda de la moneda (cita el documento común) y la de la declaración (cita el reservado)."""
    reserved = docs[f"{kind or 'sinclasificar'}.pdf"]
    return [real_cell(numbers["moneda"], docs["comun.pdf"], PRICES),
            real_cell(numbers["declaracion"], reserved, f"Texto inventado. {sentinel(kind)}")]


def text_of_everything():
    """Todo lo que quedó registrado de lo que salió o se intentó mandar."""
    return json.dumps([e.detail for e in AuditEvent.objects.filter(
        event_type=EventType.EXTERNAL_REQUEST)], ensure_ascii=False)


# --- REQ-240, REQ-245: lo reservado no sale, con o sin autorización -------------------------------------


@pytest.mark.parametrize("kind", KINDS, ids=[str(k) for k in KINDS])
def test_without_authorization_no_request_is_built_and_the_reserved_class_keeps_its_reason(
        kind, reserved_case, numbers, operator_user, procedure):  # noqa: F811
    """REQ-240, REQ-245: sin autorización no se arma ningún pedido: ni uno enviado, ni uno bloqueado, ni un
    lote. El punto que cita un documento de clase reservada (o dudoso o sin clasificar) queda con el motivo
    de su clase y el otro, con `sin_autorizacion`; el centinela no está en ningún registro."""
    offer, docs = reserved_case
    cells = cells_for(numbers, docs, kind)

    done = verifier.verify(cells, offer=offer, run_id="prueba")

    assert [item.skipped for item in done.checked] == ["sin_autorizacion", REASON[kind]]
    assert not done.ran
    assert done.sent is None and done.blocked == 0
    assert not AuditEvent.objects.filter(event_type=EventType.EXTERNAL_REQUEST).exists()
    assert done.record()["counts"]["verificador"]["no_enviadas"] == {
        "sin_autorizacion": 1, REASON[kind]: 1}


@pytest.mark.parametrize("kind", KINDS, ids=[str(k) for k in KINDS])
def test_with_authorization_the_reserved_class_is_never_sent_even_if_the_list_names_it(
        kind, reserved_case, numbers, operator_user, procedure, fake_external):  # noqa: F811
    """REQ-240: aunque la lista autorizada nombre el punto y el documento, el punto que cita un documento
    de clase reservada, dudoso o sin clasificar no se envía y figura con su motivo; el que cita el documento
    común sale; ningún pedido ni registro lleva el centinela; no hay un bloqueo de la puerta por cada
    punto (la decisión previa lo deja afuera antes)."""
    offer, docs = reserved_case
    jobs = [verifier.Job(cells_for(numbers, docs, kind), offer, "prueba")]
    authorization = authorize_jobs(operator_user, procedure, jobs)

    (done,) = verifier.verify_many(jobs, authorization=authorization)

    assert [item.skipped for item in done.checked] == [None, REASON[kind]]
    assert len(fake_external.messages) == 1 and not fake_external.batches
    for payload in fake_external.messages:
        assert sentinel(kind) not in payload_text(payload)
    assert sentinel(kind) not in text_of_everything()
    assert done.blocked == 0 and not AuditEvent.objects.filter(detail__resultado="bloqueado").exists()
    assert done.record()["counts"]["verificador"]["no_enviadas"] == {REASON[kind]: 1}
    # La decisión previa y la puerta coinciden: si la decisión previa dejara pasar el punto, la puerta lo
    # bloquearía por clase (nunca sale).
    reading = reading_gate.decide(jobs[0].cells[1], authorization=authorization,
                                  needs_authorization=True)
    assert reading.reason == REASON[kind]


@pytest.mark.parametrize("kind", [k for k in KINDS if k is not None])
def test_the_guard_still_blocks_a_reserved_class_when_the_prior_decision_is_skipped(
        kind, reserved_case, numbers, operator_user, procedure, fake_external, monkeypatch):  # noqa: F811
    """REQ-240 (defensa en profundidad): sin la decisión previa, la puerta bloquea igual el pedido del
    documento de clase reservada (`clase_no_permitida`) y no queda el texto."""
    offer, docs = reserved_case
    jobs = [verifier.Job(cells_for(numbers, docs, kind), offer, "prueba")]
    authorization = authorize_jobs(operator_user, procedure, jobs)
    monkeypatch.setattr(reading_gate, "reason", lambda cell, **kwargs: None)

    (done,) = verifier.verify_many(jobs, authorization=authorization)

    assert len(fake_external.messages) == 1
    assert sentinel(kind) not in text_of_everything()
    assert done.blocked == 1
    assert guard.R_CLASS in done.checked[1].anomaly["motivos"]


def test_only_the_authorized_points_and_documents_go_out(
        reserved_case, numbers, operator_user, procedure, fake_external):  # noqa: F811
    """REQ-240, REQ-241: con una lista que autoriza un punto y no el otro, solo sale el autorizado; y un
    documento fuera de los `documentos` de su punto no sale con él (`documento_no_autorizado`)."""
    offer, docs = reserved_case
    cells = [real_cell(numbers["moneda"], docs["comun.pdf"], PRICES),
             real_cell(numbers["declaracion"], docs["comun.pdf"], DECLARATION),
             real_cell(numbers["registro"], docs["comun.pdf"], REGISTRY)]
    jobs = [verifier.Job(cells, offer, "prueba")]
    authorization = authorize(
        operator_user, procedure, [offer], points={offer.pk: [(numbers["moneda"], [docs["comun.pdf"].pk]),
                                                              (numbers["declaracion"], [])]})

    (done,) = verifier.verify_many(jobs, authorization=authorization)

    assert [p.custom_id for p in fake_external.messages] == [
        verifier.custom_id_of(offer, numbers["moneda"])]
    by_point = {item.cell.requirement.number: item for item in done.checked}
    assert guard.R_POINT in by_point[numbers["registro"].number].anomaly["motivos"]
    assert guard.R_DOCUMENT_NOT_AUTHORIZED in by_point[
        numbers["declaracion"].number].anomaly["motivos"]
    assert done.blocked == 2


# --- REQ-245: dentro de una evaluación completa la etapa no envía --------------------------------------


def test_a_full_evaluation_with_the_stage_on_sends_nothing_and_keeps_the_reasons(
        procedure, operator_user, model, fake_external, fake_ai, numbers):  # noqa: F811
    """REQ-245: con la etapa activa, una evaluación completa no arma ningún pedido ni lote: cada «Cumple»
    con cita queda `sin_autorizacion` (o el motivo de su clase si cita un documento reservado) y la
    evaluación no cambia."""
    offer = make_offer(procedure, operator_user, "Oferente", {"oferta.pdf": [DECLARATION, PRICES]})
    classify_documents(offer, "identidad")  # el documento que cita cada «Cumple» es de identidad

    fake_external.enable(verifier.STAGE)
    fake_external.respond(SI)
    model.evaluates(local_script)
    _, (run,) = run_all(operator_user, procedure)

    assert not fake_external.messages and not fake_external.batches
    assert not AuditEvent.objects.filter(event_type=EventType.EXTERNAL_REQUEST).exists()
    counts = run.counts["externo"]["verificador"]
    assert counts["pedidos"] == 0 and counts["enviadas"] == 0 and counts["volvio_a_local"] is True
    assert counts["no_enviadas"]["documento_identidad"] == 2 and "sin_autorizacion" not in counts[
        "no_enviadas"]
    assert all("verificador" not in r.facts for r in run.results.all())
    assert run.models_used["externo"]["etapas"]["verificador"] == "local"

    # Y sin clasificar el documento, la etapa deja `sin_autorizacion` donde sí podría salir.
    other = make_offer(procedure, operator_user, "Otro oferente", {"oferta.pdf": [DECLARATION, PRICES]})
    classify_documents(other, "otro")
    _, runs = run_all(operator_user, procedure, offers=[other])
    counts = runs[0].counts["externo"]["verificador"]
    assert counts["no_enviadas"]["sin_autorizacion"] == 2 and counts["enviadas"] == 0
    assert not fake_external.messages


# --- REQ-243: decisiones de la Comisión ------------------------------------------------------------------


def decide(user, result):
    return am.Decision.objects.create(
        result=result, action=am.Action.CONFIRMAR, user=user,
        event=audit.record(EventType.EVAL_DECISION, outcome=Outcome.OK,
                           channel=AuditChannel.SCREEN, user=user))


def test_a_point_with_a_commission_decision_is_not_sent_and_its_decision_stays_visible(
        offer, operator_user, evaluator_user, procedure, model, fake_external, numbers):  # noqa: F811
    """REQ-243: un punto con una decisión de la Comisión no se envía (`decidido_por_la_comision`), no
    tiene resultado nuevo y su decisión sigue vigente y visible, en el mismo resultado."""
    runs = evaluate_saved(operator_user, procedure, model, fake_external)
    moneda = numbers["moneda"]
    decided = runs[0].results.get(requirement=moneda)
    decision = decide(evaluator_user, decided)
    classify_documents(offer)
    authorization = authorize(operator_user, procedure, [offer])  # la lista trae también este punto

    (saved,) = verifier.second_reading(authorization, user=operator_user)

    assert verifier.custom_id_of(offer, moneda) not in {p.custom_id for p in fake_external.messages}
    skipped = {item.cell.requirement.number: item.skipped for item in saved.verification.checked}
    assert skipped[moneda.number] == "decidido_por_la_comision"
    assert moneda.number not in results_of(derived_of(saved))
    current = evaluate.current_result(offer, moneda)
    assert current.pk == decided.pk and review.current_decision(current).pk == decision.pk


def test_a_decision_that_appears_between_the_sending_and_the_saving_is_not_overwritten(
        offer, operator_user, evaluator_user, procedure, model, fake_external, numbers):  # noqa: F811
    """REQ-243 (T-481): una decisión de la Comisión o una evaluación nueva del punto que aparecen después de
    mandar y antes de guardar: ese punto no se aplica (`cambio_mientras_tanto`) y no se pisa nada; los demás
    se guardan. Las respuestas pagadas quedan en el libro."""
    runs = evaluate_saved(operator_user, procedure, model, fake_external)
    origin = runs[0]
    moneda, registro, declaracion = numbers["moneda"], numbers["registro"], numbers["declaracion"]
    classify_documents(offer)
    authorization = authorize(operator_user, procedure, [offer])
    jobs = verifier.authorized_jobs(authorization)
    dones = verifier.verify_many(jobs, authorization=authorization)
    assert len(external_requests()) == 3

    # Entre el envío y el guardado: una decisión sobre la moneda y una evaluación nueva del registro.
    decision = decide(evaluator_user, origin.results.get(requirement=moneda))
    newer = am.Run.objects.create(
        request=origin.request, offer=offer, matrix_version=origin.matrix_version,
        number=origin.number + 1, channel=origin.channel, documents=[], norms={}, models_used={},
        parameters={}, prompt_versions={})
    fresh = am.Result.objects.create(run=newer, offer=offer, requirement=registro, outcome="cumple")

    (saved,) = verifier.save_second_reading(authorization, jobs, dones, user=operator_user)

    reasons = {item.cell.requirement.number: reason for item, reason in saved.changed_meanwhile}
    assert reasons == {moneda.number: "decision_de_la_comision", registro.number: "evaluacion_nueva"}
    derived = derived_of(saved)
    assert set(results_of(derived)) == {declaracion.number}
    moved = {a["requirement"] for a in derived.anomalies if a.get("type") == verifier.CHANGED_MEANWHILE}
    assert moved == {moneda.number, registro.number}
    # Nada se pisó: la decisión sigue en su resultado y el resultado nuevo del registro sigue vigente.
    assert review.current_decision(origin.results.get(requirement=moneda)).pk == decision.pk
    assert evaluate.current_result(offer, moneda).run_id == origin.pk
    assert evaluate.current_result(offer, registro).pk == fresh.pk
    assert (saved.confirmed, saved.not_confirmed) == (1, 0)
    assert len(external_requests()) == 3  # lo pagado quedó en el libro


# --- Evaluación derivada parcial y pantallas -------------------------------------------------------------


def test_the_partial_derived_run_has_only_the_sent_points_and_the_screens_still_add_up(
        offer, operator_user, evaluator_user, procedure, model, fake_external, numbers):  # noqa: F811
    """REQ-243, REQ-244 (T-481): la evaluación derivada trae solo los puntos enviados y respondidos (no los
    de toda la oferta); el resultado vigente de los demás sigue siendo el de la evaluación de origen, con sus
    decisiones; `current_results` y la cuenta de las pantallas tienen los mismos puntos antes y después, el
    que no se corrobora pasa de «Cumple» a por decidir y el control de números no halla diferencias."""
    runs = evaluate_saved(operator_user, procedure, model, fake_external, {
        verifier.custom_id_of(offer, numbers["moneda"]): answer("no", "el precio unitario")})
    (origin,) = runs
    guarantee = origin.results.get(requirement=numbers["garantia"])
    decision = decide(evaluator_user, guarantee)
    before_current = {k: v.pk for k, v in evaluate.current_results([offer]).items()}
    with memo.scope():
        before = cuenta.of_procedure(evaluator_user, procedure)
        before_states = {p.requisito.pk: p.estado for p in before.puntos if p.oferta.pk == offer.pk}
    first = StringIO()
    call_command("controlar_numeros", str(procedure.pk), "--usuario", evaluator_user.username,
                 stdout=first)
    assert "0 diferencias" in first.getvalue()
    classify_documents(offer)
    authorization = authorize(operator_user, procedure, [offer])

    (saved,) = verifier.second_reading(authorization, user=evaluator_user)

    derived = derived_of(saved)
    assert derived.results.count() == len(saved.applied) == 3 < origin.results.count()
    assert (derived.parameters["parcial"], derived.counts["pairs"]) == (True, 3)
    assert derived.counts["by_outcome"] == {"cumple": 2, "no_determinado": 1}
    after_current = {k: v.pk for k, v in evaluate.current_results([offer]).items()}
    assert set(after_current) == set(before_current)
    changed = {k for k in after_current if after_current[k] != before_current[k]}
    assert changed == {(offer.pk, r.pk) for r in (numbers["declaracion"], numbers["registro"],
                                                  numbers["moneda"])}
    assert after_current[(offer.pk, numbers["garantia"].pk)] == before_current[
        (offer.pk, numbers["garantia"].pk)]
    assert review.current_decision(evaluate.current_result(offer, numbers["garantia"])).pk == decision.pk
    with memo.scope():
        after = cuenta.of_procedure(evaluator_user, procedure)
        after_states = {p.requisito.pk: p.estado for p in after.puntos if p.oferta.pk == offer.pk}
    assert set(after_states) == set(before_states)
    moved = {pk for pk in after_states if after_states[pk] != before_states[pk]}
    assert moved == {numbers["moneda"].pk}
    second = StringIO()
    call_command("controlar_numeros", str(procedure.pk), "--usuario", evaluator_user.username,
                 stdout=second)
    assert "0 diferencias" in second.getvalue()


# --- REQ-244: el guardado es todo o nada y el reintento no paga de nuevo -----------------------------------


def test_a_failing_save_leaves_nothing_and_the_retry_sends_no_new_request(
        procedure, operator_user, model, fake_external, fake_ai, numbers, monkeypatch):  # noqa: F811
    """REQ-244: si el guardado falla en la segunda oferta no queda ninguna evaluación derivada, ni resultado,
    ni pregunta, ni hecho de guardado (de ninguna oferta); las respuestas ya pagadas quedan en el libro y el
    reintento sobre la misma autorización lee del registro: 0 pedidos nuevos, y guarda."""
    offers = [make_offer(procedure, operator_user, f"Oferente {n}",
                         {"oferta.pdf": [DECLARATION, PRICES]}) for n in (1, 2)]
    runs = evaluate_saved(operator_user, procedure, model, fake_external, {
        verifier.custom_id_of(offers[0], numbers["moneda"]): answer("no", "el precio unitario"),
        verifier.custom_id_of(offers[1], numbers["moneda"]): answer("parcial", "el precio unitario")})
    for run in runs:
        classify_documents(run.offer)
    authorization = authorize(operator_user, procedure, offers)
    state = lambda: (am.Run.objects.count(), am.Result.objects.count(),  # noqa: E731
                     am.Question.objects.count(),
                     AuditEvent.objects.filter(event_type=EventType.EVAL_BUILD).count())
    before = state()

    calls = []
    original = verifier.am.Question.objects.create

    def breaks_on_the_second_offer(**fields):
        calls.append(fields["offer"].pk)
        if fields["offer"].pk == offers[1].pk:
            raise RuntimeError("falla simulada del guardado")
        return original(**fields)

    monkeypatch.setattr(verifier.am.Question.objects, "create", breaks_on_the_second_offer)
    with pytest.raises(RuntimeError, match="falla simulada"):
        verifier.second_reading(authorization, user=operator_user)
    monkeypatch.undo()

    assert calls and state() == before  # 0 corridas, 0 resultados, 0 preguntas, 0 hechos de guardado
    paid = len(external_requests())
    assert paid == 4 and len(fake_external.messages) == 4

    saved = verifier.second_reading(authorization, user=operator_user)

    assert len(fake_external.messages) == 4 and len(external_requests()) == paid  # 0 pedidos nuevos
    assert all(len(entry.runs) == 1 for entry in saved)
    assert state()[0] == before[0] + 2
    assert [entry.verification.record()["counts"]["verificador"]["del_registro"]
            for entry in saved] == [2, 2]
    assert [entry.confirmed for entry in saved] == [1, 1] and [entry.not_confirmed
                                                              for entry in saved] == [1, 1]
    # Lo ya guardado no se vuelve a pedir ni a guardar: una tercera vez no hace nada.
    assert all(entry.runs == [] for entry in verifier.second_reading(authorization,
                                                                     user=operator_user))
    assert len(fake_external.messages) == 4 and state()[0] == before[0] + 2


def test_the_same_authorization_does_not_save_a_second_derived_run(
        offer, operator_user, procedure, model, fake_external, numbers):  # noqa: F811
    """REQ-244: guardar dos veces con la misma autorización no agrega nada: lo ya guardado cambió el resultado
    vigente de cada punto (`cambio_mientras_tanto`); y si de todos modos hubiera algo para aplicar, la
    autorización que ya tiene su evaluación derivada lanza `AlreadySaved`."""
    evaluate_saved(operator_user, procedure, model, fake_external)
    classify_documents(offer)
    authorization = authorize(operator_user, procedure, [offer])
    jobs = verifier.authorized_jobs(authorization)
    dones = verifier.verify_many(jobs, authorization=authorization)
    verifier.save_second_reading(authorization, jobs, dones, user=operator_user)
    count = am.Run.objects.count()

    (again,) = verifier.save_second_reading(authorization, jobs, dones, user=operator_user)
    assert again.applied == [] and again.runs == [] and am.Run.objects.count() == count
    assert {reason for _, reason in again.changed_meanwhile} == {"evaluacion_nueva"}


def test_an_authorization_that_already_has_a_derived_run_cannot_save_another(
        offer, operator_user, procedure, model, fake_external, numbers):  # noqa: F811
    """REQ-244 (barrera de respaldo): si la autorización ya tiene una evaluación derivada y todavía hay algo
    para aplicar, el guardado lanza `AlreadySaved` y no agrega nada."""
    (origin,) = evaluate_saved(operator_user, procedure, model, fake_external)
    classify_documents(offer)
    authorization = authorize(operator_user, procedure, [offer])
    jobs = verifier.authorized_jobs(authorization)
    dones = verifier.verify_many(jobs, authorization=authorization)
    stray = am.Run.objects.create(
        request=origin.request, offer=offer, matrix_version=origin.matrix_version,
        number=origin.number + 1, channel=origin.channel, documents=[], norms={}, models_used={},
        parameters={"autorizacion": authorization.pk}, prompt_versions={})
    count = (am.Run.objects.count(), am.Result.objects.count())
    with pytest.raises(verifier.AlreadySaved):
        verifier.save_second_reading(authorization, jobs, dones, user=operator_user)
    assert (am.Run.objects.count(), am.Result.objects.count()) == count and stray.pk


def test_a_point_without_a_valid_answer_stays_and_a_retry_does_not_resend_it(
        offer, operator_user, procedure, model, fake_external, numbers):  # noqa: F811
    """REQ-244: un punto cuyo pedido falló queda sin cambios (con `verificador_sin_respuesta`) y los demás se
    guardan; el reintento con la misma autorización no vuelve a mandar ni a pagar lo respondido ni lo que ya
    salió sin respuesta (`autorizacion_usada`): se pide de nuevo con una autorización nueva."""
    moneda = verifier.custom_id_of(offer, numbers["moneda"])
    runs = evaluate_saved(operator_user, procedure, model, fake_external,
                          prepare=lambda: fake_external.fail(moneda))
    classify_documents(offer)
    authorization = authorize(operator_user, procedure, [offer])

    (first,) = verifier.second_reading(authorization, user=operator_user)

    assert [i.cell.requirement.number for i in first.without_answer] == [numbers["moneda"].number]
    assert len(first.applied) == 2 and len(fake_external.messages) == 3
    assert numbers["moneda"].number not in results_of(derived_of(first))
    assert evaluate.current_result(offer, numbers["moneda"]).run_id == runs[0].pk

    (again,) = verifier.second_reading(authorization, user=operator_user)

    # Los otros dos ya tienen su `facts.verificador`: la decisión previa no los vuelve a pedir; la moneda
    # ya salió con esa autorización: no se reenvía sola.
    assert len(fake_external.messages) == 3 and again.runs == []
    skipped = {i.cell.requirement.number: i.skipped for i in again.verification.checked}
    assert skipped[numbers["registro"].number] == "ya_tuvo_segunda_lectura"
    (item,) = again.without_answer
    assert item.anomaly["motivos"] == ["autorizacion_usada"]
    assert len(external_requests()) == 3

    # Una autorización nueva sí lo pide de nuevo, y solo ese punto.
    fake_external.respond(SI, moneda)
    fresh = authorize(operator_user, procedure, [offer])
    (third,) = verifier.second_reading(fresh, user=operator_user)
    assert [p.custom_id for p in fake_external.messages[3:]] == [moneda]
    assert [i.cell.requirement.number for i in third.applied] == [numbers["moneda"].number]


def test_an_authorization_of_another_stage_is_refused_before_anything_goes_out(
        offer, operator_user, procedure, model, fake_external, numbers):  # noqa: F811
    """REQ-241 (T-481): la lista de la relectura tiene la misma forma que la de esta etapa; una autorización
    de otra etapa no se lee como si fuera esta: se rechaza antes de armar o mandar nada."""
    evaluate_saved(operator_user, procedure, model, fake_external)
    classify_documents(offer)
    other = authorize(operator_user, procedure, [offer], stage="relectura")
    with pytest.raises(ValueError, match="no es de la etapa"):
        verifier.second_reading(other, user=operator_user)
    assert not fake_external.messages
    assert not AuditEvent.objects.filter(event_type=EventType.EXTERNAL_REQUEST).exists()


# --- El arnés retirado -----------------------------------------------------------------------------------


def test_the_harness_that_sent_without_authorization_is_gone():
    """REQ-245 (T-481, ADR-0108): `medir_evaluacion` ya no acepta `--verificador-sobre` ni `--medicion`, y
    no queda la pasada que mandaba sin autorización (`verify_saved`, `verify_saved_many`,
    `measure_verifier`)."""
    from evaluon.assessment import evaluation

    with pytest.raises(CommandError):
        call_command("medir_evaluacion", "--usuario", "nadie", "--caso-chico",
                     "--verificador-sobre", "carpeta", stdout=StringIO())
    for name in ("verify_saved", "verify_saved_many"):
        assert not hasattr(verifier, name)
    assert not hasattr(evaluation, "measure_verifier") and not hasattr(evaluation, "source_runs")
