# Spec 025 · Por hacer: un solo nombre y un solo número

Estado: aprobada · Fecha: 2026-12-04 · Aprobó: responsable del proyecto (2026-12-04, «Sí, liviano», a la pregunta «¿Desarrollo la estructura "Por hacer" del prototipo por el carril liviano?», sobre el prototipo en pantalla) · Carril: liviano (ADR-0081, elegido por el responsable el 2026-12-04)

> La spec dice qué se necesita y por qué. Cada duda se marca `[A ACLARAR: pregunta concreta]`.

## Problema

Lo que falta hacer en la evaluación se nombra y se cuenta distinto en cada pantalla. El responsable, el 2026-12-04, literal: «No se entiende claramente aun […] que significan por que decimos pares abiertos? en otro preguntas a la comision? […] La estructura de las cosas por hacer deben ser claras, llamarlas de la misma manera, ser coherentes claros evitar contradicciones y duplicidades».

Relevado en la segunda demo con el caso 00 (32 requisitos, 3 ofertas evaluadas):

| Hoy dice | Dónde | Qué cuenta en realidad |
|---|---|---|
| Pares abiertos 53 | Propuesta del sistema | 52 sin decidir más 1 ya confirmado como no determinado |
| No determinados 47 | Propuesta del sistema | 28 sin decidir, 1 confirmado y 18 que esperan el informe técnico |
| No determinado 29 «requisitos» | Mosaico | No son requisitos: 28 sin decidir y 1 confirmado |
| 29 a decidir | Mapa del proceso, paso 4 | Los mismos 29; uno ya está decidido |
| 31 puntos no determinados | Mapa del proceso, paso 6 | 28 no determinados más 3 «no aplica» |
| 34 pares por decidir | Pendientes | Lo que la Comisión todavía no decidió |
| 40 preguntas abiertas | Pendientes y mapa | 17 de puntos sin decidir y 23 de puntos que la Comisión ya decidió |
| 52 por resolver | Mosaico de preguntas | Las 40 preguntas más 12 subsanaciones |
| Pendientes 77 | Mosaico y menú | 34 + 40 + 3: cuenta dos veces los 17 puntos con pregunta y no cuenta las subsanaciones |

## Qué se necesita

El responsable vio un prototipo en pantalla con los datos del caso 00 y lo aprobó. Los requisitos lo describen.

- **REQ-187 · Una palabra para la unidad: «punto».** Un punto es un requisito mirado en una oferta. Todo lo que ve quien usa el sistema dice «punto» y «puntos»; «par», «pares» y «par requisito-oferta» dejan de aparecer. Donde se muestra un total de puntos se dice de dónde sale (requisitos × ofertas evaluadas).

- **REQ-188 · Cada cosa tiene un solo nombre.** El resultado de un punto se llama igual en todas las pantallas: «Cumple», «No cumple», «No determinado», «No aplica», «Espera el informe técnico» y «Sin resultado». Lo que la Comisión todavía no confirmó, corrigió ni rechazó es un «punto por decidir»; lo demás es un «punto decidido». Lo que falta hacer en la evaluación se llama «Por hacer» y tiene tres clases: «Puntos por decidir», «Informes técnicos por cargar» y «Observaciones por decidir».

- **REQ-189 · Cada cosa tiene un solo número.** Las cuentas salen de una única definición y dan lo mismo en los mosaicos de «Evaluación y dictamen», en su lista «Por hacer», en el contador del menú, en la portada del procedimiento, en el mapa del proceso (pasos 4 y 6 y «Qué se puede hacer ahora»), en el Cuadro de cumplimiento y en el resumen de «Propuesta del sistema». Un punto por decidir se cuenta una vez. Un punto que espera el informe técnico no es un punto por decidir: se resuelve con ese informe.

- **REQ-190 · La pregunta y la subsanación son parte de su punto.** Una pregunta del sistema a la Comisión y un pedido de subsanación por decidir pertenecen a un punto y se cuentan con él, no aparte. Las preguntas y subsanaciones de un punto que la Comisión ya decidió dejan de contar como pendientes; siguen a la vista en ese punto, con sus acciones.

- **REQ-191 · Una sola lista «Por hacer», con una sola ficha.** En «Evaluación y dictamen», la lista «Por hacer» muestra las tres clases con su cuenta. Cada punto por decidir se ve con la misma ficha: encabezado (oferta, oferente, requisito y estado), «El pliego pide», «La oferta dice», «El sistema propone», lo que el sistema pregunta o necesita si lo hay, y «Decide la Comisión» con sus acciones (confirmar, corregir, rechazar; responder la pregunta; pedir o no pedir la subsanación). La lista de preguntas deja de ser un bloque y un mosaico aparte. Nada de lo que hoy se puede hacer deja de poder hacerse.

## Los nombres y los números (caso 00, criterio de aceptación)

| Qué | Nombre | Caso 00 |
|---|---|---|
| Unidad | puntos (32 requisitos × 3 ofertas) | 96 |
| Resultado | Cumple | 36 |
| Resultado | No cumple (incluye «no se encontró el documento») | 1 |
| Resultado | No determinado | 29 |
| Resultado | No aplica | 12 |
| Resultado | Espera el informe técnico | 18 |
| Decisión | Puntos decididos, de los que no esperan el informe | 44 de 78 |
| Por hacer | Puntos por decidir | 34 |
| — | de ellos, no determinados | 28 |
| — | de los no determinados, con una pregunta del sistema | 17 |
| — | de los no determinados, con una subsanación por decidir | 11 |
| — | «cumple» sin confirmar | 3 |
| — | «no aplica» sin confirmar | 3 |
| Por hacer | Informes técnicos por cargar (ofertas) | 3 |
| Por hacer | Observaciones por decidir | 0 |
| Por hacer | Total | 37 |
| Ya no cuentan | Preguntas de puntos ya decididos | 23 |
| Ya no cuentan | Subsanaciones de puntos ya decididos | 1 |

Textos que fija la spec:

| Dónde | Antes | Ahora |
|---|---|---|
| Mosaico y lista (todas las secciones) | Pendientes de decidir | Por hacer |
| Resumen de «Propuesta del sistema» | Requisitos 32 · Ofertas 3 · Pares abiertos 53 · No determinados 47 | Requisitos 32 · Ofertas 3 · Puntos 96 · Por decidir 34 |
| Mosaicos «No cumple» y «No determinado» | N requisitos · «Pares requisito-oferta que…» | N puntos · «Puntos que…» |
| Mapa, paso 4 | 36 cumplen · 1 no · 29 a decidir · 18 esperan informe | 36 cumplen · 1 no cumple · 29 no determinados · 12 no aplican · 18 esperan el informe técnico |
| Mapa, paso 6 | 44 de 78 puntos decididos | igual |
| «Qué se puede hacer ahora» | Contestar 40 preguntas · Decidir 31 puntos no determinados · Confirmar 3 propuestas «cumple» | Decidir 34 puntos |
| «Qué hay y qué falta» | Falta decidir: 34 pares por decidir; 40 preguntas abiertas; 3 ofertas sin informe técnico | Por hacer: 34 puntos por decidir; 3 informes técnicos por cargar |
| Cuadro, celda sin determinar | A decidir | No determinado, con «por decidir» debajo si la Comisión no lo decidió |
| Cuadro, filtros | Con algo pendiente · A decidir · Esperan informe técnico | Con puntos por decidir · No determinados · Esperan el informe técnico |

El texto de la celda del Cuadro cambia una decisión anterior del responsable (los seis textos de la celda): «A decidir» pasa a «No determinado» para que el resultado se llame igual en todas las pantallas.

## Fuera de alcance

- Qué evalúa el sistema, qué preguntas genera y su texto, las instrucciones al modelo, el esquema y los registros guardados.
- Cerrar o borrar preguntas: siguen guardadas y abiertas; solo cambia si cuentan como pendientes.
- Las cuentas de las otras secciones (procedimiento, pliego, ofertas, normativas), salvo el nombre del mosaico.
- Las pantallas viejas de antes de las secciones.

## Criterios de aceptación

1. Con un procedimiento de prueba que reproduce las cuentas de la tabla de arriba (a escala), cada pantalla nombrada en REQ-189 da los mismos números para la misma cosa. Un test recorre las pantallas y los compara.
2. En el texto visible de las secciones no aparecen «par», «pares» ni «par requisito-oferta» referidos a un punto.
3. Los textos de la tabla «Textos que fija la spec» aparecen como dice la columna «Ahora».
4. Un punto con pregunta abierta cuenta una vez en «Por hacer»; la pregunta de un punto ya decidido no cuenta y se sigue viendo y pudiendo responder desde ese punto.
5. La lista «Por hacer» de «Evaluación y dictamen» muestra las tres clases con su cuenta y cada punto por decidir con la ficha de REQ-191; desde la ficha se puede confirmar, corregir, rechazar, responder la pregunta y pedir o no pedir la subsanación. El bloque y el mosaico de preguntas ya no existen como lista aparte.
6. Todas las acciones que existían siguen funcionando (responder con su alcance, evaluar de nuevo lo respondido, subsanación completa, decidir un punto, observaciones, informe técnico).
7. No hay migraciones nuevas.
8. Por cada requisito, un test falla antes del cambio y pasa después.
9. Comprobación real del Coordinador en la segunda demo, entrando por el ingreso y siguiendo el recorrido del responsable (portada, mapa, Cuadro de cumplimiento con una celda, «Evaluación y dictamen» con «Por hacer»), en los dos temas: los números de la tabla del caso 00.

## Datos involucrados

Solo material público (P4). El prototipo usa textos del caso 00 y queda fuera del repositorio; los tests usan datos inventados.

## Plan corto

Dos tareas, una después de la otra. Sin cambios en la evaluación, el esquema ni las instrucciones al modelo. Verificación liviana y una suite completa por tarea integrada.

- **T-377** (REQ-187, REQ-188, REQ-189, REQ-190): una sola definición de los nombres y las cuentas, usada por todas las pantallas; el vocabulario «punto»; los textos de la tabla.
- **T-378** (REQ-191): la lista «Por hacer» con la ficha del punto, que absorbe el bloque y el mosaico de preguntas.

## Preguntas abiertas

Ninguna.
