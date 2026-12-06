# ADR-0089 · Cumplimiento por ausencia: lo propone el modelo una vez por requisito y una revisión por oferta comprueba que nada lo contradice

Estado: aceptado · Fecha: 2026-12-06 · Decidió: Coordinador, dentro del plan de la feature 028, aprobado por adelantado por el responsable («ya te di todas las indicaciones, no me pidas mas autorizaciones para seguir adelante ni para desplegar»); desarrolla una decisión suya del ADR-0084

## Contexto

REQ-207 pide reemplazar la lista cerrada de formas del ADR-0058 (`criteria.ABSENCE_FORMS`, `criteria.absence_form`, `criteria.by_absence`) por una propuesta del modelo («este requisito se cumple por defecto, y por qué») más una revisión que compruebe que nada en la oferta lo contradice. Hoy `absence.rule` exige que la oración entera del requisito sea una de seis formas escritas (no condicionar la oferta, el plazo de mantenimiento y su prórroga), que la exigencia sea «condición», que ninguna cita ni conclusión del modelo exista, que el contraste no haya rechazado nada y que la lectura haya sido completa. Fundamento que se muestra (P3): los documentos leídos y que ninguno lo contradice. La constitución sigue pidiendo la lectura completa de la oferta (ADR-0086 propuesto, no vigente). Tiempo: no más de 50 % sobre la línea de base.

## Alternativas

### A. Propuesta una vez por requisito y revisión enfocada por oferta (propuesta)
Dos pasos. `ausencia-v1`: por requisito (no por oferta), sin documentos: dice si el requisito se cumple por defecto y cita la oración del pliego que lo hace negativo o supletorio; el sistema comprueba que la cita sea literal en el requisito. La respuesta se reutiliza entre las ofertas del pedido (como la reescritura: `ctx.rewrites`). `ausencia-revision-v1`: por oferta y solo para los puntos candidatos (sin conclusión, exigencia «condición», lectura completa), lee el primer grupo de documentos por relevancia y dice si algo contradice, con cita ubicada por el sistema. Se gana: costo bajo (la propuesta se paga una vez; la revisión es un pedido corto por candidato); las dos miradas son de preguntas distintas. Se pierde: la revisión lee lo más relevante, no toda la oferta de nuevo; la completitud de la lectura la da la lectura inicial del requisito (y sigue gobernada por la constitución).

### B. Revisión con la oferta entera por candidato
Se gana: la mirada más completa. Se pierde: un pedido de lectura completa por candidato (alrededor de 25 de cada 52 requisitos según el censo): el tiempo se acerca o pasa el tope del 50 %.

### C. Un campo «por defecto» dentro de la lectura (`evaluacion-v14`)
Se gana: ningún pedido nuevo. Se pierde: instrucción en su tope de largo, mueve todos los requisitos, y no hay segunda mirada.

## Decisión (propuesta)

A, conservando las guardas que ya tiene `absence.rule` (exigencia «condición», sin cita ni conclusión del modelo, contraste sin rechazo, lectura completa, ninguna condición con dato) y el veto de `criteria._NOT_ABSENCE` (un requisito que nombra un documento o un dato no se resuelve por ausencia: ADR-0058, aplicación del Coordinador). Cambia solo quién dice que el requisito es de ausencia: el modelo en lugar de la lista. Si la revisión encuentra un texto que lo contradice, o no responde, el punto no sale «Cumple»: queda sin determinar con la cita contradictoria si la hay. No propone «No cumple» por esa vía (umbral 2: 0 erradas). Enmienda del ADR-0058, decisión 2 y su aplicación.

## Consecuencias

- Más fácil: cubrir requisitos supletorios nuevos sin escribir otra forma.
- Más difícil: el modelo puede proponer ausencia donde el pliego pide un documento; por eso el veto y la medición (umbral 3: ningún «Cumple» por ausencia donde la respuesta conocida no es «cumple»).
- Revertir: volver la propuesta a `criteria.by_absence` (el código se conserva hasta cerrar la medición).
