# Spec 026 · La opinión del sistema, fundada y primero

Estado: aprobada · Fecha: 2026-12-05 · Aprobó: responsable del proyecto (2026-12-05, «Sí, liviano», a la pregunta «¿Desarrollo el prototipo así, por el carril liviano?», sobre el prototipo en pantalla) · Carril: liviano (ADR-0081, elegido por el responsable el 2026-12-05)

> La spec dice qué se necesita y por qué. Cada duda se marca `[A ACLARAR: pregunta concreta]`.

## Problema

El responsable revisó el procedimiento 9 del piloto el 2026-12-05 y escribió, literal:

1. «esto es lo que se dice 4. "se deberá adjuntar electrónicamente en el sistema" sin mas no dice que archivo.»
2. «cuando dice se leyo en todos los caso pareceiran ser nombres de archivos, pero no se especifica, se debiera decir se leyero x y z archivos y no se encontro o esto se encontro en el archivo h de la oferta.»
3. «El sistema propone cumple. Es una propuesta: decide la Comisión." esto lo repite muchas veces, se dice una sola vez.»
4. «La opinion del sistema tiene que ser clara opinino esto, por esta razon y con esta evidencia. luego si se puede poner lo que dice la el pliego y la oferta pura. Es decir el valor agregado es una opinion fundada y explicada no solo exponer pliego y oferta.»
5. «El sistema propone no determinado (lectura incompleta). que es lectura incompleta se lee o no, podria ser que no encontro o no pudo decidir con lo que encontro pero lectura incompleta no es claro»
6. «en este caso en el tablero dice no cumple y cuando se ve el detalle dice esto "Oferta 2 × requisito 4 / El sistema propone no se encontró el documento. Es una propuesta: decide la Comisión. […]"»

Relevado en ese procedimiento (52 requisitos, 3 ofertas): la pantalla «Evaluación y dictamen» repite «Decide la Comisión» 405 veces en 249 fichas; 73 fichas dan como motivo «Lectura incompleta», 61 «Falta un dato», 43 «Sin corroborar», 34 «Duda», 14 «Falta la hoja de compliance» y 7 «Sin cita ubicada»; las filas del Cuadro muestran el fragmento del requisito sin la oración de la que sale; el Cuadro llama «No cumple» a lo que el detalle llama «no se encontró el documento».

## Qué se necesita

El responsable vio un prototipo en pantalla con tres puntos reales de ese procedimiento. Los requisitos lo describen.

- **REQ-192 · El requisito se lee entero.** Donde se nombra un requisito (las filas del Cuadro de cumplimiento, el encabezado de un punto, «Propuesta del sistema», «Por hacer», «Observaciones») se muestra la oración completa del pliego de la que sale, con el número del punto del pliego, y dentro de ella resaltada la parte que es el requisito. Nunca el fragmento solo.

- **REQ-193 · Lo leído se dice con archivos.** Cuando el sistema encontró un texto: «En el archivo «nombre» de la oferta, página N», la cita y el enlace al original. Cuando no encontró: «Se leyeron N archivos de la oferta y en ninguno se encontró», con la lista de los archivos por su nombre, plegada. Lo que no se pudo leer: «Quedó sin leer: la página N del archivo «nombre»». La frase «Se leyó: …» sin decir que son archivos deja de aparecer.

- **REQ-194 · «Decide la Comisión» se dice una vez.** Cada pantalla dice una sola vez, arriba, «Todo lo que opina el sistema es una propuesta: decide la Comisión.» Las cajas y las fichas no lo repiten. El pie de cada punto se llama «Decisión de la Comisión».

- **REQ-195 · La opinión fundada va primero.** Todo punto (en el panel del Cuadro, en su página, en «Por hacer», en «Propuesta del sistema» y en «Observaciones») abre con «Opinión del sistema», en este orden: el resultado con una frase llana que dice qué pasó; «Por qué» (la explicación); «Con qué evidencia» (la oración del pliego con su punto; el archivo, la página y la cita de la oferta, o los archivos leídos sin encontrarlo; el dato del Portal si lo hay; lo que quedó sin leer); y «Qué le pregunta a la Comisión» si hay pregunta. Después, «El texto completo del pliego y de la oferta», sin opinión. Al final, «Decisión de la Comisión» con sus acciones. El estado, el historial y la línea «Etapas fuera del equipo» van al pie.

- **REQ-196 · Los motivos se dicen en lenguaje llano.** Ninguna pantalla muestra el nombre interno de un motivo. Cada uno tiene una frase que dice qué pasó (tabla de abajo). «Lectura incompleta» deja de ser un motivo a la vista: la frase dice si no encontró o no pudo decidir, y la parte sin leer se nombra aparte con su archivo y su página.

- **REQ-197 · El mismo resultado se llama igual en el Cuadro y en el detalle.** El resultado de un punto sale de una sola definición y se lee igual en la celda del Cuadro, en el panel, en la página del punto, en «Por hacer», en «Propuesta del sistema» y en la lista de «Corregir». «No se encontró el documento» no es un resultado aparte: es «No cumple», con el motivo «no se encontró en la oferta el documento que pide el pliego».

## Los textos

| Motivo interno | Hoy se ve | Se verá |
|---|---|---|
| (resultado) no se encontró el documento | No se encontró el documento | No cumple — no se encontró en la oferta el documento que pide el pliego |
| duda | No determinado (duda) | No determinado — leyó la oferta y no pudo decidir con lo que encontró |
| sin corroborar | No determinado (sin corroborar) | No determinado — encontró un texto en la oferta, pero al revisarlo de nuevo no alcanza para afirmarlo |
| contradicción | No determinado (contradicción entre documentos) | No determinado — dos archivos de la oferta dicen cosas opuestas |
| lectura incompleta, con un texto de la oferta | No determinado (lectura incompleta) | No determinado — no pudo decidir con lo que encontró, y una parte de la oferta quedó sin leer |
| lectura incompleta, sin texto de la oferta | No determinado (lectura incompleta) | No determinado — no lo encontró en lo que leyó, y una parte de la oferta quedó sin leer |
| falta un dato | No determinado (falta un dato) | No determinado — la oferta no trae el dato que pide el pliego |
| sin cita ubicada | No determinado (sin cita ubicada) | No determinado — la frase en que se apoyaba no se encontró tal cual en los archivos de la oferta |
| externo | No determinado (falta la hoja de compliance) | No determinado — se verifica fuera de la oferta: falta cargar la hoja de compliance |
| no se pudo leer | No determinado (no se pudo leer) | No determinado — no se pudo leer el archivo de la oferta |

Los demás motivos (informe técnico, Portal) llevan también su frase; un test falla si un motivo no tiene frase o si una pantalla muestra el nombre interno.

Celda del Cuadro: «No cumple» con «falta el documento» debajo cuando ese es el motivo; el resto, como hoy.

## Fuera de alcance

- Cómo evalúa el sistema: qué resultado y qué motivo asigna, las preguntas que genera, las instrucciones al modelo, el esquema y los registros guardados. Sin migraciones: los nombres llanos viven en la presentación.
- Dos cosas que esta spec no arregla y quedan anotadas para el núcleo: (a) el requisito 4 del procedimiento 9 es una cláusula general del pliego («la documentación que se solicite en el presente punto…») que no nombra un documento, así que el sistema no puede decir cuál falta; (b) hoy el motivo interno pasa a «lectura incompleta» cada vez que queda una página sin leer, aunque la razón real sea otra.
- Los archivos que se exportan y las pantallas viejas de antes de las secciones.

## Criterios de aceptación

Medidos por el Coordinador sobre el procedimiento 9 del piloto, solo leyendo, con el código de la rama; los tests usan datos inventados.

1. Cuadro de cumplimiento: 0 de 52 filas muestran el requisito sin su oración completa y su punto del pliego.
2. «Evaluación y dictamen», el Cuadro con una celda abierta y la página de un punto: el aviso de que decide la Comisión aparece 1 vez por pantalla (hoy 405 en la primera).
3. 0 fichas de 249 muestran un motivo con su nombre interno.
4. 0 veces «Se leyó:»; todo punto sin texto de la oferta dice cuántos archivos se leyeron y los lista por nombre.
5. Todo punto abre con «Opinión del sistema» (resultado, por qué, con qué evidencia) antes del texto del pliego y de la oferta.
6. Para cada resultado posible, la celda del Cuadro y su detalle dicen el mismo nombre.
7. Todas las acciones que existían siguen funcionando (confirmar, corregir, rechazar, responder, subsanación, observaciones, informe técnico). Sin migraciones nuevas.
8. Por cada requisito, un test falla antes del cambio y pasa después.
9. Comprobación del Coordinador siguiendo el recorrido del responsable (ingreso, procedimiento, Cuadro, una celda, «Evaluación y dictamen»), en los dos temas, leyendo tres puntos reales de principio a fin.

## Datos involucrados

Solo material público (P4). El prototipo usa textos del caso y queda fuera del repositorio; los tests usan datos inventados.

## Plan corto

Dos tareas, una después de la otra. Sin cambios en la evaluación, el esquema ni las instrucciones al modelo. Verificación liviana y una suite completa por tarea integrada.

- **T-379** (REQ-192): el requisito entero, con su punto del pliego, en todas las pantallas.
- **T-380** (REQ-193, REQ-194, REQ-195, REQ-196, REQ-197): la opinión fundada primero, lo leído con archivos, el aviso una vez, los motivos en lenguaje llano y un solo nombre para el resultado.

## Preguntas abiertas

Ninguna.
