# Dictamen de auditoría de fallas · Feature 026 (la opinión del sistema, fundada y primero)

- **Alcance:** `specs/026-opinion-fundada-primero/`, rango `1e809ba3..93d50ec6` (`origin/main`), 15 commits y 59 archivos (+3523 −620).
  - Código: `evaluon/journey/opinion.py` (nuevo); `points.py`, `reading_note.py` y `basis.py`; `temas/s2_matriz.py`, `s3_ficha.py`, `s4_descartes.py`, `s4_preguntas.py` y `s4_propuesta.py`; `views/cuadro.py`.
  - Plantillas: `_opinion.html` y `_requisito.html` (nuevas); `_par.html`, `_ph_ficha.html`, `cuadro.html`, `seccion.html` y las de los temas s2 a s4.
  - Hojas: `opinion.css` (nueva) y `requisito.css`.
  - Tests: `test_opinion_fundada.py`, `test_requisito_entero.py`, `test_requisito_entero_pantallas.py`, `test_requisito_entero_s2_s3.py` y `test_requisito_entero_observaciones.py` nuevos, más ajustes en otros 21 archivos.
  - Encuadre: auditoría de fallas (ADR-0036, ADR-0052), carril liviano (ADR-0081). Lectura sobre la copia `evaluon-wt-024-auditoria`. Tests del área en el proyecto Docker propio `evaluon-a026`, dado de baja con `down -v --rmi local`.
- **Resultado:** aprobado con observaciones

> El auditor entregó este dictamen como texto (su rol es de solo lectura); el Coordinador lo guardó sin cambios.

## Hallazgos

Sin hallazgos bloqueantes ni mayores. Nada impide funcionar ni expone datos.

1. **Menor · P7 (robustez) · `evaluon/journey/points.py`, `_sentence_of`, línea `low, high = marks[0][0], marks[-1][1]`.**
   - **Qué pasa:** si en un punto del pliego la parte resaltada es solo espacio o un salto de línea, `marks` queda vacía y se produce `IndexError`.
   - **Por qué pesa:** `sentences_of_page` arma las oraciones de todos los requisitos de una vez. Un solo requisito así haría caer entera la pantalla del Cuadro de cumplimiento, de «Evaluación y dictamen» o de «Observaciones», no solo su fila.
   - **Evidencia:** prueba aleatoria del auditor con 20 000 puntos inventados contra `points.sentences_of_points` y `points.limit`, en el contenedor: `casos 20000, fallas 39`, todas `IndexError('list index out of range')`. El caso mínimo es `Point(label="tabla 1", parts=(("\n", False), (" ", True), ("el", False)), …)`. Repetida sin resaltados vacíos: `casos 20000, fallas 0`.
   - **Probabilidad:** baja. Hace falta una cita del pliego de solo espacios, o una circular que la reemplace por espacios. La medición registrada en `verificacion/T-380.md` sobre las 52 filas del procedimiento 9 no la encontró.
   - **Qué corregir:** descartar los rangos vacíos o en blanco antes de tomar `marks[0]`, y si no queda ninguno, devolver la oración sin resaltar. Agregar el test del caso mínimo.

2. **Menor · P3 (presentación) · `evaluon/journey/opinion.py`, líneas 46–50 (`NAMES[Outcome.SIN_DOCUMENTO] = «No cumple»`) frente a `evaluon/assessment/ordering.py`, líneas 8–10.**
   - **El cruce:** `ordering.py` dice que «"No se encontró el documento" y "no determinado" **no** descartan: el primero es un documento por pedir». Por su parte, `assessment/combine.py`, líneas 43–44, lo define como «la forma de "no determinado" cuando el pliego exige un documento».
   - **Lo que hace la feature:** por REQ-197, ese resultado ahora se lee «No cumple» también en la opinión, en el historial (`_label_stages`) y en «Resultado vigente». Antes solo se leía así en la celda del Cuadro.
   - **Lo que lo matiza:** siempre va acompañado de la frase o la nota «falta el documento». La lista de «Corregir» lo distingue («No cumple — falta el documento»). La subsanación sigue ofreciéndose (`por_hacer.is_remediable`).
   - **Lo que queda:** un miembro de la Comisión puede leer «No cumple» como causa de observación, cuando el sistema no la propone.
   - **Alcance:** lo pidió la spec aprobada. No es un defecto del código y se deja anotado para que el responsable lo tenga presente en el piloto.

## Para la auditoría de cumplimiento (no bloquea)

- `python tools/tablero.py --check` responde «docs/tablero.md está al día».
- `tasks.md` marca T-379 y T-380 como terminadas. Cada una tiene su registro en `verificacion/T-379.md` y `verificacion/T-380.md`, con la suite completa del lote (`8870 passed, 31 skipped`). `Despliegue: pendiente`.
- Los commits de código nombran T-379 o T-380 y sus REQ. Los de gestión van como `gestión:`. Los tests nombran REQ-192 a REQ-197.
- Sigue en el código `reading_note.note_for` (el que arma «Se leyó: …»), que ninguna pantalla usa: código muerto.
- `DOUBT_PHRASES[Doubt.DUDA]` agrega una segunda frase para el caso sin cita («no encontró en la oferta un texto que lo responda») que la tabla de la spec no trae.
- La frase de lo leído no es literal a la spec: dice «De la oferta: se leyeron N archivos…».
- No se revisó la trazabilidad completa ni la redacción.

## Lo que se controló y está bien

- **Tests del área (P7), corridos por el auditor:**
  - Alcance: `tests/journey` completo, más `tests/assessment/test_ajuste_t240.py` y `tests/assessment/test_matrix.py`, con `-n 4`.
  - Resultado: `2364 passed, 1 skipped in 255.67s`.
  - `makemigrations --check --dry-run` → `No changes detected`.
- **Tests desactivados o debilitados:**
  - El diff de tests no agrega `skip`, `xfail` ni aserciones vacías.
  - Hay 107 aserciones quitadas y 328 agregadas. Las quitadas se reemplazan por su equivalente con los rótulos nuevos («fte-sistema r-cumple» → `<section class="op r-cumple"`, «Se le pregunta» → «Qué le pregunta»), y además se agregan negativas, como «decide la Comisión» ausente dentro de cada caja.
  - El cambio de `test_matrix.py` («Propuesta rechazada» → «Sin resultado» y «Rechazado») sigue al nombre del Cuadro, que ya existía.
- **P3:**
  - `opinion.py` solo presenta: no asigna resultado ni motivo, y el texto guardado no cambia (`why_of`, `plain_fixed` y `name_files` trabajan sobre copias).
  - «No determinado» existe y se muestra con su frase.
  - Toda opinión lleva su evidencia («Del pliego» con el punto; archivo, página y cita de la oferta, o los archivos leídos; Portal; norma; lo que quedó sin leer).
  - El aviso «Todo lo que opina el sistema es una propuesta: decide la Comisión.» está una vez en `cuadro.html`, `seccion.html` (sección evaluación) y `s4_propuesta_par.html`.
  - Ninguna plantilla ni módulo de `journey` usa `get_outcome_display`, `get_doubt_display` ni `Outcome(...).label` para el resultado.
- **Consistencia de nombres (REQ-197):**
  - `NAMES`, `LOOK` y `STATE_ICONS` cubren los cuatro valores de `Outcome`, «no aplica», «espera el informe» y «sin resultado»: no hay `KeyError` posible.
  - La celda (`cell_name`/`visible_state`) y el detalle salen de `por_hacer.RESULTADOS`.
- **Robustez de lo nuevo:** `opinion.why_of` y `name_files` se probaron con alias resueltos, ambiguos, rangos, «D3: 1.100 UI», texto vacío y la frase de «se leyeron todos». Ninguno falla.
- **Acciones:** los formularios de confirmar, corregir y rechazar de `_par.html` conservan ruta y campos (`action`, `outcome_after`, `note`, `desde`, `filtro`). Las opciones de «Corregir» salen de `pair_review.outcomes` y `Outcome.choices`, con los nombres nuevos.
- **Alcance:** no se tocó `evaluon/assessment/` (solo se importa), ni migraciones, ni instrucciones al modelo, ni rutas o servicios de acciones.
- **P4:**
  - Las líneas agregadas no contienen URLs externas, claves, clientes de API, CUIT ni razones sociales reales. Las coincidencias son `csrf_token`, `TEST_PASSWORD` de los tests y el texto inventado «la firma S.A. Presentará».
  - Los registros de verificación del procedimiento 9 traen solo cuentas y números de requisito: no traen textos de ofertas ni nombres de oferentes.
  - El camino no llama a servicios externos.
- **Entorno (P5):** el proyecto Docker propio se construyó, levantó la base y corrió los tests desde cero.

## Lo que no se pudo verificar

- **Suite completa:** no se corrió, por encargo. Solo se corrieron los tests del área.
- **Presentación en navegador:** no hay navegador. Quedan sin verificar los anchos 1280 y 860, los dos temas y el panel angosto. El repositorio solo trae la constancia escrita del Coordinador en `verificacion/T-380.md`.
- **Criterios 1 a 6 sobre el procedimiento 9 del piloto:** son datos reservados que no están en el repositorio. Se confía en la medición registrada por el Coordinador.
- **Evals contra la IA local:** no corresponden, porque el cambio es de presentación.
- **Historial completo de git en busca de secretos:** se revisó solo el diff del rango.
- **Que cada requisito tenga un test que falle antes del cambio (criterio 8):** no se reprodujo. Se confía en las alteraciones registradas en `verificacion/T-380.md`.
