# Tareas 027 · Opiniones que orientan y confirmación en bloque

Plan: `specs/027-opiniones-que-orientan/spec.md`, sección «Plan corto» (aprobado el 2026-12-06 por el responsable, «Sí, así», sobre el prototipo en pantalla)

Despliegue: aprobado 2026-12-06 (responsable del proyecto, por adelantado: «ya te di todas las indicaciones, no me pidas mas autorizaciones para seguir adelante ni para desplegar») · T-382 y T-383 desplegadas el 2026-12-06 con main `6d14317d`: raíz del piloto al día con main, estilos recolectados y aplicación y trabajadores reiniciados en el piloto y en las dos demos, sin migraciones y sin trabajos en curso al reiniciar; las tres responden · el Coordinador comprobó el procedimiento 9 del piloto con el código desplegado, solo leyendo: las 405 opiniones de «Evaluación y dictamen» cumplen (todo punto que no afirma tiene «Qué falta» y «Dónde se buscó», o «Dónde se busca» en las consultas externas); «documento que falta» y «falta el documento que pide el pliego» aparecen 0 veces en el Cuadro, la portada, la evaluación y las listas de confirmación; las 12 consultas externas se llaman «Se resuelve con una consulta externa» y 9 nombran su registro (las otras 3 no lo tienen guardado); las cuentas no cambian (70, 26, 12, 0 y 18; 138 puntos por decidir); la confirmación en bloque ofrece 8, 9 y 13 puntos para las ofertas 1, 2 y 3 · en la segunda demo el Cuadro y «Evaluación y dictamen» rinden con los nombres nuevos; la primera demo no tiene procedimientos cargados · suite completa sobre main más el lote: 9038 passed, 31 skipped · auditoría de fallas: `docs/auditorias/027-dictamen.md`, aprobado con observaciones, sin hallazgos · no se comprobó en pantalla ancha ni en el tema oscuro, y nadie confirmó puntos reales con la acción nueva (se probó con datos inventados)

> El tablero (`docs/tablero.md`) se genera de este archivo. Al aprobarse el despliegue, la línea de arriba pasa a `Despliegue: aprobado AAAA-MM-DD`.

Estados: pendiente · en curso · en verificación · terminada · bloqueada

**Ritmo (carril liviano, ADR-0081).** Dos tareas, una después de la otra; el desarrollador corre los tests de su área; un pull request por el lote y una suite completa al cierre. Las ramas de tarea no tocan este archivo ni el tablero.

**Definiciones compartidas.**

- **La opinión que no afirma (T-382).** `evaluon/journey/opinion.py` sigue siendo la única definición de lo que se muestra de la opinión de un punto, y `journey/_opinion.html` el único parcial. Para un punto «No encontrado en la oferta» o «Evidencia insuficiente en la oferta» arma las filas «El pliego pide», «Qué falta», «Qué encontró en la oferta», «Dónde se buscó» y «Qué le pregunta a la Comisión». Todo sale de lo que ya está guardado: las condiciones del resultado (`facts["condiciones"]`: la condición, su dato, su cita y su resultado), la página ilegible (`facts["ilegible"]`), la oración del pliego con su parte marcada (`journey/points.py`), las citas de la oferta (`journey/basis.py`) y los archivos leídos y las páginas sin leer (`journey/reading_note.py`), que pasan a pedirse también para los puntos con cita.
- **El nombre de la consulta externa (T-382).** El tercer nombre de un punto sin determinar pasa de «Se resuelve con un documento que falta» a «Se resuelve con una consulta externa» en la definición única de resultados y cuentas (`journey/por_hacer.py`), y de ahí en todas las pantallas. El registro sale de `facts["externo"]["consultas"]`; si está vacío, no se nombra ninguno.
- **Confirmar en bloque (T-383).** Un punto es confirmable en bloque si su resultado vigente es el que propuso el sistema, sin ninguna decisión, se muestra «Cumple» o «No aplica» y tiene fundamento: una cita de la oferta, un dato del Portal o una regla que dice en qué se apoya. La confirmación de cada punto pasa por el mismo servicio que confirma de a uno (`assessment/services/review.py`, `confirm`), dentro de una sola transacción: o se confirman todos los elegidos o ninguno.
- Los nombres del modelo (`Outcome`, `Doubt`) y lo guardado no se tocan: no hay migraciones.

| ID | Tarea | Requisitos | Depende de | Estado |
|---|---|---|---|---|
| T-382 | La opinión que no afirma dice qué falta, qué encontró y dónde se buscó, y la consulta externa se llama por su nombre en todas las pantallas | REQ-199, REQ-200, REQ-201, REQ-202, REQ-203 | — | terminada |
| T-383 | Confirmar en bloque, por oferta, los puntos que el sistema propone «Cumple» o «No aplica» con fundamento, con el aviso de a cuántos se aplica | REQ-204 | T-382 | terminada |

## Detalle

### T-382 · La opinión que dice qué falta

- **Requisitos:** REQ-199, REQ-200, REQ-201, REQ-202, REQ-203.
- **Nivel:** liviana.
- **Qué hay que hacer:** las filas nuevas de la opinión que no afirma, la frase del resultado que nombra lo que falta y el archivo de la página ilegible, «Dónde se buscó» siempre (hasta cinco archivos por nombre; con más, la cantidad y la lista plegada; lo que no se pudo leer, primero y con el enlace al original), lo que la lectura encontró por condición donde hoy hay una frase fija, y la explicación completa plegada. En el panel del Cuadro, la página del punto, la ficha de «Por hacer», el detalle de «Propuesta del sistema» y «Observaciones». El nombre «Se resuelve con una consulta externa» y el registro en las celdas del Cuadro, los filtros, los mosaicos, «Por hacer», el mapa del proceso, la portada, Evi, el historial del punto y las cuentas. Los puntos que afirman («Cumple», «No cumple», «No aplica») y los que esperan el informe técnico quedan como están.
- **Aviso de tareas anteriores:**
- **Verificación:** tests por requisito con un procedimiento inventado que tenga un documento que falta, una mención que no alcanza, una página ilegible, una cita que la revisión no sostuvo y una consulta externa con y sin registro; un test falla si una opinión que no afirma no tiene «Qué falta» o «Dónde se buscó», y otro si alguna pantalla dice «documento que falta»; comprobación del Coordinador con el procedimiento 9 del piloto, solo leyendo.
- **No tocar:** `evaluon/assessment/` (qué resultado y qué motivo se asignan, las frases que se guardan, los servicios), las rutas y los servicios de las acciones, el esquema, las instrucciones al modelo, los archivos que se exportan, `tasks.md`, el tablero, la spec.

### T-383 · Confirmar en bloque

- **Requisitos:** REQ-204.
- **Nivel:** plena (registra decisiones de la Comisión).
- **Qué hay que hacer:** en el Cuadro de cumplimiento, una acción por oferta que abre la lista de los puntos confirmables en bloque (ver «Definiciones compartidas») con el requisito y su punto del pliego, la opinión, el fundamento con su archivo y su página y el enlace al punto; dice «Se aplica a N puntos», deja destildar y pide la confirmación. El servicio confirma los puntos elegidos, uno por uno, con el mismo registro que la confirmación individual, y vuelve a comprobar en el servidor que cada punto sigue siendo confirmable: lo que el formulario mande de más no se confirma. Al terminar, el mensaje con cuántos puntos, quién y cuándo. Funciona sin JavaScript.
- **Aviso de tareas anteriores:**
- **Verificación:** tests del servicio (N puntos dejan N decisiones con su usuario y su hora, iguales a las individuales; sin permiso no confirma; un punto decidido, sin fundamento o que no es «Cumple» ni «No aplica» no se confirma aunque se lo pida; si uno falla no queda ninguno) y de la pantalla (la acción aparece solo con puntos confirmables; el aviso dice N; el punto destildado no se confirma; las cuentas cambian); el testeador evaluador altera el servicio y comprueba que los tests lo notan; comprobación del Coordinador con el procedimiento 9 del piloto, solo leyendo (8, 9 y 13 puntos).
- **No tocar:** el esquema, las instrucciones al modelo, la confirmación individual y las demás acciones, cómo evalúa el sistema, `tasks.md`, el tablero, la spec. De `evaluon/assessment/` solo se agrega la función que confirma varios puntos en `services/review.py`.
