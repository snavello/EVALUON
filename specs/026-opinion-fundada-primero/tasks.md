# Tareas 026 · La opinión del sistema, fundada y primero

Plan: `specs/026-opinion-fundada-primero/spec.md`, sección «Plan corto» (aprobado el 2026-12-05 por el responsable, «Sí, liviano», sobre el prototipo en pantalla)

Despliegue: aprobado 2026-12-05 (responsable del proyecto, «Sí, desplegá», a la pregunta «¿Despliego la 026 completa en el piloto y en las dos demos?») · T-379, T-380 y T-381 desplegadas el 2026-12-05 con main `ed76cd91`: raíz del piloto al día con main, estilos recolectados y aplicación y trabajadores reiniciados en el piloto y en las dos demos, sin migraciones y sin trabajos en curso al reiniciar · el Coordinador comprobó el procedimiento 9 del piloto con el código desplegado, solo leyendo (71 «No encontrado en la oferta», 22 «Evidencia insuficiente en la oferta», 8 «Se resuelve con un documento que falta», 0 «No cumple», 138 puntos por decidir; «No determinado» 0 veces en once pantallas) y recorrió la segunda demo entrando por el ingreso (portada y mapa, Cuadro de cumplimiento con dos celdas, «Evaluación y dictamen», «Pliego y matriz» y «Ofertas»), en los dos temas y sin desborde a 1280, con los números del caso 00 (17, 2, 11 y 0; 34 puntos por decidir), sin enviar ningún formulario

> El tablero (`docs/tablero.md`) se genera de este archivo. Al aprobarse el despliegue, la línea de arriba pasa a `Despliegue: aprobado AAAA-MM-DD`.

Estados: pendiente · en curso · en verificación · terminada · bloqueada

**Ritmo (carril liviano, ADR-0081).** Dos tareas, una después de la otra; el desarrollador corre los tests de su área; verificación liviana y una suite completa por tarea integrada. Las ramas de tarea no tocan este archivo ni el tablero.

**Definiciones compartidas.**

- **La oración del requisito (la crea T-379, la usa T-380).** `evaluon/journey/points.py` da, por requisito, la oración del punto del pliego que contiene el fragmento del requisito: el número del punto («7.1») y la oración en partes `(texto, marcado)`, armada desde el `Point` que ya existe (sin consultas nuevas por fila). El parcial `journey/_requisito.html` la dibuja: «punto 7.1» y la oración con el fragmento resaltado. Si la oración es muy larga se recorta por palabras alrededor del fragmento, con «…», sin cortar el fragmento. Un requisito sin punto guardado muestra su cita y lo dice.
- **La opinión de un punto (la crea T-380).** `evaluon/journey/opinion.py` es la única definición de lo que se muestra de la opinión del sistema sobre un punto: el nombre del resultado (los de `por_hacer.RESULTADOS`), la frase llana del motivo (tabla «Los textos» de la spec), el porqué, la evidencia (la oración del pliego, las citas de la oferta con archivo y página, los archivos leídos, el dato del Portal, lo que quedó sin leer) y la pregunta. El parcial `journey/_opinion.html` la dibuja igual en todas las pantallas. Ninguna plantilla de las secciones usa `get_outcome_display` ni `get_doubt_display`.
- Los nombres del modelo (`Outcome`, `Doubt`) no se tocan: no hay migraciones.

| ID | Tarea | Requisitos | Depende de | Estado |
|---|---|---|---|---|
| T-379 | El requisito se muestra con la oración completa del pliego y su número de punto en todas las pantallas | REQ-192 | — | terminada |
| T-380 | Cada punto abre con la opinión del sistema (resultado, por qué, con qué evidencia), con los archivos nombrados, el aviso una vez, los motivos en lenguaje llano y el mismo nombre de resultado que el Cuadro | REQ-193, REQ-194, REQ-195, REQ-196, REQ-197 | T-379 | terminada |
| T-381 | Un punto sin determinar se llama por su causa (tres nombres en lugar de «No determinado») en todas las pantallas y en sus cuentas | REQ-198 | T-380 | terminada |

### T-379 · El requisito entero

- **Requisitos:** REQ-192.
- **Nivel:** liviana.
- **Qué hay que hacer:** la oración del requisito y su parcial (ver «Definiciones compartidas») y usarlos donde hoy se ve el fragmento solo o «requisito N» sin texto: las filas del Cuadro de cumplimiento (también la lista de los grupos resumidos), el encabezado del panel y de la página del punto, el encabezado de la ficha de «Por hacer», las filas de «Propuesta del sistema» y «Observaciones».
- **Aviso de tareas anteriores:**
- **Verificación:** tests de la oración (fragmento al comienzo, en el medio y al final del punto; punto de una sola oración; oración larga; requisito con dos citas; requisito sin punto) y de cada pantalla; comprobación del Coordinador con el procedimiento 9 del piloto, solo leyendo.
- **No tocar:** `evaluon/assessment/`, el esquema, las instrucciones al modelo, las cajas «El pliego pide», «La oferta dice» y «El sistema propone» (eso es T-380), `tasks.md`, el tablero, la spec.

### T-380 · La opinión fundada primero

- **Requisitos:** REQ-193, REQ-194, REQ-195, REQ-196, REQ-197.
- **Nivel:** liviana.
- **Qué hay que hacer:** `journey/opinion.py` y `journey/_opinion.html` (ver «Definiciones compartidas») y el orden del prototipo en todo punto: «Opinión del sistema» (resultado y frase llana, «Por qué», «Con qué evidencia», «Qué le pregunta a la Comisión»), después «El texto completo del pliego y de la oferta» y al final «Decisión de la Comisión»; el estado, el historial y «Etapas fuera del equipo», al pie. En el panel del Cuadro, la página del punto, la ficha de «Por hacer», el detalle de «Propuesta del sistema» y «Observaciones». El aviso de que decide la Comisión, una vez por pantalla. La celda del Cuadro y la lista de «Corregir» nombran el resultado como el detalle.
- **Aviso de tareas anteriores:**
- **Verificación:** tests por requisito (cada motivo con su frase; ninguna pantalla con el nombre interno; el aviso una vez; el orden de los bloques; celda y detalle con el mismo nombre para cada resultado; lo leído con archivos en sus tres casos); todas las acciones siguen funcionando; comprobación del Coordinador con el procedimiento 9 del piloto, solo leyendo, y en la segunda demo en los dos temas.
- **No tocar:** `evaluon/assessment/` (qué resultado y qué motivo se asignan, las preguntas, los servicios), las rutas y los servicios de las acciones, el esquema, las instrucciones al modelo, `tasks.md`, el tablero, la spec.

### T-381 · «No determinado» se nombra por su causa

- **Requisitos:** REQ-198 (enmienda del 2026-12-05, ADR-0083).
- **Nivel:** liviana.
- **Qué hay que hacer:** la definición única de resultados y cuentas (`journey/por_hacer.py`) pasa de un «no determinado» a tres causas, con la regla del ADR-0083, y las usan `journey/opinion.py` (nombre y frase) y todas las pantallas que hoy nombran o cuentan «No determinado»: el Cuadro (celdas, filtros, pie y ayuda), los mosaicos y la lista «Por hacer», «Propuesta del sistema», el mapa del proceso, la portada, el primer panel, Evi y el historial del punto.
- **Aviso de tareas anteriores:**
- **Verificación:** tests por causa y de cada pantalla con un procedimiento inventado que tenga las tres; las invariantes de `por_hacer` con ocho resultados; comprobación del Coordinador con el procedimiento 9 del piloto (63, 22 y 8), solo leyendo, y en la segunda demo.
- **No tocar:** `evaluon/assessment/` (el resultado y el motivo guardados), el esquema, las instrucciones al modelo, las rutas y los servicios de las acciones, los archivos que se exportan, `tasks.md`, el tablero, la spec.

