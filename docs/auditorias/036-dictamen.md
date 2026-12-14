# Dictamen de auditoría de fallas · Feature 036 (los puntos externos se resuelven con la hoja cargada)

- **Alcance:** `specs/036-externos-con-la-hoja-cargada/`, rango `c6c1e5a1..77020fd7` de main (9 commits propios más merges). Código tocado: `evaluon/assessment/externals.py`, `evaluon/assessment/prompting.py`, `evaluon/assessment/services/evaluate.py`, `evaluon/assessment/rules.py` (solo docstring), `evaluon/settings.py` y la instrucción nueva `evaluon/assessment/prompts/hoja-v1.md`. Además, tests nuevos (`tests/assessment/test_externos_hoja.py`, `test_externos_hoja_equivalencia.py`, `tests/aceptacion/test_036_hoja_externos.py`) y controles de instrucciones. Encuadre: auditoría de fallas (ADR-0036, ADR-0052), lectura estática del repositorio.
- **Resultado:** aprobado con observaciones

## Hallazgos

Sin hallazgos que impidan funcionar o expongan datos.

1. **Informativo · P7 (verificación no corrida por el auditor).** No corrió la suite ni las evals: su copia de trabajo no tenía `django` instalado y el encargo excluía levantar contenedores y el motor de IA. La conclusión se apoya en lectura del código y de los tests.
2. **Informativo · P7, tests con `skip` condicional, `tests/test_instrucciones_revisadas.py`** (tres `pytest.skip`: «specs/ no está montada en este entorno» dos veces, y «corpus/casos/ no está montado en este entorno»). Son condicionales al entorno, no desactivan nada de forma incondicional. Conviene confirmar en la suite completa del cierre que esos tests corrieron.

## Lo que se controló y está bien

- **REQ-258 / REQ-261 (resultado con cita de la hoja):** `externals.sheet_pieces` solo devuelve piezas si el texto del pliego casa con el catálogo (`_found`) y hay hoja de compliance con lectura. La decisión sale del texto del pliego y de los documentos de la oferta, no de lo que escribe el modelo (ADR-0095). La condición cuya cita no se ubicó queda marcada `cita_no_ubicada` (`evaluate.py:838`). El test `test_req261_a_cumple_never_comes_out_of_the_sheet_without_a_located_citation` afirma que sin cita ubicada no queda «Cumple».
- **REQ-259 (independencia del reparto de la oferta):** `_read_sheet` arma un `OfferText` solo con las hojas, recalcula los grupos solo sobre ellas y filtra las páginas sin leer y los documentos sin lectura a los de las hojas. El pedido de la hoja no lleva Portal, respuestas ni normas, y no marca `norms_given` (P6).
- **REQ-260 (la hoja no trata el control):** `_sheet_gap` rotula «la hoja no trata este chequeo» solo si `pair.sheet_read`, el resultado es `no_determinado` con `sin_dato` y todas las condiciones tienen resultado cerrado `no_consta` sin cita no ubicada (`_sheet_says_nothing`, campos cerrados). No toca «Cumple», «No cumple», contradicción, lectura incompleta, `sin_cita` ni `sin_corroborar`.
- **P3, un «Cumple» sigue pasando por el contraste:** `sheet_source=pair.sheet_read` (`evaluate.py:1903`) solo agrega una línea de origen de la cita al pedido del contraste (`prompting.SHEET_SOURCE_NOTE`). La barrera de segunda lectura no se saltea.
- **REQ-262 y REQ-263 (condición y sin hoja):** sin hoja, `sheet_pieces` devuelve `None` y el camino es el de siempre. `_sheet_gap` retorna `None` cuando `has_sheet` es falso. La prueba de equivalencia cubre la condición no dada → «No aplica», condición dada con hoja → «Cumple», y no regresión sin hoja.
- **P6 / P8 (auditoría y versiones):** la instrucción `hoja-v1` se registra en `ASSESSMENT_PROMPT_VERSIONS["hoja"]` y el paso registra `prompt_record("hoja")`. `facts.hoja_compliance` guarda los documentos leídos y la versión de la instrucción. `ASSESSMENT_RULES_VERSION` pasó a `reglas-v26`. `ADR-0111` existe.
- **P4 (datos):** en las líneas agregadas de `evaluon/` y `tools/` no hay URLs, claves ni clientes de API. La instrucción `hoja-v1` no contiene datos de casos. Los tests usan el caso chico inventado y un modelo guionado. El rango no agrega documentos del corpus.
- **Tests:** en las líneas agregadas de `tests/` no hay `xfail` ni `assert True`; los únicos `skip` son los tres condicionales del hallazgo 2.
- **Tablero:** `python tools/tablero.py --check` → al día. `tasks.md` marca T-506 a T-509 terminadas y existen `verificacion/T-506.md` a `T-509.md`.

## Para la auditoría de cumplimiento (no bloquea)

- Las definiciones de `revision-instrucciones.md` de la 036 figuran «pendiente de confirmación del responsable»; confirmar y actualizar `DERIVED` en `tests/test_instrucciones_revisadas.py`.
- Trazabilidad completa REQ-258 a REQ-263 contra tests por nombre.
- La docstring de cabecera de `externals.py` quedó larga y mezcla T-189 y T-507; revisar redacción.
- Rendimiento «no tarda más que hoy» (requisito no funcional): no hay medición de tiempo en el repositorio.

## Lo que el auditor no pudo verificar

- Suite, evals y medición sobre el caso cero (no las corrió).
- Comportamiento con un modelo real: los tests usan un modelo guionado.
- Historial completo de secretos: buscó solo en el rango.
- Pantallas reales del piloto: la feature no cambia plantillas.

## Nota del Coordinador (2026-12-13)

- Hallazgo 1: la suite completa de cierre corrió sobre la rama final combinada con main (`c6c1e5a1`): 13541 passed, 36 skipped, 28 xfailed, sin fallas.
- Hallazgo 2: el contenedor de la suite monta `specs/` (`docker-compose.yml`), así que los controles del informe de revisión de la 036 corrieron; los salteados son los que piden `corpus/casos/`, que es local (P4).
