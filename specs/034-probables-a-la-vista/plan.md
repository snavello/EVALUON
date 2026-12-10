# Plan 034 · «Probablemente cumple» y «Probablemente no cumple», a la vista

Estado: aprobado por delegación del responsable el 2026-12-10 («Trabaja con autonomía y termina de una vez sin consultarme, nos la pasamos haciendo y aprobando planes y no se avanza»); incluye los nombres, marcas y frases de pantalla del anexo · Fecha: 2026-12-10

Spec: `specs/034-probables-a-la-vista/spec.md` (REQ-246 a REQ-252; en borrador, el responsable aprobó la definición y está por aprobar la spec: si la spec cambia, se ajusta este plan). Decisión de origen: ADR-0109. Carril completo (ADR-0081): toca cómo se nombra y se cuenta el resultado de un punto y qué decide la Comisión sobre él. Los estilos van con verificación liviana.

## Resumen del enfoque

La clasificación es una **lectura de lo ya guardado**, sin tocar la base ni volver a evaluar (REQ-252). Una sola función, `evaluon/assessment/inclination.py`, mira solo campos cerrados (la respuesta de cada grupo de lectura, las citas ubicadas, las reglas del Portal, el motivo de la duda) y dice si un punto «Para revisar» se inclina a cumple, a no cumple o a ninguno (ADR-0095: ninguna regla lee palabras del texto libre del modelo). `journey/por_hacer.py` la usa para nombrar la causa del punto (`pc` o `pn`, que ya existen) y `journey/cuenta.py` pasa esas dos causas a dos estados propios. Como todas las pantallas ya toman el estado de `por_hacer`/`cuenta`, los siete números salen de un solo lugar. La medición (`consistency.py`) usa la misma función.

Lo que cambia, en cinco partes:

1. **La función de clasificación** (nueva, pura, con una sola consulta a la base para todos los puntos de una pantalla).
2. **El cableado en `por_hacer`**: `pc` y `pn` dejan de salir de «sin corroborar más conclusión de la primera lectura» y salen de la función. La evidencia pasa a ser un argumento **obligatorio** de `bucket` y `visible_state`, para que ninguna pantalla pueda nombrar un punto sin ella y diverger en silencio.
3. **La cuenta de siete estados** en `cuenta.py` y en todos los lugares que hoy enumeran cinco.
4. **La ficha**: una oración con la evidencia y la duda, y qué hace «Confirmar» en un probable.
5. **Estilos y controles de números**.

No cambia ninguna instrucción al modelo, no hay pedidos nuevos al modelo ni al servicio externo, y **no hace falta ninguna columna ni migración** (ver «Modelo de datos»).

## Lo que se verificó en el código (y difiere de lo supuesto)

| Qué | Dónde | Hallazgo |
|---|---|---|
| La cuenta única | `evaluon/journey/cuenta.py` | `ESTADOS = (cumple, no_cumple, no_aplica, revisar, espera)`; `_DE_CLAVE` lleva cada clave de `por_hacer` a un estado; todo lo demás (`PorOferta.cantidades`, `totales`, `filas`, `diferencias`) recorre `ESTADOS`: agregar dos estados se propaga solo en esas funciones. `Punto.propuesto` vale `estado in (cumple, no_cumple, no_aplica)` y sin decisión. |
| La causa de cada punto | `evaluon/journey/por_hacer.py` | `cause_of(result, quoted)` devuelve `pc`/`pn` hoy solo si `Result.doubt == sin_corroborar` y `first_conclusion(facts)` da una conclusión. `bucket(cell, quoted)` y `visible_state(cell, waiting, quoted)` reciben solo los ids con cita de la oferta (`PorHacer.citados`, una consulta). Ninguna de las dos mira `Step`. |
| `pc` y `pn` hoy están en `SIN_DETERMINAR`, en `CAUSAS_DE_FALTA`, en `TONOS` (`nd`) y en `EN_CUENTAS` | `por_hacer.py` | Los once resultados de `por_hacer` (invariante 1 de su docstring) siguen siendo once: lo que cambia es que `cuenta` lleva `pc` y `pn` a estados propios en vez de a `revisar`. |
| Quién llama a `visible_state` o `bucket` sin pasar por `PorHacer.estados` | `temas/s2_matriz.py:626`, `temas/s4_preguntas.py:421`, `temas/s4_propuesta.py:212 y 674`, `views/cuadro.py:74` (`estado_de`), `opinion.py:687` (`cell_name`), `por_hacer.export_names`, `assessment/consistency.py:421` (`screen_states`) | Todos tendrán que recibir la evidencia. Son los lugares donde el número podría diverger. |
| La confirmación en conjunto | `journey/bloque.py:81` | Solo toma puntos cuyo estado es `por_hacer.OK` o `por_hacer.NA`. Un probable no entra por construcción; se agrega un test que lo fija. |
| `Result` y `Step` no se modifican | `assessment/models.py`, migración `0002_triggers.py` | `assessment_result` y `assessment_step` tienen disparadores de solo inserción. No se puede «agregar un dato derivado» a lo guardado sin una tabla nueva. |
| Los campos cerrados que usa la definición | `assessment/services/evaluate.py:976-988` | `Step.parsed` (de un paso de grupo) guarda `resultado` (el del modelo), `resultado_derivado`, `citas_ubicadas` (lista de `{documento, pagina, inicio, fin, ...}`) y `citas_portal`. Las condiciones guardan `resultado_modelo`, `resultado` y `cita` (`evaluate.py:833`) y viajan en `Result.facts.condiciones`. |
| Los pasos de un par | `Step` (`run`, `offer`, `requirement`, `purpose`, `group_index`, `retry_of`, `parsed`) | Un `Result` tiene único `(run, requisito)`. Sus pasos de grupo son los `Step` de ese `run` y requisito con `purpose = grupo`; de cada `group_index` vale el de mayor `id` (el último intento). `parsed` puede ser nulo o de una forma anterior. |
| La decisión de la Comisión | `assessment/services/review.py` | `confirmar` sobre un resultado `no_determinado` deja el resultado efectivo en `no_determinado`: un punto «confirmado» así sigue sin resultado. `corregir` exige un resultado distinto del propuesto y una nota. Ver «REQ-250». |
| El límite de consultas | `tests/journey/test_queries.py` | `LIMITS` por pestaña (+15 % de lo medido) y una prueba de escala (50 y 100 requisitos: como máximo +10 %). La clasificación suma **una** consulta por pantalla, y ninguna si no hay puntos candidatos. |
| Lo que no pude comprobar | — | No hay base ni caso real en este puesto: los números del guion del 2026-12-10 (10 / 0 / 12 / 3) se toman de la spec y del encargo, y se repiten en el ensayo de la pieza M antes de programar la interfaz. |

## Componentes y diseño por requisito

### La función de clasificación (REQ-246, REQ-247, REQ-248, REQ-252)

**Dónde vive: en la capa de exposición, calculada al leer.** Recomiendo la opción (a) del encargo. Archivo nuevo `evaluon/assessment/inclination.py` (en `assessment` y no en `journey` para que lo usen sin cruce de capas la medición, `por_hacer` y la ficha). Constante `INCLINATION_VERSION = "probables-v1"`.

Por qué (a) y no (b):

- (b) «guardarla al evaluar» **no sirve para lo ya guardado**: los resultados y los pasos son de solo inserción (disparadores), así que lo viejo igual habría que calcularlo al leer, o agregar una tabla derivada con un comando. Se tendrían dos caminos para el mismo dato, y un número guardado puede quedar desactualizado respecto de la regla (P1: la diferencia entre código y guardado se deja sin corregir).
- (a) cumple REQ-252 tal cual: se despliega y los números nuevos aparecen sin evaluar. Lo que se pierde: la regla se recalcula en cada pantalla (una consulta, memorizada por pedido) y no hay un valor guardado por punto. Para P6 se compensa registrando la inclinación y su versión en el evento de auditoría cuando la Comisión decide sobre un probable (ver «Registro de auditoría»).
- Costo en consultas: **+1** por pantalla que calcula estados (se pide una vez por pedido, junto con `PorHacer.citados`, y se memoriza con `memo.once`), **0** si ningún punto es candidato, y no crece con la cantidad de requisitos (una consulta para todos). La ficha de un punto reutiliza la memoria de la página o hace una consulta propia. Con el caso chico de `test_queries.py`, `LIMITS` sube a lo sumo en 1 por pestaña, y se explica en el test; la prueba de escala debe seguir pasando sin cambiar su umbral.

**Qué puntos son candidatos.** Los que hoy cuentan como «Para revisar» sin intervención de una persona: el resultado guardado es `no_determinado`, no esperan el informe técnico ni la hoja (`ESP`/`DF` no cambian: REQ-252), la Comisión no decidió (`cell.state` es `PENDING`: un punto confirmado, corregido o rechazado conserva su decisión y no se reclasifica) y la causa no es `nse` («no se pudo evaluar»: sus pasos no son una lectura). `Falta el documento` (`sin_documento`) no es candidato porque su resultado guardado no es `no_determinado`.

**Qué dato usa cada regla** (todo cerrado; ninguna lista de palabras):

| Evidencia | Se da cuando | Campo y dónde |
|---|---|---|
| Para cumple, por lectura | Algún grupo (el último intento de cada `group_index`) con `Step.parsed.resultado == "cumple"` **y** (`len(parsed.citas_ubicadas) > 0` o `len(parsed.citas_portal) > 0`) | `Step.parsed` (de `purpose = grupo`). Se usa `resultado` (lo que respondió el modelo) y **no** `resultado_derivado`: el punto (6,1) del caso entra solo así (decisión del responsable, ADR-0109). |
| Para cumple, por el Portal | `Result.facts.regla` es `portal_cumple`, `portal_cita_agregada` o `portal_cubre_parte` **y** el resultado tiene al menos una `Citation` de clase `portal` | `Result.facts.regla` y la tabla `Citation` (una consulta para todos, como `basis.offer_quoted`). |
| Para no cumple | Algún grupo con `parsed.resultado == "no_cumple"` o `parsed.resultado_derivado == "no_cumple"`; o alguna `facts.condiciones[i]` con `resultado_modelo` o `resultado` igual a `no_cumple`; o `Result.outcome == no_cumple`; o `Result.doubt == contradiccion`; o `facts.condicion_verificada.por_que_no_se_sabe` en (`contradiccion`, `lectura_contradice_condicion`) | `Step.parsed`, `Result.facts`, `Result.outcome`, `Result.doubt`. Nota: para no cumple **no** se exige cita (la definición aprobada no la pide); la ficha lo dice (ver anexo, frase 3). |

**Resultado de la función.** `inclination(evidence) -> "cumple" | "no_cumple" | ""`: con la primera evidencia y sin la segunda, `cumple`; al revés, `no_cumple`; con las dos o ninguna, vacío (sigue «Para revisar» con su motivo de hoy: REQ-248). El objeto `Evidence` guarda también las dos banderas por separado, para que la ficha muestre las dos cuando están las dos.

**Forma del código** (solo la firma que se necesita compartir):

- `Evidence` (inmutable): `for_cumple`, `for_no_cumple`, `readable` (ver «Resultados viejos»), `version`.
- `of_results(results) -> {id del resultado: Evidence}`: **una** consulta para los pasos de grupo de todos los resultados dados (por `run_id` y `requirement_id`, con la clave `resultado`, `resultado_derivado` y el largo de las dos listas de citas leídos como claves del JSON, sin traer `request`, `raw_output` ni la instrucción) y una para las citas del Portal. En Python elige el último paso de cada grupo y decide.
- `cites_of(result) -> {...}`: solo para la ficha, el primer grupo «cumple» con su `documento`, `pagina` y rango; no se usa en listas.
- `inclination(evidence)`: la regla de arriba, sin consultas.

**Resultados viejos (corridas anteriores sin algunos campos).** Un campo ausente cuenta como «no hay evidencia» en ese sentido. Pero ausencia de evidencia en contra no puede fabricar un «Probablemente cumple»: la evidencia para cumple solo vale si el punto tiene la forma actual, es decir si algún paso de grupo trae la clave `resultado_derivado` (los de antes de T-237 no la traen) o si la evidencia es una regla del Portal. Un punto de forma anterior queda «Para revisar» y la medición lo cuenta aparte (`formato_anterior`). `facts.contraste` no entra en la regla: se muestra en la ficha como hoy. Un test construye pasos con `parsed` nulo, sin `resultado_derivado`, y con claves faltantes, y comprueba que el punto queda sin inclinación y que la función no lanza.

**Qué pasa con un punto con decisión de la Comisión.** Si ya hay confirmación, corrección o rechazo, la clasificación no se aplica: vale su decisión (REQ-250: lo decide la Comisión). Un probable al que la Comisión llamó `corregir a Cumple` pasa a «Cumple» decidido, igual que cualquier punto.

**Relación con los «propuestos» y con la confirmación en conjunto.** «Propuesto» es el nombre de lo que el sistema propone como «Cumple», «No cumple» o «No aplica» y espera confirmación (`_PROPONE`). Un probable **no** es propuesto: es su propio estado, no suma a `Cuenta.propuestos`, no entra en la línea «De esos N, la Comisión confirmó C» y `bloque.py` no lo ofrece (solo toma `OK` y `NA`). Test: con un probable y propuestos, la confirmación en conjunto confirma solo los propuestos.

**Relación con los puntos que esperan documento.** `visible_state` ya manda a `ESP` todo punto de una fila técnica sin el ok del informe, aunque tenga lectura (`SIN_DETERMINAR` incluye `pc`/`pn`), y `DF` es la hoja de compliance. La clasificación solo se aplica después, a los que no esperan: los 26 «Espera un documento» no cambian aunque tengan evidencia.

### REQ-246 y REQ-247 · las dos clasificaciones

Se resuelven con la tabla de evidencia de arriba. Ejemplos de prueba (todo inventado, P4): un grupo con `resultado = cumple` y una cita ubicada, resultado `no_determinado` con `doubt = sin_corroborar` → `cumple`; el mismo sin cita ubicada ni del Portal → vacío; un grupo con `resultado = cumple` y `resultado_derivado = no_determinado` con cita → `cumple` (caso 6,1); una condición con `resultado = no_cumple` y ninguna lectura «cumple» con cita → `no_cumple`; `doubt = contradiccion` con cita «cumple» → vacío (las dos).

### REQ-248 · dos sentidos o ninguno

Con evidencia en los dos sentidos o sin ninguna, `cause_of` devuelve lo de hoy (`ne`, `ei`, `cs`...), y el punto cuenta en «Para revisar» con su motivo. La ficha muestra las dos evidencias cuando están las dos (anexo, frase 4). Es el único caso donde la ficha agrega algo a una situación que ya existe (13, 24...): se agrega una línea, no se cambia la situación.

### REQ-249 · siete resultados en una sola cuenta

`cuenta.py` agrega `PROB_CUMPLE = "prob_cumple"` y `PROB_NO_CUMPLE = "prob_no_cumple"`, mapeados desde `por_hacer.PC` y `PN` (`_DE_CLAVE`); `REVISAR` deja de incluirlos. El orden de `ESTADOS` es el de la tabla de la spec: Cumple, Probablemente cumple, No cumple, Probablemente no cumple, No aplica, Para revisar, Espera un documento (se mantiene «Cumple» primero porque `views/cuadro.py:201` usa `ESTADOS[1:]`). `diferencias` pasa a decir «los siete estados».

`PorHacer.para_revisar` resta los probables (por decidir con causa `pc` o `pn`); si no, el número del menú y «Para revisar» contarían dos veces. Se agrega `PorHacer.probables` (sin decidir). Un filtro extra `PROBABLES` («Probables, a verificar») abre los dos juntos, como `PROPUESTOS`.

**Todos los lugares que enumeran los cinco estados y qué cambia en cada uno** (verificados por búsqueda de `ESTADOS`, `NOMBRES`, `revisar`, `pc`, `pn`, `Probablemente`):

| Archivo | Qué cambia |
|---|---|
| `evaluon/journey/cuenta.py` | Los dos estados, `_DE_CLAVE`, `NOMBRES`, `FILTROS_EXTRA` (`PROBABLES`), `Falta` nueva `F_VERIFICAR`, `filas` (filtro `PROBABLES`), `diferencias` (siete), docstring. `Punto.propuesto` sigue falso para un probable. |
| `evaluon/journey/por_hacer.py` | `cause_of`, `bucket`, `visible_state` con la evidencia obligatoria; `PorHacer.evidencias` (una consulta, memorizada); `estados` la usa; `para_revisar`; `probables`; `export_names`; nombres `RESULTADOS[PC]` y `[PN]` sin «, a verificar» (decisión D-2) y `EN_CUENTAS`; tonos nuevos en `TONOS`. |
| `evaluon/assessment/consistency.py` | `screen_states` usa la misma función y los siete estados; el informe cuenta los siete y lista (requisito, oferta) de cada probable, y los de formato anterior. |
| `evaluon/journey/resumen_evaluador.py` | `_filas`, `tabla`, `build.totales`, `leyenda` y `filtro_de` recorren `ESTADOS`: solo cambia el texto de las líneas de «Qué falta para dictaminar» (`lineas`: línea `F_VERIFICAR`, ver anexo), el título de la lista (`titulo_de` usa `NOMBRES_EXTRA`) y `_menu` (suma lo probable al número del menú, decisión D-4). `DEFECTO` sigue «Para revisar». |
| `evaluon/templates/journey/_resumen_evaluador.html` (línea 44 y la tabla) | Leyenda y siete columnas; el texto «Para revisar: el sistema no pudo decidir solo» pasa a la frase aprobada (anexo). |
| `evaluon/templates/journey/_tabla_estados.html` y `evaluon/journey/detalle_evaluacion.py` | La misma tabla de siete columnas en «Resultado por oferta» (`resumen_evaluador.tabla`); `detalle_evaluacion.py:38` arma la nota de causas: `pc`/`pn` salen de las causas de «Para revisar». |
| `evaluon/journey/ofertas_simple.py` (línea 93) y `evaluon/templates/journey/_ofertas_simple.html` | La tarjeta de «Ofertas» lleva siete números; `ofertas_simple.css` pasa la grilla `os-estados` de cuatro columnas más una a siete (ver estilos). |
| `evaluon/templates/journey/_lista_puntos.html` (línea 8) | La lista literal `'cumple no_cumple no_aplica revisar espera propuestos'` debe incluir los dos estados y `probables`. |
| `evaluon/journey/views/cuadro.py` | `FILTROS` (chips de estado, ya recorre `ESTADOS`), `filtro_pedido`, `CAUSAS[REVISAR]` (se quitan `probablemente-cumple` y `probablemente-no-cumple`), `TEXTO_CELDA` (marca y tono de las dos causas), `DE_FILTRO_VIEJO` (los enlaces viejos `?causa=probablemente-cumple` pasan a `?estado=prob_cumple`), `_columnas` (pie por oferta, `ESTADOS[1:]`), `_nota` (los dos estados dicen «a verificar por la Comisión», no «propuesto por el sistema»), `estado_de` (recibe la evidencia). |
| `evaluon/templates/journey/cuadro.html` (líneas 83 y 88) | Pie por oferta y leyenda de marcas: agrega los dos y su marca. |
| `evaluon/journey/proceso/frases.py` | `_VERBOS`, `renglon_paso4`, `nota_paso4` (el reparto agrega los dos; `reparto[-1]` sigue siendo «Espera un documento» porque `ESPERA` queda último), `renglon_paso6` (agrega «N probables a verificar»), `_causas_de_revisar`. |
| `evaluon/journey/proceso/acciones.py` (línea 417) y `proceso/calculo.py` (línea 365) | `_DE_LA_CUENTA` suma `F_VERIFICAR`; «todavía tiene puntos para revisar, propuestos o…» suma probables. |
| `evaluon/journey/views/portada.py` (línea 516) | La lista de `estados` para los filtros de la portada usa `ESTADOS` + `PROBABLES`. |
| `evaluon/journey/stages/matriz_evaluacion.py` (líneas 65 a 109) | El número del menú: `Counts.points` y el texto suman los probables (D-4). Tiene que decir lo mismo que `resumen_evaluador._menu`. |
| `evaluon/journey/temas/s4_propuesta.py` (líneas 74, 209, 268, 293, 664, 687, 733), `s4_preguntas.py` (líneas 200, 421, 579, 633), `s4_descartes.py` (líneas 227, 279), `s2_matriz.py` (líneas 626, 640, 674) | Reciben la evidencia donde llaman a `visible_state`; los mosaicos de causa de `pc` y `pn` cambian de tono; `s4_descartes.py:279` (`undecided`) y `s4_preguntas.py:590` (`lista_url`) suman los probables a lo que hay por decidir. |
| `evaluon/journey/tablero/charts.py`, `tiles.py`, `ingreso.py`, `templates/journey/graficos/_donuts.html` | Las donas ya llevan `pc` y `pn` como causas propias: solo cambian sus tonos (`DONUT_TONES` toma `TONOS`). |
| `evaluon/journey/opinion.py` y `opinion_frases.py` | La ficha: situación 20 se reemplaza (ver REQ-251); `TONE_LOOK` suma los dos tonos nuevos; `cell_name`, `point_cause`, `undetermined_name`, `look_of`, `outcome_name` reciben la evidencia. |
| `evaluon/journey/control.py`, `control_cuadro.py`, `control_detalle_evaluacion.py`, `control_ofertas.py`, `control_proceso.py` | «Los cinco estados» pasan a «los siete»; `control_proceso.detalle_paso_4` agrega las dos expresiones (`probablemente cumpl`, `probablemente no cumpl`: ojo, `cumpl` solo ya no es único) y `detalle_paso_6` cuenta el número nuevo para que «números de más» siga en 0; `control_cuadro.py:61` ya no desglosa `pc`/`pn` como causas de «Para revisar». |
| `evaluon/static/diseno/tokens.css`, `resumen_evaluador.css`, `cuadro.css`, `ofertas_simple.css`, `opinion.css` | Colores y marcas (ver «Colores y marcas»). |
| `evaluon/second_pass/eligibility.py:32` | `READING_CAUSES` sigue usando `CAUSAS_DE_FALTA` (incluye `pc`/`pn`): no cambia nada, pero se prueba que la segunda lectura de un punto no se altera. |
| Exportaciones (`temas/s4_exportar.py` → `por_hacer.export_names`) | Un probable se exporta con su nombre nuevo; el resto de la exportación sigue diciendo lo de siempre (ADR-0083, consecuencias). |
| Pantallas viejas y archivos exportados que dicen «No determinado» | No se tocan (fuera de alcance, como hasta ahora). |

**Colores y marcas** (el color nunca va solo: lleva su nombre y su marca; todo con tokens, tema claro y oscuro):

| Estado | Color | Marca en el Cuadro | Barra |
|---|---|---|---|
| Cumple | verde (`--ok`) | ✓ | verde liso |
| **Probablemente cumple** | verde claro: fondo `color-mix(--ok 12%, --bg)`, texto `--ok-ink`, **borde punteado** | **✓?** | verde con rayas diagonales |
| No cumple | rojo (`--no`) | × | rojo liso |
| **Probablemente no cumple** | rojo claro: fondo `color-mix(--no 12%, --bg)`, texto `--no-ink`, **borde punteado** | **×?** | rojo con rayas diagonales |
| No aplica | gris (`--s2`) | sin marca | gris liso |
| Para revisar | ocre (`--nd`) | ? | ocre liso |
| Espera un documento | azul (`--pe`) | … | azul liso |

Se agregan a `tokens.css` solo los fondos nuevos (`--okp-bg`, `--nop-bg`), a modo de `--ok-bg`; el contraste del texto sobre el fondo nuevo se comprueba con el mismo chequeo que ya cubre los otros tonos (mínimo 4,5 a 1, claro y oscuro). Nombres de clase compartidos para que las piezas de plantilla y de estilo se hagan por separado: `rv-e-prob_cumple`, `rv-e-prob_no_cumple`, `rv-c-*`, `rv-b-*` (resumen y barra), `cu-cel[data-causa="pc"]` y `[data-causa="pn"]` (Cuadro), `os-e` con siete columnas (tarjeta de «Ofertas»), `r-prob-cumple` y `r-prob-nocumple` (caja de la ficha), `TONOS[PC] = "okp"` y `TONOS[PN] = "nop"`.

### REQ-250 · un probable no cuenta como «Cumple» ni «No cumple» y lo decide la Comisión

- **Cuenta:** un probable es su propio estado: no suma a «Cumple» ni «No cumple», no es «propuesto» y no entra en la confirmación en conjunto (arriba).
- **Qué hace «Confirmar» en su ficha.** Hoy la ficha de cualquier punto ofrece Confirmar, Corregir y Rechazar (`_ph_ficha.html`, línea 76 en adelante), pero `confirmar` sobre un `no_determinado` lo deja `no_determinado`: «confirmar» un probable no lo movería. Recomiendo (decisión D-3): en la ficha de un probable el botón dice **«Confirmar que cumple»** (o «que no cumple») y registra, con las funciones que ya existen, una decisión `corregir` al resultado en que se inclina (`review._decide(..., Action.CORREGIR, outcome_after=...)`), con una nota fija editable («Confirmo lo que encontró el sistema.») y `extra_detail = {"probable": {"inclinacion": ..., "version": "probables-v1"}}` en el evento de auditoría. **Corregir** ofrece los otros resultados y **Rechazar** queda como hoy (el punto pasa a «Sin resultado»). La vista valida del lado del servidor que el punto sigue siendo un probable de ese signo (vuelve a calcular la inclinación) antes de registrar; si cambió, rechaza con el mensaje «Hay una evaluación más nueva…» ya existente. Sin esquema nuevo.
- Test: la ficha de un probable ofrece los tres botones; Confirmar lo pasa a «Cumple» decidido y deja el evento con el detalle; un probable nunca aparece en `bloque.confirmables`.

### REQ-251 · la ficha dice la evidencia y la duda en una oración

La oración sale de campos cerrados y de frases fijas (anexo, frases 2 y 3). Qué llena cada hueco:

| Hueco | Campo cerrado |
|---|---|
| «archivo», «página» | `inclination.cites_of(result)`: el `documento` y la `pagina` de la primera cita ubicada del primer grupo con `parsed.resultado = cumple` (título del documento de la oferta). Si hay más de una, «y N más». |
| «según el dato del Portal…» | La regla (`facts.regla`) y el rótulo de la `Citation` del Portal (`portal_kind`) con su enlace y fecha de consulta (`portal/_fuente_dato.html`, P3). |
| «La duda» | La tabla fija de `opinion.DOUBT_PHRASES` (frases ya aprobadas en la 026) por `Result.doubt`; para la regla `condicion_sin_determinar`, «falta saber si este punto aplica». **Nunca** el texto libre del modelo ni de la segunda lectura. |
| Lo que dijo la segunda lectura | `facts.verificador.respuesta` (`parcial` o `no`) con las frases 11 y 12 de la 032 que ya existen (`_second_reading`): el campo `falta` se **muestra** tal cual, nunca decide. Si no hay segunda lectura, la línea no sale. |

P3 pide el fragmento y no solo el archivo y la página: la cita del grupo se guarda con el rango del texto canónico (`inicio`, `fin`). La ficha agrega el fragmento literal, recortado de la lectura, plegado dentro de «Ver el detalle» (decisión D-6). En un caso como (6,1), donde el resultado final perdió la cita, el fragmento sale del paso y no de `Result.citations`: es el motivo por el que `cites_of` lee el paso.

### REQ-252 · sin volver a evaluar

La clasificación es una lectura. El despliegue no corre ninguna evaluación ni migración. `ASSESSMENT_RULES_VERSION` no cambia (no cambia ninguna regla de evaluación) y tampoco ninguna instrucción al modelo. Test: las filas de `assessment_result` y `assessment_step` son idénticas antes y después de abrir las pantallas, y un punto que espera el informe técnico sigue «Espera un documento» con o sin evidencia.

## Modelo de datos

Ninguno. No hay tablas ni columnas nuevas ni migraciones: `Result` y `Step` son de solo inserción, la clasificación se calcula al leer (ver «La función de clasificación»), y la inclinación que se muestra a la Comisión no se guarda por punto. Lo único que se agrega al registro es el detalle del evento de auditoría de una decisión sobre un probable (ver abajo), que usa el campo `detail` que ya existe. Una sola pieza toca `settings.py` si hiciera falta: no hace falta.

## Flujo de IA

La feature no usa IA nueva y no agrega pedidos.

- **Ingesta, recuperación y reordenamiento:** no cambian.
- **Generación:** ninguna instrucción al modelo ni a la segunda lectura cambia. `tests/test_instrucciones_revisadas.py` no se toca.
- **Cita:** el sistema muestra una cita que ya existe (el recorte literal ubicado en el archivo, ADR-0090), leída del paso. No se crea ninguna cita nueva ni se interpreta texto libre.
- **Abstención:** sin evidencia, o con evidencia en los dos sentidos, el punto sigue «Para revisar» (P3: sin fundamento, «no determinado»). Un probable no es una afirmación: lleva su fundamento a la vista y espera la decisión de la Comisión.
- **P4:** todo local; nada sale del equipo; el camino de pliegos y ofertas no depende de ningún servicio externo.

## Registro de auditoría (P6)

| Qué | Dónde queda |
|---|---|
| Qué evidencia tenía un punto cuando se mostró como probable | No se guarda por punto: se vuelve a calcular de los pasos y resultados guardados, que no cambian. La versión de la regla es `INCLINATION_VERSION` y sale en el informe de `medir_consistencia`. |
| La decisión de la Comisión sobre un probable | `Decision` (acción, resultado, nota, quién y cuándo) y el evento `EVAL_DECISION` con `detail.probable = {inclinacion, version}`. Con eso se reconstruye por qué el punto se llamó probable cuando se decidió. |
| Qué pantalla mostró qué | Nada nuevo: no hay un valor guardado; el control de números de la verificación deja los siete números por pantalla. |

Si la regla de la inclinación cambia en una feature futura, las pantallas recalculan con la regla nueva y las decisiones ya registradas conservan su versión: por eso `INCLINATION_VERSION` va en el evento.

## Prueba sobre el caso real (solo lectura, una medición)

Sin caso inventado, como en la 030 y la 032 (ADR-0103, punto 2; ADR-0104, punto 7): los tests usan datos inventados escritos en el propio test (P4) y la prueba de forma es el caso real, sin evaluar.

**Umbral, copiado de la spec y escrito antes de medir:**

| Resultado | Hoy | Para aprobar |
|---|---|---|
| Cumple | 22 | 22 |
| Probablemente cumple | 5 (dentro de «Para revisar») | 10: (3,1) (3,2) (3,3) (5,1) (6,1) (7,3) (13,1) (17,3) (23,2) (23,3) |
| No cumple | 0 | 0 |
| Probablemente no cumple | 0 | 0 |
| No aplica | 23 | 23 |
| Para revisar | 25 | 15 |
| Espera un documento | 26 | 26 |

Los siete suman 96 en todas las pantallas y `controlar_numeros` da 0 diferencias.

**Pasos** (una sola medición; como máximo dos rondas de ajuste, ADR-0024 y ADR-0025; los hallazgos de una ronda van en una sola tarea):

1. **Ensayo de solo lectura (pieza M), antes de programar la interfaz.** `medir_consistencia` gana un modo que aplica `inclination.of_results` a la corrida vigente y escribe, **solo con números** (nunca texto de documentos): cuántos puntos dan `cumple`, `no_cumple`, las dos, ninguna, formato anterior, y la lista de (requisito, oferta) de cada probable, comparada con la lista exacta de la spec. Informa además cuántos de los 10 vienen de cada causa cerrada (`facts.regla`, `Result.doubt`) y cuántos de los 5 `pc` de hoy están entre los 10. Con eso se confirma, antes de gastar una pantalla, que la función reproduce el guion (ADR-0095, punto 1).
2. Si el ensayo no da exactamente los 10, se ajusta **la función** (ronda 1) con el conteo por causa a la vista; no la interfaz.
3. Desarrollo de las pantallas (con prototipo y frases aprobadas).
4. **Despliegue sin evaluar:** abrir 8000 con el código nuevo y comprobar que los números aparecen sin lanzar ninguna evaluación; comprobar con el equipo enchufado solo si se corre algo en la placa (esta feature no usa la placa).
5. `controlar_numeros` sobre el procedimiento del caso: 0 diferencias.
6. `medir_consistencia`: una vez, con el mismo código que se desplegó (ADR-0095, punto 3). El informe registra el commit medido y el commit final y que la diferencia no agrega ningún camino a «Cumple»: esta feature no agrega ninguno por construcción (solo nombra).
7. Pantallas abiertas como las ve el evaluador (resumen, tabla por oferta, «Ofertas», lista, Cuadro, «Qué falta para dictaminar», ficha de un probable, menú) con los datos reales; una sola corrida de la suite completa sobre la rama combinada con `main`.

Conjunto dorado (P7): no cambia la recuperación ni las instrucciones, así que no se corre `correr_evals` ni `medir_matriz`.

## Orden, dependencias y paralelismo

Lo primero que permite probar de punta a punta es la pieza A y su ensayo sobre el caso real (M): dice, sin tocar ninguna pantalla, si la definición reproduce los 10. Las piezas son la base de `tasks.md`; las tareas se numeran después.

| Pieza | Qué | Archivos que toca (solo ella) | Depende de | Verificación |
|---|---|---|---|---|
| A | Función de clasificación y ensayo de solo lectura | `evaluon/assessment/inclination.py` (nuevo), `evaluon/assessment/consistency.py` (solo el informe de probables), `evaluon/assessment/management/commands/medir_consistencia.py`, `tests/assessment/test_inclination.py` | — | Plena |
| M | Ensayo sobre el caso real y comparación con los 10 | Ninguno de código; informe fuera del repositorio y registro corto en `specs/034-.../verificacion/` | A | Plena |
| P | Prototipo en pantalla y frases aprobadas por el responsable | Fuera del repositorio (`entregables/`) | M (para tener los números reales) | Compuerta |
| B | Cableado y cuenta de siete estados | `evaluon/journey/por_hacer.py`, `evaluon/journey/cuenta.py`, `evaluon/assessment/consistency.py` (`screen_states`), `evaluon/journey/opinion.py` (firmas de `cell_name`, `point_cause`, `undetermined_name`, `look_of`, `outcome_name`), `temas/s2_matriz.py`, `temas/s4_preguntas.py` y `temas/s4_propuesta.py` (solo las llamadas a `visible_state`/`bucket`), `views/cuadro.py` (solo `estado_de`), tests `tests/journey/test_por_hacer.py`, `tests/journey/test_cuenta.py`, `tests/journey/test_queries.py` | A, M | Plena |
| C1 | Resumen, tabla por oferta, «Ofertas», lista, «Qué falta», portada y menú | `evaluon/journey/resumen_evaluador.py`, `ofertas_simple.py`, `detalle_evaluacion.py`, `proceso/frases.py`, `proceso/acciones.py`, `proceso/calculo.py`, `views/portada.py`, `stages/matriz_evaluacion.py`, plantillas `_resumen_evaluador.html`, `_tabla_estados.html`, `_ofertas_simple.html`, `_lista_puntos.html`, tests de esas pantallas | B, P | Plena en los números; liviana en el diseño |
| C2 | Cuadro de cumplimiento | `evaluon/journey/views/cuadro.py` (el resto), `evaluon/templates/journey/cuadro.html`, tests del Cuadro | B, P | Plena en los números; liviana en el diseño |
| C3 | Pantallas de detalle, mosaicos y donas | `temas/s4_propuesta.py`, `temas/s4_preguntas.py`, `temas/s4_descartes.py` (el resto), `tablero/charts.py`, `tablero/tiles.py`, `tablero/ingreso.py`, `templates/journey/graficos/_donuts.html`, tests | B | Plena |
| E | La ficha y la decisión sobre un probable | `evaluon/journey/opinion_frases.py`, `evaluon/journey/opinion.py` (la ficha), `evaluon/templates/journey/_ph_ficha.html`, `evaluon/assessment/services/review.py` (confirmar un probable), la vista que atiende `expedientes:s4_decidir` (ubicarla al empezar), tests | B, P | Plena en la decisión y su registro; liviana en las frases |
| F | Colores y marcas | `evaluon/static/diseno/tokens.css`, `static/journey/resumen_evaluador.css`, `cuadro.css`, `ofertas_simple.css`, `opinion.css` | P (y los nombres de clase de «Colores y marcas») | Liviana |
| D | Controles de números | `evaluon/journey/control.py`, `control_cuadro.py`, `control_detalle_evaluacion.py`, `control_ofertas.py`, `control_proceso.py`, tests del comando (un caso inventado con probables, y una diferencia sembrada que el comando detecta) | C1, C2, C3 | Plena |
| N | Despliegue sin evaluar y única medición | Los del Coordinador | D, E, F | Plena |

**Se puede hacer a la vez:** después de B, C1, C2, C3, E y F (no comparten archivos: C1, C2 y C3 reparten `views/cuadro.py`, los temas y los procesos; E es la única que toca la ficha y `review.py`; F es la única que toca los estilos). D va al final porque prueba la salida de C1 a C3.

**No se puede a la vez:**
- B es la única pieza que cambia las firmas de `visible_state` y `bucket` y las llamadas que las usan: todo lo que se apoye en esas firmas espera a B (por eso B es una tarea grande: dejarla a medias rompe el repositorio).
- `views/cuadro.py`, `opinion.py`, `s4_propuesta.py` y `s4_preguntas.py` los toca B primero y la pieza siguiente después: se encadenan, no van en paralelo.
- A y M van antes que todo; P (el prototipo y las frases) es una compuerta antes de C, E y F (spec, requisitos no funcionales: «primero el prototipo en pantalla y las frases aprobadas»).
- El ensayo (M) y la medición final (N) no corren con otra medición a la vez.

## Nivel de verificación por pieza

| Pieza | Nivel | Por qué |
|---|---|---|
| A, B, D, M, N | Plena | Lógica de clasificación, la cuenta única y el control de números. Test que falla antes y pasa después por requisito; suma de siete por oferta y mismo número en todas las pantallas; `controlar_numeros` sobre un caso inventado sin diferencias y con una diferencia sembrada que detecta. |
| C1, C2, C3 | Plena en los números; liviana en el diseño | Cada número se prueba contra su detalle (REQ-249, REQ-231). El diseño se revisa en pantalla. |
| E | Plena en la decisión (Confirmar un probable, su registro y la validación del servidor); liviana en las frases | Cambia qué significa una decisión registrada. |
| F | Liviana | Solo estilos y marcas; revisión en pantalla en tema claro y oscuro y chequeo de contraste. |
| Suite completa | Una vez al cierre, sobre la rama combinada con `main` (ADR-0012); una vez más sobre `main` antes de la auditoría | Los desarrolladores corren solo los tests de su área. |

## Cobertura de requisitos

| Requisito | Cómo se resuelve | Piezas | Cómo se verifica |
|---|---|---|---|
| REQ-246 | `inclination.py`: evidencia para cumple (`parsed.resultado = cumple` con cita ubicada o del Portal; reglas del Portal con su cita) y sin evidencia para no cumple; `por_hacer.cause_of` → `pc` | A, B | Tests con pasos inventados (con y sin cita, caso 6,1, resultado derivado distinto); ensayo M contra la lista de 10 |
| REQ-247 | Misma función: evidencia para no cumple (grupo o condición, motivo de contradicción) y ninguna para cumple → `pn` | A, B | Test con una condición «no cumple» y ninguna lectura «cumple»; el caso real da 0 y lo informa el ensayo |
| REQ-248 | Con las dos evidencias o ninguna la función da vacío; `cause_of` conserva el motivo; la ficha muestra las dos | A, B, E | Test: lectura «cumple» con cita más `lectura_contradice_condicion` queda «Para revisar»; todo «no consta» sin cita queda «Para revisar»; la ficha muestra las dos líneas |
| REQ-249 | Siete estados en `cuenta.py`; todas las pantallas toman el estado de `por_hacer`/`cuenta` (tabla de «Todos los lugares…») | B, C1, C2, C3, F, D | Suma de siete por oferta; mismo número en resumen, tabla, «Ofertas», lista, Cuadro y «Qué falta»; cada número abre esa cantidad de puntos; `controlar_numeros` con 0 diferencias |
| REQ-250 | Un probable no es «propuesto», `bloque.py` solo toma `OK` y `NA`; la ficha ofrece confirmar (como decisión «cumple»), corregir y rechazar | B, E | Test: un probable no figura entre los «Cumple» ni en la confirmación en conjunto; los tres botones; Confirmar deja decisión y evento con `probable` |
| REQ-251 | Oración fija con evidencia (archivo y página, o dato del Portal) y duda por la tabla de motivos | E | Test de la ficha con un probable de grupo y otro del Portal; la duda sale del motivo guardado, no del texto del modelo |
| REQ-252 | Lectura de lo guardado; sin migración ni evaluación; los puntos de `ESP` y `DF` no se clasifican | A, B, N | Test de que no se escribe ninguna fila; un punto que espera el informe sigue «Espera un documento»; despliegue sin evaluar |
| No funcional: una medición, dos rondas | «Prueba sobre el caso real» | M, N | Informe con commit medido y final |
| No funcional: prueba sobre el caso real | Ensayo de solo lectura y medición | M, N | Informe sin texto de documentos |
| No funcional: prototipo y frases antes de programar | Pieza P (compuerta) | P | Aprobación registrada del anexo |

## Verificación contra la constitución

| Principio | Cumple | Nota |
|---|---|---|
| P1 Spec fuente de verdad | sí, con diferencias a resolver | Ver «Puntos de la spec que el código no deja cumplir al pie de la letra». |
| P2 Trazabilidad | sí | Cada pieza lleva sus `REQ-NNN`; el commit y el test también. |
| P3 Recomienda, la Comisión decide | sí | Un probable no es «Cumple» ni «No cumple»: muestra su fundamento (archivo y página, fragmento o dato del Portal con enlace y fecha) y la duda; la decisión es de una persona y queda registrada. Sin evidencia, o con evidencia contraria, sigue «Para revisar». |
| P4 Datos | sí | Todo local. Los casos reales no van al repositorio ni a los tests ni a los informes: el ensayo solo escribe números. |
| P5 Local y reproducible | sí | Sin dependencias, migraciones ni servicios nuevos. |
| P6 Auditoría | sí | El evento de decisión sobre un probable guarda la inclinación y la versión de la regla; el resto se reconstruye de lo ya guardado. |
| P7 Evals | sí, no aplica | No cambia ninguna instrucción ni la recuperación. La medición del caso real es la prueba (ADR-0024). |
| P8 Normativa versionada | sí | No toca la normativa. |
| P9 Hojas de compliance | sí | El sistema no infiere consultas: los puntos que esperan la hoja no se clasifican. |
| P10 Simplicidad | sí | Una función nueva y dos estados que reutilizan las causas `pc` y `pn`; sin columnas, tablas ni pedidos nuevos. |
| P11 Compuertas | sí | Plan y despliegue los aprueba el responsable; las frases se aprueban antes de programar la interfaz. |

## Decisiones

**Ningún ADR nuevo es obligatorio:** la decisión de fondo ya está en el ADR-0109 (aceptado) y calcular al leer es reversible sin migración. Recomiendo un ADR corto (propuesto) solo si el responsable aprueba D-3 (que «Confirmar» un probable registre una decisión «cumple»), porque cambia lo que significa una decisión registrada; lo redacta el Coordinador con su frase literal.

## Riesgos

| Riesgo | Impacto | Mitigación y cómo se detecta |
|---|---|---|
| Un «Probablemente cumple» apoyado en una cita que no tiene que ver con el requisito (el modelo citó algo cercano) | La Comisión confirma sin mirar | La cita es del paso de grupo, ubicada en los archivos, y la ficha muestra archivo, página y fragmento; el probable **nunca** cuenta como «Cumple» ni entra en la confirmación en conjunto. El ensayo (M) lista los 10 por (requisito, oferta) y el Coordinador lee la ficha de los 10 con los datos reales antes de cerrar. |
| Un punto sin la forma actual (corrida vieja) sin evidencia en contra visible, que parece «a favor» | Un probable falso | La evidencia para cumple solo vale con la forma actual (`resultado_derivado` presente) o con una regla del Portal; el resto queda «Para revisar» y se cuenta como `formato_anterior`. Test con `parsed` nulo y claves faltantes. |
| La regla de evidencia para no cumple es más amplia que la de cumple (no pide cita) | Un «Probablemente no cumple» apoyado en una conclusión sin cita | La ficha lo dice («la lectura concluyó que no cumple, pero no se encontró la frase»); hoy da 0 en el caso real. Si el caso futuro mostrara muchos, se mide aparte. |
| Números que no cierran entre pantallas | Contradicción visible | Una sola función y una sola cuenta; `evidence` obligatoria en `visible_state` y `bucket` (un olvido es un error, no una diferencia silenciosa); `controlar_numeros` ampliado a siete; test que recorre todas las llamadas. |
| `pc` y `pn` aparecen todavía como causa de «Para revisar» en algún conteo | La suma de las causas no da el número | `cuadro.CAUSAS[REVISAR]`, `frases._causas_de_revisar`, `detalle_evaluacion.py` y `control_cuadro.py:61` los sacan; `control_cuadro` prueba «causas: suma». |
| Los enlaces viejos `?causa=probablemente-cumple` | Lista vacía | `DE_FILTRO_VIEJO` los lleva a `?estado=prob_cumple`. |
| Un punto «Falta saber si este punto aplica» con evidencia a favor se llama «Probablemente cumple» cuando en realidad podría no aplicar | Se confunde cumplir con aplicar | La definición del responsable no lo excluye; el ensayo informa cuántos de los 10 vienen de esa causa (`facts.regla = condicion_sin_determinar`). Si hay alguno, se pregunta antes de seguir (D-5). |
| Una cita de los pasos que no se ubica con su fragmento (lectura sin el texto canónico) | La ficha no puede mostrar el fragmento | Se muestra archivo y página (REQ-251); el fragmento es un agregado plegado y su ausencia no cambia el resultado. |
| La consulta de pasos pesa en pantallas con muchos puntos | Pantallas más lentas, `test_queries.py` en rojo | Una sola consulta que trae solo claves del JSON, memorizada por pedido; la prueba de escala debe seguir pasando sin tocar su umbral. |
| La tabla de siete columnas no entra en pantallas angostas | Interfaz recortada | Prototipo antes de programar; nombres que se parten en dos líneas; revisión en pantalla. |
| Un probable que la Comisión «confirma» y queda sin resultado (la semántica de hoy) | REQ-250 incumplido | D-3: «Confirmar» registra la decisión «cumple» y se prueba de punta a punta. |
| La medición se hace con un código distinto del final | No se sabe qué se midió | Se registra commit medido y final; esta feature no agrega ningún camino a «Cumple» (ADR-0095, punto 3). |

## Puntos de la spec que el código no deja cumplir al pie de la letra

Los resuelve el plan como se dice; si el Coordinador o el responsable piensan otra cosa, cambia la pieza que se indica. No modifico la spec.

1. **REQ-246 es más angosto que su definición.** El texto dice «ninguna lectura ni condición dio “no cumple”», y el ADR-0109 y la lista aprobada agregan que `Result.doubt = contradiccion` y la causa `contradiccion` o `lectura_contradice_condicion` también son evidencia para no cumple (por eso REQ-248 habla de la lectura que contradice la condición). El plan sigue el ADR y la lista; conviene alinear la redacción de REQ-246 y REQ-247.
2. **REQ-250: «confirmar» un probable.** Con el código actual, confirmar un `no_determinado` no cambia el resultado. Se resuelve con D-3.
3. **REQ-249 y «Qué falta para dictaminar».** Esa pantalla no es una tabla de siete números: son líneas por cosa que falta (informe, hoja, revisar, probables, propuestos). No puede mostrar los siete literalmente. El plan agrega la línea de probables y exige que cada número de esa pantalla coincida con la cuenta y abra esa cantidad de puntos.
4. **REQ-251 y P3.** La spec pide «el archivo y la página, o el dato del Portal». La constitución pide también el fragmento. El plan agrega el fragmento plegado (D-6).
5. **El número de «hoy» de los probables (5).** No lo puedo comprobar sin la base. La pieza M verifica que los cinco de hoy estén entre los diez; si alguno quedara afuera, «Para revisar» daría más de 15 y se informa antes de seguir.
6. **Nombres.** La spec dice «Probablemente cumple»; el código de hoy dice «Probablemente cumple, a verificar». El plan unifica en un solo nombre (D-2).

## Decisiones abiertas para el responsable

> **Cómo quedaron (Coordinador, 2026-12-10).** D-1: se calcula al leer, sin esquema nuevo. D-2: el resultado se llama «Probablemente cumple» y «Probablemente no cumple»; «a verificar por la Comisión» va en la leyenda y en la ficha, no en el nombre. D-3: opción (a), «Confirmar» registra la decisión de la Comisión sin esquema nuevo (ADR-0110). D-4: los probables suman al número del menú. D-5: los puntos con evidencia en los dos sentidos quedan «Para revisar» (decisión del responsable, ADR-0109). D-6: la ficha suma el fragmento literal plegado (P3). D-7: el orden de las columnas es el de la spec. Las frases, los colores y las marcas del anexo los aprueba el responsable con el plan.

Cada una trae la opción que el plan asume. Ninguna cambia lo que el responsable decidió en el ADR-0109.

1. **D-1 · Dónde vive la clasificación.** (a) Al leer, a partir de lo guardado; (b) guardada al evaluar y calculada al leer para lo viejo. Recomiendo (a): cumple REQ-252, no hay dos caminos ni valores que se desactualicen, cuesta una consulta por pantalla. Se pierde un valor guardado por punto; se compensa con el detalle del evento de decisión.
2. **D-2 · Un solo nombre.** (a) «Probablemente cumple» y «Probablemente no cumple», en todas las pantallas, y «a verificar por la Comisión» como nota; (b) conservar «, a verificar» en el nombre. Recomiendo (a): un solo nombre por cosa y la spec los nombra así.
3. **D-3 · Qué hace «Confirmar» en un probable.** (a) Registra una decisión «cumple» (o «no cumple») con nota editable y detalle de auditoría, usando las funciones existentes; (b) una acción nueva «confirmar probable» (más limpia, cambia el esquema de `Decision`); (c) dejar «Confirmar» como hoy (el punto no se mueve: incumple REQ-250). Recomiendo (a).
4. **D-4 · ¿Los probables suman al número del menú?** (a) Sí, como «N probables por verificar» (hay que verificarlos igual y `para_revisar` los resta); (b) no, quedan solo en el resumen. Recomiendo (a): si no, el número del menú bajaría en 10 y parecería que no queda nada por hacer.
5. **D-5 · «Falta saber si este punto aplica» (condición sin determinar) con evidencia a favor.** (a) Puede ser probable (literal con la definición); (b) se excluye, porque falta saber si el punto rige. Recomiendo (a) y que el ensayo diga cuántos vienen de esa causa; si alguno de los 10 lo es, vuelvo a preguntar con el ejemplo.
6. **D-6 · El fragmento en la ficha.** (a) Archivo y página (lo que dice REQ-251); (b) además, el fragmento literal plegado en «Ver el detalle» (lo que pide P3). Recomiendo (b).
7. **D-7 · Orden de las columnas.** (a) El de la spec: Cumple, Probablemente cumple, No cumple, Probablemente no cumple, No aplica, Para revisar, Espera un documento; (b) lo favorable, lo incierto y lo desfavorable agrupados (Cumple, Probablemente cumple, Para revisar, Probablemente no cumple, No cumple, No aplica, Espera). Recomiendo (a): es el de la spec y mantiene «Cumple» primero.

---

## Anexo · Frases de pantalla a aprobar ANTES de programar la interfaz

Solo se completa lo que va entre llaves. Los ejemplos usan los números de la spec; los datos reales los mira el responsable en el prototipo.

**1 · Nombres de columna, de filtro y de leyenda (los mismos en todas las pantallas)**

| Estado | Nombre |
|---|---|
| Cumple | Cumple |
| Probablemente cumple | Probablemente cumple |
| No cumple | No cumple |
| Probablemente no cumple | Probablemente no cumple |
| No aplica | No aplica |
| Para revisar | Para revisar |
| Espera un documento | Espera un documento |
| Filtro que abre los dos probables juntos (en la lista y en «Qué falta») | Probables, a verificar |

Leyenda debajo de la tabla: «**Probablemente cumple:** el sistema encontró evidencia de que cumple y ninguna de que no cumple, y le queda una duda; hay que verificarlo. **Probablemente no cumple:** lo mismo, al revés. **Para revisar:** el sistema no encontró evidencia a favor ni en contra, o la encontró en los dos sentidos.»

Marcas en el Cuadro: «✓ Cumple (verde) · ✓? Probablemente cumple (verde claro, borde punteado) · × No cumple (rojo) · ×? Probablemente no cumple (rojo claro, borde punteado) · No aplica (gris, sin marca) · ? Para revisar (ocre) · … Espera un documento (azul)». Nota debajo de la marca de un probable: «a verificar por la Comisión».

**2 · La ficha de un «Probablemente cumple»**

> **Probablemente cumple.** Hay evidencia de que cumple: «{archivo}», página {n}{ y {N} más}. La duda: {duda}.
> {Si la segunda lectura contestó: «La segunda lectura lo confirmó en parte; no confirmó: {falta}.» o «La segunda lectura no lo confirmó: {falta}.»}
> Qué hacer: abra el original y verifique la duda; después confirme que cumple o corrija.

- «{archivo}», «{n}»: título del documento y página de la primera cita ubicada del primer grupo que concluyó «cumple» (campos `documento` y `pagina` del paso).
- Con el dato del Portal en lugar del archivo: «Hay evidencia de que cumple: el Portal de Compras informa {rótulo del dato} (ver el dato y la fecha en que se tomó).»
- «{duda}», una por el motivo guardado (frases ya aprobadas en la 026): «con lo que encontró no pudo decidir» · «hay un texto, pero al revisarlo de nuevo no alcanza para afirmarlo» · «con lo que encontró no pudo decidir, y una parte de la oferta quedó sin leer» · «la oferta no trae el dato que pide el pliego» · «la frase en que se apoyaba no se encontró tal cual en los archivos» · «no se pudo leer el archivo de la oferta» · «el documento está en el Portal de Compras y falta confirmar si responde a lo que pide el pliego» · «el dato del Portal de Compras y la oferta no coinciden» · «falta saber si este punto aplica».
- «{falta}»: el texto que guardó la segunda lectura, tal cual (recortado); solo se muestra, nunca decide.
- Botones: **Confirmar que cumple**, **Corregir**, **Rechazar**.

**3 · La ficha de un «Probablemente no cumple»**

> **Probablemente no cumple.** Hay evidencia de que no cumple: {«{archivo}», página {n} · la lectura concluyó que no cumple, pero no se encontró la frase en los archivos}. La duda: {duda}.
> Qué hacer: abra el original y verifique la duda; después confirme que no cumple o corrija.

- Cada corchete sale del mismo campo cerrado que arriba (grupo con `resultado = no_cumple` o condición `no_cumple`); sin cita ubicada se usa la segunda variante, que lo dice en vez de callarlo.
- Botones: **Confirmar que no cumple**, **Corregir**, **Rechazar**.

**4 · La ficha de un «Para revisar» con evidencia en los dos sentidos (REQ-248)**

> **Para revisar.** Hay evidencia en los dos sentidos. Dice que cumple: «{archivo}», página {n}. Dice que no cumple: {la condición del requisito no se da según la lectura | «{archivo}», página {n}}. Decida cuál rige.

El nombre y el resto de la situación (13, 24...) no cambian; esta línea se suma.

**5 · «Qué falta para dictaminar»**

| Línea | Título | Detalle | Botón |
|---|---|---|---|
| Probables | Verificar lo que el sistema ve probable | {10} «Probablemente cumple»{ y {N} «Probablemente no cumple»}. No cuentan como «Cumple» ni «No cumple» hasta que la Comisión los confirme | Ver los {10} |
| Para revisar (texto actual, sin cambios) | Revisar los puntos que el sistema no pudo decidir | Cada uno dice qué encontró y qué le falta saber | Ver los {15} |

**6 · Los desgloses de la portada y del menú**

- Paso 4 (nota larga): «De 96 puntos (32 requisitos × 3 ofertas evaluadas): 22 cumplen, 10 probablemente cumplen, 0 no cumplen, 0 probablemente no cumplen, 23 no aplican, 15 para revisar y 26 esperan un documento (…).» Las partes suman el total y solo se nombran las que no son cero, salvo «Cumple».
- Paso 6 (renglón): «15 para revisar · 10 probables a verificar · {N} propuestos sin confirmar · 26 esperan un documento».
- Número del menú (si se aprueba D-4): «El número del menú ({total}) es lo que hay por hacer: {15} puntos para revisar, {10} probables por verificar, … Lo que el sistema propone y falta confirmar no se cuenta ahí.»
- Tarjeta de «Ofertas» y tabla por oferta: siete números, cada uno con su nombre debajo y cada uno un acceso a esa lista.
