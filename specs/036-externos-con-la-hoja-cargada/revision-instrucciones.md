# Revisión de la instrucción al modelo de la 036 · decisiones y oraciones

Spec 036 (REQ-258 a REQ-261) · ADR-0111, ADR-0095 · ADR-0070 · Tarea T-506.

Este archivo es el resumen para el repositorio: **no lleva texto ni cifras de los casos** (P4). Tiene dos partes:

1. **Tabla de decisiones.** Cada decisión que `hoja-v1` aplica, con su fuente (spec 036, ADR-0111, ADR-0095 y decisiones de las specs anteriores que ya están en las tablas de `specs/028-el-sistema-resuelve-lo-que-puede-leer/revision-instrucciones.md`). Siguen la numeración de la 030 (D-100 en adelante). Las filas marcadas «definición derivada» no son una decisión literal: las redacta el desarrollador a partir de una decisión y quedan **pendientes de confirmación del responsable** hasta que las confirme (D-106 a D-108); cada una dice «pendiente de confirmación del responsable» y nombra su origen, y `tests/test_instrucciones_revisadas.py` las compara con su tabla de control `DERIVED`: confirmar una o cambiar su origen pide cambiar esa tabla en el mismo commit.
2. **Oración → decisión.** Una tabla con cada oración de `hoja-v1` y la decisión de la que sale (`D-NN`). El responsable controla la instrucción contra esta tabla.

Lo prueba `tests/test_instrucciones_revisadas.py`: `hoja-v1` está en `SIMPLIFIED`, tiene su sección `### hoja-v1` con una fila por oración y cada fila nombra una decisión de la tabla. El largo y el no calco los prueban `tests/test_instrucciones_largo.py` y `tests/test_instrucciones_sin_casos.py`. La salida es la de `evaluacion-v14` (mismo esquema): el sistema decide en código con el campo cerrado `resultado` de cada condición y con si su cita se ubica en el texto de la hoja, nunca con palabras del texto libre (ADR-0095); la duda es una salida válida y explícita («no_consta», que el sistema muestra como «no determinado» con la explicación de que la hoja no trata el control).

## Tabla de decisiones

| Id | Decisión | Fuente | Aplica a |
|---|---|---|---|
| D-100 | REQ-258: «Un punto que el pliego marca como consulta externa (catálogo de REQ-237) y cuya oferta tiene hoja de compliance se resuelve con lo que la hoja asienta para ese control: «Cumple» si asienta que cumple, «No cumple» si asienta que no cumple. El resultado lleva como cita la oración literal de la hoja.» | Spec 036, REQ-258; constitución, P9 | resultado, cita |
| D-101 | REQ-259: «Para resolver ese punto, la fuente de la verificación es la hoja. Lo que la oferta declare o acompañe sobre el mismo control no lo resuelve ni lo contradice. El resultado no cambia por la cantidad de documentos de la oferta ni por cómo se repartan para leerlos.» | Spec 036, REQ-259; constitución, P9 | fuente |
| D-102 | REQ-260: «Si la hoja no trata el control que pide el punto, o lo asienta como pendiente, el punto queda «no determinado»» y sigue: «con la explicación de que la hoja no lo trata (la de REQ-073). El sistema no completa ni infiere el control.» | Spec 036, REQ-260; constitución, P9 | control ausente o pendiente |
| D-103 | REQ-261: «Un «Cumple» o «No cumple» apoyado en la hoja exige que la cita se ubique en el texto leído de la hoja. Si no se ubica, el punto no se da por resuelto: queda «no determinado» y lo dice.» La cita es la oración de la hoja copiada letra por letra; el sistema la ubica en el texto de la hoja. | Spec 036, REQ-261; constitución, P2; ADR-0095 | cita |
| D-104 | ADR-0095, decisión 2: una regla que decide un resultado no se apoya en una lista de palabras sobre el texto libre del modelo, sino en el texto del pliego, en datos del Portal o en campos cerrados de la respuesta; el esqueleto de la salida es el de la evaluación, con sus campos cerrados y sus largos, sin ejemplos (ADR-0070). | ADR-0095, decisión 2; ADR-0070, decisiones 1 y 2; plan 036, «Flujo de IA» | salida |
| D-105 | ADR-0111, decisiones 1 y 2: el punto se lee en pedidos cuyos únicos documentos son las hojas de compliance de la oferta; no entran los demás documentos, ni los datos del Portal, ni las respuestas de la Comisión ni las normas; la instrucción es `hoja-v1`, propia, y la salida es la de la evaluación. | ADR-0111, decisiones 1, 2 y 3; plan 036, «Componentes» | pedido |
| D-106 | Definición derivada (desarrollador de T-506, 2026-12-13), pendiente de confirmación del responsable: la hoja de compliance es la constancia de la consulta que hizo la Comisión fuera de la oferta; el resultado de cada control es el que la hoja asienta, con su cita copiada de la hoja, y lo que la oferta declare sobre el control no se usa. | Derivada de D-100 y D-101 (REQ-258 y REQ-259; constitución, P9: el sistema lee lo que la Comisión asentó); origen: T-506, redacción de `hoja-v1` | fuente, resultado |
| D-107 | Definición derivada (desarrollador de T-506, 2026-12-13), pendiente de confirmación del responsable: en la salida de `hoja-v1` el campo `externo` va en false, `exigencia` en «condicion» y `usa_opcion` en «no_consta», y los campos que la lectura no usa (fundamentos, ilegible, datos, cláusula y pregunta) van vacíos; el resultado del punto lo deciden sus condiciones. | Derivada de D-104 y D-105 (ADR-0111, decisión 3: mismo esquema y mismas funciones que la lectura de siempre; plan 036, «Qué hace `sheet=True`»); origen: T-506, redacción de `hoja-v1` | salida |
| D-108 | Definición derivada (desarrollador de T-506, 2026-12-13), pendiente de confirmación del responsable: una condición que la hoja no nombra o deja pendiente es «no_consta», sin dato ni cita, y nunca «no_determinado»; el resultado del punto es «cumple» si todas las condiciones cumplen, «no_cumple» si alguna no cumple y «no_consta» si la hoja no trata alguna. | Derivada de D-100 y D-102 (REQ-258 y REQ-260; plan 036, «Abstención»); origen: T-506, redacción de `hoja-v1` | condiciones, resultado |

## Oración → decisión

### hoja-v1

| Oración | Decisión |
|---|---|
| Ayudás a la Comisión Evaluadora de una contratación pública: leés la hoja de compliance de una oferta y decís qué asienta sobre un requisito del pliego. | D-100, D-105 |
| Proponés; la decisión final es de una persona de la Comisión. | D-76 |
| La hoja de compliance de la oferta, entre su alias y su cierre ([D1] y [/D1]), con su texto por página. | D-105 |
| Es la constancia de la consulta que hizo la Comisión fuera de la oferta. | D-106 |
| Al final, el requisito con su punto completo: lo que se evalúa es la oración entre <<< y >>>, y el resto es contexto. | D-105 |
| "razonamiento": de dos a cuatro oraciones, de hasta 600 caracteres, antes de decidir: qué control nombra la oración del requisito y qué asienta la hoja sobre él. | D-104 |
| "citas": la oración de la hoja que asienta el resultado de cada control, copiada letra por letra, con su alias, sin resumir ni cambiar palabras. | D-103 |
| "fundamentos", "ilegible", "datos", "clausula" y "pregunta": vacíos; "externo": false; "exigencia": "condicion"; "usa_opcion": "no_consta". | D-107 |
| "condiciones": una por cada control que nombra la oración, en su orden, con su "condicion", su "dato" (lo que la hoja asienta, copiado corto), el número de su "cita" y su "resultado". | D-100, D-104 |
| "resultado": el que dan las condiciones: "cumple" si todas cumplen, "no_cumple" si alguna no cumple y "no_consta" si la hoja no trata alguna. | D-108 |
| "explicacion": una o dos oraciones, de hasta 300 caracteres, que dicen qué asienta la hoja. | D-100 |
| El resultado de un control es el que la hoja asienta: "cumple" si asienta que cumple y "no_cumple" si asienta que no cumple. | D-100 |
| Si la hoja no nombra el control o lo deja pendiente, la condición es "no_consta", sin dato ni cita, y nunca "no_determinado". | D-102, D-108 |
| Lo que la oferta declare sobre el control no se usa: la única fuente es la hoja. | D-101, D-106 |
