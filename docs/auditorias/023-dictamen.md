# Dictamen de auditoría de fallas · Feature 023 (las preguntas a la Comisión, enteras a la vista)

- **Alcance:** `specs/023-preguntas-a-la-vista/`, rango 2706d643..dede5130 (`origin/main`), 6 commits (uno de código, a4d06f7d; cinco de gestión y merges), 6 archivos (código: `evaluon/static/journey/s4_preguntas.css`, una regla nueva; `tests/journey/temas/test_s4_preguntas_tabla.py`, nuevo, 2 casos; el resto es `CLAUDE.md`, `tasks.md`, tablero y registro de verificación). Auditoría de fallas según ADR-0036 y ADR-0052, carril liviano (ADR-0081). Lectura sobre la copia `evaluon-wt-023`; tests del área en el proyecto docker propio `evaluon-aud023` (sin la IA local: servicios de modelos sin levantar, `run --no-deps`), dado de baja con `down -v --rmi local`.
- **Resultado:** aprobado

## Hallazgos

Sin hallazgos bloqueantes ni mayores. Nada impide funcionar ni expone datos.

1. **Menor, no bloqueante · REQ-180 (cobertura de la prueba).** El test nuevo (`test_s4_preguntas_tabla.py` l. 21-31) comprueba que la hoja contiene la regla `overflow-wrap: anywhere` sobre un `th` de `.s4-preg`; no mide el ancho renderizado. La regla real (`s4_preguntas.css` l. 35: `.s4-preg .matriz tbody th { overflow-wrap: anywhere; }`) coincide con la plantilla (`s4_preguntas.html` l. 17 y 22: `table.matriz`, `th scope="row"` dentro de `.s4-preg`). La medición en navegador (registro `verificacion/T-371.md`) se hizo con la regla insertada en caliente, y el criterio 5 de la spec (captura antes/después, a cargo del Coordinador) no está en el repositorio. Para la próxima: dejar la captura o su medida registrada.
2. **Menor, no bloqueante · REQ-180 (criterio 2).** El botón «Responder» no se midió; se infiere de que la tabla pasa a medir lo mismo que el bloque (1088 = 1088). Es razonable, pero es inferencia.

## Para la auditoría de cumplimiento (no bloquea)

- `docs/tablero.md` desactualizado: `python tools/tablero.py --check` responde «está desactualizado»; la única diferencia es la línea de T-371, que al regenerar agrega `(a4d06f7d 2026-11-28)`. Se regeneró en un archivo de trabajo y se restauró; no se dejó cambio. Regenerar y commitear en el próximo paso de gestión.
- El commit de código nombra T-371 y REQ-180; el test nombra REQ-180; T-371 figura terminada con `verificacion/T-371.md`. `Despliegue: pendiente` en `tasks.md`.
- No hay `plan.md` propio (plan corto dentro de la spec, carril liviano).

## Lo que se controló y está bien

- **Tests del área (P7), corridos por el auditor:** `test_s4_preguntas_tabla.py`, `test_s4_preguntas.py`, `test_s4_preguntas_no_pedir.py`, `test_s4_legible.py`: `42 passed in 42.88s`. Coincide con el registro de la verificación.
- **Tests de la feature:** sin `skip` ni `xfail`; ambos casos afirman algo concreto (presencia de la regla acotada a la fila; ausencia de `text-overflow`, `overflow:hidden` y `display:none` en reglas de `th`). Con la hoja anterior no existe la regla, así que el primero falla (criterio 4).
- **Alcance del cambio:** una sola regla CSS, acotada a `.s4-preg .matriz tbody th`; no toca plantilla, lógica (`s4_preguntas.py`), esquema, datos ni otras tablas. No recorta ni oculta texto (criterio 3).
- **P4:** el diff de código no agrega URLs, claves ni clientes de API (búsqueda sin resultados en la hoja y el test); el test lee solo la hoja de estilos, material inventado.
- **P3:** el cambio es de presentación; no altera conclusiones, fragmentos ni citas mostradas.
- **Entorno:** el proyecto propio levantó la base y corrió los tests desde cero. La primera ejecución de `migrate` falló con `relation "portal_guarantee" already exists` porque la corrida anterior (dependencias fallidas) ya la había iniciado; no es falla del repositorio.

## Lo que no se pudo verificar

- Suite completa: no se corrió por encargo.
- Evals contra la IA local: no corresponden; el cambio no toca aplicación, instrucciones ni modelos.
- Presentación real en navegador (anchos 1280, 1440, 1920; botón «Responder»; texto de más de 300 caracteres): no hay navegador en la suite ni en este entorno; se toman como dato solo las cifras del registro de verificación (tabla 1863 a 1088), que no pude reproducir.
- La captura del criterio 5 de la spec: no está en el repositorio.
- Historial completo de git en busca de secretos: se revisó solo el diff del rango.
