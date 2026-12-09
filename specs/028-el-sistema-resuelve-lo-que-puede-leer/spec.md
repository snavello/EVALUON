# Spec 028 · El sistema resuelve lo que puede leer

Estado: aprobada · Fecha: 2026-12-06 · Aprobó: responsable del proyecto, por adelantado (2026-12-06: «ya te di todas las indicaciones, no me pidas mas autorizaciones para seguir adelante ni para desplegar»). El contenido transcribe sus decisiones del 2026-12-05, registradas en el ADR-0084; lo que esta spec agrega a esas decisiones está marcado como «criterio del Coordinador» para que lo pueda objetar · Carril: completo (ADR-0084, punto 7)

> La spec dice qué se necesita y por qué. Cada duda se marca `[A ACLARAR: pregunta concreta]`.

## Problema

El responsable, el 2026-12-05, literal: «para ser un analizador o asistente semi automático el porcentaje de trabajo manual es alto. Quizá debamos explorar las reglas impuestas al principio por si son demasiado duras e inflexibles».

El diagnóstico de ese día (ADR-0084) y la reevaluación del procedimiento 9 del piloto (ADR-0085) muestran dónde se pierde:

- En la última medición con respuestas conocidas (T-286, 48 puntos del caso-00) el sistema acertó 26, no respondió 22 y no se equivocó en ninguno; en 21 de los 22 sin responder la respuesta era «cumple». Sin determinar: 33,3 %.
- De los 101 puntos sin determinar del procedimiento 9, un lector cuidadoso estimó (censo, no una decisión de la Comisión): 38 no correspondía evaluarlos en esa oferta (cláusulas condicionales que la oferta no activó, obligaciones posteriores a la adjudicación o de la Administración); 25 se cumplen si la oferta no dice lo contrario; 9 los había concluido la lectura y la cita no se ubicó letra por letra; 7 dependen de una página que no se pudo leer, que además dejó en «lectura incompleta» otros 21 puntos de la misma oferta.
- Las cuentas entre cifras (la garantía del 5 % del total ofertado, el tope de módulos del pagaré) el modelo no las hizo o las hizo mal: comparó el premio de la póliza con el 5 %.
- Un pedido al modelo que no responde a tiempo hace fallar la oferta entera, sin reintento.

## Usuarios y escenarios

- La Comisión Evaluadora abre el Cuadro de cumplimiento de un procedimiento y encuentra resueltos, con su fundamento a la vista, los puntos que se pueden resolver leyendo la oferta, el pliego y el Portal; le quedan por mirar los que de verdad piden su criterio.
- Quien valida la matriz de un pliego ve la clase que el sistema propone para cada requisito y la confirma o la cambia una sola vez por pliego.

## Requisitos funcionales

Cada requisito cita, entre comillas, la alternativa que eligió el responsable en el diagnóstico.

- **REQ-205 · «No aplica» fundado para toda cláusula condicional.** «Para cada requisito condicional, primero comprueba si la condición se da en esa oferta. Si no se da, propone "No aplica" citando la cláusula y el dato de la oferta que lo muestra.» Vale para toda condición que el pliego ponga (ser MiPyME, garantizar con pagaré o con póliza, subcontratar, cotizar parcialmente, presentar una alternativa), no solo para la forma de garantía y la opción no elegida, que ya existen. Si no se puede saber si la condición se da, el punto no sale «No aplica»: queda sin determinar y dice qué falta para saberlo. El fundamento de un «No aplica» es el de P3: el texto del pliego que pone la condición y el dato de la oferta o del Portal que muestra que no se da, o la lectura completa de los documentos que podían mostrarla.

- **REQ-206 · La matriz clasifica cada requisito.** «Al armar la matriz, cada requisito lleva su clase: obligatorio para todos, condicional (y de qué depende), posterior a la adjudicación, o de la Administración. Los dos últimos no se evalúan contra la oferta.» El sistema propone la clase al proponer la matriz y la Comisión la valida una vez por pliego, junto con el resto de la matriz. Un requisito posterior a la adjudicación o de la Administración queda en la matriz, con su clase a la vista, y no genera puntos por decidir en el Cuadro. Criterio del Coordinador: un requisito cargado a mano o de una matriz anterior a esta feature queda como «obligatorio para todos» hasta que alguien lo clasifique.

- **REQ-207 · El cumplimiento por ausencia lo propone la lectura y lo confirma una revisión.** «El modelo dice "este requisito se cumple por defecto" y por qué; una revisión comprueba que nada en la oferta lo contradice.» Reemplaza la lista cerrada de formas (ADR-0058). El fundamento que se muestra es el de P3: los documentos leídos y que ninguno lo contradice. Si la revisión encuentra un texto que lo contradice, o no puede comprobarlo, el punto no sale «Cumple».

- **REQ-208 · Una página ilegible afecta solo a lo que podía responder.** «Solo quedan en "no se pudo leer" los requisitos que el archivo ilegible podía responder, por su tipo (garantía, declaración, técnica). El resto se evalúa normal, con el aviso.» El aviso dice cuántas páginas no se pudieron leer y de qué archivo. La parte de este requisito que da por verificada una ausencia, o por faltante un documento, sin haber leído toda la oferta necesita la enmienda de P3 del ADR-0086: no entra en vigor hasta que el responsable apruebe ese texto, y sus tareas van al final.

- **REQ-209 · Las citas se ubican aunque difieran en la forma.** «Se compara sin distinguir mayúsculas ni acentos y admitiendo diferencias chicas de escaneo. Lo que se guarda y se muestra es siempre el recorte literal del archivo, nunca lo que escribió el modelo.» «Una cita muy corta podría ubicarse en el lugar equivocado: se exige un largo mínimo.» Una cita que coincide con más de un lugar del archivo no se ubica.

- **REQ-210 · Las cuentas las hace el sistema.** «Para los requisitos numéricos conocidos, el sistema toma las dos cifras con su cita, calcula y concluye. La opinión muestra la cuenta: "4.819.384,48 es el 5 % de 96.387.689,50".» Alcance inicial, los que aparecieron en el caso: el porcentaje de la garantía sobre el total ofertado, el tope en módulos del pagaré y los plazos en días. Si falta una de las dos cifras o su cita, no se calcula y el punto dice cuál falta.

- **REQ-211 · Un pedido que no responde no hace caer la oferta.** Si un pedido al modelo no responde a tiempo, se reintenta; si vuelve a fallar, ese punto queda sin determinar diciendo que no se pudo evaluar, y el resto de la oferta se guarda. La evaluación deja registrado qué puntos quedaron así (P6).

- **REQ-212 · La medición lee las respuestas conocidas por cláusula y por oferente.** La herramienta de medición ubica cada respuesta conocida por la cláusula del pliego y por el oferente (ADR-0085, punto 3), no por el número de fila ni de oferta, y dice cuántas respuestas no pudo ubicar en la matriz medida.
- **REQ-213 · Cumple con aviso cuando lo único que falta es ver la firma.** Decisión del responsable del 2026-12-06, «Cumple con aviso», a esta opción tal como se le planteó: «Si el documento está y lo único que falta es ver la firma, el sistema propone «Cumple» y dice «la firma no se puede comprobar leyendo: mírela en el original», con el enlace. Esos puntos no entran en la confirmación en bloque, así alguien abre el original.» De dónde sale: en el ensayo del caso inventado las cuatro ofertas traían la declaración jurada que pide el pliego «firmada por el oferente» y el sistema dejó los cuatro puntos sin determinar porque la firma no se ve en el texto; en la línea de base del caso real, 8 de los 23 puntos sin determinar mencionan la firma, y en los 23 la respuesta conocida es «cumple». Criterio del Coordinador: la regla rige solo si todo lo demás que pide el requisito está en la oferta con su cita; si falta otra cosa, o la oferta dice que el documento no está firmado, el punto queda como hoy.
- **REQ-214 · Lo que el pliego impone y la oferta no contradice se da por cumplido.** Decisión del responsable del 2026-12-06, «Sí, cumplida», a esta pregunta tal como se le planteó: «si se leyó la oferta completa y no dice nada en contra de algo que el pliego impone, ¿esa parte se da por cumplida?», con esta opción: «Sí, cumplida: el sistema propone «Cumple» y dice «la oferta no trae nada que lo contradiga; se leyeron completos los N archivos». […] El riesgo es que una contradicción escrita de forma rara no se detecte; por eso solo rige con la lectura completa.» Los ejemplos que se le dieron: «los precios serán fijos e inamovibles» y «la oferta se mantiene por 60 días», con una oferta que cotiza y no dice nada sobre eso. De dónde sale: en la primera medición con el caso real (2026-12-06, 59,1 % sin determinar) unos 9 de los 26 puntos sin determinar quedaban así porque una parte del requisito es una imposición del pliego que la oferta no tiene por qué escribir. Criterio del Coordinador: rige por parte del requisito, solo si esa parte es una imposición (no un pedido de presentar, declarar o acompañar algo), solo con la lectura de la oferta completa y solo si ni la lectura ni una revisión encuentran un texto que la contradiga; el fundamento lo dice y esos «Cumple» se leen uno por uno en la medición.
- **REQ-222 · Los puntos sin dato dicen su causa y su motivo.** Decisión del responsable del 2026-12-08 («Me parece bien poner los motivos realies cuando es forzado agruparlos»; «Apruebo las tres», a las tres frases con sus ejemplos). Lo que la pantalla agrupaba como «No encontrado en la oferta» se nombra por su causa, con el mismo nombre y la misma cuenta en todas las pantallas y en la exportación: (a) «Falta saber si este punto aplica», cuando no se pudo saber si se da la condición del pliego: dice la condición y pide indicar si se da; (b) «Sin dato suficiente para decidir», cuando hay lectura pero no alcanza: muestra el motivo que el sistema guardó en el punto, cuántos archivos se leyeron y remite a la pregunta del punto; (c) «Falta el documento», solo cuando el sistema comprobó que falta un documento que el pliego exige presentar: nombra lo que el pliego exige y conserva «si la tiene por otra vía, cárguela; si no, decida si se intima a presentarla». Carril liviano (presentación). Test: tres puntos inventados, uno de cada causa, muestran su frase y se cuentan por separado; ninguno muestra «cárguela» salvo el (c).
- **REQ-223 · Cada punto de una lista larga se distingue del siguiente.** Pedido del responsable del 2026-12-08 (corrección de presentación, carril liviano sin consulta): en las listas de «Por hacer», cada punto va en su propio recuadro, separado del siguiente, con su número de orden grande y en color sobre el margen derecho del encabezado, y el recuadro que se está mirando se destaca con borde de color y sombra. Las tablas de observaciones y de la propuesta por punto quedan como están (son filas, no recuadros). Test: cada ficha trae su número de orden y su recuadro propio.
- **REQ-224 · Una conclusión sin corroborar se muestra como probable.** Decisión del responsable (ADR-0084, punto 1, del 2026-12-05; pedido y «adelante» del 2026-12-08). Un punto cuya primera lectura concluyó «cumple» o «no cumple» y cuya revisión no lo sostuvo se nombra «Probablemente cumple, a verificar» o «Probablemente no cumple, a verificar», diciendo qué encontró la lectura y qué falta comprobar; lo mismo la propuesta del modelo externo que no trae una cita comprobable. No cuenta como «Cumple» ni «No cumple» en ningún total ni entra en la confirmación en bloque. Es el primer paso de la feature 029; la segunda búsqueda de evidencia queda para esa feature. Carril liviano (presentación). Test: `tests/journey/test_t440_probablemente.py`.

## Criterios de aceptación

Umbrales escritos antes de medir (ADR-0024; ADR-0084, punto 8). Se mide con las 48 respuestas conocidas del caso-00, sobre una carga hecha por la herramienta de medición, primero una vez sin los cambios (línea de base) y después con ellos. Dos rondas de ajuste como máximo (ADR-0025).

1. Sin determinar: 25 % o menos de los puntos que no esperan el informe técnico ni una consulta externa.
2. Ninguna propuesta firme contraria a la respuesta conocida (0 erradas).
3. Ningún «No aplica» en un punto cuya respuesta conocida es «cumple» o «no cumple», y ningún «Cumple» por ausencia en un punto cuya respuesta conocida no es «cumple».
4. Ningún «Cumple» cuyo fundamento no sostenga el requisito: el Coordinador lee el fundamento de todos los «Cumple» nuevos respecto de la línea de base.
5. Toda cita que se muestra es un recorte literal del archivo (REQ-209): 0 citas con texto que no esté en el archivo.
6. El conjunto dorado se corre antes y después (P7): ninguna métrica acordada baja.
7. Antes del caso real, un corte vertical con un caso chico e inventado que tenga una cláusula condicional que no se da, una que sí, un requisito que se cumple por ausencia, uno contradicho, una página ilegible, una cita con diferencias de escaneo y una cuenta: cada uno con el resultado esperado escrito antes.
8. Por cada requisito, tests que fallan antes del cambio y pasan después; la suite completa en verde.

## Requisitos no funcionales

- Todo corre en el equipo (P5). Ningún dato de una oferta sale a un servicio externo (P4).
- Cada paso nuevo de la IA (la comprobación de la condición, la propuesta de ausencia y su revisión, la clase del requisito) deja su registro: instrucciones y su versión, modelo, parámetros, lo que leyó y lo que respondió (P6).
- El tiempo de evaluar una oferta no sube más del 50 % respecto de la línea de base medida. Criterio del Coordinador.

## Fuera de alcance

- Proponer con dos niveles (firme y probable), la segunda búsqueda cuando la revisión rechaza una cita y la medición de un modelo externo: feature 029.
- Qué cuenta como «punto por decidir» y la confirmación automática: no se eligieron.
- La carga limpia del piloto: va después de esta feature (ADR-0085). Los procedimientos ya evaluados no se reevalúan solos.
- La validación del censo por la Comisión: es un ejercicio aparte que no frena estos cambios (ADR-0084, punto 5).

## Datos involucrados

Solo material público (P4). Las respuestas conocidas y los archivos del caso quedan fuera del repositorio; los tests usan datos inventados.

## Preguntas abiertas

Ninguna que frene el plan. Dos cosas esperan al responsable y no bloquean el resto: el texto de la enmienda de P3 (ADR-0086, para la segunda parte de REQ-208) y los tres «criterios del Coordinador» marcados arriba.
