# Tareas 036 · Los puntos externos se resuelven con la hoja de compliance cargada

Plan: `specs/036-externos-con-la-hoja-cargada/plan.md`

Despliegue: aprobado 2026-12-14

> El tablero (`docs/tablero.md`) se genera de este archivo. Al aprobarse el despliegue, la línea de arriba pasa a `Despliegue: aprobado AAAA-MM-DD`.

Estado: revisado por el Coordinador el 2026-12-13

Estados: pendiente · en curso · en verificación · terminada · bloqueada

Dos tareas que no dependen entre sí y no comparten archivos se pueden hacer en paralelo. Las tres de esta feature se encadenan: T-506 es la única que toca la configuración compartida (`settings.py`) y los controles de instrucciones; T-507 y T-508 tocan el código de la lectura y sus pruebas. Verificación plena en las tres (cambia una instrucción y la lógica de lectura). La medición sobre el caso cero la corre el Coordinador al cierre; no es una tarea.

| ID | Tarea | Requisitos | Depende de | Estado |
|---|---|---|---|---|
| T-506 | Redactar la instrucción `hoja-v1`, registrarla con sus controles y subir las reglas a `reglas-v26` | REQ-258, REQ-259, REQ-260, REQ-261 | — | terminada |
| T-507 | Leer el punto externo con hoja en un pedido propio, solo con la hoja, y resolverlo por sus condiciones citadas | REQ-258, REQ-260, REQ-261 | T-506 | terminada |
| T-508 | Probar que el resultado no depende del reparto de la oferta, que la condición manda y que sin hoja nada cambia | REQ-259, REQ-262, REQ-263 | T-507 | terminada |
| T-509 | Decirle al contraste que la cita viene de la hoja de la Comisión y rotular «la hoja no trata este chequeo» solo cuando la lectura dijo que no consta | REQ-258, REQ-260, REQ-261 | T-508 | terminada |

## Detalle

### T-506 · Instrucción `hoja-v1`, su registro y la versión de reglas

- **Requisitos:** REQ-258, REQ-259, REQ-260, REQ-261 (la instrucción es lo que dice cómo se resuelven; el código lo usa T-507).
- **Qué hay que hacer:**
  - Escribir `hoja-v1.md` (unas 15 líneas, sin ejemplos, sin bloque de definiciones): la hoja es la constancia de la consulta que hizo la Comisión; el resultado de cada control es el que la hoja asienta, con su cita copiada letra por letra; la hoja que no trata el control o lo deja pendiente es «no_consta», nunca «no_determinado»; lo que la oferta declare no se usa; `externo` en false, `exigencia` en «condicion», `usa_opcion` en «no_consta». El esqueleto de la salida es el de `evaluacion-v14` (mismo esquema).
  - Registrarla en `ASSESSMENT_PROMPT_VERSIONS` como `"hoja": "hoja-v1"` y subir `ASSESSMENT_RULES_VERSION` a `reglas-v26` con su comentario (la lectura de la hoja cambia el camino del punto).
  - Controles de instrucciones, todos en esta tarea: huella en `tests/fixtures/instrucciones.sha256`; `FROZEN` y el diccionario exacto de versiones en `tests/assessment/test_instrucciones_evaluacion.py`; `SIMPLIFIED`, `SIMPLIFIED_SCHEMAS` (con `tests.test_instrucciones_largo:evaluation_output_schema`) y la lista de topes de 50 y 5.000 en `tests/test_instrucciones_largo.py`; `PUBLICADAS_DESPUES` en `tests/journey/test_evi_preguntas.py`.
  - `revision-instrucciones.md` de la 036: tabla de decisiones desde D-100 (REQ-258 a REQ-261 y el ADR-0095 con sus fuentes) y una fila por oración de la instrucción; las definiciones que redacte el desarrollador, marcadas «pendiente de confirmación del responsable». En `tests/test_instrucciones_revisadas.py`: `REPORT_036`, su lectura sumada a `read_reports()`, las derivadas nuevas en `DERIVED` con la fuente exacta, y las pruebas de la 036 al estilo de las de la 030 (decisiones sin saltos, tabla completa por oración, derivadas pendientes, sin texto de casos).
  - Cambiar `reglas-v25` por `reglas-v26` en las pruebas que lo fijan: `test_comite_t257.py`, `test_esquema_028.py`, `test_hallazgos_t172.py`, `test_schema.py` (buscar `reglas-v25` en `tests/`).
- **Archivos:** `evaluon/assessment/prompts/hoja-v1.md` (nuevo), `evaluon/settings.py`, `specs/036-externos-con-la-hoja-cargada/revision-instrucciones.md` (nuevo), `tests/fixtures/instrucciones.sha256`, `tests/assessment/test_instrucciones_evaluacion.py`, `tests/test_instrucciones_largo.py`, `tests/test_instrucciones_revisadas.py`, `tests/journey/test_evi_preguntas.py`, `tests/assessment/test_comite_t257.py`, `tests/assessment/test_esquema_028.py`, `tests/assessment/test_hallazgos_t172.py`, `tests/assessment/test_schema.py`.
- **Verificación:** falla antes y pasa después: la prueba de la instrucción congelada, la de cobertura del informe (`test_the_review_report_names_every_current_instruction`) y la de versiones exactas fallan con `hoja-v1` en `settings` y sin archivo, sin huella o sin tabla. Después pasan: `pytest tests/test_instrucciones_revisadas.py tests/test_instrucciones_largo.py tests/test_instrucciones_sin_casos.py tests/assessment/test_instrucciones_evaluacion.py tests/tenders/test_esqueleto_salida.py` (agrupar por carpeta), más las cuatro pruebas de `reglas-v26`. Verificación plena.
- **No tocar:** `evaluacion-v14.md` ni ninguna versión publicada; `evaluate.py`, `externals.py` y `rules.py` (T-507); la base y las migraciones.

### T-507 · Leer el punto externo con hoja en un pedido propio

- **Requisitos:** REQ-258, REQ-260, REQ-261
- **Qué hay que hacer:**
  - `externals.sheet_pieces(offer_text, pair)`: las piezas de las hojas `compliance` vigentes y con lectura (sin copias) si el texto del pliego casa con el catálogo (`_found`); `None` si no casa o no hay hoja leída (entonces todo sigue por el camino de hoy).
  - `evaluate.py`: campo `PairData.sheet_read`; en `_read_pair_groups`, después de las guardas de cita y tope, la rama `_read_sheet` (grupos con `documents.plan_groups` sobre un `OfferText` solo con las hojas; `combine.combine` con las páginas sin leer y los documentos sin lectura de las hojas; `group.external = False`; `facts.hoja_compliance`). `_read_group` y `_group_result` reciben `sheet=False`; con `sheet=True`: instrucción `hoja`, sin Portal, respuestas ni normas, esquema sin alias de apoyo, y `pair.norms_given` sin marcar.
  - `externals._sheet_gap`: además de `sin_documento`, convierte `no_determinado` con `sin_dato` cuando `pair.sheet_read`; el resto de las salidas no se toca. Actualizar los docstrings de `externals.py` y `rules.py`.
- **Archivos:** `evaluon/assessment/externals.py`, `evaluon/assessment/services/evaluate.py`, `evaluon/assessment/rules.py` (solo docstring), `tests/assessment/test_externos_hoja.py` (nuevo).
- **Verificación:** el modelo es el doble de `tests/assessment/fakes.py` y la oferta, el caso chico inventado con la hoja armada como en `test_compliance_sheet.py`. Falla antes y pasa después: (1) hoja que asienta «CUMPLE» → «Cumple» con la oración de la hoja como cita (REQ-258); (2) hoja igual que asienta «NO CUMPLE» → «No cumple» (REQ-258); (3) hoja que no nombra el control, y hoja que lo deja «PENDIENTE» → `no_determinado`, `regla = externo_hoja_sin_chequeo`, nunca «Cumple» (REQ-260); (4) respuesta con una cita que no está en la hoja → `no_determinado` con motivo `sin_cita` (REQ-261); (5) el pedido no contiene documentos de la oferta ni Portal, y el paso registra `hoja-v1` (REQ-259, P6). Tests del área, a correr completos: `tests/assessment/test_compliance_sheet.py`, `test_externals.py`, `test_externos_solo_pliego.py`, `test_req239_barrera.py`, `test_verifier.py`, `test_condicion.py` y `test_evaluate.py` (agrupar por carpeta). Verificación plena.
- **No tocar:** `verifier.py`, `consistency.py`, `inclination.py`, `combine.py`, `condition.py`, `guarantee_form.py`, el orden de `RULES`, `evaluacion-v14` y `contraste-v6`; el esquema.

### T-508 · Pruebas de equivalencia, de condición y de no regresión

- **Requisitos:** REQ-259, REQ-262, REQ-263
- **Qué hay que hacer:** pruebas, y el ajuste mínimo en el código de T-507 si alguna falla por un defecto real (el desarrollador lo informa).
  - REQ-259: la misma hoja en una oferta de dos documentos y en otra con documentos que reparten su lectura en varios grupos (reduciendo `ASSESSMENT_GROUP_TOKENS` en la prueba) da el mismo resultado y la misma cita.
  - REQ-262: oferta con pagaré y punto externo de póliza condicionado a que sea electrónica → «No aplica» como antes; con la condición dada y la hoja que asienta «CUMPLE» → «Cumple».
  - REQ-263: oferta sin hoja → «Falta la hoja de compliance» (`externo`); un punto que el pliego no marca como externo, aunque la hoja lo trate, sigue su lectura de siempre; la oferta con una decisión de subsanación y sin hoja no cambia.
  - Corte vertical previo a la medición: las tres variantes de hoja sobre el caso inventado (cumple, no cumple, control ausente) de punta a punta con la cola, como en `test_compliance_sheet.py`.
- **Archivos:** `tests/assessment/test_externos_hoja_equivalencia.py` (nuevo); si hace falta un ajuste, `evaluon/assessment/externals.py` y `evaluon/assessment/services/evaluate.py`.
- **Verificación:** los casos de REQ-259 y REQ-262 fallan si la rama de la hoja leyera también los documentos de la oferta o si `_sheet_gap` pisara un «No aplica»; REQ-263 es de no regresión (pasa antes y después). Suite del área: la de T-507 más el archivo nuevo; la suite completa una sola vez, al final de la tarea. Verificación plena.
- **No tocar:** la instrucción `hoja-v1` ni la configuración (T-506); las pruebas de T-507.

### T-509 · Correcciones de la medición y de la verificación

- **Origen:** primera medición sobre el caso cero (7 de 8: el contraste tomó la constancia de la hoja por una declaración del oferente) y hallazgo H-1 de la verificación de T-507 (rótulo «la hoja no trata este chequeo» cuando la hoja sí lo trata y la cita no se ubicó).
- **Qué se hizo:** el pedido del contraste de un punto leído de la hoja lleva una línea con el origen de la cita (contenido variable; `contraste-v6` no cambia y el pedido de los demás puntos queda idéntico); `_sheet_gap` rotula solo si todas las condiciones son «no consta» y ninguna trae cita no ubicada (campos cerrados, ADR-0095).
- **Archivos:** `evaluon/assessment/prompting.py`, `evaluon/assessment/services/evaluate.py`, `evaluon/assessment/externals.py`, `tests/assessment/test_externos_hoja.py`, `tests/aceptacion/test_036_hoja_externos.py`.
- **Verificación:** `verificacion/T-509.md`.

## Medición sobre el caso cero (2026-12-13)

Umbral escrito en la spec antes de medir: al menos 7 de 8 puntos externos resueltos y ningún «No cumple». Punto de partida (main, antes de la feature): 1 de 8.

| Ronda | Commit medido | Resueltos | «No cumple» | Causa de lo que faltó |
|---|---|---|---|---|
| 1 | `2c06f483` (T-508) | 7 de 8 | 0 | 1: el contraste no corroboró porque tomó la constancia por una declaración del oferente |
| 2 | `e36c68ac` (T-509) | 8 de 8 | 0 | — |

El commit final de la rama (`9151d052`) difiere del medido en la ronda 2 solo en una prueba; no cambia código. Hojas sintéticas, una por oferta, con 7 controles (los que usan información ajena a la oferta). El detalle por punto queda en la carpeta local del Coordinador; el texto del caso no va al repositorio (P4).
