# Spec 036 · Los puntos externos se resuelven con la hoja de compliance cargada

Estado: aprobada por el responsable el 2026-12-13 (eligió el carril completo, literal: «si completo»; delegación del 2026-12-10: «Trabaja con autonomía y termina de una vez sin consultarme») · Fecha: 2026-12-13

> Carril completo (ADR-0081): cambia una instrucción al modelo y la lógica con que se lee un punto externo. Verificación plena y medición sobre el caso cero.

## Problema

La Comisión hace por su cuenta consultas en sistemas que el sistema no integra (Registro de Proveedores, REPSAL, sanciones, deuda, Superintendencia de Seguros) y las deja asentadas en la hoja de compliance de cada oferta (P9; la Comisión la llama «planilla de cumplimiento»). Mientras la hoja falta, esos puntos esperan con «Falta la hoja de compliance». Eso anda bien.

Lo que no anda es el paso siguiente. Con la hoja ya cargada, el punto se vuelve a evaluar y sigue sin resolverse. Medido el 2026-12-13 sobre el caso cero, con una hoja por oferta que asienta «CUMPLE» en cada control: de 8 puntos externos que se volvieron a evaluar, 1 quedó «Cumple». Conteo por causa (un punto puede tener más de una):

| Causa | Puntos |
|---|---|
| La instrucción al modelo le ordena responder «no determinado» en todo punto externo, también cuando tiene la hoja delante y la cita | 6 de 8 |
| La oferta tiene muchos documentos y se lee en partes; la hoja entra en una sola, y la parte que no la ve baja el resultado | 3 de 8 |
| La oración citada de la hoja no se ubica en su texto | 2 de 8 |

La consecuencia es que la carga de la hoja, que es el único trabajo que el sistema le pide a la Comisión para estos puntos, no cambia nada, y la Comisión tiene que resolver cada uno a mano.

## Usuarios y escenarios

**Escenario 1 · la hoja asienta que cumple.** Como evaluador, cuando subo la hoja de compliance de una oferta y la hoja asienta que el control del Registro de Proveedores dio «cumple», necesito que el punto del pliego que pide ese control quede «Cumple», con la oración de la hoja como cita, para no resolverlo a mano.

**Escenario 2 · la hoja asienta que no cumple.** Como evaluador, cuando la hoja asienta que un control dio «no cumple», necesito que el punto quede «No cumple» con la cita de la hoja.

**Escenario 3 · la hoja no trata el control o lo deja pendiente.** Como evaluador, cuando la hoja no nombra el control que pide el punto, o lo asienta como pendiente, necesito que el punto quede sin determinar diciendo que la hoja no lo trata, para saber que falta completarla.

## Requisitos funcionales

| ID | Requisito | Origen normativo |
|---|---|---|
| REQ-258 | Un punto que el pliego marca como consulta externa (catálogo de REQ-237) y cuya oferta tiene hoja de compliance se resuelve con lo que la hoja asienta para ese control: «Cumple» si asienta que cumple, «No cumple» si asienta que no cumple. El resultado lleva como cita la oración literal de la hoja. | Constitución P9; REQ-063, REQ-073 |
| REQ-259 | Para resolver ese punto, la fuente de la verificación es la hoja. Lo que la oferta declare o acompañe sobre el mismo control no lo resuelve ni lo contradice. El resultado no cambia por la cantidad de documentos de la oferta ni por cómo se repartan para leerlos. | Constitución P9 |
| REQ-260 | Si la hoja no trata el control que pide el punto, o lo asienta como pendiente, el punto queda «no determinado» con la explicación de que la hoja no lo trata (la de REQ-073). El sistema no completa ni infiere el control. | Constitución P9 |
| REQ-261 | Un «Cumple» o «No cumple» apoyado en la hoja exige que la cita se ubique en el texto leído de la hoja. Si no se ubica, el punto no se da por resuelto: queda «no determinado» y lo dice. | Constitución P2 (toda afirmación con su cita); ADR-0095 |
| REQ-262 | Un punto externo que además está condicionado (por ejemplo, «en caso de póliza electrónica») conserva lo que ya vale para las condiciones: si la condición no se da, «No aplica»; si se da, se resuelve con la hoja según REQ-258. | REQ-214 y la feature 028 |
| REQ-263 | Sin hoja cargada nada cambia: el punto espera con «Falta la hoja de compliance» (REQ-063). Los puntos que el pliego no marca como externos no cambian con esta feature. | REQ-063, REQ-237 |

## Criterios de aceptación

- **REQ-258.** Dado un punto externo del catálogo y una oferta con una hoja que asienta «CUMPLE» para ese control, cuando el punto se evalúa, entonces queda «Cumple» y su cita es una oración de la hoja. Con una hoja igual que asienta «NO CUMPLE», queda «No cumple».
- **REQ-259.** Dadas dos ofertas con la misma hoja, una con dos documentos y otra con tantos que su lectura se reparte en más de una parte, cuando se evalúa el mismo punto externo, entonces el resultado es el mismo en las dos.
- **REQ-260.** Dada una hoja que no nombra el control, o que lo asienta «PENDIENTE», entonces el punto queda «no determinado» con la explicación de que la hoja no trata ese chequeo, y no queda «Cumple».
- **REQ-261.** Dada una respuesta que concluye con una cita que no está en el texto de la hoja, entonces el punto queda «no determinado».
- **REQ-262.** Dada una oferta cuya garantía no es una póliza electrónica y un punto externo condicionado a que lo sea, entonces queda «No aplica» como hoy.
- **REQ-263.** Dada una oferta sin hoja, entonces sus puntos externos quedan con «Falta la hoja de compliance», igual que antes de la feature.

**Criterio numérico (se escribe antes de medir; ADR-0024).** Sobre el caso cero, con una hoja sintética por oferta que asienta «cumple» en todos los controles: de los 8 puntos externos que se vuelven a evaluar, al menos 7 quedan resueltos («Cumple» o «No aplica»), y ninguno queda «No cumple». Como máximo dos rondas de ajuste.

**Corte vertical previo.** Antes del caso real, el caso chico e inventado de la hoja de compliance que ya está en las pruebas, con tres variantes de hoja: cumple, no cumple y control ausente.

## Requisitos no funcionales

- La evaluación de un punto externo con hoja no tarda más que hoy.
- La regla que decide el resultado no se apoya en una lista de palabras sobre el texto libre que escribe el modelo (ADR-0095): se apoya en el texto del pliego, en el texto de la hoja o en campos cerrados de la respuesta.

## Fuera de alcance

- El botón «Reevaluar» (decisión diferida en la hoja de ruta, 2026-12-13): los puntos que no esperaban la hoja siguen sin releerse al subirla.
- Los puntos que el pliego no marca como externos, aunque la hoja los trate.
- El formato o modelo de planilla que usa la Comisión.
- Que subir varias hojas seguidas pida sola la evaluación de cada una.

## Datos involucrados

Las pruebas usan solo el caso inventado. La medición usa el caso cero, que es local (P4): sus textos no van a tests, commits ni informes. Las hojas de la medición son sintéticas.

## Preguntas abiertas

Ninguna.
