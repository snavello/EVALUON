# Plan 036 · Los puntos externos se resuelven con la hoja de compliance cargada

Estado: aprobado por el responsable el 2026-12-13 (delegación del 2026-12-10) · Fecha: 2026-12-13 · Aprobó: responsable del proyecto

Spec: `specs/036-externos-con-la-hoja-cargada/spec.md` · Carril completo (ADR-0081) · Decisión: ADR-0111

## Resumen del enfoque

Hoy un punto externo con hoja se lee «como cualquier otro»: todos los documentos de la oferta, repartidos en grupos, con `evaluacion-v14` (`evaluon/assessment/services/evaluate.py`, `_read_pair_groups`). Fallan las tres causas de la spec: la línea 15 de `evaluacion-v14.md` ordena «no_determinado» con `externo` en true; la hoja entra en un solo grupo y los otros bajan el resultado al unirlos (`combine.combine`); y la cita de la hoja a veces no se ubica.

La solución es una rama nueva y corta dentro de `_read_pair_groups`: si el texto del pliego casa con el catálogo (`externals.match`) y la oferta tiene hoja leída, el punto se lee en pedidos cuyos únicos documentos son las hojas, con una instrucción propia `hoja-v1`. Todo lo demás es lo que ya existe: el mismo esquema de salida, la misma ubicación de citas, el mismo resultado por condición (`_check_conditions`), la misma unión de grupos y el mismo contraste. No cambian la matriz, el esquema de la base, `evaluacion-v14`, el verificador ni la segunda lectura externa. Sin hoja el punto sigue esperando con «Falta la hoja de compliance».

## Componentes

| Parte | Qué cambia |
|---|---|
| `evaluon/assessment/prompts/hoja-v1.md` (nuevo) | La instrucción de la lectura de la hoja (ver «Flujo de IA»). |
| `evaluon/settings.py` | `ASSESSMENT_PROMPT_VERSIONS["hoja"] = "hoja-v1"`; `ASSESSMENT_RULES_VERSION = "reglas-v26"`. |
| `evaluon/assessment/externals.py` | `sheet_pieces(offer_text, pair)`: devuelve las piezas de las hojas vigentes de la oferta si el texto del pliego casa con el catálogo y hay hoja leída; si no, `None`. `_sheet_gap` suma un caso (ver «Reglas»). |
| `evaluon/assessment/services/evaluate.py` | `PairData.sheet_read` (bool). Rama en `_read_pair_groups` (`_read_sheet`). `_read_group` y `_group_result` reciben `sheet=False`. |
| `evaluon/assessment/rules.py` | Solo el docstring (el orden de `RULES` no cambia). |

Comunicación: `_read_pair_groups` pregunta a `externals.sheet_pieces`; con piezas, `_read_sheet` arma los grupos de hoja (`documents.plan_groups` sobre un `OfferText` solo con las hojas), los pide con `_read_group(..., sheet=True)` y une con `combine.combine` pasando solo las páginas sin leer y los documentos sin lectura de las hojas. El resto del recorrido (contraste, `rules.apply`, ausencia, partes impuestas, verificador) sigue igual.

### Qué hace `sheet=True` en `_group_result`

- Instrucción: `prompting.load_prompt("hoja")` y `prompt_record("hoja")` en vez de `"evaluacion"` (el registro del paso, `step.parsed["instruccion"]`, dice cuál se usó).
- No entran al pedido el Portal, las respuestas de la Comisión ni las normas: la hoja es la única fuente (REQ-259). El esquema se arma con `evaluation_schema(list(doc_map), [], [])`. `pair.norms_given` no se marca (P6: no se mandaron normas).
- Después de la lectura, `group.external` se pone en `False` en todos los grupos (el campo `externo` no decide nada, como hoy cuando la hoja ya está: `evaluate.py` 1130 a 1133).
- `pair.sheet_read = True` y `pair.combined.facts["hoja_compliance"] = {"documentos": [ids], "instruccion": "hoja-v1"}` (P6; sin `regla`, para no cambiar cómo tratan el punto el verificador, la consistencia ni la barrera de reglas).

## Modelo de datos

Sin cambios de esquema ni migraciones. El paso queda con el propósito `grupo` (el mismo de la lectura); la instrucción distinta se ve en `Step.parsed["instruccion"]`, y `Run.prompt_versions` registra `hoja-v1` automáticamente porque sale de `ASSESSMENT_PROMPT_VERSIONS`.

## Flujo de IA

- **Recuperación:** ninguna. Los documentos son las hojas `compliance` vigentes de la oferta (`offer_text.documents` con `kind == compliance`, sin copias). Una hoja grande ya viene en ventanas (`offer_text.pieces`); si no entran en un pedido se reparten con `plan_groups`, y la unión no baja el resultado por un grupo sin línea del control (un grupo «no consta» no cuenta contra uno que concluye).
- **Generación:** `hoja-v1`, de unas 15 líneas, sin ejemplos y sin definiciones comunes (límite de 50 líneas y 5.000 caracteres). Dice: la hoja es la constancia de la consulta que hizo la Comisión; el resultado de cada control que nombra la oración del pliego es el que la hoja asienta («cumple» o «no_cumple»); si la hoja no trata el control o lo deja pendiente, «no_consta»; nunca «no_determinado»; lo que la oferta declare no se usa; cada condición con su dato y su cita copiada letra por letra; `externo` en false, `exigencia` en «condicion», `usa_opcion` en «no_consta» y los campos que no usa, vacíos. El esqueleto de la salida es el de `evaluacion-v14` (mismo esquema).
- **Cita:** la ubica `citing.locate_quote` sobre el texto de la hoja, como siempre. Una condición «cumple» o «no cumple» sin dato o sin cita ubicada pasa a «no determinado» (`_check_conditions`); el resultado del grupo es el más conservador entre el del modelo y el de sus condiciones; un «cumple» sin ninguna cita ubicada se reintenta una vez y, si sigue, queda «no determinado» con el motivo `sin_cita` (REQ-261).
- **Abstención:** hoja sin el control o con «pendiente» (el modelo contesta «no_consta»): con `exigencia` «condicion» la unión da `no_determinado` con `sin_dato`, y `_sheet_gap` lo convierte en «La hoja de compliance de la oferta no trata este chequeo» (REQ-260). Si la hoja misma tiene páginas que no se leyeron, el motivo sigue siendo la lectura incompleta, no «la hoja no lo trata».
- **Barrera del «Cumple» (ADR-0095):** el «Cumple» de la hoja pasa por el contraste de siempre (`contraste-v6`), que comprueba que la oración citada sostenga la conclusión. Si no la corrobora, el punto queda sin corroborar y, por la feature 034, como «Probablemente cumple» (evidencia: grupo «cumple» con cita ubicada; `inclination.py` lee solo campos cerrados y no cambia).

Ninguna regla se apoya en palabras del texto libre del modelo: decide el campo cerrado `resultado` de cada condición, si su cita se ubicó en el texto de la hoja y, para elegir la rama, el texto del pliego contra el catálogo (que ya existe).

## Reglas fijas: orden y convivencia (REQ-262)

El orden de `rules.RULES` no cambia: forma de garantía no elegida, condición que no se da, presentación, externo, técnico, ilegible, cuentas, Portal, firma y ausencia. La lectura de la hoja ocurre antes (es la lectura del par, no una regla), así que:

- La forma de garantía no elegida y la condición que no se da (`guarantee_form.rule`, `condition.rule`) se aplican después sobre `pair.combined` y ganan, como hoy: una póliza electrónica condicionada que no se da queda «No aplica» (la condición se comprueba antes, contra todos los documentos de la oferta: `_verify_conditions`, que no se toca).
- Si la condición se da, `condition.rule` no decide y queda el resultado de la hoja.
- `externals.rule` (regla 4) sigue sin hoja igual que antes. Con hoja, `_sheet_gap` solo toca resultados sin conclusión: el caso de hoy (`sin_documento`) y, para los puntos leídos de la hoja (`pair.sheet_read`), `no_determinado` con `sin_dato`. No toca `cumple`, `no_cumple`, `contradiccion`, `lectura_incompleta`, `sin_cita` ni `sin_corroborar`.

## Segunda lectura, verificador, consistencia y probables

- `verifier.skip_reason` (líneas 227 a 231) no cambia: un punto cuyo texto casa con el catálogo sigue saliendo como `requisito_externo` y los documentos `compliance` como `documento_compliance`. La segunda lectura externa tampoco ve la hoja. Nada de la hoja sale del equipo (P4).
- Consistencia entre ofertas (`consistency.py`): el «Cumple» de la hoja es un punto exceptuado por la puerta (`requisito_externo`), igual que hoy; no suma al conteo de los que pasaron el verificador. Sin cambios.
- Probables (feature 034): un «Cumple» de la hoja no es candidato; un punto de la hoja que quedó `sin_corroborar` o `no_determinado` por cita sin ubicar entra a `inclination.py` con sus campos cerrados, sin cambios. Un punto que queda con el motivo `externo` (sin hoja) sigue sin clasificarse.

## Registro de auditoría (P6)

Cada pedido de la hoja queda como paso con su pedido completo, los documentos que entraron (solo hojas), la instrucción `hoja-v1` con su huella, la salida cruda y la interpretada; el resultado guarda `facts.hoja_compliance` y, cuando la hoja no trata el control, `regla = externo_hoja_sin_chequeo` como hoy. `ASSESSMENT_RULES_VERSION` sube a `reglas-v26`.

## Controles de las instrucciones (qué hay que actualizar)

Una instrucción nueva es una versión nueva (no se edita ninguna publicada). La tarea T-506 lo hace todo junto:

1. `tests/fixtures/instrucciones.sha256`: la huella de `hoja-v1.md`.
2. `tests/assessment/test_instrucciones_evaluacion.py`: `FROZEN["hoja-v1"]` y el diccionario exacto de `ASSESSMENT_PROMPT_VERSIONS`.
3. `tests/test_instrucciones_largo.py`: `SIMPLIFIED["hoja-v1"]`, `SIMPLIFIED_SCHEMAS["hoja-v1"]` (el esquema de la evaluación, `evaluation_output_schema`) y la lista de topes de 50 líneas y 5.000 caracteres.
4. `specs/036-externos-con-la-hoja-cargada/revision-instrucciones.md` (nuevo): tabla de decisiones (D-100 en adelante, siguiendo la 030) y una fila por oración de `hoja-v1`; sin texto de casos. Las definiciones redactadas por el desarrollador van «pendientes de confirmación del responsable».
5. `tests/test_instrucciones_revisadas.py`: `REPORT_036` sumado a `read_reports()`, las derivadas nuevas en `DERIVED` con su fuente, y las pruebas de la 036 al estilo de las de la 030.
6. `tests/journey/test_evi_preguntas.py`: `PUBLICADAS_DESPUES` suma `hoja-v1.md`.
7. Las pruebas que fijan `reglas-v25` pasan a `reglas-v26`: `tests/assessment/test_comite_t257.py`, `test_esquema_028.py`, `test_hallazgos_t172.py`, `test_schema.py`.
8. `tests/test_instrucciones_sin_casos.py` corre solo sobre `SIMPLIFIED`: la instrucción no puede calcar texto del caso chico ni del corpus.

## Cobertura de requisitos

| Requisito | Cómo se resuelve | Cómo se verifica |
|---|---|---|
| REQ-258 | Rama de lectura de la hoja con `hoja-v1`; el resultado sale de las condiciones con cita ubicada en la hoja (`_read_sheet`, `_group_result(sheet=True)`) | T-507: caso inventado con hoja «cumple» y con hoja «no cumple»; la cita es una oración de la hoja |
| REQ-259 | Solo las hojas entran al pedido; unión que no baja por grupos sin línea del control; sin Portal, respuestas ni normas | T-508: la misma hoja con dos documentos y con documentos que reparten la lectura en varios grupos da el mismo resultado; el pedido no lleva documentos de la oferta |
| REQ-260 | `no_consta` en la instrucción y conversión en `_sheet_gap` | T-507: hoja que no nombra el control y hoja «pendiente» dan `no_determinado` con `externo_hoja_sin_chequeo` y nunca «Cumple» |
| REQ-261 | Citas ubicadas por `citing.locate_quote`; `_check_conditions` y `sin_cita` | T-507: respuesta con cita que no está en la hoja deja `no_determinado` |
| REQ-262 | Orden de reglas sin cambios; la condición y la forma de garantía se aplican sobre el resultado de la hoja | T-508: oferta con pagaré y punto externo de póliza condicionado queda «No aplica»; con la condición dada, queda el resultado de la hoja |
| REQ-263 | Sin hoja, `externals.sheet_pieces` devuelve `None` y todo sigue por el camino anterior | T-508: oferta sin hoja deja «Falta la hoja de compliance»; los puntos no externos no cambian; los tests actuales de `test_compliance_sheet.py` y `test_externals.py` siguen en verde |
| RNF 1 (no tarda más) | Un pedido corto, solo con la hoja, en vez de uno por grupo de toda la oferta | Medición al cierre (tiempo por punto) |
| RNF 2 (ADR-0095) | Decide el campo cerrado y la cita ubicada | Revisión de la tabla de la instrucción y T-507 |

## Verificación contra la constitución

| Principio | Cumple | Nota |
|---|---|---|
| P2 Trazabilidad | sí | Cada requisito con tarea y test; commits `T-NNN (REQ-NNN)`. |
| P3 Recomienda, la Comisión decide | sí | Todo «Cumple» o «No cumple» lleva la cita de la hoja; sin cita ubicada, «no determinado». |
| P4 Datos | sí | Pruebas con el caso inventado; la hoja se lee solo con IA local y no sale del equipo; el texto del caso real no va a tests ni documentos. |
| P5 Local y reproducible | sí | Camino de pliegos y ofertas sin servicios externos; ningún componente nuevo. |
| P6 Auditoría | sí | Instrucción versionada con huella en cada paso, `facts.hoja_compliance`, `reglas-v26`. |
| P7 Evals | sí | Medición sobre el caso cero al cierre, con umbral escrito antes. |
| P9 Hojas de compliance | sí | El sistema lee lo que la Comisión asentó; no infiere ni completa el control. |
| P10 Simplicidad | sí | Una rama de lectura, una instrucción corta; mismo esquema y mismas funciones; sin nueva regla ni tabla. |

## Decisiones

ADR-0111 (aceptado): el punto externo con hoja se lee en un pedido propio, solo con la hoja y con instrucción propia.

## Medición al cierre (la corre el Coordinador, no es una tarea)

Caso cero en el clon con una hoja sintética por oferta que asienta «cumple» en cada control, antes de cualquier ajuste: de los 8 puntos externos que se vuelven a evaluar, al menos 7 resueltos («Cumple» o «No aplica») y ninguno «No cumple»; máximo dos rondas. Antes de cada ronda, un guion de solo lectura sobre las salidas guardadas con el conteo por causa. Aviso del plan: dos de las fallas medidas (citas que no se ubican) vienen en parte del formato de la hoja de prueba, que se corrige aparte; si esa causa domina, no se ajusta la instrucción por ella.

## Riesgos

| Riesgo | Impacto | Mitigación |
|---|---|---|
| El modelo cita la hoja con una oración que no se ubica (formato de la hoja de prueba) | Puntos que quedan `no_determinado` con `sin_cita` y no llegan a 7 de 8 | Es la salida correcta (REQ-261). Una sola oración citada, copiada letra por letra, en la instrucción; el formato de la hoja se corrige aparte, fuera de esta feature. |
| El contraste no corrobora un «Cumple» de la hoja (la oración dice solo «CUMPLE» sin el control) | Punto «sin corroborar» → «Probablemente cumple», no «Cumple» | Es el comportamiento de la barrera. Si domina en la medición, se mira por conteo antes de tocar `contraste-v6` (no se toca en esta feature). |
| Hoja con muchos controles y un pliego con varias condiciones por punto | Una condición sin línea en la hoja deja el punto en `no_determinado` | Correcto por REQ-260: la hoja no lo trata. La explicación nombra el chequeo. |
| `_sheet_gap` ahora también convierte `sin_dato` en los puntos de la hoja | Un `sin_dato` por otra causa se rotula «la hoja no trata este chequeo» | Solo se aplica con `sheet_read` y sin lectura incompleta; la ficha conserva `facts.hoja_compliance` y los pasos para ver la causa. |
| El aviso de páginas sin leer de otros documentos (`facts.lectura`, `reach.record`) aparece en un punto leído solo de la hoja | Aviso informativo que no cambia el resultado | No decide nada; se deja como está (P10). |
| Hoja subida sin lectura todavía | `combine` da lectura incompleta | Mismo comportamiento que cualquier documento sin leer; el punto se reevalúa al terminar la lectura. |
| Muchos tests fijan versiones (`reglas-v25`, lista de instrucciones) | Tarea larga en archivos mecánicos | T-506 los reúne en una sola tarea y sola toca la configuración. |
