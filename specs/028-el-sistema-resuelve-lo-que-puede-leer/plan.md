# Plan 028 · El sistema resuelve lo que puede leer

Estado: aprobado · Fecha: 2026-12-06 · Aprobó: responsable del proyecto, por adelantado (2026-12-06: «ya te di todas las indicaciones, no me pidas mas autorizaciones para seguir adelante ni para desplegar»). El Coordinador lo revisó contra la spec y decidió sobre las dudas del planificador (abajo); esas decisiones quedan a la vista para que el responsable las pueda objetar

Spec: `specs/028-el-sistema-resuelve-lo-que-puede-leer/spec.md` (REQ-205 a REQ-212). Carril completo.

## Dudas para el Coordinador

**Decisiones del Coordinador (2026-12-06).** Los supuestos de los puntos 1, 2, 3, 4, 6, 7, 8 y 9 quedan como están. Dos cambios:

- **Punto 5.** Un punto que no se pudo evaluar no se cuenta como «Evidencia insuficiente en la oferta»: lleva su propio nombre, «No se pudo evaluar», en las celdas, los filtros y las cuentas, porque su causa es otra (ADR-0083: un punto sin determinar se nombra por su causa). Lo hace T-397.
- **Rama de integración.** Las tareas de esta feature se integran en la rama `028-integracion`, no en `main`: `main` queda siempre en condiciones de desplegarse (la feature 027 se despliega antes). T-384 es la excepción: va a `main`, porque solo agrega la herramienta de medición y la línea de base se toma con `main` más T-384. La rama se integra a `main` cuando el lote A pase su medición.

Ninguna frena el plan. Cada una tiene el supuesto con que se planificó; si el Coordinador lo cambia, cambia la tarea que se indica.

1. **REQ-208 sin su segunda parte casi no mueve los números.** Leyendo `combine.py` y `criteria.py`, lo que no necesita enmienda es el aviso (qué archivo, qué páginas, si podían responder ese punto) y el nombre del motivo de una duda; lo que de verdad libera puntos (dar por verificada una ausencia o por faltante un documento sin haber leído toda la oferta) es la parte (b). El umbral 1 (25 % o menos sin determinar) puede no alcanzarse en el lote A por eso. El plan mide el lote A sin (b), registra lo que falta y mide el lote B (T-405 y T-406) solo si el responsable aprueba el ADR-0086. Supuesto: es lo que la spec quiere.
2. **Universo del umbral 1.** La spec dice «puntos que no esperan el informe técnico ni una consulta externa» y mide «con las 48 respuestas conocidas». Supuesto: la cifra principal es sobre las respuestas conocidas que no esperan ni informe ni consulta externa; la cifra sobre todos los puntos del procedimiento medido se informa al lado. (T-384.)
3. **Filas que el filtro ya descarta.** El filtro (`filter.py`, motivos `obligacion_organismo`, `ejecucion_contrato`, `derecho_posterior`) sigue descartando esas filas y van a la lista de descartes; la clase se propone para las filas que llegan a la matriz. La spec dice que un requisito posterior o de la Administración «queda en la matriz». Supuesto: se refiere a los que el filtro dejó pasar (los 38 del procedimiento 9 vienen de una lista cargada a mano, sin filtro). (T-388.)
4. **El Cuadro y las dos clases que no se evalúan.** Supuesto: esas filas no se piden a la evaluación ni aparecen como filas del Cuadro (así no cambia ninguna cuenta); se ven con su clase en la matriz. La spec no pide una línea en el Cuadro que las nombre. (T-393.)
5. **Nombre del punto «no se pudo evaluar».** ADR-0083 tiene tres nombres para el punto sin determinar. Supuesto: se cuenta como «Evidencia insuficiente en la oferta» y su opinión dice «No se pudo evaluar». Alternativa: un cuarto nombre en todas las pantallas. (T-397, ADR-0092.)
6. **Unicidad en el nivel literal de las citas.** La spec dice que una cita que coincide con más de un lugar no se ubica. Hoy el nivel literal toma la primera aparición. Supuesto: la unicidad rige para los niveles nuevos; el literal no cambia (si cambiara, citas hoy ubicadas dejarían de estarlo). (T-390, ADR-0090.)
7. **Quién carga el caso-00 para medir.** La spec dice «sobre una carga hecha por la herramienta de medición». La herramienta de medición existente evalúa un procedimiento ya cargado. Supuesto: el Coordinador carga el caso-00 en el clon con los comandos que ya existen (`cargar_oferta`, el Portal, la propuesta y validación de la matriz) y la herramienta nueva lo mide; ninguna tarea carga archivos con texto de ofertas. (T-385.)
8. **Conjunto dorado (P7).** Supuesto: el conjunto dorado de esta feature es `medir_evaluacion` (caso chico inventado y caso-00) y `medir_matriz` (la lista presente de los casos 00 y 06, porque la propuesta de la matriz suma una pasada). `correr_evals` (consultas a la normativa) no se corre: no cambia recuperación ni instrucciones de consulta. Se justifica en «Medición».
9. **Pantallas nuevas contra la 027.** T-397 toca `journey/opinion.py`, `journey/por_hacer.py` y plantillas que la 027 (T-382, T-383) también toca: se integra después de ellas.

## Resumen del enfoque

El lote cambia cuatro cosas del núcleo y una de la matriz, y mide una vez.

1. La matriz suma una clase por requisito (columna nueva, valor por omisión «obligatorio para todos») que propone una pasada nueva y valida la Comisión dentro de su validación (REQ-206, ADR-0088). La evaluación no pide los requisitos posteriores a la adjudicación ni los de la Administración.
2. Para un requisito condicional, un paso nuevo por condición distinta comprueba si la condición se da en la oferta; «No aplica» sale con doble llave (ADR-0087, REQ-205).
3. El cumplimiento por ausencia lo propone el modelo una vez por requisito y lo revisa un pedido enfocado por oferta (ADR-0089, REQ-207). Las cuentas entre cifras las hace el código con las cifras citadas (ADR-0091, REQ-210).
4. La cita se ubica con comparación tolerante por niveles y se guarda siempre el recorte del archivo (ADR-0090, REQ-209). Un pedido que no responde se reintenta y, si falla, solo ese punto queda sin determinar (ADR-0092, REQ-211).
5. La herramienta de medición lee las respuestas conocidas por cláusula del pliego y por oferente (REQ-212) y es lo primero que se hace, para tomar la línea de base antes de tocar nada.

Lo que cambia la constitución (la lectura de los documentos que pueden responder el requisito, en lugar de toda la oferta) va aparte y al final (REQ-208 parte b, T-405).

## Qué existe hoy y qué no (verificado en el código)

| Qué | Dónde se vio | Hoy |
|---|---|---|
| Una falla del servicio (no `InputTooLongError`) en un pedido hace fallar la oferta | `services/evaluate.py`, `_group_result`, `_contrast_pair`, `evaluate_offer`, `execute` | La oferta no se guarda |
| «No aplica» por forma de garantía | `guarantee_form.py`, `rule` | Regla con datos del Portal |
| «No aplica» por opción no usada, lista cerrada de cinco más «otra» | `options.py`, `rule`, `marked_rule`; `proposed["opcion"]` desde `tenders/proposal/extraction.py` (`OPTIONS`) y `run.py` (`_save`) | Decide con `usa_opcion` del modelo y que ningún grupo haya citado |
| Un solo lugar para el texto y la cuenta de «No aplica» | `not_applicable.py` (`LABELS`, `KEY`, `outcome_key`) | El resultado guardado es «cumple» con `facts.aplica = false` |
| Ausencia por lista cerrada de formas | `criteria.py` (`ABSENCE_FORMS`, `absence_form`, `by_absence`, `_NOT_ABSENCE`), `absence.py`, `rule` | Seis formas de oración completa |
| La lectura incompleta es de toda la oferta | `combine.py`, `combine()` (`warning = bool(unread or without_reading or unread_groups)`); `criteria.complete` | Frena `SIN_DOCUMENTO`, ausencia y «No aplica» por opción |
| Ubicación de citas | `citations.py`, `locate_text` (literal con espacios colapsados y, si no, sin ruido de escaneo, mínimo 12 caracteres), `_make` (guarda `reading.canonical_text[start:end]`) | Sin mayúsculas ni acentos ni diferencias chicas ni unicidad |
| Comparación del Portal | `portal_facts.py` (`_guarantee_comparison`, `required_percent`, `amounts`) | Garantía contra el total del Portal; sin módulos ni plazos |
| Clase de un requisito | `tenders/models.py`, `RequirementClass` (formal, económico, técnico) | No existe la clase de aplicación |
| Medición contra respuestas conocidas | `evaluation.py` (`load_commission_cells`, `cell_accuracy`, `observed_cells`) y `medir_evaluacion.py` | Las celdas se identifican por oferta y fila de la matriz |
| Pasadas y motivos con restricción en la base | `PassName` (`tenders_run_step_pass_name_valid`), `Purpose` (`assessment_step_purpose_valid`), `Doubt` (`assessment_result_doubt_valid`) | Cada valor nuevo pide migración |

`[A CONFIRMAR]` al empezar T-386: que agregar una columna con valor por omisión a `tenders_requirement` no dispara los triggers que rechazan UPDATE sobre las versiones validadas.

## Componentes

Módulos nuevos (en negrita) y los que cambian. La columna «Tarea» dice dónde se hace.

| Componente | Cambio | Tarea |
|---|---|---|
| **`assessment/known_answers.py`**, `management/commands/medir_evaluacion.py` | Lee las respuestas por cláusula y oferente, ubica, mide y escribe la corrida | T-384 |
| `tenders/models.py`, `assessment/models.py`, dos migraciones, `settings.py`, `tenders/services/validation.py` (`_copy`) | Esquema y configuración compartida | T-386 |
| **Instrucciones** `condicion-v1`, `ausencia-v1`, `ausencia-revision-v1`, `matriz-clasificacion-v1` | Cuatro nuevas, ninguna edición de las vigentes | T-387 |
| **`tenders/proposal/classification.py`**, `tenders/proposal/run.py` | Pasada que propone la clase | T-388 |
| `tenders/services/review.py`, `matrix_page.py`, `journey/temas/s2_matriz*.py`, `templates/journey/temas/s2_matriz.html` | La Comisión ve y corrige la clase | T-389 |
| `assessment/citations.py` | Niveles tolerantes y unicidad | T-390 |
| **`assessment/calculations.py`**, `rules.py` | Cuentas | T-391 |
| `services/evaluate.py`, `combine.py` | Reintento y aislamiento | T-392 |
| `offers/services/sheets.py`, `services/evaluate.py`, `services/matrix.py`, `services/technical.py` | No se piden las dos clases | T-393 |
| **`assessment/condition.py`**, `options.py`, `not_applicable.py`, `prompting.py`, `rules.py`, `services/evaluate.py` | «No aplica» fundado | T-394 |
| `absence.py`, `criteria.py`, `prompting.py`, `services/evaluate.py` | Ausencia propuesta y revisada | T-395 |
| **`assessment/reach.py`**, `combine.py`, `services/evaluate.py` | Aviso por punto y nombre de la duda (REQ-208 a) | T-396 |
| `journey/opinion.py`, `journey/por_hacer.py`, `journey/reading_note.py`, plantillas | Se muestra la cuenta, la clase, el «no se pudo evaluar», el aviso | T-397 |
| `combine.py`, `criteria.py`, `options.py`/`condition.py` | La lectura completa pasa a ser la de los documentos que pueden responder (REQ-208 b) | T-405, bloqueada |

Cómo se comunican: la propuesta de matriz (`tenders`) deja la clase en `tenders_requirement`; la evaluación (`assessment`) lee `applicability` y `depends_on` por el ORM, nunca al revés. Todo corre en el equipo (P4, P5); ningún paso nuevo usa el modelo externo.

## Modelo de datos

Todo en la migración de T-386; nada más toca el esquema.

- `tenders_requirement.applicability`: texto, valores `todos` (obligatorio para todos, por omisión), `condicional`, `posterior`, `administracion`, con CHECK de valores como las demás columnas (`_valid`).
- `tenders_requirement.depends_on`: texto, vacío por omisión: el fragmento literal del pliego que pone la condición (solo en `condicional`).
- `PassName.CLASIFICACION` (`clasificacion`) en `tenders_run_step_pass_name_valid` (y en `tenders_discarded_row_source_pass_valid` solo si el CHECK lo comparte; `[A CONFIRMAR]`).
- `assessment.Doubt.NO_SE_PUDO_EVALUAR` (`no_se_pudo_evaluar`, 18 caracteres, cabe en los 30 de la columna) en `assessment_result_doubt_valid`.
- `assessment.Purpose`: `condicion`, `ausencia`, `rev_ausencia` (12 caracteres; la columna admite 15) en `assessment_step_purpose_valid`.
- Sin tablas nuevas. Lo demás va en columnas JSON que ya existen: `Result.facts` (claves nuevas `condicion_verificada`, `ausencia`, `cuenta`, `no_se_pudo_evaluar`, `lectura` con las páginas sin leer y si podían responder), `Run.counts`, `Run.anomalies`, `Step.parsed`.
- Las matrices ya validadas quedan con `applicability = todos` por el valor por omisión; `validation._copy` copia las dos columnas a la versión nueva.
- `ASSESSMENT_RULES_VERSION` pasa de `reglas-v17` a `reglas-v18` (cambia lo que deciden las reglas). Las instrucciones vigentes (`evaluacion-v14`, `contraste-v5`, `clausulas-v6`, `matriz-extraccion-v14`, `matriz-filtro-v11`) no se editan.

## Flujo de IA

### REQ-206 · Clase del requisito (ADR-0088)

- **Qué se recupera.** Nada de la oferta. Por lotes de filas firmes y sugeridas formales y económicas ya filtradas: la cita de la fila, el encabezado de su punto (`Unit.heading`) y la `opcion` que dio la extracción.
- **Qué se le pide.** `matriz-clasificacion-v1` (nueva, hasta 50 líneas, 5.000 caracteres: ADR-0070): por fila, `clase` (`todos`, `condicional`, `posterior`, `administracion`), `depende_de` (un tramo copiado de la cita, solo si es condicional) y `motivo`. Definiciones generales, sin ejemplos de casos.
- **Cita.** El sistema acepta `depende_de` solo si es un tramo literal de la cita de la fila (`quotes.locate`); si no, queda vacío. La clase de una fila con `opcion` de la extracción es `condicional` por regla.
- **Abstención.** Salida inválida o fila no devuelta: `todos` y anomalía.
- **Registro.** Un `RunStep` por pedido, pasada `clasificacion`, con instrucción, versión, modelo, parámetros, lo que leyó y lo que respondió (P6); la copia queda en `Requirement.proposed`.
- **Validación.** La Comisión corrige con `review.correct` (campos nuevos `applicability`, `depends_on`), con historial antes y después; `validate` suma `by_applicability` al hecho `matrix_validation`. Se hace una vez por pliego, con el resto de la matriz.

### REQ-205 · No aplica fundado (ADR-0087)

- **Cuándo corre.** Después del armado de la oferta y antes de leer los requisitos. Se juntan los requisitos condicionales de la matriz (`applicability == condicional` con `depends_on`; y, para una matriz anterior, los que tienen `proposed["opcion"]`, como hoy) y se agrupan por condición distinta (texto sin acentos ni mayúsculas).
- **Reglas con datos del Portal, antes que el modelo.** `guarantee_form.rule` queda como está; la cotización parcial sigue usando `options._quotes_part`. Si el Portal da una respuesta clara, no hay pedido al modelo.
- **Qué se le pide al modelo.** `condicion-v1` (nueva), una vez por condición y por grupo de documentos de la oferta (los mismos grupos de `documents.plan_groups`): el texto de la cláusula del pliego que pone la condición, el bloque del Portal y los documentos; devuelve `razonamiento`, `citas` (alias de documento o del Portal y texto), `se_da` (`si`, `no`, `no_consta`) y `explicacion`.
- **Cómo se decide (código, no modelo).** `si` vale solo con una cita ubicada por el sistema (`citations.locate_quote` o dato del Portal); un `si` sin cita ubicada cuenta como `no_consta` con anomalía. La condición **no se da** si ningún grupo dice `si` y (a) algún grupo dice `no` con cita ubicada (dato de la oferta o del Portal), o (b) ninguno cita nada y toda la oferta se leyó (sin páginas sin leer, sin documentos sin lectura y sin grupos salteados: `criteria.complete`), con los documentos leídos nombrados. En cualquier otro caso (lectura incompleta, grupos que se contradicen) la condición queda «no se sabe».
- **Salvaguarda (doble llave).** El requisito sale «No aplica» solo si, además, su propia lectura (grupos, citas, condiciones del modelo) no muestra su tema: ninguna cita de la oferta ni del Portal, ningún grupo concluyó «cumple» ni «no cumple» (la misma guarda que ya usa `options._shows_use`). Con una conclusión del requisito, se evalúa normal. Un requisito condicional sin `depends_on` nunca sale «No aplica».
- **Si no se sabe.** El punto no sale «No aplica»: queda sin determinar y la pregunta a la Comisión nombra la condición («¿La oferta cumple la condición «…»?»). La cadena actual de preguntas lo resuelve con `combine.OPTION_QUESTION` generalizado a la condición.
- **Cita y registro.** El «No aplica» guarda como hoy `outcome = cumple` y `facts.aplica = false` (`not_applicable.py`), más `facts.regla = condicion_no_se_da`, `facts.condicion_verificada` (condición, respuesta, citas ubicadas o documentos leídos) y la cita del pliego (`CitationKind.PLIEGO`, ya se guarda). Cada pedido queda como `Step` con propósito `condicion`. Texto: «No aplica (condición que no se da)». La cuenta de la fila «No aplica (forma u opción no elegida)» pasa a sumar también esta regla (decisión de `not_applicable.COUNT_LABEL`; revisarla en todas las pantallas en T-397).
- **Qué reemplaza.** `options.rule` deja de decidir con `usa_opcion` y pasa a leer la respuesta del paso; `options.marked_rule` se retira (el paso lo cubre). El campo `usa_opcion` del esquema de la lectura sigue y se ignora.

### REQ-207 · Ausencia (ADR-0089)

- **Propuesta (una vez por requisito y por pedido).** `ausencia-v1`: recibe el texto del requisito y su encabezado, sin documentos; devuelve `por_defecto` (sí o no), `motivo` y `cita` (tramo del requisito). El sistema comprueba que `cita` sea literal en el requisito; si no, no hay propuesta. La respuesta se reutiliza para las demás ofertas del pedido y queda en el `facts.ausencia.propuesta` de cada punto con el paso de origen.
- **Candidatos.** Punto sin conclusión (sin «cumple» ni «no cumple» del modelo ni citas de la oferta), exigencia «condición», lectura completa, sin una contradicción en las condiciones, y que el veto `criteria._NOT_ABSENCE` no lo excluya.
- **Revisión (por oferta y candidato).** `ausencia-revision-v1`: texto del requisito, el motivo de la propuesta y el primer grupo de documentos por relevancia (`documents.relevance` y `_plan_for`); devuelve `contradice` (sí o no), `citas` y `explicacion`. El sistema ubica las citas.
- **Resultado.** Sin contradicción y revisión válida: «cumple» con la explicación de `criteria.absence_note` (los documentos leídos y que ninguno lo contradice), sin citas de la oferta, `facts.regla = cumple_por_ausencia`, `facts.criterios` con el criterio y `facts.ausencia` (propuesta, revisión, citas). Con una contradicción ubicada, con salida inválida o con el pedido sin respuesta (REQ-211): no sale «cumple»; queda el resultado anterior y la cita contradictoria.
- **Qué reemplaza.** `criteria.ABSENCE_FORMS`, `absence_form`, `by_absence` y `_sentences`. Se conservan el veto `_NOT_ABSENCE`, las guardas de `absence.rule`, el IVA y `criteria.record`. Los tests que fijan la lista cerrada se reescriben en T-395.
- **Registro.** `Step` con propósito `ausencia` y `rev_ausencia`.

### REQ-209 · Citas tolerantes (ADR-0090)

Niveles de `citations.locate_text`: 1 literal (como hoy), 2 sin ruido de escaneo (como hoy), 3 sin mayúsculas ni acentos, 4 diferencias chicas (semillas de 12 caracteres, razón de `difflib` de al menos 0,92). Los niveles 3 y 4 exigen 30 caracteres normalizados y un solo candidato; con varios, no se ubica y queda `cita_ambigua`. Lo guardado es siempre `reading.canonical_text[start:end]`: el modelo nunca aporta texto. Un test recorre todas las citas guardadas de una corrida y compara con el archivo (umbral 5). Valores iniciales en `settings.py`; ajustes: dos como máximo.

### REQ-210 · Cuentas (ADR-0091)

`calculations.py`, una regla de `rules.py` antes de `portal_facts.rule`. Tres tipos: (1) porcentaje de la garantía sobre el total, cuando la garantía no es un dato del Portal (la del Portal la sigue comparando `portal_facts._guarantee_comparison`); (2) tope en módulos del pagaré: monto del pagaré contra N módulos por el valor del módulo; (3) plazos en días: el plazo que fija el pliego contra el que ofrece la oferta. Cada cifra se toma con su fuente y su cita: del pliego (cita del requisito), del Portal (`Datum.citation()`) o de un texto ubicado de la oferta (`pair.datos`, leído con `portal_facts.amounts`, que descarta lo rotulado como prima, premio o impuesto). Con `Decimal` y la tolerancia de un centavo que ya existe. La explicación dice la cuenta con las cifras como están en el archivo («4.819.384,48 es el 5 % de 96.387.689,50»); `facts.cuenta` guarda tipo, cifras con fuente y cita, operación y resultado. Si falta una cifra o su cita, no se calcula, queda sin determinar y la explicación dice cuál falta. Unidades distintas (corridos y hábiles, o monedas) no se convierten. `[A CONFIRMAR]` en el caso real: de dónde sale el valor del módulo (texto del pliego o unidad de norma cargada, `grounds.norm_grounds`).

### REQ-211 · Pedido que no responde (ADR-0092)

Un envoltorio de `evaluate._generate` reintenta una vez ante `ServiceTimeoutError` y `ServiceUnavailableError` (`[A CONFIRMAR]` que el tiempo de espera vencido sube como el primero). Cada intento fallido queda como `Step` con la anomalía `pedido_sin_respuesta`. Si falla el segundo, `_read_pair` (y `_contrast_pair`) deja el par `no_determinado` con `Doubt.NO_SE_PUDO_EVALUAR`, explicación «No se pudo evaluar este requisito: el pedido al modelo no respondió a tiempo (dos intentos).» y pregunta a la Comisión; el resto de la oferta sigue y se guarda. Tres pares seguidos así cortan la oferta como hoy (el motor está caído). La corrida lista los puntos en `counts["no_se_pudo_evaluar"]` y en `anomalies` (P6).

### REQ-208 · Página ilegible acotada

**Parte (a), sin enmienda (T-396).** Lo que existe: `combine.combine` calcula un solo `warning` para toda la oferta; hay una duda que pasa a `lectura_incompleta` (`done()`), un «no consta» en todos los grupos que pasa a `lectura_incompleta` en lugar de «no se encontró el documento» (rama `not complete`), y las reglas se frenan con `criteria.complete`. La parte (a) deja esos frenos como están y suma:
- `reach.py`: dado un requisito (clase y texto) y los documentos con páginas sin leer, dice cuáles podían responderlo por su tipo. Tipos de documento: `Document.kind` de la oferta (`economica`, `tecnica`, `garantia`, `anexo_tecnico`, `otro` o vacío). Un requisito de garantía (`unreadable.GUARANTEE`) lo pueden responder `garantia` y `otro`; uno técnico, `tecnica`, `anexo_tecnico` y `otro`; uno económico, `economica` y `otro`; uno formal, todos menos `tecnica` y `garantia`. Un documento `otro` o sin tipo puede responder cualquiera (lo conservador). Es una propuesta del plan, a ajustar en T-396.
- El aviso por punto en `facts.lectura`: cuántas páginas no se pudieron leer, de qué archivos, y si alguna podía responder ese punto.
- El nombre del motivo: una duda solo pasa a `lectura_incompleta` si lo ilegible podía responder ese requisito.
- Una prueba de que un punto con conclusión citada se evalúa normal y lleva el aviso.

**Parte (b), con la enmienda (T-405, bloqueada).** Lo que cambia la constitución: dar por verificada una ausencia o por faltante un documento sin haber leído toda la oferta. Cae en (b) exactamente: la variable `complete` de `combine.combine` (rama `SIN_DOCUMENTO` y rama `INCOMPLETE`), `criteria.complete` y `Combined.unread_warning` donde frenan `absence.rule`, `condition.py` (el «no aplica» por ausencia de mención) y `criteria.unverified`. Con la enmienda, esas decisiones leen las páginas que podían responder (`reach.py`) y nombran las que no se pudieron leer. T-405 no se empieza hasta que el responsable apruebe el ADR-0086 y la constitución pase a 1.7.

### REQ-212 · Respuestas conocidas por cláusula y oferente

`known_answers.py` lee el archivo convertido: lista `respuestas` (`oferente`, `clausula`, `ancla`, `resultado`) y lista `oferentes` (`id`, `total_ofertado`).
- **Oferta.** Se identifica por el total del Portal (`PortalOfferData.total`) igual a `total_ofertado`; sin coincidencia o con varias, las respuestas de ese oferente quedan «no ubicadas» y se dice por qué.
- **Requisito.** Se identifica por la clave del tramo del pliego (`Segment.key` de la cita, igual o con `quotes in_group`) y el comienzo de la cita (`ancla`, sin acentos ni mayúsculas, espacios colapsados). Cero coincidencias o más de una: no se ubica y no se adivina.
- **Informe.** Cuántas respuestas se ubicaron y cuántas no, por motivo (oferente, cláusula, ancla), sin texto de las ofertas. La medición se hace sobre las ubicadas y el informe muestra siempre las no ubicadas.
- **Corrida.** Evalúa con `evaluation.run_evaluation` (ya existe), arma `observed_cells`, compara con `cell_accuracy` y calcula las cifras de los umbrales 1, 2, 3 y 5, el tiempo y, contra una corrida anterior (`--contra`), la lista de los «Cumple» y «No aplica» nuevos con su fundamento para la lectura del Coordinador (umbral 4). La carpeta de la corrida va fuera del repositorio (`--corridas`).
- **Opciones nuevas de `medir_evaluacion`:** `--respuestas ARCHIVO`, `--procedimiento NUMERO`, `--contra CARPETA`. Las demás siguen como están.

## Registro de auditoría (P6)

| Paso | Qué queda y dónde |
|---|---|
| Clase del requisito | `RunStep` (pasada `clasificacion`): pedido, instrucción y versión, modelo, parámetros, salida cruda y lo interpretado; `Requirement.proposed`; historial de la corrección con quién y cuándo (`RequirementChange`); `by_applicability` en `matrix_validation` |
| Condición | `Step` (`condicion`) por condición y grupo; `facts.condicion_verificada`; anomalías de citas no ubicadas |
| Ausencia | `Step` (`ausencia`, `rev_ausencia`); `facts.ausencia`; `facts.criterios` |
| Cuenta | `facts.cuenta` con cada cifra, su fuente y su cita |
| Falla de un pedido | `Step` con `pedido_sin_respuesta`; `counts.no_se_pudo_evaluar`; `Run.anomalies` |
| Página sin leer | `facts.lectura` por punto; `counts.unread_pages` ya existe |
| Todo | `Run.prompt_versions` con cada versión y su huella (`prompting.prompt_hashes`), `reglas-v18` y los parámetros nuevos en `Run.parameters` |

## Medición (P7, ADR-0024, ADR-0025)

**Umbrales (copiados de la spec, escritos antes de medir):**

| N.º | Umbral |
|---|---|
| 1 | Sin determinar: 25 % o menos de los puntos que no esperan el informe técnico ni una consulta externa |
| 2 | Ninguna propuesta firme contraria a la respuesta conocida (0 erradas) |
| 3 | Ningún «No aplica» en un punto cuya respuesta conocida es «cumple» o «no cumple», y ningún «Cumple» por ausencia en un punto cuya respuesta conocida no es «cumple» |
| 4 | Ningún «Cumple» cuyo fundamento no sostenga el requisito: el Coordinador lee el fundamento de todos los «Cumple» nuevos respecto de la línea de base |
| 5 | Toda cita que se muestra es un recorte literal del archivo: 0 citas con texto que no esté en el archivo |
| 6 | El conjunto dorado se corre antes y después: ninguna métrica acordada baja |
| 7 | Corte vertical con un caso chico e inventado (condicional que no se da, una que sí, ausencia que se cumple, uno contradicho, página ilegible, cita con diferencias de escaneo, una cuenta), cada uno con su resultado esperado escrito antes |
| 8 | Por cada requisito, tests que fallan antes y pasan después; suite completa en verde |

Umbrales del plan (no están en la spec): el tiempo de evaluar una oferta no sube más del 50 % respecto de la línea de base (requisito no funcional de la spec); ningún requisito con respuesta conocida queda clasificado «posterior a la adjudicación» ni «de la Administración» (0 de las respuestas ubicadas); el Coordinador lee también el fundamento de todos los «No aplica» nuevos (cuida el umbral 3).

**Línea de base (T-385).** Antes de integrar en la rama de integración cualquier cambio de código de la evaluación o de la matriz, el Coordinador corre `medir_evaluacion --respuestas` con el código de `main` más T-384 sobre el caso-00 cargado en el clon (dudas, punto 7). Guarda la carpeta, las cifras de los umbrales 1, 2, 3 y 5, el tiempo y cuántas respuestas no se ubicaron. Las ramas de las tareas pueden avanzar en paralelo, pero T-386 y las siguientes no se integran hasta que T-385 termine.

**Cuándo se mide.** Una vez por lote. El lote A (REQ-205, 206, 207, 208 a, 209, 210, 211, 212) se mide en T-400, después del corte vertical (T-399), nunca con otra medición en la GPU. Si algún umbral no se alcanza, los hallazgos van en una sola tarea de corrección (T-401) y se mide de nuevo (T-402): ronda 1. Una segunda y última ronda (T-403, T-404) solo si queda un umbral sin alcanzar. Lo que no llega pasa con su impacto a la lista de revisión (ADR-0024), salvo que se pierda un requisito o se viole un principio (ADR-0025). El lote B (REQ-208 b) tiene su propia medición (T-406) y sus dos rondas.

**Corte vertical (umbral 7).** T-398 arma el caso inventado `tests/assessment/data/caso-028/` con una oferta chica por situación (o una oferta con varias) y escribe el resultado esperado de cada una antes de correr nada. T-399 corre el sistema sobre ese caso con el modelo local y compara. Si falla en forma, no se mide el caso real.

**Qué corrida del conjunto dorado corresponde a cada cambio de instrucciones.**

| Cambio | Corrida | Cuándo |
|---|---|---|
| Instrucciones nuevas de la evaluación (`condicion-v1`, `ausencia-v1`, `ausencia-revision-v1`) | `medir_evaluacion --caso-chico` y `medir_evaluacion` del caso-00 (la medición del lote) | En T-399 y T-400; las vigentes no cambian |
| Instrucción nueva de la matriz (`matriz-clasificacion-v1`) | `medir_matriz` con la lista presente de los casos 00 y 06, antes (en T-385) y después (en T-400) | La lista presente no debe bajar (umbral 6) |
| Citas, cuentas, reintento, clases, esquema | La misma medición del lote; sin instrucciones nuevas | T-400 |
| `correr_evals` (normativa) | No se corre | No cambia recuperación ni instrucciones de consulta |

Una baja de una métrica acordada necesita la aprobación explícita del responsable (P7).

## Cobertura de requisitos

| Requisito | Cómo se resuelve | Tareas | Cómo se verifica |
|---|---|---|---|
| REQ-205 | «Flujo de IA · REQ-205»; ADR-0087 | T-387, T-394, T-397 | Tests con la oferta inventada (condición que no se da, que sí, que no se sabe, con lectura incompleta, con conclusión propia); umbral 3; corte vertical |
| REQ-206 | «Flujo de IA · REQ-206»; ADR-0088; «Modelo de datos» | T-386, T-387, T-388, T-389, T-393, T-397 | Tests de esquema, de la pasada, de la corrección, de `validate` y de que el Cuadro no cambia sus cuentas; umbral «del plan» de la clase |
| REQ-207 | «Flujo de IA · REQ-207»; ADR-0089 | T-387, T-395, T-397 | Tests (ausencia propuesta, contradicha, revisión que falla, veto); umbral 3 y 4; corte vertical |
| REQ-208 | «Flujo de IA · REQ-208»: (a) T-396, (b) T-405 bloqueada | T-396, T-397, T-405, T-406 | Tests del alcance por tipo y del aviso; (b) con la medición del lote B |
| REQ-209 | «Flujo de IA · REQ-209»; ADR-0090 | T-390 | Tests de cada nivel, del mínimo, de la ambigüedad y de que lo guardado es el recorte; umbral 5 |
| REQ-210 | «Flujo de IA · REQ-210»; ADR-0091 | T-391, T-397 | Tests de los tres tipos, de la cifra que falta y de la unidad distinta; corte vertical |
| REQ-211 | «Flujo de IA · REQ-211»; ADR-0092 | T-386, T-392, T-397 | Tests con un servicio que falla una y dos veces, tres seguidas, y que el resto se guarda; registro |
| REQ-212 | «Flujo de IA · REQ-212» | T-384, T-385 | Tests con un archivo inventado (ubica, no ubica, ambigua, total sin coincidencia); la línea de base |
| No funcional: registro (P6) | «Registro de auditoría» | T-387, T-388, T-394, T-395 | Test que comprueba el `Step` y los `facts` de cada paso |
| No funcional: local y tiempo | Sin servicios externos; condiciones agrupadas; propuesta de ausencia una vez por requisito | T-400 | Tiempo contra la línea de base |

## Verificación contra la constitución

| Principio | Cumple | Nota |
|---|---|---|
| P3 El sistema recomienda, la Comisión decide | sí, con una parte en espera | Cada «No aplica», «Cumple» por ausencia y cuenta lleva su fundamento (cláusula, dato citado o documentos leídos). Sin fundamento, «no determinado». La parte (b) de REQ-208 cambia el texto de P3 y no se hace sin ADR-0086 aprobado. Nada se decide solo: la Comisión confirma. |
| P4 Datos | sí | Todo local; ningún dato de una oferta sale. Ningún paso usa el modelo externo. Los tests y el caso del corte vertical son inventados; las respuestas conocidas quedan fuera del repositorio. |
| P5 Local y reproducible | sí | Sin dependencia nueva (`difflib` es la biblioteca estándar). Las migraciones corren con el comando de siempre. |
| P6 Auditoría | sí | «Registro de auditoría»: cada paso nuevo guarda instrucción, versión, modelo, parámetros, lo leído y lo respondido. |
| P7 Evals | sí | «Medición»: línea de base antes, umbrales escritos antes, una medición por lote, dos rondas como máximo. |
| P10 Simplicidad | sí, con dos cosas a mirar | Se reutilizan los lectores del Portal, `not_applicable.py` y la cadena de reglas. Se retira `options.marked_rule`. Un paso nuevo por condición distinta y una pasada de clasificación son lo mínimo que pide REQ-205 y REQ-206. |
| P11 Compuertas | sí | Plan y despliegue los aprueba el responsable; el ADR-0086 también. |

## Decisiones

ADR nuevos, todos en estado propuesto: ADR-0087 (condición y «No aplica»), ADR-0088 (clase del requisito), ADR-0089 (ausencia), ADR-0090 (citas tolerantes), ADR-0091 (cuentas), ADR-0092 (pedido que no responde). Dependen de otro ADR: ADR-0086 (propuesto antes de esta feature) para T-405. Enmiendas: el ADR-0089 enmienda la decisión 2 del ADR-0058; el ADR-0087 enmienda la regla de «no aplica» por opción del ADR-0070 (punto 5); el ADR-0092 y el ADR-0087 mantienen la invariante de las tres salidas (`combine.cell_problem`).

## Riesgos

| Riesgo | Impacto | Mitigación y cómo se detecta |
|---|---|---|
| Un «No aplica» que sí aplicaba | Una oferta sin evaluar en un requisito exigible; errada firme | Doble llave y condición literal; umbral 3 y lectura del Coordinador de todos los «No aplica» nuevos; test con condición que se da y con lectura incompleta |
| El modelo propone ausencia donde el pliego pide un documento | Un «Cumple» que no se sostiene | Veto `_NOT_ABSENCE`, exigencia «condición», revisión por oferta; umbral 3 y lectura de fundamentos (umbral 4); test con un requisito de documento dicho en negativo |
| La revisión no ve el texto que contradice (lee solo el primer grupo por relevancia) | Un «Cumple» por ausencia con algo en contra | La lectura inicial completa sigue como guarda; medición con una oferta inventada que contradice en una página lejana |
| La cita tolerante cae en el lugar equivocado | Una cita que no sostiene la conclusión | Largo mínimo, un solo candidato y razón alta; el contraste sigue; umbral 5 y lectura de las citas nuevas del nivel 4 |
| La clase propuesta manda un requisito exigible a «posterior» o «de la Administración» | El requisito no se evalúa y no se ve en el Cuadro | La clase la valida la Comisión; umbral del plan sobre las respuestas conocidas; el requisito se ve en la matriz con su clase; test de que un cambio de clase nueva versión lo reincorpora |
| Un reintento que repite una espera larga | Una oferta tarda mucho más | Una sola repetición, tres seguidas cortan la oferta; tiempo contra la línea de base (tope 50 %) |
| El paso de condición suma tiempo | Pasa del 50 % | Se pide por condición distinta y no por requisito; las del Portal no usan el modelo; el tiempo se mide en T-400 |
| La migración toca filas de matrices validadas | Los triggers rechazan o cambian algo | Columna con valor por omisión (sin UPDATE); test sobre una versión validada; plena verificación de T-386 |
| El nombre del punto «no se pudo evaluar» confunde en pantallas | La Comisión lo toma por una duda del modelo | Opinión propia (T-397); decisión del Coordinador sobre el nombre (dudas, punto 5) |
| La medición de 48 respuestas ve poco (sin «no cumple», 17 filas de la matriz) | Se declara bueno algo que no se midió | La spec ya lo dice (ADR-0084, consecuencias); el corte vertical cubre el «no cumple» y la contradicción; el censo informa sin ser verdad |
| Un cambio de esta feature rompe tests de la ausencia por lista | Tests viejos en rojo | T-395 los reescribe uno por uno y lo informa; no se borra ninguno sin test que lo reemplace |
