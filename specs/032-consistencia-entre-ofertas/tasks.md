# Tareas 032 · El mismo requisito, tratado igual en todas las ofertas

Plan: `specs/032-consistencia-entre-ofertas/plan.md`

Despliegue: aprobado 2026-12-10

> El tablero (`docs/tablero.md`) se genera de este archivo. Al aprobarse el despliegue, la línea de arriba pasa a `Despliegue: aprobado AAAA-MM-DD`.

Estados: pendiente · en curso · en verificación · terminada · bloqueada

Dos tareas que no dependen entre sí y no comparten archivos se pueden hacer en paralelo.

**Ritmo (ADR-0024, ADR-0025, ADR-0012, ADR-0014, ADR-0095).**
- Carril completo (ADR-0081). Verificación plena en todas las tareas, salvo T-470 (exposición de la ficha), que lleva verificación liviana: diff, tests del área y registro corto.
- Las ramas de tarea no tocan este archivo ni el tablero. Cada desarrollador corre los tests de su área, agrupando las rutas por carpeta, y no la suite completa. La suite completa se corre una vez, al cierre del lote, sobre la rama combinada con `main` (la corre el Coordinador), y otra vez sobre `main` antes de la auditoría. El testeador evaluador deja `specs/032-consistencia-entre-ofertas/verificacion/T-NNN.md` de cada tarea.
- **Umbral de la medición, copiado de la spec y escrito antes de medir** (una sola medición, con el caso del piloto, después de volver a evaluar): (1) requisitos cuyo resultado difiere entre ofertas por la forma de decidir del sistema: de 8 a 3 o menos; (2) puntos «Para revisar»: de 20 a 18 o menos; (3) puntos que pasan a «Cumple» sin segunda lectura cuando correspondía: 0; (4) control de números (`controlar_numeros`): 0 diferencias.
- Como máximo dos rondas de ajuste. Los hallazgos de una medición se corrigen en **una** tarea de corrección y se mide de nuevo. Lo que no llega pasa, con su impacto, a la lista de revisión, salvo que se pierda un requisito o se viole un principio.
- Antes de cualquier ajuste, un guion de solo lectura sobre las salidas guardadas con el conteo por causa; el encargo de la corrección cita ese conteo. No se da un pronóstico sin él.
- El texto de los casos reales no va a tests, commits ni informes (P4): los tests usan datos inventados mínimos escritos en el propio test; los informes llevan cifras y claves, nunca texto de documentos. Guion e informe del piloto quedan fuera del repositorio.
- Ninguna regla de estas tareas se apoya en una lista de palabras sobre el texto libre que escribe el modelo (ADR-0095): solo el texto del pliego, datos del Portal y campos cerrados de la respuesta.
- No hay caso inventado para esta feature (ADR-0104, punto 7): no existen tareas de corte vertical con caso inventado; en su lugar va el ensayo de solo lectura sobre el caso real (T-472).

**Compuertas.**
- Ninguna tarea arranca sin el plan y el ADR-0105 aprobados por el responsable.
- T-468 (la matriz) y T-470 (la ficha) no arrancan sin los textos de pantalla aprobados por el responsable como oraciones, con la tabla de ejemplos reales (plan, duda 9). Mientras no estén aprobados, esas dos tareas están bloqueadas; el resto sigue.
- Las tareas con GPU (T-472 y T-473) van de a una, con el equipo enchufado (se comprueba antes), y nunca junto con otra medición ni con otra tarea que use la placa.
- T-473 no arranca sin comprobar que la segunda lectura externa esté activa y que el tope por procedimiento alcance (sin leer ninguna clave).
- La medición es una sola, a cargo del Coordinador (T-473). Cada tarea de este archivo termina cuando la verifica el testeador evaluador.
- El cierre (pieza O del plan: suite completa, control de números y tablero) es del Coordinador y no lleva tarea.

**Definiciones compartidas (decididas por escrito antes de paralelizar).**
- **Esquema y configuración compartida: solo T-462.** Dos columnas JSON (`portal_procedure_data.requirements`, por omisión `{}`; `tenders_requirement.norm_citations`, por omisión `[]`), una migración en cada app, `ASSESSMENT_RULES_VERSION` de `reglas-v24` a `reglas-v25`, y la copia de `norm_citations` en `validation._copy`. Ninguna otra tarea hace migraciones ni toca `settings.py`. T-462 también actualiza cualquier test existente que compare la versión `reglas-v24`.
- **Forma de `requisitos_participacion`** (la escribe T-463, la lee T-464): `{"leida": bool, "items": [{"seccion", "numero", "descripcion", "tipo_documento", "forma"}]}`, con `forma` en `documentacion_electronica`, `mesa_de_entrada` u `otra`. Reglas nuevas de presentación: `presentacion_portal_electronica` y `presentacion_portal_mesa`.
- **Forma de `Requirement.norm_citations`** (la escribe T-467, la leen T-468 y T-469): lista con una entrada por cita, `{texto_citado, norma, articulo, inciso, estado, unit_id, corpus_version, quitada}`, con `estado` en `resuelta`, `inciso_no_hallado`, `norma_no_cargada`, `articulo_no_hallado`, `ambigua`, `con_cambios`. Las asociadas al modelo son `resuelta` e `inciso_no_hallado`, sin quitar.
- **Campos de `facts` nuevos:** `condicion_verificada.lectura_propia`, `condicion_verificada.texto_mirado`, `por_que_no_se_sabe = lectura_contradice_condicion` (T-465); `externo_nota = {"marcado_por_el_modelo": true}` (T-466); `normas_citadas` con el origen de cada unidad dada al modelo: `citada`, `matriz`, `consecuencia` (T-469). Los lee T-470.
- **Archivos que son cuello de botella.** `condition.py` y `not_applicable.py`: solo T-465 (REQ-234 y REQ-235 son una sola tarea). `externals.py` y `rules.py`: solo T-466. `presentation.py` y `verifier.py`: solo T-464. `opinion_frases.py`, `opinion.py` y `_ph_ficha.html`: solo T-470. `grounds.py` y `services/evaluate.py`: solo T-469. `review.py`, `matrix_page.py`, `s2_matriz*.py` y su plantilla: solo T-468.
- **Puerta externa.** No se toca (`verifier.skip_reason`, `ai/external/guard.py`): decisión de seguridad que queda fuera de esta feature (plan, duda 2, opción a). Si una tarea cree que hay que tocarla, informa y no la toca.
- **Instrucciones al modelo.** Ninguna se edita ni se agrega. Si una tarea descubre que hace falta, se detiene y lo informa (sería verificación plena, huella nueva y revisión de instrucciones).

**Avisos para quien desarrolle.**
- Cada commit lleva su tarea y su requisito: `T-NNN (REQ-NNN): qué cambia`.
- Un test de la 028 que deje de valer por un cambio de T-465 se reescribe uno por uno y se informa; no se borra ninguno sin un test que lo reemplace.
- Una falla de la segunda lectura o de una lectura del Portal deja el punto como estaba; ante falta de dato, se conserva «no determinado» o «Para revisar».

| Tarea | Qué | Requisitos | Depende de | Estado |
|---|---|---|---|---|
| T-461 | Medir de qué causa viene cada diferencia entre ofertas del caso real, sin modificar nada, y dejar la lista de partida | REQ-233, REQ-234, REQ-235, REQ-237, REQ-238, REQ-239 | — | terminada |
| T-462 | Agregar al esquema las dos columnas nuevas, subir la versión de las reglas y copiar los artículos citados a la versión nueva de la matriz | REQ-233, REQ-238 | — | terminada |
| T-463 | Leer de la página del Portal qué requisitos de participación se presentan en forma electrónica o en Mesa de Entrada, y completar los procedimientos ya cargados | REQ-233 | T-462 | terminada |
| T-464 | Decidir el requisito de presentación en papel con el dato del Portal, igual para todas las ofertas, y pasarlo por la segunda lectura | REQ-233, REQ-239 | T-463 | terminada |
| T-465 | Tratar «no consta» con la oferta leída completa como condición que no se da, y dejar que la condición mande salvo contradicción | REQ-234, REQ-235, REQ-239 | — | terminada |
| T-466 | Hacer que un punto espere la hoja de compliance solo si el pliego nombra una consulta del catálogo, y guardar la opinión del modelo como nota | REQ-237 | — | terminada |
| T-467 | Reconocer los artículos que cita un requisito, buscarlos en la base de normativa y guardarlos en la matriz propuesta | REQ-238 | T-462 | terminada |
| T-468 | Mostrar en la matriz los artículos asociados a cada requisito, con sus avisos, y permitir quitarlos | REQ-238 | T-467 | terminada |
| T-469 | Dar al modelo primero los artículos que el requisito cita y registrar cuáles recibió | REQ-238 | T-467 | terminada |
| T-470 | Mostrar en la ficha del punto qué confirmó y qué no la segunda lectura, las dos conclusiones y la nota del modelo | REQ-235, REQ-236, REQ-237 | T-464, T-465, T-466 | terminada |
| T-471 | Probar que ningún «Cumple» nuevo se salta la segunda lectura y que ninguna regla nueva usa palabras del texto libre del modelo | REQ-239 | T-464, T-465, T-466 | terminada |
| T-472 | Aplicar las reglas nuevas a las salidas guardadas del caso real, sin evaluar, y contar por causa qué puntos cambiarían | REQ-233, REQ-234, REQ-235, REQ-237, REQ-238, REQ-239 | T-461, T-463, T-464, T-465, T-466, T-467, T-468, T-469, T-470, T-471 | bloqueada |
| T-473 | Completar el piloto, abrir la versión nueva de la matriz, evaluar las tres ofertas y medir una sola vez contra el umbral | REQ-233, REQ-234, REQ-235, REQ-236, REQ-237, REQ-238, REQ-239 | T-461, T-472 | terminada |
| T-474 | Admitir en la base la cita del Portal de clase «requisito de participación», que la regla de presentación necesita guardar | REQ-233 | T-462 | terminada |
| T-475 | Mandar a «Para revisar» el punto cuya condición quedó «no se da» por un «no consta» con párrafo copiado y sin nada del tema en la lectura del requisito | REQ-234 | T-465 | terminada |
| T-476 | Mandar a revisión el «no consta» con párrafo escrito y no encontrado, guardar en campos cerrados la respuesta del control local y usarla en la ficha, y poner al día la medición | REQ-234, REQ-236, REQ-239 | T-470, T-471, T-475 | terminada |

**Qué se puede hacer en paralelo** (sin dependencia entre sí y sin archivos compartidos):

- **Primera tanda, al empezar:** T-461, T-462, T-465 y T-466. T-461 es solo lectura y deja la lista de partida y el conteo antes de cualquier ajuste; T-462 es la única con esquema y `settings.py`; T-465 es la única que toca `condition.py`; T-466 es la única que toca `externals.py` y `rules.py`. Ninguna comparte archivos con otra.
- **Segunda tanda, cuando T-462 está integrada:** T-463 y T-467 a la vez (una toca `portal/`, la otra `tenders/proposal/`).
- **Cuando T-463 está integrada:** T-464.
- **Cuando T-467 está integrada:** T-468 (con los textos de la matriz aprobados) y T-469 a la vez (no comparten archivos).
- **Cuando T-464, T-465 y T-466 están integradas:** T-470 (con los textos de la ficha aprobados) y T-471 a la vez (la ficha y un test nuevo).
- **En secuencia, sin paralelo:** T-472 después de todo lo anterior; T-473 después de T-472. Las dos usan la GPU, de a una.

## Detalle

### T-461 · Guion de consistencia y línea de base (pieza A)

- **Requisitos:** REQ-233, REQ-234, REQ-235, REQ-237, REQ-238, REQ-239
- **Qué hay que hacer:** un comando de solo lectura, `medir_consistencia`, que (1) define en código, con datos cerrados, qué es un requisito que «difiere entre ofertas por la forma de decidir»: el resultado difiere entre ofertas y al menos un punto salió por una de las seis causas del ADR-0104, reconocida por `facts.regla`, `Result.doubt` y `por_que_no_se_sabe`, sin mirar palabras del texto libre; las diferencias por documentos distintos no cuentan; (2) lo corre sobre la corrida vigente del piloto y deja el conteo por causa de los 8 requisitos y 24 puntos, la lista de los 3 requisitos que citan un artículo y los 9 puntos, cuántas decisiones de la Comisión hay sobre el piloto, el largo de los tres artículos citados (para confirmar que `NORM_UNIT_MAX_CHARS = 1500` alcanza), cuántos puntos tienen marca del modelo sobre una consulta externa sin pasar por la segunda lectura, cuántos nombres de norma sin número aparecen, y si el procedimiento tiene página del Portal guardada. La lista de los 8 requisitos de partida se fija con la corrida actual y no se rehace después. Además compara punto por punto dos corridas, por número de requisito y cita del pliego (los ids cambian con la versión nueva), para usarla en T-473.
- **Archivos:** `evaluon/assessment/consistency.py` (nuevo), `evaluon/assessment/management/commands/medir_consistencia.py` (nuevo), `tests/assessment/test_consistency.py` (nuevo).
- **No tocar:** ningún resultado, regla, esquema ni pantalla; ninguna escritura en la base. El conteo del caso real se guarda fuera del repositorio y solo con cifras y claves.
- **Nivel de verificación:** plena (define el criterio numérico).
- **Cómo se comprueba:** `tests/assessment/test_consistency.py` con corridas inventadas armadas en el test: un requisito que difiere por una causa del ADR-0104 cuenta; uno que difiere por documentos distintos no cuenta; el conteo por causa suma lo mismo que los puntos; el comando no escribe nada (cuenta de filas igual antes y después); la salida no trae texto de documentos. El Coordinador corre el comando sobre el piloto y guarda la salida fuera del repositorio; debe dar 8 requisitos y 24 puntos, o se informa la diferencia antes de seguir.

### T-462 · Esquema y configuración compartida (pieza B)

- **Requisitos:** REQ-233, REQ-238
- **Qué hay que hacer:** una sola tarea para todo lo que toca esquema y configuración compartida. (1) Columna `requirements` (JSON, por omisión `{}`, significa «no se leyó») en `PortalProcedureData` y su migración. (2) Columna `norm_citations` (JSON, por omisión `[]`) en `Requirement` y su migración. (3) `ASSESSMENT_RULES_VERSION` a `reglas-v25`, y los tests que comparan la versión anterior. (4) `validation._copy` copia `norm_citations` a la versión nueva. `[A CONFIRMAR]` al empezar: que agregar una columna con valor por omisión a `tenders_requirement` no dispara los triggers que rechazan cambios en versiones validadas (hay precedente con `applicability`, migración 0012 de `tenders`); se prueba sobre una versión validada.
- **Archivos:** `evaluon/portal/models.py`, `evaluon/portal/migrations/00NN_*.py`, `evaluon/tenders/models.py`, `evaluon/tenders/migrations/00NN_*.py`, `evaluon/settings.py`, `evaluon/tenders/services/validation.py`, `tests/portal/test_requirements_column.py` (nuevo), `tests/tenders/test_norm_citations_column.py` (nuevo), y los tests existentes que mencionen `reglas-v24`.
- **No tocar:** ninguna regla, analizador ni pantalla; ninguna otra migración; ninguna instrucción.
- **Nivel de verificación:** plena (esquema).
- **Cómo se comprueba:** `makemigrations --check` limpio; un procedimiento y un requisito creados antes quedan con los valores por omisión; sobre una matriz validada, la migración no rompe y `open_new_version` copia `norm_citations` (un test que falla antes de `_copy` y pasa después); `tests/portal`, `tests/tenders` y los que comparan la versión de reglas.

### T-463 · Leer los requisitos de participación del Portal (pieza C)

- **Requisitos:** REQ-233
- **Qué hay que hacer:** (1) `pagina.py` suma `_read_requirements`: recorre `UC_Requistos` y, por cada fila de las tres secciones, guarda `{seccion, numero, descripcion, tipo_documento, forma}`, con `forma` por comparación exacta (sin acentos ni mayúsculas) con los dos rótulos del Portal; cualquier otro rótulo es `otra` y se conserva el texto original; la sección ausente se informa en `issues`; «Leída» distingue una sección que no estaba de una sección vacía. (2) `procedure.py`: `_FIELDS` suma el dato y `_load_procedure` lo guarda en `PortalProcedureData.requirements`; un procedimiento ya cargado se actualiza por el camino de siempre (REQ-050, con antes y después en el registro). (3) Comando `completar_requisitos_portal`: toma la página ya guardada, la lee con el mismo analizador y completa la columna **sin salir a internet**, con el enlace y la fecha de esa página, y deja un hecho de auditoría con el antes y el después; si el procedimiento se cargó desde un documento del pliego (sin `item`), lo informa y no completa nada.
- **Archivos:** `evaluon/portal/parsing/pagina.py`, `evaluon/portal/importers/procedure.py`, `evaluon/portal/management/commands/completar_requisitos_portal.py` (nuevo), `tests/portal/**` (los tests de esta tarea).
- **No tocar:** `models.py` ni migraciones (T-462), `presentation.py`, ninguna regla, el cronograma ni las garantías ya leídas.
- **Nivel de verificación:** plena.
- **Cómo se comprueba:** `tests/portal` con `portal-chico/proceso.html` (ya existe y es público) y variantes inventadas en el propio test: filas electrónicas, una de Mesa de Entrada, un rótulo desconocido (`otra`), la económica con «No se ingresaron requisitos económicos» (leída, vacía), la sección ausente (`leida` falso e `issues`); dos rótulos conocidos fijados en un test; el comando completa un procedimiento con `item`, deja el hecho con antes y después, no abre ninguna conexión y no completa uno sin `item`.

### T-464 · Regla de presentación con el dato del Portal (pieza D)

- **Requisitos:** REQ-233, REQ-239
- **Qué hay que hacer:** en `presentation.rule`, la rama del dato del Portal pasa **antes** de las guardas que dependen de la oferta (citas y lectura completa), de modo que el resultado no depende de la oferta. Tabla del plan: sin `PORTAL_MARK` sigue como hoy; una circular que toca el requisito sigue como hoy (se mira antes que el Portal); columna sin leer, lista vacía o algún requisito con forma `otra` sigue como hoy (`MARK_QUESTION`, no se decide sin dato); ningún requisito pide `mesa_de_entrada` da «Cumple» propuesto, regla `presentacion_portal_electronica`, con la cita del Portal (requisitos y su forma, ítem de origen, enlace y fecha); alguno la pide da «No determinado» con la pregunta que nombra ese requisito (sección, número), regla `presentacion_portal_mesa`. La regla nueva de «Cumple» entra en `verifier.CITED_RULES` con la cita en `combined.portal`, para que la revise la segunda lectura (plan, duda 4, opción a).
- **Archivos:** `evaluon/assessment/presentation.py`, `evaluon/assessment/verifier.py` (solo `CITED_RULES`), `tests/assessment/test_presentacion_portal.py` (nuevo).
- **No tocar:** `rules.py` (el orden de la cadena no cambia), `skip_reason` ni nada de la puerta externa, el analizador del Portal (T-463), las instrucciones.
- **Nivel de verificación:** plena.
- **Cómo se comprueba:** `tests/assessment/test_presentacion_portal.py`: el mismo requisito con tres ofertas distintas (con citas, sin citas, lectura incompleta) da el mismo resultado en las dos ramas; lista vacía, columna sin leer, forma `otra` y circular quedan como hoy; la cita del Portal lleva enlace y fecha; la regla nueva está en `CITED_RULES`. Un test que falla antes (hoy el resultado depende de la oferta) y pasa después. `tests/assessment` del área de presentación y del verificador.

### T-465 · Condición: «no consta» y manda la condición (pieza E)

- **Requisitos:** REQ-234, REQ-235, REQ-239
- **Qué hay que hacer:** en `condition.py` (y `not_applicable.py` solo si hace falta). **REQ-234:** un grupo que respondió `no_consta` con un párrafo, ninguno que respondió `si` o `no` con cita ubicada, y la oferta leída completa (`criteria.complete`) da condición «no se da», fundamento `lectura_completa`; el párrafo no decide y se guarda como `texto_mirado` solo si se ubicó en los archivos; se conserva `contradiccion` (dos o más citas en `citas`); un `si` sin cita ubicada, un grupo sin respuesta y la lectura incompleta siguen como hoy. **REQ-235:** la doble llave se parte por fundamento: con la condición fundada en cita o en dato del Portal y la lectura propia «cumple» (o con citas y datos sueltos), el punto es «No aplica» propuesto y `facts.condicion_verificada.lectura_propia` guarda la conclusión dejada de lado; con lectura propia «no cumple» o `usa_opcion = si`, el punto va a «Para revisar» por el camino de `_unsure` con `por_que_no_se_sabe = lectura_contradice_condicion`, con el nombre «Falta saber si este punto aplica» (`condicion_sin_determinar`, sin nombre nuevo, ADR-0083) y las dos conclusiones guardadas; una conclusión que no se pudo sostener (`_protected`) sigue bloqueando el «No aplica»; la condición fundada en «no consta» con lectura completa no cambia la doble llave (plan, duda 6).
- **Archivos:** `evaluon/assessment/condition.py`, `evaluon/assessment/not_applicable.py` (solo si hace falta), los tests existentes de `condition` y `tests/assessment/test_condicion_consistencia.py` (nuevo).
- **No tocar:** `externals.py`, `rules.py`, `presentation.py`, `verifier.py`, `opinion*.py`, la instrucción `condicion-v1` ni ninguna otra.
- **Nivel de verificación:** plena (lógica de evaluación).
- **Cómo se comprueba:** `tests/assessment`. Dos ofertas leídas completas con `no_consta`, una con párrafo y otra sin él: misma condición y mismo estado; un `no_consta` con dos citas sigue siendo contradicción; un párrafo no ubicado se cuenta y no se muestra como cita; condición no se da con el Portal y lectura «cumple» da «No aplica» con `lectura_propia`; con «no cumple» da «Para revisar» con las dos conclusiones; con `no_consta` y lectura completa la doble llave sigue; con lectura incompleta no se suelta; una conclusión `NO_CITATION` o `UNCORROBORATED` sigue bloqueando. Un test que falla antes y pasa después por cada requisito. Los tests de la 028 reescritos uno por uno, informados.

### T-466 · Consulta externa solo por el pliego (pieza F)

- **Requisitos:** REQ-237
- **Qué hay que hacer:** `externals.rule` decide solo con `match(texto del pliego)`; sin entrada del catálogo devuelve `None` aunque `pair.external_flagged` sea verdadero. La marca del modelo queda como `facts.externo_nota = {"marcado_por_el_modelo": true}` (`externals.note(pair)`, llamado desde `rules.apply`). Se retiran `RULE_MODEL` y la rama de `combined.doubt == EXTERNAL` sin catálogo; los puntos viejos con `externo_modelo` siguen leyéndose. Todo punto nuevo con `Doubt.EXTERNO` trae `facts.externo.consultas` no vacío.
- **Archivos:** `evaluon/assessment/externals.py`, `evaluon/assessment/rules.py`, `tests/assessment/test_externos_solo_pliego.py` (nuevo) y los tests existentes de `externals` y de `rules`.
- **No tocar:** `verifier.py` y `ai/external/guard.py` (la puerta externa, plan duda 2), `services/evaluate.py`, la ficha (T-470), el catálogo de consultas (fuera de alcance).
- **Nivel de verificación:** plena.
- **Cómo se comprueba:** `tests/assessment`. Un requisito sin entrada del catálogo marcado como externo en una sola oferta: en ninguna espera la hoja y la nota queda guardada en esa oferta; un requisito que nombra el Registro de Proveedores espera en todas las ofertas sin hoja con la consulta nombrada; todo `Doubt.EXTERNO` nuevo trae consultas; los resultados viejos con `externo_modelo` se leen. Un test que falla antes y pasa después.

### T-467 · Reconocer, resolver y guardar el artículo citado (pieza G)

- **Requisitos:** REQ-238
- **Qué hay que hacer:** (1) `norm_citations.py`, determinista y sin modelo: sobre el texto de cada cita del requisito (sin acentos ni mayúsculas) busca `art.`/`artículo` + número + inciso opcional y, en la misma oración, una norma con tipo, número y año (`decreto|disposición|ley|resolución|decisión administrativa N.º NNN/AAAA`; año de dos cifras: 50 o más es 19xx, menos es 20xx); un artículo sin norma con número y año en la misma oración, y un nombre de norma sin número, no se asocian ni se avisan. (2) Resolverlo contra `norms.Norm` con un `Document` en uso y vigente a la fecha de autorización del procedimiento, luego la unidad por artículo y, si hay inciso, la unidad hija, con los seis estados cerrados de «Definiciones compartidas» (incluido `con_cambios`: se muestra y no se da al modelo; `ambigua` y `articulo_no_hallado` no asocian nada y avisan). (3) Guardarlo en `Requirement.norm_citations` al armar el borrador (`_save` de `run.py`) con norma, unidad, versión del corpus y `corpus_version` (P8). (4) Comando `proponer_normas_citadas` que llena la columna sobre un borrador de versión nueva sin propuesta propia.
- **Archivos:** `evaluon/tenders/proposal/norm_citations.py` (nuevo), `evaluon/tenders/proposal/run.py` (solo `_save`), `evaluon/tenders/management/commands/proponer_normas_citadas.py` (nuevo), `tests/tenders/test_norm_citations.py` (nuevo), `tests/tenders/test_proponer_normas_citadas.py` (nuevo).
- **No tocar:** `models.py` ni migraciones (T-462), `validation.py`, `review.py`, la pantalla de la matriz, `grounds.py`, `NormSupport`, ninguna instrucción.
- **Nivel de verificación:** plena (datos).
- **Cómo se comprueba:** `tests/tenders` con normas inventadas cargadas en el test: «artículo 7, inciso m» de una norma cargada queda `resuelta`; sin inciso hallado, `inciso_no_hallado`; año de dos cifras (`297/03` es 2003); norma ausente, `norma_no_cargada` sin asociar nada; artículo ausente; dos unidades del mismo número, `ambigua`; unidad con cambios, `con_cambios`; artículo sin norma y nombre sin número, nada; el comando llena el borrador, no toca una matriz validada y es repetible sin duplicar.

### T-468 · Ver, confirmar y quitar el artículo en la matriz (pieza H)

- **Requisitos:** REQ-238
- **Qué hay que hacer:** `review.correct` gana el parámetro `norm_citations_removed` (los índices que se quitan), por el mismo camino que `applicability` y `depends_on`: historial con antes y después, quién y cuándo (`RequirementChange`), sin acción nueva; solo en borrador; lo que queda sin tocar al validar vale como confirmado por la validación. La matriz muestra por requisito los artículos asociados con su estado y los avisos (norma no cargada, artículo o inciso no hallado, ambigua, con cambios, cuántas unidades quedaron afuera del tope) y deja quitar cada uno. Los textos son las oraciones aprobadas por el responsable.
- **Archivos:** `evaluon/tenders/services/review.py`, `evaluon/tenders/services/matrix_page.py`, `evaluon/journey/temas/s2_matriz.py`, `evaluon/journey/temas/s2_matriz_acciones.py`, `evaluon/templates/journey/temas/s2_matriz.html`, `tests/tenders/test_review_norm_citations.py` (nuevo), `tests/journey/test_s2_matriz_normas.py` (nuevo).
- **No tocar:** `models.py`, migraciones y `validation.py` (T-462), `norm_citations.py` (T-467), `grounds.py`, la ficha del punto, ninguna instrucción.
- **Nivel de verificación:** plena en lo que decide y guarda; la presentación se revisa abriendo la matriz con datos del piloto antes de darla por terminada.
- **Compuerta:** no arranca sin los textos de la matriz aprobados por el responsable (plan, duda 9).
- **Cómo se comprueba:** `tests/tenders` y `tests/journey`. Quitar una cita guarda el cambio con antes, después, quién y cuándo; no se puede quitar en una matriz validada; el evaluador de la Comisión puede, el operador no; la matriz muestra cada estado con su aviso; una cita quitada deja de contar como asociada. El Coordinador abre la matriz y revisa todas las pantallas donde aparece el requisito.

### T-469 · Dar al modelo primero el artículo citado (pieza I)

- **Requisitos:** REQ-238
- **Qué hay que hacer:** `grounds.norm_grounds` pone primero las unidades citadas (`resuelta` o `inciso_no_hallado`, sin quitar), en el orden del texto, y después las asociadas por la matriz y las de la consecuencia; el tope sigue en 4 en total y, si hay más citadas, entran las primeras 4. La unidad citada entra con su texto completo hasta `NORM_UNIT_MAX_CHARS`, cortada en el límite de la unidad con el aviso «texto recortado». `render_norms` no cambia. `services/evaluate.py` registra en `facts.normas_citadas` qué unidades recibió el modelo y de dónde salió cada una, y en `Run.parameters` el tope. Cada evaluación sigue guardando su `NormGround` como cita `NORMA`. **Ninguna instrucción cambia**; si hiciera falta una línea de contexto en el bloque de la normativa, se detiene y se informa.
- **Archivos:** `evaluon/assessment/grounds.py`, `evaluon/assessment/services/evaluate.py` (solo el registro de las normas dadas), `tests/assessment/test_grounds_citadas.py` (nuevo) y los tests existentes de `grounds`.
- **No tocar:** `models.py`, `norm_citations.py`, `review.py`, la matriz, `prompts/`, `revision-instrucciones.md`, `tests/test_instrucciones_revisadas.py`.
- **Nivel de verificación:** plena.
- **Cómo se comprueba:** `tests/assessment`. Un requisito que cita «artículo 7, inciso m» de una norma inventada cargada: la unidad entra primera y el modelo (doble) la recibe; con cinco citas, entran las primeras 4 y queda registrado cuántas quedaron afuera; una `con_cambios`, `norma_no_cargada`, `ambigua` o quitada no llega al modelo; un texto largo se recorta con el aviso; `facts.normas_citadas` indica el origen de cada unidad; sin citas, el orden y el contenido son los de hoy (un test que falla antes y pasa después para el orden).

### T-470 · Ficha del punto: frase de la segunda lectura, dos conclusiones y nota (pieza J)

- **Requisitos:** REQ-235, REQ-236, REQ-237
- **Qué hay que hacer:** en `journey/opinion_frases.py`, la frase fija de REQ-236 para «Probablemente cumple/no cumple, a verificar», armada con campos cerrados que ya se guardan (la conclusión de la primera lectura, las citas ubicadas y `facts.verificador.respuesta` `no` o `parcial`); `falta` se muestra tal cual y nunca decide; sin `falta`, «… y no dijo qué parte». La ficha muestra además las dos conclusiones de un punto de REQ-235 y la nota «marcado por el modelo» de REQ-237, y el párrafo que el sistema miró de REQ-234 cuando se ubicó. `por_hacer` no cambia y los números no se mueven (REQ-224). La frase sale en las demás pantallas donde se muestra un punto; donde no entra, se dice.
- **Archivos:** `evaluon/journey/opinion_frases.py`, `evaluon/journey/opinion.py`, `evaluon/templates/journey/_ph_ficha.html`, `tests/journey/test_opinion_frases_032.py` (nuevo) y los tests existentes de la ficha.
- **No tocar:** `por_hacer.py`, la cuenta única y los resúmenes, las reglas de `assessment/`, `verifier.py`, la matriz.
- **Nivel de verificación:** liviana (exposición, datos ya guardados): diff, tests del área y registro corto. Lo que guardan T-465 y T-466 se verifica plenamente en sus tareas.
- **Compuerta:** no arranca sin las frases de la ficha aprobadas por el responsable como oraciones, con la tabla de ejemplos reales (plan, duda 9). Si las frases no alcanzan con datos reales, la salida es otra feature (plan, duda 3), no esta tarea.
- **Cómo se comprueba:** `tests/journey` con resultados guardados armados en el test (un `facts.verificador` simulado `parcial` y `no`, con y sin `falta`): se lee la frase fija; las dos conclusiones y la nota aparecen; los números del resumen no cambian y `controlar_numeros` da 0 diferencias en el piloto. El Coordinador abre la ficha con un punto real del piloto y revisa las demás pantallas donde aparece el punto.

### T-471 · Pruebas transversales de REQ-239 (pieza L)

- **Requisitos:** REQ-239
- **Qué hay que hacer:** solo tests. (1) Recorre `rules.RULES`: toda regla que puede dejar «Cumple» con cita está en `verifier.CITED_RULES`, o es «No aplica» (`facts.aplica = false`), o es una regla que el plan 004 ya decide por código con documentos nombrados; una regla nueva de «Cumple» sin entrar ahí hace fallar el test. (2) De punta a punta con un verificador simulado: un «Cumple» de `presentacion_portal_electronica` lleva `facts.verificador`; si responde `parcial`, el punto queda «Probablemente cumple». (3) ADR-0095: ninguna de las reglas tocadas (`presentation`, `condition`, `externals`, `norm_citations`) usa una lista de palabras sobre `explanation`, `razonamiento`, `falta` o `dato` del modelo; se revisa por inspección de las expresiones usadas, con la lista de las expresiones permitidas sobre el texto del pliego. Si un test falla por un defecto, se informa a la tarea que corresponde y no se corrige acá.
- **Archivos:** `tests/assessment/test_req239_barrera.py` (nuevo).
- **No tocar:** todo código de producto.
- **Nivel de verificación:** plena.
- **Cómo se comprueba:** el propio test en verde sobre la rama con T-464, T-465 y T-466 integradas, y rojo si se agrega una regla de «Cumple» fuera de `CITED_RULES` (se prueba con una regla de juguete dentro del test).

### T-472 · Ensayo de solo lectura sobre el caso real (pieza M)

- **Requisitos:** REQ-233, REQ-234, REQ-235, REQ-237, REQ-238, REQ-239
- **Qué hay que hacer:** sin placa y sin evaluar, aplicar las reglas nuevas a las salidas ya guardadas del piloto y contar, por causa, qué puntos cambiarían (los 24 puntos de las seis causas y los 9 puntos con artículo citado), con el comando de T-461 y un guion de solo lectura fuera del repositorio. Sirve de pronóstico con conteo y de prueba de forma: si el conteo no coincide con el esperado por T-461 por una causa, se informa antes de gastar una evaluación. Lo que depende de que el modelo vea el artículo citado (REQ-238) solo se conoce con la evaluación. Lleva el registro corto en `verificacion/`.
- **Archivos:** guion e informe fuera del repositorio; `specs/032-consistencia-entre-ofertas/verificacion/T-472.md` (solo cifras y claves).
- **No tocar:** código de producto; el texto de los casos reales no va a ningún archivo del repositorio.
- **Nivel de verificación:** plena.
- **Compuerta:** la suite del área de las tareas anteriores en verde y todas integradas. No usa la GPU, pero se corre antes de T-473 y no a la vez que otra medición.
- **Cómo se comprueba:** el registro trae el commit usado, el conteo por causa contra la línea de base de T-461 y la lista de puntos que no cambian aunque deberían, con su causa. Un error de forma frena la medición.

### T-473 · Piloto: completar, versión nueva, evaluar y medir una vez (pieza N)

- **Requisitos:** REQ-233, REQ-234, REQ-235, REQ-236, REQ-237, REQ-238, REQ-239
- **Qué hay que hacer:** a cargo del Coordinador, con el testeador evaluador. Antes: equipo enchufado, segunda lectura externa activa y tope por procedimiento suficiente (sin leer ninguna clave), ninguna otra medición en la GPU, y el conteo de decisiones de la Comisión de T-461 (con alguna decisión, se pregunta al responsable cómo trasladarla antes de evaluar, plan duda 1). Orden: (a) `completar_requisitos_portal` sobre el procedimiento; (b) versión nueva de la matriz (`open_new_version`), `proponer_normas_citadas`, la Comisión confirma o quita y valida; (c) evaluación completa de las tres ofertas, una corrida a la vez; (d) `medir_consistencia` contra la corrida de partida y `controlar_numeros`. Se mide una sola vez contra el umbral del bloque «Ritmo». Además, `medir_evaluacion` con el caso chico del conjunto dorado antes y después (P7); `correr_evals` y `medir_matriz` no se corren. El tiempo de la evaluación se compara con el de la corrida de partida. Nada se borra: la corrida nueva es otra.
- **Archivos:** informe fuera del repositorio; `specs/032-consistencia-entre-ofertas/verificacion/T-473.md` con cifras y claves, el commit medido, el commit final y que la diferencia solo estrecha reglas (si agrega un camino a «Cumple», «No cumple» o «No aplica», se repite).
- **No tocar:** el código; los ajustes van por una sola tarea de corrección aparte, tras un guion de solo lectura con el conteo por causa, hasta dos rondas. El Coordinador lee el fundamento de todos los «No aplica» nuevos de la corrida.
- **Nivel de verificación:** plena.
- **Cómo se comprueba:** las cifras contra el umbral: de 8 a 3 o menos requisitos con diferencia por la forma de decidir; puntos «Para revisar» de 20 a 18 o menos; 0 puntos a «Cumple» sin segunda lectura cuando correspondía; 0 diferencias en el control de números; volver a evaluar no tarda más que la original; ninguna llamada nueva a servicios externos (revisión del diff).

## Frases de pantalla aprobadas por el responsable (2026-12-09, «1 ok las 13 frases»)

Los corchetes marcan el dato que se completa; el resto es literal.

Matriz (T-468):
1. Artículo encontrado: «Artículo asociado: art. [N], inciso [x], de la [norma]. El sistema lo tiene a la vista al evaluar.» Con botón «Quitar».
2. Norma no cargada: «Este requisito cita la [norma], que no está en la normativa del sistema: se evalúa sin ese texto.»
3. Artículo no hallado: «Cita el artículo [N] de la [norma], pero el sistema no lo encontró en esa norma. Revise la cita.»
4. Inciso no hallado: «Se asoció el artículo [N] completo: el inciso [x] no se pudo ubicar.»
5. Artículo con modificaciones vigentes: «El artículo [N] tiene modificaciones vigentes: se muestra, pero el sistema no lo usa al evaluar.»

Ficha (T-470):
6. Presentación, el Portal no pide papel: «Cumple. El Portal no pide presentar nada en Mesa de Entrada: los [N] requisitos que lista dicen "Requiere adjuntar documentación electrónica".»
7. Presentación, el Portal pide papel: «Para revisar. El Portal pide presentar en Mesa de Entrada el requisito [sección] [N]. ¿Consta esa presentación?»
8. No aplica aunque la lectura decía «cumple»: «No aplica. Este punto rige solo si [condición], y [el Portal muestra | la oferta dice] que no. La lectura del requisito había concluido que cumple.»
9. Condición no se da pero la lectura dice «no cumple»: «Falta saber si este punto aplica. [El Portal muestra | La oferta dice] que la condición no se da, pero la lectura concluyó que no cumple. Indique si el punto rige para esta oferta.»
10. «No consta» con párrafo: bajo la opinión, «Lo que el sistema miró: [párrafo de la oferta], [archivo] y página [n].»
11. Probablemente cumple, confirmado en parte: «La lectura concluyó que cumple según [archivo], página [n]. La segunda lectura lo confirmó en parte; no confirmó: [lo que la segunda lectura dijo que falta].»
12. Probablemente cumple, sin confirmación: «La lectura concluyó que cumple según [archivo], página [n]. La segunda lectura no lo confirmó: [lo que dijo que falta].»
13. Nota de consulta externa: «Nota: al leer esta oferta, el sistema opinó que esto podría verificarse con una consulta externa. El pliego no lo pide así, y por eso el punto se evalúa con lo que trae la oferta.»

Aprobadas el 2026-12-10 («Están ok todas»):
14. Cita dudosa (matriz): «La cita del artículo [N] de la [norma] puede corresponder a más de un texto del sistema: no se asoció ninguno. Revise la cita.»
15. Más artículos que el tope (matriz): «Cita [N] artículos: al evaluar, el sistema usa los primeros 4 del texto y no usará [M].»
16. Caso riesgoso de la condición (ficha): «Falta saber si este punto aplica. La lectura no encontró que se dé la condición, pero copió un párrafo de la oferta que conviene mirar. Indique si el punto rige para esta oferta.» Debajo, la frase 10.
17. Artículos a la vista (ficha, «Ver el detalle»): «Al evaluar este punto, el sistema tuvo a la vista: [norma, art. N] y [norma, art. N].» Si quedaron artículos afuera por el tope: «Quedó afuera 1 artículo citado por el requisito, por el límite de lo que se le da a leer al sistema.»
La frase 7 queda como salió: empieza «Sin dato suficiente para decidir.» y nombra «el requisito [técnico | administrativo | económico] [N]».

Aprobada por delegación (ADR-0106, punto 5), párrafo escrito y no encontrado (ficha): «Falta saber si este punto aplica. La lectura no encontró que se dé la condición, pero escribió un párrafo que el sistema no pudo ubicar en los archivos de la oferta. Indique si el punto rige para esta oferta.»

T-472 (ensayo sin placa) no se hace: la reemplaza la prueba directa con la oferta más chica dentro de T-473 (ADR-0106, punto 6). Figura «bloqueada» porque el tablero no tiene un estado «retirada».

## Cierre (Coordinador)

Después de la medición de la feature (T-473), como paso aparte: activar en el piloto la etapa del verificador externo y medir cuántos «Cumple» objeta (ADR-0104, punto 10). No se mezcla con la medición de la feature.


Además de la suite completa, el control de números, la auditoría y el tablero: rehacer el documento del procedimiento con el caso real (capturas, mapa de números y anexo de hallazgos) y hacerlo verificar dato por dato, porque esta feature mueve los números y agrega textos en pantalla (pedido del responsable del 2026-12-09). El documento es local y no va al repositorio.
