# Spec 034 · «Probablemente cumple» y «Probablemente no cumple», a la vista

Estado: aprobada por el responsable el 2026-12-10 («Aprobada») · Fecha: 2026-12-10

> Carril completo: cambia cómo se nombra y se cuenta el resultado de un punto. Decisión de origen: ADR-0109, con las frases literales del responsable.

## Problema

El caso del piloto es un procedimiento que en la realidad se aprobó. El sistema muestra 25 puntos «Para revisar», de los cuales 16 dicen «sin dato suficiente para decidir». En varios de esos puntos el sistema sí encontró evidencia de que la oferta cumple y ninguna de que no cumple, pero al quedarle una duda los manda todos a la misma bolsa. La Comisión no ve hacia dónde se inclina el sistema y tiene que mirar todo desde cero.

Además, los pocos puntos que el sistema ya nombra «Probablemente cumple» están escondidos como un motivo dentro de «Para revisar»: no aparecen en las tablas ni en el Cuadro como resultado.

Criterio del responsable: «Si tenemos evidencia para cumple, no tenemos para no cumple, y hay alguna duda, va a probablemente cumple, a verificar». Hay que verificarlo igual, pero el sistema da más certezas.

## Usuarios y escenarios

**Escenario 1 · ver hacia dónde se inclina.** Como evaluador, al abrir el procedimiento necesito ver cuántos puntos están «Probablemente cumple» y cuántos «Probablemente no cumple», separados de los que el sistema de verdad no puede inclinar, para empezar por lo dudoso.

**Escenario 2 · resolver un probable.** Como evaluador, al abrir un punto «Probablemente cumple» necesito leer en una frase qué evidencia encontró el sistema y cuál es la duda, para confirmarlo o corregirlo de un vistazo.

**Escenario 3 · explicar a una autoridad.** Como responsable, necesito mostrar una tabla donde lo favorable, lo desfavorable y lo incierto se distingan sin abrir cada punto.

## Requisitos funcionales

| ID | Requisito | Origen normativo |
|---|---|---|
| REQ-246 | Un punto es «Probablemente cumple» cuando el sistema no puede darlo por «Cumple», hay evidencia para cumple (alguna lectura concluyó «cumple» y encontró una cita en la oferta, o hay un dato del Portal que lo apoya) y no hay evidencia para no cumple (ninguna lectura ni condición dio «no cumple», y no hay una contradicción registrada entre lecturas ni entre la lectura y la condición del requisito). | ADR-0109 |
| REQ-247 | Un punto es «Probablemente no cumple» cuando el sistema no puede darlo por «No cumple», hay evidencia para no cumple y no hay evidencia para cumple. | ADR-0109 |
| REQ-248 | Con evidencia en los dos sentidos, o sin ninguna, el punto sigue «Para revisar» con su motivo de hoy. Cuando hay evidencia en los dos sentidos, la ficha muestra las dos. | ADR-0109 |
| REQ-249 | «Probablemente cumple» y «Probablemente no cumple» se muestran y se cuentan como resultados propios, junto a «Cumple», «No cumple», «No aplica», «Para revisar» y «Espera un documento», en todas las pantallas donde hoy se ven los cinco: resumen del procedimiento, tabla por oferta, tarjetas de «Ofertas», listas de puntos y sus filtros, Cuadro de cumplimiento y «Qué falta para dictaminar». Los siete suman el total de puntos, igual en todas las pantallas. | REQ-225, REQ-231 |
| REQ-250 | Un «probable» no cuenta como «Cumple» ni como «No cumple», no entra en la confirmación en conjunto y queda pendiente de la decisión de la Comisión, que lo confirma, lo corrige o lo rechaza desde su ficha. | Constitución, P3; ADR-0103 |
| REQ-251 | La ficha de un «probable» dice en una oración qué evidencia hay y cuál es la duda. | REQ-236 |
| REQ-252 | La clasificación sale de campos cerrados de lo ya guardado y se aplica a la evaluación existente sin volver a evaluar. Los puntos que esperan el informe técnico o la hoja de compliance no cambian. Ninguna regla se apoya en palabras del texto libre del modelo. | ADR-0095 |

## Criterios de aceptación

Criterio numérico de la feature, medido una vez con el caso del piloto sobre la evaluación ya guardada (umbral escrito antes de medir, con el conteo del guion de solo lectura del 2026-12-10):

| Resultado | Hoy | Para aprobar |
|---|---|---|
| Cumple | 22 | 22 |
| Probablemente cumple | 5, dentro de «Para revisar» | 10 |
| No cumple | 0 | 0 |
| Probablemente no cumple | 0 | 0 |
| No aplica | 23 | 23 |
| Para revisar | 25 | 15 |
| Espera un documento | 26 | 26 |

Los 10 «Probablemente cumple», por requisito y oferta: (3,1), (3,2), (3,3), (5,1), (6,1), (7,3), (13,1), (17,3), (23,2) y (23,3). Los 96 puntos suman igual en todas las pantallas y el control de números da 0 diferencias.

Por requisito:

- **REQ-246.** Dado un punto en el que una lectura concluyó «cumple» con una cita encontrada en la oferta, ninguna lectura ni condición dio «no cumple» y el resultado quedó sin determinar, entonces el punto es «Probablemente cumple». Dado el mismo punto sin cita encontrada ni dato del Portal, entonces no lo es.
- **REQ-247.** Dado un punto con una condición «no cumple» y ninguna lectura «cumple» con cita ni dato del Portal a favor, entonces es «Probablemente no cumple».
- **REQ-248.** Dado un punto con una lectura «cumple» con cita y otra lectura que contradice la condición del requisito, entonces sigue «Para revisar» y la ficha muestra las dos. Dado un punto donde todo quedó «no consta» sin cita, entonces sigue «Para revisar».
- **REQ-249.** Dado el caso del piloto, entonces el resumen, la tabla por oferta, las tarjetas de «Ofertas», los filtros de la lista, el Cuadro y «Qué falta para dictaminar» muestran los mismos siete números, y cada número abre exactamente esa cantidad de puntos.
- **REQ-250.** Dado un «Probablemente cumple», entonces no figura entre los «Cumple», no aparece en la confirmación en conjunto y su ficha ofrece confirmar, corregir o rechazar.
- **REQ-251.** Dado un «Probablemente cumple», entonces su ficha dice qué evidencia encontró el sistema (el archivo y la página, o el dato del Portal) y cuál es la duda.
- **REQ-252.** Dada la evaluación guardada del piloto, cuando se despliega la feature, entonces los números nuevos aparecen sin lanzar ninguna evaluación. Dado un punto que espera el informe técnico, entonces sigue «Espera un documento».

## Requisitos no funcionales

- Una sola medición con el caso real; como máximo dos rondas de ajuste (ADR-0024).
- La prueba se hace sobre el caso real (ADR-0104, punto 7); los tests usan datos inventados.
- En interfaz, primero el prototipo en pantalla y las frases aprobadas, después el desarrollo.

## Fuera de alcance

- Los puntos sin ninguna evidencia guardada (12 en el caso): requisitos que la oferta no puede probar o reglas con fallas conocidas. Se tratan aparte.
- Cambiar qué decide la segunda lectura, local o externa.
- Volver a evaluar.

## Datos involucrados

Solo resultados ya guardados del caso del piloto, que no salen del equipo ni van al repositorio (P4). Nada sale a servicios externos.

## Preguntas abiertas

Ninguna.
