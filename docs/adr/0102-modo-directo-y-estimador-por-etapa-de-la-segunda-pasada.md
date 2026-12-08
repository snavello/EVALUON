# ADR-0102 · La segunda pasada usa el modo directo, un envío por oferta, y un estimador de salida propio

Estado: aceptado · Fecha: 2026-12-08 · Decidió: responsable del proyecto («Apruebo el plan» de la feature 030)

Enmienda el ADR-0068 (punto 4: estimador) y el ADR-0066 (punto 3: modo).

## Contexto

Lo que dice la spec 030: la segunda pasada de un procedimiento de tres ofertas termina en menos de 10 minutos y un envío que pasaría el tope de 2 USD del procedimiento no sale (REQ-220). La prueba del 2026-12-08 se hizo en modo directo, con esfuerzo medio, pensamiento adaptativo y 6.000 tokens de salida, y costó 0,69 USD por 10 pedidos con el modelo elegido.

Lo que hay en el código (leído):

- El ADR-0066 manda los trabajos de segundo plano a la API de lotes (la mitad de precio) y deja el modo directo para la prueba de humo y el camino de emergencia. El proveedor procesa un lote en menos de una hora en la mayoría de los casos y lo vence a las 24: no cumple los 10 minutos.
- `ledger.send` en modo directo manda los pedidos de a uno, y el tope se mira una vez antes de empezar el envío. Un envío con todas las ofertas juntas gasta sin volver a mirar el tope entre una oferta y otra.
- El estimador calibrado (`ledger.estimate_batch`, ADR-0068 enmienda) supone 10.000 tokens de salida por pedido sin pasar de `max_tokens`. Con 6.000 de `max_tokens` y el precio de salida del modelo elegido eso da unos 0,12 USD por pedido solo de salida, antes de contar la entrada; el estimado de 10 pedidos pasaría el tope de 2 USD aunque el costo real de la prueba fue de 0,69. Sin cambiarlo, la función rechazaría envíos que sí caben.
- El freno de la etapa (`EXTERNAL_STAGE_ESTIMATE_USD` por el factor 2) arranca en 0,30 × 2 = 0,60 USD para cualquier etapa nueva: por debajo de lo que costó la prueba.

## Alternativas

### A. Modo directo, un envío por oferta, estimador de salida por etapa (propuesta)

Cada oferta se manda con una llamada a `ledger.send(..., mode="directo")`; entre ofertas el libro vuelve a sumar lo gastado y a mirar el tope. El estimador toma los tokens de salida esperados de una configuración por etapa (`EXTERNAL_OUTPUT_TOKENS_ESTIMATE`), con el valor actual para las etapas que ya existen. La etapa nueva arranca con un valor de partida y se calibra en el corte vertical contra el costo real (umbral escrito abajo). El estimado de etapa de `relectura` se fija en 1,00 USD (freno en 2,00 USD, igual al tope del procedimiento).

Se gana: cumple los 10 minutos con lo que ya se probó; el tope se hace cumplir entre ofertas; el estimador deja de rechazar envíos que caben. Se pierde: precio completo (sin el descuento de lotes) y el sistema de la oferta, cacheado una hora, se paga al doble en el primer pedido de cada oferta.

### B. Lotes

Se gana: la mitad del precio. Se pierde: la espera de hasta una hora; el evaluador no ve la propuesta mientras trabaja; no cumple el requisito no funcional.

### C. Modo directo con las ofertas en paralelo (hilos)

Se gana: menos tiempo total. Se pierde: dos llamadas del libro a la vez sobre el mismo tope pueden pasarlo (la suma se hace antes de enviar); habría que serializar la parte del tope. No hace falta mientras la alternativa A cumpla los 10 minutos.

### D. Dejar el estimador como está y subir el tope

Se gana: nada que cambiar. Se pierde: el tope de 2 USD lo fijó el responsable; subirlo es una decisión suya, no un arreglo de código.

## Decisión

La alternativa **A**.

1. El modo del pedido de `relectura` es siempre `directo`; no depende de `EXTERNAL_MODE`.
2. Un `ledger.send` por oferta, en orden de número de oferta.
3. `EXTERNAL_OUTPUT_TOKENS_ESTIMATE` (por etapa): `relectura` parte de 3.000 tokens (supuesto, sin medición) y el corte vertical lo calibra. Umbral escrito antes de medir: el estimado de un envío queda entre 1,0 y 1,5 veces su costo real; si queda por debajo, se corrige el valor; si queda por encima de 1,5, se corrige el valor. Dos rondas como máximo (ADR-0025).
4. Si el envío de las tres ofertas del caso real pasa de 10 minutos, se evalúa la alternativa C en una enmienda con medición; no antes.
5. La caché del sistema usa una hora (la única tarifa que tiene la tabla de precios). Ahorrar con la de cinco minutos exige agregar su tarifa a la tabla y no lo pide ningún requisito (P10).

## Consecuencias

- Más fácil: el tope se cumple de verdad en el modo directo; un estimado creíble para mostrar en la pantalla de autorización.
- Más difícil: el costo por procedimiento es el doble que en lotes para la misma lectura; el estimador tiene una cifra por etapa que hay que mantener.
- Para revertir: pasar la etapa a lotes cambiando una línea del llamador y recalibrando; el resto de las etapas no se ve afectado.
