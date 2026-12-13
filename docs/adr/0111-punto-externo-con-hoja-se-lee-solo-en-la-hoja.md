# ADR-0111 · Un punto externo con la hoja cargada se lee en un pedido propio, solo con la hoja y con instrucción propia

Estado: aceptado · Fecha: 2026-12-13 · Decidió: Coordinador, dentro del plan 036 (decisión técnica; el qué lo decidió el responsable en la spec 036)

## Contexto

La spec 036 pide que un punto externo del catálogo (REQ-237) con la hoja de compliance cargada se resuelva con lo que la hoja asienta (REQ-258), sin que lo cambie lo demás que traiga la oferta ni cómo se reparta su lectura (REQ-259). Hoy el punto se lee como cualquier otro, con todos los documentos de la oferta repartidos en grupos y con la instrucción `evaluacion-v14`. La medición del 2026-12-13 sobre el caso cero (8 puntos) dio tres causas: la instrucción manda «no determinado» en todo punto externo (6 de 8), la hoja entra en un solo grupo y los grupos sin hoja bajan el resultado al unirlos (3 de 8), y la cita de la hoja no se ubica (2 de 8).

## Decisión

1. Si el texto del pliego casa con el catálogo y la oferta tiene hoja leída, el punto se lee en pedidos cuyos únicos documentos son las hojas de la oferta. No entran los demás documentos, ni los datos del Portal, ni las respuestas de la Comisión ni las normas.
2. Esos pedidos usan una instrucción nueva, `hoja-v1` (`ASSESSMENT_PROMPT_VERSIONS["hoja"]`). La hoja es la constancia de la consulta que hizo la Comisión; el resultado de cada control es el que la hoja asienta, con su cita literal; si la hoja no lo trata o lo deja pendiente, «no_consta». `evaluacion-v14` no se toca.
3. La salida, la ubicación de la cita, el resultado por condición y la unión de grupos son los de la lectura de siempre (mismo esquema y mismas funciones). Un «Cumple» o «No cumple» exige condición con dato y cita ubicada en la hoja; sin eso queda «no determinado» (REQ-261). Con la hoja que no trata el control, el motivo es el de hoy (`externo_hoja_sin_chequeo`, REQ-260).
4. El «Cumple» de la hoja sigue pasando por el contraste de siempre. La segunda lectura externa y el verificador siguen excluyendo los requisitos externos y los documentos `compliance`.
5. Las reglas fijas conservan su orden: la forma de garantía no elegida y la condición que no se da van antes que `externals.rule` y no cambian (REQ-262).

## Alternativas

- **A. Pedido propio solo con la hoja e instrucción nueva (elegida).** Se gana que el resultado no depende de cuántos documentos tenga la oferta ni de cómo se repartan, que el pedido es chico (no tarda más que hoy) y que el resto de los puntos no cambia. Se pierde una instrucción más para revisar y congelar (50 líneas, sus filas «oración → decisión») y un camino más en la lectura.
- **B. `evaluacion-v15` sin la línea que ordena «no determinado» en lo externo, y la hoja entra en todos los grupos.** Se gana no tener instrucción nueva y que la hoja la vean todos los grupos. Se pierde: toca la instrucción que decide todos los puntos (cada punto exige verificación y medición plenas), la hoja se repite en cada grupo (más tokens) y la oferta con muchos documentos sigue leyéndose en partes, con lo que el resultado puede cambiar por el reparto (REQ-259 queda sin garantía).
- **C. Resolverlo en código: buscar en la hoja la línea de cada control y leer «CUMPLE» o «NO CUMPLE».** Se gana velocidad y ningún modelo. Se pierde que depende de palabras sobre texto libre y de la forma de la planilla de la Comisión, lo que prohíbe el ADR-0095; y el formato de la planilla queda fuera de esta feature.
- **D. Dejar los grupos como están y que la unión (`combine`) ignore a los grupos sin hoja.** Arregla una de las tres causas, no la de la instrucción ni la de la cita, y mete una excepción dentro de la unión que vale para todos los puntos.

## Consecuencias

- Una instrucción nueva (`hoja-v1`) con su huella congelada, su tabla «oración → decisión» y sus definiciones derivadas pendientes de confirmación del responsable, como las de las features anteriores.
- `ASSESSMENT_RULES_VERSION` pasa a `reglas-v26`.
- Sin esquema ni migraciones: se reutiliza el propósito de paso `grupo` y el esquema de la lectura.
- Reversible: quitar la rama de lectura de la hoja devuelve el punto al camino anterior.
- Medición al cierre sobre el caso cero (umbral de la spec: al menos 7 de 8 resueltos y ninguno «No cumple», máximo dos rondas).
