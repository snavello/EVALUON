# Tareas 024 · Pliego, oferta y sistema, separados a la vista

Plan: `specs/024-pliego-oferta-y-sistema-separados/spec.md`, sección «Plan corto» (aprobado el 2026-12-03 por el responsable, «Sí, liviano», sobre el prototipo en pantalla)

Despliegue: aprobado 2026-12-04 (responsable del proyecto, «Si», a la pregunta «¿Despliego main en el piloto y las demos, con la 024 y la 022 juntas?»; raíz del piloto al día con main `e4887d89`; estilos recolectados y aplicación y trabajadores reiniciados en el piloto y en las dos demos, sin reconstruir la imagen ni migraciones; comprobado en pantalla en la segunda demo) · Enmienda (T-375 y T-376): aprobado 2026-12-04 (responsable del proyecto, «Sí, desplegá»; raíz del piloto al día con main `86aee639`; estilos recolectados y aplicación y trabajadores reiniciados en el piloto y en las dos demos, sin migraciones; el Coordinador recorrió en la segunda demo, entrando por el ingreso, el Cuadro de cumplimiento con una celda con pregunta, sus formularios de decisión sin enviarlos, el enlace para responder y los mosaicos, en los dos temas)

> El tablero (`docs/tablero.md`) se genera de este archivo. Al aprobarse el despliegue, la línea de arriba pasa a `Despliegue: aprobado AAAA-MM-DD`.

Estados: pendiente · en curso · en verificación · terminada · bloqueada

**Ritmo (carril liviano, ADR-0081).** Dos tareas, una después de la otra; el desarrollador corre los tests de su área; una sola verificación y una sola suite completa al cierre del lote. Las ramas de tarea no tocan este archivo ni el tablero.

**Definiciones compartidas (las crea T-372, las usa T-373).**

- Hoja `evaluon/static/journey/fuentes.css`: los rótulos `.marca.m-pliego`, `.marca.m-oferta`, `.marca.m-sistema` y las cajas `.fte.fte-pliego`, `.fte.fte-oferta`, `.fte.fte-sistema` (con `.r-cumple`, `.r-nocumple`, `.r-nodet` para teñir la del sistema). Solo tokens de `tokens.css`; ningún color nuevo.
- Parcial `evaluon/templates/journey/_marca_fuente.html`: recibe `fuente` (`pliego`, `oferta` o `sistema`) y devuelve el rótulo con su ícono y su texto («El pliego pide», «La oferta dice», «El sistema propone»).

| ID | Tarea | Requisitos | Depende de | Estado |
|---|---|---|---|---|
| T-372 | Cada pregunta o pedido de subsanación es una ficha que separa pliego, oferta y sistema | REQ-181, REQ-182, REQ-183 | — | terminada |
| T-373 | Las mismas tres marcas en el detalle de la propuesta y en el fundamento de los descartes | REQ-184 | T-372 | terminada |
| T-375 | El panel del par (Cuadro de cumplimiento y página del par) muestra la pregunta sola y separa pliego, oferta y sistema | REQ-185 | T-372 | terminada |
| T-376 | Lo que la pantalla llamaba «descarte» de una oferta o un renglón se llama «observación» | REQ-186 | T-373 | terminada |

### T-372 · Ficha de preguntas y pedidos de subsanación

- **Requisitos:** REQ-181, REQ-182, REQ-183.
- **Nivel:** liviana.
- **Qué hay que hacer:** en el bloque «Preguntas a la Comisión y pedidos de subsanación», reemplazar la tabla por una ficha por pregunta o pedido, como el prototipo aprobado: encabezado, pregunta como título, «El pliego pide», «La oferta dice», «El sistema propone» y pie con la respuesta registrada y las acciones. Crear las piezas compartidas de arriba. El tema suma solo campos de presentación (la pregunta sin el párrafo de unión, el resultado, el motivo y la explicación del resultado de origen, los datos del Portal agrupados por fuente, los documentos leídos como lista).
- **Aviso de tareas anteriores:**
- **Verificación:** tests del tema (`tests/journey/temas/test_s4_preguntas*.py`, `test_s4_legible.py`, `tests/journey/test_contraste.py`); capturas del bloque en la segunda demo a 1280 y 860, en los dos temas.
- **No tocar:** `evaluon/assessment/` (el texto guardado de la pregunta y su armado), las consultas y los servicios, `s4_preguntas_acciones.py`, las pantallas viejas, `tasks.md`, el tablero, la spec.

### T-373 · Las tres marcas en propuesta y descartes

- **Requisitos:** REQ-184.
- **Nivel:** liviana.
- **Qué hay que hacer:** en el detalle de cada requisito de «Propuesta del sistema, requisito por requisito» y en el fundamento de cada fila de «Descartes propuestos», poner lo que pide el pliego, lo que dice la oferta y lo que propone el sistema bajo los rótulos y las cajas de T-372. No cambia qué se muestra ni las acciones.
- **Aviso de tareas anteriores:**
- **Verificación:** tests de los dos temas (`tests/journey/temas/test_s4_propuesta.py`, `test_s4_descartes*.py`, `test_s4_legible.py`, `tests/journey/test_contraste.py`); capturas de los dos bloques en la segunda demo, en los dos temas.
- **No tocar:** `s4_propuesta.py` y `s4_descartes.py` salvo campos de presentación, las acciones, `fuentes.css` y `_marca_fuente.html` salvo un defecto que se informa, `tasks.md`, el tablero, la spec.

### T-375 · El panel del par

- **Requisitos:** REQ-185.
- **Nivel:** liviana.
- **Qué hay que hacer:** en `journey/_par.html` (panel del Cuadro de cumplimiento y página del par), mostrar la pregunta abierta sola bajo «Se le pregunta a la Comisión», con su nota y un enlace para responderla, y poner lo que exige el pliego, lo que presentó la oferta y la propuesta del sistema bajo los rótulos y cajas de `journey/fuentes.css`. Ninguna pantalla de las secciones muestra el texto guardado de la pregunta entero.
- **Aviso de tareas anteriores:**
- **Verificación:** tests del par y del cuadro; comprobación en pantalla del Coordinador en la segunda demo (criterio 14).
- **No tocar:** `evaluon/assessment/`, las acciones, `fuentes.css` y `_marca_fuente.html`, los archivos de las observaciones (T-376), `tasks.md`, el tablero, la spec.

### T-376 · Las observaciones

- **Requisitos:** REQ-186.
- **Nivel:** liviana.
- **Qué hay que hacer:** cambiar, según la tabla de la enmienda de la spec, todo texto visible que llama «descarte» a lo que el sistema señala sobre una oferta o un renglón. Solo textos: sin cambios de lógica, de nombres internos, de direcciones, de anclas ni de modelos; sin migraciones.
- **Aviso de tareas anteriores:**
- **Verificación:** tests de los temas y de las pantallas que nombran el concepto; búsqueda de la palabra en lo que dibujan las secciones.
- **No tocar:** `journey/_par.html`, el cuadro y la página del par (T-375), las etiquetas de modelos que obliguen a una migración, las instrucciones al modelo, `tasks.md`, el tablero, la spec.
