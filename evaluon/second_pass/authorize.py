"""Preparar la segunda lectura y autorizar el envío (REQ-215, REQ-216, REQ-217, REQ-220; plan 030;
ADR-0100; T-427).

Toda la lógica de la pantalla «Segunda lectura» está acá: la pantalla traduce y llama.

- `prepare(user, procedure)`: «Ver qué saldría». Solo un evaluador. Encola el pedido
  `classify_documents` (lo atiende `worker`, con el motor local) para las ofertas con puntos
  consultables, y no manda nada afuera. Si ya hay uno en espera o en curso, devuelve ese.
- `authorize(user, procedure, list_sha256, removed)`: «Autorizar el envío». Solo un evaluador
  (`require_commission_role`: un operador, un rol de lectura o un usuario sin rol dejan el hecho
  `rejected` y no se guarda ni se encola nada). Con la función apagada, rechaza. Vuelve a armar la
  lista (`plan.build`), rechaza si su huella no es la que vio el evaluador o si el estimado más lo ya
  gastado pasa el tope del procedimiento (`EXTERNAL_CASE_CAP_USD`, 5 USD), guarda la autorización
  —una copia de la lista, con lo que el evaluador quitó— con su hecho `second_pass_auth` y encola el
  pedido `second_pass` (`target_id` es la autorización). Una autorización por pedido.

Cada rechazo por otra causa que el rol deja un hecho `second_pass_auth` con resultado `rejected`,
el motivo y las cuentas, sin texto de los documentos. Quitar archivos o preparar la lista nunca crea
un hecho `external_request`: solo el servicio, con una autorización, manda algo afuera.
"""

from django.conf import settings
from django.db import transaction

from evaluon.accounts.models import CommissionRole
from evaluon.accounts.permissions import require_commission_role
from evaluon.ai.external import client
from evaluon.audit import services as audit
from evaluon.audit.models import Channel, EventType, Outcome
from evaluon.second_pass import eligibility, plan as plan_module
from evaluon.second_pass.models import Authorization, Mode
from evaluon.tenders import jobs
from evaluon.tenders.models import Job, JobKind, JobStatus, Procedure

# Los motivos de un rechazo (claves cerradas; la pantalla las traduce).
FUNCION_APAGADA = "funcion_apagada"
SIN_PUNTOS = "sin_puntos"
SIN_ARCHIVOS = "sin_archivos"
LISTA_CAMBIADA = "lista_cambiada"
TOPE_SUPERADO = "tope_superado"
SIN_PRECIO = "sin_precio"
PEDIDO_EN_CURSO = "pedido_en_curso"
REFUSALS = (FUNCION_APAGADA, SIN_PUNTOS, SIN_ARCHIVOS, LISTA_CAMBIADA, TOPE_SUPERADO, SIN_PRECIO,
            PEDIDO_EN_CURSO)

OPERATION_PREPARE = "evaluon.second_pass.authorize.prepare"
OPERATION_AUTHORIZE = "evaluon.second_pass.authorize.authorize"
UNFINISHED = (JobStatus.QUEUED, JobStatus.RUNNING)


class AuthorizationRefused(Exception):
    """Un rechazo que no es de rol. `reason` es una de `REFUSALS`; `listing` es la lista que se armó
    (para que la pantalla muestre lo que cambió o el aviso de tope)."""

    def __init__(self, reason, listing=None):
        super().__init__(reason)
        self.reason = reason
        self.listing = listing


def enabled():
    """La función está encendida: el interruptor general y la etapa `relectura` en `externo`. (La clave
    no se mira acá: `app` no la tiene; la tiene solo el servicio.)"""
    return bool(settings.EXTERNAL_ENABLED
                and settings.EXTERNAL_STAGES.get(plan_module.STAGE) == "externo")


def can_authorize(user):
    """Si el usuario puede preparar y autorizar (solo el evaluador de la Comisión)."""
    return eligibility.can_authorize(user)


def _detail(procedure, **extra):
    return {"procedure": procedure.pk, **extra}


class _Stop(Exception):
    """Un rechazo decidido dentro de la transacción: el hecho se registra afuera, para que la vuelta
    atrás no se lo lleve."""

    def __init__(self, reason, listing=None, **extra):
        super().__init__(reason)
        self.reason, self.listing, self.extra = reason, listing, extra


def _refuse(user, procedure, reason, channel, listing=None, **extra):
    detail = _detail(procedure, motivo=reason, **extra)
    if listing is not None:
        detail.update(_counts(listing))
    audit.record(EventType.SECOND_PASS_AUTH, outcome=Outcome.REJECTED, channel=channel, user=user,
                 detail=detail)
    raise AuthorizationRefused(reason, listing)


def _counts(listing):
    return {"puntos": listing.points, "archivos": listing.files, "ofertas": len(listing.offers),
            "list_sha256": listing.list_sha256,
            "estimado_usd": None if listing.estimate_usd is None else str(listing.estimate_usd),
            "gastado_usd": str(listing.spent_usd), "tope_usd": str(listing.cap_usd)}


# --- Preparar ------------------------------------------------------------------------------------


def prepare(user, procedure, *, channel=Channel.SCREEN):
    """«Ver qué saldría»: pide la clasificación local de los archivos de las ofertas con puntos
    consultables. Devuelve el pedido `classify_documents` (el que ya estaba, si hay uno sin
    terminar)."""
    require_commission_role(user, CommissionRole.EVALUATOR, operation=OPERATION_PREPARE,
                            channel=channel)
    if not enabled():
        _refuse(user, procedure, FUNCION_APAGADA, channel)
    if not eligibility.offers_with_points(user, procedure, channel=channel):
        _refuse(user, procedure, SIN_PUNTOS, channel)
    with transaction.atomic():
        Procedure.objects.select_for_update().get(pk=procedure.pk)
        pending = (Job.objects.filter(kind=JobKind.CLASSIFY_DOCUMENTS, procedure=procedure,
                                      status__in=UNFINISHED).order_by("requested_at", "id").first())
        if pending is not None:
            return pending
        return jobs.enqueue(JobKind.CLASSIFY_DOCUMENTS, procedure=procedure, requested_by=user,
                            target_id=procedure.pk)


# --- Autorizar -----------------------------------------------------------------------------------


def authorize(user, procedure, list_sha256, removed=(), *, channel=Channel.SCREEN):
    """«Autorizar el envío» (ver el módulo). Devuelve la `Authorization` guardada; el pedido
    `second_pass` queda en espera con su número como `target_id`."""
    require_commission_role(user, CommissionRole.EVALUATOR, operation=OPERATION_AUTHORIZE,
                            channel=channel)
    if not enabled():
        _refuse(user, procedure, FUNCION_APAGADA, channel)
    try:
        return _save(user, procedure, list_sha256, removed, channel)
    except _Stop as stop:
        _refuse(user, procedure, stop.reason, channel, stop.listing, **stop.extra)


def _save(user, procedure, list_sha256, removed, channel):
    with transaction.atomic():
        # Una autorización a la vez por procedimiento: dos clics juntos no guardan dos listas.
        Procedure.objects.select_for_update().get(pk=procedure.pk)
        if Job.objects.filter(kind=JobKind.SECOND_PASS, procedure=procedure,
                              status__in=UNFINISHED).exists():
            raise _Stop(PEDIDO_EN_CURSO)
        listing = plan_module.build(user, procedure, removed, channel=channel)
        if listing.list_sha256 != list_sha256:
            raise _Stop(LISTA_CAMBIADA, listing, visto=str(list_sha256))
        if not listing.entries:
            raise _Stop(SIN_PUNTOS, listing)
        if listing.files == 0:
            raise _Stop(SIN_ARCHIVOS, listing)
        if not listing.priced:
            raise _Stop(SIN_PRECIO, listing)
        if listing.exceeds_cap:
            raise _Stop(TOPE_SUPERADO, listing)
        event = audit.record(
            EventType.SECOND_PASS_AUTH, outcome=Outcome.OK, channel=channel, user=user,
            detail=_detail(procedure, quitados=listing.removed, ignorados=listing.ignored,
                           modelo=listing.model, modo=plan_module.MODE, **_counts(listing)))
        authorization = Authorization.objects.create(
            procedure=procedure, user=user, provider=client.PROVIDER, host=client.HOST,
            model=listing.model, mode=Mode.DIRECTO,
            parameters={"effort": settings.EXTERNAL_EFFORT[plan_module.STAGE],
                        "thinking": settings.EXTERNAL_THINKING[plan_module.STAGE],
                        "max_tokens": plan_module.MAX_TOKENS},
            estimate_usd=listing.estimate_usd, case_cap_usd=listing.cap_usd,
            spent_before_usd=plan_module.round_up(listing.spent_usd),
            list_sha256=listing.list_sha256, plan=listing.plan, event=event)
        jobs.enqueue(JobKind.SECOND_PASS, procedure=procedure, requested_by=user,
                     target_id=authorization.pk)
    return authorization
