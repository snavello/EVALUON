# ADR-0088 · La clase de aplicación del requisito: columna propia en la matriz y una pasada propia que la propone

Estado: aceptado · Fecha: 2026-12-06 · Decidió: Coordinador, dentro del plan de la feature 028, aprobado por adelantado por el responsable («ya te di todas las indicaciones, no me pidas mas autorizaciones para seguir adelante ni para desplegar»); desarrolla una decisión suya del ADR-0084

## Contexto

REQ-206 pide que cada requisito de la matriz lleve su clase: obligatorio para todos, condicional (y de qué depende), posterior a la adjudicación o de la Administración. Las dos últimas no se evalúan contra la oferta. Hoy `Requirement.category` ya significa otra cosa (formal, económico, técnico: `RequirementClass`), `Requirement.proposed["opcion"]` guarda solo la opción de una lista cerrada que propone la extracción (`extraction.OPTIONS`), y los requisitos de la Administración o de la ejecución del contrato se descartan en el filtro (`filter.py`, motivos `obligacion_organismo`, `ejecucion_contrato`, `derecho_posterior`) cuando el filtro los ve. Una matriz validada no se puede modificar (triggers de `tenders/migrations/0002_triggers.py`); una versión nueva copia los requisitos (`validation._copy`).

## Alternativas

### A. Dos columnas en `tenders_requirement` y una pasada propia (propuesta)
`applicability` (cuatro valores, por omisión «obligatorio para todos») y `depends_on` (el fragmento literal del pliego que pone la condición). Una pasada nueva de la propuesta (`PassName.CLASIFICACION`, instrucción `matriz-clasificacion-v1`) la propone después del filtro y la guarda con la copia en `proposed`. La Comisión la corrige con `review.correct`, que ya registra antes y después en el historial. Se gana: consulta simple, restricción de valores en la base, historial y copia entre versiones sin código especial; las matrices anteriores quedan «obligatorio para todos» por el valor por omisión, sin tocar filas validadas. Se pierde: una migración (columna con valor por omisión, sin UPDATE de filas, así que los triggers no intervienen: `[A CONFIRMAR]` con un test sobre una versión validada) y una pasada más, corta, por propuesta.

### B. Guardarla solo en el JSON `proposed`
Sin migración. Se pierde: `proposed` es la copia de lo propuesto y «no cambia» (modelo); la corrección de la Comisión no tendría dónde guardarse.

### C. Pedirla dentro de la extracción (`matriz-extraccion-v14`)
Un campo más por requisito. Se gana: ningún pedido nuevo. Se pierde: la extracción y la unión de filas se reescriben (riesgo para la lista presente de la matriz, medida en 016), la instrucción está en su tope de largo (ADR-0070) y las filas que llegan por circular, por agregado manual o por completitud no pasan por ella.

## Decisión (propuesta)

A. La pasada corre sobre los requisitos formales y económicos firmes y sugeridos; las filas técnicas y las que entran por circular, por agregado manual o devueltas quedan «obligatorio para todos». Una fila que la extracción marcó con `opcion` queda «condicional» por regla, no por el modelo. El texto de `depends_on` solo se acepta si es un tramo literal de la cita de la fila (misma regla de citas de la matriz). Los requisitos que el filtro descarta siguen en la lista de descartes: la clase se propone para lo que llega a la matriz.

## Consecuencias

- Más fácil: la evaluación decide qué evaluar mirando una columna; el Cuadro no cambia sus cuentas porque las filas no evaluables no se piden.
- Más difícil: toda matriz nueva paga una pasada; la clase propuesta puede estar mal y hay que mirarla en la validación (una vez por pliego).
- Revertir: apagar la pasada y volver a leer `opcion`; las columnas quedan con su valor por omisión.
