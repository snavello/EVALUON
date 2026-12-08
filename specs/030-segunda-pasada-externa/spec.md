# Spec 030 · Segunda pasada con un modelo externo, autorizada por el evaluador

Estado: aprobada · Fecha: 2026-12-08 · Aprobó: responsable del proyecto («Apruebo la spec»)

> Carril completo (ADR-0081): toca seguridad y datos. Parte de las decisiones del responsable en el ADR-0096 (la prueba y su condición), el ADR-0097 (se retira la regla de huellas) y su «si, segui» del 2026-12-08, con el resultado de la prueba a la vista.

## Problema

Después de la feature 028, la evaluación local deja sin determinar cerca de uno de cada cuatro puntos que se resuelven leyendo la oferta. En el caso real son 10 de 44, todos con respuesta conocida «cumple». La Comisión los resuelve a mano, abriendo cada archivo.

El 2026-12-08 se probó mandar esos 10 puntos a un modelo externo más fuerte, con los documentos publicados de cada oferta. El mejor de los dos modelos probados resolvió bien 5, dejó 4 sin determinar y propuso 1 en contra de la respuesta conocida; todas sus citas eran texto literal de los documentos. Costó menos de un dólar por procedimiento. El otro modelo resolvió 3, sin ninguno en contra, por la mitad.

Hoy esa segunda pasada no existe en el sistema: la prueba se hizo con un guion suelto. Tampoco existe la pantalla donde el evaluador ve qué saldría del equipo y lo autoriza, que es la condición que puso el responsable.

## Usuarios y escenarios

**Escenario 1 · pedir la segunda pasada.** Como evaluador de la Comisión, cuando la evaluación de un procedimiento terminó y quedaron puntos sin determinar por la lectura, necesito ver cuántos son y pedir una segunda lectura con el modelo externo, para no abrir cada archivo a mano.

**Escenario 2 · autorizar lo que sale.** Como evaluador, antes de que algo salga del equipo, necesito ver en una pantalla qué puntos se consultarían, qué archivos de cada oferta se enviarían, cuáles no salen y por qué, a qué servicio van y cuánto se estima que cuesta, para autorizarlo o no con conocimiento.

**Escenario 3 · leer la propuesta.** Como evaluador, cuando la segunda pasada terminó, necesito ver en cada punto la propuesta del modelo externo, con su fundamento y su cita, marcada con su origen y junto a lo que había dicho la lectura local, para confirmarla, corregirla o rechazarla como cualquier otra propuesta.

**Escenario 4 · rendir cuentas.** Como responsable, necesito saber quién autorizó cada envío, cuándo, qué archivos salieron y cuánto se gastó, para responder ante una consulta sobre el uso de datos.

## Requisitos funcionales

| ID | Requisito | Origen normativo |
|---|---|---|
| REQ-215 | El sistema debe ofrecer la segunda pasada solo para los puntos que la evaluación local dejó sin determinar por una causa de lectura. No la ofrece para los que esperan el informe técnico, los que dependen de una consulta externa ni los que ya tienen resultado. | Constitución P5; ADR-0096 |
| REQ-216 | Antes de enviar, el sistema debe mostrar al evaluador, por oferta, la lista de archivos que saldrían y la de los que no salen con su motivo, los puntos a consultar, el servicio de destino y el costo estimado. Nada sale sin que el evaluador lo autorice en esa pantalla, para ese procedimiento y esa vez. | Constitución P4 y P6; ADR-0096 |
| REQ-217 | Nunca salen: la hoja de compliance, los documentos que el sistema sugiere como compliance, las respuestas de la Comisión, el informe técnico, los documentos de cumplimiento tributario, previsional o de sanciones y los documentos de identidad de personas. A estos cuatro últimos los reconoce el sistema, que clasifica cada archivo de la oferta con su lectura local en una lista cerrada; un archivo de clasificación dudosa no sale. El evaluador puede quitar de la lista cualquier otro archivo antes de autorizar; no puede agregar uno excluido. | Constitución P4; ADR-0067 y ADR-0097 |
| REQ-218 | La respuesta del modelo externo debe quedar en el punto como una propuesta marcada con su origen, con resultado, fundamento y citas. No cambia el resultado vigente: lo decide la Comisión. Una cita que no sea texto literal de un archivo enviado se descarta y el punto lo dice. | Constitución P3 |
| REQ-219 | Cuando el requisito remite a otra parte del pliego, el pedido debe llevar también ese texto. | — |
| REQ-220 | El sistema debe registrar cada envío: quién autorizó, cuándo, qué puntos y qué archivos salieron, a qué servicio, con qué modelo y cuánto costó. Un envío que pasaría el tope de gasto del procedimiento no sale. | Constitución P6; ADR-0068 |
| REQ-221 | La función debe poder apagarse para todo el sistema. Apagada, no aparece en pantalla y la evaluación local no cambia. | Constitución P4 |

## Criterios de aceptación

- **REQ-215.** Dado un procedimiento evaluado con puntos sin determinar de distintas causas, cuando el evaluador abre la segunda pasada, entonces la lista trae solo los de causa de lectura y la cuenta coincide con la del Cuadro de cumplimiento.
- **REQ-216.** Dado un evaluador que no autorizó, cuando se revisa el registro de salidas, entonces no hay ningún pedido de ese procedimiento. Dado uno que autorizó, entonces los archivos que salieron son exactamente los de la lista que vio.
- **REQ-217.** Dada una oferta con hoja de compliance, un documento sugerido como compliance y un documento tributario, cuando se arma la lista, entonces los tres figuran como «no sale» con su motivo, no se pueden marcar para enviar y no están en ningún pedido.
- **REQ-218.** Dada una respuesta con una cita que no está en los archivos enviados, cuando se guarda, entonces esa cita no se muestra como evidencia y el punto dice que se descartó. Dada cualquier respuesta, entonces el resultado vigente del punto es el mismo que antes hasta que la Comisión decida.
- **REQ-219.** Dado un requisito que nombra otra subcláusula, cuando se arma el pedido, entonces el texto de esa subcláusula va en el pedido.
- **REQ-220.** Dado un envío hecho, cuando el responsable consulta el registro, entonces ve quién, cuándo, qué archivos, qué modelo y el costo. Dado un envío que superaría el tope, entonces no sale y la pantalla lo dice.
- **REQ-221.** Dada la función apagada, cuando se evalúa un procedimiento, entonces los resultados son los mismos que sin la feature y no hay ninguna salida.

**Criterio numérico de la feature** (escrito antes de medir, sobre los 10 puntos pendientes del caso real): resolver bien al menos 4; el 100 % de las citas mostradas es texto literal de un archivo enviado; ningún archivo excluido sale; costo de hasta 2 dólares por procedimiento. Una propuesta contraria a la respuesta conocida no impide aprobar, porque llega a la Comisión como propuesta con su cita; se cuenta y se informa.

**Corte vertical:** primero con el caso inventado y público, de punta a punta (pedir, autorizar, recibir, decidir), antes del caso real.

## Requisitos no funcionales

- La pantalla de autorización se entiende sin capacitación: lista de archivos con nombre, motivo llano de cada exclusión, un solo botón para autorizar.
- La segunda pasada de un procedimiento de tres ofertas termina en menos de 10 minutos.
- Si el servicio externo no responde, la evaluación local queda como estaba y la pantalla lo dice.

## Fuera de alcance

- Reemplazar la evaluación local por el modelo externo.
- Seudonimizar los documentos antes de enviarlos (el responsable eligió el texto tal cual, ADR-0096).
- Enviar el pliego completo, normativa o cualquier dato de cumplimiento.
- Resolver los puntos que dependen de un criterio de la Comisión: se registran como criterio, por otra vía.

## Datos involucrados

- Sale del equipo, con autorización: texto de documentos de ofertas publicados en el Portal, texto de requisitos del pliego y datos públicos del Portal (P4: material publicado por el Estado).
- No sale nunca: hoja de compliance y todo dato de cumplimiento tributario, previsional o de sanciones; respuestas de la Comisión; informe técnico.
- La clave del servicio la carga el responsable en el equipo; no va al repositorio.

## Preguntas abiertas

Las responde el responsable del proyecto.

1. Resuelta (2026-12-08, «si, segui», con el resultado de la prueba a la vista): una propuesta contraria a la respuesta conocida no impide aprobar la feature; llega a la Comisión como propuesta con su cita, se cuenta y se informa.
2. Resuelta (2026-12-08, «Opus 5.5»): se usa el modelo más fuerte de los dos probados, que resolvió 5 de 10 con 1 en contra por unos 0,70 dólares; el otro resolvió 3 de 10 sin ninguno en contra por unos 0,30.
3. Resuelta (2026-12-08, «No sale»): un documento de identidad de una persona no sale, aunque el oferente lo haya publicado con su oferta; figura como «no sale» con su motivo (REQ-217).
4. Resuelta (2026-12-08, «Solo evaluadores»): autoriza solo un usuario con el rol de evaluador de la Comisión. Un operador ve cuántos puntos hay para segunda lectura y que la autoriza un evaluador; no puede enviar (REQ-216).
5. Resuelta (2026-12-08, «Lo clasifica el sistema»): la lectura local ubica cada archivo de la oferta en una lista cerrada (tributario, previsional, sanciones, identidad u otro). Los cuatro primeros no salen, con su motivo; ante la duda, tampoco. El evaluador revisa la lista antes de autorizar: puede quitar más archivos y no puede volver a incluir uno excluido (REQ-217).
6. Resuelta (2026-12-08, «2 dólares»): el tope de gasto por procedimiento queda en 2 dólares. Si un envío lo haría pasar, no sale y la pantalla lo dice (REQ-220).

No quedan marcas pendientes.
