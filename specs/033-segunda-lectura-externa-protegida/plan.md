# Plan 033 · Segunda lectura externa de los «Cumple», con las protecciones de la relectura

Estado: aprobado por el responsable el 2026-12-10 («ok lo de la segunda lectura»: el plan, las 12 frases de pantalla del anexo y que el envío real lo autoriza él en pantalla) · Fecha: 2026-12-10

Spec: `specs/033-segunda-lectura-externa-protegida/spec.md` (REQ-240 a REQ-245, aprobada el 2026-12-10). Decisión de origen: ADR-0107. Carril completo (ADR-0081): toca seguridad de lo que sale a un servicio externo. Verificación plena en todo lo que toque la puerta, la autorización, el guardado o el esquema; liviana solo para estilos de la pantalla.

## Resumen del enfoque

La segunda lectura de los «Cumple» es el verificador externo que ya existe (`evaluon/assessment/verifier.py`, instrucción `verificador-v3`). No se cambia su instrucción ni su mensaje. Lo que se agrega es lo que hoy le falta: la autorización del evaluador, la exclusión por clase de documento, un camino desde la pantalla sobre una evaluación guardada y un guardado que no esconde decisiones de la Comisión.

1. **La puerta decide, no la pantalla.** La regla 5 de `guard.py` (autorización del evaluador, hoy solo para `relectura`) pasa a valer también para el grupo `verificador`. Desde ese cambio ningún pedido de esa etapa sale sin una autorización guardada, de esa etapa, de ese procedimiento y oferta, con ese punto y esos documentos, y con cada documento vigente, sin cambios y de clase `otro`. «Sin clasificar» no es `otro`.
2. **La autorización reutiliza la de la relectura**: la misma tabla `second_pass_authorization` con una columna nueva `stage`, el mismo hecho de auditoría `second_pass_auth` (con `detalle.etapa`), el mismo patrón de lista con huella y el mismo rol (evaluador).
3. **Una sola función de decisión previa** (`reading_gate`), llamada desde `verifier._prepare`, que es el único lugar donde se arman los pedidos de la etapa para los dos caminos. La puerta queda como respaldo.
4. **Se pide desde la pantalla**, en un mosaico nuevo «Segunda lectura de los «Cumple»» de la sección «Evaluación y dictamen». Un pedido de cola nuevo (`second_reading`) lo atiende `segunda_pasada_worker`, el único con clave y salida a internet. En modo directo, un envío por oferta, con el cobro «una vez por punto» que ya hace el libro.
5. **El guardado no pisa decisiones.** Una evaluación derivada nueva por oferta que contiene solo los puntos enviados. Los puntos con decisión de la Comisión no se envían. Los demás puntos de la oferta siguen con su resultado y sus decisiones.
6. **Dentro de una evaluación completa la etapa no envía nada** (no hay autorización para resultados que todavía no existen): corre la misma decisión previa, deja el motivo y los «Cumple» quedan como candidatos para pedirlos desde la pantalla. Se retira el arnés `medir_evaluacion --verificador-sobre`, que era otro camino.
7. **Prueba sobre el caso real**, sin caso inventado (ADR-0104, punto 7): diagnóstico de solo lectura antes de programar; ensayo de solo lectura antes de enviar; envío real hecho por un evaluador en la pantalla; una sola medición.

## Lo que se verificó en el código (y difiere o completa lo supuesto)

| Qué | Dónde | Hallazgo |
|---|---|---|
| Etapa del verificador | `assessment/verifier.py` | `enabled()` = `EXTERNAL_ENABLED` y `EXTERNAL_STAGES["verificador"] == "externo"`. `_prepare` arma cada pedido con `guard.build(stage="verificador", ...)` sin `authorization`. `verify_many` crea los lotes con `ledger.begin` en el modo que traiga (`EXTERNAL_MODE`, por omisión `lotes`). El mensaje (`_message`) lleva el requisito, la conclusión, cada cita como «`{found.document.title}`, página N: «oración»» más la oración anterior y la siguiente, y los datos del Portal citados. **El nombre que sale es `Document.title`, no el nombre del archivo.** |
| Dos callers de la etapa | `services/evaluate.py` `_verify` (~1884) y `verifier.verify_saved_many` (solo `assessment/evaluation.py` ~2618-2646, que usa `medir_evaluacion --verificador-sobre`) | Los dos entran por `verify_many` y `_prepare`. Son los «dos caminos» de REQ-245; el arnés es el segundo. |
| Puerta | `ai/external/guard.py` | `needs_authorization = group == AUTHORIZED_STAGE` (`relectura`). `check.authorization` ya exige: autorización del mismo procedimiento y oferta, punto en `puntos`, documento en `salen` con huella (`sha256_archivo`), vigente, clase vigente `otro` (`classify.classes_of`, mismo criterio que la lista) y «una vez por punto». Todo eso es reutilizable tal cual; falta que mire la **etapa** de la autorización. |
| Cobro «una vez por punto» | `ledger._claim` / `ledger.authorization_used` | Solo se aplica en modo directo (`_send_direct`). En `lotes` no hay reclamo por punto: un reintento podría pagar dos veces. Por eso la etapa debe ser solo directa (como `DIRECT_ONLY_STAGES = {relectura}`). |
| Clase de documento | `second_pass/classify.py` | `classes_of(docs)` es el único punto de entrada de la clase: última fila de la lectura vigente y de la instrucción vigente; `None` si no hay. `otro` exige que ninguna página con texto quede sin ver (`decide`, `sin_lectura` si `unseen`). Es decir: `otro` implica que se miraron todas las páginas. |
| Autorización | `second_pass/models.py`, `authorize.py` | Tabla de solo inserción, sin columna de etapa. `PEDIDO_EN_CURSO` se mira por `JobKind.SECOND_PASS`. `authorize.enabled()` mira solo `relectura`. |
| Lista y estimado | `second_pass/plan.py` | `Listing` con `entries`, huella con destino, estimado por `ledger.estimate_sizes`, tope por procedimiento (`ledger.case_cap`, 5 USD). Específica de la relectura (puntos de causa de lectura, todos los archivos de la oferta). |
| Escritura de la derivada | `verifier._save_derived` | **Copia todos los resultados de la evaluación de origen** (32 por oferta) y `Result.previous` apunta al de origen. `current_result` toma la corrida de mayor número, así que los 32 pasan a ser vigentes y **las decisiones de la Comisión, que cuelgan del `Result`, quedan en el resultado viejo y dejan de verse, en todos los puntos de la oferta, no solo en los enviados**. Además `review._decide` rechaza decidir un resultado reemplazado (`result_replaced`). |
| Corridas parciales | `assessment/services/technical.py` (~414-427) | Ya hay un precedente de `Run` con solo algunos resultados (el ok del informe técnico), con `current` como anterior. `current_result`, `current_results` y la grilla trabajan por par, así que una corrida parcial es válida. |
| Pasos de una derivada | `verifier._saved_cells` | Lee `run.steps` (grupos de lectura y marca `externo`). Una evaluación derivada **no copia los pasos**: una segunda derivada sobre ella perdería `group_documents` y `external_flagged`. Hay que resolver el origen con `Run.parameters["derivada_de"]`. |
| Cola y servicio | `tenders/models.py` `SECOND_PASS_JOB_KINDS`, `tenders/jobs.py` `HANDLERS`, `second_pass/management/commands/procesar_segunda_pasada.py` | `procesar_pedidos` excluye `SECOND_PASS_JOB_KINDS`; `procesar_segunda_pasada` los toma. `why_off()` mira solo `relectura`. |
| Compose | `docker-compose.yml` (ancla `*app`), `docker-compose.segunda-pasada.yml` | Los interruptores `EXTERNAL_*` (incluido `EXTERNAL_STAGE_VERIFICADOR`) los reciben `app`, `worker`, `portal_worker` y `segunda_pasada_worker` del mismo `.env`. Solo `segunda_pasada_worker` tiene clave y red `egress` (`tests/second_pass/test_network_overlay.py`). |
| Medición de la 032 | `assessment/consistency.py` `second_reading_of`, `_GATE_REASONS` | El umbral «Cumple que debía pasar y no pasó» se mide con `verifier.skip_reason`; solo `requisito_externo` y `documento_compliance` se informan aparte. Los motivos nuevos tienen que entrar ahí. |

## Diseño por requisito

### La decisión previa (REQ-240 y REQ-245)

`evaluon/second_pass/reading_gate.py` (nuevo, funciones puras sin efectos): dada una celda de la etapa devuelve el motivo por el que **no** se envía o `None`. El orden es fijo y se registra el primero que aplica:

1. Los motivos que ya da `verifier.skip_reason` (no concluye, regla que decide sola, criterio de la Comisión, sin cita, requisito externo, documento compliance).
2. `decidido_por_la_comision`: el resultado vigente tiene una decisión de estado (confirmar, corregir o rechazar; `review.current_decision`). Ver REQ-243.
3. `ya_tuvo_segunda_lectura`: el resultado trae `facts.verificador` (clave estructural, no texto). Evita pagar dos veces el mismo punto.
4. Por cada documento de la oferta **citado** por la celda (el texto de esos documentos es el que sale):
   - no vigente (`document_history.state` distinto de vigente) o sin clase vigente: `documento_sin_clasificar`;
   - clase `tributario`, `previsional`, `sanciones` o `identidad`: `documento_<clase>`;
   - clase `dudoso`: `documento_dudoso`;
   - solo `otro` deja pasar. La comparación es `guard.ALLOWED_CLASS`.
5. Sin autorización: `sin_autorizacion` (solo la mira `verify_many`, no el plan).

Los documentos del grupo de lectura que no se citan siguen como hoy: solo se les pide que no sean compliance. Su texto no sale. Ver decisión 7.

`verifier._prepare` llama a `reading_gate` antes de `guard.build`. Un punto con motivo no llega a la puerta (no genera pedido ni hecho `bloqueado` por cada punto); queda en `Verification.checked` con su motivo y en `counts.externo.no_enviadas`. La puerta repite todo desde la base y bloquea lo que se le escape. Un test recorre las seis clases (identidad, tributario, previsional, sanciones, dudoso, sin clasificar) y comprueba que la decisión previa y la puerta coinciden (no hay caso en que una deje pasar y la otra bloquee por clase, ni al revés).

**Cómo se prueba que no queda un tercer camino** (REQ-245), en tres capas:

1. **La puerta es el respaldo y no se puede esquivar.** Hoy solo `guard.py` llama a `ExternalPayload.from_guard` y el cliente rechaza lo que no salió de ahí. Un test parametrizado arma un pedido de la etapa `verificador` con cada falla (sin autorización, autorización de la etapa `relectura`, de otro procedimiento, de otra oferta, punto no autorizado, documento fuera de la lista del punto, documento cambiado, autorización ya usada y las seis clases) y comprueba que todos son `Blocked` sin texto en el registro. Otro comprueba que un nombre de etapa que contenga `verificador` pero no sea del grupo (`matriz_verificador`) es `etapa_no_permitida`, como ya pasa con `relectura`.
2. **Los callers están contados.** Un test recorre el árbol del código con `ast` y lista cada llamada a `verifier.verify`, `verify_many`, `verify_saved`, `verify_saved_many` y cada `guard.build` con etapa `verificador`. La lista permitida es: `evaluate._verify` (que no pasa autorización: no envía) y `second_pass/reading_run.py` (con autorización). Un caller nuevo hace fallar el test. Un segundo test comprueba que `medir_evaluacion` ya no acepta `--verificador-sobre`.
3. **Prueba de comportamiento con un texto centinela.** Con el doble `FakeExternal` (la suite bloquea llamadas reales), se planta en un documento de cada clase reservada una frase centinela que la celda cita. Se corre cada caller (evaluación completa con la etapa activa, y el servicio con una autorización) y se comprueba que ningún pedido registrado ni enviado al doble contiene el centinela, que el punto queda no enviado con su motivo y que no hay ningún hecho `external_request` con ese texto.

**Evaluación completa.** `evaluate._verify` llama a `verify_many` sin autorización. La decisión previa corre entera (queda el motivo de clase de cada «Cumple» que cita un documento reservado) y todo lo demás queda `sin_autorizacion`. No se arma ningún pedido, no se crea ningún lote, no sale nada. En el piloto, además, el `worker` no tiene clave ni salida. El costo: dentro de una evaluación completa esta etapa ya no sirve para confirmar nada; los «Cumple» nuevos quedan como candidatos para pedirlos desde la pantalla. Es lo que dice el ADR-0107, punto 3 («desde la pantalla y por un evaluador»). Ver decisión 1.

### Autorización y puerta (REQ-241)

**Qué se reutiliza y qué no.** Misma tabla, mismo hecho, mismo patrón. Se agrega:

- `Authorization.stage` (`relectura` por omisión, `verificador`), con restricción de valores. La puerta compara `row.stage` con el grupo del pedido: una autorización de la relectura no sirve para el verificador y al revés. Motivo nuevo `autorizacion_de_otra_etapa`.
- La forma de la lista guardada es la de la 030 (`ofertas`, por oferta `salen`, `no_salen`, `quitados`, `puntos`) con tres diferencias: `salen` son solo los documentos **citados** por los puntos enviables, cada uno con `titulo` (el nombre tal como sale), `archivo`, `sha256_archivo` y `clase`; cada punto trae `documentos` (los ids que cita); y se agrega `puntos_no_enviados` con `{requisito, resultado, motivo, documentos}`. `quitados` queda siempre vacío (el evaluador no quita archivos en esta etapa; nadie lo pide, P10). En la raíz del JSON, `"etapa": "verificador"`.
- **La puerta, para esta etapa, además exige que cada documento del pedido sea uno de los `documentos` del punto del pedido**, no solo que esté en `salen`: un documento autorizado para otro punto no sale con este.
- `AUTHORIZED_STAGES = {relectura, verificador}` en la puerta; `ledger.DIRECT_ONLY_STAGES` suma `verificador` (modo `lotes` es `modo_no_permitido`).

**Qué muestra la pantalla antes de autorizar** (lista cerrada; todo sale de `reading_plan`, nada de texto libre):

1. Cuántos puntos se enviarían y cuáles: requisito, oferta y la conclusión propuesta («Cumple»).
2. De qué documentos sale cada cita: el nombre como sale (`titulo`), el nombre de archivo y su **clase** («Otro»), por oferta.
3. Los puntos que no se envían y por qué, uno por uno, para lo que decide la puerta de seguridad o la Comisión (documento de clase reservada, sin clasificar o dudoso, hoja de compliance, ya decidido por la Comisión, ya tuvo segunda lectura). Los «Cumple» que por diseño no pasan por una cita (los decide una regla del código con documentos nombrados) se cuentan en una línea («37 se deciden por regla y no tienen cita para releer»), no uno por uno (mostrar solo lo que una persona puede revisar).
4. El costo estimado, lo ya gastado y el tope del procedimiento.
5. El destino (servicio, servidor y modelo).
6. **El aviso:** el texto citado, las oraciones de contexto y el nombre de cada documento salen tal cual; no se reemplazan nombres, números de documento ni datos de contacto (no existe seudonimización, ADR-0065). Un solo botón, «Autorizar el envío».

**Qué se guarda al autorizar:** quién, cuándo, modelo, servicio, modo `directo`, parámetros, estimado, tope, gasto previo, huella de la lista (con destino) y la copia de la lista, con `puntos_no_enviados`; y el hecho `second_pass_auth` (resultado `ok`, `detalle.etapa = verificador`, cuentas y ids, sin texto de documentos). Quedan registrados los puntos para los que se autorizó (REQ-241, «para qué puntos»).

**Cómo se garantiza en la puerta que sin autorización no sale nada.**

- `guard.build` bloquea todo pedido del grupo `verificador` sin autorización válida. Es el único lugar que arma pedidos y el cliente rechaza lo que no pasó por ahí.
- Un pedido bloqueado queda registrado sin texto, con todos los motivos.
- La autorización se vuelve a leer de la base en la puerta; el número que llega es solo un número. Una lista mal formada falla cerrada.
- `ledger._claim` bloquea la fila de la autorización y comprueba «una vez por punto» antes de la llamada. Por eso la etapa pasa a ser solo directa.
- La pantalla y `authorize` rechazan por rol y por lista cambiada, pero no son la garantía: lo es la puerta.

### Dónde corre y cómo se pide (REQ-242)

- **Pantalla (`app`)**: `views_reading.py` y `urls_reading.py`, rutas POST `second_pass/<id>/lectura/preparar|ver|autorizar|reintentar`. Con CSRF de Django por omisión, como las de la 030, y con la función apagada responden 404.
- **Servicios (`reading_authorize.py`)**, con el rol comprobado por `require_commission_role` (evaluador): `prepare` (clasificar lo que falte; si ya está todo clasificado no encola nada y la lista aparece enseguida), `authorize` y `retry`.
- **Cola**: `JobKind.SECOND_READING` (`second_reading`), pedido nuevo atendido solo por `segunda_pasada_worker` (entra en `SECOND_PASS_JOB_KINDS`, así `procesar_pedidos` lo ignora). No se reusa `second_pass` para que las pantallas de la relectura y las de esta etapa no mezclen estados.
- **Proceso**: `reading_run.run_second_reading(job)` corre en el contenedor con salida. No lanza una evaluación, no usa el modelo local ni la placa. `procesar_segunda_pasada.why_off()` pasa a mirar las dos etapas (apagado si ninguna está en `externo`); cada manejador comprueba la suya.
- **Si `segunda_pasada_worker` no está levantado**: el pedido queda «en espera». No sale nada y no cambia ningún resultado (el pedido solo existe porque hay una autorización guardada). La pantalla dice «El envío está en espera» y, pasados 5 minutos, «El servicio de envío no respondió. No salió nada y la evaluación local quedó como estaba.» (una oración nueva, a aprobar). Al levantar el servicio, toma el pedido solo.
- **Clasificación**: lo que falta clasificar se hace con el pedido de cola existente `classify_documents` (en el `worker`, motor local). Su alcance pasa a ser la unión de los documentos de las ofertas con puntos de relectura y los **documentos citados** por los «Cumple» candidatos (`classify.py`). Si todos los documentos citados ya tienen clase vigente, no se usa la placa. Si falta alguno, se usa la placa local para eso solo; la pantalla lo dice. Ver punto 1 de «Puntos de la spec».

### El guardado y las decisiones de la Comisión (REQ-243)

**El problema, con el código a la vista.** `_save_derived` copia todos los resultados de la oferta. Las decisiones (`assessment_decision.result_id`) quedan en el resultado viejo, en los 32 puntos de la oferta, enviados o no.

**Opciones reales:**

| Opción | Qué se gana | Qué se pierde |
|---|---|---|
| **A. La derivada tiene solo los puntos enviados y los puntos con decisión no se envían (recomendada).** | No hay nada que trasladar ni que leer distinto. Las decisiones de los puntos no enviados siguen en su resultado vigente (que no cambia). Cabe en el código actual (precedente en `technical.py`). No agrega esquema. | Un «Cumple» con decisión de la Comisión no recibe segunda lectura. Se justifica: la Comisión ya decidió; si más tarde se quiere releer, hay que quitar la decisión por el camino de siempre. Aparece como no enviado con su motivo. |
| B. Trasladar la decisión al resultado nuevo con registro. | La decisión «sigue» en el resultado nuevo. | Una decisión «confirmar Cumple» copiada a un resultado que pasó a «no determinado» diría lo contrario de lo que quiso la persona (P3). Requiere una acción nueva en `Decision` (restricciones y migración) y firmar por la persona un acto que no hizo. |
| C. Leer las decisiones por par oferta-requisito. | No hay que trasladar. | El mismo problema de sentido que B y toca unos once puntos de lectura de decisiones (`review`, `s4_propuesta`, `s4_preguntas`, `export`, `remedy`, `questions`, `matrix`, `cuenta`, `consistency`...) y `review._decide`. |

**Se recomienda A.** Lo que se hace:

- **Candidatos:** el resultado vigente de cada par es `cumple`, sin decisión de estado, sin `facts.verificador`, y pasa `skip_reason` y la decisión previa.
- **La evaluación derivada de cada oferta contiene solo los puntos enviados.** Cada resultado nuevo copia hechos, explicación y citas del anterior y apunta a él (`previous`), con `facts.verificador` (la respuesta cerrada `si`, `no` o `parcial`, el razonamiento, lo que falta). El que se confirma sigue «Cumple». El que no se confirma pasa a «no determinado, sin corroborar» («Probablemente cumple, a verificar», ADR-0103) con la pregunta que arma el código (`combine.compose_question`) y lo que falta (REQ-236). Los demás puntos de la oferta no tienen resultado nuevo: siguen vigentes los de siempre, con sus decisiones.
- **Se vuelve a comprobar al guardar**, dentro de la transacción y con la oferta bloqueada (`select_for_update`): que el resultado vigente del par sea todavía aquel sobre el que se pidió (`base_result`) y que no tenga decisión. Si cambió mientras tanto (una evaluación nueva o una decisión posterior a la autorización), ese punto no se aplica: queda registrado `cambio_mientras_tanto`, con su respuesta en el libro, y no se pisa nada.
- **Pasos del origen:** `_saved_cells` resuelve el origen por `Run.parameters["derivada_de"]` para leer los pasos, de modo que `group_documents` y `external_flagged` no se pierdan en una segunda derivada. Test con una derivada de una derivada.
- **Cuentas y control de números:** todas las pantallas cuentan con las mismas funciones (`por_hacer`, `cuenta`), así que un «Cumple» que pasa a «Probablemente cumple» sale de «Cumple» y entra en «por decidir» en todos lados a la vez. `controlar_numeros` se corre antes y después (umbral: 0 diferencias). Se abren, antes y después, el Cuadro de cumplimiento, «Por hacer», la ficha de un punto cambiado y uno no cambiado, el resumen de la sección y la exportación. Un test comprueba que, tras una corrida parcial, las decisiones de los puntos no enviados siguen visibles y que ningún resumen suma `Run.counts` de la última corrida como si fuera el total.

### Transaccionalidad, reintento y topes (REQ-244)

**Dos fases separadas.**

1. **Envío.** Por oferta, en orden de número, un `ledger.send(..., mode="directo")` con `run_kind="segunda_lectura"` y `run_id = autorizacion-<id>` (así el freno de la etapa, `EXTERNAL_STAGE_ESTIMATE_VERIFICADOR_USD` por `EXTERNAL_STAGE_STOP_FACTOR`, 0,60 USD, cuenta la autorización entera y no cada oferta). Cada pedido deja su hecho `external_request` apenas se responde; cada punto se reclama antes de la llamada (`_claim`).
2. **Guardado.** Una única transacción (`transaction.atomic`) para todas las ofertas del procedimiento: bloquea la autorización y las ofertas en orden de id, comprueba que la autorización no tenga ya su evaluación derivada (`Run.parameters["autorizacion"]`), y crea las derivadas, los resultados, las citas, las preguntas y los hechos. Si algo falla, se deshace todo: no queda una oferta guardada y otra no.

**Si se corta el proceso o falla el guardado:** las respuestas pagadas ya están en el libro. «Reintentar» (`retry`, solo evaluador; deja un hecho `second_pass_auth` con `detalle.accion = reintento`) encola otro pedido sobre **la misma autorización**: cada punto cuyo pedido ya terminó `ok` se lee del registro (`autorizacion_usada` no es un error) y no se vuelve a mandar ni a pagar; un punto con solo el hecho `en_vuelo` pudo haber salido, se cuenta como usado y no se reenvía solo (igual que en la relectura).

**Qué pasa con un punto que no tuvo respuesta válida** (error del servicio, vencido, respuesta fuera de esquema, bloqueo, tope): queda **sin cambios**, con el aviso `verificador_sin_respuesta` en el resumen. El lote se guarda con los demás. Es la lectura **A** de la decisión 2; la lectura **B** (que no se guarde nada hasta que respondan todos) exige cambiar la regla «una vez por punto» de la puerta para que un `error` no cuente como usado, y vale para la relectura también. Ver decisión 2.

**Reintento de lo que quedó sin respuesta (lectura A):** una autorización nueva. La lista nueva no incluye los puntos que ya tienen `facts.verificador`, así que lo ya respondido no se vuelve a pagar.

**Topes.**

- Al autorizar: estimado más lo ya gastado no puede pasar `EXTERNAL_CASE_CAP_USD` (5 USD), el precio del modelo tiene que existir, y hay al menos un punto. Si pasa el tope no hay botón y `authorize` rechaza con `tope_superado`.
- Al enviar: `ledger._hold_back` mira el tope del procedimiento, el del mes (10 USD) y el freno de la etapa antes de cada envío de oferta. Un envío detenido deja sus puntos sin respuesta con motivo `tope`.
- El estimado de la pantalla arma el tamaño real del mensaje de cada punto (`verifier._message` sin pasar por la puerta, que no deja registro) con `ledger.estimate_sizes` en modo directo, un `Size` por punto y el sistema (la instrucción) con caché. Es conservador: umbral de la medición, costo real menor o igual al estimado.

## Modelo de datos y migraciones

Un solo agente, una sola tarea de esquema y configuración compartida (pieza B).

| Dónde | Cambio | Para qué |
|---|---|---|
| `second_pass_authorization.stage` | `CharField(max_length=12)`, `relectura` por omisión, `CheckConstraint` con `relectura` y `verificador`. Migración `second_pass/0002`. | La puerta distingue de qué etapa es la autorización |
| `tenders.JobKind.SECOND_READING` | Valor nuevo `second_reading`, `tenders_job_kind_valid` actualizada, `SECOND_PASS_JOB_KINDS` lo incluye. Migración de `tenders`. | El pedido de cola del servicio con salida |
| `tenders/jobs.py` `HANDLERS` | `second_reading` apunta a `second_pass.handlers.run_second_reading` | Atender el pedido |

- Sin tablas nuevas. Sin tipos de hecho de auditoría nuevos (se reutilizan `second_pass_auth`, `second_pass_class`, `second_pass_prop`, `eval_build`, `external_request`). Sin cambios en `assessment` (la derivada usa los campos existentes, `facts` y `parameters`).
- `[A CONFIRMAR]` al empezar la pieza B: que agregar una columna con valor por omisión a `second_pass_authorization` no dispara los triggers de solo inserción con filas ya cargadas (ALTER TABLE ... ADD COLUMN ... DEFAULT no ejecuta UPDATE; se prueba con autorizaciones existentes, como en `tests/second_pass/test_migraciones.py`).
- Configuración: ningún ajuste nuevo. `EXTERNAL_STAGE_VERIFICADOR`, el modelo (`claude-sonnet-5-5`), el esfuerzo, el estimado de etapa (0,30), el tope (5 USD) y el del mes ya existen y están en el compose.
- `ASSESSMENT_RULES_VERSION` no cambia: ninguna regla de evaluación cambia.

## Flujo de IA

**No cambia ninguna instrucción al modelo ni el mensaje de un punto.** Sigue `verificador-v3` (huella en `tests/fixtures/instrucciones.sha256`), el mismo esquema de salida cerrado (`razonamiento`, `sostiene`, `falta`), esfuerzo `low`, pensamiento `between_tools`, 1.500 tokens. Lo que cambia es **qué puntos salen y cómo**: solo con autorización, solo directo, solo con documentos de clase `otro`. Por eso no se corren las evals del conjunto dorado de instrucciones (P7): no hay cambio de recuperación, instrucción ni modelo. Lo que sí se comprueba es que el mensaje de cada punto enviable es **idéntico** al que ya se había calculado (huellas del ensayo, ver más abajo).

- **Qué se recupera:** nada se busca. Se manda lo que ya cita cada «Cumple» guardado.
- **Cómo se ordena:** por oferta (número) y por requisito (número).
- **Qué se le pide al modelo:** si el texto citado sostiene la conclusión, y si no, qué falta.
- **Cómo se cita:** la cita es la que ya guarda el resultado (`Citation`), recorte literal del archivo (ADR-0090). Lo que sale es la oración citada y sus oraciones vecinas de la misma página.
- **Qué se le manda y qué no:** el punto del pliego, la conclusión propuesta, el texto citado de la oferta con su contexto y el título del documento, los datos del Portal citados. No salen normas ni el razonamiento local ni respuestas de la Comisión.
- **Abstención (P3):** una respuesta ausente, inválida o cortada deja el punto como estaba. `no` o `parcial` lo pasa a «no determinado» (nunca lo cambia a otra afirmación).

## Seguridad

**Superficie nueva.**

| Qué | Cómo se protege |
|---|---|
| Cuatro rutas POST de la pantalla | Solo POST, CSRF de Django, rol evaluador comprobado por el servicio (`require_commission_role`: rol de lectura, operador, sin rol o anónimo reciben 403 o el ingreso y queda el hecho `rejected`). Con la función apagada, 404. Se prueban como las de la 030 (`test_views_authorize.py`): anónimo, sin rol, lectura, operador, evaluador. |
| Un pedido de cola nuevo | Solo lo crea `authorize`/`retry` con el rol comprobado. Solo lo atiende el servicio con salida. |
| La puerta | Regla 5 para el grupo `verificador`. Todas las fallas son bloqueo sin texto. |
| Un usuario sin rol | No ve el mosaico con botones ni puede preparar, autorizar ni reintentar; si manda el POST, 403 y hecho `rejected`. |

**Hechos de auditoría por paso**

| Paso | Hecho |
|---|---|
| Clasificar (si falta) | `second_pass_class` por oferta (ya existe) |
| Intento de un rol sin permiso | `rejected` (ya existe) |
| Rechazo por lista cambiada, tope, sin precio, sin puntos, función apagada | `second_pass_auth` con resultado `rejected` y el motivo |
| Autorizar | `second_pass_auth` con resultado `ok`, `detalle.etapa = verificador`: puntos, documentos, huella, estimado, tope, puntos no enviados y su motivo |
| Cada pedido | `external_request` del libro, con el número de autorización; el bloqueado, sin texto |
| Guardar | `eval_build` por oferta (derivada, origen, `externo`, preguntas) y `second_pass_prop` por oferta con `detalle.etapa = verificador`: cuentas (respondidos, confirmados, no confirmados, sin respuesta, cambiados mientras tanto) y costo |
| Reintentar | `second_pass_auth` con `detalle.accion = reintento` |

**Contenedores.** Quién tiene clave y quién tiene salida **no cambia**: solo `segunda_pasada_worker` recibe `ANTHROPIC_API_KEY` (desde un archivo fuera del repositorio) y la red `egress`; `app`, `worker` y `portal_worker` no. `tests/second_pass/test_network_overlay.py` sigue vigente y se agrega la comprobación de que el pedido `second_reading` no lo toma `worker`. El `worker` recibe `EXTERNAL_ENABLED=true` y la etapa `externo` por el `.env` compartido, pero no tiene clave, no tiene salida y, con la regla 5, no tiene autorización: nada puede salir de él. No se le da clave ni salida a ningún contenedor que lea ofertas.

**Restaurar la salida externa en el despliegue** (la pantalla «Segunda lectura» de la 030 rechaza hoy por función apagada). Pasos del implementador, con el responsable aprobando el despliegue (P11); nadie lee la clave:

1. Comprobar que Docker está en marcha y la notebook enchufada (placa sin límite, para la clasificación).
2. Integrar en `main` desde un worktree aparte (la raíz monta `./evaluon`); `docker compose up -d` corre `migrate`.
3. En el `.env` del piloto (fuera del repositorio): `EXTERNAL_ENABLED=true`, `EXTERNAL_STAGE_RELECTURA=externo` y `EXTERNAL_STAGE_VERIFICADOR=externo`. Los topes no se tocan (5 USD por procedimiento, 10 por mes).
4. Levantar `segunda_pasada_worker` con `docker-compose.yml` más `docker-compose.segunda-pasada.yml` y `SEGUNDA_PASADA_ENV_FILE` apuntando a un archivo fuera del repositorio con la clave, por el `dc.sh` y el procedimiento de `docs/runbook-segunda-pasada.md` y `docs/runbook-032-consistencia.md`. Recrear `app` y `worker` para que lean los interruptores.
5. **La clave tiene que estar vigente.** La del 2026-10-16 vencía hacia el 2026-11-16 y la 030 registra que venció en noviembre. El responsable confirma que hay una vigente en el archivo; el implementador no la abre ni la muestra.
6. Humo sin enviar: abrir como evaluador las dos pantallas, pedir «Ver qué saldría», comprobar 0 hechos `external_request`.

Los archivos compose no cambian (el servicio y las variables ya existen); solo el comentario de `docker-compose.segunda-pasada.yml` y `docs/runbook-segunda-pasada.md` pasan a nombrar las dos etapas.

## Registro de auditoría (P6)

Con el registro se reconstruye por qué el sistema dijo lo que dijo y qué salió.

| Qué | Dónde queda |
|---|---|
| Quién autorizó, cuándo, para qué puntos y documentos | `second_pass_authorization` (copia de la lista, huella) y el hecho `second_pass_auth` |
| Qué salió exactamente | `external_request` por punto: texto enviado, huella, respuesta completa, tokens, costo, parámetros, instrucción con su huella, lo que comprobó la puerta, número de autorización |
| Por qué un punto no se envió | `puntos_no_enviados` de la lista autorizada (motivo) y `counts.externo.no_enviadas` de la evaluación derivada |
| Qué respondió el verificador y qué cambió | `facts.verificador` del resultado nuevo (`antes`, `despues`, `respuesta`, `razonamiento`, `falta`, `hecho`, `instruccion`), `Run.parameters.externo`, `derivada_de` y `autorizacion` |
| Clase de cada documento citado y con qué instrucción y modelo | `second_pass_document_class` (ya existe), y la clase usada queda en `salen[].clase` de la lista |
| Gasto | `gasto_externo --procedimiento N --por-etapa` (ya existe) |

## Prueba sobre el caso real y medición

**Quién hace qué, y cuándo.** Los agentes no entran a la aplicación con usuario y clave. Lo que un agente puede hacer son los pasos de solo lectura y el despliegue. **El envío real lo autoriza un evaluador en la pantalla del piloto (8000), después del despliegue aprobado.** Quién lo hace (el responsable u otro evaluador que él designe) y la ventana se acuerdan antes (decisión 8). Un agente no autoriza, no presiona el botón ni usa credenciales de otra persona.

1. **Diagnóstico de solo lectura (ADR-0095), antes de programar (pieza A).** Un guion fuera del repositorio, sobre las salidas guardadas del procedimiento del piloto, cuenta por causa: cuántos «Cumple» vigentes hay y cuántos son candidatos; cuántos se descartan por cada motivo de `skip_reason`; documentos citados por candidato y cuántos ya tienen clase vigente (y de qué clase); cuántas decisiones de la Comisión hay sobre resultados vigentes (si hay alguna, la opción A las deja fuera de la lectura y el conteo lo dice); cuántos ya tienen `facts.verificador`; cuántas corridas parciales o derivadas hay. Se espera confirmar los 8 candidatos y los 2 retenidos por compliance. El encargo de cualquier ajuste cita este conteo.
2. **Ensayo de solo lectura antes de enviar (pieza I).** Un guion fuera del repositorio arma, con las mismas funciones del plan y sin pasar por la puerta (no deja registro ni pedido), lo que saldría de los 8 puntos: documentos, clase, texto exacto del mensaje, estimado. Calcula la huella del mensaje de cada punto y la **compara con las huellas ya calculadas en la preparación del 2026-12-10**; deben coincidir los 8 (confirma que el mensaje no cambió). Busca en lo que saldría, con un escáner independiente, cualquier documento fuera de `otro`. Si falta clasificar algún documento citado, se puede clasificar con un guion local (no sale nada del equipo) para que la lista aparezca completa cuando el evaluador abra la pantalla.
3. **Envío real, por un evaluador, desde la pantalla.** Ve la lista, el aviso, el costo y autoriza. Un solo envío.
4. **Una sola medición** con el criterio de la spec, con el umbral escrito antes:

| N.º | Umbral | Cómo se mide |
|---|---|---|
| 1 | Textos de documentos de clase reservada enviados: 0 | Escáner independiente de la puerta: lee los hechos `external_request` de la etapa no bloqueados, toma los documentos que llevan sus piezas y cuenta los que no eran `otro` (o no tenían clase) al enviarse |
| 2 | Envíos sin autorización registrada: 0 | Mismo escáner: cada pedido no bloqueado tiene `autorizacion` que existe, es de la etapa `verificador` y del procedimiento, y el punto estaba en su lista |
| 3 | «Cumple» que debían pasar y no pasaron, con la etapa activa: 0 | `assessment/consistency.second_readings`, con los motivos nuevos tratados como se explica abajo |
| 4 | Gasto real del procedimiento por la etapa: 0,60 USD o menos | `gasto_externo --por-etapa`; además, costo real menor o igual al estimado mostrado |
| 5 | Control de números después de correr: 0 diferencias | `controlar_numeros` |

   Umbrales propios, escritos antes: el guardado deja una evaluación derivada por oferta con solo los puntos enviados y 0 resultados nuevos de puntos no enviados; los puntos con decisión de la Comisión quedan con la misma decisión visible; entre la autorización y el guardado, menos de 10 minutos con 8 puntos (supuesto sin medición: si no llega se informa y pasa a la lista de revisión).

   **Cómo se trata el umbral 3.** «Debían pasar» no incluye lo que la puerta o la Comisión impiden por diseño: `documento_<clase>`, `documento_sin_clasificar`, `documento_dudoso`, `decidido_por_la_comision` y `ya_tuvo_segunda_lectura` se informan aparte, como ya se hace con `requisito_externo` y `documento_compliance`, y no cuentan como incumplimiento. La pieza D los agrega a `_GATE_REASONS`.

5. **Rondas y registro** (ADR-0024, ADR-0025, ADR-0095): una medición; hasta dos rondas de ajuste, con guion de solo lectura y conteo por causa antes de cada ajuste; lo que no llega pasa con su impacto a la lista de revisión. El informe registra el commit medido y el final, y si la diferencia agrega un camino por el que algo salga, la medición se repite. El texto del caso real no va a tests, commits ni informes.

## Orden, dependencias y paralelismo

Lo primero que permite probar de punta a punta es el diagnóstico (A), que no necesita código. Las piezas son la base de `tasks.md`.

| Pieza | Qué | Archivos que toca (solo ella) | Depende de | Verificación |
|---|---|---|---|---|
| A | Diagnóstico de solo lectura sobre el caso real | Ninguno del repositorio; informe fuera de él | — | Informe con conteos por causa |
| B | Esquema y configuración compartida: columna `stage`, pedido de cola `second_reading` y su manejador registrado | `evaluon/second_pass/models.py`, `evaluon/second_pass/migrations/0002_*.py`, `evaluon/tenders/models.py`, `evaluon/tenders/migrations/NNNN_*.py`, `evaluon/tenders/jobs.py`, `tests/second_pass/test_migraciones.py`, `tests/second_pass/test_models.py`, test de tipos de pedido de `tests/tenders/` | — | Plena |
| C | La puerta y la decisión previa: regla 5 para `verificador`, solo directo, `reading_gate` | `evaluon/ai/external/guard.py`, `evaluon/ai/external/ledger.py` (solo `DIRECT_ONLY_STAGES` y su constante), `evaluon/second_pass/reading_gate.py` (nuevo), `tests/ai/test_external_guard.py`, `tests/second_pass/test_guard_authorization.py`, `tests/second_pass/test_guard_verificador.py` (nuevo), `tests/second_pass/test_reading_gate.py` (nuevo) | B | Plena |
| D | El verificador: decisión previa en `_prepare`, autorización y modo directo, derivada parcial en una transacción, `_saved_cells` por origen, evaluación completa sin envío, retiro del arnés, motivos nuevos en la medición | `evaluon/assessment/verifier.py`, `evaluon/assessment/services/evaluate.py` (solo `_verify`), `evaluon/assessment/consistency.py`, `evaluon/assessment/evaluation.py` (solo la pasada sobre una evaluación guardada), `evaluon/assessment/management/commands/medir_evaluacion.py`, `tests/assessment/test_verifier.py`, `tests/assessment/test_req239_barrera.py`, `tests/assessment/test_consistency.py`, tests del arnés | C | Plena |
| E1 | Lista, estimado y autorización de esta etapa | `evaluon/second_pass/reading_plan.py` (nuevo), `evaluon/second_pass/reading_authorize.py` (nuevo), `tests/second_pass/test_reading_plan.py`, `tests/second_pass/test_reading_authorize.py` (nuevos) | B, C (usa `verifier._saved_cells` y `skip_reason` con la firma de hoy) | Plena |
| E2 | El pedido de cola: envío, lectura del registro, guardado, reintento; alcance de la clasificación | `evaluon/second_pass/reading_run.py` (nuevo), `evaluon/second_pass/handlers.py`, `evaluon/second_pass/classify.py` (alcance), `evaluon/second_pass/management/commands/procesar_segunda_pasada.py`, `evaluon/second_pass/run.py` (solo comprobar que la autorización sea de la relectura), `tests/second_pass/test_reading_run.py` (nuevo), `tests/second_pass/test_command.py`, `tests/second_pass/test_classify.py` | D, E1 | Plena |
| F | Pantalla: mosaico, lista, aviso, estados, rutas | `evaluon/second_pass/views_reading.py`, `evaluon/second_pass/urls_reading.py`, `evaluon/second_pass/urls.py`, `evaluon/templates/second_pass/_detalle_lectura.html` (nuevo), el registro de mosaicos de la sección (un solo archivo), `tests/second_pass/test_views_reading.py` (nuevo) | E1 y E2 (estados); frases aprobadas | Plena en autorizar, aviso y rutas; liviana en estilos |
| G | Pruebas transversales REQ-245 y de que no queda un tercer camino | `tests/second_pass/test_req245_un_solo_camino.py` (nuevo) | D, E2 | Plena |
| H | Despliegue: comentarios del compose complementario y runbook | `docker-compose.segunda-pasada.yml` (solo comentarios), `docs/runbook-segunda-pasada.md` | E2 | Liviana |
| I | Ensayo de solo lectura sobre el caso real | Guion e informe fuera del repositorio; registro corto en `specs/033-.../verificacion/` | E1, E2 (y las huellas de la preparación) | Plena |
| J | Despliegue al piloto y envío real por un evaluador; una sola medición | Ninguno de código; informe fuera del repositorio y registro en `verificacion/` | F, G, H, I y aprobación del despliegue | Plena |
| K | Cierre: suite completa, control de números, tablero | Los del Coordinador | J | — |

**Se puede hacer a la vez** (no se pisan archivos ni dependen entre sí): A con cualquier otra; después de B, solo C. Después de C: D y E1 a la vez (D toca `assessment/`, E1 toca archivos nuevos de `second_pass/`; el contrato entre ambos es la firma actual de `verifier._saved_cells` y `skip_reason`, que D conserva). Después de D y E1: E2. Después de E1 y E2: F; G cuando D y E2 terminaron; H a la par de F.

**No se puede a la vez:**

- B es la única pieza que toca esquema y migraciones, y la única que toca `second_pass/models.py`, `tenders/models.py` y `tenders/jobs.py`.
- C es la única que toca `guard.py` y `ledger.py`; ninguna otra pieza hace migraciones ni cambia la puerta.
- D es la única que toca `verifier.py`, `consistency.py` y `evaluate.py`.
- E2 es la única que toca `classify.py`, `handlers.py` y el comando del servicio.
- F es la única que toca el registro de mosaicos y las plantillas.
- I y J usan datos reales y la GPU local (si hay que clasificar): de a una cosa, nunca con otra medición.

## Nivel de verificación por pieza

| Pieza | Nivel | Por qué |
|---|---|---|
| A, B, C, D, E1, E2, G, I, J | Plena | Seguridad, datos, esquema, guardado y puerta. Test que falla antes y pasa después, por requisito. |
| F | Plena en `authorize`, aviso y rutas; liviana en estilos | El aviso y el botón son requisitos de seguridad (REQ-241); lo visual no. |
| H | Liviana | Comentarios y runbook. |
| Suite completa | Una vez al cierre del lote, sobre la rama combinada con `main` (ADR-0012); una vez más sobre `main` antes de la auditoría y el despliegue | Los desarrolladores corren solo los tests de su área. |

**Costo de tests conocido.** `tests/assessment/test_verifier.py` (unas 190 referencias) usa `guard.build` sin autorización. Pasa a necesitar un doble de autorización por fixture. Es trabajo de la pieza D y no se borra ningún test sin otro que lo reemplace.

## Cobertura de requisitos

| Requisito | Cómo se resuelve | Piezas | Cómo se verifica |
|---|---|---|---|
| REQ-240 | `reading_gate` (clase, sin clasificar, dudoso, compliance, motivo registrado) antes de la puerta, y regla 5 de la puerta (clase `otro`, documento en la lista del punto) como respaldo | C, D, E1 | Seis clases con texto centinela: 0 envíos con ese texto; el punto figura no enviado con su motivo en la pantalla y en `puntos_no_enviados`; umbral 1 |
| REQ-241 | Lista y aviso (`reading_plan`, pantalla F), autorización con huella (`reading_authorize`), hecho `second_pass_auth`, regla 5 por etapa | B, C, E1, F | Pantalla completa sin autorizar: 0 `external_request`; rol sin permiso: 403 y `rejected`; lista cambiada rechazada; pedido por otro camino sin autorización: `Blocked`; umbral 2 |
| REQ-242 | Pedido de cola `second_reading` atendido por `segunda_pasada_worker`, sobre la evaluación guardada | B, E1, E2, F | Autorizar crea el pedido y no una evaluación nueva; el pedido no lo toma `worker`; servicio caído: queda en espera y no cambia nada |
| REQ-243 | Derivada parcial con solo los puntos enviados; puntos con decisión no enviados; revalidación al guardar; pasos por origen | D, E2 | Punto con decisión: sin envío, decisión visible; punto no confirmado: «Probablemente cumple» con su frase; decisión tomada entre la autorización y el guardado: no se pisa; `controlar_numeros` |
| REQ-244 | Dos fases (envío directo por oferta, guardado en una transacción), lectura del registro en el reintento, topes al autorizar y al enviar, freno por autorización | D, E1, E2 | Costo estimado mayor que el tope: nada sale; falla del guardado: 0 corridas, 0 resultados y 0 preguntas, y el reintento hace 0 pedidos nuevos; respuesta caída: punto sin cambios y reintento por autorización nueva que no incluye lo respondido; umbral 4 |
| REQ-245 | La evaluación completa corre la misma decisión previa y no envía (sin autorización); arnés retirado; callers contados | D, G | Evaluación completa con la etapa activa y un «Cumple» que cita un documento reservado: 0 envíos; test de callers; test de la puerta |
| No funcional: una medición, dos rondas | «Prueba sobre el caso real y medición» | J | Informe con commit medido y final |
| No funcional: prueba sobre el caso real, tests con datos inventados | A, I y J sobre el caso real; los tests plantan datos inventados y un texto centinela | A, I, J, todas | Revisión del diff: ningún texto del caso real en el repositorio |

## Verificación contra la constitución

| Principio | Cumple | Nota |
|---|---|---|
| P1 Spec fuente de verdad | sí, con puntos a decidir | Cuatro puntos de la spec no se pueden cumplir al pie de la letra sin una lectura (ver «Puntos de la spec») |
| P2 Trazabilidad | sí | Cada pieza lleva sus `REQ-NNN`, y cada commit y test también |
| P3 El sistema recomienda, la Comisión decide | sí | El verificador solo resta: nunca sube un «no determinado» a «Cumple». Lo que no se confirma queda como «Probablemente cumple, a verificar» y decide la Comisión. Sus decisiones no se pisan |
| P4 Datos | sí | Solo público (ADR-0065). La hoja de compliance y los documentos de identidad, tributarios, previsionales y de sanciones nunca salen: se excluyen por clase en la decisión previa y en la puerta. Sin autorización en pantalla no sale nada. El caso real no va al repositorio. Se avisa en pantalla que no hay seudonimización. El camino local de pliegos y ofertas no cambia: con la etapa en `local` todo sigue igual |
| P5 Local y reproducible | sí | Sin dependencias ni servicios nuevos. Una migración por app con el comando de siempre. Apagar la etapa es una variable de entorno |
| P6 Auditoría | sí | «Registro de auditoría». Se puede reconstruir quién autorizó, qué salió, qué respondió el modelo y por qué cambió cada resultado |
| P7 Evals | sí | No cambia recuperación, instrucción ni modelo; el mensaje es idéntico (huellas). Medición con umbral previo |
| P8 Normativa versionada | n/a | No toca normativa |
| P9 Hojas de compliance | sí | La hoja y lo sugerido como compliance siguen sin salir (reglas 1 y 2 de la puerta) |
| P10 Simplicidad | sí | Se reutilizan la puerta, el libro, la autorización, la lista con huella, la cola, el verificador y su mensaje. Sin tablas nuevas. No se agregan quitar archivos, lotes ni seudonimización. Se retira el arnés, que era otro camino |
| P11 Compuertas | sí | Plan, despliegue y cada envío (un evaluador, en pantalla) |

## Decisiones

**ADR-0108, escrito y aceptado** (`docs/adr/0108-segunda-lectura-de-los-cumple-etapa-con-autorizacion.md`): «La segunda lectura de los «Cumple» es una etapa con autorización: la puerta la exige, corre solo directa y solo desde la pantalla». Decide: (a) la regla 5 de la puerta vale para los grupos `relectura` y `verificador`, y la autorización guarda su etapa; (b) la etapa es solo directa; (c) dentro de una evaluación completa no envía; (d) la evaluación derivada de esta etapa contiene solo los puntos enviados y los puntos con decisión de la Comisión no se envían; (e) se retira el arnés `--verificador-sobre`. Alternativas con lo que se gana y se pierde en cada una: la lectura de decisiones por par y el traslado de decisiones (opciones B y C de REQ-243); enviar en lotes (mitad de precio, sin cobro por punto, sin reintento seguro); autorización previa para la evaluación completa (más capacidad, pero se autoriza algo que aún no existe). Difícil de revertir porque agrega una columna a una tabla de solo inserción y cambia el contrato de la puerta.

## Riesgos

| Riesgo | Impacto | Mitigación y cómo se detecta |
|---|---|---|
| Un documento citado que no se clasificó o se clasificó mal como `otro` | Sale texto de una clase reservada (P4) | `otro` exige dos lecturas y que se hayan visto todas las páginas (ADR-0101); «sin clasificar» y `dudoso` no salen; la puerta repite la comprobación; el evaluador ve la clase de cada documento antes de autorizar; umbral 1 con escáner independiente |
| Los datos con forma de CUIT, DNI, teléfono o correo y el nombre del oferente en el título salen tal cual | Datos personales o identificatorios en una API externa | Son públicos (ADR-0065) y el responsable lo aceptó al aprobar la spec. Se avisa en pantalla antes de autorizar y se registra qué salió. El ensayo muestra el texto exacto y la autorización queda como acto de una persona |
| Cambiar la puerta rompe los tests de la etapa | Tests en rojo | La pieza D los reescribe con un doble de autorización; no se borra ninguno sin reemplazo; el costo está declarado |
| Una derivada parcial rompe una pantalla que supone la última corrida completa | Cifras que no cierran | Test de pantallas antes y después; `controlar_numeros`; se abren Cuadro, Por hacer, ficha, resumen y exportación. Precedente: `technical.py` |
| Una decisión de la Comisión o una evaluación nueva entre la autorización y el guardado | Se esconde la decisión | Revalidación dentro de la transacción: el punto no se aplica y queda `cambio_mientras_tanto` |
| El proceso con salida no está levantado, o la clave venció | El envío queda en espera o falla | Estado visible en pantalla; el despliegue comprueba el servicio y el responsable confirma la clave (nadie la lee); el pedido en espera no cambia nada |
| Un reintento paga dos veces | Gasto doble | Solo directo con `_claim` por punto; el reintento lee del registro; test con corte a mitad de envío y 0 pedidos nuevos |
| El `worker` recibe `EXTERNAL_ENABLED=true` por el `.env` compartido | Un camino que parezca activo dentro de una evaluación | No tiene clave ni salida y la regla 5 lo bloquea; la evaluación completa deja el motivo `sin_autorizacion`; test del caller |
| Un caller futuro de la etapa sin autorización | Un tercer camino | La puerta lo bloquea igual; el test de callers falla |
| La GPU a batería o sin enchufar al clasificar lo que falte | Fallos por tiempo | Se comprueba antes; si ya están clasificados no se usa |
| El estimador subestima el costo real | El tope se pasa | Estimado conservador (tamaño real del mensaje, directo, sin descuento de lotes); freno por autorización a 0,60 USD; umbral «real menor o igual al estimado» |
| Quitar `--verificador-sobre` deja una medición sin herramienta | Una medición futura sin camino | La medición del umbral 3 usa `medir_consistencia`; el arnés era otro camino de envío sin autorización. Se confirma que ningún runbook lo cite como paso obligatorio |

## Puntos de la spec que el código o la constitución no dejan cumplir al pie de la letra

1. **REQ-242, «sin usar la placa», frente a REQ-240, «sin clasificar es reservado».** Para clasificar un documento citado que no tenga clase hace falta el modelo local (la placa). La segunda lectura en sí no la usa, pero el paso previo sí si falta clasificar. El plan lo dice en pantalla y, si todo está clasificado, no usa la placa. La spec debería leerse así.
2. **REQ-245 y la autorización.** Una autorización es de los puntos que el evaluador vio; en una evaluación completa esos resultados todavía no existen. No se puede cumplir «con REQ-241» dentro de una evaluación completa de otro modo que no enviando. El plan lo resuelve así (decisión 1).
3. **REQ-244, «o se guarda todo el lote o no se guarda nada».** Es ambiguo sobre un punto que no responde. El plan lo lee como que el guardado es todo o nada a nivel de transacción, y un punto sin respuesta queda sin cambios y se reintenta con una autorización nueva (decisión 2).
4. **Criterio «Cumple que debían pasar y no pasaron: 0».** Con la etapa activa hay «Cumple» que no deben pasar por diseño (clase reservada, sin clasificar, decidido por la Comisión). El plan los informa aparte; la spec debería decirlo.
5. **Escenario 3, «ver qué puntos confirmó».** Ningún requisito pide mostrarlo por punto. El plan lo muestra en el resumen de la pantalla (confirmó N; no confirmó M, con su frase) y en la ficha de los que pasan a «Probablemente cumple». El punto confirmado conserva `facts.verificador` pero no se agrega un rótulo nuevo en cada pantalla.
6. **Escenario 2, «el punto quede identificado como no enviado».** El plan lo identifica en la pantalla de la lectura y en el registro (la derivada no tiene resultado para un punto no enviado, así que no hay dónde ponerle una marca en la ficha del punto).
7. **«Nombre de los documentos».** El nombre que sale es el título del documento (`Document.title`), no el del archivo. La pantalla muestra los dos.

## Decisiones abiertas

> **Cómo quedaron (Coordinador, 2026-12-10).** Las decisiones 1 a 6 van por la opción recomendada, que es en todas la más conservadora, y quedan en el ADR-0108 (escrito). La 7 (quién autoriza el envío real) y la 8 (frases de pantalla) son del responsable y se le presentan con el plan.

Cada una con la opción que asume el plan.

1. **Dentro de una evaluación completa, ¿la etapa envía?** (a) No envía: corre la decisión previa, deja el motivo y los «Cumple» quedan para pedirlos desde la pantalla (**recomendada**: es lo que dice el ADR-0107, punto 3; no hay autorización posible para algo que no existe). (b) Envía si hay una autorización vigente de un evaluador para el procedimiento: más capacidad, pero una autorización vieja podría autorizar una evaluación posterior; exige vencimiento y lista por resultado.
2. **Un punto que no responde (REQ-244).** (a) El guardado es todo o nada a nivel de transacción; el punto sin respuesta queda sin cambios y se pide de nuevo con una autorización nueva que no incluye lo ya respondido (**recomendada**: no toca la regla «una vez por punto» de la puerta). (b) Si falla algún punto no se guarda nada y el reintento, con la misma autorización, repite solo los que fallaron: es lo más literal de la spec, pero exige que un `error` sin costo no cuente como «usado» en `ledger.authorization_used` para esta etapa (cambio de seguridad, verificación plena, y su visto bueno); un `vencido` o `en_vuelo` seguiría contando como usado y trabaría el guardado. El test de REQ-244 cambia según la elegida.
3. **Puntos con decisión de la Comisión (REQ-243).** (a) No se envían y se informan (**recomendada**); (b) trasladar la decisión; (c) leer decisiones por par. Costos arriba.
4. **Alcance de la clasificación.** (a) La unión de lo de la relectura y los documentos citados por los candidatos (**recomendada**: un solo pedido de cola, sin tipo nuevo); (b) un pedido propio solo para los citados (menos placa, más superficie).
5. **Retirar `medir_evaluacion --verificador-sobre`.** (a) Se retira (**recomendada**: era un camino de envío sin autorización y P10); (b) se conserva exigiéndole una autorización guardada.
6. **Clase del grupo de lectura.** (a) Solo se comprueba la clase de los documentos **citados**, porque son los que salen (**recomendada**, como pide la spec: «cite»); (b) también la de los que el modelo local leyó para el grupo pero no se citan: exige clasificar más documentos y excluye puntos cuyo texto enviado no tiene nada de esos documentos.
7. **Quién autoriza el envío real y cuándo.** El responsable u otro evaluador que él designe, después del despliegue aprobado y con el servicio y la clave en orden. El Coordinador le pasa antes el ensayo (puntos, documentos, clase, costo estimado).
8. **Frases de pantalla.** Se aprueban antes de programar la interfaz (ver anexo), con la maqueta aprobada (ADR-0081, memoria del responsable: primero la frase y el prototipo).
9. **ADR-0108**, con el contenido de «Decisiones». Lo redacta el Coordinador o el planificador cuando el responsable apruebe el plan.

## Anexo · frases propuestas para la pantalla (a aprobar antes de programar)

Un mosaico nuevo, «Segunda lectura de los «Cumple»», con el mismo nivel y estilo que «Segunda lectura». Todas son oraciones propuestas, no definitivas.

1. Cuenta: «Hay 8 puntos «Cumple» que una segunda lectura externa puede confirmar. Un modelo externo lee la cita de cada uno. Solo sale lo que usted autorice acá.» Sin puntos: «No hay puntos «Cumple» para una segunda lectura.»
2. Operador o lectura: «La segunda lectura la autoriza un evaluador de la Comisión.»
3. Clasificando: «Estamos revisando de qué trata cada archivo citado. Puede seguir trabajando.»
4. Por oferta: «Oferta 2: saldrían 3 puntos con 2 archivos. No salen 2 puntos.» Una tabla: punto del pliego, el nombre del archivo como sale, el nombre de archivo y su clase («Otro»).
5. Los que no salen, uno por uno: «No sale. Cita un documento que parece de identidad.» / «…tributario / previsional / de sanciones.» / «No sale. No pudimos decir con seguridad de qué trata el documento que cita.» / «No sale. Todavía no se revisó de qué trata el documento que cita.» / «No sale. Cita la hoja de compliance: nunca sale.» / «No sale. La Comisión ya decidió este punto.» / «No sale. Ya tuvo segunda lectura.» Y la línea de los demás: «37 «Cumple» más se deciden por una regla y no tienen una cita para releer.»
6. Aviso: «Sale tal cual: la oración citada de la oferta y la anterior y la siguiente, el nombre de cada archivo como figura en el sistema y los datos del Portal citados. No se reemplazan nombres, números de documento ni datos de contacto: si esa oración los trae, salen.»
7. Destino y costo: «Van a Anthropic (api.anthropic.com), con el modelo Claude Sonnet 5.5. Costo estimado: hasta US$ 0,14. Ya se gastó US$ 0,00 de los US$ 5,00 de este procedimiento.»
8. Botón: «Autorizar el envío.» Si pasa el tope: «Este envío pasaría el tope de US$ 5,00 de este procedimiento. No puede salir.» Si la lista cambió: «La lista cambió mientras la miraba. Revísela de nuevo.»
9. Enviando: «Leyendo el punto 3 de 8. La evaluación local no cambia hasta que termine.»
10. Terminado: «La segunda lectura terminó. Confirmó 6 puntos. No confirmó 2: pasaron a «Probablemente cumple, a verificar», con lo que dijo que falta. Costo: US$ 0,13.» Con puntos sin respuesta: «A 1 punto no se pudo responder: sigue como estaba. Puede pedirlo de nuevo.»
11. Servicio sin responder: «El servicio de envío no respondió. No salió nada y la evaluación local quedó como estaba.»
12. Falló el guardado: «Las respuestas llegaron pero no se pudieron guardar. No cambió ningún resultado. Puede reintentar: no se paga de nuevo.»
