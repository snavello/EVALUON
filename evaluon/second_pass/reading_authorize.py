"""Autorizar la segunda lectura de los «Cumple» (T-482; REQ-240, REQ-241, REQ-244; ADR-0107, ADR-0108;
plan 033, «Autorización y puerta»).

`authorize(user, procedure, list_sha256)`: «Autorizar el envío». Solo un evaluador
(`require_commission_role`: un operador, un usuario sin rol o sin ingresar dejan el hecho `rejected` y
no se guarda nada). Vuelve a armar la lista (`reading_plan.build`) y rechaza, con el hecho
`second_pass_auth` de resultado `rejected`, su motivo y sus cuentas (sin texto de documentos), si:

- la función está apagada (`funcion_apagada`: el interruptor general y la etapa `verificador` en
  `externo`);
- la huella no es la que el evaluador vio (`lista_cambiada`);
- no hay ningún punto que pueda salir (`sin_puntos`);
- ya hay una autorización de esta etapa para el procedimiento sin guardar (`autorizacion_vigente`: la que
  todavía no tiene su guardado, aunque sus puntos ya se hayan pagado; se reintenta, no se repaga);
- el estimado no tiene precio (`sin_precio`) o la configuración de precios o de topes no sirve
  (`configuracion`);
- el estimado más lo ya gastado pasa el tope del procedimiento o el del mes (`tope_superado`).

Al autorizar guarda quién, cuándo, modelo, servicio, modo `directo`, parámetros, estimado, tope, gasto
previo, huella y la copia de la lista (con `puntos_no_enviados`), con `stage = verificador`, y el hecho
`second_pass_auth` de resultado `ok` con `detalle.etapa = verificador` (ids y cuentas, sin texto).

**No encola ni envía nada.** Devuelve la `Authorization`; el pedido de cola `second_reading`
(`target_id` = su número) lo crea quien llama (la tarea del pedido de cola), idealmente dentro de la misma
transacción. Armar la lista o rechazar nunca crea un hecho `external_request`: solo el servicio con
salida, con una autorización, manda algo afuera.
"""

from django.conf import settings
from django.db import transaction

from evaluon.accounts.models import CommissionRole
from evaluon.accounts.permissions import require_commission_role
from evaluon.ai.external import client
from evaluon.audit import services as audit
from evaluon.audit.models import AuditEvent, Channel, EventType, Outcome
from evaluon.second_pass import eligibility, reading_plan
from evaluon.second_pass.models import Authorization, Mode, Stage
from evaluon.tenders.models import Procedure

# Los motivos de un rechazo (claves cerradas; la pantalla las traduce).
FUNCION_APAGADA = "funcion_apagada"
LISTA_CAMBIADA = "lista_cambiada"
SIN_PUNTOS = "sin_puntos"
AUTORIZACION_VIGENTE = "autorizacion_vigente"
SIN_PRECIO = "sin_precio"
CONFIGURACION = "configuracion"
TOPE_SUPERADO = "tope_superado"
REFUSALS = (FUNCION_APAGADA, LISTA_CAMBIADA, SIN_PUNTOS, AUTORIZACION_VIGENTE, SIN_PRECIO,
            CONFIGURACION, TOPE_SUPERADO)

OPERATION_AUTHORIZE = "evaluon.second_pass.reading_authorize.authorize"
PHASE_SAVE = "guardado"   # la fase del hecho `second_pass_prop` que cierra la segunda lectura


class AuthorizationRefused(Exception):
    """Un rechazo que no es de rol. `reason` es una de `REFUSALS`; `listing` es la lista que se armó
    (para que la pantalla muestre lo que cambió o el aviso de tope)."""

    def __init__(self, reason, listing=None):
        super().__init__(reason)
        self.reason = reason
        self.listing = listing


class _Stop(Exception):
    """Un rechazo decidido dentro de la transacción: el hecho se registra afuera, para que la vuelta
    atrás no se lo lleve."""

    def __init__(self, reason, listing=None, **extra):
        super().__init__(reason)
        self.reason, self.listing, self.extra = reason, listing, extra


def enabled():
    """La función está encendida: el interruptor general y la etapa `verificador` en `externo`. (La
    clave no se mira acá: `app` no la tiene; la tiene solo el servicio.)"""
    return bool(settings.EXTERNAL_ENABLED
                and settings.EXTERNAL_STAGES.get(reading_plan.STAGE) == "externo")


def can_authorize(user):
    """Si el usuario puede autorizar (solo el evaluador de la Comisión)."""
    return eligibility.can_authorize(user)


def _detail(procedure, **extra):
    return {"procedure": procedure.pk, "etapa": reading_plan.STAGE, **extra}


def _counts(listing):
    return {"puntos": listing.points, "archivos": listing.files, "ofertas": len(listing.offers),
            "no_enviados": listing.not_sent, "por_regla": listing.rule_count,
            "list_sha256": listing.list_sha256,
            "estimado_usd": None if listing.estimate_usd is None else str(listing.estimate_usd),
            "gastado_usd": str(listing.spent_usd),
            "tope_usd": None if listing.cap_usd is None else str(listing.cap_usd),
            "gastado_mes_usd": str(listing.month_spent_usd),
            "tope_mes_usd": None if listing.month_cap_usd is None else str(listing.month_cap_usd)}


def _refuse(user, procedure, reason, channel, listing=None, **extra):
    detail = _detail(procedure, motivo=reason, **extra)
    if listing is not None:
        detail.update(_counts(listing))
    audit.record(EventType.SECOND_PASS_AUTH, outcome=Outcome.REJECTED, channel=channel, user=user,
                 detail=detail)
    raise AuthorizationRefused(reason, listing)


def _id(value):
    return value if isinstance(value, int) and not isinstance(value, bool) else None


def saved_events(authorization):
    """Los hechos `second_pass_prop` de guardado de la autorización (el que cierra la segunda lectura).
    Viven acá y no en `reading_run` para que `_open_authorization` los lea sin un ciclo de importación;
    `reading_run` los reexporta."""
    return AuditEvent.objects.filter(
        event_type=EventType.SECOND_PASS_PROP, outcome=Outcome.OK,
        detail__etapa=reading_plan.STAGE, detail__fase=PHASE_SAVE,
        detail__autorizacion=authorization.pk)


def is_saved(authorization):
    """La autorización ya tiene su guardado: no se envía ni se guarda nada más con ella."""
    return saved_events(authorization).exists()


def _open_authorization(procedure):
    """Una autorización de esta etapa para el procedimiento que todavía no tiene su guardado, o `None`.
    «Abierta» es eso y nada más: aunque todos sus puntos ya se hayan pagado (un guardado que falló), otra
    autorización repagaría lo mismo; lo pagado se reintenta con la misma autorización (T-485)."""
    rows = Authorization.objects.filter(procedure=procedure, stage=Stage.VERIFICADOR)
    for row in rows.order_by("pk"):
        if not is_saved(row):
            return row
    return None


def authorize(user, procedure, list_sha256, *, channel=Channel.SCREEN):
    """«Autorizar el envío» (ver el módulo). Devuelve la `Authorization` guardada; no encola el
    pedido."""
    require_commission_role(user, CommissionRole.EVALUATOR, operation=OPERATION_AUTHORIZE,
                            channel=channel)
    if not enabled():
        _refuse(user, procedure, FUNCION_APAGADA, channel)
    try:
        return _save(user, procedure, list_sha256, channel)
    except _Stop as stop:
        _refuse(user, procedure, stop.reason, channel, stop.listing, **stop.extra)


def _save(user, procedure, list_sha256, channel):
    with transaction.atomic():
        # Una autorización a la vez por procedimiento: dos clics juntos no guardan dos listas.
        Procedure.objects.select_for_update().get(pk=procedure.pk)
        listing = reading_plan.build(procedure)
        if listing.list_sha256 != list_sha256:
            raise _Stop(LISTA_CAMBIADA, listing, visto=str(list_sha256))
        if listing.points == 0 or listing.files == 0:
            raise _Stop(SIN_PUNTOS, listing)
        if _open_authorization(procedure) is not None:
            raise _Stop(AUTORIZACION_VIGENTE, listing)
        if listing.misconfigured:
            raise _Stop(CONFIGURACION, listing)
        if not listing.priced:
            raise _Stop(SIN_PRECIO, listing)
        if listing.exceeds_cap:
            raise _Stop(TOPE_SUPERADO, listing,
                        tope="procedimiento" if listing.exceeds_case_cap else "mes")
        authorized = [{"oferta": entry["oferta"], "requisito": point["requisito"]}
                      for entry in listing.plan["ofertas"] for point in entry["puntos"]]
        documents = sorted({item["documento"] for entry in listing.plan["ofertas"]
                            for item in entry["salen"]})
        event = audit.record(
            EventType.SECOND_PASS_AUTH, outcome=Outcome.OK, channel=channel, user=user,
            detail=_detail(procedure, modelo=listing.model, modo=reading_plan.MODE,
                           puntos_autorizados=authorized, documentos=documents,
                           no_enviados_por_motivo=listing.by_reason,
                           por_regla_por_motivo=listing.by_rule, **_counts(listing)))
        return Authorization.objects.create(
            procedure=procedure, user=user, provider=client.PROVIDER, host=client.HOST,
            model=listing.model, mode=Mode.DIRECTO, stage=Stage.VERIFICADOR,
            parameters=reading_plan.parameters(), estimate_usd=listing.estimate_usd,
            case_cap_usd=listing.cap_usd,
            spent_before_usd=reading_plan.round_up(listing.spent_usd),
            list_sha256=listing.list_sha256, plan=listing.plan, event=event)

