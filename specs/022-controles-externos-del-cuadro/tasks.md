# Tareas 022 · Los controles externos del Cuadro de la Comisión

Plan: `specs/022-controles-externos-del-cuadro/spec.md`, sección «Plan corto» (aprobado el 2026-12-03 por el responsable, «Sí, aprobada»)

Despliegue: aprobado 2026-12-04 (responsable del proyecto, «Si», a la pregunta «¿Despliego main en el piloto y las demos, con la 024 y la 022 juntas?», hecha en el despliegue de la 024; raíz del piloto al día con main `e4887d89`; aplicación y trabajadores reiniciados en el piloto y en las dos demos; `ASSESSMENT_RULES_VERSION` en `reglas-v16` en los tres; sin migraciones ni volver a evaluar; el 2026-12-04, con T-374 y por «Termina de una vez», raíz al día con main `8ca66749`, los tres reiniciados y en `reglas-v17`)

> El tablero (`docs/tablero.md`) se genera de este archivo. Al aprobarse el despliegue, la línea de arriba pasa a `Despliegue: aprobado AAAA-MM-DD`.

Estados: pendiente · en curso · en verificación · terminada · bloqueada

**Ritmo (carril liviano, ADR-0081, elegido por el responsable aunque toca el catálogo de evaluación).** Una tarea; el desarrollador corre los tests de su área; una sola verificación y una sola suite completa al cierre. La rama de tarea no toca este archivo ni el tablero. Si el cambio excede el catálogo y sus tests, se frena.

| ID | Tarea | Requisitos | Depende de | Estado |
|---|---|---|---|---|
| T-370 | Catálogo de verificaciones externas: sumar condenas por delitos dolosos y separar sanciones de ARCA de REPSAL | REQ-176, REQ-177, REQ-178, REQ-179 | — | terminada |
| T-374 | Catálogo de verificaciones externas: dejar de reconocer por nombre el sistema de consulta de condenas (Atenea, interno de ARCA) | REQ-176 | T-370 | terminada |

### T-370 · Condenas y sanciones en el catálogo

- **Requisitos:** REQ-176, REQ-177, REQ-178, REQ-179.
- **Nivel:** liviana.
- **Qué hay que hacer:** en `evaluon/assessment/externals.py`, sumar al catálogo la entrada de condenas por delitos dolosos (rótulo «condenas por delitos dolosos») y partir la entrada `sancionados` en dos: «sanciones de ARCA» y «REPSAL». Subir `ASSESSMENT_RULES_VERSION`. Un test por cada fila de la tabla «Ejemplos» de la spec.
- **Aviso de tareas anteriores:** (T-231) la declaración jurada que el oferente completa y adjunta es un documento de la oferta, no una verificación externa: la entrada nueva solo reconoce el pliego que dice que la condena se verifica o consulta (el reconocimiento por nombre del sistema se quitó en T-374).
- **Verificación:** `tests/assessment/test_externals.py` y los tests de `tests/assessment` que afirman el rótulo viejo; los tests nuevos fallan antes del cambio y pasan después.
- **No tocar:** instrucciones al modelo (`evaluon/**/prompts/`), modelos de datos y migraciones, pantallas y plantillas, `tasks.md`, el tablero, la spec.

### T-374 · El sistema de condenas no se reconoce por nombre

- **Requisitos:** REQ-176 (enmienda del 2026-12-04).
- **Nivel:** liviana.
- **Qué hay que hacer:** en `evaluon/assessment/externals.py`, quitar de la entrada de condenas la palabra «ATENA» (el sistema se llama Atenea, es interno de ARCA y los pliegos no lo nombran). Subir `ASSESSMENT_RULES_VERSION` a `reglas-v17`, porque la v16 ya corrió en el piloto. Quitar el test de la fila eliminada y sumar uno que afirme que el nombre solo no se reconoce.
- **Verificación:** `tests/assessment`; el test nuevo falla antes del cambio y pasa después.
- **No tocar:** instrucciones al modelo, modelos de datos y migraciones, pantallas y plantillas.
