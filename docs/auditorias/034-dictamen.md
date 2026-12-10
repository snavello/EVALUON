# Dictamen de auditoría de fallas · Feature 034 (probables a la vista)

- **Alcance:** `specs/034-probables-a-la-vista/`, rango `0b06a2d2..3bbf3283` de main (47 commits, 94 archivos, +3948 −502). Nuevos: `evaluon/assessment/inclination.py` (función única de inclinación), `evaluon/journey/opinion_evidencia.py`, `review.confirm_probable`, cuenta única de siete estados (`journey/cuenta.py`, `por_hacer.py`), plantilla `_confirmar_probable.html`, estilos y tests de cada tarea. Encuadre: auditoría de fallas (ADR-0036, ADR-0052), lectura estática del repositorio.
- **Resultado:** aprobado con observaciones

## Hallazgos

Sin hallazgos que impidan funcionar o expongan datos.

1. **Informativo · P3 / P7 (verificación no corrida por mí).** No corrí tests ni evals: el encargo excluía la suite completa y esta copia no se usó para levantar Docker. La conclusión se apoya en lectura del código y de los tests agregados. Caso que lo dispara: ninguno; es un límite de la auditoría.
2. **Informativo · rendimiento, `evaluon/journey/opinion.py` (función `build`, líneas ~1760-1765).** Texto: `evidences = inclination.of_results(results)  # una consulta para todos` y luego `evidences = {pk: (inclination.Evidence() if pk in sin_inclinar else found) ...}`. Se calcula la evidencia de todos los resultados, también de los decididos o en espera, y después se descarta. Caso: una ficha o lista con muchos puntos ya decididos hace consultas de pasos que no se usan. No da un resultado equivocado.
3. **Informativo · consistencia, `evaluon/assessment/inclination.py` línea 59.** `_NOT_CANDIDATE_DOUBTS` incluye `no_se_pudo_evaluar`, pero la docstring (líneas 27-30) lo describe aparte; coincide en conducta. Solo redacción, para la auditoría de cumplimiento.

## Lo que se controló y está bien

- **P3, inclinación solo desde campos cerrados (ADR-0095):** `inclination.evidence_of` lee `Step.parsed.resultado`, `citas_ubicadas`, `citas_portal`, `facts.regla`, `condiciones[i].resultado_modelo/resultado`, `doubt` y `condicion_verificada.por_que_no_se_sabe`; no hay búsqueda de palabras en texto libre. La frase de la duda sale de `op.DOUBT_PHRASES` (motivo cerrado), no del texto del modelo.
- **No fabrica probables:** `inclination()` (líneas 157-165) devuelve vacío si no es candidato, si hay bloqueo (contradicción registrada), con evidencia en los dos sentidos o sin ninguna; las corridas de forma anterior (sin `resultado_derivado`) quedan sin evidencia (`old_format`). Un punto con contradicción nunca se inclina.
- **Una probable no es una decisión (P3):** el probable sigue guardado como «no determinado»; solo pasa a decisión por `review.confirm_probable` (rol evaluador exigido con `require_commission_role`), que bajo `select_for_update` vuelve a calcular en el servidor que el punto sigue siendo probable de ese signo (`seen != str(kind)` rechaza), rechaza si ya hay decisión (`current_decision`), exige resultado vigente y excluye filas técnicas (`_decide`). La decisión queda en el registro de auditoría con `detail.probable` (inclinación y `INCLINATION_VERSION`), quién y cuándo (P6). Probado con casos de rechazo en `tests/journey/test_probables_ficha_t496.py`.
- **Puntos que esperan un documento:** `holds` y `sin_inclinar` hacen que las filas técnicas en espera y los puntos con decisión de la Comisión no se nombren probables en ninguna pantalla (REQ-250, REQ-252); `Opinion` en `build` los reemplaza por el nombre de espera. Los tres llamadores de `opinion.build` de las fichas (`s4_propuesta`, `s4_preguntas`, `s4_descartes`) pasan `sin_inclinar`.
- **Cuenta única:** `por_hacer.visible_state`/`bucket`/`cell_name`/`state_of` exigen la evidencia sin valor por defecto; todos los llamadores del repositorio la pasan (`consistency.py:507`, `cuenta.py:91`, `opinion.py:694`, `s4_propuesta.py:216,685`, `views/cuadro.py:75`). `_evidence_of_cell` y `evidence_of_page` filtran con la misma condición (no determinado y estado pendiente), así que no hay `KeyError` por diferencia de criterio. `cuenta.diferencias` controla que los siete estados sumen los requisitos evaluados.
- **Evidencia por oferta:** los pasos se buscan por `run_id` y `requirement_id`; cada `Run` es de una sola oferta (`models.Run.offer`), así que no se mezclan ofertas. Las evaluaciones derivadas leen los pasos de su origen con cadena acotada (`_MAX_CHAIN`) y detección de vuelta.
- **P4, datos:** en las líneas agregadas de `evaluon/` y `tools/` no hay URLs, claves, clientes de API ni llamadas a servicios externos (búsqueda de `https?://`, `api_key`, `secret`, `password`, `requests.`, `httpx`, `openai`, `anthropic`, `.env`: sin resultados). El rango no agrega archivos `.env`, `.pem`, PDF, hojas ni material de corpus. No miré el historial completo.
- **Tests:** no hay `xfail`, `skip` ni `assert True` agregados en `tests/`. Los tests existentes modificados cambian nombres («, a verificar» fuera) y cuentas de cinco a siete estados, coherente con REQ-249; los tests nuevos afirman contenido concreto.
- **Sintaxis:** todos los `.py` del rango compilan (`ast.parse`).
- **Tablero:** `python tools/tablero.py --check` -> «docs/tablero.md está al día». `tasks.md` marca T-490 a T-499 terminadas y existe `verificacion/T-490.md` a `T-499.md`.
- **Esquema:** sin migraciones nuevas; `confirm_probable` no cambia modelos.

## Para la auditoría de cumplimiento (no bloquea)

- Redacción de docstrings largos en `inclination.py` y `consistency.py`.
- Trazabilidad completa REQ-246 a REQ-252 contra tests por nombre.
- `INCLINATION_VERSION = "probables-v1"` no figura en `ASSESSMENT_RULES_VERSION`; conviene confirmar que P8 se considera cumplido con la versión registrada en cada decisión confirmada.

## Lo que no pude verificar

- **Suite, evals y medición de T-499 contra el umbral (P7):** no las corrí; no tomé como dato los informes previos.
- **Pantallas reales en el piloto** (colores, marcas, filtros, aspecto en tema claro y oscuro, pantallas angostas): lectura solamente.
- **Historial completo de secretos:** busqué solo en el rango.
- **Rendimiento con procedimientos grandes** (cantidad de consultas por pantalla): lectura solamente.

## Conclusión

No hay hallazgos que impidan funcionar ni que expongan datos.
