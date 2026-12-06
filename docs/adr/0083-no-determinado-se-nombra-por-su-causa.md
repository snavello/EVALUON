# ADR-0083 · «No determinado» se nombra por su causa: tres nombres

Estado: aceptado · Fecha: 2026-12-05 · Decidió: responsable del proyecto («no me convence agrupar tanto en un concepto que sucede por distintas razones No encontrado en la oferta, evidencia insuficiente en la oferta, se resuelve en documento faltante. Seria asi ?»; y «Sí, liviano» a la pregunta «¿Reemplazo "No determinado" por esos tres nombres en todas las pantallas, por el carril liviano?») · Ampliado el 2026-12-05 por el responsable («Sí, No encontrado», a la pregunta «¿"Falta el documento" pasa a "No encontrado en la oferta" en lugar de "No cumple"?»)

## Contexto

El principio P3 dice que, sin un fundamento que se pueda mostrar, el resultado es «no determinado» y nunca una afirmación. Las pantallas mostraban ese resultado con un solo nombre. El responsable preguntó qué quería decir: «que no se leyo? que no es suficientemente claro? que no se puede decir explicitamente que cumple?».

En el procedimiento 9 del piloto, los 93 puntos «No determinado» son tres situaciones distintas: en 63 el sistema no encontró en la oferta un texto ni un dato que responda al requisito; en 22 encontró un texto que no alcanza para afirmar; y 8 no se resuelven leyendo la oferta, porque falta cargar la hoja de compliance. Un solo nombre obliga a abrir cada punto para saber cuál de las tres es.

## Decisión

1. En todo lo que ve quien usa las secciones, «No determinado» deja de ser un nombre. Cada punto sin determinar se llama por su causa:

   | Nombre | Qué quiere decir |
   |---|---|
   | No encontrado en la oferta | El sistema leyó los archivos y no hay un texto ni un dato que responda al requisito |
   | Evidencia insuficiente en la oferta | Encontró un texto, pero no alcanza para afirmar que cumple ni que no cumple |
   | Se resuelve con un documento que falta | No se verifica leyendo la oferta: falta cargar un documento (hoy, la hoja de compliance) |

2. Los tres son el «no determinado» del principio P3: en ninguno el sistema afirma que cumple ni que no cumple, y los tres esperan la decisión de la Comisión. El resultado guardado no cambia (`no_determinado` con su motivo); el nombre se elige al mostrar, con esta regla:

   | Motivo guardado | Tiene un texto citado de la oferta | Nombre |
   |---|---|---|
   | duda, lectura incompleta, o sin motivo | no | No encontrado en la oferta |
   | duda, lectura incompleta, o sin motivo | sí | Evidencia insuficiente en la oferta |
   | falta un dato, no se pudo leer | — | No encontrado en la oferta |
   | sin corroborar, sin cita ubicada, contradicción entre archivos, el documento está en el Portal, falta de coincidencia con el Portal | — | Evidencia insuficiente en la oferta |
   | se verifica fuera de la oferta (hoja de compliance) | — | Se resuelve con un documento que falta |
   | (resultado guardado «no se encontró el documento») | — | No encontrado en la oferta |

   «Espera el informe técnico» sigue siendo un resultado aparte.

3. Los resultados que se nombran pasan de seis (feature 025, REQ-188) a ocho: Cumple, No cumple, No encontrado en la oferta, Evidencia insuficiente en la oferta, Se resuelve con un documento que falta, No aplica, Espera el informe técnico y Sin resultado. Las cuentas de cada pantalla dan los tres números donde antes daban uno.

4. «No se encontró el documento» (el pliego exige un documento, el sistema leyó todo y ninguno lo es) también se llama «No encontrado en la oferta», con la frase «falta el documento que pide el pliego». Hasta acá las pantallas lo llamaban «No cumple» (feature 025 y REQ-197 de la 026). La auditoría de fallas de la 026 mostró que ese nombre decía más de lo que el sistema propone: para ese caso las reglas de evaluación no proponen observar la oferta (`assessment/ordering.py`: «es un documento por pedir») y ofrecen la subsanación, y lo definen como «la forma de "no determinado" cuando el pliego exige un documento». «No cumple» queda solo para cuando el sistema encontró, en la oferta o en el Portal, evidencia de que no cumple. En el procedimiento 9 del piloto, las 8 celdas que decían «No cumple» eran todas de este caso: pasan a «No encontrado en la oferta» (71 con las 63 anteriores) y «No cumple» queda en 0.

## Alternativas

- **Dejar «falta el documento» como «No cumple»:** no cambia las cuentas de «No cumple», pero alguien de la Comisión puede leerlo como motivo de observación cuando el sistema no lo propone. Descartada por el responsable.
- **Mantener «No determinado» y poner la causa en dos palabras debajo** (recomendación inicial del Coordinador): las cuentas no cambian, pero el concepto sigue agrupado. Descartada por el responsable.
- **Tres resultados distintos también en lo guardado:** cambia el esquema, la evaluación y los registros; no hace falta para que la Comisión los distinga.

## Consecuencias

- El Cuadro, los filtros, los mosaicos, el mapa del proceso, la portada y las fichas dejan de decir «No determinado».
- Los archivos que se exportan y las pantallas viejas de antes de las secciones siguen diciendo «No determinado» hasta que se decida cambiarlos.
- La cuenta de «No cumple» baja en lo que antes sumaba «no se encontró el documento» (en el caso 00 de la feature 025, de 1 a 0).
- 71 puntos de 156 «No encontrado en la oferta» en el procedimiento 9 es mucho; parte viene de requisitos que son cláusulas generales del pliego y parte de la calidad de la lectura. Es del núcleo de evaluación y queda para mirar aparte.

## Enmienda del 2026-12-06 · El tercer nombre pasa a «Se resuelve con una consulta externa»

Decidió: responsable del proyecto («Sí, así», al aprobar la spec 027 sobre su prototipo).

El tercer nombre, «Se resuelve con un documento que falta», no decía qué documento. El responsable lo señaló el 2026-12-05: «dice que falta un documento y no dice cual ni a que refiere, o que deberia contener», y en el plan de mejoras decidió que «una consulta externa se nombra como consulta, con su registro» (ADR-0084, punto 3).

Desde la feature 027 (REQ-203) ese punto se llama «Se resuelve con una consulta externa», seguido del registro cuando el sistema lo conoce («al Registro de Proveedores»). En plural, «N se resuelven con una consulta externa». Los otros dos nombres y la regla que asigna cada uno no cambian; el resultado guardado tampoco.
