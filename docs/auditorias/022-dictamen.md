# Dictamen de auditoría de fallas · Feature 022 (controles externos del Cuadro de la Comisión)

- **Alcance:** `specs/022-controles-externos-del-cuadro/`, rango 2c5ab9c4..f63aff77 (`origin/main`). Incluye T-370 (commits fb13152c y 0ea5de6c), los registros de verificación, el cierre de gestión (f883a87e, 375ec5d5) y el merge del PR #519. Entran también en el rango, pero no son de esta feature, la spec 024, el dictamen 023 y 12 normas de Infoleg en `corpus/`. Código revisado: `evaluon/assessment/externals.py` (+23 líneas), `evaluon/settings.py` (reglas-v15 a reglas-v16) y 10 archivos de `tests/assessment/`. Auditoría de fallas según ADR-0036 y ADR-0052, carril liviano (ADR-0081). La lectura se hizo con `git show` y `git diff` sobre `origin/main`, sin modificar nada.
- **Resultado:** aprobado

## Hallazgos

Sin hallazgos que impidan funcionar ni que expongan datos.

1. **Menor, no bloqueante · REQ-179 (límite del alcance).** `evaluon/assessment/externals.py`, entrada `sanciones_arca`: `r"|\b(?:suspendid|inhabilitad)[oa]s?\b.{0,60}\b(?:arca|afip)\b"`. Solo reconoce suspensión o inhabilitación si el texto nombra «ARCA» o «AFIP» a menos de 60 caracteres. Comprobado con el patrón extraído: «no esté suspendido o inhabilitado por la dgi» no se reconoce (resultado: False); «sancionados por el Ministerio de Trabajo» e «inhabilitados por ARCA» sí. Un pliego que diga «inhabilitado» sin nombrar el organismo se evalúa leyendo la oferta, que es el comportamiento anterior. No hay regresión, es un límite. Habría que decidir si hace falta ampliar el patrón. Pasa a la lista de revisión.
2. **Menor, no bloqueante · P3 (dependencia de la redacción).** La entrada `condenas_dolosas` solo reconoce el pliego con un verbo de verificación a menos de 100 caracteres de «condena», «antecedentes penales» o «delito doloso». Sin esa cercanía, o con un verbo como «validada», no lo reconoce (comprobado con el patrón extraído). El resultado queda en lectura de la oferta, no en una conclusión inventada. El registro de verificación ya acepta este costo («el control de las condenas» sustantivo ya no se reconoce).

## Para la auditoría de cumplimiento (no bloquea)

- `tasks.md` dice `Despliegue: pendiente` y T-370 figura terminada, con `verificacion/T-370.md` (verificación y reverificación). Los commits de código nombran T-370 y los requisitos REQ-176 a REQ-179.
- No se revisó la trazabilidad completa ni la redacción de los tests.
- El diff incluye commits de otras features (024, 023, corpus), por el rango pedido.

## Lo que se controló y está bien

- **Catálogo:** `repsal` y `sanciones_arca` reemplazan a `sancionados`. Una búsqueda en `evaluon`, `tools` y `docs/glosario.md` no dejó referencias a la clave vieja `sancionados`. Los prompts históricos solo hablan de «registro de sancionados» en lenguaje natural y no se tocaron.
- **REQ-177 (falsos positivos con declaración jurada):** probado el patrón de `condenas_dolosas` con textos propios. «declaración jurada de no tener causas penales» no se reconoce, y «declaración jurada … debería ser validada por la firma» tampoco. Con el verbo estricto `_CONVICTION_VERB` (sin «valid» ni «control» sueltos) se corrige el falso positivo que había detectado el testeador (H-1). «la comisión verificará … condenas» y «ATENA» sí se reconocen.
- **REQ-178:** «sancionados … Ministerio de Trabajo» e «inhabilitados por ARCA» dan `sanciones_arca`, y REPSAL da `repsal`. El registro de verificación confirma que la fila 6 sale con los dos rótulos en el orden de la spec.
- **REQ-179 y P6:** `ASSESSMENT_RULES_VERSION` pasa de `reglas-v15` a `reglas-v16`. El registro dice que 11 de 11 textos reconocidos por el catálogo viejo siguen reconocidos.
- **Tests:** sin `skip`, `xfail` ni `assert True` agregados en `tests/` dentro del rango (comprobado con el diff). Los tests de otras áreas solo actualizan rótulo y versión.
- **P4:** el diff de código no agrega URLs, claves ni clientes de API. Las URLs de Infoleg están en `corpus/manifiesto.csv`, que registra la fuente pública de normas públicas, y no están en el camino de pliegos y ofertas. No se tocó ningún cliente externo.
- **Alcance:** no hay cambios en prompts, modelos, migraciones ni plantillas, como pedía la spec.
- **Tablero:** `python tools/tablero.py --check` responde «docs/tablero.md está al día».

## Lo que no se pudo verificar

- **Suite completa y tests del área (P7):** no se corrieron en la auditoría. Se toma como dato no verificado por el auditor lo que dicen los registros: 76 pasan en el área y 8.634 pasan, 31 salteados, en la suite completa con main a83dcd02. Lo único ejecutado fue el patrón de `externals.py` con textos propios.
- **Evals contra la IA local:** no se corrieron. El cambio no toca instrucciones ni modelos.
- **Historial completo de git en busca de secretos:** solo se revisó el diff del rango.
- **Despliegue:** requiere actualizar la raíz del piloto y reiniciar la aplicación, y no se verificó.

## Veredicto

**Sin hallazgos que impidan funcionar ni que expongan datos.** Aprobado, con dos observaciones menores que no bloquean.
