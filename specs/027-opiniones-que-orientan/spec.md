# Spec 027 · Opiniones que orientan y confirmación en bloque

Estado: aprobada · Fecha: 2026-12-06 · Aprobó: responsable del proyecto (2026-12-06, «Sí, así», a la pregunta «¿Apruebo la spec de la 027 tal como se ve en el prototipo?», sobre el prototipo en pantalla) · Carril: liviano (ADR-0081, elegido por el responsable el 2026-12-06, «Sí, liviano», a la pregunta «¿La 027 va por el carril liviano, con verificación plena solo para confirmar en bloque?»)

> La spec dice qué se necesita y por qué. Cada duda se marca `[A ACLARAR: pregunta concreta]`.

## Problema

Sale del plan de mejoras de la lógica de evaluación (ADR-0084, puntos 3 y 4) y va antes que los cambios del núcleo (ADR-0085). El responsable, literal:

1. El 2026-12-05, revisando el procedimiento 9 del piloto: «otro error, dice que falta un documento y no dice cual ni a que refiere, o que deberia contener. Esto esta mal no da ninguna certeza ni orientacion al evaluador para saber si esta bien o no. No importa si esto esta en una regla, la cambiamos es ridicula».
2. El mismo día, al elegir «confirmar en bloque»: «cuando va a aplicar el cambio avisar que se aplica a X puntos y confirmar».

Lo decidido en el ADR-0084, literal:

- «Toda opinión que no afirma dice qué documento o dato falta, con su nombre; qué punto del pliego lo pide; qué debería contener; y en qué archivos se buscó. Las frases fijas no reemplazan la explicación. Una consulta externa se nombra como consulta, con su registro.»
- «Se puede confirmar varios puntos de una vez; antes de aplicar, el sistema avisa a cuántos puntos se aplica y pide confirmación. Cada punto queda registrado con quién y cuándo. La decisión sigue siendo de una persona (P3): no hay confirmación automática. No se eligió cambiar qué cuenta como "punto por decidir".»

Relevado en el procedimiento 9 del piloto (evaluación del 2026-12-05, 52 requisitos, 3 ofertas): 108 puntos no afirman (70 «No encontrado en la oferta», 26 «Evidencia insuficiente en la oferta», 12 «Se resuelve con un documento que falta»); 138 puntos esperan una decisión de a uno, y 30 de ellos son «Cumple» que el sistema propone con una cita. Donde un control reemplazó la explicación por una frase fija, lo que la lectura encontró para cada condición quedó guardado y hoy se ve aparte, al final del porqué.

## Qué se necesita

El responsable vio un prototipo en pantalla con cinco puntos reales de ese procedimiento, la consulta externa en el Cuadro y la confirmación en bloque. Los requisitos lo describen.

- **REQ-199 · La opinión que no afirma dice qué falta.** En todo punto «No encontrado en la oferta» o «Evidencia insuficiente en la oferta», la opinión del sistema tiene, en este orden: «El pliego pide» (el punto y su oración), «Qué falta», «Qué encontró en la oferta», «Dónde se buscó» y «Qué le pregunta a la Comisión». «Qué falta» nombra cada condición del requisito que no se dio por cumplida, con las palabras del pliego; dice si no consta en la oferta o si lo que se encontró no alcanza; y agrega lo que la lectura encontró para esa condición. Cuando la revisión no sostuvo una primera conclusión, dice qué concluyó la primera lectura y qué observó la revisión. Reemplaza, para estos puntos, las filas «Por qué» y «Con qué evidencia» de REQ-195.

- **REQ-200 · La frase del resultado nombra lo que falta.** Al lado del nombre del resultado se dice el punto del pliego y, cuando el requisito lo nombra en pocas palabras, el documento o el dato entre comillas («falta «Declaración Jurada de Intereses» · punto 7.5.3 del pliego»). Una página que no se pudo leer se nombra con su archivo. «Falta el documento que pide el pliego», sin decir cuál, deja de aparecer.

- **REQ-201 · Dónde se buscó, siempre.** Toda opinión que no afirma dice en qué archivos de la oferta se buscó, también cuando encontró un texto: hasta cinco archivos, por su nombre y con sus páginas; con más, la cantidad y la lista plegada. Lo que no se pudo leer va primero, con el archivo, la página y el enlace al original.

- **REQ-202 · Las frases fijas no reemplazan lo que encontró la lectura.** Donde un control dejó una frase fija como explicación, la opinión muestra lo que la lectura encontró para cada condición. La explicación completa queda a un clic, plegada. Lo guardado no cambia.

- **REQ-203 · La consulta externa se llama por su nombre.** «Se resuelve con un documento que falta» pasa a «Se resuelve con una consulta externa», seguido del registro cuando el sistema lo conoce («al Registro de Proveedores»). En la opinión, «Qué falta» es la hoja de compliance de esa oferta con el resultado de esa consulta, y «Dónde se busca» dice que no sale de los archivos de la oferta. El nombre cambia en todo lo que ve quien usa las secciones: celdas del Cuadro (con el registro debajo), filtros, mosaicos, «Por hacer», el mapa del proceso, la portada y las cuentas («N se resuelven con una consulta externa»). Modifica el tercer nombre de REQ-198 y del ADR-0083.

- **REQ-204 · Confirmar en bloque.** En el Cuadro de cumplimiento, una acción por oferta para los puntos que el sistema propone «Cumple» o «No aplica» con fundamento (una cita de la oferta, un dato del Portal o una regla que dice en qué se apoya) y que todavía no tienen decisión. Abre la lista de esos puntos (el requisito con su punto del pliego, la opinión, el fundamento con su archivo y su página, y el enlace al punto), dice «Se aplica a N puntos», deja destildar los que se quieran mirar aparte y pide la confirmación. Al confirmar, cada punto queda registrado como una confirmación propia, con quién y cuándo, igual que si se hubiera confirmado de a uno; después se puede corregir. Solo la puede usar quien hoy puede confirmar un punto. El sistema no confirma nada sin esa acción (P3). Al terminar dice cuántos puntos se confirmaron, quién y cuándo, y las cuentas cambian en todas las pantallas.

## Fuera de alcance

- Qué resultado y qué motivo asigna el sistema, las instrucciones al modelo, el esquema y los registros guardados. Sin migraciones. Si para nombrar lo que falta hiciera falta tocar algo de eso, se frena y se vuelve a preguntar el carril (ADR-0081).
- Lo que resuelve el núcleo en la feature 028: el «no aplica» fundado, el cumplimiento por ausencia y la página ilegible acotada a lo que podía responder. Esta feature no cambia ningún resultado: hace que se vea qué falta y dónde se buscó.
- Qué cuenta como «punto por decidir»: el responsable no eligió cambiarlo.
- Los archivos que se exportan y las pantallas viejas de antes de las secciones.

## Criterios de aceptación

Medidos por el Coordinador sobre el procedimiento 9 del piloto, solo leyendo, con el código de la rama; los tests usan datos inventados.

1. De los 108 puntos que no afirman, 0 opiniones sin «Qué falta» y sin «Dónde se buscó» (o «Dónde se busca», en las consultas externas).
2. 0 opiniones cuyo «Qué falta» sea solo una frase fija cuando el resultado guardado trae lo que la lectura encontró por condición.
3. «Falta el documento que pide el pliego» y «Se resuelve con un documento que falta» aparecen 0 veces en el texto visible de las secciones. De los 12 puntos de consulta externa, los 9 que tienen el registro guardado lo nombran.
4. El mismo nombre en la celda del Cuadro, el panel, la página del punto, «Por hacer», los filtros y las cuentas (REQ-197).
5. Confirmar en bloque, con datos inventados: confirmar N puntos deja exactamente N decisiones, cada una con su usuario y su hora, iguales a las de confirmar de a uno; un usuario sin permiso para confirmar no puede; el aviso dice N antes de aplicar; un punto destildado no se confirma; no se ofrecen los puntos ya decididos ni los que no tienen fundamento.
6. En el procedimiento 9, solo leyendo: la acción ofrece 8, 9 y 13 puntos para las ofertas 1, 2 y 3.
7. Todas las acciones que existían siguen funcionando. Sin migraciones nuevas.
8. Por cada requisito, un test falla antes del cambio y pasa después.
9. Comprobación del Coordinador siguiendo el recorrido del responsable (ingreso, procedimiento, Cuadro, una celda, «Evaluación y dictamen»), en los dos temas, leyendo los cinco puntos del prototipo.

## Datos involucrados

Solo material público (P4). El prototipo usa textos del caso y queda fuera del repositorio; los tests usan datos inventados.

## Plan corto

Dos tareas, una después de la otra. Sin cambios en la evaluación, el esquema ni las instrucciones al modelo. Un pull request por el lote y una suite completa al cierre.

- **T-382** (REQ-199, REQ-200, REQ-201, REQ-202, REQ-203): la opinión que dice qué falta, qué encontró y dónde se buscó, y la consulta externa por su nombre en todas las pantallas. Verificación liviana.
- **T-383** (REQ-204): confirmar en bloque en el Cuadro de cumplimiento. Verificación plena: registra decisiones de la Comisión.

## Preguntas abiertas

Ninguna.
