# Dictamen de auditoría de fallas · Feature 027 (opiniones que orientan y confirmación en bloque)

- **Alcance:** `specs/027-opiniones-que-orientan/`, rango `847e4fda..3d79d9c6`, 4 commits (3b835109 y 5aa83833 de T-382; aa898884 de T-383; merge 3d79d9c6) y 35 archivos (+1990 −144).
  - Código: `journey/opinion.py`, `journey/bloque.py` (nuevo), `journey/views/bloque.py` (nuevo), `views/cuadro.py`, `por_hacer.py`, `reading_note.py`, `urls.py` y `assessment/services/review.py` (`block_checks` y `confirm_many`).
  - Plantillas: `bloque.html`, `_opinion.html` y `cuadro.html`.
  - Hojas y script: `bloque.js`, `cuadro.css` y `opinion.css`.
  - Tests: `test_t382_opiniones.py` y `proceso/test_bloque.py` nuevos, más ajustes en 20 archivos.
  - Encuadre: auditoría de fallas (ADR-0036, ADR-0052), carril liviano (ADR-0081). Lectura sobre `evaluon-wt-027-auditoria` (`3d79d9c6`). Tests en el proyecto Docker propio `evaluon-a027`, con `-n 2`, `--no-deps` y solo `db`. Sin GPU y sin tocar otros contenedores. Dado de baja con `down -v --rmi local`.
- **Resultado:** aprobado con observaciones

> El auditor entregó este dictamen como texto (su rol es de solo lectura); el Coordinador lo guardó sin cambios.

## Hallazgos

Sin hallazgos bloqueantes, mayores ni menores. Nada impide funcionar ni expone datos.

## Lo que se controló y está bien

- **Tests del área (P7), corridos por mí:**
  - Comando: `pytest -n 2` sobre `tests/journey/test_t382_opiniones.py`, `tests/journey/proceso` (incluye `test_bloque.py`), `test_opinion_fundada.py`, `test_por_hacer.py` y `test_por_hacer_lista.py`.
  - Resultado: `570 passed in 513.51s`.
  - `makemigrations --check --dry-run` → `No changes detected`. No hay migraciones nuevas ni cambios de esquema (criterio 7).
- **Confirmar en bloque (REQ-204, P3, P6):**
  - Hay una sola definición de «confirmable» (`review.block_checks`). La usan el servicio y la pantalla.
  - El servidor la vuelve a comprobar en el POST (`_confirm_many`). Rechaza ids ajenos, inexistentes, ya decididos, reemplazados, filas técnicas, no «Cumple» o sin fundamento.
  - Corre dentro de `transaction.atomic()` con `select_for_update`. Cada punto pasa por `_decide`, el mismo camino que la confirmación individual, con su decisión, usuario, hora y hecho de auditoría. La única diferencia es el detalle extra `block` y `block_points`.
  - Exige rol evaluador antes de escribir (`require_commission_role`). La vista también.
  - El GET no guarda nada. El POST lleva CSRF, y hay un test que lo comprueba.
  - Sin JavaScript funciona. Sin ningún tilde se rechaza con «Elija al menos un punto».
  - Los tests de `test_bloque.py` cubren cada caso de la spec: N puntos dejan N decisiones iguales a las individuales, sin permiso no confirma, rechazo de cada tipo de punto no confirmable, todo o nada ante una falla, destildado, 404 y la confirmación individual intacta.
- **Nombres (REQ-203):** «Se resuelve con un documento que falta» y «Falta el documento que pide el pliego» ya no están en plantillas, vistas ni código visible. `grep` solo encuentra comentarios y la nota breve «falta el documento» de `opinion.py`, que es la del resultado «No encontrado».
- **P3:** `opinion.py` y `bloque.py` solo presentan. No asignan resultado ni motivo. La acción solo ofrece puntos que el sistema propone y que nadie decidió, y siempre pide la acción del evaluador.
- **P4:** los diffs no agregan URLs, claves ni clientes externos. Los tests usan datos inventados.
- **Tests debilitados:** el diff de tests no agrega `skip` ni `xfail`.
- **Tablero:** `python tools/tablero.py --check` responde «docs/tablero.md está al día».

## Para la auditoría de cumplimiento (no bloquea)

- `specs/027-opiniones-que-orientan/tasks.md` en `3d79d9c6` aún marca T-382 y T-383 como «pendiente». El Coordinador lo actualiza por lote. Tampoco existen todavía `verificacion/T-382.md` ni `T-383.md`.
- No revisé la trazabilidad completa ni la redacción.

## Lo que no pude verificar

- **Suite completa:** no la corrí. El encargo pedía solo el área y había una medición en la máquina. El Coordinador la corre al cierre del lote.
- **Criterios 1, 2, 3 (los 9 registros), 6 (8, 9 y 13 puntos) y 9:** se miden sobre el procedimiento 9 del piloto y en pantalla. No tengo acceso a ese caso real, y el Coordinador los mide. Los tests con datos inventados sí cubren el comportamiento.
- **Visual y tema:** no revisé los temas claro y oscuro ni el aspecto de `bloque.html` y `cuadro.css`.
- **Pruebas manuales de la regla «destildar»:** `bloque.js` solo actualiza el contador. Lo leí, pero no lo ejecuté en un navegador.
