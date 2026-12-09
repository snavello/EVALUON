# ADR-0103 · Segunda lectura externa: tope de 5 USD, medición directa con el caso real y primer paso de «probable»

Estado: aceptado · Fecha: 2026-12-08 · Decidió: responsable del proyecto (frases literales abajo)

## Contexto

Al cerrar la feature 030 el responsable tomó tres decisiones en el mismo día, mientras pedía terminar sin más rondas de planes ni de aprobaciones.

## Decisiones

1. **Tope de gasto por procedimiento: 5 USD** («pasa el tope a 5 dolares»). Reemplaza los 2 USD que había fijado más temprano ese día. Motivo: el caso real tiene 26 puntos consultables y el sistema estimaba 2,27 USD (el gasto real fue 0,96); con 2 USD no se podía autorizar. El tope por mes sigue en 10 USD. El criterio de la spec (hasta 2 USD de gasto real por procedimiento como el del caso real) no cambia.
2. **Sin caso inventado para esta feature** («el caso inventado no agrega nada, es un invento, con el caso real alcanza por ahora»). La prueba de punta a punta y la medición se hicieron directo con el caso real. Es una excepción al corte vertical del ADR-0025 para esta feature; los tests siguen usando solo datos inventados (P4).
3. **Primer paso de los dos niveles del ADR-0084** (pedido del responsable y «adelante»): una conclusión sin corroborar se muestra como «Probablemente cumple, a verificar» o «Probablemente no cumple, a verificar», sin contar como resultado ni entrar en la confirmación en bloque (REQ-224, T-440).

Además, sobre la forma de trabajo, el responsable pidió: corregir de corrido los errores propios que contradigan una decisión suya y avisar al final; una sola revisión independiente por pieza; no dar estimaciones de tiempo sin base.

## Alternativas

Para el tope: mantener 2 USD y consultar menos puntos, o calibrar primero el estimador. Se perdía la medición del día, con la clave por vencer.

## Consecuencias

- Configuración: `EXTERNAL_CASE_CAP_USD` 5.00 y estimador de salida de la etapa en 1.200 tokens.
- Tareas T-435 y T-436 de la feature 030 quedan sin hacer por decisión.
- Revertir: volver el tope a 2.00 por configuración.
