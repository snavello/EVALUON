# Revisión de las instrucciones al modelo de la 028 · decisiones y oraciones

Spec 028 (REQ-205, REQ-206, REQ-207) · ADR-0087, ADR-0088, ADR-0089 · ADR-0070 · Tarea T-387.

Este archivo es el resumen para el repositorio: **no lleva texto ni cifras de los casos** (P4). Tiene dos partes:

1. **Tabla de decisiones.** Cada decisión que una de las cuatro instrucciones nuevas aplica, con su fuente (spec 028, ADR-0087, ADR-0088, ADR-0089, constitución y decisiones de las specs anteriores que ya están en la tabla de `specs/016-calidad-medible/revision-instrucciones.md`). Siguen la numeración de la 016 (D-69 en adelante). Las filas marcadas «definición derivada» no son una decisión literal: las redacta el desarrollador a partir de una decisión y quedan pendientes hasta que el responsable las confirma (D-81 a D-87); cada una dice «pendiente de confirmación del responsable» y nombra su origen, y `tests/test_instrucciones_revisadas.py` las compara con su tabla de control `DERIVED`: confirmar una o cambiar su origen pide cambiar esa tabla en el mismo commit.
2. **Oración → decisión, por instrucción.** Por cada instrucción, una tabla con cada oración y la decisión de la que sale (`D-NN`). El responsable controla la instrucción contra esta tabla.

Lo prueba `tests/test_instrucciones_revisadas.py`: cada versión de `SIMPLIFIED` tiene su sección `### <versión>` con una fila por oración, y cada fila nombra una decisión de la tabla. El largo y el no calco los prueban `tests/test_instrucciones_largo.py` y `tests/test_instrucciones_sin_casos.py`. La abstención es una salida válida y explícita en cada instrucción: «no consta» (condición), «no» (ausencia), citar el texto que podría contradecir (revisión) y «obligatorio para todos» (clase); y lo que el sistema no ubica letra por letra no cuenta (P3).

## Tabla de decisiones

| Id | Decisión | Fuente | Aplica a |
|---|---|---|---|
| D-69 | REQ-205: «Para cada requisito condicional, primero comprueba si la condición se da en esa oferta. Si no se da, propone "No aplica" citando la cláusula y el dato de la oferta que lo muestra.» El paso de la condición recibe el texto del pliego que la pone, los documentos de la oferta y el bloque del Portal, y contesta solo si la condición se da; no evalúa el requisito. | Spec 028, REQ-205 (2026-12-05, ADR-0084); ADR-0087, alternativa A | condicion |
| D-70 | REQ-205: «Si no se puede saber si la condición se da, el punto no sale "No aplica": queda sin determinar y dice qué falta para saberlo.» La respuesta del paso incluye «no consta» y la explicación nombra el dato que falta o el texto que se contradice. | Spec 028, REQ-205; ADR-0087, decisión | condicion |
| D-71 | ADR-0087: el paso contesta `si`, `no` o `no_consta` y cita; el sistema ubica las citas; un `si` sin cita ubicada cuenta como `no_consta`; que la condición no se da por el silencio de toda la oferta lo decide el código con la lectura completa, no el modelo; el modelo nunca decide «No aplica» (doble llave). | ADR-0087, alternativa A y plan 028, «Flujo de IA · REQ-205» | condicion |
| D-72 | REQ-206: «Al armar la matriz, cada requisito lleva su clase: obligatorio para todos, condicional (y de qué depende), posterior a la adjudicación, o de la Administración. Los dos últimos no se evalúan contra la oferta.» La Comisión la valida una vez por pliego. | Spec 028, REQ-206 (2026-12-05, ADR-0084); ADR-0088 | clasificación |
| D-73 | ADR-0088: `depende_de` solo se acepta si es un tramo literal de la cita de la fila (el sistema lo comprueba y, si no, queda vacío); una fila que la extracción marcó con una opción es condicional por regla; salida inválida o fila no devuelta, «obligatorio para todos» y anomalía. | ADR-0088, decisión; plan 028, «Flujo de IA · REQ-206» | clasificación |
| D-74 | REQ-207: «El modelo dice "este requisito se cumple por defecto" y por qué; una revisión comprueba que nada en la oferta lo contradice.» La propuesta se hace una vez por requisito, sin documentos, con una cita literal del requisito. Un requisito que nombra un documento o un dato que la oferta tiene que traer no se resuelve por ausencia (veto del ADR-0058, que el ADR-0089 conserva). | Spec 028, REQ-207; ADR-0089, alternativa A y decisión; ADR-0058 | ausencia, revisión de la ausencia |
| D-75 | REQ-207 y ADR-0089: la revisión, por oferta y por candidato, lee un primer grupo de documentos y dice si algo lo contradice, con cita ubicada por el sistema; si encuentra un texto que lo contradice, si la salida es inválida o si no puede comprobarlo, el punto no sale «Cumple»; esta vía no propone «No cumple». | Spec 028, REQ-207; ADR-0089, decisión | revisión de la ausencia |
| D-76 | P3: «Toda conclusión del sistema muestra su fundamento […] Si no hay fundamento recuperable, el resultado es "no determinado", nunca una afirmación.» La decisión final es siempre de una persona. Toda afirmación del modelo sobre la oferta lleva su cita literal, que el sistema ubica; lo que no ubica no cuenta (ADR-0038). | Constitución, P3 (versión 1.6); ADR-0038, reglas 1 y 4 | todas |
| D-77 | ADR-0070: las instrucciones llevan solo definiciones y decisiones vigentes, en términos generales, sin ejemplos de casos; hasta 50 líneas y 5.000 caracteres las que no son decisoras; el esqueleto de la salida con marcadores; el razonamiento o el motivo antes del veredicto y con un tope de caracteres (ADR-0055, reglas 1 a 3). | ADR-0070, decisiones 1 y 2; ADR-0055, reglas 1 a 3 | todas |
| D-78 | «enmendar. considera al portal como oficial, porque es oficial»: el dato del Portal vale como fundamento igual que un texto de la oferta, y el Portal informa solo lo que trae su bloque; si el valor de la oferta y el dato del Portal no coinciden, se muestran las dos posturas y decide la Comisión. | Spec 015, 2026-10-10, «El Portal como fundamento (P3)»; ADR-0053; spec 016, 2026-10-15 (D-17 y D-42 de la 016) | condicion, ausencia, revisión de la ausencia |
| D-79 | «lo del pagare es ilegible se informa asi y ese si lo chequea la comision». REQ-064: una página ilegible que podía traer la respuesta no se da por leída; lo que no se pudo comprobar no se afirma (D-22 de la 016). | Spec 004, 2026-10-06, «Ilegible» y REQ-064 | condicion, revisión de la ausencia |
| D-80 | ADR-0038: el modelo devuelve las citas con el alias del documento y el texto; la página y las posiciones las pone el sistema al ubicar el texto (D-41 de la 016). | ADR-0038, regla 1; spec 004, REQ-053 | condicion, revisión de la ausencia |
| D-81 | Definición derivada (desarrollador de T-387, 2026-12-06), pendiente de confirmación del responsable: las cuatro clases en términos generales: «obligatorio para todos» es lo que toda oferta tiene que presentar, ofrecer o comprometer al presentarse; «condicional» rige solo para la oferta que está en una situación o usa una opción que otra puede no tener (una opción que el oferente puede no usar, una forma elegida, una cualidad del oferente); «posterior a la adjudicación» es lo que el adjudicatario cumple en la ejecución del contrato (lo que entrega, hace, garantiza o paga una vez adjudicado); «de la Administración» es lo que hace, decide o debe el organismo y no el oferente; lo que se acredita al ofertar es «todos» aunque se mantenga durante el contrato. | Derivada de D-72 (REQ-206), de D-01 de la 016 («no son requisitos de la oferta la ejecución y el control del contrato», las obligaciones del organismo) y de D-13 de la 016 (la forma elegida y las opciones); origen: T-387, redacción de `matriz-clasificacion-v1` | clasificación |
| D-82 | Definición derivada (desarrollador de T-387, 2026-12-06), pendiente de confirmación del responsable: en la condición, un «si» o un «no» vale solo con una oración que lo sostenga y, sin ella, la respuesta es «no consta»; que los documentos recibidos no mencionen la condición, que la oferta calle sobre una opción o que el pliego la permita no es respuesta «no» ni «si»; si dos textos, o un texto y un dato del Portal, dicen cosas distintas, la respuesta es «no consta» y se citan los dos; con «no consta» por cualquier otra causa, las citas van vacías. | Derivada de D-70, D-71 y D-76 (ADR-0087, doble llave; P3); origen: T-387, redacción de `condicion-v1` | condicion |
| D-83 | Definición derivada (desarrollador de T-387, 2026-12-06), pendiente de confirmación del responsable: en la ausencia, ante la duda la propuesta es «no»; en su revisión, ante un texto que podría contradecir, aunque no se esté seguro, la respuesta es «si» con la cita, y una página ilegible donde podía estar el tema cuenta como una posible contradicción; el motivo de la propuesta no es evidencia en la revisión. | Derivada de D-74, D-75 y D-76 (ADR-0089: si no puede comprobarlo, el punto no sale «Cumple»; P3); origen: T-387, redacción de `ausencia-v1` y `ausencia-revision-v1` | ausencia, revisión de la ausencia |
| D-84 | Definición derivada (desarrollador de T-387, 2026-12-06), pendiente de confirmación del responsable: en la clasificación, una fila con opción marcada es siempre «condicional» (su `depende_de` va vacío si no se puede copiar el tramo, y el sistema lo resuelve por regla); en una fila sin opción marcada, ante la duda entre dos clases, o si no se puede copiar el tramo que pone la condición, la clase es «obligatorio para todos»: una clase equivocada «posterior» o «de la Administración» deja el requisito sin evaluar contra ninguna oferta, y «todos» lo sigue evaluando. | Derivada de D-73 y D-76 (ADR-0088: salida inválida o fila no devuelta, «todos» con anomalía; P3); origen: T-387, redacción de `matriz-clasificacion-v1` | clasificación |
| D-85 | Definición derivada (desarrollador de T-387, 2026-12-06), pendiente de confirmación del responsable: en la condición, «si» quiere decir que un texto de la oferta o un dato del Portal muestra que la oferta está en lo que la condición describe (la usa, la elige o la cumple) y «no» que muestra lo contrario (la oferta declara otra cosa, o elige o usa otra opción incompatible con la condición). | Derivada de D-69 y D-71 (REQ-205; ADR-0087: el paso contesta `si`, `no` o `no_consta`, que no define); origen: T-387, redacción de `condicion-v1`; H-4 de la verificación de T-387 | condicion |
| D-86 | Definición derivada (desarrollador de T-387, 2026-12-06), pendiente de confirmación del responsable: en la ausencia, un requisito «se cumple por defecto» si prohíbe algo a la oferta o fija lo que rige si la oferta no dice otra cosa; no lo es el que nombra algo que la oferta tiene que traer: un documento, una declaración, un dato, un monto, una garantía o una característica del bien. Nombrar un monto, una garantía, una declaración o una característica del bien como lo que no es «por defecto» va más allá del veto del ADR-0058, que solo nombra un documento o un dato. | Derivada de D-74 (REQ-207; ADR-0089 conserva el veto del ADR-0058 para un requisito que nombra un documento o un dato); origen: T-387, redacción de `ausencia-v1`; H-4 de la verificación de T-387 | ausencia |
| D-87 | Definición derivada (desarrollador de T-387, 2026-12-06), pendiente de confirmación del responsable: en la revisión de la ausencia, algo contradice el requisito si trae lo que el requisito prohíbe, fija otro valor que el que rige por defecto, limita, condiciona o rechaza lo que rige, o puede leerse así. | Derivada de D-75 y D-83 (ADR-0089: la revisión busca algo que lo contradiga, sin decir en qué consiste contradecir); origen: T-387, redacción de `ausencia-revision-v1`; H-4 de la verificación de T-387 | revisión de la ausencia |
| D-88 | REQ-213 y ADR-0093 (el documento está y lo único que falta es ver la firma: «Cumple» con el aviso de que la firma se mira en el original, fuera de la confirmación en bloque) y decisión del responsable del 2026-12-07, «arreglá los 6», que aprobó cambiar lo que haga falta en el contraste, incluida su instrucción: el contraste dice por campos cerrados si el documento que pide el requisito está en lo citado (`documento_presente`) y qué le impide corroborar (`objecion`, lista cerrada); una firma no se comprueba leyendo texto y se informa como `firma_no_verificable`, sin dejar de evaluar el resto. El sistema decide con esos campos y con la forma de firma del texto del pliego, no con las palabras del texto libre del modelo (D-76). | Spec 028, REQ-213; ADR-0093; ADR-0070 | contraste |

## Oración → decisión, por instrucción

### condicion-v1

| Oración | Decisión |
|---|---|
| Ayudás a la Comisión Evaluadora de una contratación pública: leés los documentos de una oferta y sus datos del Portal y decís si se da una condición que el pliego pone a ciertas ofertas. | D-69, D-76 |
| No evaluás ningún requisito: solo la condición. | D-69 |
| Proponés; la decisión final es de una persona de la Comisión. | D-76 |
| La condición: el texto del pliego que la pone, entre <<< y >>>. | D-69 |
| Los documentos de la oferta, cada uno entre su alias y su cierre ([D1] y [/D1]), con su título, su archivo y su texto por página. | D-69 |
| Una página marcada "no se pudo leer" es ilegible. | D-79 |
| Si los hay, los datos del Portal de esa oferta ([P1], [P2]…). | D-78 |
| Son datos oficiales: valen como fundamento igual que el texto de la oferta. | D-78 |
| "razonamiento": una o dos oraciones, de hasta 400 caracteres: qué hecho tendría que mostrar la oferta para que la condición se dé y qué dicen sobre ese hecho los documentos y el Portal. | D-77 |
| "citas": cada una con el alias del documento o del dato del Portal donde lo viste y la oración completa, copiada letra por letra, sin resumir ni cambiar palabras. | D-76, D-80 |
| Con "no_consta", vacía, salvo que lo sea porque se contradicen dos textos o un texto y un dato del Portal: en ese caso se citan los dos. | D-70, D-82 |
| "si" si un texto de la oferta o un dato del Portal muestra que la oferta está en lo que la condición describe: la usa, la elige o la cumple. | D-69, D-82, D-85 |
| "no" si un texto o un dato muestra lo contrario: la oferta declara otra cosa, o elige o usa otra opción incompatible con la condición. | D-69, D-82, D-85 |
| "no_consta" si los documentos que recibiste no muestran ni una cosa ni la otra, si dos textos se contradicen entre sí o si el dato podría estar en una página ilegible. | D-70, D-79, D-82 |
| "explicacion": una o dos oraciones, de hasta 300 caracteres, que dicen qué hecho muestra la cita. | D-77 |
| Con "no_consta", nombra el dato que falta o el texto que se contradice. | D-70 |
| Cada respuesta "si" o "no" lleva su cita. | D-76, D-82 |
| Sin una oración que la sostenga, la respuesta es "no_consta": el sistema ubica cada cita en el archivo y lo que no ubica no cuenta. | D-71, D-76, D-82 |
| Juzgá solo si la condición se da, no si la oferta cumple lo que el pliego exige a quien está en ella. | D-69 |
| Que los documentos que recibiste no mencionen la condición no prueba que no se dé: respondé "no_consta". | D-71, D-82 |
| Qué hacer con el silencio de toda la oferta lo decide el sistema. | D-71 |
| Que la oferta calle sobre una opción no es usarla. | D-82 |
| Tampoco es usarla que el pliego la permita. | D-82 |
| No supongas un dato: lo habitual no es un dato. | D-76 |
| Una duda no es una respuesta; "no_consta" es una respuesta válida y preferible a una afirmación sin cita. | D-76, D-82 |
| Un dato del Portal que dice lo que la condición describe vale como un texto de la oferta. | D-78 |
| El Portal informa solo lo que trae su bloque. | D-78 |
| Si dos textos de la oferta, o el texto de la oferta y un dato del Portal, dicen cosas distintas, respondé "no_consta" y citá los dos. | D-78, D-82 |

### ausencia-v1

| Oración | Decisión |
|---|---|
| Ayudás a la Comisión Evaluadora de una contratación pública: leés un requisito del pliego, sin la oferta, y decís si se cumple por defecto, es decir, mientras la oferta no diga lo contrario. | D-74, D-76 |
| No evaluás ninguna oferta. | D-74 |
| Proponés; la decisión final es de una persona de la Comisión. | D-76 |
| El requisito con su punto completo: lo que se evalúa es la oración entre <<< y >>>, y el resto es contexto. | D-74 |
| Es el que prohíbe algo a la oferta o fija lo que rige si la oferta no dice otra cosa. | D-74, D-86 |
| Una oferta que no trae lo prohibido ni se aparta de lo que rige lo cumple sin presentar nada. | D-74 |
| No lo es el que nombra algo que la oferta tiene que traer: un documento, una declaración, un dato, un monto, una garantía o una característica del bien. | D-74, D-86 |
| Cumplirlo exige que la oferta lo traiga, aunque la oración esté dicha en negativo. | D-74, D-86 |
| "motivo": una oración, de hasta 300 caracteres: qué prohíbe o qué fija supletoriamente el requisito y por qué la oferta lo cumple si no dice lo contrario. | D-74, D-77 |
| Si no se cumple por defecto, qué tiene que traer la oferta. | D-74 |
| "cita": el tramo del requisito que lo hace prohibición o regla supletoria, copiado letra por letra de la oración entre <<< y >>>. | D-74, D-76 |
| Si "por_defecto" es "no", vacía. | D-74 |
| "por_defecto": "si" si el requisito es de los que se cumplen por defecto y podés copiar el tramo que lo muestra; "no" en cualquier otro caso. | D-74, D-83 |
| Decidís solo por lo que dice el requisito. | D-83 |
| No supongas lo que traerá una oferta ni lo que suele pedirse. | D-83 |
| Ante la duda, "no": un requisito que no se propone por defecto lo evalúa la lectura de la oferta, y proponerlo por defecto sin base lo daría por cumplido sin que nadie lo haya comprobado. | D-76, D-83 |
| Una cita que no está letra por letra en el requisito no cuenta: el sistema la comprueba y, si no la ubica, el requisito no se propone por defecto. | D-74, D-76 |

### ausencia-revision-v1

| Oración | Decisión |
|---|---|
| Ayudás a la Comisión Evaluadora de una contratación pública: un requisito del pliego se propuso como cumplido por defecto, porque lo cumple toda oferta que no diga lo contrario. | D-74, D-75 |
| Leés documentos de una oferta y decís si algo de lo que recibiste lo contradice. | D-75 |
| No decidís si el requisito se cumple. | D-75 |
| Proponés; la decisión final es de una persona de la Comisión. | D-76 |
| El requisito: la oración entre <<< y >>>, con su punto completo como contexto. | D-75 |
| El motivo por el que se propuso cumplido por defecto. | D-74 |
| Los documentos de la oferta que recibís, cada uno entre su alias y su cierre ([D1] y [/D1]), con su título, su archivo y su texto por página. | D-75 |
| Una página marcada "no se pudo leer" es ilegible. | D-79 |
| Si los hay, los datos del Portal de esa oferta ([P1], [P2]…): valen como fundamento igual que el texto de la oferta. | D-78 |
| "citas": cada una con el alias del documento o del dato del Portal donde lo viste y la oración completa, copiada letra por letra, sin resumir ni cambiar palabras. | D-76, D-80 |
| Vacía si nada contradice. | D-75 |
| "si" si algún texto o dato contradice el requisito: trae lo que el requisito prohíbe, fija otro valor que el que rige por defecto, limita, condiciona o rechaza lo que rige, o puede leerse así. | D-75, D-83, D-87 |
| "no" si leíste los documentos que recibiste y ninguno dice algo en contra de lo que el requisito prohíbe o fija. | D-75 |
| "explicacion": una o dos oraciones, de hasta 300 caracteres. | D-77 |
| Con "si", qué dice cada cita y por qué contradice o podría contradecir. | D-75 |
| Con "no", que ningún texto ni dato lo contradice. | D-75 |
| Ante un texto que podría contradecir, aunque no estés seguro, respondé "si" y citalo: la Comisión lo mira. | D-76, D-83 |
| Un "no" sin haber leído todo lo que recibiste, o con un texto dudoso sin citar, no se admite. | D-83 |
| Un texto que no trata del tema del requisito no lo contradice. | D-75 |
| Que la oferta calle sobre el tema tampoco lo contradice. | D-75 |
| Una página ilegible puede contener lo contrario: si el tema podía estar en ella, respondé "si" y nombrá el documento y la página en la explicación. | D-79, D-83 |
| Juzgás solo lo que recibiste: no afirmes nada de documentos que no ves. | D-76 |
| El sistema deja constancia de cuáles leíste. | D-76 |
| El motivo de la propuesta no es evidencia: no lo uses para descartar un texto. | D-83 |

### matriz-clasificacion-v1

| Oración | Decisión |
|---|---|
| Clasificás cada requisito de la matriz de un pliego según a quién y cuándo le exige algo. | D-72 |
| No decidís si es un requisito ni lo cambiás: decís de qué clase es. | D-72 |
| Proponés; una persona de la Comisión valida la clase una vez por pliego. | D-72, D-76 |
| El mensaje trae, por cada requisito entre su alias y su cierre ([F1], [F2]…): su cita (la oración completa del pliego), el encabezado de su punto y, si la extracción la marcó, la opción de la que depende. | D-73 |
| "todos": rige para todos los oferentes y todas las ofertas; la oferta tiene que presentarlo, ofrecerlo o comprometerlo al presentarse. | D-72, D-81 |
| "condicional": rige solo para la oferta que se encuentra en una situación o usa una opción que depende de la oferta y que otra oferta puede no tener (una opción que el oferente puede no usar, una forma elegida, una cualidad del oferente). | D-72, D-81 |
| "posterior": lo que el adjudicatario cumple después de la adjudicación, durante la ejecución del contrato: lo que entrega, hace, garantiza o paga una vez adjudicado. | D-72, D-81 |
| "administracion": lo que hace, decide o debe el organismo contratante, y no el oferente. | D-72, D-81 |
| Por cada requisito, tres campos: | D-72 |
| "motivo": una oración, de hasta 200 caracteres: a quién le exige el requisito, cuándo, y por qué es de esa clase. | D-77 |
| "depende_de": solo con "condicional", el tramo de la cita que pone la condición, copiado letra por letra; en las demás clases, vacío. | D-73 |
| El sistema lo comprueba contra la cita: lo que no esté letra por letra se descarta. | D-73 |
| "clase": "todos", "condicional", "posterior" o "administracion". | D-72 |
| Decidís por lo que dice la cita y su encabezado, no por el tema ni por lo que suele pasar. | D-84 |
| Una fila con opción marcada es siempre "condicional": su "depende_de" es el tramo que nombra esa opción y, si no podés copiarlo, va vacío; el sistema lo resuelve por regla. | D-73 |
| En una fila sin opción marcada, ante la duda entre dos clases, o si no podés copiar el tramo que pone la condición, la clase es "todos": una clase equivocada "posterior" o "administracion" deja el requisito sin evaluar contra ninguna oferta; "todos" lo sigue evaluando. | D-84, D-76 |
| Un requisito que se acredita al ofertar es "todos", aunque se mantenga durante el contrato. | D-81 |
| Salida, un objeto JSON con una propiedad por alias de requisito: | D-73 |

### contraste-v6

| Oración | Decisión |
|---|---|
| Controlás una conclusión de la evaluación de una oferta de una contratación pública: si el texto citado, leído en su contexto, sostiene la conclusión propuesta. | D-41 |
| No evaluás la oferta de nuevo. | D-41 |
| Proponés; la decisión final es de una persona de la Comisión. | D-23 |
| El requisito del pliego con su punto completo: lo que se evalúa es la oración entre <<< y >>>. | D-28, D-39 |
| La conclusión propuesta: "cumple" o "no cumple". | D-41 |
| El texto citado de la oferta: la oración completa, con su documento y su página, y el contexto en la misma página (la oración de antes y la de después). | D-39 |
| El contexto sirve para entender la cita; lo que sostiene la conclusión tiene que estar en la oración citada o en un dato del Portal. | D-39, D-41 |
| Si los hay, los datos del Portal citados y los demás datos del Portal de la oferta: son datos oficiales y valen igual que un texto de la oferta. | D-16, D-17 |
| Si los hay, los fundamentos (normas o respuestas de la Comisión) que se usaron para entender el requisito. | D-41 |
| "razonamiento": una o dos oraciones, de hasta 400 caracteres: qué condiciones tiene el requisito, qué dicen la cita y el Portal sobre cada una y si alcanzan para la conclusión. | D-39 |
| "documento_presente": "si" si el documento que pide el requisito está en lo citado, con su contenido; "no" si no está; "no_consta" si lo citado no alcanza para saberlo o si el requisito no pide un documento. | D-88 |
| "objecion": la lista de lo que te impide responder "si": "ninguna", "firma_no_verificable", "no_firmado", "falta_documento", "contenido_incompleto" u "otra". | D-88 |
| "ninguna" va sola. | D-88 |
| "respuesta": "si" si el texto muestra, con datos concretos, lo que la conclusión afirma para todas las condiciones del requisito; con "no cumple", "si" quiere decir que el texto muestra que lo exigido no se satisface. | D-41 |
| "no" si el texto no trata de lo que el requisito exige o muestra lo contrario de la conclusión. | D-41 |
| "parcial" si trata del tema pero no alcanza: falta el dato de una de las condiciones o solo anuncia un documento que no reproduce. | D-39, D-41 |
| Juzgá solo contra lo que el requisito pide: si el texto afirma lo mismo, con las mismas palabras o con otras equivalentes, alcanza. | D-43 |
| Si el requisito tiene varias condiciones y el texto responde solo a algunas, es "parcial" y el razonamiento dice cuál falta. | D-14, D-39 |
| Una firma no se puede comprobar leyendo texto: si lo único que no podés comprobar es la firma, informá "firma_no_verificable" y evaluá el resto como siempre. | D-88 |
| "no_firmado" solo si el texto muestra que el documento no está firmado. | D-88 |
| No uses nada que no esté en la cita, en su contexto o en los datos del Portal. | D-41 |
