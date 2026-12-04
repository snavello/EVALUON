# Dictamen de auditoría de fallas · Feature 024 (pliego, oferta y sistema, separados a la vista)

- **Alcance:** `specs/024-pliego-oferta-y-sistema-separados/`, rango `bcbbd7ae..e7d9e056` (`origin/main`), 12 commits, 32 archivos. Código: `evaluon/journey/reading_note.py`, `temas/s4_preguntas.py`, `s4_propuesta.py` y `s4_descartes.py`, las plantillas `s4_preguntas.html`, `s4_propuesta.html`, `s4_descartes.html` y `_marca_fuente.html`, y las hojas `fuentes.css`, `s4_preguntas.css`, `s4_descartes.css` y `s4_propuesta.css`. Tests: `test_s4_preguntas_ficha.py` y `test_s4_marcas_fuente.py` nuevos, más ajustes en otros 14 archivos. Auditoría de fallas (ADR-0036, ADR-0052), carril liviano (ADR-0081). Lectura sobre la copia `evaluon-wt-024-auditoria`. Tests del área en el proyecto docker propio `evaluon-aud024`, dado de baja con `down -v --rmi local`.
- **Resultado:** aprobado

## Hallazgos

Sin hallazgos bloqueantes ni mayores. Nada impide funcionar ni expone datos.

1. **Menor, no bloqueante · REQ-182 y criterios 5, 6 y 9 de la spec (comprobación visual).** El repositorio no tiene la presentación real en navegador. Es decir, no hay capturas a 1280 y 860 en los dos temas, ni medición del ancho de página, ni del contraste de las cajas renderizadas. Los tests afirman estructura (rótulos, orden, cajas) y reglas de la hoja, no el resultado renderizado. Conviene dejar las capturas del criterio 9 o su medida registrada, como pide la spec.

## Para la auditoría de cumplimiento (no bloquea)

- `python tools/tablero.py --check` responde «docs/tablero.md está al día».
- `tasks.md` marca T-372 y T-373 como terminadas, y ambas tienen su registro en `verificacion/T-372.md` y `verificacion/T-373.md`. `Despliegue: pendiente`.
- Los commits de código nombran T-372 o T-373 y su REQ. Los tests nombran REQ-181 a REQ-184.
- No hay `plan.md` propio: el plan corto va dentro de la spec, como corresponde al carril liviano.
- No se revisó la trazabilidad completa ni la redacción.

## Lo que se controló y está bien

- **Tests del área (P7), corridos por el auditor:** 15 archivos con `-n 4` (`test_s4_marcas_fuente`, `test_s4_preguntas_ficha`, `test_s4_preguntas`, `_tabla`, `_no_pedir`, `test_s4_propuesta`, `test_s4_descartes`, `_fundamento`, `test_s4_legible`, `test_s4_fundamento`, `_pantallas`, `test_s4_tiles_propuesta`, `test_s4_condiciones`, `tests/journey/test_contraste.py`, `test_grouped_items.py`). Resultado: `528 passed in 42.82s`.
- **Tests desactivados o vacíos:** los dos archivos nuevos no tienen `skip` ni `xfail`, y sus casos afirman contenido concreto. El resto de los ajustes del diff son pocas líneas por archivo, de «cómo buscan el contenido», como pide el criterio 4.
- **Lógica y P3:**
  - Los campos nuevos son solo de presentación. `RESULT_LOOK` cubre los cuatro valores de `Outcome` y `NOT_APPLICABLE_LOOK`, así que no hay `KeyError` posible.
  - El motivo de la pregunta nunca sale como código crudo: `Doubt(reason).label`, o el texto libre.
  - La caja del sistema se tiñe con el resultado de origen, no con la corrección de la Comisión (`origin_look`).
  - El resultado «no determinado» sigue existiendo y se muestra.
  - El texto guardado de la pregunta no se toca: `split_question` solo separa para mostrar. Sin el formato de cuatro renglones, el texto entero es el título, y no se pierde nada.
  - Los datos del Portal se agrupan por (ítem de origen, etiqueta), de modo que cada dato queda bajo su fuente.
- **Importaciones:** `s4_propuesta` importa `s4_preguntas`. `s4_preguntas` no importa `s4_propuesta` (solo `s4_propuesta_acciones`), así que no hay ciclo. Los tests importan sin error.
- **P4:** no hay URLs externas, claves ni clientes de API en `fuentes.css`, `_marca_fuente.html` ni en los dos tests nuevos. El diff de plantillas no agrega `|safe` ni `autoescape off`. El camino no llama a servicios externos. No hay colores hexadecimales ni `rgb` en `fuentes.css`, o sea que no se agregaron colores, en línea con el criterio 6.
- **Alcance:** no se tocó `evaluon/assessment/`, ni el esquema, ni las acciones. Los cambios están acotados a temas, plantillas y estilos.
- **Entorno (P5):** el proyecto docker propio levantó la base y corrió los tests desde cero.

## Lo que no se pudo verificar

- Suite completa: no se corrió, por encargo. Solo se corrieron las pruebas del área.
- Presentación en navegador: no hay navegador. Quedan sin verificar los anchos 1280 y 860, el contraste en los dos temas, el despliegue lado a lado del pliego y la oferta, y los plegables. La spec pide capturas del Coordinador en la segunda demo (criterio 9) y no están en el repositorio.
- Evals contra la IA local: no corresponden, porque el cambio es de presentación y no toca instrucciones ni modelos.
- Historial completo de git en busca de secretos: se revisó solo el diff del rango.
- Que cada requisito tenga un test que falle antes del cambio (criterio 8): no se reprodujo. Se confía en los registros de verificación.
