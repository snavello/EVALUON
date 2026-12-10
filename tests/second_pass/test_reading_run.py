"""El pedido de cola de la segunda lectura de los «Cumple» (`reading_run`; T-483; REQ-242, REQ-243,
REQ-244; ADR-0107, ADR-0108; plan 033, «Dónde corre y cómo se pide» y «Transaccionalidad, reintento y
topes»). Datos inventados (P4) del caso de `test_reading_plan.py`, con un TEXTO CENTINELA por documento;
el doble `fake_external` registra todo lo que saldría: ninguna llamada real.

El caso: la oferta A trae dos puntos que salen (r0 y r1), la B uno (r6); los demás «Cumple» citan documentos
de clase reservada, dudosos, sin clasificar, de compliance o del informe técnico, o ya tienen una decisión de
la Comisión.
"""

import copy
import json

import pytest
from django.conf import settings

from evaluon.accounts.permissions import RoleRejected
from evaluon.ai.external import client as external_client
from evaluon.ai.external import guard
from evaluon.assessment import models as am
from evaluon.assessment import verifier
from evaluon.assessment.services import evaluate, review
from evaluon.audit import services as audit
from evaluon.audit.models import AuditEvent, Channel, EventType, Outcome
from evaluon.second_pass import models as sp
from evaluon.second_pass import reading_authorize, reading_plan, reading_run
from evaluon.second_pass.reading_authorize import AuthorizationRefused
from evaluon.tenders import jobs
from evaluon.tenders import models as tm
from tests.offers.conftest import (  # noqa: F401 - fixtures de la 008 y la 003
    evaluator_user,
    expected,
    matrix,
    operator_user,
    procedure,
)
from tests.second_pass.test_reading_plan import (  # noqa: F401 - el caso y sus datos
    RESERVED,
    SENTINEL,
    case,
)

pytestmark = pytest.mark.django_db


def answer(sostiene, missing=""):
    return json.dumps({"razonamiento": "Lo que dice la cita.", "sostiene": sostiene,
                       "falta": missing})


SI = answer("si")
NO = answer("no", "el precio unitario de cada renglón")


@pytest.fixture(autouse=True)
def on(case):  # noqa: F811
    """La función encendida y el doble del servicio contestando «sí»; nada sale de verdad."""
    case.fake.enable("verificador")
    case.fake.respond(SI)


# --- Ayudas ---------------------------------------------------------------------------------------------------


def authorize_it(case, user=None):  # noqa: F811
    wanted = reading_plan.build(case.procedure).list_sha256
    return reading_run.authorize_and_enqueue(user or case.user, case.procedure, wanted)


def serve():
    """El servicio con salida atiende el pedido siguiente de su cola."""
    job = jobs.run_next(kinds=tm.SECOND_PASS_JOB_KINDS)
    job.refresh_from_db()
    return job


def requests():
    return list(AuditEvent.objects.filter(event_type=EventType.EXTERNAL_REQUEST)
                .exclude(detail__resultado="en_vuelo").order_by("pk"))


def props(outcome=None, **detail):
    queryset = AuditEvent.objects.filter(event_type=EventType.SECOND_PASS_PROP,
                                         detail__etapa="verificador")
    if outcome is not None:
        queryset = queryset.filter(outcome=outcome)
    for key, value in detail.items():
        queryset = queryset.filter(**{f"detail__{key}": value})
    return list(queryset.order_by("pk"))


def derived(authorization):
    return am.Run.objects.filter(parameters__autorizacion=authorization.pk)


def custom(offer, requirement):
    return verifier.custom_id_of(offer, requirement)


def clone(authorization, **changes):
    """Otra autorización con los mismos datos (la tabla es de solo inserción: no se puede editar)."""
    fields = {name: getattr(authorization, name) for name in (
        "procedure", "user", "provider", "host", "model", "mode", "stage", "parameters",
        "estimate_usd", "case_cap_usd", "spent_before_usd", "list_sha256", "plan")}
    fields.update(changes)
    fields["event"] = audit.record(EventType.SECOND_PASS_AUTH, outcome=Outcome.OK,
                                   channel=Channel.SCREEN, user=authorization.user)
    return sp.Authorization.objects.create(**fields)


def state_of_the_base():
    return (am.Run.objects.count(), am.Result.objects.count(), am.Question.objects.count(),
            AuditEvent.objects.filter(event_type=EventType.EVAL_BUILD).count(),
            len(props(Outcome.OK, fase="guardado")))


def payload_text(payload):
    return payload.system + "\n" + "\n".join(text for _, text in payload.messages)


# --- Autorizar deja un pedido en la cola, atado a la autorización ----------------------------------------------


def test_authorizing_leaves_a_queued_job_tied_to_the_authorization_and_sends_nothing(case):  # noqa: F811
    """REQ-242: al autorizar queda en la cola un pedido `second_reading` con el número de la autorización y del
    procedimiento; no se lanza una evaluación, no sale nada y el `worker` no lo toma (solo el servicio con
    salida)."""
    runs = am.Run.objects.count()

    authorization, job = authorize_it(case)

    assert (job.kind, job.status, job.target_id, job.procedure_id) == (
        tm.JobKind.SECOND_READING, tm.JobStatus.QUEUED, authorization.pk, case.procedure.pk)
    assert job.requested_by_id == case.user.pk
    assert authorization.stage == "verificador"
    assert reading_run.status_of(authorization).status == reading_run.EN_COLA
    assert am.Run.objects.count() == runs and not case.fake.messages and not requests()
    assert tm.JobKind.SECOND_READING in tm.SECOND_PASS_JOB_KINDS
    from evaluon.tenders.management.commands import procesar_pedidos
    assert tm.JobKind.SECOND_READING in procesar_pedidos.NOT_MINE
    assert reading_run.enqueue(authorization, case.user).pk == job.pk  # no duplica


def test_only_an_evaluator_authorizes_and_a_refusal_enqueues_nothing(case):  # noqa: F811
    """REQ-241, REQ-242: un operador no autoriza (`RoleRejected`) y la lista cambiada se rechaza con su hecho
    y sin pedido en la cola."""
    wanted = reading_plan.build(case.procedure).list_sha256
    before = tm.Job.objects.filter(kind=tm.JobKind.SECOND_READING).count()

    with pytest.raises(RoleRejected):
        reading_run.authorize_and_enqueue(case.operator, case.procedure, wanted)
    with pytest.raises(AuthorizationRefused) as refused:
        reading_run.authorize_and_enqueue(case.user, case.procedure, "0" * 64)

    assert refused.value.reason == "lista_cambiada"
    assert tm.Job.objects.filter(kind=tm.JobKind.SECOND_READING).count() == before
    assert sp.Authorization.objects.count() == 0
    assert AuditEvent.objects.filter(event_type=EventType.SECOND_PASS_AUTH,
                                     outcome=Outcome.REJECTED).count() == 1  # el rechazo queda
    assert AuditEvent.objects.filter(event_type=EventType.REJECTED).count() >= 1


# --- Camino feliz --------------------------------------------------------------------------------------------


def test_the_service_sends_point_by_point_and_saves_everything_with_its_audit_fact(case):  # noqa: F811
    """REQ-242, REQ-243, REQ-244: el servicio toma el pedido, manda un pedido por punto (3), guarda una evaluación
    derivada parcial por oferta (2) con solo los puntos enviados y deja el hecho `second_pass_prop`
    (`etapa = verificador`) con las cuentas, la autorización, quién y cuándo. El pedido queda terminado."""
    authorization, queued = authorize_it(case)
    base = am.Result.objects.count()

    job = serve()

    assert job.pk == queued.pk and job.status == tm.JobStatus.DONE, job.error
    assert len(case.fake.messages) == len(requests()) == 3 and not case.fake.batches
    runs = derived(authorization)
    assert sorted(run.offer_id for run in runs) == [case.a.pk, case.b.pk]
    assert am.Result.objects.count() == base + 3  # solo los puntos enviados
    assert all(r.outcome == "cumple" and "verificador" in r.facts
               for run in runs for r in run.results.all())
    (saved,) = props(fase="guardado")
    assert saved.outcome == Outcome.OK and saved.channel == Channel.COMMAND
    assert saved.user_id == case.user.pk and saved.occurred_at is not None
    assert saved.detail["autorizacion"] == authorization.pk and saved.detail["pedido"] == job.pk
    assert saved.detail["counts"] == {"respondidos": 3, "confirmados": 3, "no_confirmados": 0,
                                      "sin_respuesta": 0, "cambiados_mientras_tanto": 0,
                                      "costo_usd": saved.detail["counts"]["costo_usd"]}
    assert saved.detail["pedidos_nuevos"] == 3 and len(saved.detail["ofertas"]) == 2
    assert AuditEvent.objects.filter(event_type=EventType.EVAL_BUILD,
                                     detail__autorizacion=authorization.pk).count() == 2
    state = reading_run.status_of(authorization)
    assert state.status == reading_run.TERMINADA and state.counts["confirmados"] == 3
    assert not state.can_retry and job.progress["done"] == job.progress["total"] == 3


def test_a_point_that_is_not_confirmed_becomes_probably_complies_and_the_rest_keep_their_result(case):  # noqa: F811
    """REQ-243: el punto que no se confirma pasa a «no determinado» sin corroborar en una derivada parcial;
    el resto de los «Cumple» de la oferta (y su decisión) siguen vigentes."""
    case.fake.respond(NO, custom(case.a, case.r[0]))
    authorization, _ = authorize_it(case)

    assert serve().status == tm.JobStatus.DONE

    current = evaluate.current_results([case.a])
    assert current[(case.a.pk, case.r[0].pk)].outcome == "no_determinado"
    assert current[(case.a.pk, case.r[0].pk)].previous_id == case.ra[0].pk
    assert current[(case.a.pk, case.r[1].pk)].outcome == "cumple"
    assert current[(case.a.pk, case.r[4].pk)].pk == case.ra[4].pk  # no enviado: sin resultado nuevo
    counts = reading_run.status_of(authorization).counts
    assert (counts["confirmados"], counts["no_confirmados"]) == (2, 1)


# --- Función apagada ---------------------------------------------------------------------------------------------


@pytest.mark.parametrize("how", ["interruptor", "etapa", "clave"])
def test_with_the_function_off_the_job_sends_nothing_and_keeps_its_reason_and_can_be_retried(
        case, how, monkeypatch):  # noqa: F811
    """REQ-242: con el interruptor apagado, la etapa en `local` o sin la clave, el pedido no envía nada, queda
    fallido con el motivo `funcion_apagada` y su hecho; no se pierde nada: al encender se reintenta y termina."""
    authorization, queued = authorize_it(case)
    with monkeypatch.context() as off:   # no `undo()` de todo: el doble del servicio vive en el mismo
        if how == "interruptor":
            off.setattr(settings, "EXTERNAL_ENABLED", False)
        elif how == "etapa":
            off.setitem(settings.EXTERNAL_STAGES, "verificador", "local")
        else:
            off.delenv(external_client.KEY_ENV)

        job = serve()

        assert job.status == tm.JobStatus.FAILED and job.error == "ReadingFailed: funcion_apagada"
        assert not case.fake.messages and not requests()
        assert not derived(authorization).exists()
        (fact,) = props()
        assert (fact.outcome, fact.detail["motivo"], fact.detail["autorizacion"]) == (
            Outcome.REJECTED, "funcion_apagada", authorization.pk)
        state = reading_run.status_of(authorization)
        # `app` no tiene la clave (la tiene solo el servicio): sin ella solo el servicio sabe que falta.
        assert (state.status, state.reason, state.can_retry) == (
            reading_run.FALLIDA, "funcion_apagada", how == "clave")
        if how != "clave":
            with pytest.raises(reading_run.ReadingRefused) as refused:
                reading_run.retry(case.user, authorization)
            assert refused.value.reason == "funcion_apagada"
    assert reading_run.status_of(authorization).can_retry  # encendida otra vez

    retried = reading_run.retry(case.user, authorization)
    assert retried.pk != queued.pk
    done = serve()
    assert done.status == tm.JobStatus.DONE, done.error
    assert len(derived(authorization)) == 2 and len(requests()) == len(case.fake.messages) == 3


# --- Autorización de otra etapa, vencida o ya usada --------------------------------------------------------------


def test_an_authorization_of_another_stage_or_a_missing_one_is_refused_before_anything_goes_out(case):  # noqa: F811
    """REQ-241, REQ-242: una autorización de la relectura no se atiende con esta etapa (ni se encola), y un
    pedido que nombra una autorización inexistente falla con su motivo; no sale nada."""
    base, _ = authorize_it(case)
    other = clone(base, stage="relectura")
    with pytest.raises(reading_run.ReadingRefused) as refused:
        reading_run.enqueue(other, case.user)
    assert refused.value.reason == "autorizacion_invalida"
    stray = jobs.enqueue(tm.JobKind.SECOND_READING, procedure=case.procedure,
                         requested_by=case.user, target_id=other.pk)
    ghost = jobs.enqueue(tm.JobKind.SECOND_READING, procedure=case.procedure,
                         requested_by=case.user, target_id=999999)
    # El pedido del propio `base` espera primero: se atiende y se descarta del medio.
    tm.Job.objects.filter(target_id=base.pk).update(status=tm.JobStatus.DONE)

    first, second = serve(), serve()

    assert {first.pk, second.pk} == {stray.pk, ghost.pk}
    assert first.status == second.status == tm.JobStatus.FAILED
    assert first.error == second.error == "ReadingFailed: autorizacion_invalida"
    assert not case.fake.messages and not requests() and not derived(base).exists()
    assert {e.detail["motivo"] for e in props()} == {"autorizacion_invalida"}


def test_an_authorization_replaced_by_a_newer_one_is_not_served(case):  # noqa: F811
    """REQ-242: «vencida» es la que reemplazó otra más nueva de la etapa del mismo procedimiento: no se
    encola, no se reintenta y su pedido falla con `autorizacion_vencida`, sin enviar nada."""
    old, job = authorize_it(case)
    newer = clone(old)

    served = serve()

    assert served.pk == job.pk and served.error == "ReadingFailed: autorizacion_vencida"
    assert not case.fake.messages and not requests()
    with pytest.raises(reading_run.ReadingRefused) as refused:
        reading_run.enqueue(old, case.user)
    assert refused.value.reason == "autorizacion_vencida"
    with pytest.raises(reading_run.ReadingRefused):
        reading_run.retry(case.user, old)
    assert [e.detail["motivo"] for e in AuditEvent.objects.filter(
        event_type=EventType.SECOND_PASS_AUTH, outcome=Outcome.REJECTED)] == ["autorizacion_vencida"]
    assert not reading_run.status_of(old).can_retry and newer.pk > old.pk


def test_an_authorization_already_saved_is_not_sent_or_saved_again(case):  # noqa: F811
    """REQ-244: con el guardado hecho, ni se encola, ni se reintenta, y un pedido que llega igual falla con
    `ya_guardada` y no manda ni paga nada."""
    authorization, _ = authorize_it(case)
    assert serve().status == tm.JobStatus.DONE
    paid, runs = len(requests()), derived(authorization).count()

    with pytest.raises(reading_run.ReadingRefused) as refused:
        reading_run.enqueue(authorization, case.user)
    assert refused.value.reason == "ya_guardada"
    with pytest.raises(reading_run.ReadingRefused):
        reading_run.retry(case.user, authorization)
    stray = jobs.enqueue(tm.JobKind.SECOND_READING, procedure=case.procedure,
                         requested_by=case.user, target_id=authorization.pk)
    served = serve()

    assert served.pk == stray.pk and served.error == "ReadingFailed: ya_guardada"
    assert len(requests()) == paid and len(case.fake.messages) == paid
    assert derived(authorization).count() == runs and len(props(fase="guardado", motivo=None)) == 0 \
        or len(props(fase="guardado", outcome="ok")) == 1


# --- Caída entre el envío y el guardado ---------------------------------------------------------------------------


def test_a_failing_save_leaves_nothing_and_the_retry_sends_and_pays_nothing_new(case, monkeypatch):  # noqa: F811
    """REQ-244: si el guardado falla en la segunda oferta no queda ninguna corrida, resultado, pregunta ni
    hecho de guardado de ninguna oferta; lo pagado queda en el registro; el pedido queda fallido con
    `fallo_el_guardado` y se puede reintentar; el reintento lee del registro: 0 pedidos nuevos."""
    case.fake.respond(NO, custom(case.a, case.r[0]))
    case.fake.respond(NO, custom(case.b, case.r[6]))
    authorization, _ = authorize_it(case)
    before = state_of_the_base()
    calls = []
    original = verifier.am.Question.objects.create

    def breaks_on_the_second_offer(**fields):
        calls.append(fields["offer"].pk)
        if fields["offer"].pk == case.b.pk:
            raise RuntimeError("falla simulada del guardado: TEXTO-DE-UN-ERROR")
        return original(**fields)

    with monkeypatch.context() as patch:
        patch.setattr(verifier.am.Question.objects, "create", breaks_on_the_second_offer)
        job = serve()

    assert calls == [case.a.pk, case.b.pk]
    assert job.status == tm.JobStatus.FAILED and job.error == "ReadingFailed: fallo_el_guardado"
    assert state_of_the_base() == before  # 0 corridas, 0 resultados, 0 preguntas, 0 hechos de guardado
    assert len(requests()) == len(case.fake.messages) == 3
    (failed,) = props()
    assert (failed.outcome, failed.detail["fase"], failed.detail["motivo"]) == (
        Outcome.FAILED, "guardado", "fallo_el_guardado")
    assert failed.detail["error"] == "RuntimeError"
    assert "TEXTO-DE-UN-ERROR" not in json.dumps(failed.detail)  # solo el nombre de la clase
    state = reading_run.status_of(authorization)
    assert (state.status, state.reason, state.can_retry) == (reading_run.FALLIDA,
                                                             "fallo_el_guardado", True)

    with pytest.raises(AuthorizationRefused) as refused:  # otra autorización no paga de nuevo lo respondido
        authorize_it(case)
    assert refused.value.reason == "autorizacion_vigente" and sp.Authorization.objects.count() == 1
    reading_run.retry(case.user, authorization)
    retried = serve()

    assert retried.status == tm.JobStatus.DONE, retried.error
    assert len(case.fake.messages) == len(requests()) == 3  # 0 pedidos nuevos
    (saved,) = props(Outcome.OK, fase="guardado")
    assert saved.detail["pedidos_nuevos"] == 0
    assert len(derived(authorization)) == 2
    assert saved.detail["counts"]["confirmados"] == 1 and saved.detail["counts"]["no_confirmados"] == 2
    assert AuditEvent.objects.filter(event_type=EventType.SECOND_PASS_AUTH,
                                     detail__accion="reintento", outcome=Outcome.OK).count() == 1


def test_a_cut_during_the_sending_is_retried_without_paying_twice_and_the_unsure_point_is_not_resent(
        case, monkeypatch):  # noqa: F811
    """REQ-244: el proceso se corta a mitad del envío: el pedido queda `interrumpido` con su hecho; el reintento
    lee del registro lo ya respondido (no se vuelve a pagar), no reenvía el punto que pudo haber salido
    (`en_vuelo`) y manda solo el que nunca se intentó."""
    authorization, _ = authorize_it(case)
    real = external_client.send_message

    def cut(payload, **options):
        if payload.custom_id == custom(case.a, case.r[1]):
            raise SystemExit(0)
        return real(payload, **options)

    with monkeypatch.context() as patch:
        patch.setattr(external_client, "send_message", cut)
        with pytest.raises(SystemExit):
            serve()
    job = tm.Job.objects.get(target_id=authorization.pk)

    assert job.status == tm.JobStatus.FAILED and job.error == "interrumpido"
    assert [p.custom_id for p in case.fake.messages] == [custom(case.a, case.r[0])]
    assert not derived(authorization).exists() and not props(Outcome.OK, fase="guardado")
    (fact,) = props()
    assert (fact.detail["fase"], fact.detail["motivo"]) == ("envio", "interrumpido")
    state = reading_run.status_of(authorization)
    assert (state.status, state.reason, state.can_retry) == (reading_run.FALLIDA,
                                                             "interrumpido", True)

    reading_run.retry(case.user, authorization)
    retried = serve()

    assert retried.status == tm.JobStatus.DONE, retried.error
    # A r0 no se reenvió (se leyó del registro); A r1 pudo haber salido y no se reenvía; solo salió B r6.
    assert [p.custom_id for p in case.fake.messages] == [custom(case.a, case.r[0]),
                                                         custom(case.b, case.r[6])]
    (saved,) = props(Outcome.OK, fase="guardado")
    assert saved.detail["pedidos_nuevos"] == 1
    counts = reading_run.status_of(authorization).counts
    assert (counts["respondidos"], counts["sin_respuesta"]) == (2, 1)


def test_a_point_with_only_an_error_is_not_resent_by_the_same_authorization(case, monkeypatch):  # noqa: F811
    """REQ-244: un punto con solo `error` (o `vencido` o `en_vuelo`) cuenta como usado: si el guardado falla y se
    reintenta con la misma autorización, ese punto no se reenvía aunque el servicio ya conteste; se
    guarda sin respuesta (`sin_respuesta`) y se pide de nuevo con una autorización nueva."""
    authorization, _ = authorize_it(case)
    case.fake.fail(custom(case.a, case.r[1]))
    with monkeypatch.context() as patch:
        patch.setattr(verifier, "save_second_reading",
                      lambda *a, **k: (_ for _ in ()).throw(RuntimeError("corte")))
        assert serve().error == "ReadingFailed: fallo_el_guardado"
    assert len(case.fake.messages) == 3
    case.fake.respond(SI, custom(case.a, case.r[1]))  # ahora el servicio contesta

    reading_run.retry(case.user, authorization)
    retried = serve()

    assert retried.status == tm.JobStatus.DONE, retried.error
    assert len(case.fake.messages) == 3 and len(requests()) == 3
    counts = reading_run.status_of(authorization).counts
    assert (counts["respondidos"], counts["sin_respuesta"]) == (2, 1)


# --- Dos pedidos a la vez ---------------------------------------------------------------------------------------


def test_two_jobs_for_the_same_authorization_do_not_run_at_once(case):  # noqa: F811
    """REQ-242: encolar dos veces deja un solo pedido; reintentar con uno en cola se rechaza; y si dos están en
    curso a la vez, ninguno manda nada."""
    authorization, job = authorize_it(case)
    assert reading_run.enqueue(authorization, case.user).pk == job.pk
    with pytest.raises(reading_run.ReadingRefused) as refused:
        reading_run.retry(case.user, authorization)
    assert refused.value.reason == "pedido_abierto"
    assert tm.Job.objects.filter(kind=tm.JobKind.SECOND_READING).count() == 1
    other = jobs.enqueue(tm.JobKind.SECOND_READING, procedure=case.procedure,
                         requested_by=case.user, target_id=authorization.pk)
    tm.Job.objects.filter(pk=other.pk).update(status=tm.JobStatus.RUNNING)

    served = serve()

    assert served.pk == job.pk and served.error == "ReadingFailed: otro_en_curso"
    assert not case.fake.messages and not requests() and not derived(authorization).exists()


def test_a_second_authorization_for_the_same_procedure_is_refused_while_one_is_unsaved(case):  # noqa: F811
    """REQ-242, REQ-244: no hay dos autorizaciones vigentes (sin guardar) para el mismo procedimiento: el
    segundo intento se rechaza con su hecho, sin autorización ni pedido nuevos."""
    authorization, _ = authorize_it(case)

    with pytest.raises(AuthorizationRefused) as refused:
        authorize_it(case)

    assert refused.value.reason == "autorizacion_vigente"
    assert sp.Authorization.objects.count() == 1
    assert tm.Job.objects.filter(kind=tm.JobKind.SECOND_READING).count() == 1
    assert [e.detail["motivo"] for e in AuditEvent.objects.filter(
        event_type=EventType.SECOND_PASS_AUTH, outcome=Outcome.REJECTED)] == ["autorizacion_vigente"]
    assert reading_run.unsaved_authorization(case.procedure).pk == authorization.pk


# --- Punto sin respuesta -----------------------------------------------------------------------------------------


def test_a_point_without_an_answer_stays_and_a_new_authorization_asks_only_for_it(case):  # noqa: F811
    """REQ-244: un punto cuyo pedido falló queda sin cambios (el lote se guarda con los demás); la misma
    autorización no lo reenvía; una autorización nueva incluye solo ese punto y paga solo un pedido."""
    case.fake.fail(custom(case.a, case.r[0]))
    first, _ = authorize_it(case)

    job = serve()

    assert job.status == tm.JobStatus.DONE, job.error
    counts = reading_run.status_of(first).counts
    assert (counts["respondidos"], counts["sin_respuesta"], counts["confirmados"]) == (2, 1, 2)
    assert evaluate.current_result(case.a, case.r[0]).pk == case.ra[0].pk  # sin cambios
    assert evaluate.current_result(case.a, case.r[1]).previous_id == case.ra[1].pk
    paid = len(requests())
    with pytest.raises(reading_run.ReadingRefused):  # ya está guardada: se pide con una autorización nueva
        reading_run.retry(case.user, first)

    case.fake.respond(SI, custom(case.a, case.r[0]))
    second, _ = authorize_it(case)
    assert [p["requisito"] for e in second.plan["ofertas"] for p in e["puntos"]] == [case.r[0].pk]
    served = serve()

    assert served.status == tm.JobStatus.DONE, served.error
    assert len(requests()) == paid + 1
    assert evaluate.current_result(case.a, case.r[0]).previous_id == case.ra[0].pk
    assert reading_run.status_of(second).counts["confirmados"] == 1


# --- Cambio mientras tanto ---------------------------------------------------------------------------------------


def test_a_decision_or_a_new_evaluation_between_the_sending_and_the_saving_is_not_overwritten(
        case, monkeypatch):  # noqa: F811
    """REQ-243: una decisión de la Comisión o una evaluación nueva del punto que aparecen después de mandar y
    antes de guardar: ese punto no se aplica, queda contado como `cambiados_mientras_tanto` y no se pisa nada;
    lo pagado queda en el registro."""
    authorization, _ = authorize_it(case)
    real = verifier.verify_many

    def with_changes(*args, **options):
        done = real(*args, **options)
        event = audit.record(EventType.EVAL_DECISION, outcome=Outcome.OK, channel=Channel.SCREEN,
                             user=case.user)
        am.Decision.objects.create(result=case.ra[0], action=am.Action.CONFIRMAR, user=case.user,
                                   event=event)
        newer = am.Run.objects.create(
            request=case.run_a.request, offer=case.a, matrix_version=case.version, number=2,
            channel=am.Channel.SCREEN, documents=[], norms={}, models_used={}, parameters={},
            prompt_versions={})
        am.Result.objects.create(run=newer, offer=case.a, requirement=case.r[1], outcome="cumple")
        return done

    monkeypatch.setattr(verifier, "verify_many", with_changes)

    job = serve()

    assert job.status == tm.JobStatus.DONE, job.error
    counts = reading_run.status_of(authorization).counts
    assert (counts["respondidos"], counts["cambiados_mientras_tanto"], counts["confirmados"]) == (3, 2, 1)
    assert review.current_decision(case.ra[0]) is not None
    assert evaluate.current_result(case.a, case.r[0]).pk == case.ra[0].pk
    assert len(requests()) == 3 and derived(authorization).count() == 1  # solo la oferta B se aplicó


# --- Lo reservado nunca sale ---------------------------------------------------------------------------------------


def with_all_points(case, authorization):  # noqa: F811
    """La lista de la autorización de la oferta A con TODOS sus «Cumple» y los documentos que citan (la
    tabla es de solo inserción: una autorización nueva con la lista engrosada)."""
    plan = copy.deepcopy(authorization.plan)
    entry = next(e for e in plan["ofertas"] if e["oferta"] == case.a.pk)
    cited = {2: "hoja", 3: "identidad", 4: "tributario", 5: "previsional", 6: "sanciones",
             7: "dudoso", 8: "sinclase"}
    for number, (index, key) in enumerate(cited.items(), start=len(entry["salen"]) + 1):
        document = case.docs[key]
        entry["puntos"].append({"requisito": case.r[index].pk, "resultado": case.ra[index].pk,
                                "documentos": [document.pk]})
        entry["salen"].append({"documento": document.pk, "numero_en_pedido": number,
                               "titulo": document.title, "archivo": document.file_name,
                               "sha256_archivo": document.file_sha256, "clase": None})
    entry["puntos_no_enviados"] = []
    entry["no_salen"] = []
    return clone(authorization, plan=plan)


def test_a_reserved_class_sentinel_is_in_no_request_and_no_record_even_if_the_list_names_it(case):  # noqa: F811
    """REQ-240, REQ-245: aunque la lista autorizada nombre los puntos y los documentos de clase reservada, dudosos,
    sin clasificar, de compliance o del informe técnico, el servicio no los manda: ningún pedido enviado al
    doble ni hecho registrado lleva el centinela; el de `otro` sí sale."""
    base = reading_authorize.authorize(case.user, case.procedure,
                                       reading_plan.build(case.procedure).list_sha256)
    wide = with_all_points(case, base)
    reading_run.enqueue(wide, case.user)

    job = serve()

    assert job.status == tm.JobStatus.DONE, job.error
    sent = {p.custom_id for p in case.fake.messages}
    assert sent == {custom(case.a, case.r[0]), custom(case.a, case.r[1]), custom(case.b, case.r[6])}
    everything = "\n".join(payload_text(p) for p in case.fake.messages)
    records = json.dumps([e.detail for e in AuditEvent.objects.all()], ensure_ascii=False)
    for key in (*RESERVED, "sinclase", "hoja", "informe"):
        assert SENTINEL[key] not in everything, key
        assert SENTINEL[key] not in records, key
    assert SENTINEL["otro"] in everything and SENTINEL["b_otro"] in everything
    assert not AuditEvent.objects.filter(detail__resultado="bloqueado").exists()  # la decisión previa
    assert reading_run.status_of(wide).counts["respondidos"] == 3
    for index in range(2, 9):  # los demás puntos de la oferta A siguen como estaban
        assert evaluate.current_result(case.a, case.r[index]).pk == case.ra[index].pk


# --- Las dos guardas de T-480 que no tenían test ----------------------------------------------------------------


def duplicated(case, authorization, documents):  # noqa: F811
    """La lista de A con el punto r0 repetido, la segunda vez con `documents`."""
    plan = copy.deepcopy(authorization.plan)
    entry = next(e for e in plan["ofertas"] if e["oferta"] == case.a.pk)
    entry["puntos"].append({"requisito": case.r[0].pk, "resultado": case.ra[0].pk,
                            "documentos": [d.pk for d in documents]})
    return clone(authorization, plan=plan)


def blocked_points():
    return {e.detail["requisito"]: e.detail["motivos"] for e in AuditEvent.objects.filter(
        event_type=EventType.EXTERNAL_REQUEST, detail__resultado="bloqueado")}


def test_a_point_repeated_in_the_list_is_the_intersection_of_its_documents_not_the_union(case):  # noqa: F811
    """REQ-241 (guarda de T-480): si el punto figura dos veces con documentos distintos, vale la intersección:
    r0 cita `otro`; con las entradas `[otro]` y `[otro2]` la intersección está vacía y la puerta lo bloquea
    (con la unión saldría); con `[otro]` y `[otro, otro2]` la intersección es `[otro]` y sale."""
    base = reading_authorize.authorize(case.user, case.procedure,
                                       reading_plan.build(case.procedure).list_sha256)
    apart = duplicated(case, base, [case.docs["otro2"]])
    reading_run.enqueue(apart, case.user)

    assert serve().status == tm.JobStatus.DONE

    assert custom(case.a, case.r[0]) not in {p.custom_id for p in case.fake.messages}
    assert blocked_points() == {case.r[0].pk: [guard.R_DOCUMENT_NOT_AUTHORIZED]}
    assert SENTINEL["otro"] not in "".join(
        payload_text(p) for p in case.fake.messages if p.custom_id == custom(case.a, case.r[0]))
    assert evaluate.current_result(case.a, case.r[0]).pk == case.ra[0].pk  # sin cambios

    both = duplicated(case, base, [case.docs["otro"], case.docs["otro2"]])
    reading_run.enqueue(both, case.user)
    assert serve().status == tm.JobStatus.DONE
    assert custom(case.a, case.r[0]) in {p.custom_id for p in case.fake.messages}


def test_a_list_with_removed_documents_blocks_the_points_that_cite_them(case):  # noqa: F811
    """REQ-241 (guarda de T-480): en la lista de esta etapa `quitados` no vacío bloquea el pedido de todo punto
    que cita el documento quitado, aunque figure entre los que salen; los demás puntos salen."""
    base = reading_authorize.authorize(case.user, case.procedure,
                                       reading_plan.build(case.procedure).list_sha256)
    plan = copy.deepcopy(base.plan)
    entry = next(e for e in plan["ofertas"] if e["oferta"] == case.a.pk)
    entry["quitados"] = [case.docs["otro"].pk]  # r0 y r1 citan `otro`
    reading_run.enqueue(clone(base, plan=plan), case.user)

    assert serve().status == tm.JobStatus.DONE

    assert {p.custom_id for p in case.fake.messages} == {custom(case.b, case.r[6])}
    assert blocked_points() == {case.r[0].pk: [guard.R_DOCUMENT_NOT_AUTHORIZED],
                                case.r[1].pk: [guard.R_DOCUMENT_NOT_AUTHORIZED]}
    assert SENTINEL["otro"] not in "".join(payload_text(p) for p in case.fake.messages)
    counts = reading_run.status_of(sp.Authorization.objects.order_by("-pk").first()).counts
    assert (counts["respondidos"], counts["sin_respuesta"]) == (1, 2)


# --- Estados cerrados ------------------------------------------------------------------------------------------


def test_the_states_and_the_failure_reasons_are_closed_lists(case):  # noqa: F811
    """REQ-242: lo que lee la pantalla son listas cerradas: un pedido fallido por algo que no es nuestro es
    `error_inesperado`, y el motivo se lee de `job.error` sin tomar nada de un texto libre."""
    authorization, job = authorize_it(case)
    assert reading_run.status_of(authorization).status in reading_run.STATUSES
    for text, expected_reason in (("interrumpido", "interrumpido"),
                                  ("ReadingFailed: fallo_el_envio", "fallo_el_envio"),
                                  ("ReadingFailed: lo-que-sea", "error_inesperado"),
                                  ("RuntimeError: algo", "error_inesperado"), ("", "error_inesperado")):
        job.error = text
        assert reading_run.failure_reason(job) == expected_reason
    tm.Job.objects.filter(pk=job.pk).update(status=tm.JobStatus.RUNNING)
    assert reading_run.status_of(authorization).status == reading_run.EN_CURSO
    assert reading_run.SIN_PEDIDO in reading_run.STATUSES
    assert set(reading_run.REFUSALS) <= set(reading_run.FAILURES) | {reading_run.PEDIDO_ABIERTO}


def test_the_relectura_job_refuses_an_authorization_of_this_stage(case):  # noqa: F811
    """REQ-241 (T-483): el pedido `second_pass` de la relectura no lee como suya la lista de la segunda lectura
    de los «Cumple» (misma forma): falla sin mandar nada."""
    authorization, queued = authorize_it(case)
    tm.Job.objects.filter(pk=queued.pk).update(status=tm.JobStatus.DONE)
    stray = jobs.enqueue(tm.JobKind.SECOND_PASS, procedure=case.procedure, requested_by=case.user,
                         target_id=authorization.pk)
    from evaluon.second_pass import run

    with pytest.raises(ValueError, match="no es de la etapa de la relectura"):
        run.run_second_pass(stray)

    assert not case.fake.messages and not requests()


# --- Ajustes de la verificación (033-ajustes) -------------------------------------------------------------------


def test_a_second_run_of_the_same_job_writes_no_second_save_fact(case):  # noqa: F811
    """REQ-243: el guardado es idempotente: si otra corrida del mismo pedido llega al guardado cuando la
    autorización ya está guardada, no escribe un segundo hecho `ok` ni pisa el primero, y las cifras que lee la
    pantalla son las del primero."""
    authorization, _ = authorize_it(case)
    assert serve().status == tm.JobStatus.DONE
    first = props(Outcome.OK, fase="guardado")
    assert len(first) == 1
    counts = reading_run.status_of(authorization).counts
    runs = derived(authorization).count()
    late = jobs.enqueue(tm.JobKind.SECOND_READING, procedure=case.procedure, requested_by=case.user,
                        target_id=authorization.pk)
    original = reading_run._check
    try:
        reading_run._check = lambda job, auth: None   # la corrida que se pisó ya había pasado la comprobación
        with pytest.raises(reading_run.ReadingFailed) as failed:
            reading_run.run_second_reading(late)
    finally:
        reading_run._check = original
    assert failed.value.reason == reading_run.YA_GUARDADA
    assert len(props(Outcome.OK, fase="guardado")) == 1 and derived(authorization).count() == runs
    assert reading_run.status_of(authorization).counts == counts


def test_the_status_reads_the_figures_of_the_first_save_fact(case):  # noqa: F811
    """REQ-243: aunque hubiera un segundo hecho de guardado `ok`, el estado lee las cifras del primero."""
    authorization, job = authorize_it(case)
    serve()
    first = reading_run.status_of(authorization).counts
    job.refresh_from_db()
    reading_run._record(job, authorization, Outcome.OK, phase=reading_run.PHASE_SAVE,
                        counts={**first, "confirmados": 99})
    assert reading_run.status_of(authorization).counts == first


def test_retry_called_directly_by_a_user_without_the_evaluator_role_is_rejected_and_recorded(  # noqa: F811
        case):
    """REQ-244: `reading_run.retry` llamado por un operador lanza `RoleRejected`, deja su hecho `rejected` y
    no encola nada."""
    authorization, job = authorize_it(case)
    tm.Job.objects.filter(pk=job.pk).update(status=tm.JobStatus.FAILED,
                                            error="ReadingFailed: fallo_el_guardado")
    before = AuditEvent.objects.filter(event_type=EventType.REJECTED).count()
    with pytest.raises(RoleRejected):
        reading_run.retry(case.operator, authorization)
    assert AuditEvent.objects.filter(event_type=EventType.REJECTED).count() == before + 1
    assert tm.Job.objects.filter(kind=tm.JobKind.SECOND_READING).count() == 1


def test_two_retries_in_a_row_leave_one_job(case):  # noqa: F811
    """REQ-244: dos reintentos seguidos de la misma autorización dejan un solo pedido nuevo; el segundo se
    rechaza con `pedido_abierto`."""
    authorization, job = authorize_it(case)
    tm.Job.objects.filter(pk=job.pk).update(status=tm.JobStatus.FAILED,
                                            error="ReadingFailed: fallo_el_envio")
    reading_run.retry(case.user, authorization)
    with pytest.raises(reading_run.ReadingRefused) as refused:
        reading_run.retry(case.user, authorization)
    assert refused.value.reason == reading_run.PEDIDO_ABIERTO
    assert tm.Job.objects.filter(kind=tm.JobKind.SECOND_READING).count() == 2
    assert tm.Job.objects.filter(kind=tm.JobKind.SECOND_READING,
                                 status=tm.JobStatus.QUEUED).count() == 1
