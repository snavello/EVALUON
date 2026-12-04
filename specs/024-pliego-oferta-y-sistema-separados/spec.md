# Spec 024 · Pliego, oferta y sistema, separados a la vista

Estado: aprobada · Fecha: 2026-12-03 · Aprobó: responsable del proyecto (2026-12-03, «Sí, liviano», a la pregunta «¿Desarrollo este diseño por el carril liviano?», sobre el prototipo en pantalla) · Carril: liviano (ADR-0081, elegido por el responsable el 2026-12-03) · Enmienda: 2026-12-04, REQ-185 y REQ-186, pedida por el responsable

> La spec dice qué se necesita y por qué. Cada duda se marca `[A ACLARAR: pregunta concreta]`.

## Problema

En «Evaluación y dictamen», el bloque «Preguntas a la Comisión y pedidos de subsanación» muestra cada pregunta como un solo párrafo en la columna Asunto. Ese párrafo junta cuatro cosas distintas, una detrás de la otra y con la misma letra: la cita del pliego, la conclusión del sistema, el texto de la oferta y la pregunta a la Comisión. Debajo, la misma fila repite el punto del pliego y las citas de la oferta. Quien evalúa tiene que leer todo para saber qué dice cada fuente y qué es opinión del sistema.

Medido en la segunda demo con el caso 00 evaluado (2026-12-03): 53 filas, 2.164 caracteres por fila en promedio y 6.586 en la más larga.

El pedido del responsable, literal (2026-12-03): «En las preguntas y temas por decidir son parrafos largos entre lo que dice la norma o pliego, lo que dice la oferta y la "opinion o sugerencia del sistema. Busca una manera de exponer de manera correcta clara y diferenciada estos conceptos, podes usar marcadores, colores, iconos o lo que te parezca mejor pero asi es un muy complejo».

La misma mezcla aparece, en menor medida, en otros dos lugares de la sección donde la Comisión decide: el detalle de cada requisito en «Propuesta del sistema, requisito por requisito» (la explicación del sistema, las condiciones y las citas de la oferta van en una misma lista) y el fundamento de cada fila de «Descartes propuestos» (requisito, texto de la oferta, dato del Portal y consecuencia en un mismo renglón).

## Qué se necesita

El responsable vio un prototipo en pantalla con cinco casos reales del caso 00 (una pregunta con citas de la oferta, una sin texto de la oferta, una con datos del Portal, una respondida y una subsanación por decidir) y lo aprobó. Los requisitos describen ese prototipo.

- **REQ-181 · Cada pregunta o pedido es una ficha con sus partes separadas.** En «Preguntas a la Comisión y pedidos de subsanación», cada pregunta y cada pedido de subsanación se muestra como una ficha con, en este orden: un encabezado (si es pregunta o subsanación, la oferta con su oferente, el requisito y el estado); la pregunta a la Comisión como título, bajo el rótulo «Se le pregunta a la Comisión» (en una subsanación, qué falta y la decisión que se pide, bajo «Decide la Comisión»); tres partes rotuladas «El pliego pide», «La oferta dice» y «El sistema propone»; y al pie, la respuesta registrada y las acciones. El párrafo único deja de mostrarse: dentro de una ficha, ningún texto del pliego, de la oferta ni del sistema aparece dos veces.

- **REQ-182 · Las tres partes se distinguen sin depender del color.** Cada parte lleva su rótulo escrito, su ícono y una forma de caja propia: el pliego, rótulo lleno y caja gris; la oferta, rótulo con borde y caja blanca con borde; el sistema, rótulo y caja de borde punteado, teñida con el color del resultado que propone. La parte del sistema dice siempre que no es texto del pliego ni de la oferta y que decide la Comisión (P3). Al comienzo del bloque, una leyenda nombra las tres marcas. Vale en los dos temas, con el contraste que exige la guía visual y sin colores nuevos.

- **REQ-183 · Nada se pierde y lo largo se pliega.** Todo lo que hoy muestra cada fila sigue en su ficha: el punto completo del pliego, cada cita de la oferta con su documento, su página y el enlace al original, la marca de lectura por visión, los datos del Portal con su fuente y la fecha en que se tomaron, los documentos leídos cuando no hay cita, el motivo, la respuesta registrada con quién y cuándo, y todas las acciones. La parte del sistema muestra el resultado propuesto, el motivo con su nombre (no con su código) y la explicación completa del resultado que originó la pregunta o el pedido. La lista de documentos leídos, y los datos del Portal que pasen de tres, quedan plegados con su cantidad a la vista. A 1280 de ancho o más, el pliego y la oferta van lado a lado; en pantallas angostas, uno debajo del otro. La página nunca se desplaza hacia el costado (REQ-180 sigue valiendo).

- **REQ-184 · Las mismas marcas donde la Comisión decide.** En el detalle de cada requisito de «Propuesta del sistema, requisito por requisito» y en el fundamento de cada fila de «Descartes propuestos», lo que pide el pliego, lo que dice la oferta y lo que propone el sistema llevan los mismos rótulos, íconos y formas de REQ-182. No cambia qué se muestra ni qué se puede hacer en esos dos bloques.

## Fuera de alcance

- Qué preguntas se generan, su texto, su estado y las acciones disponibles. El título de la ficha es la pregunta tal como la arma el sistema; acortarla o reescribirla toca el núcleo y es otra decisión.
- El texto guardado de cada pregunta: no cambia, y las pantallas viejas lo siguen mostrando entero.
- Lógica de evaluación, datos, esquema, instrucciones al modelo y seguridad.
- Agrupar las preguntas por requisito o por oferta, y filtros nuevos.
- El panel de pendientes y las demás pantallas. (El detalle del par estaba fuera de alcance; la enmienda del 2026-12-04 lo incluye.)

## Criterios de aceptación

1. En el bloque de preguntas, cada ficha tiene los tres rótulos una sola vez, la pregunta como título y ninguna de las frases de unión del párrafo viejo («Conclusión del sistema:», «Texto de la oferta:»).
2. Una pregunta con citas, una sin texto de la oferta, una con más de tres datos del Portal, una respondida y una subsanación por decidir se ven como en el prototipo aprobado.
3. Lo que lista REQ-183 sigue presente en la página, y las anclas de cada pregunta y de cada pedido no cambian.
4. Todas las acciones del bloque siguen funcionando: los tests que ya existen pasan, ajustados solo en cómo buscan el contenido.
5. A 1280 y a 860 de ancho, la página no es más ancha que la pantalla.
6. Los rótulos y las cajas cumplen el contraste de la guía visual en los dos temas; no se agrega ningún color.
7. En propuesta y en descartes aparecen los mismos tres rótulos, y sus tests siguen pasando.
8. Por cada requisito, un test falla antes del cambio y pasa después.
9. Comprobación real del Coordinador: capturas de los tres bloques en la segunda demo (caso 00), en los dos temas.

## Datos involucrados

Solo material público (P4). El prototipo usa textos del caso 00 y queda fuera del repositorio; los tests usan datos inventados.

## Plan corto

Dos tareas, una después de la otra. Solo plantillas, hojas de estilo y los campos de presentación de los temas; sin cambios en datos, lógica ni esquema. Verificación liviana y una sola suite completa al cierre del lote.

- **T-372** (REQ-181, REQ-182, REQ-183): la ficha de preguntas y pedidos de subsanación, y las piezas compartidas de las tres marcas (rótulos, íconos y cajas).
- **T-373** (REQ-184): las tres marcas en el detalle de la propuesta y en el fundamento de los descartes, con las piezas de T-372.

## Enmienda del 2026-12-04

Dos pedidos del responsable después del primer despliegue.

**El panel del par.** La 024 dejó fuera de alcance «el detalle del par», y esa fue una mala decisión del Coordinador: el panel del par es lo que se abre al tocar una celda del Cuadro de cumplimiento, que es la pantalla con la que la Comisión recorre la evaluación. Ahí la pregunta sigue saliendo como el párrafo único que junta pliego, conclusión del sistema, texto de la oferta y pregunta. El responsable lo vio al presentar el sistema el 2026-12-04, literal: «no aplicaste los cambios y la presentacion se vio como el orto las preguntas».

**El nombre.** El responsable, el 2026-12-03, literal: «no lo llames descartes, llamalo observaciones.» Y sobre el alcance, el 2026-12-04, a la pregunta «¿Cambio "descarte" por "observación" en todo lo que se ve de ese bloque?»: «Sí, todo lo visible».

- **REQ-185 · El panel del par separa las mismas partes.** En el par oferta × requisito, tanto en el panel del Cuadro de cumplimiento como en la página del par, la pregunta abierta a la Comisión se muestra sola, bajo el rótulo «Se le pregunta a la Comisión», con su nota si la tiene y un enlace para responderla; el párrafo único deja de mostrarse. Lo que exige el pliego, lo que presentó la oferta y la propuesta del sistema llevan los rótulos, íconos y cajas de REQ-182 («El pliego pide», «La oferta dice», «El sistema propone»); la caja del sistema nombra el resultado propuesto con su ícono y su motivo. No cambia qué más se muestra ni qué se puede hacer. Ninguna pantalla de las secciones muestra el texto guardado de la pregunta entero.

- **REQ-186 · Las observaciones.** Lo que la pantalla llamaba «descarte» de una oferta o de un renglón se llama «observación» en todo lo que ve quien usa el sistema: el título del bloque y de su mosaico («Observaciones»), la columna, los estados, los botones, los avisos, los pendientes, el mapa del proceso y el orden económico. La tabla de abajo fija los textos. No cambia qué hace el sistema: una oferta o un renglón con la observación confirmada sigue sin entrar al orden económico. No alcanza a los otros usos de la palabra (descartar una subida, una lectura, un borrador o una versión de la matriz; filas o líneas descartadas por el sistema), ni a los nombres internos, las direcciones, las anclas ni los registros ya guardados.

| Antes | Ahora |
|---|---|
| Descartes propuestos (bloque y mosaico) | Observaciones |
| N por decidir · N decididos | N por decidir · N decididas |
| Descarte (columna) | Observación |
| Descarte propuesto, sin decidir | Observación propuesta, sin decidir |
| Descarte propuesto del renglón N, sin decidir | Observación propuesta del renglón N, sin decidir |
| Descarte rechazado por la Comisión | Observación rechazada por la Comisión |
| Descartada / Renglón N descartado (estado con la decisión confirmada) | Observación confirmada / Renglón N con observación confirmada |
| (descartada), en el orden económico | (con observación confirmada) |
| Confirmar el descarte / Rechazar el descarte | Confirmar la observación / Rechazar la observación |
| El sistema no propone descartar ninguna oferta ni renglón. | El sistema no tiene observaciones sobre ninguna oferta ni renglón. |
| se propone descartar la oferta entera / un renglón | observación sobre la oferta entera / sobre el renglón N |
| una oferta con descarte confirmado figura como descartada y no se ordena | una oferta con la observación confirmada no se ordena |
| Ofertas no descartadas | Ofertas sin observación confirmada |
| descartes propuestos por decidir (pendientes y mapa) | observaciones por decidir |

Lo que la tabla no nombra sigue el mismo criterio: el sistema «observa» y no «propone descartar»; lo confirmado es una «observación confirmada».

### Criterios de aceptación de la enmienda

10. En el panel de una celda del Cuadro con pregunta abierta, y en la página del par, no aparecen «Conclusión del sistema:» ni «Texto de la oferta:»; la pregunta figura una vez, bajo su rótulo, y están los tres rótulos de REQ-182.
11. Todo lo que el panel mostraba antes (estado, punto del pliego, citas con su página, lectura por visión, datos del Portal, normativa y respuestas, explicación, condiciones, acciones e historial) sigue presente, y sus acciones funcionan.
12. En las pantallas de las secciones no queda la palabra «descarte» ni sus formas para una oferta o un renglón; los otros usos no cambian.
13. No hay migraciones nuevas.
14. Comprobación real del Coordinador: el panel de una celda del Cuadro con pregunta abierta, en la segunda demo, entrando por el ingreso, a 1280 de ancho y en los dos temas; y el bloque de observaciones con datos inventados.

### Plan corto de la enmienda

- **T-375** (REQ-185): el panel del par y la página del par.
- **T-376** (REQ-186): los rótulos de las observaciones.

## Preguntas abiertas

Ninguna.
