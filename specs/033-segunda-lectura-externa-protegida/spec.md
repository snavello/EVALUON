# Spec 033 · Segunda lectura externa de los «Cumple», con las protecciones de la relectura

Estado: aprobada por el responsable el 2026-12-10 («Aprobada», por el carril completo) · Fecha: 2026-12-10

> Carril completo: toca la seguridad de lo que sale a un servicio externo. Decisión de origen: ADR-0107.

## Problema

El sistema puede pedirle a un servicio externo que confirme cada «Cumple» que propone con una cita de la oferta. Esa segunda lectura hoy no corre en el piloto, y no se puede activar tal como está: no pide la autorización del evaluador, no excluye los documentos de clases reservadas, y solo funciona dentro de una evaluación completa o de la medición interna. En el caso del piloto son 8 de los 45 puntos propuestos; hoy se apoyan solo en el control local.

La otra salida externa del sistema, la relectura de los puntos sin determinar, sí tiene las dos protecciones. Esta feature se las da a la segunda lectura de los «Cumple».

## Usuarios y escenarios

**Escenario 1 · pedir la segunda lectura.** Como evaluador, con una evaluación ya hecha, necesito pedir desde la pantalla la segunda lectura externa de los «Cumple» de un procedimiento, viendo antes qué va a salir, de qué documentos y cuánto se estima que cuesta, para decidir si la autorizo.

**Escenario 2 · un documento reservado.** Como responsable, necesito que ningún texto de un documento de identidad, tributario, previsional, de sanciones o de compliance salga nunca, aunque un punto lo cite, y que el punto quede identificado como no enviado y por qué.

**Escenario 3 · ver el resultado.** Como evaluador, después de la segunda lectura necesito ver qué puntos confirmó y cuáles pasaron a «Probablemente cumple, a verificar», con lo que dijo que falta.

## Requisitos funcionales

| ID | Requisito | Origen normativo |
|---|---|---|
| REQ-240 | La segunda lectura externa de los «Cumple» no debe enviar ningún texto de un documento cuya clase sea identidad, tributario, previsional, sanciones o compliance. El punto que cite un documento así no se envía y queda registrado con el motivo. Un documento sin clasificar se trata como reservado. | Constitución, P4 |
| REQ-241 | Nada de esta etapa sale sin una autorización de un evaluador dada en pantalla para ese procedimiento. Antes de autorizar, la pantalla muestra: cuántos puntos se enviarían y cuáles, de qué documentos de cada oferta sale cada cita y su clase, los puntos que no se envían y por qué, el costo estimado y el tope, y un aviso claro de que el texto citado y el nombre de los documentos salen tal cual, sin reemplazar nombres ni datos de contacto. La autorización queda registrada con quién, cuándo y para qué puntos. | Constitución, P4 y P6 |
| REQ-242 | El evaluador debe poder pedir esta segunda lectura desde la pantalla sobre una evaluación ya guardada, sin volver a evaluar. Corre en el proceso del sistema que ya tiene permitida la salida externa, no en el que lee las ofertas. | — |
| REQ-243 | El resultado se agrega sin borrar nada: cada punto enviado queda con la respuesta de la segunda lectura; el que no se confirma pasa a «Probablemente cumple, a verificar» con lo que faltó (REQ-236). Las decisiones que la Comisión ya haya tomado sobre un punto no se pierden ni se pisan. | Constitución, P6; ADR-0103 |
| REQ-244 | La etapa respeta los topes de gasto vigentes y se detiene sin enviar si el costo estimado los supera. Si una respuesta falla, no queda un resultado a medias: o se guarda todo el lote del procedimiento o no se guarda nada, y se puede reintentar sin pagar de nuevo lo ya respondido. | ADR-0103 |
| REQ-245 | La misma protección por clase de documento rige si la etapa corre dentro de una evaluación completa. No puede quedar un camino de esta etapa que salga sin REQ-240 y REQ-241. | Constitución, P4 |

## Criterios de aceptación

Criterio numérico de la feature, medido una vez con el caso del piloto (umbral escrito antes de medir):

- Textos de documentos de clase reservada enviados: 0.
- Envíos de esta etapa sin autorización en pantalla registrada: 0.
- Puntos «Cumple» que debían pasar por la segunda lectura y no pasaron, con la etapa activa: 0 (es el umbral que quedó sin medir en la feature 032).
- Gasto real del procedimiento: 0,60 USD o menos.
- Control de números después de correr: 0 diferencias.

Por requisito:

- **REQ-240.** Dado un «Cumple» cuya cita sale de un documento de clase identidad, cuando se pide la segunda lectura, entonces ese punto no se envía, figura en la pantalla como no enviado con su motivo, y en el registro no hay ningún envío con texto de ese documento. Dado un documento sin clasificar, entonces se trata igual.
- **REQ-241.** Dado un procedimiento con puntos candidatos, cuando el evaluador abre la pantalla, entonces ve la lista de puntos, documentos, clases, costo estimado y el aviso; sin su autorización no hay ningún envío; con ella, queda el registro de quién y cuándo. Dado un pedido por otro camino sin autorización, entonces se rechaza.
- **REQ-242.** Dada una evaluación guardada, cuando el evaluador autoriza, entonces la segunda lectura corre sin lanzar una evaluación nueva y sin usar la placa.
- **REQ-243.** Dado un punto con una decisión de la Comisión ya tomada, cuando corre la segunda lectura, entonces la decisión sigue vigente y visible. Dado un punto que la segunda lectura no confirma, entonces pasa a «Probablemente cumple, a verificar» con su frase.
- **REQ-244.** Dado un costo estimado mayor que el tope, entonces no se envía nada. Dada una respuesta que falla, entonces no queda nada guardado a medias y el reintento no repite lo ya respondido.
- **REQ-245.** Dada una evaluación completa con la etapa activa, cuando un «Cumple» cita un documento de clase reservada, entonces no se envía.

## Requisitos no funcionales

- Una sola medición con el caso real; como máximo dos rondas de ajuste (ADR-0024). Guion de solo lectura antes de cualquier ajuste (ADR-0095).
- La prueba se hace sobre el caso real del piloto (criterio del responsable, ADR-0104 punto 7); los tests usan datos inventados.

## Fuera de alcance

- Reemplazar nombres o datos de contacto en lo que sale (seudonimización): no existe hoy y el ADR-0065 la descartó; esta feature solo lo avisa en pantalla antes de autorizar.
- Cambiar la instrucción de la segunda lectura o su criterio para confirmar.
- La marca del modelo «se verifica afuera» frente a esta puerta (queda como está).

## Datos involucrados

Salen a un servicio externo, solo con autorización: el texto del requisito del pliego (público), la conclusión propuesta, el párrafo citado de la oferta con una oración de contexto antes y después, el nombre del documento citado y los datos del Portal citados (públicos). Nunca salen textos de documentos de identidad, tributarios, previsionales, de sanciones ni de compliance. El caso real no va al repositorio (P4).

## Preguntas abiertas

Ninguna.
