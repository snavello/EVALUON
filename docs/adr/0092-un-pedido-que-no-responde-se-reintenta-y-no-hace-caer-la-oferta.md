# ADR-0092 · Un pedido al modelo que no responde se reintenta una vez y, si vuelve a fallar, deja solo ese punto sin determinar

Estado: aceptado · Fecha: 2026-12-06 · Decidió: Coordinador, dentro del plan de la feature 028, aprobado por adelantado por el responsable («ya te di todas las indicaciones, no me pidas mas autorizaciones para seguir adelante ni para desplegar»); desarrolla una decisión suya del ADR-0084

## Contexto

En `evaluate.py`, `_group_result` y `_contrast_pair` capturan solo `InputTooLongError` (y la salida inválida); cualquier otra falla del servicio (`ServiceTimeoutError`, `ServiceUnavailableError`, de `evaluon/ai/__init__.py`) sube por `_read_pair` y `evaluate_offer`, que deja el hecho `eval_build` fallido y vuelve a lanzar; `execute` junta las fallas y la oferta entera queda sin guardar (se guarda en una sola transacción al final). Se confirmó en la reevaluación del 2026-12-05 (ADR-0084). REQ-211 pide reintentar y, si falla de nuevo, dejar ese punto sin determinar diciendo que no se pudo evaluar, guardar el resto y registrar qué puntos quedaron así (P6).

## Alternativas

### A. Un reintento; si falla, el punto queda «no determinado» con motivo propio; corte si el motor cae (propuesta)
Se gana: la oferta se guarda; el motivo nuevo (`Doubt.NO_SE_PUDO_EVALUAR`) nombra la causa (no se mezcla con «duda» ni con «lectura incompleta»). Se pierde: un valor más en la enumeración de motivos (migración del CHECK `assessment_result_doubt_valid`, en la tarea de esquema) y un nombre más que decidir en las pantallas (ADR-0083). Para no guardar una oferta entera «no se pudo evaluar» cuando el motor está caído, tres puntos seguidos que no responden cortan la oferta como hoy.

### B. Reutilizar el motivo `duda` con una marca en `facts`
Se gana: sin migración. Se pierde: la causa queda escondida bajo otro nombre (lo que ADR-0083 pidió evitar) y las cuentas no la separan.

### C. Seguir como hoy
La oferta entera cae por un pedido. Es el defecto.

## Decisión (propuesta)

A. Espera entre intentos y cantidad de cortes en `settings.py`. Cada intento fallido queda como `Step` con la anomalía `pedido_sin_respuesta`; el punto queda en `facts["no_se_pudo_evaluar"]` y la corrida lista los puntos en `counts`. Pregunta abierta para el Coordinador: con qué nombre de ADR-0083 se cuenta (el plan propone «Evidencia insuficiente en la oferta» con la opinión que dice «No se pudo evaluar»).

## Consecuencias

- Más fácil: una falla suelta ya no cuesta una oferta de 105 minutos.
- Más difícil: el punto sin evaluar no se distingue a simple vista de uno que el modelo dudó, salvo por su opinión; hay que volver a evaluar solo esos puntos (`request_evaluation` ya acepta una lista de requisitos).
- Revertir: sacar el reintento y el manejo; el valor del motivo queda sin uso.
