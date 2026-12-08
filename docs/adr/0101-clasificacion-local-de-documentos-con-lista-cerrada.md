# ADR-0101 · Clasificación local de los documentos de la oferta en una lista cerrada, con una segunda lectura de control

Estado: aceptado · Fecha: 2026-12-08 · Decidió: responsable del proyecto («Apruebo el plan» de la feature 030)

## Contexto

La spec 030 (REQ-217, pregunta 5 resuelta) pide que el sistema reconozca, con su lectura local, los archivos de la oferta que nunca salen: cumplimiento tributario, previsional, de sanciones y documentos de identidad de personas. Cada archivo se ubica en una lista cerrada (tributario, previsional, sanciones, identidad u otro); ante la duda no sale; el evaluador puede quitar más archivos y no puede volver a incluir uno excluido.

Hoy el sistema solo reconoce la hoja de compliance (tipo fijado por una persona) y sugiere «compliance» a un informe de consultas con reglas sobre el texto (`offers/suggestions.py`: marcas y un estado de consulta; no ve identidad ni los otros tres de manera general). Esa sugerencia no alcanza para identidad ni para constancias sueltas.

Dos reglas del proyecto condicionan la solución. El ADR-0095 (punto 2) prohíbe decidir un resultado con listas de palabras aplicadas a lo que el modelo escribe en texto libre: se decide con campos cerrados y una segunda lectura como barrera cuando el resultado es el que deja pasar. La constitución (P4) pone la barrera sobre lo que sale, así que el error caro es dejar salir un documento de esas clases, no excluir uno de más.

## Alternativas

### A. El modelo local clasifica por ventanas de páginas con un campo cerrado, y una segunda lectura de control debe confirmar «otro» (propuesta)

Cada documento con lectura se parte en ventanas de páginas leídas. Por cada ventana, un primer pedido devuelve `clase` (una de cinco). Un segundo pedido, con otra pregunta, devuelve por cada una de las cuatro clases excluidas `si`, `no` o `no_se`. El documento es «otro» solo si todas las ventanas dieron `otro` en la primera lectura y `no` a las cuatro en la segunda. Cualquier otra cosa (una clase excluida, un `si`, un `no_se`, una respuesta inválida o cortada, un pedido que no respondió) lo deja como «dudoso» y no sale. La clasificación se guarda por lectura, con su instrucción y su modelo.

Se gana: sigue la regla del ADR-0095; la barrera cubre el error caro; revisa todo el texto que saldría, no solo la primera página (un archivo largo puede traer una constancia en el medio). Se pierde: tiempo de GPU local (dos pedidos por ventana) que compite con las evaluaciones; excluye de más (un contrato que cita una deuda puede quedar dudoso), lo que la pantalla muestra con su motivo.

### B. Una sola lectura del modelo local, sobre la primera página

Se gana: rápida y barata. Se pierde: no hay barrera, y un documento tributario pegado en el medio de un archivo grande sale. Contradice «ante la duda, no sale».

### C. Reglas sobre el texto del documento, como las de `suggestions.py`

Se gana: corre en CPU, es determinista, no usa la GPU y no depende del modelo. Se pierde: la identidad y las constancias escaneadas tienen poco texto y variado; una regla que no encuentra su marca deja salir el documento (error en el sentido caro), y las marcas se escribirían sin una medición detrás. Sirve como ayuda, no como barrera.

### D. No clasificar; que el evaluador excluya a mano lo que no debe salir

Se gana: nada que desarrollar. Se pierde: el responsable decidió que lo reconoce el sistema; un descuido de una persona deja salir el archivo. Descartada por la spec.

## Decisión

La alternativa **A**.

1. Lista cerrada: `tributario`, `previsional`, `sanciones`, `identidad`, `otro` y, como resultado del sistema, `dudoso`. Solo `otro` puede salir.
2. Dos instrucciones nuevas con versión y huella, con esquema cerrado y sin ejemplos (ADR-0070): `clase-documento-v1` y `clase-documento-control-v1`, en `evaluon/offers/prompts/`.
3. Corre en el `worker` (IA local), como un pedido de la cola (`classify_documents`) que el evaluador dispara desde la pantalla al revisar qué saldría; no corre al cargar ni al evaluar. Lo ya clasificado para la misma lectura y la misma versión de instrucción no se repite.
4. Un documento sin lectura, o cuya lectura cambió después de clasificarlo, no tiene clase vigente: no sale.
5. La puerta (ADR-0100, regla 5) vuelve a comprobar la clase de cada archivo al armar cada pedido; no confía en la lista que mostró la pantalla.
6. Las páginas que el sistema no pudo leer no se clasifican: tampoco salen como texto (el pedido las marca «no se pudo leer»).
7. Medición: la calidad de la clasificación se mide en el corte vertical con documentos inventados de las cuatro clases y con falsos «otro» como único conteo que importa (umbral: 0 documentos de las cuatro clases clasificados «otro»). Un documento «dudoso» de más no es un error.

## Consecuencias

- Más fácil: explicarle al evaluador por qué un archivo no sale (la pantalla dice la clase o que no se pudo decir); medir una sola cifra de seguridad.
- Más difícil: tiempo de GPU local por procedimiento (se mide en el corte vertical); dos instrucciones nuevas que revisar (`revision-instrucciones.md` de la feature).
- Para revertir: sin clasificación vigente ningún archivo sale, así que quitarla equivale a apagar la función (`EXTERNAL_STAGE_RELECTURA=local`).
