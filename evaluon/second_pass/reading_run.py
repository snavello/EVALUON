"""El pedido de cola de la segunda lectura de los «Cumple»: encolar, enviar, guardar y reintentar (T-483;
REQ-242, REQ-243, REQ-244; ADR-0107, ADR-0108; plan 033, «Dónde corre y cómo se pide» y
«Transaccionalidad, reintento y topes»).

**El recorrido de un pedido.**

1. `authorize_and_enqueue(user, procedure, list_sha256)` (pantalla, solo el evaluador): comprueba que no
   haya otra autorización de la etapa para el procedimiento sin guardar (`autorizacion_vigente`), llama a
   `reading_authorize.authorize` y deja en la cola un pedido `second_reading` (`target_id` = el número de la
   autorización), todo en la misma transacción. No envía nada y no lanza una evaluación.
2. `segunda_pasada_worker` (el servicio con salida; `procesar_segunda_pasada`) toma el pedido y llama a
   `run_second_reading(job)`, que **no usa el motor local ni la placa**:
   - comprueba que la función esté encendida (interruptor, etapa `verificador` en `externo` y la clave), que
     la autorización sea de la etapa y del procedimiento del pedido, que no la haya reemplazado otra más
     nueva, que no tenga ya su guardado y que no haya otro pedido corriendo para ella;
   - **fase 1, envío:** `verifier.verify_many(..., authorization=...)`: por oferta, un pedido por punto, en
     modo directo, con la decisión previa y la puerta. Cada pedido deja su hecho `external_request` apenas
     se responde;
   - **fase 2, guardado:** `verifier.save_second_reading`, una sola transacción para todo el
     procedimiento, junto con el hecho `second_pass_prop` (`detalle.etapa = verificador`, `fase = guardado`,
     las cuentas sumadas, la autorización, quién y cuándo). Si algo falla se deshace todo: ni corridas, ni
     resultados, ni preguntas, ni ese hecho.
3. `retry(user, authorization)` (solo el evaluador) encola otro pedido sobre **la misma autorización**: lo ya
   respondido se lee del registro (0 pedidos nuevos, 0 gasto); un punto que solo tiene `en_vuelo`, `error` o
   `vencido` cuenta como usado y no se reenvía (lo dice la puerta, `autorizacion_usada`). Un punto sin
   respuesta válida se pide de nuevo con una autorización nueva (plan 033, decisión 2).

**Estados** (todos cerrados; los lee la pantalla con `status_of`): `sin_pedido` (autorizada y sin pedido
en la cola), `en_cola`, `en_curso`, `terminada` (con sus cuentas: respondidos, confirmados, no confirmados,
sin respuesta, cambiados mientras tanto y costo) y `fallida` con un motivo de `FAILURES`. Se puede reintentar
una autorización `fallida` o `sin_pedido` con la función encendida.

**P6.** Cada intento deja un hecho `second_pass_prop` con `etapa = verificador`, `fase`, el pedido, la
autorización y, si no terminó bien, el motivo cerrado. Nunca lleva texto de un documento, de la instrucción
ni el mensaje de un error (solo el nombre de su clase).
"""

import time
from dataclasses import dataclass
from decimal import Decimal

from django.core.exceptions import ImproperlyConfigured
from django.db import transaction

from evaluon.accounts.models import CommissionRole
from evaluon.accounts.permissions import RoleRejected, require_commission_role
from evaluon.ai.external import client
from evaluon.assessment import verifier
from evaluon.audit import services as audit
from evaluon.audit.models import AuditEvent, Channel, EventType, Outcome
from evaluon.second_pass import reading_authorize
from evaluon.second_pass.models import Authorization, Stage
from evaluon.tenders import jobs
from evaluon.tenders.models import Job, JobKind, JobStatus, Procedure

STAGE = verifier.STAGE
KIND = JobKind.SECOND_READING

# Los estados de una autorización para la pantalla (cerrados).
SIN_PEDIDO = "sin_pedido"
EN_COLA = "en_cola"
EN_CURSO = "en_curso"
TERMINADA = "terminada"
FALLIDA = "fallida"
STATUSES = (SIN_PEDIDO, EN_COLA, EN_CURSO, TERMINADA, FALLIDA)

# Los motivos de una falla o de un rechazo (cerrados).
FUNCION_APAGADA = "funcion_apagada"
AUTORIZACION_INVALIDA = "autorizacion_invalida"   # no existe, es de otro procedimiento o de otra etapa
AUTORIZACION_VENCIDA = "autorizacion_vencida"     # hay otra más nueva de la etapa para el procedimiento
YA_GUARDADA = "ya_guardada"
OTRO_EN_CURSO = "otro_en_curso"
PEDIDO_ABIERTO = "pedido_abierto"                 # solo al reintentar: ya hay un pedido en cola o en curso
LISTA_VACIA = "lista_vacia"
CONFIGURACION = "configuracion"
FALLO_EL_ENVIO = "fallo_el_envio"
FALLO_EL_GUARDADO = "fallo_el_guardado"
INTERRUMPIDO = jobs.INTERRUPTED
ERROR_INESPERADO = "error_inesperado"
FAILURES = (FUNCION_APAGADA, AUTORIZACION_INVALIDA, AUTORIZACION_VENCIDA, YA_GUARDADA, OTRO_EN_CURSO,
            LISTA_VACIA, CONFIGURACION, FALLO_EL_ENVIO, FALLO_EL_GUARDADO, INTERRUMPIDO,
            ERROR_INESPERADO)
REFUSALS = (FUNCION_APAGADA, AUTORIZACION_INVALIDA, AUTORIZACION_VENCIDA, YA_GUARDADA, PEDIDO_ABIERTO)

# Las fases de un intento (en el hecho de auditoría).
PHASE_CHECK, PHASE_SEND, PHASE_SAVE = "preparacion", "envio", "guardado"

OPERATION_RETRY = "evaluon.second_pass.reading_run.retry"
OPERATION_AUTHORIZE = "evaluon.second_pass.reading_run.authorize_and_enqueue"
FAILURE_PREFIX = "ReadingFailed: "


class ReadingFailed(Exception):
    """El pedido terminó mal por un motivo cerrado (`reason`, uno de `FAILURES`): `jobs.run` lo deja
    `failed` con `error = "ReadingFailed: <motivo>"`."""

    def __init__(self, reason):
        super().__init__(reason)
        self.reason = reason


class ReadingRefused(Exception):
    """Un reintento o un pedido que no se encola, con su motivo cerrado (`REFUSALS`)."""

    def __init__(self, reason):
        super().__init__(reason)
        self.reason = reason


class _Stop(Exception):
    def __init__(self, reason, outcome=Outcome.REJECTED, phase=PHASE_CHECK):
        super().__init__(reason)
        self.reason, self.outcome, self.phase = reason, outcome, phase


# --- Lo que se sabe de una autorización --------------------------------------------------------------------


def _row(authorization):
    if isinstance(authorization, Authorization):
        return authorization
    return Authorization.objects.get(pk=authorization)


def _jobs_of(authorization):
    return Job.objects.filter(kind=KIND, target_id=authorization.pk)


def saved_events(authorization):
    """Los hechos `second_pass_prop` de guardado de la autorización (el que cierra la segunda lectura)."""
    return AuditEvent.objects.filter(
        event_type=EventType.SECOND_PASS_PROP, outcome=Outcome.OK,
        detail__etapa=STAGE, detail__fase=PHASE_SAVE, detail__autorizacion=authorization.pk)


def is_saved(authorization):
    """La autorización ya tiene su guardado: no se envía ni se guarda nada más con ella."""
    return saved_events(authorization).exists()


def superseded(authorization):
    """Hay una autorización más nueva de la etapa para el mismo procedimiento: esta ya no se atiende."""
    return Authorization.objects.filter(
        procedure_id=authorization.procedure_id, stage=Stage.VERIFICADOR,
        pk__gt=authorization.pk).exists()


def unsaved_authorization(procedure):
    """Una autorización de la etapa para el procedimiento que todavía no tiene su guardado, o `None`. Mientras
    exista no se autoriza otra: lo ya respondido de esta no se paga de nuevo con una autorización nueva
    (se reintenta con ella)."""
    for authorization in (Authorization.objects.filter(procedure=procedure, stage=Stage.VERIFICADOR)
                          .order_by("pk")):
        if not is_saved(authorization):
            return authorization
    return None


def external_requests(authorization):
    """Cuántos pedidos externos (sin el hecho previo `en_vuelo`) tiene la autorización."""
    return (AuditEvent.objects.filter(event_type=EventType.EXTERNAL_REQUEST,
                                      detail__autorizacion=authorization.pk)
            .exclude(detail__resultado="en_vuelo").count())


@dataclass(frozen=True)
class State:
    """El estado de una autorización de la etapa para la pantalla (T-484)."""

    status: str                    # uno de `STATUSES`
    reason: str = ""               # `fallida`: uno de `FAILURES`
    counts: dict = None            # `terminada`: las cuentas sumadas (ver `total_counts`)
    can_retry: bool = False        # `fallida` o `sin_pedido`, con la función encendida y sin otra más nueva
    job: object = None             # el último pedido, si hay


def failure_reason(job):
    """El motivo cerrado con el que terminó un pedido `failed` (`error_inesperado` si no es de los nuestros)."""
    error = (job.error or "").strip()
    if error == INTERRUMPIDO:
        return INTERRUMPIDO
    if error.startswith(FAILURE_PREFIX) and error[len(FAILURE_PREFIX):] in FAILURES:
        return error[len(FAILURE_PREFIX):]
    return ERROR_INESPERADO


def status_of(authorization):
    """`State` de la autorización (objeto o número)."""
    authorization = _row(authorization)
    event = saved_events(authorization).order_by("-pk").first()
    if event is not None:
        return State(TERMINADA, counts=dict(event.detail.get("counts") or {}),
                     job=_jobs_of(authorization).order_by("-pk").first())
    job = _jobs_of(authorization).order_by("-pk").first()
    retry_ok = (reading_authorize.enabled() and authorization.stage == Stage.VERIFICADOR
                and not superseded(authorization))
    if job is None:
        return State(SIN_PEDIDO, can_retry=retry_ok)
    if job.status == JobStatus.QUEUED:
        return State(EN_COLA, job=job)
    if job.status == JobStatus.RUNNING:
        return State(EN_CURSO, job=job)
    reason = failure_reason(job) if job.status == JobStatus.FAILED else ERROR_INESPERADO
    return State(FALLIDA, reason=reason, can_retry=retry_ok, job=job)


# --- Encolar, autorizar y reintentar ------------------------------------------------------------------------


def _enqueue_locked(authorization, user):
    """`(pedido, creado)`: el pedido abierto de la autorización o uno nuevo. Con la autorización bloqueada,
    para que dos clics juntos no dejen dos pedidos."""
    Authorization.objects.select_for_update().get(pk=authorization.pk)
    opened = _jobs_of(authorization).filter(
        status__in=(JobStatus.QUEUED, JobStatus.RUNNING)).order_by("pk").first()
    if opened is not None:
        return opened, False
    return jobs.enqueue(KIND, procedure=authorization.procedure, requested_by=user,
                        target_id=authorization.pk), True


def enqueue(authorization, user):
    """Deja en la cola el pedido de la autorización (o devuelve el que ya está en cola o en curso). No envía
    nada. Lanza `ReadingRefused` si la autorización no es de la etapa, ya tiene su guardado o la reemplazó
    otra más nueva."""
    authorization = _row(authorization)
    with transaction.atomic():
        if authorization.stage != Stage.VERIFICADOR:
            raise ReadingRefused(AUTORIZACION_INVALIDA)
        if is_saved(authorization):
            raise ReadingRefused(YA_GUARDADA)
        if superseded(authorization):
            raise ReadingRefused(AUTORIZACION_VENCIDA)
        return _enqueue_locked(authorization, user)[0]


def _auth_detail(procedure, **extra):
    return {"procedure": procedure.pk, "etapa": STAGE, **extra}


def authorize_and_enqueue(user, procedure, list_sha256, *, channel=Channel.SCREEN):
    """«Autorizar el envío»: autoriza (`reading_authorize.authorize`) y deja el pedido en la cola, en la misma
    transacción. Devuelve `(autorización, pedido)`. Los rechazos son los de `authorize` (`AuthorizationRefused`,
    `RoleRejected`) y, además, `autorizacion_vigente` si el procedimiento tiene una autorización de la etapa
    sin guardar (un envío interrumpido se reintenta; no se paga de nuevo con una autorización nueva).
    Rechazar deja su hecho y no encola nada. No envía nada."""
    failure = None
    with transaction.atomic():
        Procedure.objects.select_for_update().get(pk=procedure.pk)
        try:
            require_commission_role(user, CommissionRole.EVALUATOR, operation=OPERATION_AUTHORIZE,
                                    channel=channel)
            if reading_authorize.enabled() and unsaved_authorization(procedure) is not None:
                audit.record(EventType.SECOND_PASS_AUTH, outcome=Outcome.REJECTED, channel=channel,
                             user=user, detail=_auth_detail(
                                 procedure, motivo=reading_authorize.AUTORIZACION_VIGENTE))
                raise reading_authorize.AuthorizationRefused(reading_authorize.AUTORIZACION_VIGENTE)
            authorization = reading_authorize.authorize(user, procedure, list_sha256, channel=channel)
            job = _enqueue_locked(authorization, user)[0]
        except (RoleRejected, reading_authorize.AuthorizationRefused) as error:
            failure = error   # el hecho del rechazo se guarda: se vuelve a lanzar fuera de la transacción
    if failure is not None:
        raise failure
    return authorization, job


def retry(user, authorization, *, channel=Channel.SCREEN):
    """«Reintentar»: otro pedido sobre la misma autorización. Solo el evaluador. Devuelve el pedido.
    Lanza `ReadingRefused` (motivo de `REFUSALS`) si la función está apagada, la autorización no es de la etapa,
    ya tiene su guardado, la reemplazó otra más nueva o ya hay un pedido en cola o en curso; cada rechazo
    deja su hecho `second_pass_auth` con `accion = reintento`. El reintento no paga de nuevo lo ya
    respondido."""
    require_commission_role(user, CommissionRole.EVALUATOR, operation=OPERATION_RETRY, channel=channel)
    authorization = _row(authorization)
    refusal = None
    with transaction.atomic():
        Authorization.objects.select_for_update().get(pk=authorization.pk)
        if authorization.stage != Stage.VERIFICADOR:
            refusal = AUTORIZACION_INVALIDA
        elif not reading_authorize.enabled():
            refusal = FUNCION_APAGADA
        elif is_saved(authorization):
            refusal = YA_GUARDADA
        elif superseded(authorization):
            refusal = AUTORIZACION_VENCIDA
        elif _jobs_of(authorization).filter(
                status__in=(JobStatus.QUEUED, JobStatus.RUNNING)).exists():
            refusal = PEDIDO_ABIERTO
        detail = _auth_detail(authorization.procedure, accion="reintento",
                              autorizacion=authorization.pk)
        if refusal is not None:
            audit.record(EventType.SECOND_PASS_AUTH, outcome=Outcome.REJECTED, channel=channel,
                         user=user, detail={**detail, "motivo": refusal})
        else:
            job = _enqueue_locked(authorization, user)[0]
            audit.record(EventType.SECOND_PASS_AUTH, outcome=Outcome.OK, channel=channel, user=user,
                         detail={**detail, "pedido": job.pk,
                                 "pedidos_externos_antes": external_requests(authorization)})
    if refusal is not None:
        raise ReadingRefused(refusal)
    return job


# --- El hecho de cada intento (P6) -------------------------------------------------------------------------


def _record(job, authorization, outcome, *, phase, **extra):
    """El hecho `second_pass_prop` de un intento. Sin texto de documentos, de la instrucción ni de un
    mensaje de error."""
    detail = {"procedure": job.procedure_id, "etapa": STAGE, "fase": phase, "pedido": job.pk,
              "autorizacion": authorization.pk if authorization is not None else job.target_id,
              **extra}
    return audit.record(EventType.SECOND_PASS_PROP, outcome=outcome, channel=Channel.COMMAND,
                        user=job.requested_by, detail=detail)


def total_counts(saved):
    """Las cuentas de `[Saved]` sumadas (`Saved.counts()` por oferta), con el costo en USD."""
    total = {"respondidos": 0, "confirmados": 0, "no_confirmados": 0, "sin_respuesta": 0,
             "cambiados_mientras_tanto": 0}
    cost = Decimal(0)
    for entry in saved:
        counts = entry.counts()
        for key in total:
            total[key] += counts[key]
        cost += Decimal(str(counts["costo_usd"]))
    return {**total, "costo_usd": float(cost)}


def record_interrupted(running):
    """Deja el hecho de los pedidos de esta etapa que quedaron en curso cuando el servicio se cayó
    (`running`: los `Job` antes de pasarlos a `failed` «interrumpido»)."""
    for job in running:
        if job.kind == KIND:
            authorization = Authorization.objects.filter(pk=job.target_id).first()
            _record(job, authorization, Outcome.FAILED, phase=PHASE_SEND, motivo=INTERRUMPIDO)


# --- El pedido ---------------------------------------------------------------------------------------------


def _check(job, authorization):
    """Lo que tiene que cumplirse antes de enviar algo; si no, `_Stop` con el motivo."""
    if (authorization is None or job.procedure_id != authorization.procedure_id
            or authorization.stage != Stage.VERIFICADOR):
        raise _Stop(AUTORIZACION_INVALIDA)
    if not verifier.enabled():
        raise _Stop(FUNCION_APAGADA)
    try:
        client.require_enabled(STAGE)   # también la clave del servicio; no abre ningún socket
    except client.ExternalDisabled:
        raise _Stop(FUNCION_APAGADA) from None
    if superseded(authorization):
        raise _Stop(AUTORIZACION_VENCIDA)
    if is_saved(authorization):
        raise _Stop(YA_GUARDADA)
    if _jobs_of(authorization).filter(status=JobStatus.RUNNING).exclude(pk=job.pk).exists():
        raise _Stop(OTRO_EN_CURSO)


def run_second_reading(job, *, clock=time.monotonic):
    """Manejador del pedido `second_reading` (ver el módulo). No marca el estado del pedido: eso es de
    `jobs.run`. Devuelve el resumen; si no termina bien lanza `ReadingFailed` con el motivo cerrado, después
    de dejar su hecho de auditoría."""
    authorization = Authorization.objects.filter(pk=job.target_id).first()
    phase = PHASE_CHECK
    try:
        _check(job, authorization)
        phase = PHASE_SEND
        before = external_requests(authorization)
        work = verifier.authorized_jobs(authorization)
        if not work:
            raise _Stop(LISTA_VACIA, Outcome.REJECTED, phase)
        points = sum(len(item.cells) for item in work)
        jobs.report(job, "Mandando los puntos de la segunda lectura. La evaluación local no cambia.",
                    0, points)
        dones = verifier.verify_many(work, user=job.requested_by, channel=Channel.COMMAND,
                                     clock=clock, authorization=authorization)
        phase = PHASE_SAVE
        jobs.report(job, "Guardando la segunda lectura.", points, points)
        with transaction.atomic():
            saved = verifier.save_second_reading(authorization, work, dones, user=job.requested_by,
                                                 channel=Channel.COMMAND)
            counts = total_counts(saved)
            _record(job, authorization, Outcome.OK, phase=PHASE_SAVE, counts=counts,
                    ofertas=[{"oferta": entry.offer.pk, **entry.counts()} for entry in saved],
                    pedidos_nuevos=external_requests(authorization) - before)
    except _Stop as stop:
        _record(job, authorization, stop.outcome, phase=stop.phase, motivo=stop.reason)
        raise ReadingFailed(stop.reason) from None
    except verifier.AlreadySaved:
        _record(job, authorization, Outcome.REJECTED, phase=phase, motivo=YA_GUARDADA)
        raise ReadingFailed(YA_GUARDADA) from None
    except (KeyboardInterrupt, SystemExit):
        _record(job, authorization, Outcome.FAILED, phase=phase, motivo=INTERRUMPIDO)
        raise
    except Exception as error:
        reason = (CONFIGURACION if isinstance(error, ImproperlyConfigured)
                  else {PHASE_SEND: FALLO_EL_ENVIO, PHASE_SAVE: FALLO_EL_GUARDADO}.get(
                      phase, ERROR_INESPERADO))
        _record(job, authorization, Outcome.FAILED, phase=phase, motivo=reason,
                error=type(error).__name__)
        raise ReadingFailed(reason) from error
    return {"autorizacion": authorization.pk, "ofertas": len(saved), "cuentas": counts,
            "pedidos_nuevos": external_requests(authorization) - before}
