# Spec 022 · Los controles externos del Cuadro de la Comisión

Estado: aprobada · Fecha: 2026-12-03 · Aprobó: responsable del proyecto (2026-12-03, «Sí, aprobada») · Carril: liviano (ADR-0081, elegido por el responsable el 2026-11-27, «Carril liviano»)

> La spec dice qué se necesita y por qué. Cada duda se marca `[A ACLARAR: pregunta concreta]`.

## Problema

La Comisión entregó el 2026-11-19 su Cuadro de cumplimiento. En él, cuatro controles de habilidad para contratar se hacen por consulta fuera de la oferta: sanciones de ARCA, REPSAL, deuda y condenas por delitos dolosos (artículo 18, incisos a, e, d y h de la Disposición 247/2022).

El sistema reconoce los tres primeros y los deja como «Falta la hoja de compliance». El cuarto no lo reconoce: un requisito del pliego que pide verificar condenas se evalúa leyendo la oferta, como si el oferente pudiera acreditarlo solo. Además, sanciones de ARCA y REPSAL figuran juntas bajo un único rótulo, cuando son dos consultas distintas, en lugares y momentos distintos.

Decisión literal del responsable (2026-11-19): «Lo de causas penales también debe entrar en hoja de compliance».

Enmienda (2026-12-04), decisión literal del responsable: «Lo de Atenas está mal el sistema se llama Atenea y es un sistema interno de arca que no se nombra en un pliego». El Cuadro de la Comisión lo llama «ATENA». Se quitó de REQ-176 y de los ejemplos el reconocimiento por nombre del sistema (T-374, pedida con «Termina de una vez»).

## Qué se necesita

| ID | Requisito | Origen normativo |
|---|---|---|
| REQ-176 | Un requisito del pliego que pide que la Comisión verifique, consulte o constate condenas por delitos dolosos o antecedentes penales del oferente queda como «Falta la hoja de compliance», con el rótulo «condenas por delitos dolosos». | Disp. AFIP 247/2022, art. 18 inc. h) |
| REQ-177 | La declaración jurada en la que el propio oferente dice no tener condenas ni causas penales sigue siendo un documento de la oferta y se evalúa por lectura, como hoy. | Disp. AFIP 247/2022, art. 18 |
| REQ-178 | Sanciones de ARCA (suspensión o inhabilitación) y REPSAL se reconocen como dos consultas distintas, cada una con su rótulo: «sanciones de ARCA» y «REPSAL». Un requisito que nombra las dos muestra los dos rótulos. | Disp. AFIP 247/2022, art. 18 inc. a) y e) |
| REQ-179 | Todo lo que hoy queda como «Falta la hoja de compliance» sigue quedando igual. | — |

## Ejemplos

| Texto del pliego | Hoy | Con esta feature |
|---|---|---|
| «La Comisión verificará que el oferente no registre condenas por delitos dolosos.» | Se evalúa leyendo la oferta | Falta la hoja de compliance (condenas por delitos dolosos) |
| «El oferente presentará declaración jurada de no tener causas penales.» | Se evalúa leyendo la oferta | Igual: se evalúa leyendo la oferta |
| «No podrán presentarse oferentes incluidos en el REPSAL.» | Falta la hoja (REPSAL o registro de sancionados) | Falta la hoja (REPSAL) |
| «Se verificará que el oferente no esté suspendido o inhabilitado por ARCA.» | Falta la hoja (REPSAL o registro de sancionados) | Falta la hoja (sanciones de ARCA) |
| «No podrán presentarse oferentes incluidos en el REPSAL o sancionados.» | Falta la hoja (REPSAL o registro de sancionados) | Falta la hoja (REPSAL; sanciones de ARCA) |

## Fuera de alcance

- La hoja de compliance como lista fija de cuatro consultas, con fecha y responsable de cada una (feature 005).
- Controles fijos por oferta que el pliego no nombra.
- Traer del Portal la consulta de sanciones de ARCA.
- Cambios de pantalla, de datos guardados o de instrucciones al modelo.
- Volver a evaluar los procedimientos ya evaluados: la regla rige para las evaluaciones que se pidan desde el despliegue.

## Criterios de aceptación

1. Cada fila de «Ejemplos» tiene un test que da el resultado de la columna «Con esta feature».
2. Los tests de REQ-176 y REQ-178 fallan con el código de hoy y pasan con el cambio.
3. Los tests actuales de verificaciones externas siguen pasando, salvo los que afirman el rótulo conjunto «REPSAL o registro de sancionados», que se actualizan a los dos rótulos nuevos (REQ-179).
4. La versión de las reglas de evaluación cambia, de modo que cada resultado nuevo registre con qué reglas se obtuvo (P6).

## Datos involucrados

Ninguno nuevo. Los textos de los tests son inventados, calcados de pliegos públicos (P4).

## Plan corto

Dos tareas. T-374: quitar del catálogo el reconocimiento por nombre del sistema y subir la versión de las reglas. T-370: sumar la entrada de condenas al catálogo de verificaciones externas, partir la de sancionados en dos y subir la versión de las reglas, con sus tests. Verificación liviana: diff y tests del área; suite completa una vez, al cierre. Como toca la lógica de evaluación por decisión de carril del responsable, si el cambio excede el catálogo y sus tests, se frena y se vuelve a preguntar.

Despliegue: requiere actualizar la raíz del piloto y reiniciar la aplicación; lo aprueba el responsable.

## Preguntas abiertas

Ninguna.
