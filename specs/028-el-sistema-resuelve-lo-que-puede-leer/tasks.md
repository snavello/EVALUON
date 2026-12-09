# Tareas 028 · El sistema resuelve lo que puede leer

Plan: `specs/028-el-sistema-resuelve-lo-que-puede-leer/plan.md` (aprobado por adelantado por el responsable el 2026-12-06; tareas revisadas por el Coordinador)

Despliegue: pendiente

> El tablero (`docs/tablero.md`) se genera de este archivo. Al aprobarse el despliegue, la línea de arriba pasa a `Despliegue: aprobado AAAA-MM-DD`.

Estados: pendiente · en curso · en verificación · terminada · bloqueada

Dos tareas que no dependen entre sí y no comparten archivos se pueden hacer en paralelo.

**Ritmo (ADR-0024, ADR-0025, ADR-0012, ADR-0014).** Carril completo. Las ramas de tarea no tocan este archivo ni el tablero. Cada desarrollador corre los tests de su área y la suite completa una vez al final; el testeador evaluador deja `specs/028-el-sistema-resuelve-lo-que-puede-leer/verificacion/T-NNN.md`. Una sola medición a la vez en la GPU; una medición por lote; dos rondas de ajuste como máximo. Verificación plena en todas las tareas de esta feature, salvo donde se indica otra cosa.

**Definiciones compartidas (decididas por escrito antes de paralelizar).**

- **Clase del requisito.** `Requirement.applicability`: `todos` (por omisión), `condicional`, `posterior`, `administracion`. `Requirement.depends_on`: texto literal del pliego, vacío salvo en `condicional`. Las dos las crea T-386 y las usan T-388, T-389, T-393, T-394.
- **Motivo nuevo.** `Doubt.NO_SE_PUDO_EVALUAR` (`no_se_pudo_evaluar`). Propósitos nuevos de `Step`: `condicion`, `ausencia`, `rev_ausencia`. Pasada nueva de la propuesta: `PassName.CLASIFICACION`. Todo lo crea T-386.
- **«No aplica».** Se guarda como hoy: `outcome = cumple` y `facts.aplica = false`; `not_applicable.py` es la única definición de su texto y su cuenta. La regla nueva es `condicion_no_se_da`.
- **Claves nuevas de `Result.facts`.** `condicion_verificada`, `ausencia`, `cuenta`, `no_se_pudo_evaluar`, `lectura`. Su forma está en el plan, «Flujo de IA».
- **Instrucciones.** Las crea T-387: `condicion-v1`, `ausencia-v1`, `ausencia-revision-v1` (en `evaluon/assessment/prompts/`) y `matriz-clasificacion-v1` (en `evaluon/tenders/prompts/`). Ninguna instrucción vigente se edita. Largos: ADR-0070.
- **Reglas.** `ASSESSMENT_RULES_VERSION` pasa a `reglas-v18` en T-386. Orden de `rules.py` después de la 028: forma de garantía, condición, presentación física, externo, técnico, no se pudo leer, cuentas, Portal, ausencia.
- **Archivos que son un cuello de botella.** `services/evaluate.py` y `combine.py` los tocan T-392, T-393, T-394, T-395 y T-396, en ese orden y de a uno (por eso se encadenan). `rules.py` y `prompting.py`: T-391, T-394, T-395, en ese orden. `settings.py`: solo T-386 y T-387, en ese orden. Los archivos de `journey/` y las plantillas que también toca la 027 (T-382, T-383): solo T-397, después de la 027.
- **Línea de base.** T-385 se corre con el código de `main` más T-384. Ninguna tarea de código de la evaluación o de la matriz se integra a la rama de integración hasta que T-385 termine; se puede desarrollar en su rama mientras tanto.

**Avisos del Coordinador para las tareas que siguen (2026-12-06).**

- **Orden de los campos de las instrucciones nuevas (T-387).** El veredicto va al final: `ausencia-v1` devuelve `motivo`, `cita`, `por_defecto`; `ausencia-revision-v1` devuelve `citas`, `contradice`, `explicacion`; `matriz-clasificacion-v1` devuelve un objeto por alias (`F1`, `F2`…) con `motivo`, `depende_de`, `clase`. T-388, T-394 y T-395 escriben sus esquemas en ese orden; T-388 quita la excepción de `clasificacion` en `tests/tenders/test_esqueleto_salida.py`.
- **El silencio de la oferta en la condición (T-394).** `condicion-v1` responde `no_consta` cuando los documentos no mencionan la condición y exige cita para `si` y para `no`: que la condición no se da por el silencio de toda la oferta lo decide el código, no el modelo.
- **«No se pudo evaluar» en las pantallas y en la medición (T-397 y la tarea de medición).** T-392 dejó la explicación en `combine.NOT_EVALUATED_NOTE`, fuera de `combine.NO_REASON`: T-397 agrega su frase llana en `journey/opinion.py` (`PLAIN_NO_REASON`), el nombre propio «No se pudo evaluar» en `journey/por_hacer.py` y la acción de volver a evaluar esos puntos. `assessment/evaluation.py` (`MOTIVES`) no conoce el motivo nuevo: se agrega antes de la medición del lote.
- **Cuatro definiciones derivadas de las instrucciones (D-81 a D-84)** quedaron pendientes de confirmación del responsable en `revision-instrucciones.md`. No frenan el desarrollo.
- **Todo paso nuevo que llama al modelo atrapa la falta de respuesta (T-394, T-395).** Desde T-392, un pedido que no responde levanta `RequestUnanswered` después de reintentar. Los pasos nuevos (la condición, la ausencia y su revisión) tienen que atraparla y dejar el resultado anterior del punto: si no, una falla ahí vuelve a cortar la oferta entera. Y nunca dejan salir «cumple» ni «no aplica» por un pedido que no respondió.
- **Los esquemas reales de las instrucciones nuevas (T-388, T-394, T-395).** Los topes de largo de los campos de texto libre quedaron en `FREE_TEXT_LIMITS_028` de `tests/test_instrucciones_largo.py`, contra un esquema de prueba. Cada tarea que escribe el esquema real apunta `SIMPLIFIED_SCHEMAS` a ese esquema en el mismo commit.
- **La pregunta por defecto del punto que no se pudo evaluar (T-397)** todavía dice «el pedido al modelo no respondió»: se pasa a lenguaje llano con el resto de la pantalla.
- **Ubicación de citas (T-390, enmienda del ADR-0090).** El nivel que tolera el escaneo no usa una comparación aproximada: pliega una lista cerrada de confusiones de lectura dentro de una palabra y exige coincidencia exacta. Ninguna palabra agregada, quitada o cambiada, y los números iguales.
- **Línea de base (T-385), completa.** Está en `verificacion/T-385.md`. Evaluación del caso-00: 45 de 48 respuestas ubicadas, 50,0 % sin determinar (22 de 44), 0 erradas, 0 citas no literales, 113 minutos. Matriz del caso-00: 42 de 42 encontrados contando lo que está a revisión (39 de 42 sin eso). Matriz del caso-06: 35 de 35 (34 de 35 sin eso), 90 de 90 citas literales, y 0 de 3 filas de circular con su cambio (hallazgo anterior a la 028: la circular quedó con una página sin leer; va a la lista de la carga limpia del piloto).
- **Las cifras de una cuenta se identifican por su rótulo (T-391, enmienda del ADR-0091).** Un importe o un plazo entra a una cuenta solo si lleva en su misma oración o renglón un rótulo de una lista cerrada que dice qué es; nunca por descarte. Sin rótulo no se calcula y el punto dice cuál cifra falta. Si la lectura ya concluyó y el código no puede hacer la cuenta, el resultado de la lectura no cambia y queda `facts.cuenta` con `resultado = no_se_calculo`; salvo cuando los únicos importes del texto son premio, cuota u otro concepto, que pasa a sin determinar. Decisión del Coordinador, a la vista para que el responsable la pueda objetar: la alternativa era pasar todos esos puntos a sin determinar.
- **Ubicación de citas, segunda enmienda del ADR-0090 (T-390).** Se sacó la equivalencia entre `l` e `i` cuando las dos son letras (igualaba palabras reales de sentido distinto: 60 pares medidos). Una cita que empieza o termina en una cifra no se ubica dentro de un número más largo, en ningún nivel.
- **El nombre de la clase y dónde queda lo que propuso el sistema (T-388, T-389).** Los cuatro nombres salen de `Applicability` («Posterior a la adjudicación», no «Posterior a la oferta»). La clasificación propuesta queda en `Requirement.proposed["clase"]` (`motivo`, `origen`, `paso`, `modelo`, `anomalias`).
- **Cómo correr tests de varias carpetas.** Las rutas que se le pasan a pytest van agrupadas por carpeta: con carpetas intercaladas se pierden fixtures de `conftest.py` y aparecen errores falsos «fixture not found». Y todo encargo dice que se corran las carpetas enteras del área, no solo el archivo nuevo.
- **Carpeta temporal compartida.** Cada agente trabaja en una subcarpeta propia: dos verificaciones se pisaron archivos de alteraciones.
- **Los plazos en días quedaron apagados (T-391, segunda enmienda del ADR-0091).** Después de dos rondas la regla seguía concluyendo con un plazo de otra cosa («entrega de muestras dentro de 5 días» frente al plazo de entrega de los bienes). `calculations.ACTIVE_TYPES` deja activos el porcentaje de la garantía y el tope del pagaré; los plazos se evalúan con la lectura, como en la línea de base, y pasan a la lista de revisión de abajo. Decisión del Coordinador según el ritmo acordado (ADR-0024 y ADR-0025), a la vista para que el responsable la pueda objetar: recorta parte del alcance inicial de REQ-210.
- **El veto del cumplimiento por ausencia se reforzó (T-395, enmienda del ADR-0089).** Un requisito se cumple por ausencia solo si prohíbe algo o dice qué se entiende cuando la oferta calla; si obliga al oferente a hacer, presentar, cotizar, declarar o acreditar algo, el código lo excluye aunque el modelo lo proponga. La cita de la propuesta necesita al menos tres palabras. Cuando la revisión encuentra un texto que contradice, el punto queda sin determinar con esa cita a la vista: nunca «no cumple».
- **El nombre por la causa en tres casos nuevos (T-397, aplica el ADR-0083).** Un punto sin dato se llama «Evidencia insuficiente en la oferta», y no «No encontrado en la oferta», cuando la pantalla muestra un texto o una cifra que el sistema sí encontró: la ausencia que la revisión contradijo, la condición que no se pudo saber con texto de la oferta sobre ella, y la cuenta que no se pudo hacer con una cifra de la oferta. Decisión del Coordinador, a la vista para que el responsable la pueda objetar.
- **Con lectura incompleta, ni el «no» con cita da «No aplica» (T-394).** El plan lo exigía solo cuando el «No aplica» sale del silencio de la oferta; quedó lo más estricto, que es lo que hacía la regla anterior. Es parte de lo que resolvería la enmienda de P3 (ADR-0086).
- **Todo encargo que cambia qué se muestra o cómo se nombra corre también `tests/journey`.** T-394 corrió solo `tests/assessment` (así lo decía su encargo) y un test de pantallas quedó en rojo hasta la integración. Y la imagen de un proyecto de pruebas se arma con el código del momento en que se crea: las corridas montan `evaluon/` de la copia de trabajo.
- **Entorno de medición.** La línea de base (T-385) se toma en el entorno `evaluon-m028`, cargado de cero con las páginas guardadas del Portal y los archivos del caso; su runbook queda fuera del repositorio hasta la carga limpia del piloto (ADR-0085).

| ID | Tarea | Requisitos | Depende de | Estado |
|---|---|---|---|---|
| T-384 | La herramienta de medición lee las respuestas conocidas por cláusula y por oferente y dice cuántas no pudo ubicar | REQ-212 | — | terminada |
| T-385 | Tomar la línea de base: una corrida de la herramienta con el código actual sobre el caso-00 (Coordinador) | REQ-212 | T-384 | terminada |
| T-386 | Esquema y configuración compartida: clase del requisito, motivo «no se pudo evaluar», propósitos y pasada nuevos, versión de reglas y parámetros | REQ-206, REQ-211 | — | terminada |
| T-387 | Las cuatro instrucciones nuevas con su versión, su tabla de decisiones y su huella | REQ-205, REQ-206, REQ-207 | T-386 | terminada |
| T-388 | La propuesta de la matriz clasifica cada requisito y guarda la clase | REQ-206 | T-386, T-387 | terminada |
| T-389 | La Comisión ve y corrige la clase en la matriz y la valida con el resto | REQ-206 | T-386 | terminada |
| T-390 | Ubicar las citas con comparación tolerante, largo mínimo y unicidad | REQ-209 | T-386 | terminada |
| T-391 | Las cuentas las hace el código: garantía sobre el total, tope en módulos del pagaré y plazos en días | REQ-210 | T-386 | terminada |
| T-392 | Un pedido que no responde se reintenta y deja solo ese punto sin determinar | REQ-211 | T-386 | terminada |
| T-393 | La evaluación no pide los requisitos posteriores a la adjudicación ni los de la Administración | REQ-206 | T-386, T-392 | terminada |
| T-394 | «No aplica» fundado para toda cláusula condicional | REQ-205 | T-387, T-391, T-393 | terminada |
| T-395 | El cumplimiento por ausencia lo propone el modelo y lo confirma una revisión | REQ-207 | T-387, T-394 | terminada |
| T-396 | Página ilegible: aviso por punto y alcance por tipo de documento (parte a, sin enmienda) | REQ-208 | T-395 | terminada |
| T-397 | Las pantallas muestran la cuenta, el «No aplica» fundado, la ausencia y el aviso por punto (segunda parte de las pantallas) | REQ-205, REQ-206, REQ-207, REQ-208, REQ-210, REQ-211 | T-408, T-391, T-394, T-395, T-396, T-382, T-383 | terminada |
| T-398 | El caso chico inventado del corte vertical, con el resultado esperado de cada situación escrito antes | REQ-205, REQ-207, REQ-208, REQ-209, REQ-210, REQ-211, REQ-212 | T-384 | terminada |
| T-399 | Corte vertical: correr el caso inventado de punta a punta con el modelo local | REQ-205, REQ-207, REQ-208, REQ-209, REQ-210, REQ-211 | T-385, T-388, T-390, T-397, T-398, T-409, T-410, T-411, T-412 | bloqueada |
| T-400 | Medir el lote A contra las 48 respuestas conocidas del caso-00 (medición base del lote) | REQ-205, REQ-206, REQ-207, REQ-208, REQ-209, REQ-210, REQ-211, REQ-212 | T-399 | terminada |
| T-401 | Corregir los hallazgos de T-400 en una sola tarea (ronda 1) | REQ-205, REQ-206, REQ-207, REQ-208, REQ-209, REQ-210, REQ-211 | T-400 | terminada |
| T-402 | Medir de nuevo el lote A (ronda 1) | REQ-205, REQ-206, REQ-207, REQ-208, REQ-209, REQ-210, REQ-211 | T-401 | terminada |
| T-403 | Solo si T-402 no llegó a un umbral: corregir (ronda 2, la última) | REQ-205, REQ-206, REQ-207, REQ-208, REQ-209, REQ-210, REQ-211 | T-402 | terminada |
| T-404 | Solo si hubo T-403: medir de nuevo (ronda 2, la última) | REQ-205, REQ-206, REQ-207, REQ-208, REQ-209, REQ-210, REQ-211 | T-403 | terminada |
| T-405 | Página ilegible: la lectura completa pasa a ser la de los documentos que pueden responder el requisito (parte b) | REQ-208 | T-402, aprobación del ADR-0086 | bloqueada |
| T-406 | Medir el lote B (parte b de REQ-208) | REQ-208 | T-405 | bloqueada |
| T-407 | La herramienta de medición ubica el ancla contenida en la cita y mide la evaluación guardada, punto por punto, sin volver a evaluar (hallazgos de la línea de base) | REQ-212 | T-384 | terminada |
| T-408 | Las pantallas muestran «No se pudo evaluar» con su nombre y su acción, la clase del requisito y su cambio en el historial, y cuentan los mismos puntos en todas (primera parte de las pantallas) | REQ-206, REQ-211 | T-389, T-392, T-393 | terminada |
| T-409 | Las consultas externas pendientes y las preguntas abiertas cuentan solo los requisitos que se evalúan en la versión vigente de la matriz | REQ-206 | T-393 | terminada |
| T-410 | El caso inventado se alinea con lo decidido en el desarrollo, antes de correr el modelo, y la medición informa situación por situación | REQ-212 | T-398, T-391, T-394 | terminada |
| T-411 | La regla de la condición: la cita que prueba que la condición no se da no cuenta como tema mostrado, y la condición que no se pudo saber lo dice aunque la lectura tenga citas (ajustes del ensayo) | REQ-205 | T-394, T-410 | terminada |
| T-412 | Cumple con aviso cuando lo único que falta es ver la firma, y esos puntos no entran en la confirmación en bloque | REQ-213 | T-391, T-394 | terminada |
| T-413 | Las pantallas dicen que la firma hay que mirarla en el original, con el enlace | REQ-213 | T-412, T-397 | terminada |
| T-414 | La parte del requisito que el pliego impone y la oferta, leída completa, no contradice se da por cumplida | REQ-214 | T-401 | terminada |
| T-415 | Segunda vuelta de ajustes tras la medición: partes impuestas con el comentario del modelo, porcentaje en el nombre del apartado, criterio del IVA con formas fuertes cerradas, rescate de la coincidencia del total y del renglón | REQ-214, REQ-062 | T-414 | terminada |
| T-416 | El comentario libre del modelo deja de ser filtro de las partes impuestas: decide la revisión dirigida, con un veto cerrado (vuelta extra, excepción de ADR-0024 aprobada por el responsable) | REQ-214, REQ-062 | T-415 | terminada |
| T-417 | La parte «deberán incluir IVA» llega a la revisión dirigida cuando la oferta se leyó en grupos o el comentario termina en punto (dos defectos hallados con los datos reales) | REQ-214, REQ-062 | T-416 | terminada |
| T-418 | Cumple con aviso cuando el contraste solo objeta que la firma no se puede comprobar: instrucción `contraste-v6` con campos cerrados | REQ-213 | T-412 | terminada |
| T-420 | «No aplica» cuando el Portal muestra que la condición no se da, aunque la lectura haya citado un texto sin concluir (ADR-0098, decisión del responsable del 2026-12-08) | REQ-205 | T-411 | terminada |
| T-421 | Las pantallas nombran por su causa los puntos sin dato y muestran el motivo guardado: tres frases aprobadas por el responsable (carril liviano) | REQ-222 | T-397 | terminada |
| T-422 | En las listas de «Por hacer», cada punto en su recuadro, con su número de orden grande y foco en el que se mira (carril liviano) | REQ-223 | T-421 | terminada |
| T-440 | Los puntos con una conclusión sin corroborar se muestran como «probablemente cumple» o «probablemente no cumple», en todas las pantallas y en la propuesta externa (carril liviano) | REQ-224 | T-421 | terminada |

**Qué tareas se pueden hacer a la vez** (no dependen entre sí y no comparten archivos):

- Al empezar: T-384, T-386.
- Con T-384 terminada: T-398 (sola, archivos nuevos). Mientras tanto T-385 la corre el Coordinador.
- Con T-386 terminada: T-387, T-389, T-390, T-391, T-392, las cinco a la vez. T-388 empieza con T-387.
- T-393 con T-392; T-394 con T-387, T-391 y T-393; T-395 con T-394; T-396 con T-395: una a la vez, porque comparten `evaluate.py` y `combine.py`. Corren en paralelo con T-388, T-389 y T-390.
- T-397 solo después de todas las anteriores y de la 027.

## Detalle

### T-384 · La herramienta de medición lee las respuestas conocidas por cláusula y por oferente

- **Requisitos:** REQ-212
- **Nivel:** plena (mide la evaluación y decide qué se acepta).
- **Qué hay que hacer:** el módulo `known_answers.py` y las tres opciones nuevas del comando. Lee el archivo convertido (lista `respuestas` con `oferente`, `clausula`, `ancla`, `resultado`; lista `oferentes` con `id` y `total_ofertado`). Ubica la oferta por el total del Portal y el requisito por la clave del tramo del pliego (`Segment.key`; igual o con `review.in_group`) y el comienzo de la cita (`ancla`, sin acentos ni mayúsculas, espacios colapsados); sin coincidencia o con más de una, no ubica y no adivina. Dice cuántas respuestas no pudo ubicar y por qué motivo, sin texto de las ofertas. Con las ubicadas, evalúa con `evaluation.run_evaluation`, arma `evaluation.observed_cells`, compara con `evaluation.cell_accuracy` y escribe la corrida con: sin determinado sobre las respuestas que no esperan informe técnico ni consulta externa (y la misma cuenta sobre todos los puntos del procedimiento, al lado); erradas; «No aplica» donde la respuesta conocida es «cumple» o «no cumple»; «Cumple» por ausencia (`facts.regla = cumple_por_ausencia`) donde no es «cumple»; citas de la oferta cuyo texto no es el recorte del archivo (`reading.canonical_text[char_start:char_end]`); segundos totales. Con `--contra CARPETA`, la lista de «Cumple» y «No aplica» que no estaban en esa corrida, con su explicación y sus citas, para la lectura del Coordinador. La carpeta va a `--corridas`, fuera del repositorio. Opciones nuevas: `--respuestas`, `--procedimiento`, `--contra`; las demás del comando no cambian.
- **Archivos:** `evaluon/assessment/known_answers.py` (nuevo), `evaluon/assessment/management/commands/medir_evaluacion.py`, `tests/assessment/test_respuestas_conocidas.py` (nuevo), `tests/assessment/data/respuestas-inventadas.yaml` (nuevo).
- **Verificación:** `pytest tests/assessment/test_respuestas_conocidas.py`: con un procedimiento inventado y un archivo inventado de la misma forma, se ubican las respuestas buenas; un oferente cuyo total no coincide, una cláusula inexistente, un ancla que coincide con dos requisitos y un ancla que no coincide con ninguno quedan «no ubicadas» con su motivo y el conteo es el correcto; ninguna respuesta se ubica por número de fila ni de oferta (el test cambia la numeración y el resultado no cambia); una cita alterada en la base se detecta como no literal. Corrida a mano sobre el caso chico, sin la GPU, con un doble del servicio de generación.
- **No tocar:** `evaluation.py` (se usa, no se cambia), las demás opciones de `medir_evaluacion`, `services/evaluate.py`, el esquema.

### T-385 · Tomar la línea de base (Coordinador)

- **Requisitos:** REQ-212
- **Nivel:** medición, no código.
- **Qué hay que hacer:** con el caso-00 cargado en el clon por los comandos que ya existen y la matriz propuesta y validada con el código de `main` (dudas del plan, punto 7), correr una vez `medir_evaluacion --respuestas` y `medir_matriz` (lista presente de los casos 00 y 06). Guardar la carpeta de la corrida fuera del repositorio. Escribir en `verificacion/T-385.md`, sin texto de ofertas: la fecha, el commit, cuántas respuestas se ubicaron y cuántas no, y las cifras de los umbrales 1, 2, 3 y 5, el tiempo total y la lista presente de la matriz. Cargar los procedimientos de la medición con una copia de seguridad de la base antes (ADR-0085). Comprobar que la GPU está enchufada y libre.
- **Archivos:** `specs/028-el-sistema-resuelve-lo-que-puede-leer/verificacion/T-385.md`.
- **Verificación:** el archivo existe, trae las cifras y el commit; la corrida es reproducible con el mismo comando.
- **No tocar:** código. Mientras no termine, no se integra T-386 ni ninguna tarea de código posterior en la rama de integración.

### T-386 · Esquema y configuración compartida

- **Requisitos:** REQ-206, REQ-211
- **Nivel:** plena (esquema).
- **Qué hay que hacer:** (1) `Requirement.applicability` (cuatro valores, por omisión `todos`, con su CHECK) y `Requirement.depends_on`; (2) `PassName.CLASIFICACION`; `Doubt.NO_SE_PUDO_EVALUAR`; `Purpose.CONDICION`, `AUSENCIA`, `REV_AUSENCIA`; con las restricciones de la base actualizadas; (3) `validation._copy` copia las dos columnas; (4) `settings.py`: `ASSESSMENT_RULES_VERSION = "reglas-v18"`, espera entre intentos de un pedido, cantidad de pedidos seguidos que cortan la oferta, largo mínimo de una cita tolerante, razón mínima, semillas, y los topes de los pasos nuevos; ninguno referencia todavía un archivo de instrucción (los agrega T-387). Una migración por aplicación (`tenders` 0012 y `assessment` 0006, o el número que siga). Comprobar con un test que agregar la columna a una base con una versión validada no dispara los triggers de la 0002.
- **Archivos:** `evaluon/tenders/models.py`, `evaluon/assessment/models.py`, `evaluon/tenders/migrations/0012_*.py` (nuevo), `evaluon/assessment/migrations/0006_*.py` (nuevo), `evaluon/tenders/services/validation.py` (solo `_copy`), `evaluon/settings.py`, `tests/tenders/test_clase_del_requisito.py` (nuevo), `tests/assessment/test_esquema_028.py` (nuevo).
- **Verificación:** `python manage.py makemigrations --check`; los tests de esquema (valor por omisión, valores inválidos rechazados, la versión validada con requisitos existentes sigue válida y legible, una versión nueva copia las dos columnas, el nuevo motivo y los nuevos propósitos se guardan y uno inventado se rechaza); la suite de `tests/tenders` y `tests/assessment`.
- **No tocar:** lógica de evaluación, de propuesta o de pantalla; ninguna instrucción.

### T-387 · Las cuatro instrucciones nuevas

- **Requisitos:** REQ-205, REQ-206, REQ-207
- **Nivel:** plena (instrucciones al modelo).
- **Qué hay que hacer:** escribir, desde la tabla de decisiones del plan y sin leer textos de casos, `condicion-v1`, `ausencia-v1`, `ausencia-revision-v1` y `matriz-clasificacion-v1`: definiciones y decisiones vigentes, sin ejemplos de casos, con el esqueleto de la salida del plan («Flujo de IA»). Registrar la versión de cada una en `settings.py` (`ASSESSMENT_PROMPT_VERSIONS` y `MATRIX_PROMPT_VERSIONS`), sumar sus huellas a `tests/fixtures/instrucciones.sha256`, registrarlas en `tests/test_instrucciones_largo.py` (tope: 50 líneas y 5.000 caracteres; descripciones de campo de 80 caracteres) y escribir su tabla oración por oración en `revision-instrucciones.md` de esta feature, con la lista `DERIVED` de `tests/test_instrucciones_revisadas.py` actualizada. Los esquemas de salida de las tres de la evaluación quedan como funciones de `prompting.py` que escribe T-394 y T-395; acá solo el esquema que el test de largo necesita, definido en el propio test.
- **Archivos:** `evaluon/assessment/prompts/condicion-v1.md`, `ausencia-v1.md`, `ausencia-revision-v1.md` (nuevos), `evaluon/tenders/prompts/matriz-clasificacion-v1.md` (nuevo), `evaluon/settings.py` (solo las versiones), `tests/fixtures/instrucciones.sha256`, `tests/test_instrucciones_largo.py`, `tests/test_instrucciones_revisadas.py`, `specs/028-el-sistema-resuelve-lo-que-puede-leer/revision-instrucciones.md` (nuevo).
- **Verificación:** `pytest tests/test_instrucciones_largo.py tests/test_instrucciones_revisadas.py`; la prueba de no calco (0 secuencias de seis palabras seguidas con los casos; se salta si `corpus/` no está montado); ninguna instrucción vigente cambió de huella.
- **No tocar:** las instrucciones publicadas, el código que las usa.

### T-388 · La propuesta de la matriz clasifica cada requisito

- **Requisitos:** REQ-206
- **Nivel:** plena (datos e instrucciones al modelo).
- **Qué hay que hacer:** el módulo `classification.py` con la pasada: lotes de filas formales y económicas firmes y sugeridas con su cita, su encabezado y su `opcion`; valida la salida (`depende_de` solo si es un tramo literal de la cita; una fila con `opcion` es `condicional` por regla; salida inválida o fila ausente, `todos` con anomalía) y registra cada pedido como `RunStep` de la pasada `clasificacion`. `run.py` la corre después del filtro y de la cadena externa, antes del respaldo normativo, y `_save` guarda `applicability` y `depends_on` y las copia en `proposed`. Las filas técnicas y las que entran por circular, por agregado manual o devueltas quedan `todos`. Las filas que el filtro descarta no cambian. `settings.py` ya tiene la versión (T-387); si la pasada se apaga con una variable, va en T-386.
- **Archivos:** `evaluon/tenders/proposal/classification.py` (nuevo), `evaluon/tenders/proposal/run.py`, `tests/tenders/test_clasificacion.py` (nuevo).
- **Verificación:** `pytest tests/tenders/test_clasificacion.py` con un pliego inventado y un servicio de generación doble: cada clase, una cita de `depende_de` que no es literal, una fila con `opcion`, salida inválida, un lote que se corta; el requisito queda con su clase y su `proposed`; el registro del pedido tiene instrucción, versión, parámetros, lo leído y lo respondido; la lista de requisitos y su numeración no cambian respecto de una propuesta sin la pasada (misma cantidad, mismas citas). Después de integrar, `medir_matriz` sobre la lista presente de los casos 00 y 06 no baja (se corre en T-400).
- **No tocar:** `extraction.py`, `filter.py`, `completeness.py`, las instrucciones vigentes, el esquema.

### T-389 · La Comisión ve y corrige la clase y la valida con el resto

- **Requisitos:** REQ-206
- **Nivel:** plena (datos de la matriz y decisiones de la Comisión).
- **Qué hay que hacer:** `review.correct` acepta `applicability` y `depends_on` (solo el evaluador; el cambio queda en el historial con antes y después y vuelve el requisito a propuesto, como cualquier corrección; `depends_on` solo si la clase es `condicional` y es un tramo literal de la cita); `review._snapshot` incluye las dos; `validation.validate` suma `by_applicability` al hecho `matrix_validation`; `matrix_page` muestra la clase de cada fila y, en la pantalla de la matriz del recorrido (`s2_matriz`), un filtro por clase y la acción de corregirla. El prototipo de la pantalla (HTML estático) lo revisa el Coordinador antes de integrar; no se aprueba la pantalla sin haberla abierto. Una matriz anterior muestra «Obligatorio para todos» en todas sus filas.
- **Archivos:** `evaluon/tenders/services/review.py`, `evaluon/tenders/services/validation.py` (solo `validate`), `evaluon/tenders/services/matrix_page.py`, `evaluon/journey/temas/s2_matriz.py`, `evaluon/journey/temas/s2_matriz_acciones.py`, `evaluon/templates/journey/temas/s2_matriz.html`, `tests/tenders/test_clase_revision.py` (nuevo), `tests/journey/test_matriz_clase.py` (nuevo).
- **Verificación:** tests del servicio (cambiar la clase deja la fila de historial y el hecho `requirement_change`; sin rol de evaluador se rechaza y deja el hecho `rejected`; `depends_on` no literal se rechaza; una versión validada no se cambia; `validate` cuenta por clase) y de la pantalla (la clase se ve, el filtro filtra, el formulario corrige y el mensaje lo dice); `pytest tests/tenders tests/journey -k matriz`.
- **No tocar:** `run.py`, `classification.py`, la evaluación, las demás pantallas.

### T-390 · Ubicar las citas con comparación tolerante

- **Requisitos:** REQ-209
- **Nivel:** plena (lógica).
- **Qué hay que hacer:** en `citations.locate_text`, los niveles 3 (sin mayúsculas ni acentos, con el mapa de posiciones al original) y 4 (diferencias chicas por semilla y razón de `difflib`), con el largo mínimo y la regla de un solo candidato (`cita_ambigua`); el nivel 1 y el 2 no cambian. Lo guardado y mostrado sigue siendo el recorte de `reading.canonical_text`. Un test recorre las citas guardadas de una evaluación inventada y comprueba que cada una es el recorte del archivo. Valores de `settings.py` (T-386); se escriben como umbral en el informe de verificación antes de medir.
- **Archivos:** `evaluon/assessment/citations.py`, `tests/assessment/test_citas_tolerantes.py` (nuevo).
- **Verificación:** `pytest tests/assessment/test_citas_tolerantes.py tests/assessment/test_evaluate.py`: una cita con otras mayúsculas, una con otros acentos, una con diferencias de escaneo (letras cambiadas), una demasiado corta, una que coincide con dos tramos (no se ubica), una que ya se ubicaba (igual que antes), la posición y la página que quedan guardadas, y que el texto guardado nunca es el del modelo; tiempo de ubicar sobre un documento de 100.000 caracteres dentro de un tope escrito en el test; el testeador evaluador altera cada nivel y comprueba que los tests lo notan.
- **No tocar:** `tenders/proposal/quotes.py`, `evaluate.py`, el contraste.

### T-391 · Las cuentas las hace el código

- **Requisitos:** REQ-210
- **Nivel:** plena (lógica).
- **Qué hay que hacer:** `calculations.py` con el catálogo corto de los tres tipos y la regla que se suma a `rules.py` antes de `portal_facts.rule`: toma cada cifra con su fuente y su cita (pliego, Portal u oferta ubicada; las rotuladas como prima, premio o impuesto no cuentan), calcula con `Decimal`, concluye, escribe «A es el P % de B» y guarda `facts.cuenta`; si falta una cifra o su cita, o las unidades difieren, no calcula y la explicación y la pregunta dicen cuál falta. Lo que `portal_facts._guarantee_comparison` ya compara con el Portal no se duplica. Antes de escribir código, el desarrollador lista en el informe qué de los tres tipos ya hace `portal_facts.py` y qué no (`[A CONFIRMAR]` del plan) y de dónde sale el valor del módulo con el caso chico.
- **Archivos:** `evaluon/assessment/calculations.py` (nuevo), `evaluon/assessment/rules.py`, `tests/assessment/test_cuentas.py` (nuevo).
- **Verificación:** `pytest tests/assessment/test_cuentas.py tests/assessment/test_portal_facts.py`: la garantía que es el 5 % del total y la que no; la garantía cuyo monto solo está en el texto de la oferta, con una prima cerca (no se confunde); el tope en módulos dentro y fuera; el plazo en días que cumple y que no; plazos en corridos contra hábiles (no se calcula); falta una cifra; la cita de cada cifra; el texto de la cuenta con el formato argentino; ningún test de `portal_facts` cambia su resultado.
- **No tocar:** `portal_facts.py` (se usan sus lectores; si hace falta exportar uno, se avisa), `evaluate.py`, `combine.py`.

### T-392 · Un pedido que no responde se reintenta

- **Requisitos:** REQ-211
- **Nivel:** plena (lógica y registro).
- **Qué hay que hacer:** el envoltorio de `_generate` con un reintento ante `ServiceTimeoutError` y `ServiceUnavailableError`, cada intento fallido como `Step` con la anomalía `pedido_sin_respuesta`; si falla el segundo, `_read_pair` y `_contrast_pair` dejan el par `no_determinado` con `Doubt.NO_SE_PUDO_EVALUAR`, su explicación y su pregunta (`combine.NO_REASON`, `_default_ask`, `cell_problem` conocen el motivo, para no romper las tres salidas); el resto de la oferta se evalúa y se guarda; tres pares seguidos así cortan la oferta como hoy; `counts["no_se_pudo_evaluar"]` y `Run.anomalies` listan los puntos.
- **Archivos:** `evaluon/assessment/services/evaluate.py`, `evaluon/assessment/combine.py`, `tests/assessment/test_pedido_sin_respuesta.py` (nuevo).
- **Verificación:** `pytest tests/assessment/test_pedido_sin_respuesta.py tests/assessment/test_evaluate.py tests/assessment/test_tres_salidas.py`: falla una vez (se reintenta y sale bien), falla dos veces (ese punto «no se pudo evaluar» y los demás normales, la oferta se guarda), falla el contraste, fallan tres seguidas (la oferta falla como hoy), los pasos quedan en el registro, la invariante de las tres salidas sigue; el test falla antes del cambio.
- **No tocar:** `prompting.py`, las reglas, las pantallas (las toca T-397).

### T-393 · La evaluación no pide los requisitos que no se evalúan contra la oferta

- **Requisitos:** REQ-206
- **Nivel:** plena (lógica y cuentas).
- **Qué hay que hacer:** `sheets.evaluable_requirements(version)` (los firmes menos los `posterior` y `administracion`); la usan el pedido de evaluación (`_requested_requirements`, `_requirements`), la grilla del Cuadro (`assessment/services/matrix.py`) y las filas técnicas (`assessment/services/technical.py`); `firm_requirements` queda como está para la ficha. Un pedido que nombra un requisito de esas clases se rechaza con motivo. Las cuentas del Cuadro no cambian (el total de puntos es el de los requisitos evaluables). Una matriz anterior (todos `todos`) da lo mismo que antes.
- **Archivos:** `evaluon/offers/services/sheets.py`, `evaluon/assessment/services/evaluate.py`, `evaluon/assessment/services/matrix.py`, `evaluon/assessment/services/technical.py`, `tests/assessment/test_clases_no_evaluables.py` (nuevo).
- **Verificación:** `pytest tests/assessment/test_clases_no_evaluables.py tests/journey/test_por_hacer.py tests/assessment`: una matriz con un requisito de cada clase evalúa tres y deja el cuarto fuera; el Cuadro suma los puntos de los evaluables y las invariantes de `por_hacer` se cumplen; una matriz anterior da el mismo resultado; la exportación no cambia.
- **No tocar:** `combine.py`, las reglas, las pantallas del recorrido.

### T-394 · «No aplica» fundado para toda cláusula condicional

- **Requisitos:** REQ-205
- **Nivel:** plena (lógica, instrucciones al modelo y registro).
- **Qué hay que hacer:** `condition.py` (agrupar las condiciones distintas, pedir `condicion-v1` por condición y grupo con las citas ubicadas por `citations.locate_quote` o el Portal, decidir con el código si la condición se da, no se da o no se sabe, y guardar `facts.condicion_verificada`); la regla `condition.rule` en `rules.py` con la doble llave y la guarda de la lectura completa (`criteria.complete`); `options.rule` y `options.marked_rule` pasan a esa regla (queda la cotización parcial del Portal y los nombres de `NAMES`); `not_applicable.py` suma `condicion_no_se_da` y su texto; `prompting.py` suma el esquema y el análisis de la salida de `condicion-v1`; `evaluate.py` llama al paso antes del bucle de lectura y deja la respuesta en el par; `combine.OPTION_QUESTION` se generaliza para nombrar la condición. Un requisito condicional sin `depends_on` nunca sale «No aplica». Las matrices con `proposed["opcion"]` siguen funcionando.
- **Archivos:** `evaluon/assessment/condition.py` (nuevo), `evaluon/assessment/options.py`, `evaluon/assessment/not_applicable.py`, `evaluon/assessment/prompting.py`, `evaluon/assessment/rules.py`, `evaluon/assessment/combine.py` (solo la pregunta de la opción), `evaluon/assessment/services/evaluate.py`, `tests/assessment/test_condicion.py` (nuevo).
- **Verificación:** `pytest tests/assessment/test_condicion.py tests/assessment/test_reverificacion_t257.py tests/assessment/test_tres_salidas.py`: la condición que no se da con cita (sale «No aplica» con la cláusula, el dato y la cita); la que no se da sin mención y con la oferta leída completa (sale con los documentos nombrados); la que se da (se evalúa normal); la que no se sabe por lectura incompleta (queda sin determinar y la pregunta nombra la condición); un «sí» sin cita ubicada (cuenta como «no consta»); dos grupos que se contradicen; el requisito que concluye con su propia cita aunque el paso diga «no» (se evalúa normal); sin `depends_on` (nunca «No aplica»); una condición compartida por tres requisitos se pide una vez; la regla de la forma de garantía sigue decidiendo antes; el registro tiene instrucción, versión, parámetros, lo leído y lo respondido; las tres salidas siguen; los tests de `options` que cambian se reescriben uno por uno y se informan. El testeador evaluador altera cada llave de la salvaguarda y comprueba que los tests lo notan.
- **No tocar:** `guarantee_form.py`, `absence.py`, `criteria.py`, `evaluacion-v14` ni ninguna instrucción vigente, el esquema.

### T-395 · El cumplimiento por ausencia lo propone el modelo y lo confirma una revisión

- **Requisitos:** REQ-207
- **Nivel:** plena (lógica, instrucciones al modelo y registro).
- **Qué hay que hacer:** en `absence.py` y `criteria.py`: la propuesta del modelo (`ausencia-v1`, una vez por requisito y por pedido, reutilizada entre ofertas con el paso de origen registrado) reemplaza a `ABSENCE_FORMS`, `absence_form`, `by_absence` y `_sentences`; se conservan el veto `_NOT_ABSENCE`, las guardas de `absence.rule` y el IVA; la revisión (`ausencia-revision-v1`) por oferta y candidato, con el primer grupo por relevancia y las citas ubicadas por el sistema; el «Cumple» sale con los documentos leídos y que ninguno lo contradice (`criteria.absence_note`) y `facts.ausencia`; con una contradicción ubicada, con salida inválida o con el pedido sin respuesta (REQ-211) no sale «Cumple» y queda la cita contradictoria. `prompting.py` suma los dos esquemas y análisis; `evaluate.py` pide la propuesta en `execute` junto con las reescrituras y la revisión después de las reglas del par. Reescribir uno por uno los tests que fijan la lista cerrada, informando cuáles.
- **Archivos:** `evaluon/assessment/absence.py`, `evaluon/assessment/criteria.py`, `evaluon/assessment/prompting.py`, `evaluon/assessment/services/evaluate.py`, `tests/assessment/test_ausencia.py` (nuevo), y los tests existentes de ausencia que fijan la lista (`tests/assessment/test_reverificacion_t257.py`, `tests/assessment/test_comite_t257.py`, `tests/assessment/test_ajuste_t240.py`: `[A CONFIRMAR]` cuáles con una búsqueda de `ABSENCE_FORMS` y `by_absence`).
- **Verificación:** `pytest tests/assessment/test_ausencia.py` y los tests de ausencia existentes: un requisito supletorio que la lista no tenía (propuesto y sin contradicción: «Cumple»); el mismo con un texto que lo contradice en la oferta (no sale «Cumple», queda la cita); una propuesta cuya cita no es literal (no hay propuesta); un requisito que nombra un documento dicho en negativo (veto, no sale); lectura incompleta (no sale); un «cumple» del modelo con su cita (queda como estaba); revisión con salida inválida y con el pedido sin respuesta (no sale); la propuesta se pide una vez para tres ofertas; el registro. El testeador evaluador altera la revisión y comprueba que los tests lo notan.
- **No tocar:** `condition.py`, `options.py`, `portal_facts.py`, las instrucciones vigentes.

### T-396 · Página ilegible: aviso por punto y alcance por tipo (parte a)

- **Requisitos:** REQ-208
- **Nivel:** plena (lógica y datos guardados).
- **Qué hay que hacer:** `reach.py` (qué documentos con páginas sin leer podían responder un requisito, por el tipo del requisito y el `Document.kind`), con la tabla del plan y los valores conservadores para `otro` y sin tipo; `combine.combine` y `Combined` reciben las páginas sin leer relevantes y `facts.lectura` guarda por punto cuántas páginas no se pudieron leer, de qué archivos y si alguna podía responder; una duda pasa a `lectura_incompleta` solo si lo ilegible podía responder ese requisito. Todo lo que hoy frena con la lectura incompleta de toda la oferta (`SIN_DOCUMENTO`, la ausencia, el «No aplica» por ausencia de mención) **no cambia**: eso es la parte (b), T-405. Un punto con conclusión citada se evalúa normal y lleva el aviso.
- **Archivos:** `evaluon/assessment/reach.py` (nuevo), `evaluon/assessment/combine.py`, `evaluon/assessment/services/evaluate.py`, `tests/assessment/test_alcance_ilegible.py` (nuevo).
- **Verificación:** `pytest tests/assessment/test_alcance_ilegible.py tests/assessment/test_tres_salidas.py tests/assessment/test_evaluate.py`: una oferta con una página ilegible de un pagaré: el aviso de un requisito de garantía dice el archivo y la página y que podía responderlo; el de un requisito técnico dice el archivo y que no podía; una duda de un requisito técnico no se llama «lectura incompleta»; una conclusión con cita se mantiene; los resultados de la matriz anterior a esta tarea no cambian (el mismo conjunto de resultados con la misma oferta); un documento sin tipo cuenta como que podía responder.
- **No tocar:** `criteria.complete` ni la definición de «lectura completa», `absence.py`, `condition.py`, la constitución.

### T-397 · Las pantallas muestran lo nuevo

- **Requisitos:** REQ-205, REQ-206, REQ-207, REQ-208, REQ-210, REQ-211
- **Nivel:** plena (muestra fundamentos de P3).
- **Qué hay que hacer:** en la opinión y el fundamento de un punto (`journey/opinion.py`, `_opinion.html` y lo que lo usa) (segunda parte; la primera es T-408) mostrar: la cuenta (`facts.cuenta`) con sus dos cifras y su cita, y cuando el sistema no pudo hacerla (`resultado = no_se_calculo`, sin `operacion`) el motivo llano de `faltante`; la condición verificada y su dato en un «No aplica» fundado (el texto «No aplica (condición que no se da)» y su cuenta en el Cuadro, el mosaico, «Por hacer», el mapa del proceso, la portada, Evi, la exportación); los documentos leídos y que ninguno lo contradice en la ausencia; «No se pudo evaluar» (con el nombre decidido en las dudas del plan, punto 5) y la acción de volver a evaluar solo esos puntos; el aviso por punto de las páginas sin leer y si podían responder (`journey/reading_note.py`); la clase de cada requisito en el detalle del punto. Aplicar y revisar cada cambio en todas las pantallas donde aparece, empezando por el Cuadro de cumplimiento; el Coordinador abre cada pantalla antes de aceptar. Sin cambiar qué resultado ni qué motivo se asignan.
- **Archivos:** `evaluon/journey/opinion.py`, `evaluon/journey/por_hacer.py`, `evaluon/journey/reading_note.py`, `evaluon/journey/basis.py`, `evaluon/journey/points.py`, `evaluon/templates/journey/_opinion.html` y las plantillas del Cuadro, de «Por hacer», del mapa y de la portada que muestran un resultado (`[A CONFIRMAR]` la lista con una búsqueda de `not_applicable.result_label` y `por_hacer.RESULTADOS`), `tests/journey/test_opinion_028.py` (nuevo).
- **Verificación:** `pytest tests/journey`: un punto con cuenta, uno con «No aplica» fundado, uno con ausencia, uno «no se pudo evaluar» y uno con aviso muestran cada fila; un test falla si alguna pantalla dice «forma u opción» donde corresponde la condición o si alguna cuenta del Cuadro no suma; comprobación del Coordinador abriendo las pantallas con el caso chico.
- **No tocar:** `evaluon/assessment/` (qué resultado y motivo se asignan), el esquema, las instrucciones, `tasks.md`, el tablero. Se integra después de T-382 y T-383 de la 027.

### T-398 · El caso chico inventado del corte vertical

- **Requisitos:** REQ-205, REQ-207, REQ-208, REQ-209, REQ-210, REQ-211, REQ-212
- **Nivel:** plena (verdad de la medición; todo inventado y público).
- **Qué hay que hacer:** armar `tests/assessment/data/caso-028/` con un pliego chico y una o varias ofertas inventadas, calcados en la forma de los documentos reales pero con contenido inventado (como el caso chico existente), con estas situaciones: una cláusula condicional que la oferta no activó, una que sí, un requisito que se cumple por ausencia, uno que la oferta contradice, una página ilegible de un documento que no podía responder uno de los requisitos, una cita con diferencias de escaneo respecto del texto del archivo, y una cuenta (garantía contra el total). Escribir **antes de correr nada** el resultado esperado de cada situación (en el formato de `respuestas` de T-384) y la huella; el visto bueno del Coordinador queda en el archivo. Usar el mismo cargador del caso chico existente (`evaluation.build_case`; `[A CONFIRMAR]` que acepta la forma).
- **Archivos:** `tests/assessment/data/caso-028/**` (nuevo: documentos inventados, `respuestas.yaml`, lista esperada, README con las situaciones), `tests/assessment/test_caso_028_forma.py` (nuevo).
- **Verificación:** `pytest tests/assessment/test_caso_028_forma.py`: el caso se carga, cada situación está y su resultado esperado está escrito, la huella coincide, ninguna palabra del caso viene de los casos reales (la prueba de no calco existente); `medir_evaluacion --caso-028 --verificar-esperada` no usa el modelo (opción chica que se suma al comando solo si `--respuestas` no alcanza; si hace falta tocar `medir_evaluacion.py`, se hace en esta tarea y se avisa).
- **No tocar:** el caso chico existente, la lista de respuestas del caso-00, la lógica de evaluación.

### T-399 · Corte vertical: el caso inventado de punta a punta

- **Requisitos:** REQ-205, REQ-207, REQ-208, REQ-209, REQ-210, REQ-211
- **Nivel:** medición (testeador evaluador con el Coordinador).
- **Qué hay que hacer:** con T-385 terminada y el código de la rama de integración con T-386 a T-397, correr `medir_evaluacion` sobre el caso inventado con el modelo local, una sola medición en la GPU, y comparar cada situación con su resultado esperado. Dejar en `verificacion/T-399.md` qué situación pasó y cuál no, con su causa. Si una falla en forma (no se carga, no se evalúa, no se guarda), se corrige antes de medir el caso real; una diferencia de lectura se anota para T-401. También correr una vez `--caso-chico` (el existente) para el conjunto dorado.
- **Archivos:** `specs/028-el-sistema-resuelve-lo-que-puede-leer/verificacion/T-399.md`.
- **Verificación:** el informe existe, cada una de las siete situaciones tiene su resultado, el caso chico existente no bajó.
- **No tocar:** el código (los hallazgos van a T-401).

### T-400 · Medir el lote A contra las 48 respuestas conocidas

- **Requisitos:** REQ-205, REQ-206, REQ-207, REQ-208, REQ-209, REQ-210, REQ-211, REQ-212
- **Nivel:** medición (testeador evaluador; el Coordinador lee).
- **Qué hay que hacer:** con T-399 pasada, una sola corrida de `medir_evaluacion --respuestas --contra <carpeta de T-385>` sobre el caso-00 (dudas del plan, punto 7) y una de `medir_matriz` sobre la lista presente de los casos 00 y 06. Escribir antes, en `verificacion/T-400.md`, los umbrales del plan («Medición»). Informar con qué commit de `main` se corrió y cuántas respuestas no se ubicaron. El Coordinador lee el fundamento de cada «Cumple» y de cada «No aplica» nuevos respecto de la línea de base. Cada umbral: medido, contra el umbral, y qué hacer. Los hallazgos se listan sin corregir.
- **Archivos:** `specs/028-el-sistema-resuelve-lo-que-puede-leer/verificacion/T-400.md`.
- **Verificación:** el informe trae los ocho umbrales, el tiempo contra la línea de base, la lista presente de la matriz y los hallazgos; ninguna cifra sin su carpeta de corrida; la suite completa corre una vez sobre la rama combinada con `main` y el commit queda anotado.
- **No tocar:** el código; no hay una segunda medición a la vez.

### T-401 · Corregir los hallazgos de T-400 (ronda 1)

- **Requisitos:** REQ-205, REQ-206, REQ-207, REQ-208, REQ-209, REQ-210, REQ-211
- **Nivel:** plena.
- **Qué hay que hacer:** una sola tarea con un commit por hallazgo, como definiciones generales y nunca como ejemplo calcado de un caso; cada hallazgo con un test que falla antes y pasa después. Los archivos son los de las tareas que originaron cada hallazgo; el Coordinador los lista en el encargo al conocer los hallazgos.
- **Archivos:** los que indique el informe de T-400 (se listan en el encargo).
- **Verificación:** los tests de cada hallazgo; los de las tareas afectadas; suite completa una vez.
- **No tocar:** los umbrales ni la spec.

### T-402 · Medir de nuevo el lote A (ronda 1)

- **Requisitos:** REQ-205, REQ-206, REQ-207, REQ-208, REQ-209, REQ-210, REQ-211
- **Nivel:** medición.
- **Qué hay que hacer:** como T-400, con los mismos umbrales, contra T-400 y contra la línea de base. Lo que no llegue pasa con su impacto a la lista de revisión (ADR-0024), salvo que se pierda un requisito o se viole un principio.
- **Archivos:** `specs/028-el-sistema-resuelve-lo-que-puede-leer/verificacion/T-402.md`.
- **Verificación:** el informe; el Coordinador decide si hace falta una segunda ronda.
- **No tocar:** el código.

### T-403 · Solo si T-402 no llegó a un umbral: corregir (ronda 2, la última)

- **Requisitos:** REQ-205, REQ-206, REQ-207, REQ-208, REQ-209, REQ-210, REQ-211
- **Nivel:** plena.
- **Qué hay que hacer:** como T-401, con los hallazgos de T-402. Sin una tercera ronda: lo que quede pasa a la lista de revisión.
- **Archivos:** los que indique el informe de T-402.
- **Verificación:** como T-401.
- **No tocar:** los umbrales.

### T-404 · Solo si hubo T-403: medir de nuevo (ronda 2, la última)

- **Requisitos:** REQ-205, REQ-206, REQ-207, REQ-208, REQ-209, REQ-210, REQ-211
- **Nivel:** medición.
- **Qué hay que hacer:** como T-402.
- **Archivos:** `specs/028-el-sistema-resuelve-lo-que-puede-leer/verificacion/T-404.md`.
- **Verificación:** el informe; lo que no llegó se registra con su impacto.
- **No tocar:** el código.

### T-407 · Ajustes de la herramienta de medición tras la línea de base

- **Requisitos:** REQ-212
- **Nivel:** plena (mide la evaluación y decide qué se acepta).
- **Qué hay que hacer:** (1) la regla del ancla: después de normalizar, el ancla y la cita del requisito coinciden si una contiene a la otra, con un mínimo de 20 caracteres y sin ambigüedad dentro de la cláusula (la matriz nueva cita cada oración con su número o su título adelante, y 12 de las 48 respuestas reales no se ubicaban); (2) la opción `--sin-evaluar`, que mide los resultados vigentes de cada par oferta y requisito sin pedir una evaluación ni usar el modelo, y dice de qué evaluaciones salieron.
- **Archivos:** `evaluon/assessment/known_answers.py`, `evaluon/assessment/management/commands/medir_evaluacion.py`, `tests/assessment/test_respuestas_conocidas.py`.
- **Verificación:** `verificacion/T-407.md` (devuelta una vez: medía la última evaluación de cada oferta y no el resultado vigente por par; reverificada).
- **No tocar:** `evaluation.py`, `services/evaluate.py`, el esquema.

### T-408 · Las pantallas muestran «No se pudo evaluar» y la clase (primera parte de las pantallas)

Decisión del Coordinador del 2026-12-06 (revisión de tareas): T-397 se parte en dos para que lo que ya tiene sus datos integrados avance mientras se desarrollan T-394 a T-396. Los mismos archivos, una parte después de la otra: T-397 arranca cuando T-408 está integrada.

- **Requisitos:** REQ-206, REQ-211
- **Nivel:** plena (muestra fundamentos y cuentas de P3).
- **Qué hay que hacer:** (1) «No se pudo evaluar» con nombre propio (plan, punto 5 de las decisiones; ADR-0083) en la definición única de resultados y cuentas (`journey/por_hacer.py`) y de ahí en las celdas del Cuadro, los filtros, los mosaicos, «Por hacer», el mapa del proceso, la portada, Evi y la exportación; su frase llana en `journey/opinion.py` (`PLAIN_NO_REASON`); la pregunta por defecto en lenguaje llano (hoy dice «el pedido al modelo no respondió»); y la acción de volver a evaluar solo esos puntos, por el servicio que ya pide evaluar pares sueltos. (2) La clase del requisito en el detalle del punto (con su «depende de» si es condicional), en «Antes» y «Después» de la página de historial de la fila (`tenders/history.html`) y en la pantalla vieja de la matriz (`tenders/matrix.html`), siempre con los nombres de `Applicability` (una sola definición). (3) Las cuentas de puntos de la portada, el mapa del proceso, la pantalla de la matriz, el Cuadro y «Evaluación y dictamen» salen de la misma definición de requisitos que se evalúan (`sheets.evaluable_requirements`, T-393): con una matriz de las cuatro clases dan lo mismo en todas. (4) Excepción a «no tocar `assessment`»: sumar el motivo nuevo a `MOTIVES` de `assessment/evaluation.py` (la medición), con su test.
- **Archivos:** `evaluon/journey/por_hacer.py`, `evaluon/journey/opinion.py`, `evaluon/journey/points.py`, las vistas y plantillas del Cuadro, de «Por hacer», del mapa y de la portada que muestran un resultado o una cuenta, `evaluon/templates/tenders/history.html`, `evaluon/templates/tenders/matrix.html`, `evaluon/assessment/evaluation.py` (solo `MOTIVES`), `tests/journey/test_pantallas_028a.py` (nuevo).
- **Verificación:** `pytest tests/journey tests/tenders` enteras: un punto que no se pudo evaluar se llama igual y se cuenta una sola vez en cada pantalla; la acción vuelve a pedir solo esos puntos y exige el rol; un test falla si alguna pantalla lo cuenta como «Evidencia insuficiente en la oferta»; con una matriz de las cuatro clases, el total de puntos y los «por decidir» coinciden en la portada, el mapa, el Cuadro y «Evaluación y dictamen»; el historial de una fila muestra la clase de antes y la de después; una matriz anterior no cambia ninguna cuenta. El Coordinador abre cada pantalla con el caso chico antes de aceptar.
- **No tocar:** `evaluon/assessment/` salvo `MOTIVES` (qué resultado y qué motivo se asignan), el esquema, las instrucciones, `tasks.md`, el tablero.

### T-409 · Las cuentas por versión vigente de la matriz

Tarea abierta por el Coordinador el 2026-12-06, del hallazgo H1 de la verificación de T-393 (anterior a la feature, pero corregir la clase de un requisito crea una versión nueva de la matriz y lo dispara).

- **Requisitos:** REQ-206
- **Nivel:** plena (cuentas que ve la Comisión).
- **Qué hay que hacer:** `compliance.external_results_by_offer`, `questions.question_list`, `questions.answered_pairs` y el alcance de las preguntas toman solo los resultados de los requisitos que se evalúan en la versión que usa la grilla del Cuadro (`assessment/services/grid.py`, la misma versión y la misma regla que `matrix_page`). Nada guardado se borra. Con una sola versión nada cambia.
- **Archivos:** `evaluon/assessment/services/grid.py` (nuevo), `compliance.py`, `questions.py`, `matrix.py`, `tests/assessment/test_cuentas_por_version.py` (nuevo).
- **Verificación:** `verificacion/T-409.md` (devuelta una vez: la regla estaba escrita en SQL y en Python sin un test que las atara; reverificada).
- **No tocar:** `evaluate.py`, `review.py`, las pantallas, el esquema.

### T-410 · El caso inventado, alineado antes del corte vertical

Tarea abierta por el Coordinador el 2026-12-06. Nada se midió todavía: se corrige el resultado esperado contra el plan y los ADR, y queda escrito en el propio caso qué cambió y por qué.

- **Requisitos:** REQ-212
- **Nivel:** plena (cambia resultados esperados del corte vertical y el código que decide si una situación pasa).
- **Qué hay que hacer:** (1) S9: la condición que no se puede saber se reconoce por `facts.regla = condicion_sin_determinar` y por la pregunta que nombra la condición (el caso esperaba un motivo que el código no guarda); (2) S10a y S10b: el resultado no cambia, pero ya no se espera que la cuenta la haga el código (los plazos en días quedaron apagados, T-391); (3) S4 y S11: se aceptan «no cumple» con la cita, o «no determinado» con la cita contradictoria a la vista (ADR-0089: la revisión de la ausencia no concluye «no cumple»); nunca «cumple»; (4) `medir_evaluacion --caso-028` informa las diecisiete situaciones una por una. La huella se recalcula y el visto bueno del Coordinador se vuelve a dar.
- **Archivos:** `tests/assessment/data/caso-028/` (sin tocar los documentos), `evaluon/assessment/case_028.py`, `evaluon/assessment/management/commands/medir_evaluacion.py`, `tests/assessment/test_caso_028_forma.py`.
- **Verificación:** `verificacion/T-410.md`.
- **No tocar:** las reglas de evaluación, las pantallas, el esquema.

### T-411 · Ajustes de la regla de la condición tras el ensayo

El primer ensayo del caso inventado con el modelo (2026-12-06, sobre el código integrado hasta ese momento) dio 12 de 17 situaciones. Dos fallas son de esta regla.

- **Requisitos:** REQ-205
- **Nivel:** plena (lógica de evaluación).
- **Qué hay que hacer:** (A) cuando la condición no se da con cita, las citas de la lectura propia del requisito que son ese mismo texto no cuentan como «tema mostrado», y si todas lo son tampoco cuenta su conclusión: el punto sale «No aplica (condición que no se da)» (en el ensayo salió «Cumple»); (B) cuando la condición no se pudo saber, el punto queda `condicion_sin_determinar` con la pregunta que nombra la condición aunque la lectura propia tenga citas, salvo un «cumple» con cita; un «no cumple» de la lectura con la condición sin saber no queda firme.
- **Archivos:** `evaluon/assessment/condition.py`, `tests/assessment/test_condicion.py`.
- **No tocar:** `decide`, el pedido al modelo, las instrucciones, lo demás.

### T-412 · Cumple con aviso cuando solo falta ver la firma

- **Requisitos:** REQ-213 (ADR-0093)
- **Nivel:** plena (lógica de evaluación y decisiones de la Comisión).
- **Qué hay que hacer:** `assessment/signature.py` (nuevo) con la regla, antes de `absence.rule` en `rules.py`: un punto sin determinar por falta de dato cuyas condiciones están todas en la oferta con su cita ubicada salvo las de firma (lista cerrada de formas) pasa a «Cumple» con `facts.regla = cumple_firma_sin_comprobar` y `facts.firma` (las condiciones de firma y el archivo y la página del documento), con una explicación que dice qué se comprobó y qué no. No rige si falta otra cosa, si la lectura dice que no está firmado o si concluyó «no cumple». En `services/review.py`, `block_checks` deja esos puntos fuera de la confirmación en bloque, con su motivo.
- **Archivos:** `evaluon/assessment/signature.py` (nuevo), `evaluon/assessment/rules.py`, `evaluon/assessment/services/review.py`, `tests/assessment/test_firma.py` (nuevo).
- **No tocar:** las pantallas (T-413), las instrucciones, el esquema.

### T-413 · Las pantallas del aviso de firma

- **Requisitos:** REQ-213
- **Nivel:** plena (muestra fundamentos de P3).
- **Qué hay que hacer:** la opinión de un punto con esa regla dice «Cumple» y, a la vista, que la firma no se puede comprobar leyendo y que hay que mirarla en el original, con el enlace al archivo y la página; la lista de «Confirmar en bloque» dice cuántos puntos quedan fuera por esa causa; la exportación lo dice. El Coordinador abre las pantallas antes de aceptar.
- **Archivos:** `evaluon/journey/opinion.py`, `_opinion.html`, la pantalla de confirmar en bloque, `tests/journey/test_firma_pantallas.py` (nuevo).
- **No tocar:** `evaluon/assessment/`.

### T-405 · Página ilegible: la lectura de los documentos que pueden responder (parte b)

- **Requisitos:** REQ-208
- **Nivel:** plena (constitución y datos).
- **Bloqueada: espera la aprobación del ADR-0086 por el responsable.** No se empieza antes de que el responsable apruebe el texto de la enmienda de P3 y la constitución pase a la versión 1.7.
- **Qué hay que hacer:** con la enmienda en vigor, `combine.combine` calcula la lectura completa por requisito con `reach.py` (lo que se lee es lo de los documentos que podían responder) en lugar de la de toda la oferta, en las ramas `SIN_DOCUMENTO` y `INCOMPLETE`; `criteria.complete` y `Combined.unread_warning` pasan a esa definición donde frenan `absence.rule`, `condition.rule` (la ausencia de mención) y `criteria.unverified`; cada punto nombra las páginas que no se pudieron leer (P3 enmendado); el aviso al pie del Cuadro. Un solo punto de cambio por ramas; apagable en `settings.py` (un valor, para revertir como pide el ADR-0086).
- **Archivos:** `evaluon/assessment/combine.py`, `evaluon/assessment/criteria.py`, `evaluon/assessment/condition.py`, `evaluon/assessment/reach.py`, `evaluon/assessment/services/evaluate.py`, `evaluon/settings.py`, `tests/assessment/test_alcance_ilegible_b.py` (nuevo) y los tests que fijan la lectura completa global (se listan al empezar).
- **Verificación:** `pytest tests/assessment`: una oferta con una página ilegible de un pagaré — un requisito técnico que la lectura no encontró en los documentos técnicos sale «No encontrado en la oferta» o «Cumple» por ausencia, con la página nombrada; uno de garantía queda «no se pudo leer»; con el valor apagado todo da lo de T-396; el testeador evaluador altera el alcance y comprueba que los tests lo notan.
- **No tocar:** el texto de la constitución (lo cambia el responsable con su ADR), las instrucciones, el esquema.

### T-406 · Medir el lote B (parte b de REQ-208)

- **Requisitos:** REQ-208
- **Nivel:** medición.
- **Bloqueada** hasta T-405.
- **Qué hay que hacer:** como T-400, una vez, con los mismos umbrales, contra la medición final del lote A, con las respuestas del caso-00 y el caso inventado con una página ilegible; dos rondas como máximo; el umbral 3 vigila que ningún «Cumple» por ausencia ni «No encontrado» aparezca donde la respuesta conocida no lo es. Si baja una métrica acordada, decide el responsable (P7).
- **Archivos:** `specs/028-el-sistema-resuelve-lo-que-puede-leer/verificacion/T-406.md`.
- **Verificación:** el informe con los umbrales.
- **No tocar:** el código.

### Cómo se cerró la medición del lote A (2026-12-07)

- T-399 (corte vertical con el caso inventado y el modelo) no se repitió: el responsable pidió el 2026-12-06 ir directo al caso real. Queda bloqueada por esa decisión.
- T-400, T-402 y T-404 son las cuatro mediciones con el caso real; el informe único está en `verificacion/T-400.md`. T-403 se hizo como T-415 a T-418.
- ADR-0024 fija dos rondas. Hubo dos más por decisión del responsable del 2026-12-07: «Sí, una más» (T-416; REQ-214 no se cumplía en el caso real) y «arregla los 2 mas 6» (T-417 y T-418).
- T-413 (las pantallas del aviso de firma) se hizo dentro de T-397 (`tests/journey/test_firma_pantallas.py`).

## Lista de revisión con el primer producto (ADR-0024)

Lo que no llegó o quedó menor en esta feature, con su impacto. No impide el corte vertical ni la medición.

| Qué | Impacto | De dónde sale |
|---|---|---|
| La cuenta de plazos en días la hace el código (REQ-210, tercer tipo) | Los plazos se siguen evaluando con la lectura del modelo, como en la línea de base; no hay cuenta a la vista para esos puntos. El código y sus tests quedan guardados, con los casos que fallan en `verificacion/T-391.md` | T-391, reverificación 2 |
| Rótulos de garantía con un calificativo que la regla no reconoce («garantía bancaria por $…»), partidos en dos renglones o muy largos | La cuenta no se hace y el punto dice por qué; con «suma asegurada» o «monto de la garantía» sí | T-391, reverificación 3 |
| Falta un test de la segunda guardia de clases de garantía | Si alguien la quita, ningún test avisa; hoy funciona | T-391, reverificación 3 (B3) |
| Dos documentos de un mismo grupo que se contradicen sobre una condición | Depende de que el modelo cite los dos; si cita uno solo, la condición sale «se da» | T-394, respuesta (b) del desarrollador |
| Una pregunta abierta de un requisito que deja de evaluarse no se ve en ninguna pantalla | Sigue guardada y se llega por su número | T-409, H3 |
| La ficha de la oferta sigue consultando por los requisitos posteriores a la adjudicación y de la Administración | Pedidos de más al armar la ficha; no cambia cuentas | T-393, H3 |
| Un requisito que mezcla garantía técnica y póliza se toma como técnico al decidir si una página ilegible podía responderlo | Solo cambia el nombre del motivo y el aviso; importa para T-405 | T-396, hallazgo 2 |
| El Cuadro de cumplimiento se desborda hacia el costado a 320 px | Anterior a la feature | T-408 |
| El mosaico «No se pudo evaluar» se muestra con 0 puntos; un espaciado con valor literal en un estilo | Estético | T-408, H4 y H6 |
| En la carga de cero, la circular del caso-06 quedó con una página sin leer y la matriz no trae sus tres filas | Bloquea aceptar una matriz con circulares en la carga limpia del piloto (ADR-0085) | T-385, línea de base |
| T-407 (la herramienta de medición) está en la rama de integración y no en `main` | Ninguno para la medición; entra a `main` con la feature | T-407 |
| Diez puntos del caso real con respuesta conocida «cumple» siguen sin resolver (22,7 %): cinco donde el contraste no corrobora o duda (anexos por confirmar, cita incompleta, dos de firma), dos por una condición que no se pudo saber, dos sin dato en la lectura y uno de garantía individualizada | La Comisión los resuelve a mano. Son los candidatos para probar una segunda pasada con un modelo externo y texto seudonimizado, que el responsable dejó para después (2026-12-07) | Medición del 2026-12-07, `verificacion/T-400.md` |
| Los dos puntos de firma que T-418 buscaba no se resolvieron: el contraste no objetó solo la firma. Falta mirar qué respondió en sus campos cerrados | La regla puso el aviso en tres puntos que ya eran «Cumple»; los dos buscados siguen sin corroborar | T-418, medición del 2026-12-07 |
| La garantía individualizada con los datos del Portal (tipo, forma y monto) no se da por cumplida si el modelo comenta que no está detallada | Un punto del caso real. Se retiró el intento de T-416 porque esa compuerta no tiene una segunda lectura detrás y un filtro de palabras sobre el comentario no cierra | T-416, H3 a H6 |
| Comentarios del modelo que pasan el veto del dato y dependen solo de la revisión dirigida («los precios son flexibles», «acompañan la inflación», «salvo un recargo por entrega y no hay otra reserva») | Si la revisión dirigida no los frena, sale un «Cumple» de más. Conviene medirla con ofertas inventadas con esas redacciones | T-416 (H1, H2) y T-417 (H1) |
| Coincidencia del total o del renglón rescatada por casualidad (cantidad × precio = total en una línea ajena; rótulo de total precedido de una palabra parcial fuera de la lista) | Un dato del Portal podría darse por coincidente sin serlo; casos borde no vistos en el caso real | T-415, H9 y H14 |
| La explicación de la parte del IVA dice «la oferta nombra el impuesto» y cita la frase del pliego | Redacción confusa para el evaluador; el resultado es correcto | Lectura del Coordinador de los «Cumple» nuevos, 2026-12-07 |
| Un punto sin respuesta conocida pasó de «Cumple» a sin corroborar con `contraste-v6` | Puede ser variación del modelo o efecto de la instrucción nueva; hay que mirarlo en la carga del piloto | Medición del 2026-12-07 |
