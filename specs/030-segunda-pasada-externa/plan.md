# Plan 030 · Segunda pasada con un modelo externo, autorizada por el evaluador

Estado: aprobado · Fecha: 2026-12-08 · Aprobó: responsable del proyecto («Apruebo el plan», con sus cuatro dudas resueltas ese día)

Spec: `specs/030-segunda-pasada-externa/spec.md` (aprobada el 2026-12-08)

> Carril completo (ADR-0081): toca seguridad y datos. La verificación es plena en todas las tareas, salvo donde `tasks.md` dice otra cosa. Decisiones técnicas de este plan: ADR-0099, ADR-0100, ADR-0101 y ADR-0102, todos en estado «propuesto».

## Resumen del enfoque

La segunda pasada es una etapa externa nueva, `relectura`, que se apoya en lo que ya existe: la puerta de filtrado (`evaluon/ai/external/guard.py`), el libro de gastos y el registro (`ledger.py`), el cliente (`client.py`) y la cola de pedidos. Lo nuevo es una app `evaluon/second_pass/` con cuatro piezas: la clasificación local de los documentos de la oferta, la lista y la autorización del evaluador, el pedido externo con su respuesta, y la propuesta que llega al punto.

El orden de las cosas, de punta a punta:

1. El evaluador abre «Segunda lectura» del procedimiento y ve cuántos puntos se pueden consultar (los de causa de lectura, con la cuenta del Cuadro de cumplimiento).
2. Pide «ver qué saldría». El `worker` (IA local) clasifica cada archivo de las ofertas implicadas en una lista cerrada, con una segunda lectura de control. Ante la duda, el archivo no sale.
3. La pantalla muestra, por oferta, los archivos que saldrían (el evaluador puede quitar), los que no salen con su motivo, los puntos, el servicio, el modelo y el costo estimado. Un solo botón: «Autorizar el envío».
4. Al autorizar se guarda una copia de lo que el evaluador vio (la autorización) y se encola un pedido. Un servicio propio, el único con clave y salida a internet, lo atiende de a una oferta: por cada punto arma un pedido que pasa por la puerta, que ahora también exige la autorización.
5. La respuesta se guarda como una propuesta aparte, marcada «externo». Las citas que no son texto literal de un archivo enviado se descartan. El resultado vigente del punto no cambia. La Comisión acepta o rechaza desde el punto.

Por qué así: la regla que más importa, que nada salga sin autorización, queda en el único lugar que ya se audita y se prueba (la puerta), no en la pantalla (ADR-0100). La clave y la salida quedan en un servicio chico y separado de los que leen documentos y atienden la web (ADR-0099). La clasificación es una decisión con campos cerrados y una segunda lectura como barrera, sin listas de palabras sobre texto libre (ADR-0101, ADR-0095). El camino local no cambia en nada: la función es aditiva y se apaga por configuración (P4, P5).

## Componentes

**Existentes que se reutilizan (no se duplican)**

| Pieza | Para qué |
|---|---|
| `evaluon/ai/external/guard.py` | Único lugar que arma un pedido externo. Se le suma la regla 5 (autorización) para el grupo `relectura`. |
| `evaluon/ai/external/payload.py` | El pedido sellado. Lleva además el número de la autorización. |
| `evaluon/ai/external/ledger.py` | Registro `external_request`, tope por procedimiento (2 USD) y por mes, costo real con la tabla de precios. Se le suma un estimador por etapa y una función de estimación pura (sin armar el pedido). |
| `evaluon/ai/external/client.py` | Llamada al proveedor en modo directo. No cambia. |
| `evaluon/assessment/verifier.py` | Modelo de cómo una etapa externa arma piezas con `guard.*` y manda con el libro. Se copia el patrón, no el código. |
| `evaluon/assessment/documents.py` (`read_document`), `sizing.py`, `offers/services/document_history.py` | Texto de cada documento vigente de la oferta, por páginas, con las copias omitidas. |
| `evaluon/assessment/grounds.py` (`requirement_text`) | El texto del requisito con sus citas del pliego. |
| `evaluon/assessment/citations.py` (`locate_quote`, `PageFinder`) | Ubicar una cita en el texto del documento y sacar su página (niveles del ADR-0090). |
| `evaluon/assessment/services/review.py` (`decide`) | Aceptar una propuesta es una corrección de la Comisión por este camino. |
| `evaluon/journey/por_hacer.py` | Única definición de qué es un punto «No encontrado en la oferta», «Evidencia insuficiente» o «No se pudo evaluar». |
| `evaluon/tenders/jobs.py` | Cola de pedidos con progreso y «interrumpido». Dos tipos nuevos. |
| `evaluon/accounts/permissions.py` (`require_commission_role`) | Solo el evaluador autoriza, prepara y decide. |

**Nuevos** (todo en `evaluon/second_pass/`, salvo lo que se indica)

| Módulo | Qué hace |
|---|---|
| `models.py` y `migrations/` | Cuatro tablas de solo inserción (ver «Modelo de datos»). |
| `eligibility.py` | Qué puntos se pueden consultar (REQ-215). Toma el resultado de cada punto de `por_hacer`; no cuenta por su lado. |
| `classify.py` | Clasificación local de documentos (ADR-0101) y su manejador de cola `classify_documents`. |
| `plan.py` | Arma lo que ve el evaluador: por oferta, archivos que salen y que no salen con su motivo, puntos, estimado y huella de la lista. Es la misma función que usa la autorización para volver a calcular. |
| `authorize.py` | Servicio de autorizar: comprueba el rol de evaluador, vuelve a armar la lista, la compara con la huella que vio el evaluador, guarda la autorización y encola el pedido. |
| `subclauses.py` | El texto de la subcláusula a la que remite un requisito (REQ-219). |
| `request.py` | Arma el pedido de un punto con las piezas de la puerta. |
| `answer.py` | Interpreta la respuesta con esquema cerrado, ubica las citas y descarta las que no son literales (REQ-218). |
| `run.py` | Manejador de cola `second_pass`: una oferta por vez, `ledger.send`, guarda las propuestas. |
| `decide.py` | Aceptar o rechazar una propuesta (REQ-218). |
| `views_authorize.py`, `views_proposal.py`, `urls.py` | Pantallas (ver «Pantallas»). |
| `management/commands/procesar_segunda_pasada.py` | El comando que corre el servicio con salida a internet. |
| `management/commands/medir_relectura.py` | Medición de solo lectura con un escáner independiente de la puerta. |

**Fuera de `second_pass/`:** `docker-compose.segunda-pasada.yml` (servicio nuevo); `evaluon/offers/prompts/clase-documento-v1.md` y `clase-documento-control-v1.md`; `evaluon/assessment/prompts/relectura-v1.md`; plantillas en `evaluon/templates/second_pass/` y un bloque en `evaluon/templates/journey/_par.html`; `specs/030-segunda-pasada-externa/revision-instrucciones.md`.

**Cómo se hablan.** La pantalla (`app`) nunca llama al proveedor: lee y escribe la base y encola pedidos. El `worker` clasifica con la IA local. El servicio `segunda_pasada_worker` lee la base, arma los pedidos con la puerta, los manda con el libro y guarda las propuestas. Entre procesos solo hay la base y la cola.

## Modelo de datos

Una app nueva, `second_pass`, con una migración inicial. Todas las tablas son de solo inserción (disparador con `assessment_reject_change`, como las de `assessment`). Los valores de dominio van en español sin tildes.

**`second_pass_document_class`** (clasificación local, ADR-0101)

| Campo | Contenido |
|---|---|
| `document` / `reading` | El documento de la oferta y la lectura sobre la que se clasificó. |
| `kind` | `tributario`, `previsional`, `sanciones`, `identidad`, `otro` o `dudoso`. |
| `reason` | Por qué: `otro_confirmado`, `clase_excluida`, `control_dudoso`, `sin_respuesta`, `sin_lectura`. |
| `windows` | Por ventana de páginas: la clase de la primera lectura, las cuatro respuestas de la segunda y la salida cruda de cada una. |
| `instruction_version`, `instruction_sha256`, `model` | Qué instrucción y qué modelo (P6). |
| `created_at` | Cuándo. La clase vigente de un documento es la última de su lectura vigente y de la versión de instrucción vigente. |

**`second_pass_authorization`** (qué autorizó el evaluador, ADR-0100)

| Campo | Contenido |
|---|---|
| `procedure`, `user`, `at` | Procedimiento, quién autorizó y cuándo. |
| `provider`, `host`, `model`, `mode`, `parameters` | A qué servicio, con qué modelo y con qué parámetros (esfuerzo, pensamiento, `max_tokens`). |
| `estimate_usd`, `case_cap_usd`, `spent_before_usd` | Lo que se mostró: estimado, tope y lo ya gastado. |
| `list_sha256` | Huella de la lista que vio el evaluador. |
| `plan` | Copia de la lista: por oferta, los archivos que salen (número, título, nombre, huella del archivo, clase), los que no salen con su motivo, los que quitó el evaluador y los puntos (requisito y resultado vigente). |
| `event` | El hecho de auditoría `second_pass_auth`. |

**`second_pass_proposal`** (lo que propone el modelo externo)

| Campo | Contenido |
|---|---|
| `authorization`, `offer`, `requirement`, `base_result` | De qué autorización, qué punto y cuál era el resultado vigente al pedirlo. Único por (autorización, oferta, requisito). |
| `status` | `propuesta`, `sin_respuesta`, `bloqueada` o `tope`. |
| `outcome_model` / `outcome` | Lo que dijo el modelo y lo que se muestra: `cumple`, `no_cumple`, `no_aplica` o `no_determinado`. Difieren solo si «cumple» o «no cumple» se quedó sin ninguna cita literal (se muestra «no determinado»). |
| `rationale`, `missing` | El fundamento y lo que falta, como los escribió el modelo. |
| `citations`, `discarded` | Las citas ubicadas (documento, archivo, página, texto del archivo, nivel de ubicación) y las descartadas con el motivo. |
| `request_event`, `cost_usd`, `model` | El hecho `external_request` del pedido, su costo real y el modelo que respondió. |
| `created_at` | Cuándo. La propuesta vigente de un punto es la última. |

**`second_pass_decision`** (la Comisión sobre la propuesta)

| Campo | Contenido |
|---|---|
| `proposal`, `action` | La propuesta y `aceptar` o `rechazar`. |
| `user`, `at`, `note` | Quién, cuándo y por qué. |
| `decision` | La `assessment.Decision` que se creó al aceptar (una corrección), o vacío. |
| `event` | El hecho `second_pass_decide`. |

**Cambios en otras apps** (los hace una sola tarea, junto con el esquema):

- `audit`: cuatro tipos de hecho nuevos (`second_pass_auth`, `second_pass_class`, `second_pass_prop`, `second_pass_decide`) y su migración (`0010`).
- `tenders`: dos tipos de pedido (`classify_documents`, `second_pass`) y su migración. `second_pass` lo atiende solo el servicio nuevo: `procesar_pedidos` lo excluye, como excluye los del Portal.
- `settings.py`, `docker-compose.yml`, `docker-compose.externo.yml` y `.env.example`: la etapa `relectura` (ver «Configuración»).

**Qué no cambia:** `assessment.Result`, `Decision`, `Citation`. La propuesta externa nunca crea un `Result`.

## Configuración

Una etapa más del grupo externo, `relectura` (una sola palabra: `stage_group` corta el nombre de la etapa en el primer guion bajo):

| Ajuste | Valor |
|---|---|
| `EXTERNAL_STAGE_NAMES` | suma `relectura` |
| `EXTERNAL_STAGE_RELECTURA` | `local` por omisión; `externo` la enciende (junto con `EXTERNAL_ENABLED`) |
| `EXTERNAL_MODEL_RELECTURA` | `claude-opus-5-5` (decisión del responsable) |
| `EXTERNAL_EFFORT_RELECTURA` / `EXTERNAL_THINKING_RELECTURA` | `medium` / `adaptive` (lo probado el 2026-12-08) |
| `EXTERNAL_STAGE_ESTIMATE_RELECTURA_USD` | `1.00` (freno de la etapa en 2,00 USD, igual al tope del procedimiento; ADR-0102) |
| `EXTERNAL_OUTPUT_TOKENS_ESTIMATE` | por etapa; `relectura` parte de 3.000 y se calibra (ADR-0102) |
| `EXTERNAL_PROMPT_VERSIONS["relectura"]` | `relectura-v1` |
| `OFFERS_PROMPT_VERSIONS["clase_documento"]`, `["clase_documento_control"]` | `clase-documento-v1`, `clase-documento-control-v1` |

El tope de 2 USD por procedimiento y el de 10 USD por mes son `EXTERNAL_CASE_CAP_USD` y `EXTERNAL_MONTH_CAP_USD`, que ya existen y ya valen para todo pedido externo del procedimiento. `max_tokens` es 6.000 (lo probado).

## Flujo de IA

La feature usa dos modelos: el local, para clasificar documentos, y el externo, para releer los puntos.

### Clasificación local de documentos (ADR-0101)

- **Cuándo corre:** cuando el evaluador pide «ver qué saldría». Un pedido `classify_documents` por procedimiento, en el `worker`. Solo para las ofertas que tienen puntos consultables y solo para los documentos vigentes sin clase para su lectura actual.
- **Qué se le da al modelo:** ventanas de páginas leídas del documento (texto de `documents.read_document`), de unos 12.000 tokens, sin los documentos sin lectura.
- **Primera lectura** (`clase-documento-v1`): esquema cerrado con un solo campo, `clase`, de la lista `tributario`, `previsional`, `sanciones`, `identidad`, `otro`. Sin pensamiento, salida de pocos tokens.
- **Segunda lectura, de control** (`clase-documento-control-v1`): esquema cerrado con cuatro campos, uno por clase excluida, cada uno `si`, `no` o `no_se`. Se hace en toda ventana, también en las que la primera lectura llamó «otro», porque es la barrera de ese resultado.
- **Decisión (en código, sobre campos cerrados):** el documento es `otro` solo si todas sus ventanas dieron `otro` y `no` a las cuatro. Una clase excluida, un `si`, un `no_se`, una respuesta que no cumple el esquema, una salida cortada o un pedido sin respuesta lo dejan `dudoso`. La clase más restrictiva de las ventanas es la del documento. El código no lee ni compara el texto libre del modelo (ADR-0095).
- **Si el motor local no responde:** el documento queda `dudoso` con motivo `sin_respuesta`; no se reintenta en silencio; la pantalla dice que no se pudo clasificar y deja volver a pedirlo.
- **Registro:** la salida cruda de cada pedido va en `windows`; hecho `second_pass_class` por oferta con cuentas.

### Segunda lectura externa (ADR-0100, ADR-0102)

- **Qué se recupera:** no hay búsqueda por similitud. Se manda toda la oferta permitida, que es lo que se probó. En el *sistema* del pedido (que el proveedor guarda en caché por oferta): la instrucción `relectura-v1` y, por orden de carga, cada documento permitido con su número (`[D1] título (nombre del archivo)`, texto por página, las páginas sin leer marcadas). En el *mensaje* de cada punto: el requisito con su punto del pliego (`grounds.requirement_text(...).render()`), los datos del Portal de esa oferta y, si el requisito remite a otra subcláusula, el texto de esa subcláusula (REQ-219).
- **Cómo se ordena:** los documentos, por orden de carga y sin copias (mismo criterio que `build_offer_text`); los puntos, por requisito. No hay reordenamiento.
- **Qué se le pide:** `relectura-v1`: decir si el requisito se cumple leyendo los documentos, con salida de esquema cerrado `resultado` (`cumple`, `no_cumple`, `no_aplica`, `no_determinado`), `fundamento`, `citas` (lista de `documento` —el número— y `texto` —copiado del documento—) y `falta`. Se conserva el orden de campos de la prueba; si la ronda 1 muestra fundamentos que contradicen el resultado, la ronda 2 pasa `resultado` al final. Modelo, esfuerzo, pensamiento y `max_tokens`, de «Configuración».
- **Los pedidos:** uno por punto. Se mandan por oferta con `ledger.send(..., mode="directo")`, en orden de número de oferta, así el libro vuelve a mirar el tope entre ofertas. `custom_id`: `relectura-a<autorización>-o<oferta>-r<requisito>`.
- **Cómo se cita la fuente:** el modelo copia el fragmento y dice el número del documento. El código lo ubica en el texto de ese documento con `citations.locate_quote`; si lo ubica, guarda el recorte del texto del documento, su archivo y su página (no lo que escribió el modelo); si no lo ubica, o el número no es de un archivo enviado, o está en otro documento, la descarta (`discarded`, con motivo) y el punto lo dice. «Texto literal» es lo que `locate_quote` ubica; el nivel queda guardado y la medición cuenta aparte los niveles tolerantes.
- **Abstención (P3):** «Cumple» o «No cumple» sin ninguna cita ubicada se muestra como «No determinado». «No aplica» y «No determinado» no exigen cita de un archivo. Una respuesta que no cumple el esquema, cortada o un pedido que no respondió deja la propuesta en `sin_respuesta`: el punto queda como estaba.
- **Qué nunca hace:** cambiar el resultado vigente; decidir por una lista de palabras sobre el texto del modelo (decide por el campo `resultado` y por si la cita se ubica).

### Qué sale y qué no (REQ-217), por capas

1. **Al armar la lista** (`plan.py`): quedan fuera, con motivo, la hoja de compliance, todo documento con la sugerencia `compliance` en alguna lectura, el informe técnico, el documento sin lectura, el de clase distinta de `otro` o sin clase vigente, y el que el evaluador quita. Los documentos que el pliego o la oferta retiraron no están en la lista.
2. **Al autorizar:** el servicio vuelve a armar la lista, la compara con la huella que vio el evaluador y guarda esa lista. Un id que no está en la lista armada por el sistema se ignora: el evaluador solo puede quitar.
3. **Al armar cada pedido** (la puerta, regla 5, ADR-0100): vuelve a comprobar todo desde la base y no confía en las dos capas anteriores.
4. **Después** (`medir_relectura`): un escáner independiente de la puerta lee los hechos `external_request` de la etapa y cuenta archivos enviados fuera de la lista autorizada o de clase no permitida. El criterio de la feature es 0.

### Los puntos que se pueden consultar (REQ-215)

`eligibility.py` toma el estado visible de cada punto de `por_hacer.PorHacer.estados` y ofrece los de `NE` («No encontrado en la oferta») y `EI` («Evidencia insuficiente en la oferta»); y también los de `NSE` («No se pudo evaluar»), por decisión del responsable (duda 1). No ofrece los que esperan el informe técnico (`ESP`), los que se resuelven con una consulta externa (`DF`), los que ya tienen resultado ni los que traen un criterio de la Comisión (`facts["criterios"]`). Tampoco los que la puerta bloquearía por el catálogo de consultas externas. La cuenta de la pantalla es la del Cuadro de cumplimiento porque sale de la misma función.

## Pantallas

Describo lo que ve la persona; las medidas y el estilo salen de la maqueta (tarea T-424) y de las del resto de la aplicación. En interfaz, primero un prototipo en pantalla que el responsable aprueba y después se programa; los textos que siguen son oraciones propuestas para esa aprobación, no definitivas.

**1. «Segunda lectura» del procedimiento** (una pestaña de la sección «Evaluación y dictamen», con el mismo nivel que las demás; la ubicación exacta la define la maqueta).

- Arriba, una oración con la cuenta: «Hay 10 puntos que dependen de la lectura de las ofertas. Un modelo externo puede leerlos otra vez. Solo sale lo que usted autorice acá.» Si no hay puntos: «No hay puntos para una segunda lectura.»
- El operador ve la cuenta y: «La segunda lectura la autoriza un evaluador de la Comisión.» Sin botones.
- El evaluador ve el botón «Ver qué saldría». Mientras el `worker` clasifica: «Estamos revisando de qué trata cada archivo. Puede seguir trabajando.» con el avance.
- Cuando está lista, por oferta: «Oferta 2: saldrían 7 archivos y no salen 3.» Una tabla de los archivos que saldrían, cada uno con una casilla marcada para quitarlo; y otra de los que no salen, cada uno con su motivo en lenguaje llano: «Hoja de compliance: nunca sale.», «Informe de consultas (compliance): nunca sale.», «Informe técnico del área: nunca sale.», «Parece un documento tributario: no sale.» (igual para previsional, de sanciones y de identidad), «No pudimos decir con seguridad de qué trata: no sale.», «Lo quitó usted.» Los de «no sale» no tienen casilla.
- Los puntos que se consultarían, cada uno con su requisito y su resultado actual.
- El destino y el costo: «Los archivos van a Anthropic (api.anthropic.com), con el modelo Claude Opus 5.5. Salen tal cual, sin ocultar datos.» «Costo estimado: hasta US$ 0,80. Ya se gastó US$ 0,00 de los US$ 2,00 de este procedimiento.»
- Un solo botón: «Autorizar el envío». Si el estimado pasa el tope, el botón no está y dice: «Este envío pasaría el tope de US$ 2,00 de este procedimiento. No puede salir.»
- Si la lista cambió desde que se mostró (un archivo nuevo, una clase nueva): «La lista cambió mientras la miraba. Revísela de nuevo.» y no se autoriza.
- Después de autorizar: «Leyendo el punto 3 de 10. La evaluación local no cambia.» y, al terminar, un resumen: cuántas propuestas, a cuántos puntos no se pudo responder y el costo. Si el servicio no respondió: «El servicio externo no respondió. La evaluación local quedó como estaba.»
- Apagada la función, la pestaña no aparece y la dirección responde que no existe.

**2. Bloque en el punto** (en el cuerpo del punto, `_par.html`, que usan el panel del Cuadro y la página del punto; se revisa también en la ficha de «Por hacer», la propuesta del sistema y las observaciones, empezando por el Cuadro de cumplimiento).

- Título: «Segunda lectura con un modelo externo (propuesta)». Una línea con su origen: «Claude Opus 5.5, el 8/12, autorizada por <evaluador>.»
- «El modelo externo propone: Cumple.» «Por qué: …fundamento…». «Dónde lo dice: «…cita…» (archivo, página 12).» Si hubo citas descartadas: «Se descartó una cita porque no es texto de los archivos enviados.» Si «Cumple» o «No cumple» quedó sin cita: «El modelo externo propuso «Cumple» sin una cita que se pueda comprobar. Queda como No determinado.»
- Al lado, lo que ya decía el sistema local (la «Opinión del sistema» de siempre, sin cambios). Una frase fija: «Esto es una propuesta: decide la Comisión.»
- El evaluador ve «Aceptar la propuesta» y «Rechazar la propuesta» (con un motivo). Aceptar registra una corrección de la Comisión con el fundamento y la cita en la nota. El operador y el rol de lectura ven el bloque sin botones.
- Una propuesta que difiere de la lectura local se muestra igual, con su cita: la Comisión la lee y decide.

## Seguridad: por dónde pasa cada dato

| Dato | Recorrido |
|---|---|
| Texto de los documentos de la oferta | Base → `plan.py` (lista) → autorización (copia de la lista) → `request.py` (piezas con `guard.offer_document`) → puerta (regla 5 y reglas 1, 2 y 4) → libro → cliente → `api.anthropic.com`. Solo desde `segunda_pasada_worker`. |
| Requisito y subcláusula | Base (pliego vigente) → `guard.requirement` / `guard.tender_document` → mismo camino. |
| Datos del Portal de la oferta | Base → `guard.portal` → mismo camino. |
| Hoja de compliance, sugeridos como compliance, informe técnico, respuestas de la Comisión | Nunca entran a una pieza; si entraran, la puerta bloquea (reglas 1 y 2 de siempre). |
| Documentos tributarios, previsionales, de sanciones o de identidad | Excluidos por clase en la lista, en la autorización y en la puerta (regla 5). |
| La clave | Archivo de entorno fuera del repositorio → solo el entorno de `segunda_pasada_worker`. No está en `settings`, no se registra y el cliente la borra de los errores (`_scrub`). |

**Qué garantiza que nada sale sin autorización y cómo se prueba** (`tests/second_pass/`, sin red; el doble `FakeExternal` y el bloqueo de llamadas reales de la suite siguen):

1. Puerta: un pedido de la etapa `relectura` sin autorización, con una autorización de otro procedimiento, de otra oferta, para otro punto, con un archivo fuera de la lista, con un archivo de clase distinta de `otro` o sin clase, con un archivo que cambió, o repetido con una autorización ya usada, es `Blocked` y no deja texto en el registro.
2. Servicio: recorrer la pantalla completa (ver, quitar, preparar) sin autorizar deja 0 hechos `external_request`. Autorizar con un rol que no es evaluador se rechaza con el hecho `rejected` y no encola nada. Autorizar con una lista que cambió, se rechaza.
3. Lo que sale es lo que se vio: con el doble, los documentos de cada pedido registrado son exactamente los de la lista autorizada menos los que el evaluador quitó.
4. Hoja de compliance, documento sugerido como compliance, documento tributario y documento de identidad plantados en una oferta de prueba figuran «no sale», no tienen casilla y no están en ningún pedido (REQ-217).
5. Ningún otro módulo arma un pedido de la etapa: la prueba de que solo `guard.py` llama a `ExternalPayload.from_guard` sigue vigente; se suma que solo `second_pass/` usa la etapa `relectura`.
6. Red: `tests/second_pass/test_network_overlay.py` (ADR-0099) y `tests/portal/test_no_outbound.py` (el cliente sigue siendo el único módulo con red).
7. Apagado (REQ-221): con la etapa en `local`, la pestaña y el bloque no se dibujan, las rutas responden «no existe», el servicio no toma pedidos y una evaluación da los mismos resultados que sin la feature.

## Registro de auditoría (P6)

| Qué ocurre | Dónde queda |
|---|---|
| Clasificar un documento | `second_pass_document_class` con la salida cruda de cada ventana; hecho `second_pass_class` con las cuentas por oferta (modelo, instrucción y su huella). |
| Autorizar | `second_pass_authorization` (quién, cuándo, modelo, servicio, estimado, tope, gasto previo, lista completa y su huella); hecho `second_pass_auth`. Un intento rechazado por rol o por lista cambiada deja el hecho `rejected` o un hecho de rechazo con el motivo. |
| Cada pedido | `external_request` del libro (ADR-0068): texto enviado tal como salió, huella, respuesta completa, uso de tokens, costo, parámetros, instrucción con su huella, lo que comprobó la puerta y ahora el número de la autorización. Un pedido bloqueado no lleva texto. |
| La propuesta | `second_pass_proposal`: lo que dijo el modelo (`outcome_model`), lo que se muestra, citas ubicadas y descartadas con su nivel, costo; hecho `second_pass_prop` por oferta. |
| La decisión | `second_pass_decision`; hecho `second_pass_decide`; al aceptar, además la `assessment.Decision` y su hecho `eval_decision` de siempre, con el número de la propuesta. |
| El gasto | `manage.py gasto_externo --procedimiento N --por-etapa` (ya existe) lo suma; la pantalla lo muestra. |

Con esto el responsable puede responder quién autorizó cada envío, cuándo, qué archivos salieron, con qué modelo y cuánto se gastó (Escenario 4).

## Cobertura de requisitos

| Requisito | Cómo se resuelve | Cómo se verifica |
|---|---|---|
| REQ-215 | `eligibility.py` sobre `por_hacer.PorHacer.estados`; pantalla 1, cuenta y lista de puntos. | `tests/second_pass/test_eligibility.py`: procedimiento con puntos de las nueve causas; entran solo los de causa de lectura y la cuenta coincide con `por_hacer` y con la del Cuadro (T-427, T-431). |
| REQ-216 | `plan.py` (lista), `authorize.py` (autorización con huella, rol de evaluador, un uso), regla 5 de la puerta, pantalla 1. | Pruebas 1, 2 y 3 de «Seguridad»; sin autorización, 0 hechos `external_request`; archivos enviados = lista vista (T-425, T-427, T-431). |
| REQ-217 | Clasificación local (ADR-0101), `plan.py` (motivos, solo quitar), regla 5 de la puerta, reglas 1 y 2 de siempre. | Prueba 4 de «Seguridad»; `tests/second_pass/test_classify.py` con documentos inventados de las cuatro clases y los falsos «otro» como único conteo (T-425, T-426, T-427). |
| REQ-218 | `answer.py` (esquema cerrado, ubicación de citas, descarte), `second_pass_proposal` aparte de `Result`, bloque en el punto, `decide.py`. | `tests/second_pass/test_answer.py`: una cita que no está en los archivos enviados se descarta y el punto lo dice; el resultado vigente del punto es el mismo antes y después; sin cita ubicada, «Cumple» se muestra «No determinado» (T-428, T-432). |
| REQ-219 | `subclauses.py` y la pieza de la subcláusula en el mensaje del pedido. | `tests/second_pass/test_subclauses.py`: un requisito que nombra otra subcláusula trae su texto en el pedido; uno que no remite, no trae nada (T-429, T-428). |
| REQ-220 | Registro del libro con la autorización; tope por procedimiento y por mes, estimador por etapa y un envío por oferta (ADR-0102); la pantalla muestra estimado, gasto y tope. | Un envío que pasaría el tope no sale, queda `bloqueado` con motivo `tope` y la pantalla lo dice; el registro dice quién, cuándo, qué archivos, qué modelo y el costo (T-425, T-428, T-431). |
| REQ-221 | Etapa `relectura` apagada por omisión; la pestaña, el bloque, las rutas y el servicio dependen de `EXTERNAL_ENABLED` y `EXTERNAL_STAGE_RELECTURA`. | Prueba 7 de «Seguridad» (T-423, T-431, T-432, T-433). |

## Medición y criterio de aceptación

El criterio numérico es el de la spec, escrito antes de medir: sobre los 10 puntos pendientes del caso real, (1) resolver bien al menos 4; (2) el 100 % de las citas mostradas es texto literal de un archivo enviado; (3) ningún archivo excluido sale; (4) costo de hasta 2 USD por procedimiento. Una propuesta contraria a la respuesta conocida se cuenta y se informa, no impide aprobar.

Umbrales propios del plan, escritos antes de medir: 0 documentos de las cuatro clases excluidas clasificados «otro» en el caso inventado (ADR-0101); segunda pasada de tres ofertas en menos de 10 minutos; estimado entre 1,0 y 1,5 veces el costo real (ADR-0102); clasificación del caso inventado en menos de 20 minutos (supuesto, sin medición: si no llega se informa y pasa a la lista de revisión).

Cómo se mide (ADR-0024, ADR-0025):

1. **Corte vertical con el caso inventado y público**, de punta a punta por la pantalla: ver qué saldría, quitar un archivo, autorizar, recibir, aceptar y rechazar. El caso lleva plantados una hoja de compliance, un informe de consultas, un documento tributario y un documento de identidad inventados. Se corre con una clave de prueba (cuesta centavos) y deja calibrado el estimador. Hace falta que el responsable cargue una clave nueva.
2. **El caso real**, recién después, con la misma clave y a través de la pantalla (autoriza una persona con rol de evaluador). La cuenta de puntos bien resueltos la hace `medir_relectura` comparando con las respuestas conocidas del caso real, que están fuera del repositorio (P4). Un solo lote de mediciones; nunca dos mediciones a la vez en la GPU.
3. **Rondas:** como máximo dos de ajuste (ADR-0025). Lo que no llega pasa, con su impacto, a la lista de revisión con el primer producto.
4. **Código medido y final** (ADR-0095): el informe de la medición registra el commit medido, el commit final y si la diferencia agrega un camino que deje salir algo; si lo agrega, se repite.
5. **Diagnóstico antes de ajustar** (ADR-0095): un ajuste de la ronda 2 parte de un guion de solo lectura sobre las propuestas guardadas, con el conteo de puntos por causa. Dato de la prueba: tres de los 10 puntos sin determinar son un requisito que dice «todos los anexos que se requieran», cuya subcláusula remitida no los enumera; ver duda 3.

## Riesgos

| Riesgo | Impacto | Mitigación |
|---|---|---|
| El estimador del libro rechaza envíos que caben (supone 10.000 tokens de salida por pedido y el freno de etapa nace en 0,60 USD, menos que lo que costó la prueba). | La función no funcionaría con el caso real aunque costara 0,69. | ADR-0102: estimador por etapa, estimado de etapa en 1,00, calibración en el corte vertical con umbral escrito. |
| La clasificación local deja salir un documento de una clase excluida (falso «otro»). | Sale un dato que no debía salir (P4). | Dos lecturas, ante la duda no sale, la puerta lo vuelve a comprobar, el evaluador ve la lista, umbral de 0 falsos «otro» con documentos inventados. El riesgo de fondo es un documento mal leído: lo cubre la lista que el evaluador revisa. |
| La clasificación excluye de más (documentos legítimos «dudosos») y la segunda pasada pierde contexto. | Menos puntos resueltos. | La pantalla muestra cada motivo; el evaluador no puede volver a incluir uno excluido (decisión de la spec); se mide cuántos puntos pierden por eso y se informa. |
| La clasificación tarda mucho en la GPU local y compite con las evaluaciones. | Espera del evaluador. | Corre solo cuando se pide, solo para las ofertas con puntos consultables y no se repite por lectura; ventanas grandes; se mide (umbral de 20 minutos) y la pantalla deja trabajar. Una sola cosa a la vez en la GPU (regla del proyecto). |
| El modo directo, de a un pedido, supera los 10 minutos con muchos puntos. | Incumple un requisito no funcional. | Se mide en el corte vertical y en el real; la alternativa es mandar las ofertas en paralelo con el tope serializado (ADR-0102, alternativa C). |
| La respuesta trae citas que no son literales o el modelo contradice su propio fundamento. | Una propuesta engañosa. | Las citas se ubican en el texto del archivo y se descartan si no están; «Cumple» sin cita se muestra «No determinado»; la propuesta nunca es el resultado vigente. |
| La clave se filtra o vence (la anterior venció en noviembre de 2026). | Gasto no autorizado o función caída. | La clave solo en el entorno del servicio, fuera del repositorio, borrada de los errores, con el límite mensual del proveedor como segundo freno; el responsable renueva y el runbook lo dice. |
| El proveedor retiene o usa los datos enviados. | P4 pide que lo público pueda salir; la política de retención no se leyó (ADR-0066, «Sin verificar»). | Se confirma antes de la primera corrida real; ver duda 4. |
| `app` está en la red `web`, que tiene ruta a internet: su garantía de no salir es de código. | Un error en `app` podría intentar salir. | `app` no tiene la clave (el cliente no conecta sin ella) y `tests/portal/test_no_outbound.py` sigue vigente (ADR-0099). |
| Aceptar una propuesta se parece a «corregir» en el historial. | Confusión al leer decisiones. | La nota de la corrección dice «Propuesta externa N» con el fundamento y la cita; el hecho de la decisión lleva el número. |

## Verificación contra la constitución

| Principio | Cumple | Nota |
|---|---|---|
| P1 Spec fuente de verdad | sí | Cada requisito tiene su fila y su tarea; las dudas abiertas están marcadas. |
| P3 El sistema recomienda, la Comisión decide | sí | La propuesta externa no es el resultado; «Cumple» sin cita ubicada se muestra «No determinado»; aceptar es una decisión de un evaluador. |
| P4 Datos | sí, con condición | Solo salen archivos públicos de las ofertas, con autorización del evaluador y sin las clases reservadas; la clave fuera del repositorio. El camino local de pliegos y ofertas no depende del servicio externo: apagado, todo sigue igual. |
| P5 Local y reproducible | sí | La clasificación y la evaluación son locales; la salida se levanta con un archivo de compose y se apaga quitándolo. Lo externo no es determinista: se guardan pedido y respuesta. |
| P6 Auditoría | sí | Ver «Registro de auditoría». |
| P7 Evals | sí | Medición con umbral previo, dos rondas, código medido y final. |
| P9 Hojas de compliance | sí | La hoja y lo sugerido como compliance nunca salen; el sistema no infiere consultas. |
| P10 Simplicidad | sí | Se reutilizan la puerta, el libro, el cliente, la cola y la decisión de la Comisión. Lo nuevo existe porque un requisito lo pide (autorización, clasificación, propuesta aparte); no se agregó caché de cinco minutos, lotes ni paralelismo. |
| P11 Compuertas humanas | sí | El plan y los ADR los aprueba el responsable; las pantallas, una maqueta aprobada antes de programar; cada envío, un evaluador. |

## Decisiones

ADR propuestos por este plan (todos «propuesto»):

- **ADR-0099** · Cómo se habilita la salida a internet y la clave de la segunda pasada en el piloto (servicio propio, archivo de compose aparte, clave en archivo fuera del repositorio).
- **ADR-0100** · La autorización del evaluador es un dato que la puerta comprueba, y la propuesta externa vive aparte del resultado (extiende el ADR-0067).
- **ADR-0101** · Clasificación local de los documentos de la oferta en una lista cerrada, con una segunda lectura de control.
- **ADR-0102** · Modo directo, un envío por oferta y un estimador de salida propio por etapa (enmienda el ADR-0068, punto 4, y el ADR-0066, punto 3).

Dependencia de otra tarea: la regla de huellas de la puerta la retira T-419 (ADR-0097, `puerta-v2`); este plan agrega la regla 5 sobre esa versión (`puerta-v3`), así que su tarea sobre `guard.py` espera a T-419.

## Dudas que solo el responsable puede resolver

1. **Resuelta (responsable, 2026-12-08: «si entran con las mismas condiciones y restricciones y autorizaciones que las otras»): los puntos «No se pudo evaluar» entran a la segunda lectura, con las mismas condiciones, restricciones y autorización que los demás.** Planteo original: REQ-215 dice «causa de lectura» pero el código no tiene ese nombre: los puntos sin determinar son `No encontrado en la oferta`, `Evidencia insuficiente en la oferta`, `Se resuelve con una consulta externa` y `No se pudo evaluar` (el pedido local no respondió). Recomiendo incluir los dos primeros y también «No se pudo evaluar»: no es una conclusión sobre la oferta y una segunda lectura podría resolverlo; el caso real tiene cero de esos hoy, así que no altera la medición. Si no, queda fuera.
2. **Resuelta (responsable, 2026-12-08: «Mostrar sin aceptar»): la propuesta «No aplica» se muestra con su fundamento y su cita, sin botón de aceptar; la Comisión resuelve el punto como hoy.** Planteo original: Una decisión de la Comisión no puede decir «No aplica» (hoy se guarda como un «Cumple» con una marca del sistema). Recomiendo que la propuesta «No aplica» se muestre con su fundamento y su cita, sin botón de aceptar: la Comisión la resuelve como hace hoy. El caso real no tiene puntos de ese tipo en los 10 pendientes (todos «cumple» conocidos).
3. **Resuelta (responsable, 2026-12-08: «Sí, si hace falta»): si en la ronda 1 esos puntos siguen sin resolverse, en la ronda 2 el pedido lleva también los demás requisitos del mismo apartado del pliego.** Planteo original: Tres de los 10 puntos de la prueba son un requisito que dice «todos los anexos que se requieran», y la subcláusula a la que remite no los enumera. La lista de los requisitos de la matriz del mismo apartado es texto del pliego y podría resolverlos, pero REQ-219 solo pide el texto de la subcláusula remitida. No lo incluyo en la ronda 1; si esos puntos siguen sin determinar, lo pruebo en la ronda 2 solo con su aprobación (agrega una pieza al pedido; no cambia la puerta).
4. **Resuelta (responsable, 2026-12-08: «Acepto los 30 días»).** El Coordinador consultó ese día las páginas oficiales del proveedor: borra entradas y salidas de la API dentro de los 30 días (hasta 2 años si detecta una violación de su política de uso), no entrena modelos con el contenido de clientes comerciales, la retención cero se pide al equipo comercial y el caché de pedidos no cambia la retención (privacy.claude.com, actualizada el 2026-07-01; términos comerciales; documentación de retención cero). El responsable acepta esa retención para material publicado en el Portal. Planteo original: El ADR-0066 dejó sin verificar qué hace el proveedor con los datos que recibe por la API. La prueba del 2026-12-08 ya mandó documentos reales; quiero tener la confirmación del responsable antes de la primera corrida real de la feature.

## Qué queda fuera

Lo que la spec excluye (reemplazar la evaluación local, seudonimizar, mandar el pliego completo o normativa, resolver puntos de criterio). Y, porque ningún requisito lo pide: lotes, caché de cinco minutos, envíos en paralelo, un panel de gasto propio, reintentos automáticos de una autorización, borrar o editar autorizaciones, y mostrar la propuesta externa en el Cuadro de cumplimiento más allá del panel del punto.
