# Tareas 030 · Segunda pasada con un modelo externo, autorizada por el evaluador

Plan: `specs/030-segunda-pasada-externa/plan.md`

Despliegue: pendiente

> El tablero (`docs/tablero.md`) se genera de este archivo. Al aprobarse el despliegue, la línea de arriba pasa a `Despliegue: aprobado AAAA-MM-DD`.

Estados: pendiente · en curso · en verificación · terminada · bloqueada

Dos tareas que no dependen entre sí y no comparten archivos se pueden hacer en paralelo.

**Ritmo (ADR-0024, ADR-0025, ADR-0012, ADR-0014, ADR-0095).** Carril completo (ADR-0081). Las ramas de tarea no tocan este archivo ni el tablero. Cada desarrollador corre los tests de su área, agrupando las rutas por carpeta, y la suite completa una vez al final; el testeador evaluador deja `specs/030-segunda-pasada-externa/verificacion/T-NNN.md`. Una sola medición a la vez en la GPU; dos rondas de ajuste como máximo. **Verificación plena** en todas las tareas (lógica, datos, esquema, instrucciones al modelo y seguridad), salvo la maqueta (T-424) y la parte de presentación de T-431 y T-432, que llevan verificación liviana en lo visual (diff, tests del área y revisión de la pantalla por el Coordinador) y plena en lo que decide quién puede qué.

**Compuertas.** Ninguna tarea arranca sin el plan y los ADR-0099 a ADR-0102 aprobados por el responsable. T-431 y T-432 no arrancan sin la maqueta (T-424) aprobada por el responsable, con los textos de pantalla como oraciones. T-436 no arranca sin una clave del proveedor cargada por el responsable. T-439 no se da por cumplida sin la aprobación del responsable.

**Definiciones compartidas (decididas por escrito antes de paralelizar).**

- **Etapa.** Grupo `relectura`; `custom_id` de cada pedido: `relectura-a<autorización>-o<oferta>-r<requisito>`. Modo siempre `directo`; un `ledger.send` por oferta, en orden de número de oferta (ADR-0102).
- **App y tablas.** `evaluon/second_pass/` con `second_pass_document_class`, `second_pass_authorization`, `second_pass_proposal`, `second_pass_decision`. Tipos de hecho: `second_pass_auth`, `second_pass_class`, `second_pass_prop`, `second_pass_decide`. Tipos de pedido de la cola: `classify_documents` (lo atiende `worker`) y `second_pass` (solo `segunda_pasada_worker`). Todo lo crea T-423; `target_id` del pedido es el procedimiento (`classify_documents`) o la autorización (`second_pass`).
- **Clases de documento** (`second_pass_document_class.kind`): `tributario`, `previsional`, `sanciones`, `identidad`, `otro`, `dudoso`. Solo `otro` sale.
- **Forma de `Authorization.plan`** (la escribe T-427, la leen la puerta en T-425 y el servicio en T-428; T-425 y T-428 la prueban con una autorización armada a mano con esta forma):
  `{"ofertas": [{"oferta": <id>, "numero": <n>, "salen": [{"documento": <id>, "numero_en_pedido": <1..n, por orden de carga>, "titulo": "", "archivo": "", "sha256_archivo": "", "clase": <id de second_pass_document_class>}], "no_salen": [{"documento": <id>, "titulo": "", "archivo": "", "motivo": "<clave>"}], "quitados": [<id>], "puntos": [{"requisito": <id>, "resultado": <id>, "estado": "ne" | "ei" | "nse"}]}]}`.
  Claves de motivo: `hoja_compliance`, `sugerido_compliance`, `informe_tecnico`, `tributario`, `previsional`, `sanciones`, `identidad`, `dudoso`, `sin_lectura`, `quitado_por_evaluador`.
- **Motivos de bloqueo de la puerta (regla 5):** `sin_autorizacion`, `autorizacion_de_otro_procedimiento`, `autorizacion_de_otra_oferta`, `punto_no_autorizado`, `documento_no_autorizado`, `clase_no_permitida`, `documento_cambiado`, `autorizacion_usada`. La puerta pasa a `puerta-v3` (T-419 deja `puerta-v2`).
- **Ajustes** (los crea T-423; nombres en el plan, «Configuración»): `EXTERNAL_STAGE_RELECTURA`, `EXTERNAL_MODEL_RELECTURA`, `EXTERNAL_EFFORT_RELECTURA`, `EXTERNAL_THINKING_RELECTURA`, `EXTERNAL_STAGE_ESTIMATE_RELECTURA_USD`, `EXTERNAL_OUTPUT_TOKENS_ESTIMATE`.
- **Instrucciones.** `clase-documento-v1` y `clase-documento-control-v1` (T-426, en `evaluon/offers/prompts/`) y `relectura-v1` (T-428, en `evaluon/assessment/prompts/`). Ninguna instrucción vigente se edita. Largos: ADR-0070. Sin listas de palabras sobre texto libre del modelo (ADR-0095).
- **Archivos que son un cuello de botella.**
  - Esquema y migraciones (`second_pass`, `audit`, `tenders`), `settings.py`, `docker-compose.yml`, `docker-compose.externo.yml`, `.env.example`, `tenders/jobs.py` y `evaluon/urls.py`: solo T-423. Después, `settings.py` lo tocan T-426 (una línea en `OFFERS_PROMPT_VERSIONS`) y T-428 (una línea en `EXTERNAL_PROMPT_VERSIONS`), en bloques distintos del archivo.
  - `guard.py`, `payload.py`, `ledger.py`: solo T-425, después de T-419.
  - `revision-instrucciones.md`, `tests/test_instrucciones_revisadas.py` y `tests/test_instrucciones_largo.py`: T-426 y después T-428 (por eso T-428 depende de T-426).
  - `journey/sections/s4.py` y los módulos de tema: solo T-431. `journey/_par.html`: solo T-432.
- **Línea de base.** T-419 (puerta sin huellas) se integra antes de T-425; ninguna tarea de este archivo toca `guard.py` antes.

**Avisos para quien desarrolle.**

- Los textos de los casos reales no se copian a tests, commits ni informes (P4): los tests se arman con textos inventados de la misma forma.
- Todo texto que sale al pedido entra como una pieza con su origen (`guard.instruction`, `guard.offer_document`…); nunca texto suelto.
- Una falla del servicio externo deja el punto como estaba y nunca baja ni sube un resultado vigente.
- `app` no tiene la clave ni la red `egress`; ningún módulo, salvo `client.py`, abre una conexión.

| ID | Tarea | Requisitos | Depende de | Estado |
|---|---|---|---|---|
| T-423 | Crear la app `second_pass` con su esquema, los hechos de auditoría, los tipos de pedido de la cola y la configuración compartida de la etapa `relectura` | REQ-216, REQ-217, REQ-218, REQ-220, REQ-221 | — | terminada |
| T-424 | Preparar la maqueta de las dos pantallas y sus textos como oraciones, para que el responsable la apruebe | REQ-215, REQ-216, REQ-217, REQ-218, REQ-220, REQ-221 | — | terminada |
| T-425 | Agregar a la puerta la regla de autorización y al libro el estimador por etapa y el número de la autorización | REQ-216, REQ-217, REQ-220 | T-419, T-423 | terminada |
| T-426 | Clasificar con la IA local los documentos de la oferta en la lista cerrada, con segunda lectura de control | REQ-217 | T-423 | terminada |
| T-427 | Elegir los puntos consultables, armar la lista de archivos y autorizar el envío | REQ-215, REQ-216, REQ-217, REQ-220 | T-423, T-425 | terminada |
| T-429 | Dar el texto de la subcláusula a la que remite un requisito | REQ-219 | T-423 | terminada |
| T-428 | Armar el pedido externo, interpretar la respuesta con sus citas y guardar la propuesta | REQ-218, REQ-219, REQ-220 | T-423, T-425, T-426, T-429 | terminada |
| T-430 | Crear el servicio con salida a internet que atiende la segunda pasada y su archivo de compose | REQ-216, REQ-221 | T-423, T-428 | terminada |
| T-431 | Hacer la pantalla «Segunda lectura» para ver qué saldría y autorizar | REQ-215, REQ-216, REQ-217, REQ-220, REQ-221 | T-423, T-424, T-426, T-427 | terminada |
| T-432 | Mostrar la propuesta externa en el punto y permitir aceptarla o rechazarla | REQ-218, REQ-221 | T-423, T-424, T-428 | terminada |
| T-433 | Probar de punta a punta, con el doble del proveedor, que nada sale sin autorización y que apagada la función no cambia nada | REQ-216, REQ-218, REQ-221 | T-430, T-431, T-432 | terminada |
| T-434 | Crear el comando de medición de solo lectura con el escáner independiente de la puerta | REQ-216, REQ-217, REQ-218, REQ-220 | T-423 | terminada |
| T-435 | Armar el caso inventado y público con los archivos plantados para el corte vertical | REQ-215, REQ-217 | T-426, T-427 | bloqueada |
| T-436 | Medir el corte vertical con el caso inventado y calibrar el estimador | REQ-215, REQ-216, REQ-217, REQ-218, REQ-219, REQ-220 | T-433, T-434, T-435 | bloqueada |
| T-437 | Medir con el caso real contra el criterio numérico de la spec | REQ-215, REQ-216, REQ-217, REQ-218, REQ-219, REQ-220 | T-436 | terminada |
| T-438 | Auditar las fallas funcionales y la exposición de datos de la feature | REQ-216, REQ-217, REQ-220, REQ-221 | T-437 | pendiente |
| T-439 | Desplegar en el piloto con su runbook de habilitación, uso y apagado | REQ-216, REQ-221 | T-438 | terminada |
| T-504 | Mostrar en «Segunda lectura» lo que está en curso con el indicador animado y actualizarlo solo | REQ-216 | T-431 | terminada |
| T-505 | Al terminar, mostrar en «Segunda lectura» el resumen del resultado y llevar a cada punto | REQ-216 | T-504 | terminada |

**Qué se puede hacer en paralelo** (sin dependencia entre sí y sin archivos compartidos):

- Al empezar: T-423 y T-424.
- Cuando T-423 está integrada: T-426, T-429 y T-434. Con T-419 integrada además, T-425.
- Cuando T-425 está integrada: T-427 (y T-426 sigue, si no terminó).
- T-428 espera a T-426 y T-429 (el archivo de revisión de instrucciones y la subcláusula); T-430 espera a T-428.
- T-431 (con la maqueta aprobada) corre en paralelo con T-428 y T-430, porque escribe otros archivos; T-432 corre en paralelo con T-430 y T-431 una vez integrada T-428.
- T-433 y siguientes son una cadena: cada una necesita lo anterior.

## Detalle

### T-423 · Esquema, hechos, cola y configuración compartida

- **Requisitos:** REQ-216, REQ-217, REQ-218, REQ-220, REQ-221
- **Qué hay que hacer:** una sola tarea para todo lo que toca esquema y configuración compartida.
  1. App `evaluon/second_pass/` (`apps.py`, `__init__.py`) en `INSTALLED_APPS`, con los cuatro modelos del plan («Modelo de datos») y una migración inicial que crea las tablas y el disparador de solo inserción (usa `assessment_reject_change`, como `assessment/migrations/0004_triggers.py`), con las restricciones de valores válidos (`_valid`, como en `assessment/models.py`) y la unicidad de (autorización, oferta, requisito) en la propuesta.
  2. `audit`: los cuatro tipos de hecho nuevos y su migración `0010` (el campo `event_type` mide 20 caracteres: los nombres del plan entran).
  3. `tenders`: los tipos `classify_documents` y `second_pass` en `JobKind`, la constante `SECOND_PASS_JOB_KINDS`, su migración, el registro de los dos manejadores en `HANDLERS` (por ruta, apuntando a `evaluon/second_pass/handlers.py`, que importa `classify` y `run` recién al llamarse; hasta T-426 y T-428 levantan `NotImplementedError`) y que `procesar_pedidos` excluya `second_pass` como ya excluye los del Portal.
  4. Configuración de la etapa `relectura` (plan, «Configuración»): `EXTERNAL_STAGE_NAMES`, modelo `claude-opus-5-5`, esfuerzo `medium`, pensamiento `adaptive`, estimado de etapa 1,00 USD y `EXTERNAL_OUTPUT_TOKENS_ESTIMATE` (parte de 3.000 para `relectura`; las demás etapas conservan el valor actual de `ledger.OUTPUT_TOKENS_ESTIMATE`). Las mismas variables, con los mismos valores por omisión, en `docker-compose.yml`, `docker-compose.externo.yml` y `.env.example`.
  5. `evaluon/second_pass/urls.py` incluido desde `evaluon/urls.py`, con `urls_authorize.py` y `urls_proposal.py` vacíos para que T-431 y T-432 escriban cada una el suyo.
- **Archivos:** `evaluon/second_pass/{__init__,apps,models,handlers,urls,urls_authorize,urls_proposal}.py`, `evaluon/second_pass/management/__init__.py`, `evaluon/second_pass/management/commands/__init__.py` (vacíos, para que T-430 y T-434 agreguen cada una su comando sin tocar los mismos archivos), `evaluon/second_pass/migrations/0001_initial.py`, `evaluon/audit/models.py`, `evaluon/audit/migrations/0010_*.py`, `evaluon/tenders/models.py`, `evaluon/tenders/migrations/00NN_*.py`, `evaluon/tenders/jobs.py`, `evaluon/tenders/management/commands/procesar_pedidos.py`, `evaluon/settings.py`, `evaluon/urls.py`, `docker-compose.yml`, `docker-compose.externo.yml`, `.env.example`, `tests/second_pass/test_models.py`, y los tests existentes que comparan compose, settings y `.env.example` (`tests/test_compose_env.py`, los de `tests/portal/test_network.py` que listan las variables del clon).
- **Verificación:** `tests/second_pass/test_models.py` (UPDATE y DELETE rechazados por el disparador en las cuatro tablas, valores fuera de la lista rechazados, unicidad), `tests/test_compose_env.py` y `tests/portal` (los valores por omisión coinciden en settings, compose y `.env.example`; la etapa apagada por omisión), `tests/tenders` (el `worker` no toma `second_pass`; el tipo nuevo se encola) y `makemigrations --check`. Si algún test resuelve todos los manejadores de `HANDLERS`, el stub levanta `NotImplementedError` solo al ejecutarse.
- **No tocar:** `guard.py`, `payload.py`, `ledger.py`, ninguna instrucción, ninguna pantalla, `docker-compose.segunda-pasada.yml`.

### T-424 · Maqueta de las pantallas y sus textos

- **Requisitos:** REQ-215, REQ-216, REQ-217, REQ-218, REQ-220, REQ-221
- **Qué hay que hacer:** un prototipo en HTML estático, con el estilo de la aplicación, de (a) la pestaña «Segunda lectura» en sus estados (operador, sin puntos, antes de preparar, clasificando, lista lista con archivos que salen y que no salen, tope superado, lista cambiada, enviando, terminado, servicio sin respuesta) y (b) el bloque «Segunda lectura con un modelo externo (propuesta)» en el panel del punto (con cita ubicada, con cita descartada, «Cumple» sin cita ubicada, sin respuesta, ya aceptada). Con los textos de pantalla del plan como oraciones, uno por estado, con datos inventados. Dice dónde va la pestaña dentro de la sección «Evaluación y dictamen» (al mismo nivel que las demás, sin menús de maqueta). El Coordinador la abre y la revisa antes de mostrarla; el responsable la aprueba (o la corrige) antes de T-431 y T-432.
- **Archivos:** `docs/diseno/mockup/segunda-lectura.html`.
- **Verificación:** liviana. El Coordinador abre cada estado; el responsable aprueba los textos. Sin aprobación, T-431 y T-432 no arrancan.
- **No tocar:** ninguna plantilla ni código de la aplicación; ningún dato real.

### T-425 · Puerta con autorización y libro con estimador por etapa

- **Requisitos:** REQ-216, REQ-217, REQ-220
- **Qué hay que hacer:**
  1. `guard.py` → `puerta-v3`: `build(..., authorization=None)`. Para el grupo `relectura`, la regla 5 bloquea con los motivos de «Definiciones compartidas» si: no hay autorización; es de otro procedimiento o de otra oferta; el punto no está en su lista; una pieza de documento de la oferta no está entre los archivos que salen de esa oferta; el archivo cambió (su huella no es la de la lista) o ya no es vigente; la última clase del documento para su lectura vigente no es `otro`; o ya hay un pedido registrado con esa autorización y ese `custom_id`. Las demás etapas no cambian. El pedido guarda el número de la autorización en el registro (`filtro`) y en el hecho `external_request`.
  2. `payload.py`: el campo `authorization_id` entre los que conoce `from_guard`, dentro del sello.
  3. `ledger.py`: (a) un estimador de salida por etapa (`EXTERNAL_OUTPUT_TOKENS_ESTIMATE`; sin configuración para la etapa, el valor de hoy); (b) una función pura de estimación a partir de caracteres (`estimate_sizes`), sin armar el pedido, para que la pantalla muestre el estimado; `estimate_batch` usa la misma cuenta; (c) `autorizacion` en el detalle de cada hecho `external_request`. Los topes, el freno y el reuso no cambian.
- **Archivos:** `evaluon/ai/external/guard.py`, `evaluon/ai/external/payload.py`, `evaluon/ai/external/ledger.py`, `tests/ai/test_external_guard.py`, `tests/ai/test_external_estimate.py`, `tests/ai/test_external_ledger.py` (los que correspondan), `tests/second_pass/test_guard_authorization.py`.
- **Verificación:** `tests/ai` y `tests/second_pass/test_guard_authorization.py`, sin red. Un caso por cada motivo de bloqueo, con una autorización armada a mano con la forma de `plan`; un pedido válido pasa; ningún bloqueo deja texto en el registro; las etapas `matriz` y `verificador` se comportan como antes (los tests de T-419 siguen verdes); el estimador de las etapas viejas da las mismas cifras de siempre. Verificación plena: toca seguridad.
- **No tocar:** `client.py`, la pantalla, la clasificación, la regla 1 a 4 de la puerta, `gasto_externo`.

### T-426 · Clasificación local de documentos

- **Requisitos:** REQ-217
- **Qué hay que hacer:** `classify.py` con el manejador de `classify_documents` (ADR-0101): ventanas de páginas leídas de cada documento vigente con lectura de las ofertas con puntos consultables (usa `documents.read_document` y `sizing`); primera lectura con `clase-documento-v1` (un campo cerrado, cinco valores); segunda lectura con `clase-documento-control-v1` (cuatro campos `si`/`no`/`no_se`); decisión en código con campos cerrados (`otro` solo si todas las ventanas dan `otro` y `no`; cualquier otra cosa, una clase excluida o `dudoso`); pedido que no responde, salida cortada o inválida, `dudoso` con motivo `sin_respuesta`; documento sin lectura, `sin_lectura`. Guarda `second_pass_document_class` por lectura e instrucción, con la salida cruda de cada ventana, y el hecho `second_pass_class`. No repite lo ya clasificado. Un solo punto de entrada: `classify.classes_of(documents)` devuelve la clase vigente de cada documento (la usan `plan.py` y la puerta). Las dos instrucciones, cortas, con esquema cerrado y sin ejemplos; `revision-instrucciones.md` de la feature con la tabla de decisiones; una línea en `OFFERS_PROMPT_VERSIONS`.
- **Archivos:** `evaluon/second_pass/classify.py`, `evaluon/offers/prompts/clase-documento-v1.md`, `evaluon/offers/prompts/clase-documento-control-v1.md`, `evaluon/settings.py` (solo `OFFERS_PROMPT_VERSIONS`), `specs/030-segunda-pasada-externa/revision-instrucciones.md`, `tests/test_instrucciones_revisadas.py`, `tests/test_instrucciones_largo.py`, `tests/second_pass/test_classify.py`.
- **Verificación:** `tests/second_pass` y los dos tests de instrucciones, con el doble del motor local. Documentos inventados de las cuatro clases y de la clase `otro`; una ventana que da `si` en el control, una respuesta inválida, una cortada, un motor que no responde y un documento sin lectura quedan no-`otro`; ninguna decisión usa una palabra del texto libre del modelo (una prueba que cambia el texto libre y comprueba que la decisión no cambia); lo ya clasificado no se repite; el esquema de cada instrucción se registra en `SIMPLIFIED_SCHEMAS` (ADR-0070). La calidad con el modelo real se mide en T-436 (umbral: 0 documentos de las cuatro clases clasificados `otro`).
- **No tocar:** la puerta, el libro, la autorización, las pantallas, otras instrucciones.

### T-427 · Puntos consultables, lista de archivos y autorización

- **Requisitos:** REQ-215, REQ-216, REQ-217, REQ-220
- **Qué hay que hacer:**
  1. `eligibility.py`: los puntos consultables de un procedimiento, con la misma definición de `por_hacer` (`NE` y `EI`; `NSE` según lo que resuelva el responsable en la duda 1 del plan), sin los que esperan el informe técnico, los que se resuelven con una consulta externa, los que ya tienen resultado, los de criterio de la Comisión ni los que el catálogo de consultas externas bloquea. La cuenta es la de `por_hacer`.
  2. `plan.py`: arma la lista que ve el evaluador y que se guarda (forma de `plan`): por oferta con puntos consultables, los archivos vigentes sin copias, separados en los que salen y los que no salen con su clave de motivo; recibe los que el evaluador quita (solo quita: un id que el sistema no pone en `salen` se ignora); estimado en USD con `ledger.estimate_sizes`, gasto del procedimiento, tope, y si el envío pasaría el tope; huella de la lista (`list_sha256`).
  3. `authorize.py`: `prepare(user, procedure)` (rol de evaluador; encola `classify_documents`) y `authorize(user, procedure, list_sha256, removed)` (rol de evaluador; con la función apagada, rechaza; vuelve a armar la lista y rechaza si la huella cambió o si el estimado pasa el tope; guarda la autorización con su hecho `second_pass_auth` y encola `second_pass`; una autorización por pedido). Un rechazo por rol deja el hecho `rejected`.
- **Archivos:** `evaluon/second_pass/eligibility.py`, `evaluon/second_pass/plan.py`, `evaluon/second_pass/authorize.py`, `tests/second_pass/test_eligibility.py`, `tests/second_pass/test_plan.py`, `tests/second_pass/test_authorize.py`.
- **Verificación:** `tests/second_pass`. Un procedimiento con puntos de todas las causas: entran solo los de causa de lectura y la cuenta coincide con `por_hacer` y con el Cuadro (REQ-215). Una oferta con hoja de compliance, un documento sugerido como compliance, un tributario, uno de identidad, un informe técnico, uno sin lectura y uno «dudoso»: figuran en `no_salen` con su motivo, no se pueden quitar ni agregar (REQ-217). Operador, rol de lectura y usuario sin rol no autorizan (hecho `rejected`, nada encolado); una lista que cambió, se rechaza; un estimado que pasa el tope, se rechaza y lo dice; sin autorizar, 0 hechos `external_request` (REQ-216, REQ-220). Las clases se leen con `classify.classes_of` (en estos tests, con filas de clase armadas a mano).
- **No tocar:** la puerta, el libro, el pedido, la pantalla.

### T-429 · Texto de la subcláusula a la que remite un requisito

- **Requisitos:** REQ-219
- **Qué hay que hacer:** `subclauses.py`: dado un requisito, devuelve los tramos del pliego vigente a los que remite (`tenders.Segment` con esa etiqueta o ruta), con su texto y el documento del que salen, o nada si no remite. La referencia se reconoce en el texto del pliego (la numeración de sus puntos), no en lo que escribe un modelo (ADR-0095). Una referencia que no se encuentra, o que se encuentra en más de un tramo, se informa como tal y no se inventa; un tope de largo del texto agregado. Si una circular cambió el texto del tramo, va el texto vigente.
- **Archivos:** `evaluon/second_pass/subclauses.py`, `tests/second_pass/test_subclauses.py`.
- **Verificación:** `tests/second_pass/test_subclauses.py` con un pliego inventado: un requisito que nombra otra subcláusula trae su texto; uno que no remite, no trae nada; una referencia inexistente o ambigua no trae texto y queda anotada; el texto vigente de una circular reemplaza al original.
- **No tocar:** `grounds.py`, la matriz, el pedido (lo usa T-428).

### T-428 · Pedido externo, respuesta con citas y propuesta guardada

- **Requisitos:** REQ-218, REQ-219, REQ-220
- **Qué hay que hacer:**
  1. `request.py`: por punto, las piezas del pedido con `guard.*` (plan, «Flujo de IA»): en el sistema, la instrucción `relectura-v1` y los documentos que salen con su número (`numero_en_pedido`), por orden de carga, con sus páginas sin leer marcadas; en el mensaje, el requisito (`grounds.requirement_text`), los datos del Portal de la oferta y el texto de las subcláusulas remitidas (`subclauses.py`, como `guard.tender_document`). Llama a `guard.build(stage="relectura", authorization=..., cell=guard.Cell(...))`; un `Blocked` deja la propuesta en `bloqueada`.
  2. `answer.py`: esquema cerrado (`resultado`, `fundamento`, `citas`, `falta`); ubica cada cita con `citations.locate_quote` en el documento nombrado por su número; descarta las que no se ubican, las de un número que no es de un archivo enviado y las repetidas, con su motivo; «Cumple» o «No cumple» sin ninguna cita ubicada se guarda como `outcome = no_determinado` y conserva `outcome_model`. Una respuesta que no cumple el esquema o que viene cortada es `sin_respuesta`.
  3. `run.py` (manejador de `second_pass`): por oferta en orden, arma los pedidos, llama a `ledger.send(..., mode="directo")`, guarda cada `second_pass_proposal` con su hecho `external_request` y su costo, y el hecho `second_pass_prop`; informa el avance con `jobs.report`; un tope o un freno de etapa deja los puntos que faltan en `tope` y lo dice; un servicio que no responde deja `sin_respuesta` y el resultado vigente intacto. Una autorización ya usada no se repite.
  4. `relectura-v1.md` (corta, con esquema cerrado, sin ejemplos), la línea en `EXTERNAL_PROMPT_VERSIONS`, su sección en `revision-instrucciones.md` y los tests de instrucciones.
- **Archivos:** `evaluon/second_pass/request.py`, `evaluon/second_pass/answer.py`, `evaluon/second_pass/run.py`, `evaluon/assessment/prompts/relectura-v1.md`, `evaluon/settings.py` (solo `EXTERNAL_PROMPT_VERSIONS`), `specs/030-segunda-pasada-externa/revision-instrucciones.md`, `tests/test_instrucciones_revisadas.py`, `tests/test_instrucciones_largo.py`, `tests/second_pass/test_request.py`, `tests/second_pass/test_answer.py`, `tests/second_pass/test_run.py`.
- **Verificación:** `tests/second_pass` con `FakeExternal`, sin red. Una respuesta con una cita que no está en los archivos enviados: la cita se descarta, el punto lo dice y el resultado vigente del punto es el mismo antes y después (REQ-218); «Cumple» sin cita ubicada se guarda «No determinado»; un requisito que remite a otra subcláusula lleva su texto en el pedido (REQ-219); los documentos de cada pedido registrado son exactamente los de la lista autorizada (REQ-216); un envío que pasaría el tope queda `bloqueado` con motivo `tope`, sin texto, y las propuestas lo dicen (REQ-220); el costo de cada propuesta es el del hecho. Los tests de instrucciones y de largo (ADR-0070).
- **No tocar:** la puerta, el libro, la clasificación, las pantallas.

### T-430 · Servicio con salida a internet y su archivo de compose

- **Requisitos:** REQ-216, REQ-221
- **Qué hay que hacer:** el comando `procesar_segunda_pasada` (como `procesar_portal`: toma solo los pedidos de `SECOND_PASS_JOB_KINDS`, pasa a «interrumpido» los suyos que quedaron en curso al arrancar, espera `WORKER_POLL_SECONDS` con la cola vacía, termina con `--hasta-vaciar`; con la etapa apagada no toma ninguno) y `docker-compose.segunda-pasada.yml` (ADR-0099): servicio `segunda_pasada_worker`, misma imagen, en `internal` y `egress`, con la clave solo en su entorno desde un archivo fuera del repositorio, y los interruptores externos también en `app` (sin la clave). Verifica cómo `docker compose` interpola la ruta del archivo de entorno; si no sirve, usa `--env-file` aparte y lo deja escrito en el archivo.
- **Archivos:** `evaluon/second_pass/management/commands/procesar_segunda_pasada.py`, `docker-compose.segunda-pasada.yml`, `tests/second_pass/test_command.py`, `tests/second_pass/test_network_overlay.py`.
- **Verificación:** `tests/second_pass/test_command.py` (toma un pedido `second_pass`, no toma los demás, el `worker` no toma los suyos, interrumpido al arrancar, apagada no toma). `tests/second_pass/test_network_overlay.py` lee el compose combinado: la clave aparece en un solo servicio y `egress` lo usan solo `portal_worker` y `segunda_pasada_worker`; `app` y `worker` sin clave y sin `egress`. `docker compose config` con los dos archivos es válido. Verificación plena: toca seguridad.
- **No tocar:** `docker-compose.yml`, `docker-compose.externo.yml`, `.env.example` (los cambió T-423), `client.py`, `tests/portal/test_network.py`.

### T-431 · Pantalla «Segunda lectura»

- **Requisitos:** REQ-215, REQ-216, REQ-217, REQ-220, REQ-221
- **Qué hay que hacer:** la pestaña «Segunda lectura» como la aprobó el responsable en la maqueta, sin JavaScript (ADR-0076): cuenta de puntos (la de `por_hacer`), el botón «Ver qué saldría» (evaluador), la espera con el avance, la lista por oferta con casillas solo para quitar y los archivos que no salen con su motivo llano, los puntos, el destino, el modelo, el costo estimado, el gasto y el tope, el botón único «Autorizar el envío», el aviso de tope superado y de lista cambiada, el avance del envío y el resumen. El operador y el rol de lectura ven la cuenta y que la autoriza un evaluador, sin botones. Apagada la función, la pestaña no se dibuja y las rutas responden que no existen. Toda la lógica está en los servicios de T-427: la vista traduce y llama. Lo visual lleva verificación liviana; el reparto de quién puede qué, plena.
- **Archivos:** `evaluon/second_pass/views_authorize.py`, `evaluon/second_pass/urls_authorize.py`, `evaluon/templates/second_pass/` (plantillas nuevas), `evaluon/journey/sections/s4.py` y el módulo de tema que corresponda en `evaluon/journey/temas/` para registrar la pestaña, los estilos que la maqueta pida en el archivo de estilos existente, `tests/second_pass/test_views_authorize.py`.
- **Verificación:** `tests/second_pass` y `tests/journey` (las pestañas y el menú siguen igual). Operador y lectura ven sin botones; evaluador autoriza; con la función apagada, 404 y sin pestaña. El Coordinador abre cada estado de la maqueta en la aplicación y lo compara con ella antes de integrar, empezando por la cuenta frente a la del Cuadro de cumplimiento.
- **No tocar:** `_par.html`, el Cuadro, `por_hacer.py`, los servicios de T-427.

### T-432 · Propuesta externa en el punto

- **Requisitos:** REQ-218, REQ-221
- **Qué hay que hacer:** `decide.py` (aceptar y rechazar; rol de evaluador; aceptar llama a `review.decide` con «corregir», el resultado propuesto y una nota «Propuesta externa N» con el fundamento y la cita; no ofrece aceptar una propuesta «No aplica» ni una «No determinado» —ver duda 2 del plan—; guarda `second_pass_decision` y el hecho `second_pass_decide`; un resultado más nuevo del par rechaza con el mensaje de siempre). `views_proposal.py` y `urls_proposal.py` para las dos acciones. El bloque «Segunda lectura con un modelo externo (propuesta)» en `journey/_par.html` y su plantilla, con el origen, el resultado, el fundamento, las citas (archivo y página), las citas descartadas y el aviso de «sin cita que se pueda comprobar», junto a la opinión local sin cambios. Se ve en el panel del Cuadro y en la página del punto; se revisa en las demás pantallas donde se muestra un punto (ficha de «Por hacer», propuesta del sistema, observaciones) y, donde el bloque no entra, se dice. Apagada la función, el bloque no se dibuja.
- **Archivos:** `evaluon/second_pass/decide.py`, `evaluon/second_pass/views_proposal.py`, `evaluon/second_pass/urls_proposal.py`, `evaluon/templates/second_pass/_propuesta.html`, `evaluon/templates/journey/_par.html`, `tests/second_pass/test_decide.py`, `tests/second_pass/test_views_proposal.py`.
- **Verificación:** `tests/second_pass` y `tests/journey`, `tests/assessment` (las decisiones y los resultados no cambian). El resultado vigente del punto es el mismo antes y después de recibir la propuesta, hasta que la Comisión acepta; aceptar crea una corrección con su nota y su hecho; rechazar solo se registra; un operador no decide; una propuesta con cita descartada lo dice; apagada la función el panel del punto es idéntico al de hoy. El Coordinador revisa el panel en el Cuadro y en las otras pantallas donde aparece el punto.
- **No tocar:** el Cuadro más allá del panel, `por_hacer.py`, `opinion.py`, los servicios de T-427 y T-428.

### T-433 · Prueba de punta a punta y de apagado

- **Requisitos:** REQ-216, REQ-218, REQ-221
- **Qué hay que hacer:** pruebas que recorren todo con el doble del proveedor: ver qué saldría, quitar un archivo, autorizar, correr el servicio, recibir, aceptar y rechazar. Sin autorizar, 0 hechos `external_request`. Los archivos enviados son los de la lista menos los quitados. Con `EXTERNAL_STAGE_RELECTURA=local`: sin pestaña, sin bloque, rutas inexistentes, el servicio no toma pedidos y una evaluación del caso chico da los mismos resultados que sin la feature. Solo `second_pass/` usa la etapa `relectura` y solo `guard.py` llama a `from_guard`.
- **Archivos:** `tests/second_pass/test_flujo.py`, `tests/second_pass/test_apagado.py`, `tests/second_pass/test_arquitectura.py`.
- **Verificación:** `tests/second_pass`, `tests/ai`, `tests/portal` (red) y `tests/assessment`. La suite completa la corre el Coordinador una vez, sobre la rama combinada con main.
- **No tocar:** código de producto (si una prueba falla por un defecto, se informa a la tarea que corresponde).

### T-434 · Comando de medición y escáner independiente

- **Requisitos:** REQ-216, REQ-217, REQ-218, REQ-220
- **Qué hay que hacer:** `medir_relectura --procedimiento N [--respuestas ARCHIVO]` de solo lectura: lee las autorizaciones, las propuestas y los hechos `external_request` de la etapa y cuenta (1) puntos bien resueltos, sin determinar y en contra, contra un archivo de respuestas conocidas que se pasa por parámetro (queda fuera del repositorio); (2) citas mostradas y cuántas son texto literal de un archivo enviado, por nivel de ubicación; (3) archivos que salieron fuera de la lista autorizada o de clase no permitida o de tipo hoja de compliance o sugerido, con una implementación **independiente** de `guard.py` (no lo importa); (4) costo real contra estimado por oferta y por procedimiento, y duración. Imprime solo cifras y claves, nunca el texto de un documento.
- **Archivos:** `evaluon/second_pass/management/commands/medir_relectura.py`, `tests/second_pass/test_medir_relectura.py`.
- **Verificación:** `tests/second_pass/test_medir_relectura.py` con un envío armado a mano que sí cumple y otro con un archivo fuera de la lista, uno de clase `tributario` y una cita que no está en el archivo: el escáner los cuenta; el informe no trae texto de documentos.
- **No tocar:** `guard.py`, el libro, los servicios.

### T-435 · Caso inventado con archivos plantados

- **Requisitos:** REQ-215, REQ-217
- **Qué hay que hacer:** completar el caso inventado y público (el que ya usa la feature 028 para su corte vertical) con una oferta que traiga puntos sin determinar por lectura y los archivos plantados de la spec: una hoja de compliance, un informe de consultas (sugerido como compliance), un documento tributario, uno previsional, uno de sanciones y uno de identidad de una persona, todos inventados con la misma forma y variedad que los reales (un escaneo, un PDF con texto, un archivo largo con una constancia en el medio). Más un archivo de «respuestas conocidas» inventado y la lista de lo que debe y no debe salir. Sin ningún dato real.
- **Archivos:** los del caso inventado público (ubicación que indica el Coordinador en el encargo; en `corpus/casos/` o `tests/fixtures/`), `tests/second_pass/test_caso_inventado.py`.
- **Verificación:** `tests/second_pass/test_caso_inventado.py` con el doble del motor local: `plan.py` deja los plantados en «no sale» con su motivo y deja salir el resto; el caso tiene puntos de causa de lectura y de las demás causas.
- **No tocar:** ningún caso real, ninguna ruta de producto.

### T-436 · Corte vertical con el caso inventado y calibración

- **Requisitos:** REQ-215, REQ-216, REQ-217, REQ-218, REQ-219, REQ-220
- **Qué hay que hacer:** medición (testeador evaluador, con el Coordinador). **Antes de empezar**, el responsable carga una clave nueva en el archivo del servicio y el Coordinador comprueba que la GPU esté enchufada y que no corra otra medición. Con el caso de T-435, en una instancia con `docker-compose.segunda-pasada.yml`, por la pantalla y de punta a punta: ver qué saldría, quitar un archivo, autorizar, recibir, aceptar y rechazar. Umbrales escritos antes: ningún archivo de las cuatro clases clasificado `otro`; ningún archivo excluido en ningún pedido (`medir_relectura`); el 100 % de las citas mostradas es texto literal; estimado entre 1,0 y 1,5 veces el costo real; la clasificación del caso en menos de 20 minutos; la segunda pasada de tres ofertas en menos de 10 minutos. Con el costo real se calibra `EXTERNAL_OUTPUT_TOKENS_ESTIMATE` (una ronda de ajuste en una sola tarea de corrección si hace falta; dos como máximo). El informe registra el commit medido y el final.
- **Archivos:** `specs/030-segunda-pasada-externa/verificacion/T-436.md`; el valor calibrado, si cambia, entra por una tarea de corrección que toca solo `evaluon/settings.py`, `docker-compose.yml`, `docker-compose.externo.yml` y `.env.example` (nunca en paralelo con otra tarea que los toque).
- **Verificación:** el informe con las cifras de `medir_relectura` contra los umbrales. Lo que no llega pasa, con su impacto, a la lista de revisión con el primer producto, salvo un archivo excluido que salga o un resultado vigente que cambie: eso frena.
- **No tocar:** el caso real.

### T-437 · Medición con el caso real

- **Requisitos:** REQ-215, REQ-216, REQ-217, REQ-218, REQ-219, REQ-220
- **Qué hay que hacer:** después de que el responsable vea el resultado del corte vertical. Sobre los 10 puntos pendientes del caso real, por la pantalla, con un usuario con rol de evaluador: ver qué saldría (el responsable o el Coordinador revisan la lista, sin copiar nada a documentos del repositorio), autorizar y medir con `medir_relectura` y las respuestas conocidas que están fuera del repositorio. Criterio de la spec, escrito antes: resolver bien al menos 4; el 100 % de las citas mostradas es texto literal; ningún archivo excluido sale; costo de hasta 2 USD. Las propuestas contrarias a la respuesta conocida se cuentan y se informan (no frenan). Antes de proponer un ajuste, un guion de solo lectura sobre las propuestas guardadas con el conteo de puntos por causa (ADR-0095); la ronda 2 puede probar la duda 3 del plan solo con la aprobación del responsable. Informe con cifras y claves, nunca texto de documentos.
- **Archivos:** `specs/030-segunda-pasada-externa/verificacion/T-437.md`.
- **Verificación:** las cifras contra el criterio numérico de la spec. Dos rondas como máximo (ADR-0025).
- **No tocar:** el código, salvo por una tarea de corrección aparte en la ronda 2.

### T-438 · Auditoría de fallas y exposición de datos

- **Requisitos:** REQ-216, REQ-217, REQ-220, REQ-221
- **Qué hay que hacer:** el `auditor` revisa solo errores y fallas funcionales y que no se expongan datos (P4), una vez, con la suite completa corrida sobre main. Recibe solo la ruta de la feature y el rango de commits. Foco: un camino por el que algo salga sin autorización o con un archivo excluido; la clave en algún registro, plantilla o error; el resultado vigente que cambia sin una decisión; la función apagada que deja algo visible.
- **Archivos:** `docs/auditorias/030-dictamen.md`.
- **Verificación:** sin hallazgos que impidan funcionar o expongan datos.
- **No tocar:** el código.

### T-439 · Despliegue en el piloto y runbook

- **Requisitos:** REQ-216, REQ-221
- **Qué hay que hacer:** el `implementador` deja el runbook y hace el despliegue con la aprobación del responsable (P11): los dos archivos de compose, dónde y cómo carga el responsable la clave (archivo fuera del repositorio, fecha de vencimiento, cómo renovarla y cómo revocarla), cómo se enciende la función (`EXTERNAL_ENABLED`, `EXTERNAL_STAGE_RELECTURA=externo`), cómo se comprueba que solo el servicio nuevo tiene clave y salida, cómo se ve el gasto (`gasto_externo`), cómo se apaga y qué pasa con lo ya registrado, y el entorno levantado desde cero. La suite completa corre sobre main antes de desplegar.
- **Archivos:** `specs/030-segunda-pasada-externa/runbook.md`.
- **Verificación:** el entorno se levanta desde cero con el runbook; con la función apagada el piloto funciona igual que antes; el responsable aprueba el despliegue.
- **No tocar:** el código de producto.

### Cómo se cerró el lote (2026-12-08)

- T-435 y T-436 (caso inventado y corte vertical) no se hicieron: el responsable decidió ese día medir directo con el caso real («el caso inventado no agrega nada, es un invento, con el caso real alcanza por ahora»). Quedan bloqueadas por esa decisión (ADR-0103).
- T-437: la medición con el caso real está en `verificacion/T-437.md`.
- T-430, T-431 y T-432 tuvieron una sola verificación conjunta (`verificacion/T-430-T-431-T-432.md`), y T-433 reunió la prueba de punta a punta y las correcciones.
- T-439: desplegado en el piloto el 2026-12-08 con la función encendida, según `docs/runbook-segunda-pasada.md`. La clave cargada vence el 2026-12-09: sin una nueva, el servicio queda esperando y nada sale.
- T-438 (auditoría de fallas) queda pendiente.
