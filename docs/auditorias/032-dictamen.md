# Dictamen de auditoría de fallas · Feature 032 (consistencia entre ofertas)

- **Alcance:** `specs/032-consistencia-entre-ofertas/`, rango `76126691^..origin/main` (origin/main = 1815465e; 81 commits, 110 archivos, +8428 −227). Nuevos: `evaluon/assessment/consistency.py` y comando `medir_consistencia`, `evaluon/tenders/proposal/norm_citations.py`, `completar_requisitos_portal`, `proponer_normas_citadas`, lectura de requisitos en `portal/parsing/pagina.py`, reglas de `presentation.py`, `condition.py`, `externals.py`, `grounds.py`, ficha y matriz, tres migraciones. Encuadre: auditoría de fallas (ADR-0036, ADR-0052), lectura estática del repositorio.
- **Resultado:** aprobado con observaciones

> El auditor entregó este dictamen como texto (su rol es de solo lectura); el Coordinador lo guardó sin cambios.

## Hallazgos

Sin hallazgos bloqueantes ni mayores. Sin hallazgos que impidan funcionar o expongan datos en lo que pude revisar.

- **Menor · P7 (verificación):** no pude correr tests en esta copia; el resultado se apoya en lectura. Evidencia: `python -c "import django"` -> `ModuleNotFoundError`.
- **Menor · P7 (medición pendiente):** T-473 (la medición contra el umbral de `tasks.md`) figura «en curso» y T-472 «bloqueada»; los números del umbral (de 8 a 3 o menos, de 20 a 18 o menos, 0 sin segunda lectura, 0 diferencias de control) no están medidos todavía y no los pude comprobar. La feature no está lista para darse por cumplida en su criterio de aceptación numérico.

## Lo que se controló y está bien

- **REQ-239 (segunda lectura):** la regla nueva que propone «Cumple» (`presentacion_portal_electronica`) se agregó a `CITED_RULES` en `verifier.py`, de modo que pasa por la segunda lectura; la regla de «mesa» sale «no determinado», sin «Cumple». `test_req239_barrera.py` cubre la barrera y la lista explícita de reglas que la segunda lectura salta.
- **ADR-0095 (listas de palabras):** las reglas nuevas de `condition.py` leen campos cerrados (`raw`, `quotes`, `wrote`, `outcome`, `usa_opcion`, `doubt`); la nota del modelo (`externals.note`) usa solo la bandera `external_flagged`. Las coincidencias de texto nuevas (`PORTAL_MARK`, catálogo de consultas) corren sobre el texto del pliego, no sobre el del modelo.
- **P3:** el «no consta» con párrafo copiado o escrito y no ubicado, sin tema en la lectura del requisito, va a «Para revisar» (`no_consta_con_texto_mirado`, `no_consta_con_cita_sin_ubicar`); la condición contradicha por la lectura propia también va a revisión con las dos conclusiones guardadas (`lectura_contradice_condicion`). Con dato del Portal sin leer, lista vacía o forma desconocida, `_portal_decision` devuelve `None` y se conserva «no determinado».
- **REQ-233 (lectura del Portal):** `pagina.py` marca `leida` solo si están las tres partes y todas legibles; formas por comparación exacta, cualquier otra es `otra`.
- **P4, datos:** en el rango no hay archivos `.env`, `.pem`, claves ni material de corpus; la búsqueda de `https?://`, `api_key`, `secret`, `password`, `requests.`, `httpx`, `openai`, `anthropic` en las líneas agregadas de `evaluon/` y `tools/` no dio resultados. No hay llamadas nuevas a servicios externos; la puerta externa no se tocó (`guard.py` sin cambios). `tasks.md` prohíbe texto de casos reales en tests e informes.
- **Esquema y versión (P8):** migraciones `assessment/0007`, `portal/0005`, `tenders/0014` consecutivas, con valores por omisión; `ASSESSMENT_RULES_VERSION = "reglas-v25"` y los tests que comparaban `reglas-v24` se actualizaron.
- **Tests:** ningún `xfail` ni `skip` agregado en el rango (las coincidencias de «skip» son de `verifier.skip_reason`). Las aserciones eliminadas en `test_condicion.py`, `test_condicion_portal_t420.py` y `test_evaluate.py` corresponden al cambio de comportamiento pedido (REQ-234 y REQ-237) y se reemplazaron por tests nuevos; el resto es el cambio de versión.
- **Sintaxis:** todos los `.py` agregados o modificados en el rango compilan (`ast.parse`).
- **Tablero:** `python tools/tablero.py --check` -> «docs/tablero.md está al día».
- **Verificación por tarea:** existen registros en `specs/032-consistencia-entre-ofertas/verificacion/` para T-461 a T-471 y T-474 a T-476.

## Para la auditoría de cumplimiento (no bloquea)

- Dos commits del rango son de T-460 (REQ-227: `2a779b30`, `d7422be6`), tarea que no figura en `tasks.md` de la 032 ni en su spec; revisar a qué feature pertenecen.
- `specs/032.../verificacion/` no tiene T-472 ni T-473 (esperable mientras estén bloqueada y en curso).
- `evaluon/assessment/externals.py`, línea 5 del docstring, quedó larga (redacción).
- `consistency.py` (584 líneas) y `norm_citations.py` (411) concentran mucha lógica; revisar cobertura por requisito en la trazabilidad completa.

## Lo que no pude verificar

- **Tests, evals y métricas (P7):** esta copia no tiene Django instalado y el encargo excluía la suite completa; no corrí tests de área. No tomé como dato los informes previos.
- **Medición del umbral de T-473** y el control de números: no medidos aún.
- **Pantallas reales** (matriz con artículos, ficha con las dos conclusiones, tarjetas de REQ-236) en el piloto, y su aspecto en tema claro y oscuro.
- **Historial completo de secretos:** busqué solo en el rango.
- **Comportamiento de las migraciones sobre datos existentes** (completar procedimientos ya cargados): lectura solamente.
