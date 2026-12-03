# Tareas 023 · Las preguntas a la Comisión, enteras a la vista

Plan: `specs/023-preguntas-a-la-vista/spec.md`, sección «Plan corto» (aprobado el 2026-11-28 por el responsable, «Sí, aprobada»)

Despliegue: aprobado 2026-12-03 (responsable del proyecto, «Sí, registralo»; raíz del piloto al día con main; estilos recolectados y aplicación reiniciada en el piloto y en las dos demos, sin reconstruir la imagen)

> El tablero (`docs/tablero.md`) se genera de este archivo. Al aprobarse el despliegue, la línea de arriba pasa a `Despliegue: aprobado AAAA-MM-DD`.

Estados: pendiente · en curso · en verificación · terminada · bloqueada

**Ritmo (carril liviano, ADR-0081).** Una tarea; el desarrollador corre los tests de su área; una sola verificación y una sola suite completa al cierre. La rama de tarea no toca este archivo ni el tablero.

| ID | Tarea | Requisitos | Depende de | Estado |
|---|---|---|---|---|
| T-371 | La tabla de preguntas y pedidos de subsanación muestra sus cuatro columnas sin desplazar | REQ-180 | — | terminada |

### T-371 · Tabla de preguntas a la vista

- **Requisitos:** REQ-180.
- **Nivel:** liviana.
- **Qué hay que hacer:** en el bloque «Preguntas a la Comisión y pedidos de subsanación» (`evaluon/templates/journey/temas/s4_preguntas.html`, `evaluon/static/journey/s4_preguntas.css`), el asunto baja de renglón y las cuatro columnas entran en el ancho del bloque a 1280 o más. Medido antes: espacio 1.088, tabla 1.863, columna Asunto 1.373. Test que lo fije.
- **Aviso de tareas anteriores:**
- **Verificación:** tests del tema (`tests/` de `s4_preguntas`); captura del bloque a 1280 en la segunda demo, antes y después.
- **No tocar:** `evaluon/journey/temas/s4_preguntas.py` (datos y lógica), las demás tablas y hojas de estilo compartidas, `tasks.md`, el tablero, la spec.
