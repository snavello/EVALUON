# Revisión de las instrucciones al modelo de la 030 · decisiones y oraciones

Spec 030 (REQ-217) · ADR-0101, ADR-0095 · ADR-0070 · Tarea T-426.

Este archivo es el resumen para el repositorio: **no lleva texto ni cifras de los casos** (P4). Tiene dos partes:

1. **Tabla de decisiones.** Cada decisión que las dos instrucciones de la clasificación de documentos aplican, con su fuente (spec 030, ADR-0101, ADR-0095, constitución y decisiones de las specs anteriores que ya están en las tablas de `specs/016-calidad-medible/revision-instrucciones.md` y `specs/028-el-sistema-resuelve-lo-que-puede-leer/revision-instrucciones.md`). Siguen la numeración de la 028 (D-89 en adelante). Las filas marcadas «definición derivada» no son una decisión literal: las redacta el desarrollador a partir de una decisión y quedan **pendientes de confirmación del responsable** hasta que las confirme (D-92 y D-93); cada una dice «pendiente de confirmación del responsable» y nombra su origen, y `tests/test_instrucciones_revisadas.py` las compara con su tabla de control `DERIVED`: confirmar una o cambiar su origen pide cambiar esa tabla en el mismo commit.
2. **Oración → decisión, por instrucción.** Por cada instrucción, una tabla con cada oración y la decisión de la que sale (`D-NN`). El responsable controla la instrucción contra esta tabla.

Lo prueba `tests/test_instrucciones_revisadas.py`: cada versión de `SIMPLIFIED` tiene su sección `### <versión>` con una fila por oración, y cada fila nombra una decisión de la tabla. El largo y el no calco los prueban `tests/test_instrucciones_largo.py` y `tests/test_instrucciones_sin_casos.py`. La salida de las dos instrucciones es una lista cerrada, sin texto libre: el sistema decide en código con esos campos (ADR-0095) y la duda es una salida válida y explícita («no se» y, ante la duda, la clase que no sale); lo que el modelo no contesta con un valor de la lista no cuenta y el documento no sale.

## Tabla de decisiones

| Id | Decisión | Fuente | Aplica a |
|---|---|---|---|
| D-89 | REQ-217: «Nunca salen: […] los documentos de cumplimiento tributario, previsional o de sanciones y los documentos de identidad de personas. A estos cuatro últimos los reconoce el sistema, que clasifica cada archivo de la oferta con su lectura local en una lista cerrada; un archivo de clasificación dudosa no sale.» La lista cerrada es tributario, previsional, sanciones, identidad u otro; los cuatro primeros no salen y, ante la duda, tampoco. | Spec 030, REQ-217 y pregunta 5 (2026-12-08, «Lo clasifica el sistema»); ADR-0101, decisión 1; constitución, P4 | clase del documento, control |
| D-90 | ADR-0101, alternativa A: cada documento se parte en ventanas de páginas; la primera lectura devuelve un campo cerrado con una de las cinco clases; la segunda, de control y en toda ventana (también en las que la primera llamó «otro»), devuelve por cada una de las cuatro clases excluidas «si», «no» o «no_se». El documento es «otro» solo si todas las ventanas dieron «otro» y «no» a las cuatro; cualquier otra cosa lo deja «dudoso» y no sale. | ADR-0101, alternativa A y decisión 1 y 2; plan 030, «Clasificación local de documentos» | clase del documento, control |
| D-91 | ADR-0095, punto 2 y ADR-0070: el código decide con campos cerrados de la respuesta y nunca con palabras de un texto libre; por eso la salida de cada instrucción es solo el valor de la lista, sin razonamiento ni explicación, sin ejemplos y con el esqueleto de la salida con marcadores. | ADR-0095, decisión 2; ADR-0070, decisiones 1 y 2; plan 030, «Clasificación local de documentos» | clase del documento |
| D-92 | Definición derivada (desarrollador de T-426, 2026-12-08), pendiente de confirmación del responsable: las cuatro clases en términos generales: «tributario» es una constancia, un certificado o una consulta de la situación impositiva de una persona o empresa, o de lo que debe al organismo recaudador de impuestos; «previsional», una constancia, un certificado o un formulario de aportes, contribuciones o situación ante la seguridad social; «sanciones», un certificado o una constancia de antecedentes, sanciones, inhabilitaciones o deudas de una persona o empresa ante el Estado o sus registros; «identidad», un documento que identifica a una persona (de identidad, pasaporte, licencia de conducir) o su copia, o una página con sus datos personales de identificación; «otro» es cualquier otra cosa. | Derivada de D-89 (REQ-217: «cumplimiento tributario, previsional o de sanciones y documentos de identidad de personas»); origen: T-426, redacción de `clase-documento-v1` y `clase-documento-control-v1` | clase del documento, control |
| D-93 | Definición derivada (desarrollador de T-426, 2026-12-08), pendiente de confirmación del responsable: algo de una clase que no sale, aunque sea una parte de las páginas, hace que no sea «otro»: en la primera lectura se elige esa clase y, si se duda entre «otro» y una de las cuatro, la clase; en el control, «si» si las páginas traen algo de la clase o pueden leerse así, «no» solo si se leyó todo lo recibido y no trae nada de esa clase, «no_se» si no se puede decidir, y ante la duda nunca «no». | Derivada de D-89 y D-90 (ADR-0101: el error caro es dejar salir un documento de esas clases, no excluir uno de más; constitución P4); origen: T-426, redacción de `clase-documento-v1` y `clase-documento-control-v1` | clase del documento, control |

## Oración → decisión, por instrucción

### clase-documento-v1

| Oración | Decisión |
|---|---|
| Ayudás a la Comisión Evaluadora de una contratación pública: leés unas páginas de un documento que presentó un oferente y decís de qué clase es. | D-89, D-90 |
| No evaluás la oferta ni decidís nada. | D-76 |
| Proponés; la decisión final es de una persona de la Comisión. | D-76 |
| El mensaje trae las páginas entre <<< y >>>. | D-90 |
| Una página marcada "no se pudo leer" no tiene texto. | D-79 |
| "clase": una de estas cinco, la que mejor describe lo que traen las páginas. | D-89, D-90, D-91 |
| "tributario": una constancia, un certificado o una consulta de la situación impositiva de una persona o empresa, o de lo que debe al organismo recaudador de impuestos. | D-89, D-92 |
| "previsional": una constancia, un certificado o un formulario de aportes, contribuciones o situación ante la seguridad social. | D-89, D-92 |
| "sanciones": un certificado o una constancia de antecedentes, sanciones, inhabilitaciones o deudas de una persona o empresa ante el Estado o sus registros. | D-89, D-92 |
| "identidad": un documento que identifica a una persona (de identidad, pasaporte, licencia de conducir) o su copia, o una página con sus datos personales de identificación. | D-89, D-92 |
| "otro": cualquier otra cosa. | D-89, D-92 |
| Si las páginas traen algo de una de las cuatro primeras clases, aunque sea una parte, elegí esa clase y no "otro". | D-89, D-93 |
| Si dudás entre "otro" y una de las cuatro, elegí la clase y no "otro". | D-89, D-93 |

### clase-documento-control-v1

| Oración | Decisión |
|---|---|
| Ayudás a la Comisión Evaluadora de una contratación pública: hacés una segunda lectura de control de unas páginas de un documento que presentó un oferente. | D-90 |
| Por cada una de cuatro clases de documento, decís si las páginas traen algo de esa clase. | D-90, D-93 |
| No evaluás la oferta ni decidís nada. | D-76 |
| Proponés; la decisión final es de una persona de la Comisión. | D-76 |
| El mensaje trae las páginas entre <<< y >>>. | D-90 |
| Una página marcada "no se pudo leer" no tiene texto. | D-79 |
| "tributario": una constancia, un certificado o una consulta de la situación impositiva de una persona o empresa, o de lo que debe al organismo recaudador de impuestos. | D-89, D-92 |
| "previsional": una constancia, un certificado o un formulario de aportes, contribuciones o situación ante la seguridad social. | D-89, D-92 |
| "sanciones": un certificado o una constancia de antecedentes, sanciones, inhabilitaciones o deudas de una persona o empresa ante el Estado o sus registros. | D-89, D-92 |
| "identidad": un documento que identifica a una persona (de identidad, pasaporte, licencia de conducir) o su copia, o una página con sus datos personales de identificación. | D-89, D-92 |
| "si" si las páginas traen algo de esa clase, aunque sea una parte, o si pueden leerse así. | D-90, D-93 |
| "no" solo si leíste todo lo que recibiste y no trae nada de esa clase. | D-90, D-93 |
| "no_se" si no podés decidirlo. | D-90, D-93 |
| Si dudás, respondé "si" o "no_se", nunca "no". | D-89, D-93 |
