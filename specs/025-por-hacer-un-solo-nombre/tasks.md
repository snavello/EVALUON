# Tareas 025 · Por hacer: un solo nombre y un solo número

Plan: `specs/025-por-hacer-un-solo-nombre/spec.md`, sección «Plan corto» (aprobado el 2026-12-04 por el responsable, «Sí, liviano», sobre el prototipo en pantalla)

Despliegue: aprobado 2026-12-04 (responsable del proyecto: T-377, «Desplegá ya»; T-378 y su corrección, por adelantado, «cuando termines desplega la segunda y termina de una vez sin preguntar») · T-377 desplegada el 2026-12-04 con main `3a5db198`; T-378 el 2026-12-05 con main `fe78e863`; la corrección del primer panel el 2026-12-05 con main `70e3f89c` · en los tres casos: raíz del piloto al día con main, estilos recolectados y aplicación y trabajadores reiniciados en el piloto y en las dos demos, sin migraciones · el Coordinador recorrió la segunda demo entrando por el ingreso (portada y mapa, pantalla Procedimiento, Cuadro de cumplimiento con una celda, «Evaluación y dictamen» con la lista «Por hacer», sus formularios sin enviarlos, los grupos plegados y la llegada por enlace a una pregunta), en los dos temas, con los números del caso 00

> El tablero (`docs/tablero.md`) se genera de este archivo. Al aprobarse el despliegue, la línea de arriba pasa a `Despliegue: aprobado AAAA-MM-DD`.

Estados: pendiente · en curso · en verificación · terminada · bloqueada

**Ritmo (carril liviano, ADR-0081).** Dos tareas, una después de la otra; el desarrollador corre los tests de su área; verificación liviana y una suite completa por tarea integrada. Las ramas de tarea no tocan este archivo ni el tablero.

**Definiciones compartidas (las crea T-377, las usa T-378).**

- Módulo `evaluon/journey/por_hacer.py`: la única definición de las cuentas de la evaluación de un procedimiento, calculada desde la página de la matriz que ya se usa (sin consultas nuevas por punto). Da, por lo menos: total de puntos; puntos por resultado (cumple, no cumple, no determinado, no aplica, espera el informe técnico, sin resultado); puntos decididos y total de los que no esperan el informe; los puntos por decidir, cada uno con su resultado propuesto, su pregunta abierta si la tiene y su subsanación por decidir si la tiene; ofertas sin informe técnico; observaciones por decidir; y las preguntas y subsanaciones de puntos ya decididos.
- Un punto por decidir es el que hoy cuenta `s4_propuesta._items` como pendiente: tiene resultado, la Comisión no lo confirmó, corrigió ni rechazó, y no es de una fila técnica que espera el informe.
- Los nombres visibles salen de ese módulo (o de constantes suyas): «punto», «puntos por decidir», «Por hacer», los seis resultados.

| ID | Tarea | Requisitos | Depende de | Estado |
|---|---|---|---|---|
| T-377 | Una sola definición de los nombres y las cuentas de la evaluación, usada por todas las pantallas | REQ-187, REQ-188, REQ-189, REQ-190 | — | terminada |
| T-378 | La lista «Por hacer» muestra cada punto por decidir con una sola ficha y absorbe el bloque de preguntas | REQ-191 | T-377 | terminada |

### T-377 · Un solo nombre y un solo número

- **Requisitos:** REQ-187, REQ-188, REQ-189, REQ-190.
- **Nivel:** liviana.
- **Qué hay que hacer:** crear `journey/por_hacer.py` con la definición única y hacer que la usen los mosaicos de «Evaluación y dictamen», la lista de pendientes, el contador del menú, la portada, el mapa del proceso (pasos 4 y 6 y sus acciones), el Cuadro de cumplimiento y el resumen de «Propuesta del sistema». Reemplazar «par/pares» por «punto/puntos» en todo texto visible y aplicar la tabla «Textos que fija la spec». Las preguntas y las subsanaciones dejan de ser pendientes aparte: cuentan con su punto, y las de puntos ya decididos no cuentan.
- **Aviso de tareas anteriores:**
- **Verificación:** test que recorre las pantallas con un procedimiento inventado que reproduce las clases de la tabla del caso 00 y compara los números; tests de cada pantalla; comprobación del Coordinador en la segunda demo con los números del caso 00.
- **No tocar:** `evaluon/assessment/` (qué se evalúa, qué se pregunta, los servicios de preguntas y subsanación), las acciones, el esquema, las instrucciones al modelo, la estructura de los bloques de «Evaluación y dictamen» (eso es T-378), `tasks.md`, el tablero, la spec.

### T-378 · La lista «Por hacer» con la ficha del punto

- **Requisitos:** REQ-191.
- **Nivel:** liviana.
- **Qué hay que hacer:** en «Evaluación y dictamen», el detalle de «Por hacer» muestra las tres clases con su cuenta y cada punto por decidir con la ficha del prototipo (pliego, oferta, sistema, lo que el sistema pregunta o necesita, y «Decide la Comisión» con todas sus acciones). El bloque y el mosaico de preguntas dejan de existir como lista aparte; sus formularios y sus rutas se conservan dentro de la ficha del punto, y las preguntas y subsanaciones de puntos ya decididos se ven y se atienden desde ese punto.
- **Aviso de tareas anteriores:**
- **Verificación:** tests de la lista y de cada acción desde la ficha; comprobación del Coordinador en la segunda demo.
- **No tocar:** `evaluon/assessment/`, las rutas y los servicios de las acciones, `journey/por_hacer.py` salvo un defecto que se informa, el esquema, `tasks.md`, el tablero, la spec.
