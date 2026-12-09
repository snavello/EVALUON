# Plan 032 · El mismo requisito, tratado igual en todas las ofertas

Estado: aprobado por el responsable el 2026-12-09 («Aprobado», con el cambio de ir sobre el caso real, sin caso inventado) · Fecha: 2026-12-09

Spec: `specs/032-consistencia-entre-ofertas/spec.md` (REQ-233 a REQ-239, aprobada el 2026-12-09). Decisiones de origen: ADR-0104. Carril completo (ADR-0081), salvo REQ-236, que es de exposición y va con verificación liviana.

## Resumen del enfoque

Las seis decisiones del ADR-0104 se resuelven con reglas que leen solo tres cosas: el texto del pliego, datos del Portal y campos cerrados de la respuesta del modelo (ADR-0095). Ninguna lee las palabras del texto libre que escribe el modelo.

1. **REQ-233.** El analizador de la página del proceso aprende a leer la sección «Requisitos mínimos de participación» y guarda, por requisito del Portal, su «Tipo de documento» en una lista cerrada. La regla de presentación decide con ese dato, antes de mirar la oferta, así que el resultado es el mismo para todas.
2. **REQ-234 y REQ-235.** Los dos cambios son de `condition.py`: «no consta» con la oferta leída completa vale «la condición no se da» tenga o no un párrafo; y con la condición probada por cita o por el Portal, la conclusión «cumple» de la lectura propia ya no frena el «No aplica». Una lectura «no cumple» lleva el punto a «Para revisar» con las dos conclusiones guardadas.
3. **REQ-237.** El catálogo de `externals.py` manda solo. La marca del modelo pasa a ser una nota guardada en el punto.
4. **REQ-238.** Un analizador determinista busca en el texto de cada requisito «artículo N, inciso x» seguido de una norma con número y año, lo resuelve contra la base de normativa y lo guarda en una columna nueva del requisito. La Comisión lo confirma o lo quita en la matriz. La evaluación lo da al modelo antes que los artículos genéricos. No cambia ninguna instrucción al modelo.
5. **REQ-236.** La tarjeta arma una frase con campos que ya se guardan (la conclusión de la primera lectura y la respuesta cerrada `si/no/parcial` del verificador). No cambia ningún número.
6. **REQ-239.** Un test transversal comprueba que todo «Cumple» que estas reglas producen pasa por la segunda lectura, y que ninguna regla nueva usa listas de palabras sobre texto del modelo.

El orden es: primero la medición de partida y el esquema (lo que no depende de nada), después las reglas en paralelo por archivos, después la exposición, el corte vertical con un caso inventado y, al final, una sola vuelta de evaluación del piloto con una sola medición.

## Lo que se verificó en el código (y difiere de lo supuesto)

| Qué | Dónde | Hallazgo |
|---|---|---|
| Página del proceso del Portal | `portal/models.py` `PortalPage`; `portal/parsing/pagina.py` `parse_page` | La página se guarda cruda. `parse_page` lee cabecera, cronograma, garantías, renglones, documentos y circulares; **no lee** «Requisitos mínimos de participación». Hay un ejemplo público en `tests/portal/data/portal-chico/proceso.html` (líneas 764 a 845: `UC_Requistos`, tablas «Nº de requisito / Descripción / Tipo de documento», la económica puede decir «No se ingresaron requisitos económicos»). |
| Dónde se guardan los datos del proceso | `portal/importers/procedure.py` (`_FIELDS`, `_load_procedure`); `PortalProcedureData` | Hay una columna JSON por dato (`schedule`, `guarantees`) y un `item` de origen (`PortalItem`), de donde sale el enlace y la fecha de consulta (`item.page.url`, `item.page.fetched_at`) que pide P3. Un dato nuevo del Portal sigue el mismo camino. |
| Regla de presentación | `assessment/presentation.py` `rule` | Hoy corta con `None` si la oferta trae citas o si la lectura es incompleta, **antes** de mirar `PORTAL_MARK`. Por eso hoy el resultado depende de la oferta. Debe cambiar el orden. |
| `rules.py` | `RULES` (reglas-v24) | Orden: forma de garantía, condición, presentación, externos, técnico, ilegible, cuentas, Portal, firma, ausencia. `absence.rule` y `imposed.rule` también se llaman desde `services/evaluate.py` (líneas 1547 y 1597). |
| Segunda lectura | `assessment/verifier.py` | Es el verificador externo. Solo revisa las celdas con regla en `CITED_RULES` o sin regla, y salta «No aplica» (`SKIP_RULE`). Devuelve `sostiene` (`si`, `no`, `parcial`), `razonamiento` y `falta` (texto libre). `facts.verificador` lo guarda. «Probablemente cumple» es `Doubt.SIN_CORROBORAR` más `first_conclusion(facts)` leído de `facts.condiciones[i].resultado_modelo` (`journey/por_hacer.py`). |
| Marca «externo» del modelo | `services/evaluate.py:1116` (`pair.external_flagged`); `externals.rule`; `verifier.skip_reason`; `ai/external/guard.py` (`_external_requirement`, motivo `R_MODEL`) | La marca del modelo decide la espera de la hoja **y** además cierra la puerta de la salida externa. |
| Artículos de la norma de un requisito | `assessment/grounds.py` `norm_grounds`; `tenders/models.py` `NormSupport` | `NormSupport` exige un `step` (un pedido al modelo) y un `score` del reranker: no sirve para una asociación determinista. La guarda solo `proposal/norm_support.py` para sugerencias. El tope es `ASSESSMENT_NORM_UNITS_MAX = 4` y el texto de cada unidad de consecuencia se corta en `NORM_UNIT_MAX_CHARS = 1500`. |
| Matrices validadas | `tenders/services/validation.py` (`validate`, `_copy`, `open_new_version`) | Una versión validada queda fija (triggers). Cambiar una matriz validada exige una versión nueva, que copia lo confirmado. Los resultados quedan atados al requisito de su versión (`current_result` busca por requisito). |
| Reglas y versión | `settings.ASSESSMENT_RULES_VERSION` | Hoy `reglas-v24`, no `v18`. Pasa a `reglas-v25`. |
| El guion de solo lectura del 2026-12-09 (8 requisitos, 24 puntos) | — | **No está en el repositorio.** La medición necesita definirlo en código (ver «Medición»). |

## Componentes y diseño por requisito

### REQ-233 · La marca de presentación sale del Portal

**Dato y de dónde sale.** Tres fuentes, todas fijas: el texto del pliego (el reconocimiento que ya hace `presentation.is_physical` y `PORTAL_MARK`, que son expresiones sobre el texto del pliego), el dato del Portal y la lista cerrada de la forma del requisito del Portal. Nada sale del texto libre del modelo.

**Lectura del Portal (pieza C).**
- `portal/parsing/pagina.py` suma `_read_requirements`: recorre `UC_Requistos` y, por cada fila de las tres secciones (económicos, técnicos, administrativos), guarda `{seccion, numero, descripcion, tipo_documento, forma}`. `forma` es una lista cerrada: `documentacion_electronica` y `mesa_de_entrada`, por comparación exacta (sin acentos ni mayúsculas) con los dos rótulos que usa el Portal; cualquier otro rótulo es `otra` y se conserva el texto original en `tipo_documento`. La sección ausente se informa en `issues`, como las demás.
- Resultado: `page.data["requisitos_participacion"] = {"leida": bool, "items": [...]}`. «Leída» distingue una sección que no estaba de una sección vacía.
- `portal/importers/procedure.py`: `_FIELDS` suma el dato; `_load_procedure` lo guarda en `PortalProcedureData.requirements` (columna nueva, JSON, por omisión `{}` que significa «no se leyó»). Un procedimiento ya cargado se actualiza por el camino de siempre (REQ-050, con antes y después en el registro).
- **Procedimientos ya cargados (el piloto).** Un comando nuevo `completar_requisitos_portal` toma la página ya guardada de `PortalProcedureData.item.page.content`, la lee con el mismo analizador y completa la columna **sin salir a internet**. El enlace y la fecha son los de esa página. Deja un hecho de auditoría con el antes y el después. Si el procedimiento se cargó desde un documento del pliego (sin `item`), el comando lo informa y no completa nada.

**Regla (pieza D, `assessment/presentation.py`).** La rama del dato del Portal pasa **antes** de las guardas que dependen de la oferta (citas y lectura completa):

| Situación | Resultado |
|---|---|
| El pliego no ata la presentación a la marca del Portal (`PORTAL_MARK` no coincide) | Sigue como hoy (la rama «no consta» de la oferta). |
| Una circular toca el requisito | Sigue como hoy (`CIRCULAR_QUESTION`): se mira antes que el Portal. |
| La marca atada al Portal, la columna sin leer, la lista vacía, o algún requisito con forma `otra` | Sigue como hoy (`MARK_QUESTION`): no se decide sin dato. |
| Ningún requisito del Portal pide `mesa_de_entrada` | «Cumple» propuesto, regla `presentacion_portal_electronica`, con la cita del Portal (los requisitos listados y su forma, ítem de origen, enlace y fecha). Igual para todas las ofertas. |
| Algún requisito pide `mesa_de_entrada` | «No determinado» con pregunta que nombra ese requisito del Portal (sección, número), regla `presentacion_portal_mesa`. Igual para todas. |

La lista vacía no se toma como «ninguno la pide» (nada la respalda): ver duda 11.

**Segunda lectura.** La regla nueva de «Cumple» se agrega a `verifier.CITED_RULES`, con la cita del Portal en `combined.portal`. Así el verificador la revisa como a `portal_cumple` (ADR-0095: barrera cuando da «Cumple»). Si la etapa externa está apagada, queda como todo «Cumple» de regla del Portal hoy (el verificador solo resta, REQ-124). Ver duda 4.

### REQ-234 · «No consta» se decide por la respuesta cerrada (pieza E, `assessment/condition.py`)

Hoy `decide` manda a «no se sabe» (`cita_sin_respuesta` y `citas_sin_ubicar`) a un grupo que respondió `no_consta` y trajo un párrafo. El cambio:

- Un grupo que respondió `no_consta` con un párrafo, ninguno que respondió `si` o `no` con cita ubicada, la oferta leída completa (`criteria.complete`): la condición **no se da**, fundamento `lectura_completa`. El campo cerrado es la respuesta `se_da`; el párrafo no decide.
- El párrafo se guarda en `facts.condicion_verificada` como `texto_mirado`, solo si el sistema lo ubicó en los archivos (`GroupAnswer.quotes`). Uno que no se ubicó se cuenta pero no se muestra como cita.
- **Se conserva** `contradiccion`: un `no_consta` con dos o más citas (T-401, H4: la instrucción pide citar los dos textos de una contradicción). Es la cantidad de citas del campo `citas`, no palabras. Ver duda 5.
- Un `si` sin cita ubicada, un grupo sin respuesta y la lectura incompleta siguen como hoy: «no se sabe».
- El `Step` y las respuestas de los grupos ya se guardan: sin cambios en el registro (P6).

### REQ-235 · Manda la condición, salvo contradicción (pieza E, mismo archivo)

La «doble llave» (`shows_topic`, `_concluded_by_reading`, `_protected`) se parte según en qué se funda la condición:

- **Fundada en cita de la oferta o en dato del Portal** (`BASIS_QUOTE`, incluida `portal_grounded`). Si la lectura propia concluyó «cumple» (o tiene citas y datos sueltos), el punto es «No aplica» propuesto, con `facts.condicion_verificada.lectura_propia` guardando la conclusión que se dejó de lado. Si la lectura propia concluyó «no cumple», o el campo cerrado `usa_opcion` dice `si`, es una contradicción: el punto va a «Para revisar» por el camino de `_unsure` con `por_que_no_se_sabe = lectura_contradice_condicion`, la pregunta nombra la condición y la ficha guarda las dos conclusiones. Se nombra «Falta saber si este punto aplica» (`cs`, regla `condicion_sin_determinar`): no se agrega un nombre nuevo (ADR-0083). Ver duda 7.
- Una conclusión de la lectura propia que no se pudo sostener (`NO_CITATION`, `UNCORROBORATED`, `CONTRADICTION`, `NOT_EVALUATED`, `DOUBT`) sigue bloqueando el «No aplica»: no se pisa lo que otra causa ya decidió (`_protected`).
- **Fundada en «no consta» con lectura completa** (`BASIS_READING`): la doble llave **no cambia**. La spec dice «con cita o con dato del Portal»; sin eso no se suelta (conservador, P3). Ver duda 6.

Un «No aplica» no es un «Cumple» para la segunda lectura (`skip_reason` lo salta): la barrera es la propia prueba de la condición. Ver REQ-239.

### REQ-237 · Consulta externa solo por el pliego (pieza F, `assessment/externals.py`, `assessment/rules.py`)

- `externals.rule` decide solo con `match(texto del pliego)`. Sin entrada del catálogo, devuelve `None` aunque `pair.external_flagged` sea verdadero.
- La marca del modelo queda como nota en `facts.externo_nota = {"marcado_por_el_modelo": true}` (campo cerrado, `externals.note(pair)` llamado desde `rules.apply`). La ficha la muestra como nota (pieza J). El punto sigue su lectura.
- `RULE_MODEL` y la rama de `combined.doubt == EXTERNAL` sin catálogo se retiran. Un test comprueba que todo punto con `Doubt.EXTERNO` nuevo trae `facts.externo.consultas` no vacío: «dice qué consulta espera». Los puntos viejos con `externo_modelo` siguen leyéndose.
- **Puerta externa.** `verifier.skip_reason` y `ai/external/guard.py` siguen tratando la marca del modelo como motivo para no mandar nada afuera. Cambiar eso es un cambio de seguridad (P4). El plan no lo toca sin decisión: ver duda 2. Con la puerta como está, el punto marcado en una sola oferta sigue su lectura local pero no pasa por la segunda lectura.

### REQ-238 · El artículo que el requisito cita (piezas G, H, I)

**Cómo se reconoce la cita (texto del pliego, analizador determinista).** `tenders/proposal/norm_citations.py`, sin modelo:
- Sobre el texto de cada cita del requisito (sin acentos ni mayúsculas) busca `art.`/`artículo` + número + (opcional) `inciso`/`inc.` + letra o número, y dentro de la misma oración una referencia con tipo, número y año: `(decreto|disposición|ley|resolución|decisión administrativa) N.º NNN/AAAA` (año de dos cifras: 50 o más es 19xx; menos, 20xx; así `297/03` es 2003).
- Una cita de artículo **sin** una norma con número y año en la misma oración («artículo 12 del presente pliego») no se asocia ni se avisa: es una referencia interna.
- Un nombre de norma sin número («el Reglamento del Régimen de Contrataciones») no se asocia: queda fuera del alcance. Lo informa el guion de la pieza A (cuántos hay en el caso), no la pantalla.

**Cómo se resuelve contra la base.** Se busca la norma por tipo, número y año entre las `norms.Norm` con un `Document` en uso y vigente a la fecha de autorización del procedimiento (el mismo régimen que usa la propuesta, P8). Luego la unidad por número de artículo y, si hay inciso, la unidad hija. Resultados cerrados por cita:

| Estado | Cuándo | Qué se hace |
|---|---|---|
| `resuelta` | La norma está y la unidad es única | Se asocia la unidad más profunda hallada. Se guarda `unit_id`, norma, versión del corpus y `corpus_version` (P8). |
| `inciso_no_hallado` | El artículo está y el inciso no | Se asocia el artículo y la matriz avisa. |
| `norma_no_cargada` | No hay tal norma en uso | No se asocia nada y la matriz avisa («cita la norma X, que no está en la base»). |
| `articulo_no_hallado` o `ambigua` | La norma está y el artículo no, o hay dos unidades posibles | No se asocia nada y la matriz avisa. |
| `con_cambios` | La unidad tiene modificaciones o derogaciones vigentes a la fecha | Se muestra y no se da al modelo (el texto vigente no se arma de forma confiable: mismo criterio que `norm_support.py`). Ver duda 8. |

**Dónde queda (esquema en la pieza B).** `tenders_requirement.norm_citations`, JSON, lista por omisión, una entrada por cita con `{texto_citado, norma, articulo, inciso, estado, unit_id, corpus_version, quitada}`. Se llena al armar el borrador (`tenders/proposal/run.py` `_save`) y para una versión nueva sin propuesta propia con un comando (`proponer_normas_citadas`), sobre el borrador. `validation._copy` copia la columna. No se agrega una tabla.

**Matriz validada y versión nueva.** Una matriz validada no se toca. Para el piloto se abre una versión nueva (`open_new_version`), el comando llena la columna en el borrador, la Comisión confirma o quita y valida. Ver «Qué se vuelve a evaluar» y duda 1.

**Confirmar o quitar (pieza H).** `review.correct` gana el parámetro `norm_citations_removed` (los índices que se quitan), por el mismo camino que `applicability` y `depends_on`: historial con antes y después, quién y cuándo (`RequirementChange`), sin acción nueva. Lo que queda sin tocar al validar vale como confirmado por la validación, como los requisitos propuestos. Solo en borrador. La matriz muestra por requisito los artículos asociados con su estado y los avisos, y deja quitar cada uno. Los textos de la matriz son una oración aprobada antes de programar (duda 9).

**Qué recibe el modelo (pieza I).** `grounds.norm_grounds` pone primero las unidades citadas (estado `resuelta` o `inciso_no_hallado`, sin quitar), en el orden del texto, y después las asociadas por la matriz y las de la consecuencia. El tope sigue en 4 en total: si el requisito cita más de 4 unidades, entran las primeras 4 y la matriz avisa cuántas quedaron afuera. La unidad citada entra con su texto completo hasta `NORM_UNIT_MAX_CHARS`, cortado en el límite de la unidad con el aviso «texto recortado» si no entra; la pieza A mide el largo de los tres artículos del caso para confirmar que 1500 alcanza antes de tocar el tope. `render_norms` no cambia: mismo formato, otro orden. **Ninguna instrucción al modelo cambia**, así que no hay versión nueva de instrucción ni cambia `tests/test_instrucciones_revisadas.py` (si en la pieza I se pidiera agregar una línea de contexto al bloque de la normativa, eso sí sería un cambio de instrucciones: verificación plena, huella nueva en `Run.prompt_versions` y revisión de `specs/016-calidad-medible/revision-instrucciones.md` con su test).

**Registro.** `facts.normas_citadas` en el resultado: qué unidades recibió el modelo y de dónde salió cada una (`citada`, `matriz`, `consecuencia`), más `Run.parameters` con el tope. Cada evaluación sigue guardando su `NormGround` como cita `NORMA`.

### REQ-236 · «Probablemente cumple, a verificar» dice qué confirmó y qué no (pieza J, exposición)

Campos cerrados que ya existen: la conclusión de la primera lectura (`por_hacer.first_conclusion`), las citas de la oferta ubicadas, y `facts.verificador.respuesta` (`no` o `parcial`). El texto libre del verificador es `falta` (qué falta, que ya se muestra en la pregunta). Plantilla fija en `journey/opinion_frases.py`:
- `parcial`: «La lectura concluyó que {cumple|no cumple} según «{archivo}», página {n}. La segunda lectura lo confirmó en parte; no confirmó: {falta}.»
- `no`: «La lectura concluyó que {cumple|no cumple} según «{archivo}», página {n}. La segunda lectura no lo confirmó: {falta}.»
- Sin `falta` guardado: «… y no dijo qué parte.»

`falta` se **muestra** tal cual, nunca decide nada (ADR-0095). Si las frases no alcanzan con datos reales, la salida es una versión nueva del verificador con un campo cerrado por condición (`confirmado` por condición): sería un cambio de instrucciones externas (verificación plena, evals, aprobación del responsable). No está en esta feature: ver duda 3. `por_hacer` no cambia y los números no se mueven (REQ-224); el control de números lo prueba.

### REQ-239 · Barrera de la segunda lectura y sin listas de palabras (pieza L, solo tests)

- Test que recorre `rules.RULES`: toda regla que puede dejar «Cumple» con cita está en `verifier.CITED_RULES`, o es «No aplica» (`facts.aplica = false`) o es una de las reglas que el plan 004 ya decide por código con documentos nombrados. Si se agrega una regla nueva de «Cumple» sin entrar ahí, falla.
- Test de punta a punta con un verificador simulado: un «Cumple» de `presentacion_portal_electronica` lleva `facts.verificador`; si el verificador responde `parcial`, el punto queda «Probablemente cumple».
- Test de ADR-0095: ninguna de las reglas tocadas importa ni usa una lista de palabras sobre `explanation`, `razonamiento`, `falta` o `dato` del modelo (los dos módulos se revisan por inspección de las expresiones usadas, con la lista de las expresiones permitidas sobre el texto del pliego).
- Lo que el ADR-0104 dice en la decisión 2 («un Cumple que resulte de ahí pasa igual por la segunda lectura») se cumple así: el «Cumple» de la lectura propia sigue su camino normal hacia el verificador, porque la regla de la condición ya no lo frena; un «No aplica» no pasa por él (no hay qué revisar de una cita de «cumple»): ver duda 4.

## Modelo de datos

Un solo agente hace todo el esquema y la configuración compartida (pieza B). Dos columnas, una migración en cada app, un cambio de configuración.

| Dónde | Cambio | Para qué |
|---|---|---|
| `portal_procedure_data.requirements` | JSON, por omisión `{}` (significa «no se leyó») | REQ-233 |
| `tenders_requirement.norm_citations` | JSON, por omisión `[]` | REQ-238 |
| `settings.ASSESSMENT_RULES_VERSION` | `reglas-v24` a `reglas-v25` | Cambian las reglas que deciden (P6) |
| `tenders/services/validation.py` `_copy` | Copia `norm_citations` a la versión nueva | REQ-238 |

- Sin tablas nuevas, sin tipos de hecho de auditoría nuevos, sin valores nuevos en las restricciones de `Doubt`, `Purpose` ni `PassName` (todo cabe en `facts`).
- `[A CONFIRMAR]` al empezar la pieza B: que agregar una columna con valor por omisión a `tenders_requirement` no dispara los triggers que rechazan cambios en versiones validadas. Hay precedente (`applicability`, migración 0012 de `tenders`), pero se prueba sobre una versión validada.
- Las instrucciones vigentes (`evaluacion`, `contraste`, `clausulas`, `condicion`, `ausencia`, `verificador-v3` y las de la matriz) no se editan.

## Flujo de IA

Esta feature **no agrega pedidos al modelo ni cambia instrucciones**. Lo que cambia en el flujo:

- **Recuperación.** No cambia la búsqueda normativa. Los artículos citados se resuelven por tipo, número y año, sin vectores ni reranker.
- **Generación.** Cambia solo qué normas llegan al modelo y en qué orden (`render_norms`, mismo formato). Los pedidos de la condición (`condicion-v1`) y de la lectura propia siguen igual; lo que cambia es cómo el código usa su campo cerrado `se_da` y su lista `citas`.
- **Cita.** Lo que se muestra del modelo sigue siendo un recorte literal del archivo (ADR-0090). El párrafo de un «no consta» se muestra solo si se ubicó.
- **Abstención.** Se conserva «no determinado» cuando falta el dato: Portal sin leer, lista vacía, forma `otra`, norma no cargada, artículo no hallado, lectura incompleta.
- **Segunda lectura.** El verificador no cambia. Cambia qué reglas le llegan (la de presentación) y se agrega un test de que no se le saltea un «Cumple».

## Registro de auditoría (P6)

| Qué | Dónde queda |
|---|---|
| Requisitos del Portal leídos y de qué página, con enlace y fecha | `PortalProcedureData.requirements`, ítem de origen, `PortalPage.url` y `fetched_at`; hecho de auditoría del comando que completa un procedimiento ya cargado |
| Decisión de presentación | `facts.regla` (`presentacion_portal_electronica`, `presentacion_portal_mesa`), cita del Portal en `combined.portal`, `version_reglas = reglas-v25` |
| «No consta» como «no se da» | `facts.condicion_verificada` (respuesta, fundamento `lectura_completa`, `texto_mirado`, documentos leídos, respuesta de cada grupo) |
| Conclusión de la lectura propia que se dejó de lado, o que contradice | `facts.condicion_verificada.lectura_propia` y `por_que_no_se_sabe` |
| Marca del modelo sobre una consulta externa | `facts.externo_nota` |
| Artículos citados: lo que se reconoció, lo que se quitó | `Requirement.norm_citations` y `RequirementChange` (antes, después, quién y cuándo) |
| Artículos que recibió el modelo | `facts.normas_citadas` y la cita `NORMA` del resultado; versión del corpus |
| Todo | `Run.prompt_versions` (sin cambios de instrucciones), `reglas-v25` y el tope en `Run.parameters` |

## Qué se vuelve a evaluar en el piloto

Principio: **nada se borra**. Las corridas y los resultados anteriores quedan; la corrida nueva es otra (`Run` nuevo, resultados solo de inserción).

1. **Antes de tocar nada** (pieza A): el guion de solo lectura saca de la corrida vigente el conteo por causa de los 8 requisitos y 24 puntos, la lista de los 3 requisitos que citan un artículo, cuántas decisiones de la Comisión hay sobre el piloto y el largo de los tres artículos. Se guarda **fuera del repositorio**.
2. **Por qué es una evaluación completa.** REQ-238 pide una versión nueva de la matriz (la actual está validada). Los resultados quedan atados al requisito de su versión y la grilla toma la versión de la última corrida: una corrida parcial sobre la versión nueva dejaría los demás requisitos sin resultado en pantalla. Además REQ-233 a REQ-237 cambian reglas que corren sobre todas las ofertas. Es la misma cantidad de trabajo que la evaluación original (la spec lo pide así) y las 3 ofertas × 32 requisitos son los puntos que el guion compara.
3. **Con qué.** IA local con GPU, **una corrida a la vez** y con el equipo enchufado (se comprueba antes: a batería la placa se limita y las evaluaciones fallan por tiempo). Sin otra medición a la vez. La segunda lectura externa corre dentro de la evaluación: se comprueba antes que esté activa y que el tope por procedimiento alcance (5 USD, ADR-0103); no se lee ninguna clave.
4. **En qué orden.** (a) Se corre `completar_requisitos_portal` sobre el procedimiento. (b) Se abre la versión nueva, se corre `proponer_normas_citadas`, el evaluador de la Comisión confirma o quita y valida. (c) Se evalúa el procedimiento completo. (d) Se corre el guion de consistencia contra la corrida de partida y `controlar_numeros`.
5. **Cómo se compara.** La corrida de partida es la última de la versión vieja, intacta. El guion compara punto por punto (oferta y requisito por número y por la cita del pliego, porque los ids cambian con la versión) y deja el informe fuera del repositorio.
6. **Decisiones de la Comisión ya tomadas.** No se trasladan solas a los resultados nuevos: quedan en el historial del resultado viejo. El conteo del paso 1 dice si hay alguna. Con alguna, hay que decidir antes de evaluar (duda 1).

## Corte vertical previo (ADR-0025)

> **Cambio pedido por el responsable (2026-12-09): no hay caso inventado.** «por que un caso inventado, hagamoslo sobre el real, el invento puede no ser adecuado, este ya sabemos que lo es». Es una excepción al corte vertical del ADR-0025 para esta feature, como la del ADR-0103 para la 030. Lo que sigue en esta sección queda reemplazado por esto:
>
> - **No se arma `caso-032`** ni se corre un corte vertical con el modelo local (piezas K y M, abajo).
> - **Los tests de cada pieza** siguen usando datos inventados mínimos, escritos en el propio test (P4: el texto del caso real no va al repositorio).
> - **La prueba de forma se hace con el caso real, sin placa:** antes de evaluar, un guion de solo lectura (pieza M) aplica las reglas nuevas a las salidas ya guardadas del piloto y cuenta, por causa, qué puntos cambiarían. Sirve de pronóstico con conteo (ADR-0095) y detecta un error de forma sin gastar una evaluación. Lo que depende de que el modelo vea el artículo citado (REQ-238) solo se conoce con la evaluación.
> - Después, la evaluación completa del piloto y la única medición (pieza N).

Un caso inventado y chico, `tests/assessment/data/caso-032/`: dos ofertas y cinco requisitos con contenido inventado, copiado de la forma y la variedad de los documentos reales (nunca su texto). El resultado esperado de cada punto se escribe **antes** de correr nada.

| Requisito inventado | Reproduce | Esperado (resumen) |
|---|---|---|
| R1 presentación atada a «Requiere presentar…» del Portal, con una página del proceso inventada en dos variantes | REQ-233 | Con las dos filas electrónicas: «Cumple» propuesto con el dato del Portal en las dos ofertas. Con una fila de Mesa de Entrada (prueba sin modelo): las dos en «Para revisar», la pregunta nombra ese requisito. |
| R2 condicional cuya condición no se menciona en una oferta y se menciona de pasada en otra | REQ-234 | Misma condición («no se da») y mismo estado en las dos. |
| R3 condicional que el Portal muestra que no se da, y una oferta cuya lectura propia dice «cumple» y otra «no cumple» | REQ-235 | «No aplica» propuesto en la primera; «Para revisar» con las dos conclusiones en la segunda. |
| R4 que nombra el Registro de Proveedores, y otro texto que el modelo puede marcar «externo» | REQ-237 | R4 espera la hoja en las dos con la consulta nombrada; el otro, en ninguna, con la nota en la ficha donde corresponda. |
| R5 que cita «artículo 7, inciso m» de una norma inventada cargada y un artículo de una norma inventada ausente | REQ-238 | El artículo 7 inciso m figura asociado y llega al modelo primero; la norma ausente se avisa y no se asocia nada. |

REQ-236 se prueba con resultados guardados (un `facts.verificador` simulado `parcial` y `no`), sin llamar al servicio externo. Los casos de las ramas que el modelo no controla (qué responde el modelo, qué marca como externo) se prueban en los tests con respuestas simuladas; la corrida con el modelo local es la prueba de forma: **si falla en forma, no se mide el caso real**.

## Medición (P7, ADR-0024, ADR-0025, ADR-0095)

**Umbral, copiado de la spec y escrito antes de medir.** Una sola medición con el caso del piloto, después de volver a evaluar:

| N.º | Umbral |
|---|---|
| 1 | Requisitos cuyo resultado difiere entre ofertas por la forma de decidir del sistema: de 8 a 3 o menos (quedan los dos de «probablemente cumple»; se admite uno más) |
| 2 | Puntos «Para revisar»: de 20 a 18 o menos |
| 3 | Puntos que pasan a «Cumple» sin segunda lectura cuando correspondía: 0 |
| 4 | Control de números (`controlar_numeros`): 0 diferencias |

**Qué es «difiere por la forma de decidir».** La spec lo dice pero el guion del 2026-12-09 no está en el repositorio. La pieza A lo define en código y con datos cerrados antes de cualquier ajuste: un requisito cuyo resultado difiere entre ofertas y en el que al menos un punto salió por una de las seis causas del ADR-0104, reconocida por `facts.regla`, `Result.doubt` y `por_que_no_se_sabe` (por ejemplo `presentacion_fisica_sin_marca`, `cita_sin_respuesta`, `citas_sin_ubicar`, una conclusión propia que frenó un «No aplica», `externo_modelo`, la falta de un artículo citado). Las diferencias por documentos distintos no cuentan. La lista de los 8 requisitos de partida se fija con la corrida actual **antes** de implementar y no se rehace después.

**Cómo se mide.**
- El guion de la pieza A se corre sobre la corrida de partida (conteo por causa) y de nuevo sobre la corrida nueva. El encargo de cualquier ajuste cita ese conteo; no se da un pronóstico sin él.
- La medición es una: `medir_consistencia` sobre la corrida completa del piloto, a cargo del Coordinador, nunca con otra medición en la GPU.
- Hasta dos rondas de ajuste. Los hallazgos de una medición van en **una** tarea de corrección y se mide de nuevo. Lo que no llega pasa, con su impacto, a la lista de revisión (ADR-0024), salvo que se pierda un requisito o se viole un principio (ADR-0025).
- El informe de la medición registra el **commit medido**, el **commit final** y que la diferencia solo estrecha reglas; si agrega un camino a «Cumple», «No cumple» o «No aplica», se repite (ADR-0095, punto 3).
- Conjunto dorado (P7): se corre `medir_evaluacion` con el caso chico inventado antes y después. `correr_evals` y `medir_matriz` no se corren: no cambia la recuperación ni las instrucciones de consulta ni de la matriz.
- Textos de los casos reales: nunca a tests, commits ni informes.

## Orden, dependencias y paralelismo

Lo primero que permite probar de punta a punta es la pieza A (la medición de partida sobre el caso real). Las piezas son la base de `tasks.md`; las tareas se numeran después.

| Pieza | Qué | Archivos que toca (solo ella) | Depende de | Verificación |
|---|---|---|---|---|
| A | Guion de consistencia y línea de base, solo lectura | `evaluon/assessment/consistency.py` (nuevo), `evaluon/assessment/management/commands/medir_consistencia.py` (nuevo), `tests/assessment/test_consistency.py` | — | Plena |
| B | Esquema y configuración | `evaluon/portal/models.py` y su migración, `evaluon/tenders/models.py` y su migración, `evaluon/settings.py`, `evaluon/tenders/services/validation.py` (`_copy`) | — | Plena |
| C | REQ-233: leer los requisitos del Portal y completar los ya cargados | `evaluon/portal/parsing/pagina.py`, `evaluon/portal/importers/procedure.py`, `evaluon/portal/management/commands/completar_requisitos_portal.py` (nuevo), `tests/portal/**` | B | Plena |
| D | REQ-233: la regla de presentación y su cita | `evaluon/assessment/presentation.py`, `evaluon/assessment/verifier.py` (`CITED_RULES`), `tests/assessment/test_presentacion_portal.py` | C | Plena |
| E | REQ-234 y REQ-235: condición | `evaluon/assessment/condition.py`, `evaluon/assessment/not_applicable.py` (solo si hace falta), tests de `condition` | — | Plena |
| F | REQ-237: consulta externa solo por el pliego | `evaluon/assessment/externals.py`, `evaluon/assessment/rules.py`, tests; `verifier.py` y `ai/external/guard.py` solo con la duda 2 resuelta, y entonces después de D | — (D si toca `verifier.py`) | Plena |
| G | REQ-238: reconocer, resolver y guardar el artículo citado | `evaluon/tenders/proposal/norm_citations.py` (nuevo), `evaluon/tenders/proposal/run.py` (`_save`), `evaluon/tenders/management/commands/proponer_normas_citadas.py` (nuevo), tests | B | Plena |
| H | REQ-238: ver, confirmar y quitar en la matriz | `evaluon/tenders/services/review.py`, `evaluon/tenders/services/matrix_page.py`, `evaluon/journey/temas/s2_matriz.py`, `evaluon/journey/temas/s2_matriz_acciones.py`, `evaluon/templates/journey/temas/s2_matriz.html`, tests | G | Plena |
| I | REQ-238: dárselo al modelo primero | `evaluon/assessment/grounds.py`, `evaluon/assessment/services/evaluate.py` (registro de las normas dadas), tests | G | Plena |
| J | REQ-236 y lo que la ficha muestra de las demás | `evaluon/journey/opinion_frases.py`, `evaluon/journey/opinion.py`, `evaluon/templates/journey/_ph_ficha.html`, tests de la ficha | D, E, F y las frases aprobadas | Liviana |
| K | (Retirada a pedido del responsable: no hay caso inventado) | — | — | — |
| L | REQ-239: pruebas transversales | `tests/assessment/test_req239_barrera.py` (nuevo) | D, E, F | Plena |
| M | Ensayo sin placa sobre el caso real: aplicar las reglas nuevas a las salidas guardadas del piloto y contar por causa (solo lectura) | Guion e informe fuera del repositorio; registro corto en `specs/032-.../verificacion/` | C a L | Plena |
| N | Piloto: completar, versión nueva, evaluar y medir (una vez) | Ninguno de código; informe fuera del repositorio y registro en `verificacion/` | M, A | Plena |
| O | Cierre: suite completa, control de números, tablero | Los del Coordinador | N | — |

**Se puede hacer a la vez** (no se pisan archivos ni dependen entre sí): A, B, E y F (sin tocar `verifier.py`). Después de B: C y G. Después de C: D. Después de G: H e I a la vez. Cuando D, E y F terminaron: J y L a la vez.

**No se puede a la vez:**
- B es la única que toca esquema y `settings.py`; ninguna otra pieza hace migraciones.
- D y F si F toca `verifier.py`: se encadenan (D, después F).
- E es la única que toca `condition.py`: REQ-234 y REQ-235 son una sola pieza.
- J es la única que toca `opinion_frases.py`, `opinion.py` y la ficha.
- M y N usan la GPU: de a una, y nunca junto con otra medición.

## Nivel de verificación por pieza

| Pieza | Nivel | Por qué |
|---|---|---|
| A, B, C, D, E, F, G, H, I, L, M, N | Plena | Lógica de evaluación, datos, esquema y seguridad. Test que falla antes y pasa después, por requisito. |
| J | Liviana | Solo exposición: texto de la ficha a partir de datos ya guardados. Diff, tests del área, registro corto. Excepción: lo que muestra de REQ-235 (las dos conclusiones) lo guarda E, que es plena. |
| K | (Retirada a pedido del responsable: no hay caso inventado) | — | — | — |
| Suite completa | Una vez al cierre del lote, sobre la rama combinada con `main` (ADR-0012); una vez más sobre `main` antes de la auditoría | Los desarrolladores corren solo los tests de su área. |

## Cobertura de requisitos

| Requisito | Cómo se resuelve | Piezas | Cómo se verifica |
|---|---|---|---|
| REQ-233 | «REQ-233»: lectura del Portal (C) y regla (D) | B, C, D, J | Tests del analizador con `portal-chico` y variantes inventadas; tests de la regla (las dos ramas, igual en todas las ofertas, lista vacía, forma `otra`, circular); corte vertical R1; umbrales 1 y 2 |
| REQ-234 | «REQ-234» (`decide`) | E, J | Dos ofertas leídas completas, una con párrafo y otra sin él: misma condición y mismo estado; `contradiccion` se conserva; umbral 1 |
| REQ-235 | «REQ-235» (doble llave por fundamento) | E, J | Condición no se da con el Portal y lectura «cumple» da «No aplica»; con «no cumple» da «Para revisar» con las dos conclusiones; con «no consta» la doble llave sigue; umbrales 1 y 2 |
| REQ-236 | «REQ-236» (frase fija con campos cerrados) | J | Tarjeta de un punto «Probablemente cumple» con `parcial` y con `no`; los números del resumen no cambian; `controlar_numeros` |
| REQ-237 | «REQ-237» (solo catálogo, nota del modelo) | F, J | Requisito sin entrada del catálogo y marcado en una oferta: en ninguna espera la hoja; requisito del Registro de Proveedores: espera en todas con la consulta nombrada |
| REQ-238 | «REQ-238» (reconocer, resolver, guardar, confirmar, dar al modelo) | B, G, H, I | Tests del analizador (con y sin inciso, año de dos cifras, norma ausente, sin norma, ambigua), de `review.correct`, de `grounds.norm_grounds` (orden y tope 4) y de la copia a la versión nueva; corte vertical R5 |
| REQ-239 | «REQ-239» | D, E, L | Test transversal de `CITED_RULES` y de ADR-0095 |
| No funcional: una medición, dos rondas | «Medición» | A, N | Informe con commit medido y final |
| No funcional: volver a evaluar no tarda más que la original | «Qué se vuelve a evaluar» | N | Tiempo contra la corrida de partida |
| No funcional: sin servicios externos nuevos | «Flujo de IA» | todas | Ningún pedido nuevo; revisión del diff |

## Verificación contra la constitución

| Principio | Cumple | Nota |
|---|---|---|
| P1 Spec fuente de verdad | sí, con diferencias a resolver | Hay seis puntos de la spec que el código no deja cumplir al pie de la letra sin una decisión (ver «Puntos de la spec»). |
| P2 Trazabilidad | sí | Cada pieza lleva sus `REQ-NNN`; el commit y el test también. |
| P3 Recomienda, la Comisión decide | sí | Cada «Cumple» o «No aplica» nuevo lleva su fundamento: el dato del Portal con enlace y fecha, la cita de la condición, o los archivos leídos. Sin dato, «no determinado». El artículo asociado lo confirma o quita la Comisión. |
| P4 Datos | sí, con una duda | Todo local. El Portal es público. Los casos reales no van al repositorio. La puerta externa por la marca del modelo no se toca sin decisión (duda 2). |
| P5 Local y reproducible | sí | Sin dependencias nuevas. Dos migraciones con el comando de siempre. |
| P6 Auditoría | sí | «Registro de auditoría». |
| P7 Evals | sí | «Medición»: umbral escrito antes, una medición, dos rondas. |
| P8 Normativa versionada | sí | Cada artículo asociado guarda la norma, la unidad y la versión del corpus. |
| P9 Hojas de compliance | sí | El sistema no infiere consultas: solo el catálogo, sobre el texto del pliego. |
| P10 Simplicidad | sí | Dos columnas JSON, sin tablas ni pedidos nuevos. Se reutilizan el analizador del Portal, `review.correct`, `_copy` y la cadena de reglas. Se retiran `RULE_MODEL` y la rama del modelo de `externals`. |
| P11 Compuertas | sí | Plan y despliegue los aprueba el responsable. |

## Decisiones

**ADR nuevo propuesto, sin escribir** (estado «propuesto»; número a confirmar por el Coordinador, el último es el 0104):
- **ADR-0105 · El artículo citado y los requisitos del Portal se guardan en columnas JSON del dato que ya existe.** Decide: (a) `PortalProcedureData.requirements` y `Requirement.norm_citations` como columnas JSON, (b) la asociación del artículo por analizador determinista sobre el texto del pliego, (c) una versión nueva de la matriz para llevarla a una matriz validada. Alternativas: tablas propias (más estructura y migraciones, mejor consulta por unidad), reconocer la cita al evaluar y no guardarla (no cumple «mostrarlo en la matriz para confirmarlo», y no se registra), o ampliar `NormSupport` (le falta `step` y `score`). Las dos columnas no se pueden quitar sin otra migración: por eso un ADR.

## Riesgos

| Riesgo | Impacto | Mitigación y cómo se detecta |
|---|---|---|
| Un «No aplica» propuesto por una condición mal respondida | Un punto exigible sin evaluar | Solo con cita ubicada o dato del Portal; con «no consta» la doble llave sigue; la lectura «no cumple» o `usa_opcion = si` lleva a «Para revisar». El Coordinador lee el fundamento de todos los «No aplica» nuevos de la corrida (umbral de lectura, como en la 028). Test con condición que se da y con lectura incompleta. |
| «No consta» con un párrafo que era una contradicción real | Una condición que sí se da pasa a «no se da» | Se conserva `contradiccion` (dos o más citas). El párrafo se muestra en la ficha. La doble llave sigue protegiendo al requisito. Duda 5. |
| Un artículo mal resuelto (la norma equivocada, un artículo de otro anexo) | El modelo evalúa con un texto que no es | Número y año exactos, versión vigente a la fecha, una sola unidad posible; si no, no se asocia y se avisa. La Comisión lo ve y lo quita. Test con dos unidades del mismo número. |
| Un artículo citado con cambios vigentes | Se da un texto desactualizado | Estado `con_cambios`: se muestra y no se da al modelo. Duda 8. |
| Un requisito que cita más de 4 artículos o artículos largos | Se pierde texto o crece el pedido | Tope 4 con aviso; recorte en el límite de la unidad con aviso; la pieza A mide el largo antes. |
| El Portal cambia el rótulo de «Tipo de documento» | La regla deja de decidir | Un rótulo desconocido es `otra` y la regla no decide (abstención). Un test fija los dos rótulos conocidos. |
| El procedimiento del piloto no tiene página guardada (cargado desde un documento) o su seguimiento ya terminó | No hay dato del Portal para REQ-233 | El comando lo informa y no completa; se resuelve antes de evaluar, por el guion de la pieza A. |
| Puntos ya decididos por la Comisión en el piloto | La corrida nueva los muestra sin decisión | El guion de la pieza A cuenta las decisiones antes de evaluar; el historial del resultado viejo no se borra; duda 1. |
| Una versión nueva de la matriz cambia las ids de los requisitos | Comparar la corrida nueva con la de partida | El guion compara por número de requisito y cita del pliego, no por id. |
| La marca del modelo, que se vuelve nota, deja un «Cumple» sin segunda lectura | Un «Cumple» que no pasó por la barrera | Hoy la puerta externa la bloquea; no se toca sin decisión (duda 2). El guion cuenta cuántos puntos quedan así: debe dar 0 o los nombra el informe. |
| La GPU a batería o dos mediciones a la vez | Fallos por tiempo o resultados mezclados | Se comprueba que el equipo esté enchufado antes de cada corrida; de a una. |
| La clave de la segunda lectura externa vence o el tope no alcanza | La corrida sale sin el verificador y los «Cumple» no pasan por la segunda lectura | Se comprueba que la etapa esté activa y el tope por procedimiento antes de evaluar; si no corre, no se mide el umbral 3. No se lee ninguna clave. |
| Un cambio de `condition.py` rompe tests de la 028 | Tests en rojo | La pieza E los reescribe uno por uno y lo informa; no se borra ninguno sin test que lo reemplace. |

## Puntos de la spec que el código no deja cumplir al pie de la letra

El plan los resuelve como se dice; si el Coordinador o el responsable piensan otra cosa, cambia la pieza que se indica.

1. **REQ-238 «al armar la matriz» y matrices ya validadas.** Una matriz validada es inmutable. Para el piloto hace falta una versión nueva y una evaluación completa (pieza N).
2. **REQ-239 y los «No aplica».** Un «No aplica» no pasa por la segunda lectura (`skip_reason`, `SKIP_RULE`). El ADR-0104 decisión 2 dice «un Cumple que resulte de ahí pasa igual por la segunda lectura»; hoy nada así existe: el «Cumple» de la lectura propia sigue a la segunda lectura como siempre. Duda 4.
3. **REQ-237 y la puerta externa.** La marca del modelo sigue cerrando la puerta de P4 aunque el punto deje de esperar la hoja.
4. **REQ-236 «qué confirmó».** El verificador devuelve una sola respuesta cerrada por punto (`si/no/parcial`) y un texto libre. No hay campo cerrado por condición.
5. **REQ-233 con lista vacía.** «Si ninguno la pide» se cumple también con cero requisitos; el plan no lo toma como evidencia (duda 11).
6. **Criterio numérico.** «Difiere por la forma de decidir» no tiene definición en código ni el guion está en el repositorio; la pieza A la escribe antes de medir.

## Decisiones abiertas para el responsable

> **Cómo quedaron (Coordinador, 2026-12-09).** Ninguna cambia lo que el responsable decidió en el ADR-0104; el plan sigue en todas la opción recomendada. La 1 va por (a): en el piloto la Comisión no confirmó ningún punto todavía, y el guion de la pieza A lo vuelve a contar antes de evaluar. La 2 va por (a): no se toca la puerta de la salida externa (seguridad, P4). Las 3 a 8 y la 11 son supuestos técnicos conservadores. La 9 es una compuerta dentro del desarrollo: las frases de pantalla se le presentan al responsable con ejemplos reales antes de programarlas. La 10: ADR-0105, escrito.

Cada una trae su opción recomendada, que es la que el plan asume. Las tres primeras cambian el alcance o tocan seguridad; las demás son supuestos del plan que se pueden objetar.

1. **Versión nueva de la matriz del piloto y evaluación completa (REQ-238).** Opciones: (a) versión nueva, evaluación completa de las 3 ofertas, las decisiones viejas quedan en el historial y no se trasladan; (b) no tocar la matriz del piloto y probar REQ-238 solo con el caso inventado, midiendo el resto con una corrida completa sobre la versión actual. (a) cumple la spec y mide todo. (b) evita perder decisiones y no mide REQ-238 con el caso real. Recomiendo (a), después de que el guion diga cuántas decisiones hay; con alguna, se pregunta cómo trasladarla.
2. **La marca del modelo y la puerta de la salida externa (REQ-237).** Opciones: (a) no tocar la puerta (el punto marcado en una oferta sigue su lectura local y no pasa por la segunda lectura; es una diferencia que queda entre ofertas); (b) la puerta deja de mirar la marca del modelo y se apoya en el catálogo y en la clase del documento (ADR-0101: tributario, previsional, sanciones e identidad nunca salen). (b) cierra la diferencia y es un cambio de seguridad (verificación plena y su visto bueno). Recomiendo (a) ahora y (b) solo si la medición muestra que esa diferencia pesa.
3. **La frase de REQ-236.** Opciones: (a) usar los campos que ya se guardan (conclusión de la primera lectura, `parcial` o `no`, y el texto `falta` del verificador mostrado tal cual); (b) pedirle al verificador un campo cerrado por condición (versión nueva de su instrucción, evals, aprobación). Recomiendo (a); si las frases con datos reales no alcanzan, (b) en otra feature. Las frases exactas se presentan para su aprobación antes de programar.
4. **El «Cumple» de la presentación por el Portal y la segunda lectura (REQ-233, REQ-239).** Opciones: (a) entra a `CITED_RULES` y lo revisa el verificador como a los demás «Cumple» con dato del Portal; (b) queda como regla de código sin segunda lectura (como la forma de garantía). Recomiendo (a), por ADR-0095 («segunda lectura como barrera cuando da Cumple»). Con (a), si el verificador no corrobora, el punto queda «Probablemente cumple» y el resultado ya no es igual en las tres ofertas solo si el verificador responde distinto a cada una (se mide).
5. **«No consta» con dos o más citas (REQ-234).** Opciones: (a) se conserva como contradicción («no se sabe»); (b) se trata como cualquier «no consta». Recomiendo (a): es lo que pide la instrucción de la condición.
6. **Doble llave con «no consta» y lectura completa (REQ-235).** Opciones: (a) sin cambio, la spec habla de cita o dato del Portal; (b) también se suelta. Recomiendo (a).
7. **Nombre del punto cuya condición no se da pero la lectura dice «no cumple» (REQ-235).** Opciones: (a) «Falta saber si este punto aplica» (`cs`); (b) un nombre nuevo. Recomiendo (a) (ADR-0083, no agregar un décimo nombre sin necesidad).
8. **Artículo citado con cambios vigentes.** Opciones: (a) se muestra en la matriz y no se da al modelo; (b) se da con un aviso. Recomiendo (a), igual que el respaldo normativo.
9. **Textos de pantalla.** La matriz (artículo asociado, avisos de norma ausente o artículo no hallado) y la ficha (nota de la marca del modelo, las dos conclusiones, la frase de REQ-236) se aprueban como oración antes de programar, con la tabla de ejemplos reales, como en 025 y 026.
10. **Número de ADR.** ADR-0105 propuesto (ver «Decisiones»); a confirmar por el Coordinador.
11. **Lista vacía de requisitos del Portal (REQ-233).** Opciones: (a) no se decide («Para revisar» como hoy); (b) «Cumple» (ninguno la pide). Recomiendo (a): con cero filas no hay dato que citar.
