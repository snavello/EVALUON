# ADR-0097 · Se retira la regla de huellas de la puerta de filtrado externa

Estado: aceptado · Fecha: 2026-12-08 · Decidió: responsable del proyecto («La hoja de compliance no repite datos trascendentes en niingun otro lugar, si se pueden repetir 8 palabras de forma, triviales […] Las 8 palabras las decidio el programador en su momento, es un filtro inutil . Lo eliminamos ya»)

Enmienda el ADR-0067 (regla 3).

## Contexto

La puerta de filtrado de la salida externa (ADR-0067, `evaluon/ai/external/guard.py`) tenía tres reglas. La tercera comparaba todo pedido con los párrafos de la hoja de compliance del procedimiento, en secuencias de 8 palabras, y bloqueaba el pedido entero ante una sola coincidencia. El número 8 lo fijó el plan de la feature 016; no salió de una medición.

Al armar la prueba del ADR-0096 con el caso real (2026-12-08) la regla bloqueó los 10 pedidos. El diagnóstico de solo lectura, por documento, mostró que las coincidencias eran texto público que la hoja repite:

- en dos ofertas, solo la tabla de renglones publicada en el Portal;
- en la tercera, 8 de sus 9 documentos: la razón social con el CUIT, el número de la póliza y los rótulos del formulario de la oferta económica.

El Coordinador miró un ejemplo por documento, no todas las secuencias. Ninguna de las vistas era un resultado de consultas tributarias, previsionales o de sanciones.

## Alternativas

### A. Dejar la regla y quitar del pedido los documentos que coinciden
No cambia la seguridad. Toda oferta cuya hoja repita su razón social queda casi sin documentos para la salida externa.

### B. No contar la coincidencia cuando el texto está también en el Portal o en el pliego
Recupera la tabla de renglones y los rótulos; no la razón social con el CUIT.

### C. Comparar solo la parte de la hoja con resultados de consultas
Recupera todo; pide distinguir esas partes y un error ahí deja salir un dato reservado.

### D. Retirar la regla (elegida por el responsable)
Se gana: la salida externa vuelve a ser usable con ofertas reales. Se pierde: la barrera contra un documento que copie el contenido de la hoja sin estar clasificado ni sugerido como compliance.

## Decisión

Se retira la regla 3 (huellas) y, con ella, el bloqueo por hoja sin lectura, que existía solo porque sin lectura no se podía comparar. La puerta pasa a `puerta-v2`.

Siguen iguales:

1. La hoja de compliance y todo documento con la sugerencia `compliance` nunca salen (regla 1).
2. No salen las respuestas de la Comisión, el informe técnico, los requisitos que dependen de consultas externas ni las celdas cuyo grupo de lectura o cuya cita sale de un documento compliance o sugerido (regla 2).
3. Todo bloqueo queda registrado sin texto (regla 4).
4. En la segunda pasada del ADR-0096, nada sale sin la autorización del evaluador en pantalla, que ve qué documentos se enviarían.

## Consecuencias

- Tarea T-419 (REQ-121), con verificación plena por tocar seguridad.
- Riesgo que queda: un oferente adjunta, como documento propio, una copia de un resultado de consultas (por ejemplo, una captura de su estado tributario) y el sistema no lo sugiere como compliance. Lo cubren la sugerencia automática, la lista de documentos que el evaluador ve antes de autorizar y, en la spec de la segunda pasada, la exclusión de documentos tributarios, previsionales o de sanciones.
- Revertir: restaurar la regla desde el historial (`puerta-v1`).
