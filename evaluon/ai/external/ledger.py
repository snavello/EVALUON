"""Libro de los pedidos externos: registro, tope de gasto y reuso por huella (T-290; REQ-122;
ADR-0068; plan 016, "Modelo de datos", "Registro de auditoría" y "Costo y tope").

Cada pedido a la API externa deja **un hecho `external_request`** en `audit_event` (de solo
inserción, P6), con los campos del plan: proveedor, modelo pedido y devuelto, etapa, instrucción y
definiciones (nombre, versión y huella), modo, lote y pedido, parámetros, procedimiento, oferta,
requisito, corrida, el texto enviado tal como salió, la huella del pedido, la respuesta completa,
el uso de tokens, el costo en USD con la tabla de precios versionada, la duración, el resultado
(`ok`, `error`, `vencido`, `bloqueado` o `reutilizado`), el error y lo que comprobó la puerta
(`filtro`). Un pedido bloqueado (por la puerta o por el tope) queda sin texto.

Además, **un hecho por lote** con resultado `en_vuelo` apenas el proveedor lo crea (`on_created`;
O-290-6): identificador del lote, `custom_ids` y el estimado del lote como `costo_usd`, sin texto.
Si el proceso muere esperando, el lote queda en el registro y el tope lo cuenta con su estimado;
cuando se registra algún pedido con ese `lote_id`, el `en_vuelo` deja de contar (`counted`) y las
sumas son del costo real. No son pedidos: `gasto_externo` los informa aparte.

La única forma de mandar es `send(admitidos)`, con lo que devolvió `guard.build` (nunca un
`ExternalPayload` suelto). Antes de cada lote, en este orden:

1. **Reuso por huella.** Un pedido con la misma huella, modelo, parámetros y versión de la
   instrucción que uno ya respondido (`ok`) en la misma medición (`measurement`) no sale: se
   contesta con la respuesta guardada y queda `reutilizado`, con costo 0. Sin medición no hay
   reuso.
2. **Freno de la etapa.** Si lo gastado por la etapa (`matriz` o `verificador`) en el
   procedimiento y la medición (o, sin medición, en la corrida) ya llegó a
   `EXTERNAL_STAGE_STOP_FACTOR` veces su estimado (`EXTERNAL_STAGE_ESTIMATE_USD`), el lote no
   sale: `bloqueado` con motivo `etapa` y `stage_stopped`, para que la etapa lo informe y no
   siga sin decisión.
3. **Tope.** Se suma `costo_usd` del procedimiento (todas las rondas) y del mes calendario
   (hora de `TIME_ZONE`), y se estima el lote (`estimate_batch`, calibrado con la medición T-293,
   D-293-5): caracteres entre `CHARS_PER_TOKEN` (1,9) por el precio de entrada, con el sistema
   cacheado a precio de escritura en el primer pedido de cada sistema del lote y de lectura en los
   que lo comparten, más la salida esperada (`OUTPUT_TOKENS_ESTIMATE`, o la de la etapa en
   `EXTERNAL_OUTPUT_TOKENS_ESTIMATE`, ADR-0102; sin pasar de `max_tokens`) por el precio de salida
   (a la mitad en lotes). Si el estimado pasa lo que queda del caso
   (`EXTERNAL_CASE_CAP_USD`) o del mes (`EXTERNAL_MONTH_CAP_USD`), el lote no sale: `bloqueado` con
   motivo `tope`. El `en_vuelo` de un lote cuyos pedidos ya están registrados no suma (ver arriba).

Un tope, un estimado o un factor que no sea un número finito y positivo es un error de
configuración (`ImproperlyConfigured`, O-288-2): no se usa como tope. Lo mismo los factores de
lotes y de caché de `EXTERNAL_PRICES`, que se comprueban antes de mandar (H-290-5). Un modelo
sin precio en `EXTERNAL_PRICES` tampoco sale (motivo `sin_precio`).

El costo real se calcula con el uso que informa el proveedor (entrada, salida, escritura y lectura
de caché) y la tabla `EXTERNAL_PRICES`; en lotes, a la mitad. La escritura de caché se cobra con el
factor de una hora (`cache_escritura_1h`), el único de la tabla y el más caro. Los importes son
`Decimal` y se guardan en el JSON como número (`jsonb` los guarda como `numeric`, exactos); la
suma se hace en SQL con `numeric`.

Este módulo no importa ningún módulo de red: llama al cliente como
`client.run_batch(...)`/`client.send_message(...)` para que el doble de las pruebas lo alcance.
"""

from dataclasses import dataclass, field
from datetime import datetime
from decimal import ROUND_CEILING, Decimal, InvalidOperation

from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
from django.db import transaction
from django.db.models import DecimalField, Q, Sum
from django.db.models.fields.json import KT
from django.db.models.functions import Cast
from django.utils import timezone

from evaluon.ai.external import client
from evaluon.audit import services as audit
from evaluon.audit.models import AuditEvent, Channel, EventType, Outcome

# Resultados de un pedido en el registro.
OK = "ok"
ERROR = "error"
EXPIRED = "vencido"
BLOCKED = "bloqueado"
REUSED = "reutilizado"
# Un hecho por lote, apenas el proveedor lo crea (O-290-6): con su estimado, para que el tope lo
# cuente si el proceso muere antes de registrar los pedidos. Deja de contar cuando hay un hecho de
# pedido con su `lote_id`.
IN_FLIGHT = "en_vuelo"
RESULTS = (OK, ERROR, EXPIRED, BLOCKED, REUSED, IN_FLIGHT)

# Motivos de un bloqueo del libro (los de la puerta los pone `guard.py`).
CAP = "tope"
STAGE_STOP = "etapa"
NO_PRICE = "sin_precio"

# La etapa de la segunda pasada (ADR-0100, ADR-0102): siempre en modo directo y con una autorización
# del evaluador que sirve una sola vez por punto (T-425). Es el único lugar, con `settings.py`,
# donde figura el nombre de la etapa: una prueba lo comprueba.
RELECTURA = "relectura"
VERIFICADOR = "verificador"
# Las etapas con autorización del evaluador cobran «una vez por punto» (`_claim`), que solo existe en
# modo directo: en `lotes` no salen (T-480; ADR-0108).
DIRECT_ONLY_STAGES = frozenset({RELECTURA, VERIFICADOR})
MODE_NOT_ALLOWED = "modo_no_permitido"
AUTHORIZATION_USED = "autorizacion_usada"

# Anomalías que la etapa recibe para seguir por el camino local.
ANOMALY_BLOCKED = "externo_bloqueado"
ANOMALY_UNAVAILABLE = "externo_no_disponible"

# Calibración con la medición T-293 (D-293-5; cifras en `tests/ai/test_external_estimate.py`): el
# proveedor contó 1,97 a 2,14 caracteres por token en los pliegos de los casos 00, 02 y 06 (la regla
# del plan, 2,5, subestimaba los tokens de entrada 1,17 a 1,27 veces); se usa 1,9, por debajo del
# mínimo observado.
CHARS_PER_TOKEN = Decimal("1.9")
# Salida esperada por pedido, en tokens (pensamiento incluido): T-293 midió 1.785 a 6.725 por pedido;
# se estima 10.000, sin pasar de `max_tokens`. Reservar `max_tokens` entero (32.000) hacía que el
# estimado de un caso saliera 1,6 a 2,2 veces el costo real. El peor caso de un pedido sigue acotado
# por `max_tokens` y, de la etapa, por el freno al doble de su estimado.
OUTPUT_TOKENS_ESTIMATE = 10_000
MILLION = Decimal(1_000_000)
COST_QUANTUM = Decimal("0.00000001")  # 8 decimales, siempre hacia arriba

_EVENT_OUTCOME = {OK: Outcome.OK, REUSED: Outcome.OK, BLOCKED: Outcome.REJECTED,
                  ERROR: Outcome.FAILED, EXPIRED: Outcome.FAILED, IN_FLIGHT: Outcome.OK}


# --- Configuración ----------------------------------------------------------------------------


def _positive(name, value):
    """`value` como `Decimal` finito y positivo; si no, `ImproperlyConfigured` (O-288-2)."""
    try:
        number = Decimal(str(value))
    except (InvalidOperation, ValueError, TypeError):
        raise ImproperlyConfigured(f"{name} tiene que ser un número positivo.") from None
    if not number.is_finite() or number <= 0:
        raise ImproperlyConfigured(
            f"{name} tiene que ser un número finito y positivo (es {value!r}): no se usa como "
            "tope.")
    return number


def case_cap():
    return _positive("EXTERNAL_CASE_CAP_USD", settings.EXTERNAL_CASE_CAP_USD)


def month_cap():
    return _positive("EXTERNAL_MONTH_CAP_USD", settings.EXTERNAL_MONTH_CAP_USD)


def stage_limit(group):
    """Lo que puede gastar la etapa `group` antes de frenarse: el estimado por el factor."""
    estimates = settings.EXTERNAL_STAGE_ESTIMATE_USD
    if group not in estimates:
        raise ImproperlyConfigured(f"No hay estimado de gasto para la etapa {group!r}.")
    estimate = _positive(f"EXTERNAL_STAGE_ESTIMATE_USD[{group}]", estimates[group])
    factor = _positive("EXTERNAL_STAGE_STOP_FACTOR", settings.EXTERNAL_STAGE_STOP_FACTOR)
    return estimate * factor


PRICE_FACTORS = ("lotes", "cache_lectura", "cache_escritura_1h")


def price_factors():
    """Los factores de `EXTERNAL_PRICES` (lotes y caché), cada uno finito y positivo; si no,
    `ImproperlyConfigured`. Se comprueban antes de mandar (H-290-5): un factor inválido que se
    descubriera al calcular el costo real dejaría un lote pagado y sin registro."""
    table = settings.EXTERNAL_PRICES
    return {name: _positive(f"EXTERNAL_PRICES.{name}", table.get(name))
            for name in PRICE_FACTORS}


def price_table():
    """Versión, fecha y fuente de la tabla de precios (lo que registra cada pedido)."""
    prices = settings.EXTERNAL_PRICES
    return {"version": prices["version"], "fecha": prices["fecha"], "fuente": prices["fuente"]}


def _model_prices(model):
    prices = settings.EXTERNAL_PRICES["modelos"].get(model)
    if prices is None:
        return None
    return (_positive(f"EXTERNAL_PRICES[{model}].entrada", prices["entrada"]),
            _positive(f"EXTERNAL_PRICES[{model}].salida", prices["salida"]))


def _mode_factor(mode):
    if mode == "lotes":
        return _positive("EXTERNAL_PRICES.lotes", settings.EXTERNAL_PRICES["lotes"])
    return Decimal(1)


def _round(cost):
    return cost.quantize(COST_QUANTUM, rounding=ROUND_CEILING)


def _number(cost):
    """El importe para el JSON: número (no texto). Con 8 decimales y menos de 15 cifras, el
    número que se escribe es exactamente el `Decimal`."""
    return float(_round(cost))


# --- Costo ------------------------------------------------------------------------------------


def estimate_tokens(chars):
    """Tokens de entrada estimados de `chars` caracteres (`CHARS_PER_TOKEN`)."""
    return Decimal(chars) / CHARS_PER_TOKEN


def output_tokens_estimate(group):
    """Tokens de salida que se supone por pedido de la etapa `group` (ADR-0102): el de
    `EXTERNAL_OUTPUT_TOKENS_ESTIMATE` si la etapa figura ahí; si no, `OUTPUT_TOKENS_ESTIMATE`
    (el de siempre). Un valor que no sea un entero positivo es `ImproperlyConfigured`."""
    configured = settings.EXTERNAL_OUTPUT_TOKENS_ESTIMATE
    if group not in configured:
        return OUTPUT_TOKENS_ESTIMATE
    value = configured[group]
    if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
        raise ImproperlyConfigured(
            f"EXTERNAL_OUTPUT_TOKENS_ESTIMATE[{group}] tiene que ser un entero positivo "
            f"(es {value!r}).")
    return value


@dataclass(frozen=True)
class Size:
    """El tamaño de un pedido, sin armarlo: lo único que el estimador necesita. `model`, `group`
    (la etapa: da la salida esperada) y `max_tokens`; los caracteres del sistema y de los
    mensajes; `system_key` identifica el sistema (los pedidos de un lote con el mismo sistema lo
    comparten en la caché) y `cached` dice si se usa caché del prefijo."""

    model: str
    group: str
    max_tokens: int
    system_chars: int
    message_chars: int
    system_key: object = None
    cached: bool = True

    @classmethod
    def of(cls, payload):
        return cls(model=payload.model, group=payload.stage_group, max_tokens=payload.max_tokens,
                   system_chars=len(payload.system),
                   message_chars=sum(len(text) for _, text in payload.messages),
                   system_key=payload.system,
                   cached=bool(payload.cache_system_ttl and payload.system))


def estimate_sizes(sizes, mode):
    """Estimación de cada pedido de un lote a partir de su tamaño (`Size`), en el mismo orden y
    sin armar el pedido: la pantalla de la segunda pasada la usa para mostrar el estimado antes
    de autorizar (T-425, ADR-0102). Es la cuenta de `estimate_batch`: los caracteres del sistema
    y de los mensajes entre `CHARS_PER_TOKEN` por el precio de entrada y la salida esperada de la
    etapa (`output_tokens_estimate`, sin pasar de `max_tokens`) por el de salida; en lotes, a la
    mitad. El sistema con caché paga la escritura (`cache_escritura_1h`, la única tarifa de la
    tabla) en el primer pedido de cada sistema y la lectura (`cache_lectura`) en los que lo
    comparten. `None` en el lugar de un pedido cuyo modelo no tiene precio."""
    table = settings.EXTERNAL_PRICES
    write = _positive("EXTERNAL_PRICES.cache_escritura_1h", table["cache_escritura_1h"])
    read = _positive("EXTERNAL_PRICES.cache_lectura", table["cache_lectura"])
    factor = _mode_factor(mode)
    written, estimates = set(), []
    for size in sizes:
        prices = _model_prices(size.model)
        if prices is None:
            estimates.append(None)
            continue
        entrada, salida = prices
        system_rate = Decimal(1)
        if size.cached and size.system_chars:
            system_rate = read if size.system_key in written else write
            written.add(size.system_key)
        tokens_in = (estimate_tokens(size.system_chars) * system_rate
                     + estimate_tokens(size.message_chars))
        tokens_out = Decimal(min(size.max_tokens, output_tokens_estimate(size.group)))
        estimates.append(_round((tokens_in * entrada + tokens_out * salida) / MILLION * factor))
    return estimates


def estimate_batch(payloads, mode):
    """Estimación conservadora de cada pedido de un lote, en el mismo orden (ADR-0068, punto 4,
    calibrado con T-293; D-293-5): la cuenta de `estimate_sizes` sobre el tamaño de cada pedido.
    `None` en el lugar de un pedido cuyo modelo no tiene precio."""
    return estimate_sizes([Size.of(payload) for payload in payloads], mode)


def estimate(payload, mode):
    """Estimación de un pedido suelto: la de un lote de un solo pedido (`estimate_batch`; el
    sistema con caché a precio de escritura). `None` si el modelo no tiene precio."""
    return estimate_batch([payload], mode)[0]


def cost_of(model, usage, mode):
    """Costo real con el uso que informa el proveedor (`ExternalUsage`)."""
    prices = _model_prices(model)
    if prices is None:
        raise ImproperlyConfigured(f"El modelo {model!r} no tiene precio en EXTERNAL_PRICES.")
    entrada, salida = prices
    table = settings.EXTERNAL_PRICES
    write = _positive("EXTERNAL_PRICES.cache_escritura_1h", table["cache_escritura_1h"])
    read = _positive("EXTERNAL_PRICES.cache_lectura", table["cache_lectura"])
    cost = (Decimal(usage.input_tokens) * entrada
            + Decimal(usage.cache_creation_input_tokens) * entrada * write
            + Decimal(usage.cache_read_input_tokens) * entrada * read
            + Decimal(usage.output_tokens) * salida) / MILLION
    return _round(cost * _mode_factor(mode))


# --- Sumas sobre el registro ------------------------------------------------------------------


def _requests():
    return AuditEvent.objects.filter(event_type=EventType.EXTERNAL_REQUEST)


def authorization_used(authorization_id, offer_id, requirement_id):
    """La autorización ya sirvió para ese punto: hay un hecho de pedido con esa autorización, esa
    oferta y ese requisito que pudo haber salido (regla 5 de la puerta, ADR-0100: una vez por
    punto, sea cual sea el `custom_id`). Cuenta todo resultado salvo `bloqueado`, también el
    `en_vuelo` (el hecho que deja `send` antes de la llamada)."""
    return _requests().filter(
        detail__autorizacion=authorization_id, detail__oferta=offer_id,
        detail__requisito=requirement_id).exclude(detail__resultado=BLOCKED).exists()


def counted(queryset):
    """Los hechos que cuentan para el gasto: todos, salvo los `en_vuelo` cuyo lote ya tiene algún
    hecho de pedido registrado (su estimado se reemplaza por el costo real)."""
    closed = _requests().exclude(detail__resultado=IN_FLIGHT).exclude(
        detail__lote_id=None).annotate(closed_batch=KT("detail__lote_id")).values("closed_batch")
    return queryset.annotate(batch=KT("detail__lote_id")).exclude(
        Q(detail__resultado=IN_FLIGHT) & Q(batch__in=closed))


def _total(queryset):
    queryset = counted(queryset)
    value = queryset.aggregate(total=Sum(Cast(
        KT("detail__costo_usd"), DecimalField(max_digits=24, decimal_places=10))))["total"]
    return Decimal(value or 0)


def month_bounds(moment=None):
    """Inicio y fin del mes calendario de `moment` (por omisión, ahora), en `TIME_ZONE`."""
    local = timezone.localtime(moment or timezone.now())
    start = local.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    following = (datetime(start.year + 1, 1, 1) if start.month == 12
                 else datetime(start.year, start.month + 1, 1))
    return start, timezone.make_aware(following, timezone.get_current_timezone())


def spent_month(moment=None):
    """Gasto real del mes calendario (todos los procedimientos)."""
    start, end = month_bounds(moment)
    return _total(_requests().filter(occurred_at__gte=start, occurred_at__lt=end))


def spent_case(procedure_id):
    """Gasto real del procedimiento, todas las rondas (el tope de 2 USD por caso)."""
    return _total(_requests().filter(detail__procedimiento=procedure_id))


def _stage_scope(group, procedure_id, measurement, run_kind, run_id):
    queryset = _requests().filter(detail__etapa_grupo=group, detail__procedimiento=procedure_id)
    if measurement:
        return queryset.filter(detail__medicion=measurement)
    return queryset.filter(detail__medicion=None, detail__corrida={"tipo": run_kind,
                                                                    "numero": run_id})


def spent_stage(group, procedure_id, *, measurement=None, run_kind=None, run_id=None):
    """Gasto real de la etapa en el procedimiento y la medición (o la corrida, sin medición)."""
    return _total(_stage_scope(group, procedure_id, measurement, run_kind, run_id))


# --- Registro ---------------------------------------------------------------------------------


def _parameters(payload):
    return {"effort": payload.effort, "thinking": payload.thinking,
            "max_tokens": payload.max_tokens, "formato_salida": payload.output_schema,
            "cache_system_ttl": payload.cache_system_ttl}


def _instruction(payload):
    return {"nombre": payload.instruction_name, "version": payload.instruction_version,
            "sha256": payload.instruction_sha256}


def _definitions(payload):
    if not (payload.definitions_version or payload.definitions_sha256):
        return None
    return {"version": payload.definitions_version, "sha256": payload.definitions_sha256}


def _text_sent(payload):
    return {"sistema": payload.system,
            "mensajes": [{"rol": role, "texto": text} for role, text in payload.messages]}


def _usage(usage):
    if usage is None:
        return None
    return {"entrada": usage.input_tokens, "salida": usage.output_tokens,
            "escritura_cache": usage.cache_creation_input_tokens,
            "lectura_cache": usage.cache_read_input_tokens}


def _base(*, stage, custom_id, procedure_id, offer_id, requirement_id, run_kind, run_id,
          model, parameters, instruction, definitions, measurement, filter,
          authorization_id=None):
    return {
        "proveedor": client.PROVIDER, "modelo": model, "modelo_respuesta": None,
        "etapa": stage, "etapa_grupo": str(stage).split("_", 1)[0],
        "instruccion": instruction, "definiciones": definitions,
        "modo": None, "lote_id": None, "custom_id": custom_id, "parametros": parameters,
        "procedimiento": procedure_id, "oferta": offer_id, "requisito": requirement_id,
        "corrida": {"tipo": run_kind, "numero": run_id}, "medicion": measurement,
        "autorizacion": authorization_id, "texto_enviado": None, "huella_pedido": None, "respuesta": None, "uso": None,
        "costo_usd": 0.0, "tabla_de_precios": price_table(), "duracion_s": None,
        "resultado": None, "error": None, "motivo": None, "filtro": filter,
    }


def _payload_base(payload, *, measurement, filter):
    return _base(stage=payload.stage, custom_id=payload.custom_id,
                 procedure_id=payload.procedure_id, offer_id=payload.offer_id,
                 requirement_id=payload.requirement_id, run_kind=payload.run_kind,
                 run_id=payload.run_id, model=payload.model, parameters=_parameters(payload),
                 instruction=_instruction(payload), definitions=_definitions(payload),
                 measurement=measurement, filter=filter,
                 authorization_id=payload.authorization_id)


def _write(detail, *, channel, user):
    if detail["resultado"] not in RESULTS:
        raise ValueError(f"Resultado de un pedido externo desconocido: {detail['resultado']!r}.")
    return audit.record(EventType.EXTERNAL_REQUEST, outcome=_EVENT_OUTCOME[detail["resultado"]],
                        channel=channel or Channel.COMMAND, user=user, detail=detail)


def record_blocked(*, stage, custom_id, reason, filter, procedure_id, offer_id=None,
                   requirement_id=None, run_kind=None, run_id=None, model="", parameters=None,
                   instruction=None, definitions=None, measurement=None, channel=None,
                   user=None, reasons=None, authorization_id=None):
    """Registra un pedido que no salió: `bloqueado`, **sin texto ni huella del texto**, con el
    motivo y lo que comprobó la puerta (`filter`, sin texto). Lo usan la puerta y el tope."""
    detail = _base(stage=stage, custom_id=custom_id, procedure_id=procedure_id,
                   offer_id=offer_id, requirement_id=requirement_id, run_kind=run_kind,
                   run_id=run_id, model=model, parameters=parameters, instruction=instruction,
                   definitions=definitions, measurement=measurement, filter=filter,
                   authorization_id=authorization_id)
    detail.update(resultado=BLOCKED, motivo=reason, motivos=list(reasons or [reason]))
    return _write(detail, channel=channel, user=user)


def _record_payload_blocked(admitted, reason, *, measurement, channel, user, extra=None):
    payload = admitted.payload
    detail = _payload_base(payload, measurement=measurement, filter=admitted.filter)
    detail.update(resultado=BLOCKED, motivo=reason, motivos=[reason])
    if extra:
        detail["tope"] = extra
    return _write(detail, channel=channel, user=user)


def _record_result(admitted, result, *, measurement, channel, user, duration_s=None):
    """Registra lo que devolvió el proveedor para un pedido (`ExternalResult`)."""
    payload = admitted.payload
    detail = _payload_base(payload, measurement=measurement, filter=admitted.filter)
    outcome = {"ok": OK, "expired": EXPIRED}.get(result.outcome, ERROR)
    cost = cost_of(payload.model, result.usage, result.mode)
    detail.update(
        modelo_respuesta=result.model or None, modo=result.mode, lote_id=result.batch_id,
        texto_enviado=_text_sent(payload), huella_pedido=result.request_sha256,
        respuesta=result.response_body, uso=_usage(result.usage), costo_usd=_number(cost),
        duracion_s=result.duration_s if result.duration_s is not None else duration_s,
        resultado=outcome, mensaje_id=result.message_id, stop_reason=result.stop_reason,
        error=None if outcome == OK else {"motivo": result.reason, "detalle": result.error})
    return _write(detail, channel=channel, user=user), cost


def _record_failure(admitted, error, *, mode, measurement, channel, user, batch_id=None):
    """Registra un pedido cuya llamada falló entera (`ExternalError`): no hubo respuesta."""
    payload = admitted.payload
    detail = _payload_base(payload, measurement=measurement, filter=admitted.filter)
    outcome = EXPIRED if isinstance(error, client.ExternalExpired) else ERROR
    detail.update(
        modo=mode, lote_id=getattr(error, "batch_id", None) or batch_id,
        texto_enviado=_text_sent(payload), huella_pedido=payload.request_sha256,
        resultado=outcome,
        error={"motivo": error.reason, "mensaje": str(error), "estado_http": error.status,
               "detalle": error.detail, "cancelado": error.canceled})
    return _write(detail, channel=channel, user=user)


def _record_before_call(admitted, *, measurement, channel, user):
    """El hecho que deja `send` ANTES de una llamada directa de la etapa con autorización: el
    resultado `en_vuelo` del libro, con la autorización, la oferta y el requisito, sin texto y de
    costo 0 (el costo real lo registra el hecho del pedido). Si el proceso muere a mitad de la
    llamada, el punto cuenta como usado."""
    payload = admitted.payload
    detail = _payload_base(payload, measurement=measurement, filter=admitted.filter)
    detail.update(modo="directo", resultado=IN_FLIGHT, previo_a_llamada=True)
    return _write(detail, channel=channel, user=user)


def _claim(admitted, record):
    """Antes de la llamada directa de un pedido con autorización: dentro de una transacción con la
    fila de la autorización bloqueada, vuelve a comprobar que no sirvió ya para ese punto y deja
    el hecho previo. `True` si puede salir; `False` si ya se usó (queda `bloqueado`, sin texto).
    Un `Admitted` mandado dos veces, o dos armados antes del primer envío, salen una sola vez."""
    from evaluon.second_pass.models import Authorization

    payload = admitted.payload
    if payload.authorization_id is None:
        return True
    with transaction.atomic():
        found = list(Authorization.objects.select_for_update().filter(
            pk=payload.authorization_id).values_list("pk", flat=True))
        if found and not authorization_used(
                payload.authorization_id, payload.offer_id, payload.requirement_id):
            _record_before_call(admitted, **record)
            return True
    return False


def _record_reused(admitted, original, *, measurement, channel, user):
    payload = admitted.payload
    detail = _payload_base(payload, measurement=measurement, filter=admitted.filter)
    before = original.detail
    detail.update(
        modelo_respuesta=before.get("modelo_respuesta"), modo=before.get("modo"),
        lote_id=before.get("lote_id"), texto_enviado=_text_sent(payload),
        huella_pedido=payload.request_sha256, respuesta=before.get("respuesta"),
        uso=before.get("uso"), costo_usd=0.0, resultado=REUSED, reutiliza=original.pk)
    return _write(detail, channel=channel, user=user)


# --- Envío ------------------------------------------------------------------------------------


@dataclass
class Answer:
    """Lo que la etapa recibe por cada pedido. `outcome`: `ok`, `reutilizado`, `error`,
    `vencido` o `bloqueado`; `text` es la respuesta (vacía si no la hubo); `event_id`, el hecho
    del registro (lo que la etapa guarda como referencia)."""

    custom_id: str
    outcome: str
    text: str = ""
    event_id: int | None = None
    reason: str | None = None
    result: object = None

    @property
    def ok(self):
        return self.outcome in (OK, REUSED)


@dataclass
class Sent:
    """El resultado de `send`. `answers`: `custom_id` → `Answer`, en el orden de los pedidos.
    `stage_stopped`: la etapa llegó al doble de su estimado y no sigue sin decisión (se informa).
    `anomalies`: lo que la etapa registra al seguir por lo local. `cost_usd`: lo gastado en este
    envío (`Decimal`). `spent_stage_usd`: lo gastado por la etapa en su medición, con este envío."""

    stage: str
    mode: str
    model: str
    answers: dict = field(default_factory=dict)
    stage_stopped: bool = False
    anomalies: list = field(default_factory=list)
    cost_usd: Decimal = Decimal(0)
    spent_stage_usd: Decimal = Decimal(0)
    batch_id: str | None = None

    def summary(self):
        """Lo que la corrida guarda en su clave `externo` para esta etapa (plan 016, "Modelo de
        datos"): proveedor, modelo, modo, pedidos (los que salieron o se reutilizaron) y gasto."""
        return {"proveedor": client.PROVIDER, "modelo": self.model, "modo": self.mode,
                "pedidos": sum(1 for a in self.answers.values() if a.outcome != BLOCKED),
                "gasto_usd": _number(self.cost_usd), "tabla_de_precios": price_table()["version"],
                "frenada": self.stage_stopped}


def _admitted(items):
    from evaluon.ai.external import guard

    items = list(items)
    if not items:
        raise ValueError("No hay pedidos para mandar.")
    for item in items:
        if not isinstance(item, guard.Admitted):
            raise TypeError("El libro solo manda lo que admitió la puerta (guard.build).")
    if len({item.payload.stage for item in items}) != 1:
        raise ValueError("Todos los pedidos de un envío tienen que ser de la misma etapa.")
    if len({item.payload.custom_id for item in items}) != len(items):
        raise ValueError("Los custom_id de un envío tienen que ser distintos.")
    if len({item.payload.procedure_id for item in items}) != 1:
        raise ValueError("Todos los pedidos de un envío tienen que ser del mismo procedimiento.")
    return items


def _reusable(payload, measurement):
    if not measurement:
        return None
    return (_requests().filter(
        detail__medicion=measurement, detail__resultado=OK,
        detail__huella_pedido=payload.request_sha256, detail__modelo=payload.model,
        detail__parametros=_parameters(payload),
        detail__instruccion__version=payload.instruction_version)
        .order_by("pk").first())


@dataclass
class Started:
    """Un envío empezado por `begin` y todavía sin esperar: lo que `finish` necesita para esperar
    el lote (o mandar los pedidos directos), registrar y devolver el `Sent`."""

    items: list
    sent: "Sent"
    limits: tuple
    group: str
    procedure_id: int
    first: object
    measurement: str | None
    record: dict
    batch: object = None            # `ExternalBatch` creado, si hay un lote en vuelo
    batch_started: float = 0.0      # instante en que se creó (para la espera máxima)
    batch_items: list = field(default_factory=list)
    direct_items: list = field(default_factory=list)


def send(admitted, *, measurement=None, mode=None, channel=None, user=None):
    """Manda los pedidos admitidos por la puerta (una etapa, un procedimiento) y registra cada
    uno. Devuelve `Sent`; nunca lanza por una falla del proveedor (queda en cada `Answer` y en el
    registro). Lanza `ImproperlyConfigured` si un tope, estimado o factor no es válido.

    `measurement`: la medición (por ejemplo `T-293-caso-00-r1`); delimita el reuso por huella y
    el freno de la etapa. `mode`: `lotes` o `directo` (por omisión, `EXTERNAL_MODE`).

    Es `begin` y `finish` seguidos. Varios envíos pueden empezar (`begin`) antes de esperar el
    primero (`finish`): sus lotes se procesan a la vez en el proveedor (T-302, D-301-5)."""
    return finish(begin(admitted, measurement=measurement, mode=mode, channel=channel, user=user))


def begin(admitted, *, measurement=None, mode=None, channel=None, user=None):
    """La primera mitad de `send`: el reuso por huella, el freno de la etapa y el tope, y, en
    modo `lotes`, la creación del lote con su hecho `en_vuelo`; no espera. Devuelve un `Started`
    para `finish`. El tope de un `begin` posterior cuenta el estimado de los lotes en vuelo de los
    anteriores. Lanza `ImproperlyConfigured` como `send`, antes de crear nada."""
    items = _admitted(admitted)
    mode = mode or settings.EXTERNAL_MODE
    if mode not in ("lotes", "directo"):
        raise ValueError(f"Modo desconocido: {mode!r}.")
    first = items[0].payload
    group = first.stage_group
    procedure_id = first.procedure_id
    limits = (case_cap(), month_cap(), stage_limit(group))  # O-288-2: antes de todo
    price_factors()  # H-290-5: también antes de mandar
    sent = Sent(stage=first.stage, mode=mode, model=first.model)
    record = {"measurement": measurement, "channel": channel, "user": user}
    started = Started(items=items, sent=sent, limits=limits, group=group,
                      procedure_id=procedure_id, first=first, measurement=measurement,
                      record=record)

    def scope_spent():
        return _scope_spent(started)

    pending = []
    for item in items:
        if item.payload.stage_group in DIRECT_ONLY_STAGES and mode != "directo":
            event = _record_payload_blocked(item, MODE_NOT_ALLOWED, **record)
            sent.answers[item.payload.custom_id] = Answer(
                item.payload.custom_id, BLOCKED, event_id=event.pk, reason=MODE_NOT_ALLOWED)
            sent.anomalies.append({"anomalia": ANOMALY_BLOCKED, "motivo": MODE_NOT_ALLOWED,
                                   "etapa": first.stage, "pedidos": 1})
            continue
        original = _reusable(item.payload, measurement)
        if original is None:
            pending.append(item)
            continue
        event = _record_reused(item, original, **record)
        sent.answers[item.payload.custom_id] = Answer(
            item.payload.custom_id, REUSED, text=_response_text(original.detail),
            event_id=event.pk)

    if pending:
        reason, extra = _hold_back(pending, mode, procedure_id, limits, scope_spent())
        if reason is not None:
            for item in pending:
                event = _record_payload_blocked(item, reason, extra=extra, **record)
                sent.answers[item.payload.custom_id] = Answer(
                    item.payload.custom_id, BLOCKED, event_id=event.pk, reason=reason)
            sent.anomalies.append({"anomalia": ANOMALY_BLOCKED, "motivo": reason,
                                   "etapa": first.stage, "pedidos": len(pending), **extra})
            sent.stage_stopped = reason == STAGE_STOP
        elif mode == "lotes":
            _start_batch(pending, started)
        else:
            started.direct_items = pending
    return started


def _scope_spent(started):
    first = started.first
    return spent_stage(started.group, started.procedure_id, measurement=started.measurement,
                       run_kind=first.run_kind, run_id=first.run_id)


def finish(started):
    """La segunda mitad de `send`: espera el lote creado por `begin` (o manda los pedidos
    directos), registra cada pedido, suma el gasto y avisa si la etapa llegó a su freno. Devuelve
    el `Sent`."""
    sent, record, limits = started.sent, started.record, started.limits
    if started.batch is not None:
        _finish_batch(started, sent, record)
    elif started.direct_items:
        _send_direct(started.direct_items, sent, record)
    sent.answers = {item.payload.custom_id: sent.answers[item.payload.custom_id]
                    for item in started.items}
    sent.spent_stage_usd = _scope_spent(started)
    if sent.spent_stage_usd >= limits[2] and not sent.stage_stopped:
        sent.stage_stopped = True
        sent.anomalies.append({"anomalia": "externo_etapa_frenada", "etapa": started.first.stage,
                               "gasto_usd": _number(sent.spent_stage_usd),
                               "limite_usd": _number(limits[2])})
    return sent


def _hold_back(pending, mode, procedure_id, limits, stage_spent):
    """El motivo por el que el lote no sale (`None` si puede salir) y sus cifras."""
    cap_case, cap_month, cap_stage = limits
    if stage_spent >= cap_stage:
        return STAGE_STOP, {"gasto_etapa_usd": _number(stage_spent),
                            "limite_etapa_usd": _number(cap_stage)}
    estimates = estimate_batch([item.payload for item in pending], mode)
    if any(value is None for value in estimates):
        return NO_PRICE, {}
    batch = sum(estimates, Decimal(0))
    case, month = spent_case(procedure_id), spent_month()
    figures = {"estimado_usd": _number(batch), "gasto_caso_usd": _number(case),
               "tope_caso_usd": _number(cap_case), "gasto_mes_usd": _number(month),
               "tope_mes_usd": _number(cap_month)}
    if case + batch > cap_case:
        return CAP, {**figures, "tope": "caso"}
    if month + batch > cap_month:
        return CAP, {**figures, "tope": "mes"}
    return None, {}


def _response_text(detail):
    body = detail.get("respuesta") or {}
    content = body.get("content") if isinstance(body, dict) else None
    if not isinstance(content, list):
        return ""
    return "".join(block.get("text", "") for block in content
                   if isinstance(block, dict) and block.get("type") == "text"
                   and isinstance(block.get("text"), str))


def _take(sent, item, result, record, *, duration_s=None):
    event, cost = _record_result(item, result, duration_s=duration_s, **record)
    sent.cost_usd += cost
    answer = Answer(item.payload.custom_id, event.detail["resultado"],
                    text=result.text if result.ok else "", event_id=event.pk,
                    reason=None if result.ok else result.reason, result=result)
    sent.answers[item.payload.custom_id] = answer
    if not answer.ok:
        sent.anomalies.append({"anomalia": ANOMALY_UNAVAILABLE, "motivo": result.reason,
                               "custom_id": item.payload.custom_id})


def _fail(sent, items, error, record, *, mode, batch_id=None):
    for item in items:
        event = _record_failure(item, error, mode=mode, batch_id=batch_id, **record)
        sent.answers[item.payload.custom_id] = Answer(
            item.payload.custom_id, event.detail["resultado"], event_id=event.pk,
            reason=error.reason)
    sent.anomalies.append({"anomalia": ANOMALY_UNAVAILABLE, "motivo": error.reason,
                           "pedidos": len(items), "lote_id": error.batch_id or batch_id})


def _record_in_flight(items, batch, *, measurement, channel, user):
    """El hecho `en_vuelo` del lote recién creado (O-290-6): identificador, pedidos y estimado,
    sin texto."""
    first = items[0].payload
    detail = _payload_base(first, measurement=measurement, filter=None)
    estimated = sum(estimate_batch([item.payload for item in items], "lotes"), Decimal(0))
    detail.update(custom_id=None, custom_ids=[item.payload.custom_id for item in items],
                  oferta=first.offer_id, requisito=None, modo="lotes", lote_id=batch.id,
                  costo_usd=_number(estimated), resultado=IN_FLIGHT, estimado=True)
    return _write(detail, channel=channel, user=user)


def _start_batch(items, started):
    """Crea el lote de `items` y deja su hecho `en_vuelo`; no lo espera. Si la creación falla, los
    pedidos quedan como error y no hay lote que esperar."""
    sent, record = started.sent, started.record
    created = {}

    def on_created(batch):
        created["id"] = batch.id
        sent.batch_id = batch.id
        _record_in_flight(items, batch, **record)

    try:
        started.batch, started.batch_started = client.start_batch(
            [item.payload for item in items], on_created=on_created)
    except client.ExternalError as error:
        _fail(sent, items, error, record, mode="lotes", batch_id=created.get("id"))
        return
    started.batch_items = items


def _finish_batch(started, sent, record):
    items = started.batch_items
    try:
        run = client.finish_batch(started.batch, started.batch_started)
    except client.ExternalError as error:
        _fail(sent, items, error, record, mode="lotes", batch_id=started.batch.id)
        return
    for item in items:
        _take(sent, item, run.results[item.payload.custom_id], record,
              duration_s=run.duration_s)


def _send_direct(items, sent, record):
    for item in items:
        if not _claim(item, record):
            event = _record_payload_blocked(item, AUTHORIZATION_USED, **record)
            sent.answers[item.payload.custom_id] = Answer(
                item.payload.custom_id, BLOCKED, event_id=event.pk, reason=AUTHORIZATION_USED)
            sent.anomalies.append({"anomalia": ANOMALY_BLOCKED, "motivo": AUTHORIZATION_USED,
                                   "etapa": item.payload.stage, "pedidos": 1})
            continue
        try:
            result = client.send_message(item.payload)
        except client.ExternalError as error:
            _fail(sent, [item], error, record, mode="directo")
            continue
        _take(sent, item, result, record)

