# ADR-0095 · Diagnóstico con los datos reales antes de ajustar, y registro del código medido

Estado: aceptado · Fecha: 2026-12-07 · Decidió: responsable del proyecto («1 a   2a (pidiendo autorizacion a evaluador para salir)   3 a», a la opción «A. Aprobar las dos»)

## Contexto

En la feature 028 se midió cuatro veces con el caso real (unas dos horas cada vez) para bajar los puntos sin determinar de 50 % a 22,7 %. El asesor de metodología revisó la etapa al cierre y encontró dos problemas de la forma de trabajo:

- Los ajustes se diseñaron sobre supuestos. El Coordinador pronosticó mal tres veces el resultado (dijo 10 u 11 puntos sin resolver y salieron 17; dijo que 6 puntos eran por la firma y, al mirar los datos, eran 2). Tres reglas con listas cerradas de palabras aplicadas al texto libre que escribe el modelo (el comentario en las partes impuestas, la garantía individualizada, «suscribir») fueron devueltas por la verificación independiente o fallaron en el caso real por detalles de redacción (un punto final, una lectura en dos grupos). T-415 se devolvió tres veces, T-416 dos y T-418 una.
- Tres de las cuatro mediciones se hicieron sobre un commit anterior al veredicto de la verificación, para no esperar dos horas más. La diferencia con el código final solo estrechaba reglas, pero eso no quedaba escrito en ningún lado.

Lo que sí funcionó: un guion de solo lectura sobre las salidas guardadas del caso real antes de diseñar (T-417, T-418) y decidir sobre datos estructurados (el texto del pliego, campos cerrados en la respuesta del modelo) con una segunda lectura como barrera.

## Alternativas

### A. Las dos reglas (elegida)
Se gana: menos vueltas de medición y de verificación. Se pierde: unos 30 minutos de diagnóstico por ajuste, y el atajo de una lista de palabras.

### B. Solo la del diagnóstico
El registro del código medido queda a criterio del Coordinador.

### C. Ninguna
Como hasta ahora.

## Decisión

1. **Diagnóstico antes de diseñar.** Todo ajuste que sale de una medición empieza con un guion de solo lectura sobre las salidas guardadas del caso medido, con el conteo de puntos por causa. El encargo del ajuste cita ese conteo. El Coordinador no le da al responsable un pronóstico de resultado sin ese conteo. El texto de los casos reales no se copia a tests, commits ni informes (P4): los tests se arman con textos inventados de la misma forma.
2. **Sin listas de palabras sobre el texto libre del modelo.** Una regla que decide un resultado no se apoya en una lista cerrada de palabras aplicada a lo que el modelo escribe en texto libre. Se apoya en el texto del pliego, en datos del Portal o en campos cerrados de la respuesta del modelo, con una segunda lectura como barrera cuando el resultado es «Cumple». La excepción la decide el responsable por escrito.
3. **Código medido y código final.** Se puede medir antes del veredicto de la verificación. El informe de la medición registra el commit medido, el commit final y la comprobación de que la diferencia solo estrecha reglas. Si la diferencia agrega un camino a «Cumple», «No cumple» o «No aplica», la medición se repite.

## Consecuencias

- `CLAUDE.md`, «Ritmo de trabajo», lleva las tres reglas.
- El informe `verificacion/T-400.md` de la feature 028 ya registra el código medido y el final de cada medición.
- Más difícil: un ajuste rápido con una lista de palabras ya no se acepta sin la decisión del responsable.
- Revertir: quitar las reglas de `CLAUDE.md`.
