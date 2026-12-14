# Tablero de avance

> Se genera con `python tools/tablero.py` a partir de `specs/`. No editar a mano.

Leyenda: ✓ hecho · ▶ en curso · ◐ en verificación · ○ pendiente · ✕ bloqueada

## Proyecto

```mermaid
flowchart LR
  F001["▶ 001 · Normativa consultable con cita"]:::active
  F002["○ 002 · Análisis del pliego borrador"]:::todo
  F003["▶ 003 · Procedimiento, pliego final y…"]:::active
  F004["▶ 004 · Evaluación asistida de ofertas"]:::active
  F005["○ 005 · Hojas de compliance"]:::todo
  F006["○ 006 · Salidas de la evaluación"]:::todo
  F007["▶ 007 · Acceso por red"]:::active
  F008["▶ 008 · Ofertas y ficha por oferta"]:::active
  F009["○ 009 · Validación continua con la Co…"]:::todo
  F010["○ 010 · Asistente técnico"]:::todo
  F011["○ 011 · Pautas para documentos legibl…"]:::todo
  F012["▶ 012 · Importación asistida desde el…"]:::active
  F013["▶ 013 · Recorrido del procedimiento (…"]:::active
  F014["▶ 014 · Aplicación por secciones"]:::active
  F015["✓ 015 · Uso y elección del modelo"]:::done
  F016["▶ 016 · Calidad medible y modelos por…"]:::active
  F017["▶ 017 · Tableros de primer nivel y es…"]:::active
  F018["✓ 018 · El proceso a la vista"]:::done
  F019["✓ 019 · Las filas técnicas se deciden…"]:::done
  F020["✓ 020 · Evi, la guía del procedimiento"]:::done
  F021["✓ 021 · Una imagen por proyecto de tr…"]:::done
  F022["✓ 022 · Los controles externos del Cu…"]:::done
  F023["✓ 023 · Las preguntas a la Comisión,…"]:::done
  F024["✓ 024 · Pliego, oferta y sistema, sep…"]:::done
  F025["▶ 025 · Por hacer: un solo nombre y u…"]:::active
  F026["✓ 026 · La opinión del sistema, funda…"]:::done
  F027["✓ 027 · Opiniones que orientan y conf…"]:::done
  F028["▶ 028 · El sistema resuelve lo que pu…"]:::active
  F029["○ 029 · Proponer con dos niveles"]:::todo
  F030["▶ 030 · Segunda pasada con un modelo…"]:::active
  F031["▶ 031 · Vista simple del evaluador"]:::active
  F032["▶ 032 · El mismo requisito, tratado i…"]:::active
  F033["▶ 033 · Segunda lectura externa de lo…"]:::active
  F034["✓ 034 · «Probablemente cumple» y «Pro…"]:::done
  F035["▶ 035 · Evi al día, con preguntas de…"]:::active
  F036["✓ 036 · Los puntos externos se resuel…"]:::done
  F001 --> F002
  F003 --> F002
  F001 --> F003
  F003 --> F004
  F008 --> F004
  F005 --> F004
  F008 --> F005
  F004 --> F006
  F001 --> F007
  F003 --> F008
  F001 --> F009
  F003 --> F010
  F008 --> F010
  F003 --> F011
  F009 --> F011
  F003 --> F012
  F008 --> F012
  F003 --> F013
  F004 --> F013
  F008 --> F013
  F012 --> F013
  F013 --> F014
  F003 --> F015
  F004 --> F015
  F014 --> F015
  F004 --> F016
  F015 --> F016
  F014 --> F017
  F017 --> F018
  F004 --> F019
  F018 --> F020
  F004 --> F022
  F014 --> F023
  F014 --> F024
  F024 --> F025
  F025 --> F026
  F026 --> F027
  F004 --> F028
  F027 --> F028
  F028 --> F029
  F028 --> F030
  F030 --> F031
  F031 --> F032
  F032 --> F033
  F032 --> F034
  F034 --> F035
  F032 --> F036
  classDef done fill:#1a7f37,stroke:#116329,color:#ffffff
  classDef review fill:#0969da,stroke:#0550ae,color:#ffffff
  classDef active fill:#bf8700,stroke:#7d4e00,color:#ffffff
  classDef blocked fill:#cf222e,stroke:#a40e26,color:#ffffff
  classDef todo fill:#eaeef2,stroke:#8c959f,color:#24292f
```

| Feature | Qué entrega | Etapa | Tareas | Avance |
|---|---|---|---|---|
| [001 · Normativa consultable con cita](#001) | Las normas de compras cargadas, versionadas y consultables, con cada respuesta respaldada por el artículo que la sostiene | 4 de 7 · Desarrollo | 65/66 | ██████████ 98% |
| 002 · Análisis del pliego borrador | Opcional: un informe de cumplimiento de un pliego borrador contra la normativa, con preguntas a la Comisión sobre lo que no puede resolver, y su matriz de cumplimiento preliminar | No iniciada | — | — |
| [003 · Procedimiento, pliego final y matriz de cumplimiento](#003) | El procedimiento con su fecha de autorización; la carga del pliego final publicado; la matriz de cumplimiento (requisitos formales, económicos y técnicos que debe cumplir la oferta, cada uno con su cita al pliego) armada desde el pliego final y validada por la Comisión | 4 de 7 · Desarrollo | 64/66 | ██████████ 97% |
| [004 · Evaluación asistida de ofertas](#004) | Por cada oferta y cada requisito de la matriz, una propuesta de cumple, no cumple o no determinado con su fundamento (pliego, oferta, compliance, normativa o respuesta de la Comisión) y preguntas a la Comisión sobre lo que no puede resolver; la Comisión confirma, corrige o rechaza | 5 de 7 · Verificación | 30/30 | ██████████ 100% |
| 005 · Hojas de compliance | La carga, por la Comisión, del documento de compliance de cada oferta: lo verificado en sistemas no integrados (por ejemplo, que la póliza de garantía presentada esté vigente o que no haya deudas) | No iniciada | — | — |
| 006 · Salidas de la evaluación | Planilla por oferta y cuadro comparativo; el borrador de acta queda diferido | No iniciada | — | — |
| [007 · Acceso por red](#007) | Uso de la pantalla desde otras computadoras, con conexión cifrada y bloqueo tras intentos fallidos de clave | 4 de 7 · Desarrollo | 0/4 | ░░░░░░░░░░ 0% |
| [008 · Ofertas y ficha por oferta](#008) | La carga de cada oferta en varios documentos (PDF con texto o escaneado) y una ficha por oferta: síntesis de lo ofrecido frente a cada requisito de la matriz, con los documentos y fragmentos que lo respaldan | 5 de 7 · Verificación | 8/8 | ██████████ 100% |
| 009 · Validación continua con la Comisión | Un circuito único para que la Comisión responda y valide preguntas y respuestas del sistema, y registre sus respuestas. Cada cuestión resuelta puede quedar como fundamento (ADR-0009), como caso para medir al sistema o como pedido de cargar una norma o un documento. Lo que queda sin validar se ve como pendiente. Uso intensivo al principio, y después ante cuestiones que no se saben resolver | No iniciada | — | — |
| 010 · Asistente técnico | Un asistente que compara la parte técnica de cada oferta con las especificaciones del pliego, renglón por renglón, para ayudar a la Comisión a revisar el informe técnico del área requirente. No es vinculante: el resultado técnico sigue siendo el del área requirente | No iniciada | — | — |
| 011 · Pautas para documentos legibles por IA | Una sección que, con el sistema maduro, genera recomendaciones para redactar pliegos, circulares y aclaraciones de modo que la IA los analice mejor ("AI friendly"), sin perder sentido ni rigor técnico ni legal. Las pautas salen de lo aprendido al leer y medir casos reales en la 003 y siguientes (por ejemplo: circulares con "Donde dice / Debe decir" por cláusula numerada, anexos con título propio, una condición por oración, tablas legibles) y se validan con la Comisión antes de proponerlas | No iniciada | — | — |
| [012 · Importación asistida desde el Portal de Compras](#012) | El sistema explora la página pública del proceso en el Portal de Compras (datos, renglones, documentos, ofertas con totales, garantías y cotización por renglón), propone la carga y la Comisión la aprueba en el momento; revisión periódica de los procesos en curso | 6 de 7 · Auditoría | 8/8 | ██████████ 100% |
| [013 · Recorrido del procedimiento (aplicación mínima)](#013) | Una entrada con los procedimientos y, por procedimiento, sus etapas en orden con su estado, el avance en vivo de lo que corre en segundo plano y el acceso a cada decisión de la Comisión | 4 de 7 · Desarrollo | 9/13 | ███████░░░ 69% |
| [014 · Aplicación por secciones](#014) | La aplicación organizada en cinco secciones sin orden obligatorio (procedimiento, pliego y matriz, ofertas, evaluación y dictamen, normativas), cada una con subir archivos o tomarlos del Portal; reemplaza la organización por etapas de la 013 (ADR-0047) | 4 de 7 · Desarrollo | 42/46 | █████████░ 91% |
| [015 · Uso y elección del modelo](#015) | Corregir cómo se usa el modelo (instrucciones, citas de oración completa, encabezados, dato del Portal, preguntas a la Comisión) y comparar modelos locales con el uso corregido, para que la matriz propuesta y la evaluación sirvan a la Comisión (decisión del responsable del 2026-10-10) | Terminada | 35/35 | ██████████ 100% |
| [016 · Calidad medible y modelos por clase de dato](#016) | Verdad celda por celda para más casos públicos, instrucciones y reglas simplificadas, y uso medido de un modelo externo por etapa (matriz, verificación de citas) solo donde mejora, con lo reservado siempre local (ADR-0065); se trabaja en un clon aparte del piloto | 4 de 7 · Desarrollo | 28/39 | ███████░░░ 72% |
| [017 · Tableros de primer nivel y estética nueva](#017) | Cada sección abre con un tablero de información agregada y el detalle se despliega debajo del mosaico; ingreso con pendiente general, orden económico y plazos; estética negro, grises y blanco con verde lima, selector de tema, fotos del perfil con tono unificado y avance de los procesos largos (decisión del responsable del 2026-10-21) | 4 de 7 · Desarrollo | 27/33 | ████████░░ 82% |
| [018 · El proceso a la vista](#018) | Inicio con la lista de procedimientos y sus acciones, portada del procedimiento como foto del estado de los siete pasos (varios en curso a la vez) y cuadro de cumplimiento requisitos por ofertas con pliego y oferta lado a lado; solo cambia la exposición (decisión del responsable del 2026-11-17) | Terminada | 24/24 | ██████████ 100% |
| [019 · Las filas técnicas se deciden solo con el ok del informe técnico](#019) | El sistema rechaza y deja anotado todo pedido de confirmar, corregir o rechazar un cruce de una fila técnica por renglón, llegue por donde llegue; la pantalla no cambia (decisión del responsable del 2026-11-18, carril completo) | Terminada | 3/3 | ██████████ 100% |
| [020 · Evi, la guía del procedimiento](#020) | Un botón en cada pantalla abre el circuito de los siete pasos con «Usted está aquí», la explicación de cada paso y qué hacer en ese procedimiento; textos fijos, sin IA (decisión del responsable del 2026-11-18, carril liviano). Las preguntas respondidas por la IA local quedan para una segunda entrega experimental | Terminada | 2/2 | ██████████ 100% |
| [021 · Una imagen por proyecto de trabajo](#021) | Construir desde una copia de trabajo ya no pisa la imagen del piloto; el piloto conserva su nombre de imagen (falla hallada en el despliegue de la 020; decisión del responsable del 2026-11-19, carril liviano) | Terminada | 1/1 | ██████████ 100% |
| [022 · Los controles externos del Cuadro de la Comisión](#022) | La consulta de condenas por delitos dolosos queda como «Falta la hoja de compliance», y sanciones de ARCA y REPSAL se reconocen como dos consultas con su rótulo (Cuadro de cumplimiento de la Comisión del 2026-11-19; decisión del responsable del 2026-11-27, carril liviano) | Terminada | 2/2 | ██████████ 100% |
| [023 · Las preguntas a la Comisión, enteras a la vista](#023) | La tabla de preguntas y pedidos de subsanación muestra sus cuatro columnas sin desplazar hacia el costado (falla vista al preparar la demo del caso 00; decisión del responsable del 2026-11-28, carril liviano) | Terminada | 1/1 | ██████████ 100% |
| [024 · Pliego, oferta y sistema, separados a la vista](#024) | Cada pregunta a la Comisión y cada pedido de subsanación es una ficha que separa, con rótulo, ícono y forma propios, lo que pide el pliego, lo que dice la oferta y lo que propone el sistema; las mismas marcas en la propuesta y en los descartes (pedido del responsable del 2026-12-03, carril liviano) | Terminada | 4/4 | ██████████ 100% |
| [025 · Por hacer: un solo nombre y un solo número](#025) | Lo que falta hacer en la evaluación se llama y se cuenta igual en todas las pantallas: «punto» en lugar de «par», una sola lista «Por hacer» con puntos por decidir, informes técnicos por cargar y observaciones por decidir, y una sola ficha por punto, que incluye su pregunta o su subsanación (pedido del responsable del 2026-12-04, carril liviano) | 6 de 7 · Auditoría | 2/2 | ██████████ 100% |
| [026 · La opinión del sistema, fundada y primero](#026) | Cada punto abre con la opinión del sistema: el resultado en lenguaje llano, por qué y con qué evidencia (la oración completa del pliego, el archivo y la página de la oferta o los archivos leídos sin encontrarlo); después el texto puro del pliego y de la oferta; el aviso de que decide la Comisión una sola vez y el mismo nombre de resultado en el Cuadro y en el detalle (pedido del responsable del 2026-12-05, carril liviano) | Terminada | 3/3 | ██████████ 100% |
| [027 · Opiniones que orientan y confirmación en bloque](#027) | Toda opinión que no afirma dice qué documento o dato falta, con su nombre, qué punto del pliego lo pide, qué debería contener y en qué archivos se buscó; una consulta externa se nombra como consulta, con su registro; y la Comisión confirma varios puntos de una vez, con aviso de a cuántos se aplica (decisión del responsable del 2026-12-05, ADR-0084, P8 y P9) | Terminada | 2/2 | ██████████ 100% |
| [028 · El sistema resuelve lo que puede leer](#028) | «No aplica» fundado para las cláusulas condicionales que la oferta no activó y clasificación de cada requisito en la matriz; cumplimiento por ausencia propuesto por el modelo y revisado; la página ilegible afecta solo a lo que su documento podía responder; citas ubicadas aunque difieran en la forma; cuentas hechas por código (decisión del responsable del 2026-12-05, ADR-0084, P2, P3, P4, P6 y P7; carril completo) | 4 de 7 · Desarrollo | 36/39 | █████████░ 92% |
| 029 · Proponer con dos niveles | El sistema propone en firme o como probable, diciendo qué lo sostiene y qué falta para confirmarlo; cuando la revisión rechaza una cita, recibe la página entera y se busca otra evidencia; y se mide un modelo externo leyendo ofertas públicas, sin datos tributarios del oferente y con aviso de confirmación (decisión del responsable del 2026-12-05, ADR-0084, P12, P5 y P10; carril completo) | No iniciada | — | — |
| [030 · Segunda pasada con un modelo externo](#030) | Los puntos que la lectura local deja sin determinar se pueden consultar a un modelo externo, solo con documentos publicados de la oferta y solo si un evaluador lo autoriza en pantalla viendo qué sale; la respuesta vuelve como propuesta con su cita y queda registrado quién autorizó, qué salió y cuánto costó (ADR-0096; adelanta la medición de modelo externo prevista en la 029) | 4 de 7 · Desarrollo | 16/19 | ████████░░ 84% |
| [031 · Vista simple del evaluador](#031) | Cada sección abre con un resumen simple en vez de mosaicos: qué hay cargado, cómo está cada oferta en cinco estados con una sola cuenta para todas las pantallas, qué falta para dictaminar y la lista de puntos a la vista; todo número lleva a su detalle y coincide con él | 2 de 7 · Plan | 22/22 | ██████████ 100% |
| [032 · El mismo requisito, tratado igual en todas las ofertas](#032) | Seis decisiones (ADR-0104): la marca de presentación sale del Portal, «no consta» se decide por la respuesta cerrada, manda la condición, consulta externa solo por el texto del pliego, el artículo citado se asocia solo, y «probablemente cumple» dice qué se confirmó | 4 de 7 · Desarrollo | 15/16 | █████████░ 94% |
| [033 · Segunda lectura externa de los «Cumple», con las protecciones de la relectura](#033) | La segunda lectura externa de los «Cumple» no envía documentos de clases reservadas, exige la autorización del evaluador en pantalla y se puede pedir sobre una evaluación ya guardada (ADR-0107) | 7 de 7 · Despliegue | 13/13 | ██████████ 100% |
| [034 · «Probablemente cumple» y «Probablemente no cumple», a la vista](#034) | Con evidencia para cumple y ninguna para no cumple, el punto es «Probablemente cumple»; los probables se muestran y cuentan como resultados propios en todas las pantallas, sobre la evaluación ya guardada (ADR-0109) | Terminada | 10/10 | ██████████ 100% |
| [035 · Evi al día, con preguntas de la pantalla y respuesta por punto](#035) | Evi explica los siete resultados y la segunda lectura, ofrece preguntas de la pantalla abierta y responde por un punto del procedimiento con lo que el sistema ya propone, sin decidir | 6 de 7 · Auditoría | 2/2 | ██████████ 100% |
| [036 · Los puntos externos se resuelven con la hoja de compliance cargada](#036) | Con la hoja de la oferta cargada, cada punto que el pliego marca como consulta externa queda «Cumple» o «No cumple» según lo que la hoja asienta, con su cita; si la hoja no lo trata, sigue sin determinar | Terminada | 4/4 | ██████████ 100% |

<a id="001"></a>

## 001 · Normativa consultable con cita

**Etapa actual:** 4 de 7 · Desarrollo · [carpeta](../specs/001-normativa)

```mermaid
flowchart LR
  E0["✓ 1. Spec"]:::done --> E1["✓ 2. Plan"]:::done --> E2["✓ 3. Tareas"]:::done --> E3["▶ 4. Desarrollo"]:::active --> E4["○ 5. Verificación"]:::todo --> E5["○ 6. Auditoría"]:::todo --> E6["○ 7. Despliegue"]:::todo
  classDef done fill:#1a7f37,stroke:#116329,color:#ffffff
  classDef review fill:#0969da,stroke:#0550ae,color:#ffffff
  classDef active fill:#bf8700,stroke:#7d4e00,color:#ffffff
  classDef blocked fill:#cf222e,stroke:#a40e26,color:#ffffff
  classDef todo fill:#eaeef2,stroke:#8c959f,color:#24292f
```

### Qué falta

- **Próximo paso:** Desarrollar: 1 tarea sin terminar.
- ✕ T-066 · Casos y corrida corta de REQ-019 (bloqueada)

### Qué se hizo

- Etapas completas: Spec, Plan, Tareas.
- ✓ T-001 · Comprobar la GPU dentro de un contenedor (`3b7a8a77` 2026-10-02)
- ✓ T-002 · Levantar el motor de generación y medir su velocidad (`5fdf0169` 2026-10-02)
- ✓ T-003 · Levantar embeddings y reranker y medir la memoria de video (`d1eaa072` 2026-10-02)
- ✓ T-004 · Fijar Postgres con sus extensiones y búsqueda en español (`1a9d113e` 2026-10-02)
- ✓ T-005 · Armar el esqueleto de Django con sus librerías (`d771da60` 2026-10-02)
- ✓ T-006 · Crear usuarios con rol, ingreso y salida (`4ceae342` 2026-10-02, `f76f0a28` 2026-10-02)
- ✓ T-007 · Crear el registro de auditoría y el alta de usuarios (`960121ef` 2026-10-02, `04d537de` 2026-10-02)
- ✓ T-008 · Crear las tablas de normas, lecturas, unidades y pasajes (`210e12f9` 2026-10-02)
- ✓ T-009 · Crear las funciones de unidades consultables a una fecha (`9f1886e2` 2026-10-02, `b9ca5d36` 2026-10-02)
- ✓ T-010 · Crear la tabla del registro detallado de consultas (`cc485fc2` 2026-10-02)
- ✓ T-011 · Crear los clientes de IA, sus dobles y los parámetros (`fb2f6404` 2026-10-02)
- ✓ T-012 · Leer un PDF con texto (`977f8340` 2026-10-02, `ef7d9032` 2026-10-02)
- ✓ T-013 · Partir en artículos y armar el informe mínimo (`a4e03914` 2026-10-03)
- ✓ T-014 · Cargar una norma, listarla y ver su informe (`e53cc24d` 2026-10-03, `d115ccf7` 2026-10-03)
- ✓ T-015 · Validar una lectura y calcular pasajes y vectores (`420eae69` 2026-10-03, `845bdae1` 2026-10-03)
- ✓ T-016 · Armar la pantalla de consulta con sus tres bloques (`ceff61d8` 2026-10-03, `bb49b8c6` 2026-10-03)
- ✓ T-017 · Recuperar por significado y reordenar con el reranker (`f31dab69` 2026-10-03)
- ✓ T-018 · Generar la respuesta con esquema e insertar las citas (`33f0f080` 2026-10-03, `9830fe54` 2026-10-03)
- ✓ T-019 · Unir la consulta de punta a punta con su registro (`2685761c` 2026-10-03, `71fd67bb` 2026-10-03)
- ✓ T-020 · Probar el hilo mínimo con los servicios reales (`b520afe2` 2026-10-03)
- ✓ T-021 · Leer un PDF escaneado con reconocimiento de texto (`223295ea` 2026-10-03, `197dada0` 2026-10-03)
- ✓ T-022 · Leer una página web guardada (`3d9224fd` 2026-10-03, `c12d12ca` 2026-10-03)
- ✓ T-023 · Partir normas completas con incisos, anexos y considerandos (`07000e3d` 2026-10-03, `9fcf7ba9` 2026-10-03, `b3b20b97` 2026-10-03)
- ✓ T-024 · Partir dictámenes y recomendaciones en puntos y párrafos (`eee73f36` 2026-10-03, `33bb89f9` 2026-10-03)
- ✓ T-025 · Completar el informe de lectura (`8d488ab6` 2026-10-03, `894c7a78` 2026-10-03, `3986cbf2` 2026-10-03)
- ✓ T-026 · Avisar duplicados al cargar una norma (`7ff80c51` 2026-10-03, `dd34b1a7` 2026-10-03)
- ✓ T-027 · Releer un documento y reemplazar la lectura anterior (`025253bf` 2026-10-03, `154e3097` 2026-10-03)
- ✓ T-028 · Integrar los tres formatos en la carga (`0eae60c0` 2026-10-03)
- ✓ T-029 · Registrar relaciones entre normas y mostrar los vínculos (`eb8e4431` 2026-10-03, `7748cf71` 2026-10-03)
- ✓ T-030 · Registrar versiones de una norma (`28447756` 2026-10-03)
- ✓ T-031 · Partir en pasajes las unidades largas (`282ab7f0` 2026-10-03, `955ce907` 2026-10-03, `c1e20884` 2026-10-03)
- ✓ T-032 · Recuperar por tres caminos y unir los candidatos (`fde3aef8` 2026-10-03)
- ✓ T-033 · Seleccionar por categoría, sumar cambios y ordenar (`e839ed26` 2026-10-03, `a26c1c1a` 2026-10-03)
- ✓ T-034 · Completar instrucciones, marca de regímenes y orden (`c7ad4bc5` 2026-10-03, `fc426a7c` 2026-10-03)
- ✓ T-035 · Buscar unidades por artículo y por palabras (`5cf1cbc4` 2026-10-03, `92ec485a` 2026-10-03)
- ✓ T-036 · Entregar el documento original con sesión (`07ea00d0` 2026-10-03)
- ✓ T-037 · Mostrar las citas con categoría, papel y cambios (`aa4b4366` 2026-10-03, `2ca66e65` 2026-10-03)
- ✓ T-038 · Registrar ingresos, ingresos fallidos y rechazos por rol (`2ef5e3b9` 2026-10-03)
- ✓ T-039 · Correr el conjunto de preguntas y medir las exigencias (`df00322f` 2026-10-03, `13ae5e6b` 2026-10-03, `97c998c8` 2026-10-03)
- ✓ T-040 · Unir recuperación y generación completas con su registro (`218774ce` 2026-10-03, `ec724838` 2026-10-03, `1479dcd7` 2026-10-03)
- ✓ T-041 · Mostrar y registrar la búsqueda en la pantalla (`ae7f2715` 2026-10-03, `3e34bf9f` 2026-10-03)
- ✓ T-042 · Agregar calibración del umbral y comparación de corridas (`a7af689a` 2026-10-03, `ef536b1f` 2026-10-03, `32e5b9ab` 2026-10-03)
- ✓ T-043 · Cargar y validar el corpus real y ajustar las reglas (`1846ff00` 2026-10-03, `21dfe482` 2026-10-03, `1095c721` 2026-10-03, `5104eb29` 2026-10-03)
- ✓ T-044 · Registrar relaciones, versiones y modificatorias del corpus
- ✓ T-045 · Calibrar el umbral con el conjunto de preguntas (`817b1463` 2026-10-03, `10e2c885` 2026-10-03)
- ✓ T-046 · Correr las evals y medir tiempo y memoria
- ✓ T-047 · Probar una consulta con la red desconectada
- ✓ T-048 · Probar el respaldo y la restauración de la base
- ✓ T-049 · Levantar todo desde cero y dejar datos para el runbook
- ✓ T-050 · Partir la 297/03 y el cuerpo de la 247/2022 desde la web (`c27c9c4a` 2026-10-03, `5941a37c` 2026-10-03)
- ✓ T-051 · Registrar las modificatorias sin cargar de una norma (`375ba21e` 2026-10-03, `73a199a9` 2026-10-03)
- ✓ T-052 · Avisar modificatorias sin cargar en respuesta y búsqueda (`5eb10590` 2026-10-03, `84ad9d44` 2026-10-03, `8b432188` 2026-10-03)
- ✓ T-053 · Conservar la eñe en la búsqueda por palabras (`18a8d597` 2026-10-02, `122f9c79` 2026-10-02)
- ✓ T-054 · Pasar a la aplicación las variables de los servicios de IA (`4f4fea7c` 2026-10-03)
- ✓ T-055 · Agregar el nombre de cita de la norma (`ff230c8e` 2026-10-03, `88796e62` 2026-10-03)
- ✓ T-056 · Mostrar en la búsqueda solo lo vigente, con casilla para los derogados (`7c345454` 2026-10-03)
- ✓ T-057 · Tratar AFIP y ARCA como el mismo organismo (`98b3ef60` 2026-10-03, `d27d51ab` 2026-10-03)
- ✓ T-058 · Corrector tolerante de datos clave (`ab1d1f1b` 2026-10-03, `9eaddbe2` 2026-10-03)
- ✓ T-059 · Reescribir los datos clave del conjunto dorado
- ✓ T-060 · Calibración por hueco, lote de aceptación y margen de error en las evals (`9025f486` 2026-10-03)
- ✓ T-061 · Redactar el lote de aceptación
- ✓ T-062 · Fijar el umbral con la regla nueva (`faff0ccc` 2026-10-03, `7c321bdd` 2026-10-03)
- ✓ T-063 · Instrucciones para responder la remisión a una norma no cargada (`0b6cbaeb` 2026-10-03, `d5b96d4f` 2026-10-03)
- ✓ T-064 · Reescribir EV-027, EV-028 y EV-029 como preguntas con respuesta
- ✓ T-065 · Corregir la espera intermitente de `test_wait` y el borde de la calibración (`4ff607b4` 2026-10-03)

### Mapa de tareas

```mermaid
flowchart TD
  T001["✓ T-001 · Comprobar la GPU dentro de un contenedor"]:::done
  T002["✓ T-002 · Levantar el motor de generación y medir su…"]:::done
  T003["✓ T-003 · Levantar embeddings y reranker y medir la m…"]:::done
  T004["✓ T-004 · Fijar Postgres con sus extensiones y búsque…"]:::done
  T005["✓ T-005 · Armar el esqueleto de Django con sus librer…"]:::done
  T006["✓ T-006 · Crear usuarios con rol, ingreso y salida"]:::done
  T007["✓ T-007 · Crear el registro de auditoría y el alta de…"]:::done
  T008["✓ T-008 · Crear las tablas de normas, lecturas, unida…"]:::done
  T009["✓ T-009 · Crear las funciones de unidades consultable…"]:::done
  T010["✓ T-010 · Crear la tabla del registro detallado de co…"]:::done
  T011["✓ T-011 · Crear los clientes de IA, sus dobles y los…"]:::done
  T012["✓ T-012 · Leer un PDF con texto"]:::done
  T013["✓ T-013 · Partir en artículos y armar el informe míni…"]:::done
  T014["✓ T-014 · Cargar una norma, listarla y ver su informe"]:::done
  T015["✓ T-015 · Validar una lectura y calcular pasajes y ve…"]:::done
  T016["✓ T-016 · Armar la pantalla de consulta con sus tres…"]:::done
  T017["✓ T-017 · Recuperar por significado y reordenar con e…"]:::done
  T018["✓ T-018 · Generar la respuesta con esquema e insertar…"]:::done
  T019["✓ T-019 · Unir la consulta de punta a punta con su re…"]:::done
  T020["✓ T-020 · Probar el hilo mínimo con los servicios rea…"]:::done
  T021["✓ T-021 · Leer un PDF escaneado con reconocimiento de…"]:::done
  T022["✓ T-022 · Leer una página web guardada"]:::done
  T023["✓ T-023 · Partir normas completas con incisos, anexos…"]:::done
  T024["✓ T-024 · Partir dictámenes y recomendaciones en punt…"]:::done
  T025["✓ T-025 · Completar el informe de lectura"]:::done
  T026["✓ T-026 · Avisar duplicados al cargar una norma"]:::done
  T027["✓ T-027 · Releer un documento y reemplazar la lectura…"]:::done
  T028["✓ T-028 · Integrar los tres formatos en la carga"]:::done
  T029["✓ T-029 · Registrar relaciones entre normas y mostrar…"]:::done
  T030["✓ T-030 · Registrar versiones de una norma"]:::done
  T031["✓ T-031 · Partir en pasajes las unidades largas"]:::done
  T032["✓ T-032 · Recuperar por tres caminos y unir los candi…"]:::done
  T033["✓ T-033 · Seleccionar por categoría, sumar cambios y…"]:::done
  T034["✓ T-034 · Completar instrucciones, marca de regímenes…"]:::done
  T035["✓ T-035 · Buscar unidades por artículo y por palabras"]:::done
  T036["✓ T-036 · Entregar el documento original con sesión"]:::done
  T037["✓ T-037 · Mostrar las citas con categoría, papel y ca…"]:::done
  T038["✓ T-038 · Registrar ingresos, ingresos fallidos y rec…"]:::done
  T039["✓ T-039 · Correr el conjunto de preguntas y medir las…"]:::done
  T040["✓ T-040 · Unir recuperación y generación completas co…"]:::done
  T041["✓ T-041 · Mostrar y registrar la búsqueda en la panta…"]:::done
  T042["✓ T-042 · Agregar calibración del umbral y comparació…"]:::done
  T043["✓ T-043 · Cargar y validar el corpus real y ajustar l…"]:::done
  T044["✓ T-044 · Registrar relaciones, versiones y modificat…"]:::done
  T045["✓ T-045 · Calibrar el umbral con el conjunto de pregu…"]:::done
  T046["✓ T-046 · Correr las evals y medir tiempo y memoria"]:::done
  T047["✓ T-047 · Probar una consulta con la red desconectada"]:::done
  T048["✓ T-048 · Probar el respaldo y la restauración de la…"]:::done
  T049["✓ T-049 · Levantar todo desde cero y dejar datos para…"]:::done
  T050["✓ T-050 · Partir la 297/03 y el cuerpo de la 247/2022…"]:::done
  T051["✓ T-051 · Registrar las modificatorias sin cargar de…"]:::done
  T052["✓ T-052 · Avisar modificatorias sin cargar en respues…"]:::done
  T053["✓ T-053 · Conservar la eñe en la búsqueda por palabras"]:::done
  T054["✓ T-054 · Pasar a la aplicación las variables de los…"]:::done
  T055["✓ T-055 · Agregar el nombre de cita de la norma"]:::done
  T056["✓ T-056 · Mostrar en la búsqueda solo lo vigente, con…"]:::done
  T057["✓ T-057 · Tratar AFIP y ARCA como el mismo organismo"]:::done
  T058["✓ T-058 · Corrector tolerante de datos clave"]:::done
  T059["✓ T-059 · Reescribir los datos clave del conjunto dor…"]:::done
  T060["✓ T-060 · Calibración por hueco, lote de aceptación y…"]:::done
  T061["✓ T-061 · Redactar el lote de aceptación"]:::done
  T062["✓ T-062 · Fijar el umbral con la regla nueva"]:::done
  T063["✓ T-063 · Instrucciones para responder la remisión a…"]:::done
  T064["✓ T-064 · Reescribir EV-027, EV-028 y EV-029 como pre…"]:::done
  T065["✓ T-065 · Corregir la espera intermitente de test_wai…"]:::done
  T066["✕ T-066 · Casos y corrida corta de REQ-019"]:::blocked
  T001 --> T002
  T002 --> T003
  T003 --> T004
  T004 --> T005
  T005 --> T006
  T006 --> T007
  T007 --> T008
  T008 --> T009
  T009 --> T010
  T010 --> T011
  T008 --> T012
  T012 --> T013
  T013 --> T014
  T055 --> T014
  T011 --> T015
  T010 --> T016
  T011 --> T017
  T017 --> T018
  T016 --> T019
  T018 --> T019
  T014 --> T020
  T015 --> T020
  T019 --> T020
  T054 --> T020
  T012 --> T021
  T012 --> T022
  T013 --> T023
  T023 --> T024
  T024 --> T025
  T014 --> T026
  T025 --> T026
  T015 --> T027
  T026 --> T027
  T021 --> T028
  T022 --> T028
  T027 --> T028
  T009 --> T029
  T014 --> T029
  T015 --> T030
  T015 --> T031
  T019 --> T032
  T032 --> T033
  T019 --> T034
  T010 --> T035
  T008 --> T036
  T019 --> T037
  T036 --> T037
  T014 --> T038
  T015 --> T038
  T019 --> T039
  T033 --> T040
  T034 --> T040
  T035 --> T041
  T037 --> T041
  T040 --> T041
  T039 --> T042
  T040 --> T042
  T020 --> T043
  T028 --> T043
  T031 --> T043
  T041 --> T043
  T050 --> T043
  T029 --> T044
  T030 --> T044
  T043 --> T044
  T051 --> T044
  T052 --> T044
  T042 --> T045
  T044 --> T045
  T045 --> T046
  T058 --> T046
  T059 --> T046
  T060 --> T046
  T061 --> T046
  T062 --> T046
  T063 --> T046
  T064 --> T046
  T038 --> T047
  T046 --> T047
  T047 --> T048
  T048 --> T049
  T022 --> T050
  T025 --> T050
  T029 --> T051
  T041 --> T052
  T051 --> T052
  T009 --> T053
  T011 --> T054
  T015 --> T055
  T052 --> T056
  T056 --> T057
  T042 --> T058
  T045 --> T059
  T058 --> T059
  T058 --> T060
  T059 --> T061
  T060 --> T061
  T064 --> T061
  T059 --> T062
  T060 --> T062
  T060 --> T063
  T062 --> T063
  T064 --> T063
  T059 --> T064
  T060 --> T065
  T046 --> T066
  classDef done fill:#1a7f37,stroke:#116329,color:#ffffff
  classDef review fill:#0969da,stroke:#0550ae,color:#ffffff
  classDef active fill:#bf8700,stroke:#7d4e00,color:#ffffff
  classDef blocked fill:#cf222e,stroke:#a40e26,color:#ffffff
  classDef todo fill:#eaeef2,stroke:#8c959f,color:#24292f
```

### Requisitos

| Requisito | Descripción | Tareas | Estado |
|---|---|---|---|
| REQ-001 | El sistema debe incorporar una norma a partir de su documento, registrando tipo, número, organismo emisor, título, fecha de publicación, fecha de vigencia y fuente de donde se obtuvo | T-008, T-014, T-055, T-057 | ✓ cubierto |
| REQ-002 | El sistema debe conservar el documento original de cada norma y permitir verlo | T-014, T-036, T-048 | ✓ cubierto |
| REQ-003 | El sistema debe dividir cada documento en unidades citables, cada una con su ubicación: considerando, artículo, inciso o anexo en las normas, y también el texto normativo que no lleva número de artículo, como una cláusula transitoria, con el nombre que le da el documento; punto o párrafo en dictámenes y recomendaciones | T-008, T-013, T-023, T-024, T-031, T-043, T-050 | ✓ cubierto |
| REQ-004 | El sistema debe entregar, por cada norma incorporada, un informe de lectura: cuántas unidades reconoció, cuáles páginas no pudo leer y qué no pudo ubicar | T-012, T-013, T-014, T-021, T-025, T-027, T-028, T-043 | ✓ cubierto |
| REQ-005 | Una norma debe quedar disponible para consultas solo después de que una persona valide su informe de lectura | T-009, T-015, T-017, T-027, T-032, T-035, T-043 | ✓ cubierto |
| REQ-006 | El sistema debe registrar las relaciones entre normas: cuál modifica, complementa, reglamenta o deroga a cuál. Cuando el cambio alcanza a unidades concretas, la relación se registra entre esas unidades | T-029, T-035, T-041, T-044 | ✓ cubierto |
| REQ-007 | El sistema debe mantener las versiones de cada norma y, para una fecha dada, indicar qué unidades estaban vigentes y qué normas las habían modificado o derogado, mostrando el texto literal de cada una | T-009, T-029, T-030, T-033, T-037, T-044 | ✓ cubierto |
| REQ-008 | El sistema debe responder consultas en lenguaje natural sobre la normativa, y cada afirmación de la respuesta debe llevar la cita de la unidad que la sostiene, con su texto literal | T-001, T-002, T-003, T-004, T-011, T-017, T-018, T-019, T-020, T-031, T-032, T-034, T-039, T-040, T-042, T-046, T-047, T-054, T-057, T-058, T-059, T-060, T-061, T-063, T-064, T-065 | ✓ cubierto |
| REQ-009 | Cuando la normativa cargada no permite responder, el resultado debe ser "no determinado", sin afirmar nada | T-002, T-003, T-011, T-017, T-018, T-019, T-034, T-039, T-040, T-042, T-045, T-046, T-060, T-061, T-062, T-063, T-064, T-065 | ✓ cubierto |
| REQ-010 | El sistema debe permitir buscar unidades por norma y número de artículo, y por palabras del texto, desde la pantalla de consulta. La búsqueda muestra solo las unidades vigentes a la fecha de autorización; las derogadas aparecen solo si la persona lo pide expresamente, marcadas como tales | T-004, T-009, T-035, T-041, T-053, T-056, T-057 | ✓ cubierto |
| REQ-011 | El sistema debe avisar cuando se intenta cargar una norma que ya está incorporada. Si es el mismo archivo, no lo incorpora; si es la misma norma en otro archivo o formato, pide confirmación expresa | T-008, T-026 | ✓ cubierto |
| REQ-012 | El sistema debe registrar cada carga, validación y consulta con lo necesario para reconstruirla: quién, cuándo, sobre qué versión de la normativa, qué se recuperó y qué se respondió | T-007, T-008, T-010, T-014, T-015, T-019, T-020, T-026, T-038, T-040, T-041, T-048, T-049, T-051, T-052, T-054, T-056 | ✓ cubierto |
| REQ-013 | El sistema debe ofrecer una pantalla de consulta donde una persona escribe su pregunta y ve la respuesta con sus citas; desde cada cita se ve el texto literal de la unidad y se puede abrir la norma original | T-005, T-016, T-019, T-020, T-037, T-047, T-055 | ✓ cubierto |
| REQ-014 | La pantalla de consulta debe distinguir a simple vista una respuesta con fundamento de un resultado "no determinado" | T-016, T-037 | ✓ cubierto |
| REQ-015 | El sistema debe incorporar normas en tres formatos: PDF con texto, PDF escaneado y página web guardada. Cuando el texto de una unidad se obtuvo por reconocimiento sobre una imagen, debe quedar indicado en la unidad y en el informe de lectura | T-012, T-021, T-022, T-025, T-028, T-037, T-043 | ✓ cubierto |
| REQ-016 | El sistema debe exigir usuario y clave para ingresar. Cada usuario tiene un rol: lectura, que permite consultar y buscar; o lectura y escritura, que además permite cargar y validar normas y registrar relaciones y versiones | T-005, T-006, T-007, T-038, T-049 | ✓ cubierto |
| REQ-017 | El sistema debe registrar la categoría de cada documento: régimen específico, otra normativa aplicable, marco nacional, dictamen legal o recomendación de auditoría | T-008, T-014 | ✓ cubierto |
| REQ-018 | Cada cita debe mostrar la categoría de su documento. En una respuesta, las citas del régimen específico van primero; las del marco nacional se presentan como marco; los dictámenes y las recomendaciones se presentan como criterio que acompaña; los considerandos se presentan como contexto, identificados como tales y después del articulado | T-033, T-034, T-037, T-040, T-046 | ✓ cubierto |
| REQ-019 | Cuando el régimen específico y el marco nacional tratan el mismo punto de manera distinta, la respuesta debe mostrar ambos textos y señalar el del régimen específico como el aplicable | T-033, T-034, T-037, T-040, T-046, T-066 | ✕ bloqueado |
| REQ-020 | Cada consulta y cada búsqueda se hacen para una fecha de autorización del procedimiento, que la persona indica en la pantalla; por defecto es la del día. El sistema responde con lo que regía a esa fecha y muestra qué régimen aplicó | T-008, T-009, T-014, T-016, T-019, T-020, T-032, T-035, T-039, T-041, T-042, T-043, T-044, T-046, T-055, T-056, T-058, T-059, T-061 | ✓ cubierto |
| REQ-021 | El sistema debe permitir registrar que una norma tiene modificatorias todavía no cargadas, identificando cada una. Mientras queden, toda respuesta o búsqueda que muestre una unidad de esa norma avisa que puede haber cambios que el sistema no conoce e indica cuántas modificatorias faltan cargar | T-008, T-039, T-042, T-044, T-046, T-051, T-052, T-057 | ✓ cubierto |

<a id="003"></a>

## 003 · Procedimiento, pliego final y matriz de cumplimiento

**Etapa actual:** 4 de 7 · Desarrollo (1 dudas abiertas) · [carpeta](../specs/003-pliego-matriz)

```mermaid
flowchart LR
  E0["✓ 1. Spec"]:::done --> E1["✓ 2. Plan"]:::done --> E2["✓ 3. Tareas"]:::done --> E3["▶ 4. Desarrollo"]:::active --> E4["○ 5. Verificación"]:::todo --> E5["○ 6. Auditoría"]:::todo --> E6["○ 7. Despliegue"]:::todo
  classDef done fill:#1a7f37,stroke:#116329,color:#ffffff
  classDef review fill:#0969da,stroke:#0550ae,color:#ffffff
  classDef active fill:#bf8700,stroke:#7d4e00,color:#ffffff
  classDef blocked fill:#cf222e,stroke:#a40e26,color:#ffffff
  classDef todo fill:#eaeef2,stroke:#8c959f,color:#24292f
```

### Qué falta

- **Próximo paso:** Desarrollar: 2 tareas sin terminar.
- ○ T-106 · Medir el filtro, las sugerencias y el respaldo normativo con el caso-00 y ajustarlos (pendiente)
- ○ T-122 · Mostrar los cambios vigentes de la norma al proponer consecuencias, o no fundar en unidades modificadas (pendiente)

### Qué se hizo

- Etapas completas: Spec, Plan, Tareas.
- ✓ T-067 · Crear las tablas, los tipos de hecho y los parámetros de la 003 (`bdf0c757` 2026-10-03, `503e52f6` 2026-10-03, `c4eec914` 2026-10-03)
- ✓ T-068 · Sumar el rol de la Comisión a los usuarios (`25dca059` 2026-10-03)
- ✓ T-069 · Registrar un procedimiento y mostrar su régimen (`abd641a5` 2026-10-03)
- ✓ T-070 · Partir un pliego en tramos con renglones, clase por sección y control de cobertura (`0eb72dc8` 2026-10-03, `27c48dcd` 2026-10-03)
- ✓ T-071 · Ejecutar pedidos en segundo plano con su propio motor (`126bcf7b` 2026-10-03, `d7c2a284` 2026-10-03)
- ✓ T-072 · Cargar los documentos del pliego y leerlos en segundo plano (`ce61ba49` 2026-10-03, `7dd8e364` 2026-10-03, `a8e44555` 2026-10-03)
- ✓ T-073 · Proponer la matriz en nivel media, con filas técnicas por renglón (`4ead4b66` 2026-10-03, `b1fc4201` 2026-10-03)
- ✓ T-074 · Mostrar la matriz propuesta con la leyenda de borrador, la cobertura y el aviso de fin (`14bdf45e` 2026-10-03)
- ✓ T-075 · Probar el hilo mínimo con el caso-00 y los servicios reales
- ✓ T-076 · Preparar la lista esperada del caso-00
- ✓ T-077 · Medir una propuesta contra una lista esperada (`7f38de67` 2026-10-03, `89be4091` 2026-10-03)
- ✓ T-078 · Completar los niveles alta y exigente (`eb07cf5b` 2026-10-03, `062b7044` 2026-10-03)
- ✓ T-079 · Revisar la matriz: confirmar, corregir, quitar y agregar (`6f1d7ced` 2026-10-04, `99b6f897` 2026-10-04, `079bc826` 2026-10-04)
- ✓ T-080 · Sugerir consecuencias con fundamento (`5bd4a619` 2026-10-04, `9325480d` 2026-10-04)
- ✓ T-081 · Elegir la consecuencia en la pantalla, con su motivo (`5c5c2515` 2026-10-04, `f7671a6c` 2026-10-04)
- ✓ T-082 · Validar la matriz y abrir versiones nuevas (`6075ebf1` 2026-10-04, `7aca471f` 2026-10-04)
- ✓ T-083 · Incorporar circulares y respuestas a consultas (`0169b783` 2026-10-04, `89ecc70f` 2026-10-04, `5b5dcc2a` 2026-10-04)
- ✓ T-084 · Correr la medición del caso-00
- ✓ T-085 · Ofrecer solo los niveles que mejoran (`94b2968f` 2026-10-04, `83288a89` 2026-10-04)
- ✓ T-086 · Imprimir y exportar la matriz a PDF con la leyenda de borrador (`6eae612d` 2026-10-04, `28da1a58` 2026-10-04, `edc112f6` 2026-10-04)
- ✓ T-087 · Comparar en la misma zona horaria la fecha de lectura del informe (`5a07f912` 2026-10-03)
- ✓ T-088 · Cambiar el rol de la Comisión de un usuario existente, con registro (`94ab0d57` 2026-10-04)
- ✓ T-089 · Contar bien las páginas en la extrapolación de tiempos (`067485c0` 2026-10-04)
- ✓ T-090 · Investigar y corregir los reinicios de los servidores de generación (`2c408bd7` 2026-10-04)
- ✓ T-091 · Comparar niveles medidos en corridas separadas (`2bacc1c3` 2026-10-04)
- ✓ T-092 · Aceptar las divisiones de la completitud aunque el original no coincida letra por letra (`96533e1a` 2026-10-04, `580cc6b5` 2026-10-04)
- ✓ T-093 · Ajustar las instrucciones con el caso-00 (enumeraciones, tablas, condiciones como efecto) (`86b2e769` 2026-10-04)
- ✓ T-094 · Medir la aceptación con los casos 01 y 02
- ✓ T-095 · Contar como "a revisión obligatoria" los requisitos en tramos pendientes (`e5326527` 2026-10-04, `4480d628` 2026-10-04, `3509e0c2` 2026-10-04)
- ✓ T-096 · Corregir la cobertura de tramos de `medir_matriz` cuando hay circulares (`56892b07` 2026-10-04)
- ✓ T-097 · Corregir la cita literal de las filas técnicas con varios documentos en `medir_matriz` (`8e2f6f2c` 2026-10-04)
- ✓ T-098 · Corregir la pasada de circulares (fuentes, tramos descartados y no ubicados) (`91dfa171` 2026-10-04, `ade33cd3` 2026-10-04)
- ✓ T-099 · Crear la tabla de filas descartadas, el estado de sugerencia, el respaldo normativo, las citas repetidas y los parámetros del filtro (`60b3e30f` 2026-10-04)
- ✓ T-100 · Quitar el nivel "media" y dejar un solo proceso registrado (`4b49bad7` 2026-10-04, `b271132d` 2026-10-04)
- ✓ T-101 · Unificar las filas que repiten la misma condición (`cdae731e` 2026-10-04, `c0fb425a` 2026-10-04, `432b167f` 2026-10-04, `faedb67d` 2026-10-04)
- ✓ T-102 · Filtrar con dos preguntas y repartir cada fila en firme, sugerencia o descartada (`387d127f` 2026-10-04, `38b1a5a9` 2026-10-04)
- ✓ T-103 · Medir los sobrantes sobre las filas firmes, con tope e informe de descartadas (`c6312020` 2026-10-04, `73b947a9` 2026-10-04)
- ✓ T-104 · Listar y devolver las filas descartadas, y revisar por grupos (`db7c8e29` 2026-10-04)
- ✓ T-105 · Mostrar las descartadas, las citas repetidas y la revisión por grupos (`aeb4cc5b` 2026-10-04)
- ✓ T-107 · Decidir con el responsable el tope, la lista y las sugerencias con lo medido en el caso-00
- ✓ T-108 · Medir la aceptación del proceso con filtro y sugerencias con los casos 01 y 02, y REQ-031 con los casos 03 y 04
- ✓ T-109 · Buscar el respaldo normativo de cada sugerencia, sin que nunca la descarte (`deffcef0` 2026-10-04, `a83f2259` 2026-10-04, `d90da9b5` 2026-10-04)
- ✓ T-110 · Decidir las sugerencias: pasar a requisito o quitar, una por una o por grupo, y bloquear la validación (`19b59ad7` 2026-10-04)
- ✓ T-111 · Medir las sugerencias y el respaldo normativo: a revisión obligatoria e informe (`1cf27839` 2026-10-04, `4f651049` 2026-10-04)
- ✓ T-112 · Mostrar la sección de sugerencias con su respaldo en la pantalla y en la impresión (`a6115fe6` 2026-10-04)
- ✓ T-113 · Pasada de circulares, entrega 1: unidades de cambio aplicadas por clave, sin modelo (`cb8072c8` 2026-10-04)
- ✓ T-114 · Crear el campo de original en un anexo, el pedido de extracción de cambios y los parámetros de circulares (`8b858d66` 2026-10-04)
- ✓ T-115 · Pasada de circulares, entrega 2: el modelo extrae la lista de cambios donde no hay clave (`1955dc6d` 2026-10-04, `63f815cc` 2026-10-04)
- ✓ T-116 · Mostrar y imprimir el original en el anexo, el cambio agrupado y el requisito agregado por una circular (`894321ed` 2026-10-04, `f17dce38` 2026-10-04)
- ✓ T-117 · Medir REQ-031 por fila en `medir_matriz`: documento, fecha, texto original y vigente (`d0db99ba` 2026-10-04, `f1ff70c6` 2026-10-04)
- ✓ T-118 · Cargar los casos 05 y 06 y preparar sus listas esperadas de circulares
- ✓ T-119 · Actualizar la lista esperada del caso-01 con las filas que las circulares afectan
- ✓ T-120 · Medir y ajustar la pasada de circulares con los casos 01, 05 y 06, con estabilidad (`eec12a10` 2026-10-05, `f8b51df0` 2026-10-05, `fb8f1b65` 2026-10-05)
- ✓ T-121 · Corregir el consumo de memoria de la medición (citas que cargaban cada una su lectura) (`215300cd` 2026-10-04, `39b91038` 2026-10-04)
- ✓ T-123 · Corregir la medición: citas de otra lectura y filas suprimidas por una circular (`367acd82` 2026-10-04, `4f2f044e` 2026-10-04)
- ✓ T-124 · Pasada de circulares: original en el anexo por título y requisitos que agrega un "Debe decir" (`1a296acf` 2026-10-04, `464d2ca4` 2026-10-04)
- ✓ T-125 · Corregir el criterio del filtro que descartó requisitos reales (`42646c11` 2026-10-04, `2e720188` 2026-10-04, `409557a6` 2026-10-04)
- ✓ T-126 · Mostrar la cadena completa de circulares que modifican una misma condición (`e745b70a` 2026-10-05, `5a4c0da8` 2026-10-05)
- ✓ T-127 · Impedir que una aclaración termine como supresión y registrar la versión de `circulares_cambios` (`064c2c87` 2026-10-05, `678ff48d` 2026-10-05)
- ✓ T-128 · Aplicar una aclaración de cláusula a todas sus citas (`aef659fe` 2026-10-05, `dac45136` 2026-10-05)
- ✓ T-129 · Reconocer supresiones dichas con sustantivo y aplicar la aclaración de un renglón a sus citas (`83bf8146` 2026-10-05)
- ✓ T-137 · Pasada de circulares: revisión obligatoria visible ante un cambio sin resolver y las tres causas de la aceptación a ciegas (`791260a3` 2026-10-05, `a2d546cd` 2026-10-05, `1159d3bf` 2026-10-05, `9e1eff1c` 2026-10-05, `c0281a29` 2026-10-05, `25a7b4d2` 2026-10-05, `0f14d173` 2026-10-05)
- ✓ T-147 · Circulares: aviso en la fila que cambia (#183) y medición del criterio de ADR-0034 (`0b214c59` 2026-10-05, `c9542432` 2026-10-05, `e7f25546` 2026-10-05)
- ✓ T-178 · Pliegos nuevos: cláusulas de primer nivel sin punto, recuadros de una columna, obligaciones de ejecución, garantía de mantenimiento como sugerencia con respaldo normativo (prueba con el proceso AABN5) (`1b1621a9` 2026-10-07, `0eec0967` 2026-10-07, `0dbd7006` 2026-10-07, `be3279ec` 2026-10-07, `0f0876dd` 2026-10-07, `370d0a41` 2026-10-07)

### Mapa de tareas

```mermaid
flowchart TD
  T067["✓ T-067 · Crear las tablas, los tipos de hecho y los…"]:::done
  T068["✓ T-068 · Sumar el rol de la Comisión a los usuarios"]:::done
  T069["✓ T-069 · Registrar un procedimiento y mostrar su rég…"]:::done
  T070["✓ T-070 · Partir un pliego en tramos con renglones, c…"]:::done
  T071["✓ T-071 · Ejecutar pedidos en segundo plano con su pr…"]:::done
  T072["✓ T-072 · Cargar los documentos del pliego y leerlos…"]:::done
  T073["✓ T-073 · Proponer la matriz en nivel media, con fila…"]:::done
  T074["✓ T-074 · Mostrar la matriz propuesta con la leyenda…"]:::done
  T075["✓ T-075 · Probar el hilo mínimo con el caso-00 y los…"]:::done
  T076["✓ T-076 · Preparar la lista esperada del caso-00"]:::done
  T077["✓ T-077 · Medir una propuesta contra una lista espera…"]:::done
  T078["✓ T-078 · Completar los niveles alta y exigente"]:::done
  T079["✓ T-079 · Revisar la matriz: confirmar, corregir, qui…"]:::done
  T080["✓ T-080 · Sugerir consecuencias con fundamento"]:::done
  T081["✓ T-081 · Elegir la consecuencia en la pantalla, con…"]:::done
  T082["✓ T-082 · Validar la matriz y abrir versiones nuevas"]:::done
  T083["✓ T-083 · Incorporar circulares y respuestas a consul…"]:::done
  T084["✓ T-084 · Correr la medición del caso-00"]:::done
  T085["✓ T-085 · Ofrecer solo los niveles que mejoran"]:::done
  T086["✓ T-086 · Imprimir y exportar la matriz a PDF con la…"]:::done
  T087["✓ T-087 · Comparar en la misma zona horaria la fecha…"]:::done
  T088["✓ T-088 · Cambiar el rol de la Comisión de un usuario…"]:::done
  T089["✓ T-089 · Contar bien las páginas en la extrapolación…"]:::done
  T090["✓ T-090 · Investigar y corregir los reinicios de los…"]:::done
  T091["✓ T-091 · Comparar niveles medidos en corridas separa…"]:::done
  T092["✓ T-092 · Aceptar las divisiones de la completitud au…"]:::done
  T093["✓ T-093 · Ajustar las instrucciones con el caso-00 (e…"]:::done
  T094["✓ T-094 · Medir la aceptación con los casos 01 y 02"]:::done
  T095["✓ T-095 · Contar como 'a revisión obligatoria' los re…"]:::done
  T096["✓ T-096 · Corregir la cobertura de tramos de medir_ma…"]:::done
  T097["✓ T-097 · Corregir la cita literal de las filas técni…"]:::done
  T098["✓ T-098 · Corregir la pasada de circulares (fuentes,…"]:::done
  T099["✓ T-099 · Crear la tabla de filas descartadas, el est…"]:::done
  T100["✓ T-100 · Quitar el nivel 'media' y dejar un solo pro…"]:::done
  T101["✓ T-101 · Unificar las filas que repiten la misma con…"]:::done
  T102["✓ T-102 · Filtrar con dos preguntas y repartir cada f…"]:::done
  T103["✓ T-103 · Medir los sobrantes sobre las filas firmes,…"]:::done
  T104["✓ T-104 · Listar y devolver las filas descartadas, y…"]:::done
  T105["✓ T-105 · Mostrar las descartadas, las citas repetida…"]:::done
  T106["○ T-106 · Medir el filtro, las sugerencias y el respa…"]:::todo
  T107["✓ T-107 · Decidir con el responsable el tope, la list…"]:::done
  T108["✓ T-108 · Medir la aceptación del proceso con filtro…"]:::done
  T109["✓ T-109 · Buscar el respaldo normativo de cada sugere…"]:::done
  T110["✓ T-110 · Decidir las sugerencias: pasar a requisito…"]:::done
  T111["✓ T-111 · Medir las sugerencias y el respaldo normati…"]:::done
  T112["✓ T-112 · Mostrar la sección de sugerencias con su re…"]:::done
  T113["✓ T-113 · Pasada de circulares, entrega 1: unidades d…"]:::done
  T114["✓ T-114 · Crear el campo de original en un anexo, el…"]:::done
  T115["✓ T-115 · Pasada de circulares, entrega 2: el modelo…"]:::done
  T116["✓ T-116 · Mostrar y imprimir el original en el anexo,…"]:::done
  T117["✓ T-117 · Medir REQ-031 por fila en medir_matriz: doc…"]:::done
  T118["✓ T-118 · Cargar los casos 05 y 06 y preparar sus lis…"]:::done
  T119["✓ T-119 · Actualizar la lista esperada del caso-01 co…"]:::done
  T120["✓ T-120 · Medir y ajustar la pasada de circulares con…"]:::done
  T121["✓ T-121 · Corregir el consumo de memoria de la medici…"]:::done
  T122["○ T-122 · Mostrar los cambios vigentes de la norma al…"]:::todo
  T123["✓ T-123 · Corregir la medición: citas de otra lectura…"]:::done
  T124["✓ T-124 · Pasada de circulares: original en el anexo…"]:::done
  T125["✓ T-125 · Corregir el criterio del filtro que descart…"]:::done
  T126["✓ T-126 · Mostrar la cadena completa de circulares qu…"]:::done
  T127["✓ T-127 · Impedir que una aclaración termine como sup…"]:::done
  T128["✓ T-128 · Aplicar una aclaración de cláusula a todas…"]:::done
  T129["✓ T-129 · Reconocer supresiones dichas con sustantivo…"]:::done
  T137["✓ T-137 · Pasada de circulares: revisión obligatoria…"]:::done
  T147["✓ T-147 · Circulares: aviso en la fila que cambia (#1…"]:::done
  T178["✓ T-178 · Pliegos nuevos: cláusulas de primer nivel s…"]:::done
  T067 --> T068
  T068 --> T069
  T067 --> T070
  T067 --> T071
  T069 --> T072
  T070 --> T072
  T071 --> T072
  T072 --> T073
  T073 --> T074
  T074 --> T075
  T076 --> T075
  T073 --> T077
  T073 --> T078
  T074 --> T079
  T078 --> T080
  T079 --> T081
  T080 --> T081
  T081 --> T082
  T080 --> T083
  T075 --> T084
  T076 --> T084
  T077 --> T084
  T080 --> T084
  T084 --> T085
  T082 --> T086
  T084 --> T089
  T084 --> T090
  T084 --> T091
  T084 --> T092
  T092 --> T093
  T085 --> T094
  T093 --> T094
  T095 --> T094
  T093 --> T095
  T095 --> T096
  T096 --> T097
  T094 --> T098
  T096 --> T099
  T099 --> T100
  T097 --> T100
  T098 --> T100
  T100 --> T101
  T101 --> T102
  T099 --> T103
  T100 --> T103
  T099 --> T104
  T100 --> T105
  T104 --> T105
  T102 --> T106
  T103 --> T106
  T109 --> T106
  T111 --> T106
  T106 --> T107
  T106 --> T107
  T094 --> T108
  T105 --> T108
  T112 --> T108
  T107 --> T108
  T116 --> T108
  T120 --> T108
  T099 --> T109
  T102 --> T109
  T099 --> T110
  T104 --> T110
  T099 --> T111
  T103 --> T111
  T105 --> T112
  T110 --> T112
  T098 --> T113
  T099 --> T114
  T100 --> T114
  T113 --> T115
  T114 --> T115
  T113 --> T116
  T114 --> T116
  T105 --> T116
  T112 --> T116
  T103 --> T117
  T111 --> T117
  T117 --> T118
  T117 --> T119
  T113 --> T120
  T115 --> T120
  T117 --> T120
  T118 --> T120
  T119 --> T120
  T117 --> T121
  T109 --> T122
  T117 --> T123
  T115 --> T124
  T102 --> T125
  T116 --> T126
  T124 --> T126
  T115 --> T127
  T124 --> T127
  T115 --> T128
  T124 --> T128
  T127 --> T128
  T127 --> T129
  T128 --> T129
  T108 --> T137
  T129 --> T137
  T137 --> T147
  classDef done fill:#1a7f37,stroke:#116329,color:#ffffff
  classDef review fill:#0969da,stroke:#0550ae,color:#ffffff
  classDef active fill:#bf8700,stroke:#7d4e00,color:#ffffff
  classDef blocked fill:#cf222e,stroke:#a40e26,color:#ffffff
  classDef todo fill:#eaeef2,stroke:#8c959f,color:#24292f
```

### Requisitos

| Requisito | Descripción | Tareas | Estado |
|---|---|---|---|
| REQ-022 | El sistema debe registrar un procedimiento con su número, tipo, objeto y fecha de autorización, y mostrar el régimen de la AFIP que le corresponde según esa fecha | T-067, T-069, T-075 | ✓ cubierto |
| REQ-023 | El sistema debe permitir cargar el pliego final de un procedimiento como uno o más documentos, conservando cada original sin cambios | T-067, T-072, T-075 | ✓ cubierto |
| REQ-024 | El sistema debe proponer, a partir del pliego cargado, la lista de requisitos que debe cumplir una oferta, cada uno clasificado como formal, económico o técnico | T-067, T-070, T-071, T-073, T-074, T-075, T-076, T-077, T-078, T-084, T-090, T-092, T-093, T-094, T-095, T-102, T-103, T-106, T-108, T-111, T-121, T-123, T-125, T-147, T-178 | ▶ en proceso |
| REQ-025 | Cada requisito propuesto debe citar el texto literal del pliego que lo exige, con el documento y la ubicación (página y cláusula, si la hay) | T-067, T-070, T-073, T-074, T-075, T-076, T-077, T-084, T-094, T-097, T-101, T-108 | ✓ cubierto |
| REQ-026 | La Comisión debe poder confirmar, corregir, quitar o agregar requisitos; cada cambio queda registrado con quién lo hizo y cuándo | T-067, T-068, T-079, T-082, T-088, T-104, T-110 | ✓ cubierto |
| REQ-027 | Una matriz validada queda fija: cambiarla después genera una versión nueva, sin perder la anterior | T-067, T-068, T-082 | ✓ cubierto |
| REQ-028 | Cuando el sistema no puede ubicar con certeza un tramo del pliego (texto ilegible, tabla mal leída), debe señalarlo para revisión en lugar de omitirlo | T-067, T-070, T-072, T-073, T-074, T-075, T-077, T-079, T-082, T-098, T-113, T-178 | ✓ cubierto |
| REQ-029 | Para cada requisito, el sistema debe proponer las consecuencias posibles de no cumplirlo (por ejemplo, desestimación de la oferta o intimación a subsanar), cada una con su fundamento en el pliego o en la norma aplicable; un integrante de la Comisión confirma una. Si el sistema no encuentra fundamento, la consecuencia queda "no determinada" | T-067, T-068, T-080, T-081, T-084, T-122 | ▶ en proceso |
| REQ-030 | La matriz se propone siempre con un único proceso de revisión, el más completo disponible, y queda registrado con la matriz qué proceso y qué versión de instrucciones se usaron | T-067, T-071, T-073, T-074, T-077, T-078, T-084, T-085, T-089, T-090, T-091, T-094, T-096, T-097, T-099, T-100, T-103, T-108, T-121 | ✓ cubierto |
| REQ-031 | El pliego final incluye las circulares modificatorias y aclaratorias y las preguntas de los oferentes con sus respuestas, si las hay, cada una con su fecha. Cuando una de ellas cambia o precisa un requisito, la matriz aplica el cambio, muestra los dos textos y cita el documento que lo produjo | T-067, T-072, T-074, T-083, T-094, T-098, T-108, T-113, T-114, T-115, T-116, T-117, T-118, T-119, T-120, T-123, T-124, T-126, T-127, T-128, T-129, T-137, T-147 | ✓ cubierto |
| REQ-033 | Antes de mostrar la matriz propuesta, el sistema debe descartar las filas que no son requisitos de la oferta y unificar las que repiten la misma condición. Lo descartado no desaparece: queda en una lista aparte, cada fila con su cita y el motivo, que la Comisión puede abrir y devolver a la matriz | T-099, T-101, T-102, T-103, T-104, T-105, T-106, T-107, T-108, T-125 | ▶ en proceso |
| REQ-034 | La Comisión debe poder confirmar o quitar de una vez un grupo de requisitos propuestos de un mismo tramo o cláusula; cada fila del grupo queda registrada como si se hubiera revisado por separado, con quién y cuándo | T-104, T-105, T-110, T-112 | ✓ cubierto |
| REQ-035 | La matriz propuesta debe separar los requisitos que el sistema da por firmes de las **sugerencias de condición**: condiciones plausibles sobre las que el sistema duda. Las sugerencias van en una sección aparte, cada una con su cita y el motivo de la duda; la Comisión decide cada una (o por grupo, REQ-034) si pasa a requisito o se quita, y la matriz no se puede validar mientras quede una sugerencia sin decidir | T-099, T-102, T-103, T-106, T-107, T-108, T-110, T-111, T-112, T-178 | ▶ en proceso |
| REQ-036 | Para cada sugerencia de condición y cada fila dudosa, el sistema debe buscar en la normativa aplicable (según REQ-022) si el régimen exige esa condición a las ofertas; si la encuentra, la muestra con la cita de la norma como respaldo y puede proponerla como requisito. La normativa solo sirve para confirmar: que una condición no figure en la norma nunca es motivo para descartarla, porque el pliego puede agregar exigencias propias | T-099, T-106, T-108, T-109, T-111, T-112, T-178 | ▶ en proceso |
| REQ-032 | Una matriz que todavía no está validada se puede ver en pantalla, imprimir y exportar a PDF, siempre con la leyenda "BORRADOR INCOMPLETO" bien visible en cada página. Una matriz validada sale sin esa leyenda, con su versión y la fecha y el evaluador que la validó | T-067, T-074, T-082, T-086, T-105, T-112, T-116 | ✓ cubierto |

<a id="004"></a>

## 004 · Evaluación asistida de ofertas

**Etapa actual:** 5 de 7 · Verificación (1 dudas abiertas) · [carpeta](../specs/004-evaluacion-asistida)

```mermaid
flowchart LR
  E0["✓ 1. Spec"]:::done --> E1["✓ 2. Plan"]:::done --> E2["✓ 3. Tareas"]:::done --> E3["✓ 4. Desarrollo"]:::done --> E4["▶ 5. Verificación"]:::active --> E5["○ 6. Auditoría"]:::todo --> E6["○ 7. Despliegue"]:::todo
  classDef done fill:#1a7f37,stroke:#116329,color:#ffffff
  classDef review fill:#0969da,stroke:#0550ae,color:#ffffff
  classDef active fill:#bf8700,stroke:#7d4e00,color:#ffffff
  classDef blocked fill:#cf222e,stroke:#a40e26,color:#ffffff
  classDef todo fill:#eaeef2,stroke:#8c959f,color:#24292f
```

### Qué falta

- **Próximo paso:** Verificar: el testeador evaluador cierra las tareas y deja su registro en `verificacion/` (falta el de T-163, T-174).

### Qué se hizo

- Etapas completas: Spec, Plan, Tareas, Desarrollo.
- ✓ T-148 · Esquema, configuración compartida y tamaños: módulo `assessment` con todas sus tablas y triggers, tipo de pedido y de hecho, contexto del motor de lotes, `medir_tamanos` y `entorno.md` (`40cf4494` 2026-10-06, `dfbe9c47` 2026-10-06, `fc671812` 2026-10-06, `6eee1fc5` 2026-10-06)
- ✓ T-149 · Preparar los casos para medir (Coordinador): caso chico calcado de ofertas reales y lista esperada del dictamen del caso-00, con la lista de fichas completada (`f6061372` 2026-10-06)
- ✓ T-150 · Corte vertical: evaluar una oferta de punta a punta (lectura completa por grupos, cita ubicada, contraste, cuatro resultados, preguntas formuladas) con pantalla mínima del par (`557dd54f` 2026-10-06, `d4849ea0` 2026-10-06, `ccb9567d` 2026-10-06, `2a01ea94` 2026-10-06)
- ✓ T-151 · Medir el caso chico: lista esperada, comparación y comando `medir_evaluacion` (`90013ce8` 2026-10-06, `cb8bc30c` 2026-10-06, `34dc67dd` 2026-10-06, `2991f182` 2026-10-06)
- ✓ T-152 · Matriz de evaluación de todas las ofertas: descarte propuesto, orden económico con el Portal, estado por oferta y aviso de versión (`4d4d0866` 2026-10-06, `840c6c11` 2026-10-06)
- ✓ T-153 · Revisión: confirmar, corregir y rechazar cada propuesta, con historial y fundamentos a la vista (`f6e762e1` 2026-10-06)
- ✓ T-154 · Preguntas a la Comisión, respuestas como fundamento y subsanación con su recorrido (`9c7b6b3c` 2026-10-06, `4680f972` 2026-10-06, `caea5965` 2026-10-06)
- ✓ T-155 · Medir el caso-00 contra el dictamen (medición base)
- ✓ T-156 · Corregir los hallazgos de T-155 y medir de nuevo (ronda 1) (`eafd5013` 2026-10-06, `56a46fbf` 2026-10-06, `aaf996df` 2026-10-06, `5d684a2d` 2026-10-06)
- ✓ T-157 · Solo si T-156 no llegó al umbral: corregir y medir de nuevo (ronda 2, la última) (`970baf6d` 2026-10-06, `a3af7ad1` 2026-10-06)
- ✓ T-158 · Contraste por cláusula de un cumple técnico: cero contradicciones con el dictamen (tercera ronda por la contradicción M-051, decisión del responsable) (`c6aded53` 2026-10-06)
- ✓ T-164 · Corregir los hallazgos de T-158: el no cumple técnico exige una cita de la oferta que contradiga la cláusula (F-1) y el contraste por cláusula acota cláusulas y tokens (F-2); se mide con T-161 (`0ba1662b` 2026-10-06)
- ✓ T-159 · Descarga y verificación de archivos y servicio: proyector del 12B, 26B-A4B con su proyector, variables propias del lote, `--mmproj`, archivo `docker-compose.modelo-grande.yml`, prueba de humo con imagen y memoria medida (`42896222` 2026-10-06)
- ✓ T-160 · Lectura con visión de las páginas dudosas: criterio, imagen, transcripción, lectura nueva con origen `vision`, registro y pantalla rotulada, con tests (`5ab25970` 2026-10-06, `95ad3d31` 2026-10-06)
- ✓ T-161 · Medir el caso-00 con el 12B y visión (referencia, y medición de la visión y de T-164) (`9816e02b` 2026-10-06)
- ✓ T-162 · Medir el caso-00 con el 26B-A4B y visión, comparar con T-161 y decidir según el umbral (ronda 1)
- ✓ T-163 · Solo si T-162 quedó entre 2 y 3 pares de adoptarlo: un cambio igual para los dos modelos y las dos corridas de nuevo (ronda 2, la última)
- ✓ T-165 · Esquema y resultados nuevos (enmienda de decisiones literales): motivos nuevos de "no determinado", opinión y hechos en el resultado, cita del Portal, tabla del ok del informe técnico, versión de reglas y marcador de pruebas (`7d3f2602` 2026-10-06)
- ✓ T-166 · Externos e ilegible como regla: "falta la hoja de compliance" (catálogo y marca del modelo) y "no se pudo leer" con documento y página del informe de lectura (`9d35656d` 2026-10-06, `654c21a3` 2026-10-06)
- ✓ T-167 · Filas técnicas por renglón: documento técnico y renglones con oferta como hechos, resultado "pendiente del informe técnico" y la opinión como información (`a2967fb7` 2026-10-06, `4da445b4` 2026-10-06)
- ✓ T-168 · Ok de la Comisión del informe técnico y presentación en la matriz de los resultados nuevos (`4d610a83` 2026-10-06, `880e5b4d` 2026-10-06, `ca115e70` 2026-10-06)
- ✓ T-169 · El Portal como fuente: dato o documento en el Portal, falta de coincidencia y cita del Portal (`ba7dd3ea` 2026-10-07, `dea0bdc8` 2026-10-06)
- ✓ T-170 · Medición con la regla nueva: conteo por tipo de par, `--verificar-decisiones` y actualización de la lista esperada del caso-00 (Coordinador, fuera del repositorio) (`5e64fa01` 2026-10-06, `7cda665a` 2026-10-06, `bc98c7e5` 2026-10-06)
- ✓ T-171 · Medir el caso-00 con las decisiones aplicadas (medición final, una sola)
- ✓ T-172 · Corregir los hallazgos de T-171: documento técnico afirmado por una línea de precio (H-3), ilegible del pagaré en todos los pares de la garantía (H-4), M-008 y M-016 externos (H-5), hechos técnicos de una oferta sin ficha (H-6) (`f43776d0` 2026-10-07, `df7904d3` 2026-10-07)
- ✓ T-173 · Medir el caso-00 con los datos del Portal cargados (ronda 2, la última, ADR-0025)
- ✓ T-174 · Emparejar las ofertas del Portal con las cargadas a mano (CUIT o nombre normalizado, como propuesta del evaluador), necesario para cargar el Portal del caso-00 (`b3ec5dd6` 2026-10-07, `2732a6dd` 2026-10-07)
- ✓ T-175 · Completar REQ-062 y corregir el medidor tras T-173: cita del Portal de la cotización y de la garantía cuando la oferta no la trae; la medición cuenta la fila técnica pendiente con hechos correctos aunque falte el documento; externos de habilidad y de la póliza electrónica reconocidos por el título del tramo y la norma de la Superintendencia (ronda extra por requisito incompleto, ADR-0025) (`cb829a08` 2026-10-07, `3f9bc348` 2026-10-07)
- ✓ T-177 · Lectura con visión: enderezar la página, texto plano con marcador de fin, penalizar la repetición y franjas a mayor resolución (el pagaré del caso-00 es legible: lo verificó el responsable) (`50e35335` 2026-10-07)
- ✓ T-176 · Medir el caso-00 después de T-175 y T-177 (medición final)

### Mapa de tareas

```mermaid
flowchart TD
  T148["✓ T-148 · Esquema, configuración compartida y tamaños…"]:::done
  T149["✓ T-149 · Preparar los casos para medir (Coordinador)…"]:::done
  T150["✓ T-150 · Corte vertical: evaluar una oferta de punta…"]:::done
  T151["✓ T-151 · Medir el caso chico: lista esperada, compar…"]:::done
  T152["✓ T-152 · Matriz de evaluación de todas las ofertas:…"]:::done
  T153["✓ T-153 · Revisión: confirmar, corregir y rechazar ca…"]:::done
  T154["✓ T-154 · Preguntas a la Comisión, respuestas como fu…"]:::done
  T155["✓ T-155 · Medir el caso-00 contra el dictamen (medici…"]:::done
  T156["✓ T-156 · Corregir los hallazgos de T-155 y medir de…"]:::done
  T157["✓ T-157 · Solo si T-156 no llegó al umbral: corregir…"]:::done
  T158["✓ T-158 · Contraste por cláusula de un cumple técnico…"]:::done
  T164["✓ T-164 · Corregir los hallazgos de T-158: el no cump…"]:::done
  T159["✓ T-159 · Descarga y verificación de archivos y servi…"]:::done
  T160["✓ T-160 · Lectura con visión de las páginas dudosas:…"]:::done
  T161["✓ T-161 · Medir el caso-00 con el 12B y visión (refer…"]:::done
  T162["✓ T-162 · Medir el caso-00 con el 26B-A4B y visión, c…"]:::done
  T163["✓ T-163 · Solo si T-162 quedó entre 2 y 3 pares de ad…"]:::done
  T165["✓ T-165 · Esquema y resultados nuevos (enmienda de de…"]:::done
  T166["✓ T-166 · Externos e ilegible como regla: 'falta la h…"]:::done
  T167["✓ T-167 · Filas técnicas por renglón: documento técni…"]:::done
  T168["✓ T-168 · Ok de la Comisión del informe técnico y pre…"]:::done
  T169["✓ T-169 · El Portal como fuente: dato o documento en…"]:::done
  T170["✓ T-170 · Medición con la regla nueva: conteo por tip…"]:::done
  T171["✓ T-171 · Medir el caso-00 con las decisiones aplicad…"]:::done
  T172["✓ T-172 · Corregir los hallazgos de T-171: documento…"]:::done
  T173["✓ T-173 · Medir el caso-00 con los datos del Portal c…"]:::done
  T174["✓ T-174 · Emparejar las ofertas del Portal con las ca…"]:::done
  T175["✓ T-175 · Completar REQ-062 y corregir el medidor tra…"]:::done
  T177["✓ T-177 · Lectura con visión: enderezar la página, te…"]:::done
  T176["✓ T-176 · Medir el caso-00 después de T-175 y T-177 (…"]:::done
  T148 --> T150
  T149 --> T151
  T150 --> T151
  T150 --> T152
  T150 --> T153
  T153 --> T154
  T149 --> T155
  T151 --> T155
  T152 --> T155
  T154 --> T156
  T155 --> T156
  T156 --> T157
  T157 --> T158
  T158 --> T164
  T159 --> T160
  T160 --> T161
  T164 --> T161
  T161 --> T162
  T162 --> T163
  T165 --> T166
  T166 --> T167
  T165 --> T168
  T167 --> T169
  T165 --> T170
  T166 --> T171
  T167 --> T171
  T168 --> T171
  T169 --> T171
  T170 --> T171
  T171 --> T172
  T172 --> T173
  T174 --> T173
  T173 --> T175
  T175 --> T177
  T175 --> T176
  T177 --> T176
  classDef done fill:#1a7f37,stroke:#116329,color:#ffffff
  classDef review fill:#0969da,stroke:#0550ae,color:#ffffff
  classDef active fill:#bf8700,stroke:#7d4e00,color:#ffffff
  classDef blocked fill:#cf222e,stroke:#a40e26,color:#ffffff
  classDef todo fill:#eaeef2,stroke:#8c959f,color:#24292f
```

### Requisitos

| Requisito | Descripción | Tareas | Estado |
|---|---|---|---|
| REQ-052 | Para cada oferta y cada requisito de la matriz validada, el sistema debe proponer un resultado: cumple, no cumple, no se encontró el documento, o no determinado (con duda o sin corroborar, citando lo que tiene). | T-148, T-149, T-150, T-151, T-155, T-156, T-157, T-158, T-164, T-159, T-160, T-161, T-162, T-163, T-170, T-171, T-173, T-175, T-176 | ✓ cubierto |
| REQ-053 | Cada propuesta debe traer su fundamento citado: el texto del requisito (pliego o circular), el texto de la oferta que lo sostiene (documento y página, texto literal) y, si lo usa, la norma con su artículo o la respuesta registrada de la Comisión. Sin fundamento citado, el resultado es "no determinado". | T-148, T-149, T-150, T-151, T-153, T-155, T-156, T-157, T-158, T-164, T-160, T-161, T-162, T-163, T-170, T-171 | ✓ cubierto |
| REQ-054 | Para proponer, el sistema debe leer completos los documentos de la oferta que pueden responder el requisito, no solo los pasajes que encuentra una búsqueda. | T-148, T-149, T-150, T-151, T-155, T-156, T-157, T-160, T-161, T-162, T-163, T-171, T-177 | ✓ cubierto |
| REQ-055 | Cuando no puede resolver un requisito con el pliego, la oferta, la normativa o lo ya respondido, el sistema debe formular una pregunta concreta a la Comisión. Una pregunta sin respuesta deja el requisito en "no determinado" y se informa. | T-150, T-151, T-154 | ✓ cubierto |
| REQ-056 | El evaluador debe poder confirmar, corregir o rechazar cada propuesta, y responder las preguntas. Cada decisión y cada respuesta quedan registradas con quién y cuándo (P6). Una respuesta puede servir de fundamento en otros requisitos (ADR-0009). | T-148, T-153, T-154 | ✓ cubierto |
| REQ-057 | La evaluación de una oferta se arma contra una versión de la matriz validada y lo indica; si la matriz cambia, se avisa. | T-148, T-152 | ✓ cubierto |
| REQ-058 | El sistema debe mostrar, por oferta, el estado de la evaluación: requisitos por estado y preguntas abiertas. | T-152 | ✓ cubierto |
| REQ-059 | La evaluación se pide para todas las ofertas del procedimiento a la vez y se presenta como una **matriz de evaluación** (ofertas por requisitos). Las ofertas que no cumplen requisitos formales o técnicos quedan señaladas como descartadas, con el requisito y su fundamento, y las demás se **ordenan por lo económico** (precio total y por renglón, con la cotización del Portal cuando la hay). El descarte y el orden son propuestas: decide la Comisión. | T-149, T-150, T-152, T-155, T-156, T-157, T-161, T-162, T-163, T-171 | ✓ cubierto |
| REQ-060 | Cuando el pliego exige un documento que no está en la oferta, el resultado es "no se encontró el documento", con la cita del pliego; no es "no cumple". La Comisión decide: puede pedir que se subsane y, si el oferente lo presenta, el documento se agrega a la oferta y ese requisito se vuelve a evaluar, con registro de todo el recorrido. | T-149, T-150, T-151, T-154 | ✓ cubierto |

<a id="007"></a>

## 007 · Acceso por red

**Etapa actual:** 4 de 7 · Desarrollo · [carpeta](../specs/007-acceso-por-red)

```mermaid
flowchart LR
  E0["✓ 1. Spec"]:::done --> E1["✓ 2. Plan"]:::done --> E2["✓ 3. Tareas"]:::done --> E3["▶ 4. Desarrollo"]:::active --> E4["○ 5. Verificación"]:::todo --> E5["○ 6. Auditoría"]:::todo --> E6["○ 7. Despliegue"]:::todo
  classDef done fill:#1a7f37,stroke:#116329,color:#ffffff
  classDef review fill:#0969da,stroke:#0550ae,color:#ffffff
  classDef active fill:#bf8700,stroke:#7d4e00,color:#ffffff
  classDef blocked fill:#cf222e,stroke:#a40e26,color:#ffffff
  classDef todo fill:#eaeef2,stroke:#8c959f,color:#24292f
```

### Qué falta

- **Próximo paso:** Desarrollar: 4 tareas sin terminar.
- ◐ T-269 · Corte vertical: Caddy en Windows con certificado, lista y firewall, los pasos del responsable en `entorno.md`, y Django detrás del intermediario. Se verifica con el ingreso cifrado desde una computadora de la lista, con un usuario de prueba y el caso chico (en verificación)
- ○ T-270 · Bloqueo de 5 intentos y 15 minutos con mensaje genérico también en comandos, registro con la computadora de origen y la salida, `desbloquear_usuario` y `ver_accesos` en el equipo; el esquema de la feature (pendiente)
- ○ T-271 · Cambio de clave (mínimo 8, comunes, distinta de la actual), clave inicial obligatoria y `clave_inicial`; cierre de sesión a los 30 minutos y a las 8 horas, sin contar el sondeo ni las tres recargas automáticas (pendiente)
- ○ T-272 · Prueba en la red con el caso chico, con el responsable: 5 de 5 secciones desde una computadora de la lista y los umbrales del plan, con la GPU de 8000 (pendiente)

### Qué se hizo

- Etapas completas: Spec, Plan, Tareas.

### Mapa de tareas

```mermaid
flowchart TD
  T269["◐ T-269 · Corte vertical: Caddy en Windows con certif…"]:::review
  T270["○ T-270 · Bloqueo de 5 intentos y 15 minutos con mens…"]:::todo
  T271["○ T-271 · Cambio de clave (mínimo 8, comunes, distint…"]:::todo
  T272["○ T-272 · Prueba en la red con el caso chico, con el…"]:::todo
  T269 --> T270
  T270 --> T271
  T271 --> T272
  classDef done fill:#1a7f37,stroke:#116329,color:#ffffff
  classDef review fill:#0969da,stroke:#0550ae,color:#ffffff
  classDef active fill:#bf8700,stroke:#7d4e00,color:#ffffff
  classDef blocked fill:#cf222e,stroke:#a40e26,color:#ffffff
  classDef todo fill:#eaeef2,stroke:#8c959f,color:#24292f
```

### Requisitos

| Requisito | Descripción | Tareas | Estado |
|---|---|---|---|
| REQ-109 | La aplicación se puede usar desde las computadoras de una lista de autorizadas que mantiene el responsable del sistema, con una dirección fija, las mismas pantallas y los mismos roles que en el equipo del sistema. Desde las demás computadoras de la red no se llega a la aplicación. Agregar o quitar una computadora no requiere cambiar el código | T-269, T-272 | ▶ en proceso |
| REQ-110 | Toda comunicación entre la computadora del usuario y EVALUON va cifrada. Un pedido sin cifrar no muestra contenido: se redirige a la dirección cifrada. El navegador de las computadoras autorizadas no muestra advertencias de seguridad al entrar | T-269, T-272 | ▶ en proceso |
| REQ-111 | Tras 5 intentos fallidos seguidos para un mismo usuario, ese usuario queda bloqueado durante 15 minutos, aunque después se escriba la clave correcta. El mensaje de rechazo es el mismo para usuario inexistente, clave equivocada y usuario bloqueado. Las mismas reglas valen para los comandos que piden usuario y clave | T-270, T-272 | ○ pendiente |
| REQ-112 | El responsable del sistema puede desbloquear un usuario antes de que venza el plazo, desde el equipo del sistema; el desbloqueo queda registrado con quién lo hizo y cuándo | T-270, T-272 | ○ pendiente |
| REQ-113 | Cada ingreso, salida, intento fallido, bloqueo y desbloqueo queda registrado con el usuario (o el nombre tal como se escribió), la computadora de origen, la fecha y la hora, y el responsable del sistema lo puede consultar | T-270, T-272 | ○ pendiente |
| REQ-114 | Cada usuario puede cambiar su clave; para hacerlo escribe la actual. El sistema exige una clave nueva de al menos 8 caracteres y rechaza las muy comunes. Un usuario dado de alta con clave inicial debe cambiarla en su primer ingreso | T-271, T-272 | ○ pendiente |
| REQ-115 | Una sesión sin uso durante 30 minutos se cierra; también se cierra a las 8 horas de iniciada y al cerrar el navegador. Lo que el usuario ya guardó no se pierde | T-271, T-272 | ○ pendiente |
| REQ-116 | Desde otra computadora solo se llega a la aplicación: la base de datos, los motores de IA y los demás servicios internos no aceptan conexiones de fuera del equipo del sistema | T-269, T-272 | ▶ en proceso |
| REQ-117 | Los documentos del proceso en curso (reservados hasta el dictamen) y todo lo que el sistema produce sobre ellos (lecturas, matrices, evaluaciones, preguntas, consultas y registros) se procesan solo en el equipo del sistema, con IA local. Al terminar la estabilización quedan en una instancia separada de la que usa la construcción; mientras dura, el piloto usa la instancia de siempre (decisión del 2026-10-14, versión mínima). No se copian al repositorio, a las pruebas, a las mediciones ni a los respaldos de construcción, y los agentes de IA que construyen EVALUON no acceden a esa instancia ni a sus respaldos. Lo que el responsable decida compartir del piloto con la construcción son cifras agregadas, sin textos. Excepción mientras se estabiliza el piloto (ADR-0060): los agentes pueden leer la instancia del piloto, pero el material nunca va al repositorio ni a las pruebas | T-272 | ○ pendiente |

<a id="008"></a>

## 008 · Ofertas y ficha por oferta

**Etapa actual:** 5 de 7 · Verificación (1 dudas abiertas) · [carpeta](../specs/008-ofertas-ficha)

```mermaid
flowchart LR
  E0["✓ 1. Spec"]:::done --> E1["✓ 2. Plan"]:::done --> E2["✓ 3. Tareas"]:::done --> E3["✓ 4. Desarrollo"]:::done --> E4["▶ 5. Verificación"]:::active --> E5["○ 6. Auditoría"]:::todo --> E6["○ 7. Despliegue"]:::todo
  classDef done fill:#1a7f37,stroke:#116329,color:#ffffff
  classDef review fill:#0969da,stroke:#0550ae,color:#ffffff
  classDef active fill:#bf8700,stroke:#7d4e00,color:#ffffff
  classDef blocked fill:#cf222e,stroke:#a40e26,color:#ffffff
  classDef todo fill:#eaeef2,stroke:#8c959f,color:#24292f
```

### Qué falta

- **Próximo paso:** Verificar: el testeador evaluador cierra las tareas y deja su registro en `verificacion/` (falta el de T-133).

### Qué se hizo

- Etapas completas: Spec, Plan, Tareas, Desarrollo.
- ✓ T-130 · Corte vertical con el caso chico: esquema, carga, lectura (texto y escaneo), ficha, pantalla mínima y medición (`7a40aff1` 2026-10-05, `00dbbc46` 2026-10-05, `6a83b157` 2026-10-05, `7e84c952` 2026-10-05, `25794ca8` 2026-10-05, `afe69e1c` 2026-10-05, `e8d72953` 2026-10-05, `384cb435` 2026-10-05)
- ✓ T-131 · Completar la carga y la lectura de ofertas: pantalla, fotos sueltas, segundo intento de lectura y lista de páginas no leídas (`069e87a3` 2026-10-05, `25e603a1` 2026-10-05, `a434c410` 2026-10-05)
- ✓ T-132 · Corregir la ficha: confirmar, corregir, quitar y agregar fragmentos, historial y aviso de versión de la matriz (`d0bac35c` 2026-10-05)
- ✓ T-133 · Preparar el caso-00 para medir: lista esperada de fichas de las tres ofertas y matriz validada (Coordinador)
- ✓ T-134 · Medir la ficha con las tres ofertas del caso-00 (medición base)
- ✓ T-135 · Corregir los hallazgos de T-134 y medir de nuevo (ronda 1) (`a32ec1ca` 2026-10-05, `627d9dea` 2026-10-05, `97423bd8` 2026-10-05, `fdedec76` 2026-10-05, `4974944e` 2026-10-05, `74c12a07` 2026-10-05)
- ✓ T-136 · Solo si T-135 no llegó al umbral: corregir y medir de nuevo (ronda 2, la última) (`eeae37f8` 2026-10-05, `d5141298` 2026-10-05, `8477cd86` 2026-10-05, `c6d8d9d0` 2026-10-05)
- ✓ T-146 · Búsqueda de la ficha con el requisito reescrito como lo diría una oferta (`f9da6a68` 2026-10-05)

### Mapa de tareas

```mermaid
flowchart TD
  T130["✓ T-130 · Corte vertical con el caso chico: esquema,…"]:::done
  T131["✓ T-131 · Completar la carga y la lectura de ofertas:…"]:::done
  T132["✓ T-132 · Corregir la ficha: confirmar, corregir, qui…"]:::done
  T133["✓ T-133 · Preparar el caso-00 para medir: lista esper…"]:::done
  T134["✓ T-134 · Medir la ficha con las tres ofertas del cas…"]:::done
  T135["✓ T-135 · Corregir los hallazgos de T-134 y medir de…"]:::done
  T136["✓ T-136 · Solo si T-135 no llegó al umbral: corregir…"]:::done
  T146["✓ T-146 · Búsqueda de la ficha con el requisito reesc…"]:::done
  T130 --> T131
  T130 --> T132
  T131 --> T134
  T133 --> T134
  T134 --> T135
  T135 --> T136
  T136 --> T146
  classDef done fill:#1a7f37,stroke:#116329,color:#ffffff
  classDef review fill:#0969da,stroke:#0550ae,color:#ffffff
  classDef active fill:#bf8700,stroke:#7d4e00,color:#ffffff
  classDef blocked fill:#cf222e,stroke:#a40e26,color:#ffffff
  classDef todo fill:#eaeef2,stroke:#8c959f,color:#24292f
```

### Requisitos

| Requisito | Descripción | Tareas | Estado |
|---|---|---|---|
| REQ-037 | El sistema debe permitir registrar las ofertas de un procedimiento, cada una con su oferente, y cargar en cada una varios documentos. | T-130, T-131 | ✓ cubierto |
| REQ-038 | El sistema debe leer los documentos con texto y los escaneados o fotografiados, e informar qué páginas no pudo leer o leyó con baja confianza. | T-130, T-131, T-134, T-135, T-136 | ✓ cubierto |
| REQ-039 | Para cada oferta y cada requisito de la matriz validada, el sistema debe proponer los fragmentos de la oferta que responden al requisito, cada uno con el documento, la página y el texto literal. | T-130, T-133, T-134, T-135, T-136, T-146 | ✓ cubierto |
| REQ-040 | Cuando no encuentra ningún fragmento para un requisito, el sistema debe decirlo expresamente en la ficha ("no se encontró en la oferta"), sin dejar el requisito vacío ni suponer. | T-130, T-133, T-134, T-135, T-136, T-146 | ✓ cubierto |
| REQ-041 | La ficha debe mostrar una síntesis breve de lo ofrecido para cada requisito, sin juicio de cumplimiento. | T-130, T-134, T-135, T-136 | ✓ cubierto |
| REQ-042 | La Comisión debe poder confirmar, corregir, quitar o agregar fragmentos de la ficha. Cada cambio queda registrado con quién y cuándo (P6). | T-132 | ✓ cubierto |
| REQ-043 | La ficha se arma solo contra una matriz validada. Si la matriz cambia de versión, la ficha indica con qué versión se armó. | T-130, T-132 | ✓ cubierto |
| REQ-044 | Para la parte técnica, la ficha indica si la oferta trae documentación técnica y, cuando el pliego tiene renglones, si el oferente cotizó o no cada renglón. No compara el contenido técnico con las especificaciones (eso es la feature 010). | T-130, T-133, T-134, T-135, T-136 | ✓ cubierto |

<a id="012"></a>

## 012 · Importación asistida desde el Portal de Compras

**Etapa actual:** 6 de 7 · Auditoría (1 dudas abiertas) · [carpeta](../specs/012-portal-compras)

```mermaid
flowchart LR
  E0["✓ 1. Spec"]:::done --> E1["✓ 2. Plan"]:::done --> E2["✓ 3. Tareas"]:::done --> E3["✓ 4. Desarrollo"]:::done --> E4["✓ 5. Verificación"]:::done --> E5["▶ 6. Auditoría"]:::active --> E6["○ 7. Despliegue"]:::todo
  classDef done fill:#1a7f37,stroke:#116329,color:#ffffff
  classDef review fill:#0969da,stroke:#0550ae,color:#ffffff
  classDef active fill:#bf8700,stroke:#7d4e00,color:#ffffff
  classDef blocked fill:#cf222e,stroke:#a40e26,color:#ffffff
  classDef todo fill:#eaeef2,stroke:#8c959f,color:#24292f
```

### Qué falta

- **Próximo paso:** Auditoría: dictamen del auditor en `docs/auditorias/`.

### Qué se hizo

- Etapas completas: Spec, Plan, Tareas, Desarrollo, Verificación.
- ✓ T-138 · Preparar el esquema, la conexión acotada y la cola del Portal: tablas de `portal`, cambios de `tenders_job` y de auditoría, servicio `portal_worker`, cliente HTTP con lista de destinos y `entorno.md` (`f245f36e` 2026-10-05, `3e2d6656` 2026-10-05)
- ✓ T-139 · Preparar los casos para probar: páginas reales del caso-00 y de un proceso con circulares (fuera del repositorio), calcos con datos inventados y lista esperada (Coordinador) (`69db5dbb` 2026-10-05)
- ✓ T-140 · Leer la página pública del proceso: datos básicos, renglones, cronograma, garantías y lista de documentos, con el texto normalizado (`c4ad1187` 2026-10-05)
- ✓ T-141 · Corte vertical: registrar el enlace, explorar, proponer, aprobar ítem por ítem y cargar el procedimiento y los renglones, con pantalla (`1f1bfb53` 2026-10-05, `afe81f43` 2026-10-05, `0af9c1c1` 2026-10-05)
- ✓ T-142 · Importar los documentos: bajar el pliego, circulares y demás con su huella y cargarlos por `load_document` (`1ba8be30` 2026-10-05)
- ✓ T-143 · Importar las ofertas: acta de apertura y cuadro comparativo, ofertas con garantía y cotización por renglón (`5f6c49b2` 2026-10-05)
- ✓ T-144 · Revisión periódica: una vez por día hábil y a demanda, con novedades y sin repetir lo decidido (`39c5dfd2` 2026-10-06)
- ✓ T-145 · Medir con el caso-00 y el proceso con circulares, corregir una ronda y dejar la medición (`18e970e2` 2026-10-06, `b20b7e54` 2026-10-06, `d0a71597` 2026-10-06, `c7c86eba` 2026-10-06, `e2739c92` 2026-10-06, `895ea600` 2026-10-06, `bdfc22ef` 2026-10-06)

### Mapa de tareas

```mermaid
flowchart TD
  T138["✓ T-138 · Preparar el esquema, la conexión acotada y…"]:::done
  T139["✓ T-139 · Preparar los casos para probar: páginas rea…"]:::done
  T140["✓ T-140 · Leer la página pública del proceso: datos b…"]:::done
  T141["✓ T-141 · Corte vertical: registrar el enlace, explor…"]:::done
  T142["✓ T-142 · Importar los documentos: bajar el pliego, c…"]:::done
  T143["✓ T-143 · Importar las ofertas: acta de apertura y cu…"]:::done
  T144["✓ T-144 · Revisión periódica: una vez por día hábil y…"]:::done
  T145["✓ T-145 · Medir con el caso-00 y el proceso con circu…"]:::done
  T138 --> T140
  T139 --> T140
  T138 --> T141
  T140 --> T141
  T141 --> T142
  T141 --> T143
  T142 --> T144
  T143 --> T144
  T144 --> T145
  classDef done fill:#1a7f37,stroke:#116329,color:#ffffff
  classDef review fill:#0969da,stroke:#0550ae,color:#ffffff
  classDef active fill:#bf8700,stroke:#7d4e00,color:#ffffff
  classDef blocked fill:#cf222e,stroke:#a40e26,color:#ffffff
  classDef todo fill:#eaeef2,stroke:#8c959f,color:#24292f
```

### Requisitos

| Requisito | Descripción | Tareas | Estado |
|---|---|---|---|
| REQ-045 | El sistema debe permitir registrar un proceso a partir del enlace público de su página en el Portal de Compras. | T-138, T-141, T-145 | ✓ cubierto |
| REQ-046 | Con ese enlace, el sistema debe explorar lo publicado y proponer, sin cargar nada todavía: los datos del procedimiento (número, expediente, objeto, tipo, encuadre legal y fecha de autorización), los renglones con su cantidad, el cronograma, las garantías, y la lista de documentos disponibles (pliego, circulares, actos administrativos, acta de apertura, dictamen). | T-139, T-140, T-141, T-142, T-145 | ✓ cubierto |
| REQ-047 | Si las ofertas ya están abiertas, la propuesta debe incluir cada oferta con su oferente, su CUIT, su total, su garantía (tipo, forma y monto) y el precio y la cantidad ofrecidos por renglón. | T-139, T-143, T-145 | ✓ cubierto |
| REQ-048 | Nada se carga sin la aprobación de un evaluador; el operador puede aprobar solo la carga de documentos. La aprobación puede ser de toda la propuesta o ítem por ítem, y cada ítem aprobado o rechazado queda registrado con quién y cuándo (P6). | T-141, T-142, T-143, T-144, T-145 | ✓ cubierto |
| REQ-049 | Cada documento y cada dato cargado desde el Portal debe conservar su origen (la página o el documento del Portal y la fecha de la consulta) y, para los documentos, el original sin cambios con su huella. | T-138, T-141, T-142, T-143, T-145 | ✓ cubierto |
| REQ-050 | El sistema debe revisar periódicamente los procesos en curso y proponer las novedades (documentos o datos nuevos o cambiados) con el mismo circuito de aprobación. Lo ya aprobado no se vuelve a proponer. | T-139, T-144, T-145 | ✓ cubierto |
| REQ-051 | La carga a mano sigue disponible para todo lo que el Portal no publique o no deje bajar, y convive con lo importado. | T-142, T-143, T-145 | ✓ cubierto |

<a id="013"></a>

## 013 · Recorrido del procedimiento (aplicación mínima)

**Etapa actual:** 4 de 7 · Desarrollo · [carpeta](../specs/013-recorrido-procedimiento)

```mermaid
flowchart LR
  E0["✓ 1. Spec"]:::done --> E1["✓ 2. Plan"]:::done --> E2["✓ 3. Tareas"]:::done --> E3["▶ 4. Desarrollo"]:::active --> E4["○ 5. Verificación"]:::todo --> E5["○ 6. Auditoría"]:::todo --> E6["○ 7. Despliegue"]:::todo
  classDef done fill:#1a7f37,stroke:#116329,color:#ffffff
  classDef review fill:#0969da,stroke:#0550ae,color:#ffffff
  classDef active fill:#bf8700,stroke:#7d4e00,color:#ffffff
  classDef blocked fill:#cf222e,stroke:#a40e26,color:#ffffff
  classDef todo fill:#eaeef2,stroke:#8c959f,color:#24292f
```

### Qué falta

- **Próximo paso:** Desarrollar: 4 tareas sin terminar.
- ○ T-188 · Aplicar la guía visual aprobada (docs/diseno/guia-visual.md, tokens.css): encabezado, recorrido, tablas y estados con íconos de color y nombre al pasar el mouse (pendiente)
- ○ T-191 · Recorrido: cuentas y accesos de hojas de compliance e informes técnicos que faltan en la etapa de evaluación (REQ-073, REQ-074) (pendiente)
- ○ T-185 · Los cinco momentos y los roles con el caso chico: 30 de 30 celdas y enlaces de las seis etapas (pendiente)
- ○ T-186 · Comprobación con el caso-00 desde cero (Coordinador y testeador): cinco momentos, avance en vivo y carga en menos de 2 s (pendiente)

### Qué se hizo

- Etapas completas: Spec, Plan, Tareas.
- ✓ T-179 · Corte vertical: módulo `journey`, página de recorrido del caso chico con la etapa Evaluación en vivo (sondeo cada 5 s), roles, entrada mínima y las otras cinco etapas como lugares reservados (`e7851e58` 2026-10-07, `682f61ee` 2026-10-07, `75a6527a` 2026-10-07)
- ✓ T-180 · Etapas Portal, Pliego y circulares, y Matriz: estado, pendientes y enlaces (`9af7a54f` 2026-10-07)
- ✓ T-181 · Etapa Ofertas: documentos, fichas, estado, pendientes y enlaces (`1573289d` 2026-10-07, `91af577a` 2026-10-07)
- ✓ T-182 · Etapa Matriz de evaluación: pares por decidir, preguntas abiertas, ok del informe técnico y enlaces (`0ec55a20` 2026-10-07, `91ed278c` 2026-10-07)
- ✓ T-183 · Entrada completa: procedimientos con etapa actual y pendientes; alta explorando primero el Portal y la carga a mano como complemento (REQ-071) (`39cc5899` 2026-10-07)
- ✓ T-184 · Avance fino de los pedidos: columna `progress` en la cola y aviso desde la evaluación y la ficha (aprobada por el responsable, ADR-0045) (`63251e5d` 2026-10-07)
- ✓ T-187 · Ventana del proceso: panel en vivo con los pasos del pedido en curso, en lenguaje llano (REQ-070) (`09bc7b96` 2026-10-07, `184d8ceb` 2026-10-07, `94889a98` 2026-10-07)
- ✓ T-189 · Hoja de compliance por oferta: subirla una vez, rige para todos los requisitos externos de la oferta (reevaluación automática citándola), acceso en la matriz de evaluación (REQ-073) (`c58dee6e` 2026-10-07)
- ✓ T-190 · Informe técnico del área: subirlo (por procedimiento u oferta), el sistema propone apto/no apto por oferta y renglón con cita del informe y la Comisión da el ok (REQ-074) (`7df719e1` 2026-10-07, `02c1b95d` 2026-10-07)

### Mapa de tareas

```mermaid
flowchart TD
  T179["✓ T-179 · Corte vertical: módulo journey, página de r…"]:::done
  T180["✓ T-180 · Etapas Portal, Pliego y circulares, y Matri…"]:::done
  T181["✓ T-181 · Etapa Ofertas: documentos, fichas, estado,…"]:::done
  T182["✓ T-182 · Etapa Matriz de evaluación: pares por decid…"]:::done
  T183["✓ T-183 · Entrada completa: procedimientos con etapa…"]:::done
  T184["✓ T-184 · Avance fino de los pedidos: columna progres…"]:::done
  T187["✓ T-187 · Ventana del proceso: panel en vivo con los…"]:::done
  T188["○ T-188 · Aplicar la guía visual aprobada (docs/disen…"]:::todo
  T189["✓ T-189 · Hoja de compliance por oferta: subirla una…"]:::done
  T190["✓ T-190 · Informe técnico del área: subirlo (por proc…"]:::done
  T191["○ T-191 · Recorrido: cuentas y accesos de hojas de co…"]:::todo
  T185["○ T-185 · Los cinco momentos y los roles con el caso…"]:::todo
  T186["○ T-186 · Comprobación con el caso-00 desde cero (Coo…"]:::todo
  T179 --> T180
  T179 --> T181
  T179 --> T182
  T179 --> T183
  T179 --> T184
  T184 --> T187
  T179 --> T188
  T179 --> T189
  T189 --> T190
  T182 --> T191
  T189 --> T191
  T190 --> T191
  T180 --> T185
  T181 --> T185
  T182 --> T185
  T183 --> T186
  T184 --> T186
  T185 --> T186
  classDef done fill:#1a7f37,stroke:#116329,color:#ffffff
  classDef review fill:#0969da,stroke:#0550ae,color:#ffffff
  classDef active fill:#bf8700,stroke:#7d4e00,color:#ffffff
  classDef blocked fill:#cf222e,stroke:#a40e26,color:#ffffff
  classDef todo fill:#eaeef2,stroke:#8c959f,color:#24292f
```

### Requisitos

| Requisito | Descripción | Tareas | Estado |
|---|---|---|---|
| REQ-065 | Una página de entrada lista los procedimientos con su etapa actual y lo pendiente de decidir, y permite empezar uno nuevo desde el enlace del Portal o a mano. | T-179, T-183, T-186 | ▶ en proceso |
| REQ-066 | Cada procedimiento tiene una página de recorrido con sus etapas en orden y el estado de cada una (pendiente, en curso, a decidir, lista, con error), calculado a partir de lo que ya registra el sistema. | T-179, T-180, T-181, T-182, T-188, T-185, T-186 | ▶ en proceso |
| REQ-067 | Mientras el sistema trabaja en segundo plano, la página muestra el avance en vivo (tarea, paso, porcentaje o cuenta, tiempo transcurrido) sin recargar, y avisa cuando termina o falla, con el motivo. | T-179, T-184, T-187, T-186 | ▶ en proceso |
| REQ-068 | Cada etapa muestra cuántas decisiones esperan a la Comisión y enlaza a la pantalla existente donde se toman; el recorrido no duplica esas pantallas. | T-179, T-180, T-181, T-182, T-188, T-185, T-186 | ▶ en proceso |
| REQ-069 | El recorrido respeta los roles: el operador ve todo y prepara; solo el evaluador ve las acciones de decisión. | T-179, T-180, T-181, T-182, T-185, T-186 | ▶ en proceso |

<a id="014"></a>

## 014 · Aplicación por secciones

**Etapa actual:** 4 de 7 · Desarrollo · [carpeta](../specs/014-aplicacion-por-secciones)

```mermaid
flowchart LR
  E0["✓ 1. Spec"]:::done --> E1["✓ 2. Plan"]:::done --> E2["✓ 3. Tareas"]:::done --> E3["▶ 4. Desarrollo"]:::active --> E4["○ 5. Verificación"]:::todo --> E5["○ 6. Auditoría"]:::todo --> E6["○ 7. Despliegue"]:::todo
  classDef done fill:#1a7f37,stroke:#116329,color:#ffffff
  classDef review fill:#0969da,stroke:#0550ae,color:#ffffff
  classDef active fill:#bf8700,stroke:#7d4e00,color:#ffffff
  classDef blocked fill:#cf222e,stroke:#a40e26,color:#ffffff
  classDef todo fill:#eaeef2,stroke:#8c959f,color:#24292f
```

### Qué falta

- **Próximo paso:** Desarrollar: 4 tareas sin terminar.
- ○ T-185 · T-217 (con sus avisos: pausa del sondeo con la pestaña oculta, `Stage.suggestions`, motivo de falla con `plain_reason`, foco del ícono tras el sondeo) (pendiente)
- ○ T-186 · T-218 (con la nota de runbook: reconstruir la imagen con `docker compose build app` para servir los estáticos) (pendiente)
- ○ T-188 · T-192 (base de la guía visual) y la aplicación en cada tarea de interfaz; revisión final en T-218 (pendiente)
- ○ T-191 · T-204 (hoja de compliance que falta) y T-209 (informe técnico que falta) (pendiente)

### Qué se hizo

- Etapas completas: Spec, Plan, Tareas.
- ✓ T-192 · Corte vertical: esqueleto de las cinco secciones (barra, portada con pendientes y sugerencias separados, jerarquía común, guía visual) y sección 2 con la matriz de cumplimiento en tabla agrupada, filtros, filas con cita y lista de versiones, con el caso chico (`b6615ce2` 2026-10-07, `da02b02e` 2026-10-07)
- ✓ T-193 · Esquema de la feature (una sola tarea): cambios de historial de documentos, tipos nuevos, borrador de procedimiento y de oferta, pedidos nuevos, renglones y CUIT con documento de origen, decisión de descartes, subida de normas y hechos de auditoría (`ac98d302` 2026-10-07)
- ✓ T-194 · Sección 1: datos del procedimiento con origen de cada dato, régimen por fecha de autorización, renglones, apertura, garantías y ofertas del Portal (`205e53ed` 2026-10-08, `7f9f512c` 2026-10-08, `8cacd74f` 2026-10-08)
- ✓ T-195 · Sección 1: explorador y cargador del Portal (pegar enlace, propuesta agrupada, aprobar ítem por ítem o todo) y novedades de la revisión periódica (`2e06397f` 2026-10-08, `ed2265fc` 2026-10-08)
- ✓ T-196 · Propuesta de datos y renglones desde el pliego subido: servicio, pedido en segundo plano, citas y aprobación que crea el procedimiento (sin pantalla) (`e2358e62` 2026-10-08, `e0ccac99` 2026-10-08, `dbd16e32` 2026-10-08, `ed6645dd` 2026-10-08)
- ✓ T-197 · Sección 1: alta subiendo el pliego (propuesta con citas; el evaluador aprueba, descarta o corrige escribiendo valor y motivo; sin alta en blanco) (`b4887711` 2026-10-08, `4296b437` 2026-10-08)
- ✓ T-198 · Sección 2: documentos del pliego, anexos y especificaciones (lista por tipo con origen, subida de varios a la vez, tomar del Portal, faltantes) (`5e15ed03` 2026-10-08, `afeeecdc` 2026-10-08, `d90305a6` 2026-10-08, `84a8e70f` 2026-10-08)
- ✓ T-199 · Servicio de historial de documentos del pliego y de las ofertas: reemplazar, retirar, restituir, con auditoría y estado calculado (sin pantalla) (`392d862d` 2026-10-08, `c693c79a` 2026-10-08)
- ✓ T-200 · Sección 2: reemplazar, retirar y restituir documentos del pliego, historial de versiones y «retirados» (`10df014b` 2026-10-08)
- ✓ T-201 · Sección 2: acciones de la Comisión en la tabla de la matriz (confirmar, corregir, quitar, agregar, validar), versión nueva, imprimir y exportar (`1be8f9ea` 2026-10-07, `5d3c949e` 2026-10-07)
- ✓ T-202 · Sección 3: lista de ofertas con alta a la vista (desde el Portal o subiendo archivos, con nombre y CUIT propuestos para aprobar o corregir) y documentos de cada oferta, subida múltiple (`b435c8bf` 2026-10-09, `9807e270` 2026-10-09)
- ✓ T-203 · Sección 3: ficha de cada oferta (qué presentó frente a cada requisito, con el fragmento o «no se encontró en la oferta») (`e75debaf` 2026-10-08, `525900bc` 2026-10-08)
- ✓ T-204 · Sección 3: anexos técnicos dentro de la oferta y hoja de compliance por oferta con el faltante a la vista (absorbe la parte de compliance de T-191) (`62f78d3e` 2026-10-08)
- ✓ T-205 · Sección 3: circulares y aclaraciones (Portal o subidas); una circular modificatoria abre una versión nueva de la matriz con lo cambiado marcado (`d3ddf21a` 2026-10-08, `359ef2e6` 2026-10-08, `c25d3a6b` 2026-10-08, `d661dc89` 2026-10-08)
- ✓ T-206 · Sección 3: reemplazar, retirar y restituir documentos de la oferta, con historial y «retirados» (`a7c40bec` 2026-10-09)
- ✓ T-207 · Sección 4: propuesta de evaluación por oferta y requisito (cumple, no cumple, no determinado, con fundamento) y decisión de la Comisión (`1aadd1f0` 2026-10-08)
- ✓ T-208 · Sección 4: preguntas a la Comisión y pedidos de subsanación con su respuesta registrada (`c35a8df8` 2026-10-08, `da3b48b8` 2026-10-08)
- ✓ T-209 · Sección 4: informe técnico del área (por procedimiento o por oferta) y ok de la Comisión (absorbe la parte de informe técnico de T-191) (`f26b92d0` 2026-10-08, `f1577a1e` 2026-10-08, `2f36fad8` 2026-10-08)
- ✓ T-210 · Sección 4: descartes propuestos y orden económico; el evaluador confirma o rechaza cada descarte con quién y cuándo (`61c33f69` 2026-10-08, `5d34c4f1` 2026-10-08)
- ✓ T-211 · Sección 4: dictamen del Portal o subido (sin borrador) (`b8d393f9` 2026-10-08, `6b0fc65e` 2026-10-08)
- ✓ T-212 · Sección 4: exportar la planilla por oferta (Excel) y el cuadro comparativo (Excel y PDF); suma la dependencia XlsxWriter (ADR-0050) (`61a818e1` 2026-10-08)
- ✓ T-213 · Propuesta de los datos de una norma desde su archivo y staging de la subida (sin pantalla) (`fc5a81b1` 2026-10-08)
- ✓ T-214 · Sección 5: subir una norma, ver el informe de lectura y validarla desde la pantalla (`4e46b052` 2026-10-08, `80230c01` 2026-10-08)
- ✓ T-215 · Sección 5: normas que rigen al procedimiento según su fecha de autorización y cuáles faltan cargar (`7b1883e6` 2026-10-08, `1affbcc6` 2026-10-08, `a331470e` 2026-10-08, `4a3aefa3` 2026-10-08)
- ✓ T-216 · Sección 5: consulta de normativa con citas literales (`5e9b3c8c` 2026-10-09, `a90f04ce` 2026-10-08)
- ✓ T-217 · Los cinco momentos y los roles con el caso chico: estados y cuentas de las cinco secciones, 25 de 25 celdas (reemplaza a T-185 de la 013) (`ccec308a` 2026-10-10)
- ✓ T-218 · Comprobación final con el caso chico y el caso-00 (Coordinador y testeador): 26 de 26 requisitos en pantalla, 0 datos tipeados, carga menor a 2 s y guía visual (reemplaza a T-186 de la 013)
- ✓ T-219 · Las pantallas anteriores redirigen a su sección y el menú queda con la entrada nueva (`13eb6dc5` 2026-10-08)
- ✓ T-220 · Propuesta de nombre y CUIT del oferente desde los archivos de una oferta: borrador, pedido en segundo plano, citas, corrección con valor y motivo y aprobación que crea la oferta (sin pantalla) (`221e2c38` 2026-10-09, `85754474` 2026-10-08, `2e1ed01f` 2026-10-08)
- ✓ T-221 · Rendimiento de las pestañas con datos reales: Pliego y matriz, Ofertas y Evaluación cargan en menos de 2 s con el procedimiento real del sistema principal (medido en una base aparte restaurada del respaldo) (`73bfe16b` 2026-10-08, `dd680b90` 2026-10-08)
- ✓ T-222 · Pendientes y sugerencias agrupados cuando son muchos: con el procedimiento real la pestaña Evaluación lista 258 pendientes uno por uno (página de 32.000 px); agrupar por tipo con su cuenta y acceso al bloque filtrado, y detallar uno por uno solo cuando son pocos (`571df646` 2026-10-08, `4277facc` 2026-10-08, `524b38af` 2026-10-08)
- ✓ T-223 · Menos consultas en los servicios de la evaluación y de la matriz (N+1 en matrix_page, external_results, question_list y quote_rows), sin cambiar resultados (`59ac6127` 2026-10-10)
- ✓ T-224 · Suite en paralelo con pytest-xdist (8 procesos, de 35 a 8 min) y tests inestables corregidos (`ed8a904d` 2026-10-09, `e86384d5` 2026-10-09)
- ✓ T-225 · Huecos funcionales: no pedir subsanación, descartar una subida de norma, Normativas general sin procedimiento, reemplazar o retirar el dictamen (`21d49258` 2026-10-09, `9eb0e001` 2026-10-09, `a9d361c2` 2026-10-09, `36759bad` 2026-10-08)
- ✓ T-226 · Encabezado y pestañas legibles en pantallas angostas (reglas de la maqueta para 900 y 1100 px) (`012ef8ce` 2026-10-09)
- ✓ T-227 · Decisiones del 2026-10-10 y brechas de la comprobación final: lo que la circular no tocó viene confirmado en la versión nueva; la versión nueva se abre con el botón «Abrir la versión nueva»; el usuario de lectura ve las cinco pestañas sin botones; solo el evaluador corrige la matriz (el operador no); «No pedir» se revierte con motivo y queda registrado; la Comisión ve todas las consultas del procedimiento con quién las hizo; aviso de pedido fallido con motivo en palabras (D-1); sección 1 no queda «Lista» con faltantes; «Subir archivo» de las secciones 1 y 4 lleva a su propio formulario (`be990b45` 2026-10-10, `5d1e06f6` 2026-10-10, `c13d78cf` 2026-10-10, `81c96161` 2026-10-10, `ffe9508c` 2026-10-10, `feab80a5` 2026-10-10, `792784e6` 2026-10-10, `161dca3f` 2026-10-10, `07a04613` 2026-10-10, `bf6a07fb` 2026-10-10)
- ✓ T-228 · Evaluación legible: en cada celda, pendiente y pregunta se ve el punto completo del pliego con el fragmento del requisito resaltado; cada pregunta trae en el lugar el requisito, la oferta, el fragmento citado con página y el enlace al original; los requisitos que se cumplen con información externa se señalan aparte desde el principio con lo que falta; la explicación dice qué documentos y páginas se leyeron cuando no hay texto de la oferta. Umbral: 100 % de las celdas, pendientes y preguntas con el punto completo; 100 % de los requisitos externos agrupados y marcados (`e2297bb1` 2026-10-10, `5081b298` 2026-10-10)
- ✓ T-229 · Rehacer el caso LPU25 en el sistema principal como lo haría la Comisión: respaldo, retiro de los datos de la carga de medición del 05/10, alta desde el Portal o el pliego, matriz propuesta por el sistema y revisada, ofertas, circulares, evaluación con la GPU y decisiones. Umbral: en la matriz validada, 0 requisitos que sean pedazos sin sujeto o que no exijan nada; en la evaluación, «no determinado» en 40 % o menos de las celdas; resultado por oferta igual al del dictamen publicado en 3 de 3. Solo cifras al repositorio (P4)
- ✓ T-230 · Revisión de errores gruesos del caso rehecho, pestaña por pestaña, como lo vería la Comisión (inconsistencias, textos sin sentido, falta de contexto); los gruesos se corrigen en una sola tarea dentro del límite de 3 horas y el resto pasa a la lista de revisión
- ✓ T-231 · Errores gruesos de la revisión C en Evaluación: «Evaluar de nuevo» en la pestaña tras responder una pregunta y aviso claro si ya hay un pedido en espera (no 422 mudo); la situación del orden económico no dice «Sin observaciones» con faltantes decididos, subsanación pedida o sin evaluar; «falta coincidencia» compara el mismo dato (garantía con garantía) y tolera el centavo de redondeo; la declaración jurada que viene en la oferta no es externa; el informe técnico falta una vez por procedimiento; pestañas bajo 2 s con el caso rehecho (`5010e76a` 2026-10-10, `b2e4b6f1` 2026-10-10, `63dfc29b` 2026-10-10, `fc3a11e8` 2026-10-10, `35fbe840` 2026-10-10)
- ✓ T-232 · Errores gruesos de la revisión C en Pliego y matriz, Normativas y encabezados: consecuencia «El pliego no indica» elegible sin inventar otra; el aviso de validación no bloquea lo que el servicio confirma; Normativas no cuenta como faltantes las modificatorias de una norma que no aplica; «Tomar del Portal» de Pliego y Ofertas lleva a su bloque; textos repetidos y aviso sin nombre de archivo (`cf3120bd` 2026-10-10, `5c2c3df8` 2026-10-10, `67c075e0` 2026-10-10)
- ✓ T-267 · Identidad visual (enmienda del 2026-10-13): logotipo para fondo oscuro en el encabezado de todas las páginas, isotipo en la pestaña y logotipo para fondo claro en el ingreso, con las letras convertidas a contornos una sola vez (sin depender de fuentes instaladas) (`cd6048e9` 2026-10-13, `fd873dc6` 2026-10-13, `0349ad90` 2026-10-13)

### Mapa de tareas

```mermaid
flowchart TD
  T192["✓ T-192 · Corte vertical: esqueleto de las cinco secc…"]:::done
  T193["✓ T-193 · Esquema de la feature (una sola tarea): cam…"]:::done
  T194["✓ T-194 · Sección 1: datos del procedimiento con orig…"]:::done
  T195["✓ T-195 · Sección 1: explorador y cargador del Portal…"]:::done
  T196["✓ T-196 · Propuesta de datos y renglones desde el pli…"]:::done
  T197["✓ T-197 · Sección 1: alta subiendo el pliego (propues…"]:::done
  T198["✓ T-198 · Sección 2: documentos del pliego, anexos y…"]:::done
  T199["✓ T-199 · Servicio de historial de documentos del pli…"]:::done
  T200["✓ T-200 · Sección 2: reemplazar, retirar y restituir…"]:::done
  T201["✓ T-201 · Sección 2: acciones de la Comisión en la ta…"]:::done
  T202["✓ T-202 · Sección 3: lista de ofertas con alta a la v…"]:::done
  T203["✓ T-203 · Sección 3: ficha de cada oferta (qué presen…"]:::done
  T204["✓ T-204 · Sección 3: anexos técnicos dentro de la ofe…"]:::done
  T205["✓ T-205 · Sección 3: circulares y aclaraciones (Porta…"]:::done
  T206["✓ T-206 · Sección 3: reemplazar, retirar y restituir…"]:::done
  T207["✓ T-207 · Sección 4: propuesta de evaluación por ofer…"]:::done
  T208["✓ T-208 · Sección 4: preguntas a la Comisión y pedido…"]:::done
  T209["✓ T-209 · Sección 4: informe técnico del área (por pr…"]:::done
  T210["✓ T-210 · Sección 4: descartes propuestos y orden eco…"]:::done
  T211["✓ T-211 · Sección 4: dictamen del Portal o subido (si…"]:::done
  T212["✓ T-212 · Sección 4: exportar la planilla por oferta…"]:::done
  T213["✓ T-213 · Propuesta de los datos de una norma desde s…"]:::done
  T214["✓ T-214 · Sección 5: subir una norma, ver el informe…"]:::done
  T215["✓ T-215 · Sección 5: normas que rigen al procedimient…"]:::done
  T216["✓ T-216 · Sección 5: consulta de normativa con citas…"]:::done
  T217["✓ T-217 · Los cinco momentos y los roles con el caso…"]:::done
  T218["✓ T-218 · Comprobación final con el caso chico y el c…"]:::done
  T219["✓ T-219 · Las pantallas anteriores redirigen a su sec…"]:::done
  T220["✓ T-220 · Propuesta de nombre y CUIT del oferente des…"]:::done
  T221["✓ T-221 · Rendimiento de las pestañas con datos reale…"]:::done
  T222["✓ T-222 · Pendientes y sugerencias agrupados cuando s…"]:::done
  T223["✓ T-223 · Menos consultas en los servicios de la eval…"]:::done
  T224["✓ T-224 · Suite en paralelo con pytest-xdist (8 proce…"]:::done
  T225["✓ T-225 · Huecos funcionales: no pedir subsanación, d…"]:::done
  T226["✓ T-226 · Encabezado y pestañas legibles en pantallas…"]:::done
  T227["✓ T-227 · Decisiones del 2026-10-10 y brechas de la c…"]:::done
  T228["✓ T-228 · Evaluación legible: en cada celda, pendient…"]:::done
  T229["✓ T-229 · Rehacer el caso LPU25 en el sistema princip…"]:::done
  T230["✓ T-230 · Revisión de errores gruesos del caso rehech…"]:::done
  T231["✓ T-231 · Errores gruesos de la revisión C en Evaluac…"]:::done
  T232["✓ T-232 · Errores gruesos de la revisión C en Pliego…"]:::done
  T267["✓ T-267 · Identidad visual (enmienda del 2026-10-13):…"]:::done
  T185["○ T-185 · T-217 (con sus avisos: pausa del sondeo con…"]:::todo
  T186["○ T-186 · T-218 (con la nota de runbook: reconstruir…"]:::todo
  T188["○ T-188 · T-192 (base de la guía visual) y la aplicac…"]:::todo
  T191["○ T-191 · T-204 (hoja de compliance que falta) y T-20…"]:::todo
  T192 --> T194
  T194 --> T195
  T193 --> T196
  T195 --> T197
  T196 --> T197
  T192 --> T198
  T193 --> T199
  T198 --> T200
  T199 --> T200
  T192 --> T201
  T192 --> T202
  T220 --> T202
  T192 --> T203
  T192 --> T204
  T193 --> T204
  T201 --> T205
  T202 --> T206
  T199 --> T206
  T192 --> T207
  T192 --> T208
  T192 --> T209
  T192 --> T210
  T193 --> T210
  T192 --> T211
  T193 --> T211
  T192 --> T212
  T193 --> T213
  T192 --> T214
  T213 --> T214
  T192 --> T215
  T192 --> T216
  T194 --> T217
  T195 --> T217
  T197 --> T217
  T198 --> T217
  T200 --> T217
  T201 --> T217
  T202 --> T217
  T203 --> T217
  T204 --> T217
  T205 --> T217
  T206 --> T217
  T207 --> T217
  T208 --> T217
  T209 --> T217
  T210 --> T217
  T211 --> T217
  T212 --> T217
  T214 --> T217
  T215 --> T217
  T216 --> T217
  T219 --> T217
  T217 --> T218
  T195 --> T219
  T197 --> T219
  T198 --> T219
  T201 --> T219
  T202 --> T219
  T207 --> T219
  T208 --> T219
  T214 --> T219
  T193 --> T220
  T196 --> T220
  T209 --> T221
  T221 --> T222
  T221 --> T223
  T209 --> T225
  T211 --> T225
  T213 --> T225
  T219 --> T226
  T217 --> T227
  T227 --> T228
  T228 --> T230
  T229 --> T230
  T229 --> T231
  T229 --> T232
  T219 --> T267
  T226 --> T267
  classDef done fill:#1a7f37,stroke:#116329,color:#ffffff
  classDef review fill:#0969da,stroke:#0550ae,color:#ffffff
  classDef active fill:#bf8700,stroke:#7d4e00,color:#ffffff
  classDef blocked fill:#cf222e,stroke:#a40e26,color:#ffffff
  classDef todo fill:#eaeef2,stroke:#8c959f,color:#24292f
```

### Requisitos

| Requisito | Descripción | Tareas | Estado |
|---|---|---|---|
| REQ-075 | T.1 | T-192, T-217, T-218, T-219, T-221, T-229, T-230 | ✓ cubierto |
| REQ-076 | 1.1 | T-195, T-197, T-218 | ✓ cubierto |
| REQ-077 | 1.2, T.3 | T-193, T-196, T-197, T-218, T-229 | ✓ cubierto |
| REQ-078 | 1.3 | T-194, T-218 | ✓ cubierto |
| REQ-079 | 1.4 | T-195, T-218 | ✓ cubierto |
| REQ-080 | 2.1 | T-198, T-218 | ✓ cubierto |
| REQ-081 | 2.2 | T-192, T-201, T-218 | ✓ cubierto |
| REQ-082 | 2.3 | T-192, T-201, T-218 | ✓ cubierto |
| REQ-083 | 3.1 | T-193, T-202, T-218, T-220 | ✓ cubierto |
| REQ-084 | 3.2 | T-202, T-218, T-229, T-232 | ✓ cubierto |
| REQ-085 | 3.3 | T-205, T-218, T-227 | ✓ cubierto |
| REQ-086 | 3.4 | T-203, T-218 | ✓ cubierto |
| REQ-087 | 3.5 | T-193, T-204, T-218 | ✓ cubierto |
| REQ-088 | 3.6 | T-204, T-218 | ✓ cubierto |
| REQ-089 | 4.1 | T-207, T-209, T-218, T-228, T-229, T-231 | ✓ cubierto |
| REQ-090 | 4.2 | T-208, T-218, T-225, T-227, T-228, T-231 | ✓ cubierto |
| REQ-091 | 4.3 | T-193, T-210, T-218 | ✓ cubierto |
| REQ-092 | 4.4 | T-193, T-211, T-218, T-225, T-227 | ✓ cubierto |
| REQ-093 | 4.5 | T-212, T-218 | ✓ cubierto |
| REQ-094 | 5.1 | T-193, T-213, T-214, T-218, T-225, T-232 | ✓ cubierto |
| REQ-095 | 5.2 | T-215, T-218 | ✓ cubierto |
| REQ-096 | 5.3 | T-216, T-218 | ✓ cubierto |
| REQ-097 | T.2 | T-192, T-194, T-195, T-197, T-198, T-200, T-202, T-204, T-205, T-207, T-209, T-211, T-214, T-215, T-217, T-218, T-227, T-232 | ✓ cubierto |
| REQ-098 | T.4 | T-192, T-217, T-218, T-222, T-227, T-228, T-231 | ✓ cubierto |
| REQ-099 | T.5 | T-193, T-199, T-200, T-206, T-218, T-225 | ✓ cubierto |
| REQ-100 | T.6 | T-192, T-218, T-219, T-221, T-222, T-223, T-224, T-226, T-230, T-231 | ✓ cubierto |
| REQ-108 | — | T-267 | ✓ cubierto |

<a id="015"></a>

## 015 · Uso y elección del modelo

**Etapa actual:** Terminada · [carpeta](../specs/015-uso-y-eleccion-del-modelo)

```mermaid
flowchart LR
  E0["✓ 1. Spec"]:::done --> E1["✓ 2. Plan"]:::done --> E2["✓ 3. Tareas"]:::done --> E3["✓ 4. Desarrollo"]:::done --> E4["✓ 5. Verificación"]:::done --> E5["✓ 6. Auditoría"]:::done --> E6["✓ 7. Despliegue"]:::done
  classDef done fill:#1a7f37,stroke:#116329,color:#ffffff
  classDef review fill:#0969da,stroke:#0550ae,color:#ffffff
  classDef active fill:#bf8700,stroke:#7d4e00,color:#ffffff
  classDef blocked fill:#cf222e,stroke:#a40e26,color:#ffffff
  classDef todo fill:#eaeef2,stroke:#8c959f,color:#24292f
```

### Qué falta

- **Próximo paso:** Feature terminada.

### Qué se hizo

- Etapas completas: Spec, Plan, Tareas, Desarrollo, Verificación, Auditoría, Despliegue.
- ✓ T-233 · El dato del Portal que coincide con lo que exige el pliego propone «cumple» con la cita del Portal; si difiere, «no cumple» o la diferencia (garantía como porcentaje del total con tolerancia de un centavo, cotización por renglón, total, CUIT); los tests de la decisión literal del ADR-0043 se reescriben. Umbral: 100 % de los casos de prueba con dato que coincide dan «cumple» con cita del Portal; 0 «cumple» con dato que no coincide (`c917785f` 2026-10-11, `5d752b61` 2026-10-10)
- ✓ T-234 · Matriz: la cita se amplía por código hasta la unidad de sentido (módulo compartido `sentences.py`): la oración completa más las oraciones cortas contiguas del mismo asunto (ADR-0054, regla 3); dos fragmentos de la misma unidad son una fila, el encabezado del inciso viaja en el pedido y se ve en la fila; el fragmento original del modelo queda registrado (`d3db8602` 2026-10-11, `58e415c0` 2026-10-10)
- ✓ T-250 · Esquema de los motivos de descarte nuevos (consecuencia en la extracción, condición opcional, pago o factura, forma de presentar por el Portal, compromiso al presentarse): `DiscardReason`, `FilterMotive`, `FILTER_MOTIVES` y una migración de `tenders`, a cargo de un solo agente (enmienda del ADR-0019) (`ae327ac0` 2026-10-10)
- ✓ T-235 · Evaluación: la cita de la oferta se amplía a la oración completa, el requisito llega con su punto, el Portal le llega al modelo como bloque citable, el contraste recibe la oración y su contexto, y las preguntas a la Comisión se arman por código con requisito, conclusión y texto (sin texto fijo genérico; la pregunta del modelo dirigida al oferente se rechaza) (`a5b854ea` 2026-10-11, `a8b18102` 2026-10-10)
- ✓ T-236 · Instrucciones de la matriz, parte 1: bloque común de definiciones (literal de la spec) con versión y huella, extracción, completitud y circulares sin «dividí», «fragmento más corto» ni divisiones, con encabezado del punto, ejemplos balanceados, motivos nuevos, lotes de 3.000 a 4.000 tokens y la versión y la huella registradas en cada pedido; el informe de revisión entra al repositorio con su test de cobertura y de versiones congeladas (`0a0f9fb2` 2026-10-11, `4c8d506f` 2026-10-11, `5c72f50d` 2026-10-11, `93677fda` 2026-10-11, `4b8d3f18` 2026-10-11)
- ✓ T-252 · Instrucciones de la matriz, parte 2: filtro A y B con el bloque común, sin «mantené ante la duda» (la duda va a sugerencia), `razonamiento` antes de la decisión, B rehecha, `decide()` revisada, ejemplos 4 y 4 y lotes de 5 a 8 filas (`13c2c9b1` 2026-10-11, `10cf1b49` 2026-10-11)
- ✓ T-253 · Razonamiento propio del modelo encendible por paso (extracción, completitud, filtro, evaluación, contraste) con nivel, solo en el motor de lotes, apagado por omisión e idéntico a hoy cuando está apagado; texto y tokens del razonamiento en el registro de cada pedido; compose adicional para el servidor; averiguar si el 12B lo admite (decisión del 2026-10-11) (`0ba68cc8` 2026-10-11, `821d9b40` 2026-10-11)
- ✓ T-254 · Ronda extra (se perdían requisitos, ADR-0024): las verificaciones externas del oferente (REPSAL, deuda, registro, sanciones) entran como requisito externo y no como obligación del organismo; las condiciones de una opción se mantienen como condición de esa opción; la matriz no depende del motor de la Consulta para contar tokens (H-244-1); `medir_matriz` acepta el motivo «no exige nada» (H-244-6); configuración candidata del 27B con razonamiento solo en el contraste (`e97c4e2d` 2026-10-12, `90515af0` 2026-10-12, `7173bf93` 2026-10-12, `0909bf09` 2026-10-12, `b7874d10` 2026-10-12, `320f50ee` 2026-10-12)
- ✓ T-255 · Consulta de normativa con el 27B: la Consulta usa el mismo motor del 27B (sin `generation` aparte), con las evals de la 001 medidas antes de pasarla (P7) y el umbral de que ninguna medida empeore frente al 12B; mientras no pase, la Consulta queda apagada cuando corre una evaluación (`2a557838` 2026-10-13, `a469c5b9` 2026-10-13, `29de2274` 2026-10-13, `bd1d7448` 2026-10-13, `99294cb6` 2026-10-13, `37ebbdf7` 2026-10-13)
- ✓ T-256 · Medición honesta (sin GPU): corregir los defectos de la medida del comité (pares del Portal sin mirar el resultado, «no se encontró» contra «cumple», externos del modelo descontados, emparejamiento de supresiones, revisión contada como encontrada, Portal citado contra «sin cita»), exactitud por celda contra las 51 decisiones de la Comisión de prueba (con y sin fundamento), sacar de la evaluación las filas agregadas solo para la medida, exclusiones coherentes, recalcular las 8 corridas y ADR de criterios de mejora (`84bed40c` 2026-10-12, `814a5b9b` 2026-10-12, `438e19ed` 2026-10-12, `3a3b0ad4` 2026-10-12, `6280aad4` 2026-10-12, `b23cb034` 2026-10-12)
- ✓ T-257 · Frente evaluación: «no aplica» para la opción que la oferta no usa (por diseño), regla de forma de garantía antes que la de externos, regla del Portal que conserva condiciones y pregunta y compara la cantidad ofertada, contraste con el bloque del Portal completo, circulares «aclara/precisa» en la evaluación, criterios del 2026-10-12 (IVA del Portal, cumple por ausencia, prórroga en la fila del plazo, presentación física) (`7623f579` 2026-10-13, `642303d5` 2026-10-13, `e3b92180` 2026-10-13, `6ea4ca26` 2026-10-12, `6ac97204` 2026-10-12, `2cdd6c02` 2026-10-12, `c31e27e6` 2026-10-12, `f5753977` 2026-10-12, `cbfbfefe` 2026-10-12, `8f99fb33` 2026-10-12)
- ✓ T-258 · Frente matriz: definiciones del 2026-10-12, paso de unión de oraciones del mismo asunto, nota de tabla con su cláusula, párrafo introductorio de un anexo como encabezado, reintento de la extracción con memoria y sin caracteres de área privada, motivos del filtro alineados con las definiciones (`a29e2662` 2026-10-12, `9f60be3d` 2026-10-12, `aa59936e` 2026-10-12, `630a9029` 2026-10-12)
- ✓ T-259 · Frente lectura: OCR cuando la extracción del PDF da «(cid:» (croquis), tablas con sus celdas, manuscritos con la visión del modelo adoptado, descarga del Pliego Único y su aviso de faltante (`695108df` 2026-10-12, `518f3abd` 2026-10-12, `982ad6a0` 2026-10-12, `38bd6e65` 2026-10-12, `8c777543` 2026-10-12, `a2740a46` 2026-10-12, `b416c94a` 2026-10-12, `438e0321` 2026-10-12, `d4a5cb2e` 2026-10-12, `a14be39a` 2026-10-12)
- ✓ T-260 · Medición única de la ronda del comité: caso-00 (desarrollo), casos 01, 02 y 06 (validación), casos 03, 04 y 05 (prueba, congelados), con una corrida alterada para medir la variación; criterios del ADR de T-256
- ✓ T-261 · Contexto de la evaluación (D-260-1): el tope de cada grupo de documentos descuenta la instrucción, el bloque del Portal, el requisito y la salida, y un pedido que igual no entra se parte en grupos más chicos en lugar de fallar; test con una oferta grande (`7825e255` 2026-10-13, `b97e085a` 2026-10-13, `e152893f` 2026-10-13)
- ✓ T-262 · Presentación física en la matriz (decisión del 2026-10-12, que T-260 vio descartada en los 7 casos por un ejemplo de la extracción) y re-anclaje de las listas esperadas de los casos 03 y 04 a la partición nueva del pliego (D-260-2), con su huella y el visto bueno del Coordinador (`60412696` 2026-10-13, `705d524c` 2026-10-13)
- ✓ T-263 · Medición de cierre de la 015 con T-261 y T-262: evaluación del caso-00 con la configuración normal (y la corrida alterada para la estabilidad), matrices de los casos 00, 01, 02 y 06 (validación) y 03, 04 y 05 (prueba, con las listas re-ancladas del 03 y el 04), contra la spec 015 y el ADR-0059
- ✓ T-264 · Fundamento visible en las pantallas del expediente (dictamen de la 015, hallazgos 1, 2 y 4; decisión del 2026-10-13 sobre la visión): el dato del Portal con su enlace y la fecha en que se tomó; la cita de una página leída por visión con la marca, el aviso de que proviene de una página con dificultades de lectura y conviene volver a chequearla, y el enlace para ver la imagen (Evaluación y detalle del par, Preguntas, Descartes, informe técnico, ficha de Ofertas, pantalla de la 004 y exportaciones); el panel de pendientes lleva a la ficha de la pestaña; Descartes sin una consulta por motivo; `specs/` montada en el servicio `app` (`0f216ca5` 2026-10-13, `27aaf797` 2026-10-13, `650bc310` 2026-10-13, `a110bca2` 2026-10-13, `b11f6ded` 2026-10-13, `a2623398` 2026-10-13, `d3ff9b62` 2026-10-13, `332eaf23` 2026-10-13, `24f9b57b` 2026-10-13, `344b1466` 2026-10-13, `bf400583` 2026-10-13)
- ✓ T-265 · Extracción sin descartar la nota de un anexo que obliga (D-263-1): la `matriz-extraccion-v11` descarta como «formulario» la nota de un anexo que en la v10 daba requisitos (caso-01: las filas que suprime la circular 1, REQ-031 de 13 a 7 de 15); `matriz-extraccion-v12` sin perder la presentación física de T-262 ni sumar la cláusula del formulario del Portal, y sin calcar textos del caso-01 (validación, ADR-0059) (`5e95e4b3` 2026-10-13, `b0c2a37d` 2026-10-13, `f13a55bf` 2026-10-13, `1b99fb65` 2026-10-13)
- ✓ T-266 · Medición final de la 015 (una sola tanda de GPU): matrices del caso-00, de validación (01, 02 y 06) y de prueba (03, 04 y 05, una corrida con la configuración final) con T-265; en la misma tanda, T-249 (lo que cambió T-248) y las evals de la 001 con la Consulta en el 27B (T-255), contra la spec 015 y el ADR-0059
- ✓ T-268 · Remedición del Gemma 4 12B con el código actual (decisión del 2026-10-14, opción B): caso-00 completo, matrices de los casos 01, 02 y 06 y evals de la 001, contra el 27B de T-266 y T-263, para separar cuánto de la ventaja del 27B es del modelo y cuánto del código (ADR-0057, salvedad 1; ADR-0059, regla 5)
- ✓ T-237 · Instrucciones de la evaluación (evaluación, contraste, cláusulas): `razonamiento`, citas y externo antes del veredicto en el esquema, cita de la oración completa en lugar del «fragmento mínimo», «cada condición con su dato» con el resultado de cada una visible por separado y el de la celda derivado de todas (REQ-104), definición de la duda, ejemplos balanceados, pregunta dirigida a la Comisión, reintento con memoria, versión y huella en cada pedido (`4006149b` 2026-10-11, `eb82337d` 2026-10-11, `12a87b87` 2026-10-11, `9f223630` 2026-10-11, `3a4234f0` 2026-10-11, `8a06a96f` 2026-10-11, `08d79acf` 2026-10-11)
- ✓ T-251 · Código listo para medir otro modelo: el cuerpo del pedido de lotes dice el modelo que lo atiende y los tokens de los lotes se cuentan con ese motor (hoy con `generation`, que es Gemma) (`70b4a611` 2026-10-11, `32aa9aea` 2026-10-11, `a1aa7c2b` 2026-10-11)
- ✓ T-238 · Medidas de la 015 en `medir_matriz` y `medir_evaluacion` (filas conservadas, pedazos sin sujeto, recall sin las entradas excluidas, celdas del Portal, «no determinado» que no espera un documento ausente, forma de las preguntas) y listas esperadas ajustadas con huella y visto bueno del Coordinador (`df43d49d` 2026-10-11, `2ebdf6a8` 2026-10-10)
- ✓ T-239 · Medición del 12B con el uso corregido: caso chico como corte vertical, caso-00 (matriz, revisión como en T-229 y evaluación de las 3 ofertas) y casos 01 a 06 (matriz), contra los umbrales del plan: 70 % de filas conservadas, 0 pedazos sin sujeto, 95 % de la lista esperada, Portal 100 % y 0, 12 de 81 «no determinado» o menos, 0 contradicciones, 100 % literal, 100 % de preguntas conformes, 60 minutos y 22.000 MiB
- ✓ T-240 · Ronda de ajuste única, solo si T-239 no llega a algún umbral: todos los hallazgos en una sola tarea, un commit por hallazgo; se cierra sin cambios si T-239 cumple todo (`850b5ca1` 2026-10-11, `392f9ceb` 2026-10-11, `22d509cb` 2026-10-11, `0e572398` 2026-10-11, `07683207` 2026-10-11, `1b26bd56` 2026-10-11, `3990e9e2` 2026-10-11, `d0e21391` 2026-10-11, `037ad179` 2026-10-11, `ab57958b` 2026-10-11)
- ✓ T-241 · Repetición completa de la medición de T-239 sobre el commit ajustado; es la referencia del 12B para la comparación. Solo si hubo T-240; sin una segunda ronda de ajuste
- ✓ T-242 · Servicio de los candidatos: un archivo de compose por modelo (Qwen3.8-27B y Qwen3.6-35B-A3B) a la manera del ADR-0042, opciones de descarga con revisión fijada, huellas en `scripts/models.sha256` y tests de coherencia con el compose base (`dd1f0f61` 2026-10-10)
- ✓ T-243 · Qwen3.8-27B en servicio: prueba de humo con texto e imagen, memoria máxima (22.000 MiB), reuso de la caché de prefijo (90 % o más del prefijo), razonamiento nativo apagado (0 tokens de pensamiento) y orden del esquema respetado; velocidad medida
- ✓ T-244 · Comparación de Qwen3.8-27B con el 12B, con el protocolo del ADR-0042 y el uso corregido: caso-00 completo primero (compuerta de salida temprana), después los casos 01 a 06; cada par que cambia se revisa y se clasifica
- ✓ T-245 · Qwen3.6-35B-A3B en servicio: las mismas comprobaciones que T-243 con los mismos umbrales
- ✓ T-246 · Comparación de Qwen3.6-35B-A3B con el 12B, con el mismo protocolo y los mismos umbrales
- ✓ T-247 · ADR de resultado (reservado ADR-0057): adopta o descarta cada candidato con las corridas como evidencia; si adopta, deja preparados sin integrar los cambios de compose base y `entorno.md` para la aprobación del responsable (`e77c8804` 2026-10-12, `83d7bd80` 2026-10-12, `76af05f1` 2026-10-12, `370a36a7` 2026-10-12, `bb34d0cd` 2026-10-12)
- ✓ T-248 · Resto de las instrucciones (consecuencias, respaldo, ficha, ficha por renglón, reescritura, visión, informe técnico, consulta, nombre del oferente, datos del procedimiento) y hallazgos pendientes del informe de revisión; huella de cada una; el informe queda con todo corregido o justificado (`a25e4ce4` 2026-10-12, `b3e033af` 2026-10-12, `7618ce3e` 2026-10-12, `4f9323b2` 2026-10-12, `c3f706cc` 2026-10-12, `912085ff` 2026-10-12, `97455553` 2026-10-12, `b4609996` 2026-10-12, `d847260b` 2026-10-12)
- ✓ T-249 · Medición de lo que cambió T-248, solo en las áreas que cambió, con el umbral de que ninguna medida empeore (P7): evals de la 001, fichas, lectura con visión, propuestas de datos y matriz con circulares

### Mapa de tareas

```mermaid
flowchart TD
  T233["✓ T-233 · El dato del Portal que coincide con lo que…"]:::done
  T234["✓ T-234 · Matriz: la cita se amplía por código hasta…"]:::done
  T250["✓ T-250 · Esquema de los motivos de descarte nuevos (…"]:::done
  T235["✓ T-235 · Evaluación: la cita de la oferta se amplía…"]:::done
  T236["✓ T-236 · Instrucciones de la matriz, parte 1: bloque…"]:::done
  T252["✓ T-252 · Instrucciones de la matriz, parte 2: filtro…"]:::done
  T253["✓ T-253 · Razonamiento propio del modelo encendible p…"]:::done
  T254["✓ T-254 · Ronda extra (se perdían requisitos, ADR-002…"]:::done
  T255["✓ T-255 · Consulta de normativa con el 27B: la Consul…"]:::done
  T256["✓ T-256 · Medición honesta (sin GPU): corregir los de…"]:::done
  T257["✓ T-257 · Frente evaluación: «no aplica» para la opci…"]:::done
  T258["✓ T-258 · Frente matriz: definiciones del 2026-10-12,…"]:::done
  T259["✓ T-259 · Frente lectura: OCR cuando la extracción de…"]:::done
  T260["✓ T-260 · Medición única de la ronda del comité: caso…"]:::done
  T261["✓ T-261 · Contexto de la evaluación (D-260-1): el top…"]:::done
  T262["✓ T-262 · Presentación física en la matriz (decisión…"]:::done
  T263["✓ T-263 · Medición de cierre de la 015 con T-261 y T-…"]:::done
  T264["✓ T-264 · Fundamento visible en las pantallas del exp…"]:::done
  T265["✓ T-265 · Extracción sin descartar la nota de un anex…"]:::done
  T266["✓ T-266 · Medición final de la 015 (una sola tanda de…"]:::done
  T268["✓ T-268 · Remedición del Gemma 4 12B con el código ac…"]:::done
  T237["✓ T-237 · Instrucciones de la evaluación (evaluación,…"]:::done
  T251["✓ T-251 · Código listo para medir otro modelo: el cue…"]:::done
  T238["✓ T-238 · Medidas de la 015 en medir_matriz y medir_e…"]:::done
  T239["✓ T-239 · Medición del 12B con el uso corregido: caso…"]:::done
  T240["✓ T-240 · Ronda de ajuste única, solo si T-239 no lle…"]:::done
  T241["✓ T-241 · Repetición completa de la medición de T-239…"]:::done
  T242["✓ T-242 · Servicio de los candidatos: un archivo de c…"]:::done
  T243["✓ T-243 · Qwen3.8-27B en servicio: prueba de humo con…"]:::done
  T244["✓ T-244 · Comparación de Qwen3.8-27B con el 12B, con…"]:::done
  T245["✓ T-245 · Qwen3.6-35B-A3B en servicio: las mismas com…"]:::done
  T246["✓ T-246 · Comparación de Qwen3.6-35B-A3B con el 12B,…"]:::done
  T247["✓ T-247 · ADR de resultado (reservado ADR-0057): adop…"]:::done
  T248["✓ T-248 · Resto de las instrucciones (consecuencias,…"]:::done
  T249["✓ T-249 · Medición de lo que cambió T-248, solo en la…"]:::done
  T233 --> T250
  T233 --> T235
  T234 --> T235
  T234 --> T236
  T250 --> T236
  T236 --> T252
  T240 --> T253
  T244 --> T254
  T247 --> T255
  T246 --> T256
  T256 --> T257
  T256 --> T258
  T256 --> T259
  T257 --> T260
  T258 --> T260
  T259 --> T260
  T260 --> T261
  T260 --> T262
  T261 --> T263
  T262 --> T263
  T263 --> T265
  T265 --> T266
  T255 --> T266
  T266 --> T268
  T235 --> T237
  T252 --> T237
  T236 --> T251
  T252 --> T251
  T237 --> T251
  T233 --> T238
  T234 --> T238
  T235 --> T238
  T237 --> T239
  T238 --> T239
  T251 --> T239
  T239 --> T240
  T240 --> T241
  T242 --> T243
  T241 --> T243
  T243 --> T244
  T244 --> T245
  T245 --> T246
  T244 --> T247
  T246 --> T247
  T237 --> T248
  T240 --> T248
  T246 --> T248
  T248 --> T249
  classDef done fill:#1a7f37,stroke:#116329,color:#ffffff
  classDef review fill:#0969da,stroke:#0550ae,color:#ffffff
  classDef active fill:#bf8700,stroke:#7d4e00,color:#ffffff
  classDef blocked fill:#cf222e,stroke:#a40e26,color:#ffffff
  classDef todo fill:#eaeef2,stroke:#8c959f,color:#24292f
```

### Requisitos

| Requisito | Descripción | Tareas | Estado |
|---|---|---|---|
| REQ-101 | Cada requisito propuesto en la matriz cita su unidad de sentido completa: la oración entera, junto con las oraciones cortas contiguas que siguen el mismo asunto, y el encabezado del punto o del inciso cuando la oración sola no se entiende; nunca un pedazo sin sujeto ni condiciones de una misma oración separadas en filas distintas | T-234, T-236, T-256, T-258, T-260, T-262, T-263, T-265, T-266, T-238, T-239, T-240, T-241 | ✓ cubierto |
| REQ-102 | La matriz propuesta no incluye consecuencias, obligaciones del organismo, condiciones que solo valen si el oferente elige una opción (salvo como condición de esa opción), pago, moneda de pago, factura, forma de presentar por el Portal ni compromisos que se cumplen al presentarse; sí incluye la moneda en que se cotiza la oferta | T-250, T-236, T-252, T-254, T-256, T-258, T-260, T-262, T-263, T-265, T-266, T-238, T-239, T-240, T-241 | ✓ cubierto |
| REQ-103 | Cuando el dato de la oferta está en el Portal y coincide con lo que exige el pliego, la evaluación propone «cumple» citando el dato del Portal; cuando no coincide, propone «no cumple» o la diferencia | T-233, T-235, T-256, T-257, T-260, T-263, T-264, T-238, T-239, T-240, T-241 | ✓ cubierto |
| REQ-104 | En la evaluación, el sistema razona antes de dar el veredicto, revisa todas las condiciones del requisito, cada una con su dato y su resultado visible por separado («cumple» solo si se cumplen todas; «no cumple» si falla alguna; si falta el dato de alguna, «no determinado» diciendo cuál), cita la oración completa de la oferta y del pliego, y el contraste ve el contexto de la cita | T-235, T-256, T-257, T-259, T-260, T-261, T-263, T-264, T-237, T-238, T-239, T-240, T-241 | ✓ cubierto |
| REQ-105 | Cada pregunta a la Comisión está dirigida a la Comisión (nunca al oferente) y dice qué requisito, qué conclusión y qué texto la motivan; no hay preguntas de texto fijo genérico | T-235, T-256, T-257, T-260, T-263, T-237, T-238, T-239, T-240, T-241 | ✓ cubierto |
| REQ-106 | Todas las instrucciones al modelo (matriz, evaluación, contraste, visión, ficha, consulta) se revisan contra las decisiones vigentes y entre sí: sin reglas que empujen al error, con ejemplos representativos, razonamiento antes del veredicto y la versión registrada en cada pedido (P6) | T-236, T-252, T-266, T-237, T-248, T-249 | ✓ cubierto |
| REQ-107 | Un modelo nuevo se adopta solo si, con el uso corregido, el mismo caso y la misma lista esperada, mejora las medidas de REQ-101 a REQ-105 sin empeorar contradicciones, citas, tiempo ni memoria, con cada cambio explicado | T-253, T-254, T-255, T-256, T-260, T-263, T-266, T-268, T-251, T-242, T-243, T-244, T-245, T-246, T-247 | ✓ cubierto |

<a id="016"></a>

## 016 · Calidad medible: verdad ampliada, instrucciones simples y modelos externos por clase de dato

**Etapa actual:** 4 de 7 · Desarrollo (1 dudas abiertas) · [carpeta](../specs/016-calidad-medible)

```mermaid
flowchart LR
  E0["✓ 1. Spec"]:::done --> E1["✓ 2. Plan"]:::done --> E2["✓ 3. Tareas"]:::done --> E3["▶ 4. Desarrollo"]:::active --> E4["○ 5. Verificación"]:::todo --> E5["○ 6. Auditoría"]:::todo --> E6["○ 7. Despliegue"]:::todo
  classDef done fill:#1a7f37,stroke:#116329,color:#ffffff
  classDef review fill:#0969da,stroke:#0550ae,color:#ffffff
  classDef active fill:#bf8700,stroke:#7d4e00,color:#ffffff
  classDef blocked fill:#cf222e,stroke:#a40e26,color:#ffffff
  classDef todo fill:#eaeef2,stroke:#8c959f,color:#24292f
```

### Qué falta

- **Próximo paso:** Desarrollar: 11 tareas sin terminar.
- ✕ T-304 · Medición final del paso 4 (aceptación, una sola corrida): evaluación local de los casos de aceptación con verdad y verificador una vez; el «sin» sale de `antes` y el «con» de `después`. Umbrales 17 a 21: 0 «cumple» sin fundamento, preguntas conformes 100 %, exactas no bajan, «no determinado» nuevo solo de erradas, 0 pedidos con texto de la hoja, gasto ≤ 2 USD por caso y ≤ 10 USD por mes; si empata, queda sin verificador (bloqueada)
- ◐ T-300 · Línea «Etapas fuera del equipo» en la pantalla de la evaluación y en su exportación, leída de la clave `externo` de la corrida (o «Ninguna: todo corrió en el equipo»). Umbral 20 (parte): la pantalla y la exportación la muestran (en verificación)
- ○ T-272 · Cargar al clon las ofertas, los datos del Portal y el dictamen de los 3 procesos públicos terminados que aporte o autorice el responsable (1 de ajuste y 2 de aceptación), con su lista de requisitos y su lectura; sin correr ninguna evaluación (pendiente)
- ○ T-273 · Verdad celda por celda del caso de ajuste: un agente lo rehace como la Comisión, sin ver nada del sistema, con fundamento por celda. Umbral 1 a 4 del plan: al menos 40 celdas decididas y 100 % con cita ubicada (pendiente)
- ○ T-274 · Verdad celda por celda del primer caso de aceptación, con el mismo método y el mismo umbral (pendiente)
- ○ T-275 · Verdad celda por celda del segundo caso de aceptación, con el mismo método y el mismo umbral (pendiente)
- ○ T-276 · Cierre del paso 1: documento de revisión por caso, revisión y firma celda por celda del responsable (quién y cuándo en cada celda), congelado de los casos de aceptación y verificación de REQ-118. Umbral 1 a 4: al menos 3 casos (2 de aceptación), 40 celdas decididas por caso y 150 en total, 100 % con quién y cuándo, 0 corridas de evaluación en aceptación (pendiente)
- ○ T-284 · Medición del paso 2, ronda 1 (evaluación con verdad): evaluación del caso de ajuste con verdad con el commit de arranque (B0) y con el candidato, celda por celda. Umbrales 7, 9 y 10: 0 «cumple» sin fundamento, 0 contradicciones, tres salidas, exactitud por celda sin llegar a 6 filas en contra con 0 a favor ni a 8 contra 1 (pendiente)
- ○ T-305 · Segunda comparación del verificador con `claude-opus-5-5`, solo si Sonnet no pasó el umbral 17 y la etapa pasó la puerta de ajuste: misma instrucción, una vez, sobre las mismas evaluaciones guardadas; se cierra sin correr si no corresponde (pendiente)
- ○ T-306 · Cierre del paso 4: ADR-0073 (verificador: con o sin, y por qué) con las cifras, gasto real por etapa, registro del paso y pull request `016-integracion` → `main` (pendiente)
- ○ T-307 · Verificación transversal con el uso externo apagado y encendido: suite completa sobre la combinación; caso-00 completo con el uso externo apagado, mismas celdas que la corrida final del paso 2 (0 diferencias) y dentro de los tiempos; `gasto_externo --verificar-filtro` sobre todo el registro (0) y el gasto total de la feature contra los topes; 100 % de los pedidos con sus campos. Umbrales 19 a 21 (pendiente)

### Qué se hizo

- Etapas completas: Spec, Plan, Tareas.
- ✓ T-270 · Entorno del clon: `docker-compose.clon.yml` y `scripts/clon.sh` (proyecto `evaluon-016`, servicios `clon_*`, base restaurada de un respaldo nuevo, motor propio del 27B, `embeddings` y `reranker` de 8000 por red compartida, ventana de GPU con el cierre y la reapertura de 8000 comprobados), líneas del clon en `.env.example`, variable `BASE` (por omisión `main`) en `tools/cerrar.sh` y `entorno.md`; la rama `016-integracion` (`4dcde141` 2026-10-15, `751fb9ee` 2026-10-15)
- ✓ T-271 · Formato de la verdad celda por celda y su cargador: `no_determinado`, fundamento, revisión, huella, congelado, clave por requisito `M-NNN`; `medir_evaluacion --verificar-verdad` (casos, celdas decididas, quién y cuándo, citas ubicadas, 0 corridas en aceptación); verdad del caso chico en el repositorio. Umbral: el caso chico da los conteos esperados y una cita inventada que no está se rechaza (`9ebe970a` 2026-10-15, `0cbdba64` 2026-10-15)
- ✓ T-277 · Reglas a tres salidas: toda celda lleva su pregunta o su documento nombrado (`combine.py`, conversiones de `evaluate.py`, reglas del Portal), `reglas-v13`, invariante probada sobre todas las combinaciones y conteo en `medir_evaluacion`. Umbral 9: 0 «no se encontró el documento» sin pregunta y 100 % de los «no determinado» con pregunta o documento nombrado; los 245 tests `decision_literal` siguen verdes (`699da5c4` 2026-10-15, `05dc932e` 2026-10-15, `cbdae489` 2026-10-15, `0cb60037` 2026-10-15)
- ✓ T-278 · Pruebas de las instrucciones y tabla de decisiones: tope de largo (decisoras 90 líneas y 9.000 caracteres; demás 50 y 5.000; definiciones 5.000; descripción de campo 80), prueba de no calco contra el corpus (6 palabras seguidas), `revision-instrucciones.md` de la 016 con la tabla decisión → fuente, y adaptación de `test_instrucciones_revisadas.py`. Umbral 5 y 6, aplicados a las versiones nuevas (`da65f163` 2026-10-15)
- ✓ T-279 · Instrucciones de la matriz, parte 1: bloque común de definiciones, extracción, completitud y unión, nuevas y cortas, sin ejemplos de casos, con versión y huella; `matriz-definiciones-v9`, `matriz-extraccion-v13`, `matriz-completitud-v7`, `matriz-union-v2` (`35ac96ac` 2026-10-15)
- ✓ T-280 · Instrucciones de la matriz, parte 2: filtro, consecuencias, circulares, cambios de circulares y respaldo normativo, nuevas y cortas (`e127b281` 2026-10-15)
- ✓ T-281 · Instrucciones de la evaluación: evaluación, contraste, cláusulas y reescritura, nuevas y cortas, con las descripciones del esquema de salida de hasta 80 caracteres (`934938b9` 2026-10-15)
- ✓ T-282 · Instrucciones auxiliares: visión, ficha, ficha por renglón, informe técnico, nombre del oferente, datos del procedimiento y consulta; versión y huella registradas en cada pedido; informe de revisión completo y prueba de que toda instrucción vigente es de la 016 (`3179f0b4` 2026-10-15, `294e38bf` 2026-10-15)
- ✓ T-283 · Medición del paso 2, ronda 1 (matrices y caso-00): matrices de 00, 01, 02 y 06; caso-00 completo (matriz y evaluación de las 3 ofertas); evals de la 001, fichas y visión. Umbrales 7 a 12: 0 «cumple» sin fundamento, 0 contradicciones, 100 % literal, lista presente igual o mejor (00 41/42, 01 79/80, 02 95/97, 06 35/35), tres salidas, no empeora, caso-00 completo ≤ 112,6 min y ≤ 22.000 MiB, auxiliares no peor que T-266
- ✓ T-285 · Ajuste único del paso 2: todos los hallazgos de T-283 y T-284 en una sola tarea, un commit por hallazgo, corregidos como definiciones y nunca como ejemplos de un caso; se cierra sin cambios si T-283 y T-284 cumplen todo (`9f45ae49` 2026-10-16, `5af61338` 2026-10-16, `0d3f3cae` 2026-10-16, `5a6f67c6` 2026-10-16, `af2e3367` 2026-10-16, `41072912` 2026-10-16, `25a41db6` 2026-10-16, `2bb0ece6` 2026-10-16, `943547e2` 2026-10-16, `73f9aa61` 2026-10-16, `ac437423` 2026-10-16, `a5ce39ea` 2026-10-16, `dacdf0d6` 2026-10-16, `939ebf6e` 2026-10-16, `ea8a3f3e` 2026-10-16, `b715e069` 2026-10-16, `374395e9` 2026-10-16, `d153ce43` 2026-10-16, `bd67f633` 2026-10-16, `a12e4cdf` 2026-10-16, `62cfdff4` 2026-10-16, `e5525339` 2026-10-16, `2374738f` 2026-10-16)
- ✓ T-286 · Re-medición del paso 2, ronda 2: solo lo que cambió T-285 (más el caso-00 completo, para el tiempo y la comparación con T-307); es la referencia local simplificada de los pasos 3 y 4. Mismos umbrales que T-283 y T-284
- ✓ T-287 · Cierre de los pasos 1 y 2: ADR-0071 (resultado: instrucciones y reglas simples que quedan locales) con las cifras como evidencia, registro del paso y pull request `016-integracion` → `main`
- ✓ T-288 · Esquema y configuración del uso externo: tipo de hecho `external_request` y su migración (la única de la feature), variables `EXTERNAL_*` apagadas por omisión con la tabla de precios versionada, pasaje al compose base y `.env.example`. Umbral 20 (parte): con los valores por omisión nada cambia (`16903380` 2026-10-15)
- ✓ T-289 · Cliente de la API externa, su doble y la salida a internet: `evaluon/ai/external/client.py` (mensajes directos y lotes, host fijo, `ExternalDisabled`), `ExternalPayload`, `FakeExternal` y el fixture que impide toda llamada real, `docker-compose.externo.yml`, `test_no_outbound` y `test_network` ajustados (`5f8bad29` 2026-10-16, `13193723` 2026-10-15, `3ce8e5d7` 2026-10-15, `9daaa732` 2026-10-15)
- ✓ T-290 · Puerta de filtrado, libro de gasto y registro: `guard.py` (lista permitida, exclusiones, huellas), `ledger.py` (hecho por pedido, tope por caso y por mes, reuso por huella, freno al doble) y `gasto_externo` con `--verificar-filtro`; hoja de compliance inventada para las pruebas. Umbral 19 y 21 con el doble: 0 pedidos con texto de la hoja; el lote que pasa el tope no sale (`2ed9665a` 2026-10-16, `314e0728` 2026-10-16, `7f227a00` 2026-10-16, `de0012c9` 2026-10-16, `f7f0af60` 2026-10-16, `4600614c` 2026-10-16, `46b354c8` 2026-10-16, `2c5e89de` 2026-10-16, `25363f69` 2026-10-16, `f43db2ce` 2026-10-16, `73ff52b0` 2026-10-16, `d4d02fe5` 2026-10-16)
- ✓ T-291 · Matriz con modelo externo: `matriz-externa-v1`, `proposal/external.py` con el contrato de la etapa local, enchufe en `run.py` con vuelta a lo local si falla, clave `externo` en el registro de la propuesta y `medir_matriz --externo matriz`; probada con el doble y el caso chico (`893d8e63` 2026-10-16, `ee1a4bed` 2026-10-16, `b82a3f6e` 2026-10-16, `922dd2ca` 2026-10-16, `7e665e0f` 2026-10-16, `7bc99653` 2026-10-16)
- ✓ T-292 · Prueba de humo con el proveedor real (caso chico): matriz externa en modo directo con la hoja de compliance inventada cargada; registro completo, `gasto_externo --verificar-filtro` en 0 y gasto ≤ 0,10 USD
- ✓ T-293 · Medición del paso 3, ronda 1 (ajuste): propuesta externa de 00, 01, 02 y 06 contra la local simplificada de T-286. Umbral 16 (puerta): lista presente y firmes con pareja no peores en cada caso y 0 pedazos; gasto ≈ 1,20 USD
- ✓ T-294 · Ajuste único de la matriz externa (`matriz-externa-v2` y parámetros) con todos los hallazgos de T-293; se cierra sin cambios si T-293 cumple todo (`5bd83906` 2026-10-16, `f24cd74c` 2026-10-16, `c78a6c02` 2026-10-16, `e286ddba` 2026-10-16, `58270863` 2026-10-16, `d0d109f1` 2026-10-16, `9255cee5` 2026-10-16, `55aa44e3` 2026-10-16)
- ✓ T-295 · Re-medición del paso 3, ronda 2 (ajuste): lo que cambió T-294. Mismo umbral 16; si no lo pasa, el externo no pasa a aceptación y queda local
- ✓ T-296 · Medición final del paso 3 (aceptación, una sola corrida): matriz local simplificada y externa de 03, 04 y 05, mismo commit y listas congeladas. Umbrales 13 a 15: el externo sube al menos 5 puntos en lista presente en al menos 2 de 3 sin bajar en ninguno, firmes con pareja no bajan, 0 pedazos; si no, queda local. Se cierra sin correr si T-295 no pasó la puerta
- ✓ T-297 · Segunda comparación con `claude-opus-5-5`, solo si Sonnet no pasó el umbral 13 o 14 y la etapa pasó la puerta 16: misma instrucción, solo la etapa que falló, una vez; se cierra sin correr si no corresponde
- ✓ T-298 · Cierre del paso 3: ADR-0072 (matriz: local o externa, y por qué) con las cifras, gasto real por etapa, registro del paso y pull request `016-integracion` → `main`
- ✓ T-299 · Verificador externo de citas: `verifier.py`, `verificador-v1`, enchufe en `evaluate_offer` después del contraste y de las reglas y antes de la pregunta, solo sobre «cumple» o «no cumple» con cita, nunca de «no determinado» a «cumple», clave `externo` y `facts["verificador"]`, y la pasada sobre una evaluación guardada para medir; probado con el doble y el caso chico (`da3d49d7` 2026-10-16, `aa2f3090` 2026-10-16, `9ee42ad2` 2026-10-16, `ab2637f7` 2026-10-16)
- ✓ T-301 · Medición del paso 4, ronda 1 (ajuste, sin GPU): humo del verificador con el caso chico y después el verificador sobre las evaluaciones guardadas de T-286 del caso-00 y del caso de ajuste con verdad. Umbral 17 como puerta: 0 «cumple» sin fundamento, preguntas conformes 100 %, exactas no bajan, erradas no suben, todo «no determinado» nuevo viene de una celda errada; gasto ≈ 0,60 USD
- ✓ T-302 · Ajuste único del verificador (`verificador-v2` y parámetros) con todos los hallazgos de T-301; se cierra sin cambios si cumple todo (`f7b804d7` 2026-10-17, `5cd72f2e` 2026-10-17, `93909460` 2026-10-17, `261d546a` 2026-10-17, `08e31537` 2026-10-17, `4051c00d` 2026-10-17)
- ✓ T-303 · Re-medición del paso 4, ronda 2 (ajuste, sin GPU): lo que cambió T-302. Mismo umbral 17 como puerta
- ✓ T-419 · Se retira la regla de huellas (8 palabras) de la puerta de filtrado externa; el resto de la puerta no cambia (ADR-0097, decisión del responsable del 2026-12-08) (`539d8171` 2026-12-08, `735fbd54` 2026-12-08, `28262df1` 2026-12-08)

### Mapa de tareas

```mermaid
flowchart TD
  T270["✓ T-270 · Entorno del clon: docker-compose.clon.yml y…"]:::done
  T271["✓ T-271 · Formato de la verdad celda por celda y su c…"]:::done
  T272["○ T-272 · Cargar al clon las ofertas, los datos del P…"]:::todo
  T273["○ T-273 · Verdad celda por celda del caso de ajuste:…"]:::todo
  T274["○ T-274 · Verdad celda por celda del primer caso de a…"]:::todo
  T275["○ T-275 · Verdad celda por celda del segundo caso de…"]:::todo
  T276["○ T-276 · Cierre del paso 1: documento de revisión po…"]:::todo
  T277["✓ T-277 · Reglas a tres salidas: toda celda lleva su…"]:::done
  T278["✓ T-278 · Pruebas de las instrucciones y tabla de dec…"]:::done
  T279["✓ T-279 · Instrucciones de la matriz, parte 1: bloque…"]:::done
  T280["✓ T-280 · Instrucciones de la matriz, parte 2: filtro…"]:::done
  T281["✓ T-281 · Instrucciones de la evaluación: evaluación,…"]:::done
  T282["✓ T-282 · Instrucciones auxiliares: visión, ficha, fi…"]:::done
  T283["✓ T-283 · Medición del paso 2, ronda 1 (matrices y ca…"]:::done
  T284["○ T-284 · Medición del paso 2, ronda 1 (evaluación co…"]:::todo
  T285["✓ T-285 · Ajuste único del paso 2: todos los hallazgo…"]:::done
  T286["✓ T-286 · Re-medición del paso 2, ronda 2: solo lo qu…"]:::done
  T287["✓ T-287 · Cierre de los pasos 1 y 2: ADR-0071 (result…"]:::done
  T288["✓ T-288 · Esquema y configuración del uso externo: ti…"]:::done
  T289["✓ T-289 · Cliente de la API externa, su doble y la sa…"]:::done
  T290["✓ T-290 · Puerta de filtrado, libro de gasto y regist…"]:::done
  T291["✓ T-291 · Matriz con modelo externo: matriz-externa-v…"]:::done
  T292["✓ T-292 · Prueba de humo con el proveedor real (caso…"]:::done
  T293["✓ T-293 · Medición del paso 3, ronda 1 (ajuste): prop…"]:::done
  T294["✓ T-294 · Ajuste único de la matriz externa (matriz-e…"]:::done
  T295["✓ T-295 · Re-medición del paso 3, ronda 2 (ajuste): l…"]:::done
  T296["✓ T-296 · Medición final del paso 3 (aceptación, una…"]:::done
  T297["✓ T-297 · Segunda comparación con claude-opus-5-5, so…"]:::done
  T298["✓ T-298 · Cierre del paso 3: ADR-0072 (matriz: local…"]:::done
  T299["✓ T-299 · Verificador externo de citas: verifier.py,…"]:::done
  T300["◐ T-300 · Línea «Etapas fuera del equipo» en la panta…"]:::review
  T301["✓ T-301 · Medición del paso 4, ronda 1 (ajuste, sin G…"]:::done
  T302["✓ T-302 · Ajuste único del verificador (verificador-v…"]:::done
  T303["✓ T-303 · Re-medición del paso 4, ronda 2 (ajuste, si…"]:::done
  T304["✕ T-304 · Medición final del paso 4 (aceptación, una…"]:::blocked
  T305["○ T-305 · Segunda comparación del verificador con cla…"]:::todo
  T306["○ T-306 · Cierre del paso 4: ADR-0073 (verificador: c…"]:::todo
  T307["○ T-307 · Verificación transversal con el uso externo…"]:::todo
  T419["✓ T-419 · Se retira la regla de huellas (8 palabras)…"]:::done
  T270 --> T272
  T271 --> T272
  T271 --> T273
  T272 --> T273
  T271 --> T274
  T272 --> T274
  T271 --> T275
  T272 --> T275
  T273 --> T276
  T274 --> T276
  T275 --> T276
  T271 --> T277
  T277 --> T279
  T278 --> T279
  T279 --> T280
  T280 --> T281
  T281 --> T282
  T282 --> T283
  T276 --> T284
  T283 --> T284
  T284 --> T285
  T285 --> T286
  T276 --> T287
  T286 --> T287
  T270 --> T288
  T282 --> T288
  T288 --> T289
  T289 --> T290
  T290 --> T291
  T280 --> T291
  T291 --> T292
  T292 --> T293
  T286 --> T293
  T293 --> T294
  T294 --> T295
  T295 --> T296
  T296 --> T297
  T296 --> T298
  T297 --> T298
  T287 --> T298
  T290 --> T299
  T291 --> T299
  T277 --> T299
  T288 --> T300
  T299 --> T301
  T298 --> T301
  T287 --> T301
  T301 --> T302
  T302 --> T303
  T303 --> T304
  T297 --> T304
  T276 --> T304
  T304 --> T305
  T304 --> T306
  T305 --> T306
  T306 --> T307
  T300 --> T307
  T290 --> T419
  classDef done fill:#1a7f37,stroke:#116329,color:#ffffff
  classDef review fill:#0969da,stroke:#0550ae,color:#ffffff
  classDef active fill:#bf8700,stroke:#7d4e00,color:#ffffff
  classDef blocked fill:#cf222e,stroke:#a40e26,color:#ffffff
  classDef todo fill:#eaeef2,stroke:#8c959f,color:#24292f
```

### Requisitos

| Requisito | Descripción | Tareas | Estado |
|---|---|---|---|
| REQ-118 | Existe verdad celda por celda (cumple, no cumple, no aplica o no determinado, con su fundamento) para al menos tres casos públicos además del caso-00, validada por una persona, dividida en un lote de ajuste y un lote de aceptación que nunca se usa para ajustar | T-271, T-272, T-273, T-274, T-275, T-276 | ▶ en proceso |
| REQ-119 | Cada instrucción al modelo local (matriz, evaluación, contraste, visión, ficha, consulta) contiene solo las definiciones y decisiones vigentes de las specs, sin ejemplos copiados de los casos, con un largo máximo escrito en el plan, y queda registrada con su versión en cada pedido (P6) | T-278, T-279, T-280, T-281, T-282, T-283, T-284, T-285, T-286 | ▶ en proceso |
| REQ-120 | Toda celda de la evaluación termina en una de tres salidas: «cumple» con fundamento, «no cumple» con cita, o «no determinado» con la pregunta a la Comisión o el documento que falta nombrado; ninguna conversión del código deja una celda sin decidir sin decir por qué | T-277, T-283, T-284, T-285, T-286 | ▶ en proceso |
| REQ-121 | El sistema puede usar un modelo externo solo con documentos públicos; ningún pedido externo contiene un documento de tipo hoja de compliance ni un fragmento que provenga de uno, y los requisitos que dependen de esas consultas se evalúan siempre con el modelo local | T-290, T-292, T-299, T-304, T-307, T-419 | ✕ bloqueado |
| REQ-122 | Cada pedido a un modelo externo queda en el registro de auditoría con proveedor, modelo, versión de la instrucción, texto enviado y respuesta; el registro de cada evaluación y de cada matriz dice qué etapas corrieron fuera del equipo; con el uso externo apagado el sistema funciona completo | T-288, T-289, T-290, T-291, T-292, T-299, T-300, T-304, T-307 | ✕ bloqueado |
| REQ-123 | La matriz de cumplimiento se puede proponer con un modelo externo que lee el pliego completo, con las mismas medidas y la misma lista esperada que la local; se adopta por etapa solo si mejora según el ADR-0065 y, en empate, queda la local | T-291, T-292, T-293, T-294, T-295, T-296, T-297 | ✓ cubierto |
| REQ-124 | Una verificación con modelo externo puede revisar cada «cumple» o «no cumple» propuesto por el modelo local: confirma que la cita sostiene la conclusión y propone la redacción de la pregunta; si no la sostiene, la celda pasa a «no determinado» con pregunta; la verificación nunca convierte un «no determinado» en «cumple» | T-299, T-301, T-302, T-303, T-304, T-305 | ✕ bloqueado |
| REQ-125 | Cada paso de la feature (verdad ampliada, simplificación, matriz externa, verificador externo) se mide contra un umbral escrito antes, en la instancia clonada, y se integra solo si lo pasa; la elección local o externa de cada etapa queda en un ADR con su medición | T-270, T-276, T-283, T-284, T-286, T-287, T-293, T-295, T-296, T-298, T-301, T-303, T-304, T-306, T-307 | ✕ bloqueado |

<a id="017"></a>

## 017 · Tableros de primer nivel y estética nueva

**Etapa actual:** 4 de 7 · Desarrollo · [carpeta](../specs/017-tableros-y-estetica)

```mermaid
flowchart LR
  E0["✓ 1. Spec"]:::done --> E1["✓ 2. Plan"]:::done --> E2["✓ 3. Tareas"]:::done --> E3["▶ 4. Desarrollo"]:::active --> E4["○ 5. Verificación"]:::todo --> E5["○ 6. Auditoría"]:::todo --> E6["○ 7. Despliegue"]:::todo
  classDef done fill:#1a7f37,stroke:#116329,color:#ffffff
  classDef review fill:#0969da,stroke:#0550ae,color:#ffffff
  classDef active fill:#bf8700,stroke:#7d4e00,color:#ffffff
  classDef blocked fill:#cf222e,stroke:#a40e26,color:#ffffff
  classDef todo fill:#eaeef2,stroke:#8c959f,color:#24292f
```

### Qué falta

- **Próximo paso:** Desarrollar: 6 tareas sin terminar.
- ○ T-316 · Medición del corte vertical: contraste, 2 s, 0,4 s y revisión visual en Edge, sin código (pendiente)
- ○ T-317 · Correcciones de la medición del corte vertical, en una sola tarea y con re-medición de lo que cambió (se cierra sin cambios si no hay hallazgos) (pendiente)
- ○ T-331 · Cierre técnico: quitar alias y colores sueltos, retirar Barlow y la marca vieja, guía visual final y test final de tokens y de anclas (pendiente)
- ○ T-332 · Runbook de despliegue `entorno.md`: reconstrucción de la imagen y migración con respaldo (pendiente)
- ○ T-333 · Medición final: 2 s con el procedimiento real del piloto y revisión visual de las cinco secciones en los dos temas, sin código (pendiente)
- ○ T-334 · Correcciones de la medición final, en una sola tarea (se cierra sin cambios si no hay hallazgos) (pendiente)

### Qué se hizo

- Etapas completas: Spec, Plan, Tareas.
- ✓ T-308 · Esquema y perfil: `User.theme`, tabla `Photo` con sus restricciones, migración reversible, `photos.py` con `pick_for` (por ahora solo la foto de la casa), foto de la casa con sus créditos y `.gitignore` (`242b7200` 2026-10-21, `86c5e6b1` 2026-10-21)
- ✓ T-309 · Tokens de los dos temas con alias de los viejos, estilos de `evaluon.css`, `recorrido.css` y `punto.css` en los dos temas, guía visual, test de contraste y test de direcciones externas (`229ec134` 2026-10-21, `ce185e9f` 2026-10-21, `a1a4b6f4` 2026-10-21, `809c018f` 2026-10-21, `1ed9a535` 2026-10-21, `67ba5a3a` 2026-10-21)
- ✓ T-310 · Tipografía Hanken Grotesk alojada con su licencia y los cuatro SVG de la marca 017 en `static/marca/` (`e38cf0bb` 2026-10-21, `c47e5449` 2026-10-21, `01b8cff5` 2026-10-21)
- ✓ T-311 · Tema en `base.html`, encabezado único (logotipo por tema, camino, pestañas en píldora con contador, selector, menú de usuario), vista del tema, pase de hoja, ingreso con el logotipo nuevo y retiro de los SVG viejos (`57f1ee36` 2026-10-22, `66db1aab` 2026-10-22, `cb40d3f0` 2026-10-22, `bd0f8875` 2026-10-21, `4e6c03c3` 2026-10-21, `4272e2e0` 2026-10-21)
- ✓ T-312 · Línea «Hay · Falta», portada que redirige al primer panel y vista mínima del indicador de avance (`69118d8a` 2026-10-22, `c44e7758` 2026-10-22, `006c9069` 2026-10-22, `00d9d466` 2026-10-22, `5d024457` 2026-10-22)
- ✓ T-313 · Componente de tablero: contrato `Tile`, mosaico, cuadrícula, detalle desplegable (`tablero.js` y `tablero.css`) y cuerpo común de las secciones (`cf5440ca` 2026-10-21, `cfd68343` 2026-10-21, `99b90711` 2026-10-21, `0bad2d9a` 2026-10-21)
- ✓ T-314 · Siete gráficos SVG y orden económico (`charts.py`, `economico.py`, plantillas de gráficos) (`1bf0668f` 2026-10-21, `86ac80e3` 2026-10-21, `a4fd7d8c` 2026-10-21, `7796df8f` 2026-10-21)
- ✓ T-315 · Tablero de Ofertas con el detalle «Ofertas del acta» y el orden económico (corte vertical) (`e68664fe` 2026-10-22, `8ab1acf2` 2026-10-22, `850beb43` 2026-10-22, `dd2853a3` 2026-10-22)
- ✓ T-318 · Pendientes con acción a mano: `Item.why/open/post`, `_pendientes.html` y dictamen del Portal en Evaluación (`eeec5186` 2026-10-22, `2d5286f5` 2026-10-22)
- ✓ T-319 · Fotos: normalización por histograma, subida con sus límites y elección al azar sin repetir (`fc956b77` 2026-10-21, `7bd10e78` 2026-10-21, `a045d1fe` 2026-10-21, `24ae4b7d` 2026-10-21, `b7f99602` 2026-10-21, `81d7276c` 2026-10-21, `ed1a9eb2` 2026-10-21)
- ✓ T-320 · Mis fotos: página del perfil, quitar, servido privado y enlace en el menú de usuario (`b12a2f49` 2026-10-22, `d7fb5c4a` 2026-10-22, `b876ee37` 2026-10-22, `d1f3752f` 2026-10-22)
- ✓ T-321 · Primer panel: foto de fondo, datos principales, pendiente general, avance y mosaicos que enlazan a Evaluación (`651a4576` 2026-10-22, `32303341` 2026-10-22, `0cd5cdf8` 2026-10-22)
- ✓ T-322 · Primer panel: orden económico, plazos importantes y vencimiento del mantenimiento (`181b01d8` 2026-10-22, `b5deec93` 2026-10-22)
- ✓ T-323 · Mosaicos de la sección Procedimiento: Datos, Portal de Compras y Alta desde el pliego (`ce78333a` 2026-10-22, `69200c43` 2026-10-22, `ae1058e2` 2026-10-22, `d2a08923` 2026-10-22)
- ✓ T-324 · Listado de procedimientos, alta y borrador del pliego con la estética nueva (`f8f84596` 2026-10-21, `8ab899e6` 2026-10-21)
- ✓ T-325 · Tablero de Pliego y matriz (`5fc2ba99` 2026-10-22, `503ce025` 2026-10-22, `44204af1` 2026-10-22)
- ✓ T-326 · Resto del tablero de Ofertas: hojas de compliance, documentación, circulares y fichas (`9cf7f3dd` 2026-10-22, `59549e69` 2026-10-22, `6435a384` 2026-10-22, `d903f78f` 2026-10-22)
- ✓ T-327 · Tablero de Evaluación, parte 1: resultado por oferta, no cumple, no determinado y cumplimiento por tipo (`9bf87768` 2026-10-22, `d9b37495` 2026-10-22, `0c911f27` 2026-10-22)
- ✓ T-328 · Tablero de Evaluación, parte 2: informe técnico, dictamen, descartes, preguntas y exportar (`2ec135f4` 2026-10-22, `b7d78358` 2026-10-22, `dcc49ed6` 2026-10-22)
- ✓ T-329 · Tablero de Normativas y página general de normativas (`d9f584c1` 2026-10-22, `c846e4dc` 2026-10-22, `45e47454` 2026-10-22, `80de5ef3` 2026-10-22)
- ✓ T-330 · Avance de procesos largos: porcentaje global, panel de avance e indicador del encabezado con la estética nueva (`85b4c5a8` 2026-10-22, `112bcaa8` 2026-10-22, `c0e25557` 2026-10-22)
- ✓ T-335 · Ajuste de integración de la 017 para la demo: `#seccion-detalle` siempre, consultas de Ofertas, fotos truncadas rechazadas aunque `weasyprint` cambie Pillow, trato de usted, aviso de cada acción en su detalle, singulares, «Sin resultado», `why` (`522a4640` 2026-10-22, `16f130fe` 2026-10-22, `2575c35c` 2026-10-22, `d403d7f3` 2026-10-22, `65f68bf2` 2026-10-22, `d3e78d6f` 2026-10-22, `d536374d` 2026-10-22, `5c8376a5` 2026-10-22, `a81af181` 2026-10-22, `2db36456` 2026-10-22, `a2cb6ee1` 2026-10-22)
- ✓ T-336 · Correcciones del recorrido en 8000: anillo sin pedido, «Venció» en plazos, «Falta:» siempre, documentos propios en Ofertas (`3bbc8bb8` 2026-10-22, `eebb94c8` 2026-10-22, `f0d574bf` 2026-10-22, `aaae3462` 2026-10-22, `a7acd482` 2026-10-22)
- ✓ T-337 · Cuadros de indicadores arriba y detalle debajo en todas las secciones y el primer panel («Qué hay y qué falta», «Pendientes de decidir» con la cuenta por grupo, «Sugerencias del sistema»); pedido del responsable del 2026-10-22 (`4c203cdc` 2026-10-22, `f65b41bc` 2026-10-22)
- ✓ T-338 · Pliego y matriz más claros: Hay/Falta coherente, cumplimiento desglosado, renglones técnicos con su bien y cláusulas comunes una sola vez (`22894830` 2026-10-22, `1ff8ca1c` 2026-10-22)
- ✓ T-339 · Renglones técnicos de Evaluación sin repetir (mismo criterio que T-338) (`e0da1c78` 2026-10-22)
- ✓ T-510 · El efecto de hoja queda solo después del ingreso; entre pantallas el cambio es directo (pedido del responsable del 2026-12-14) (`84a1043c` 2026-12-14)

### Mapa de tareas

```mermaid
flowchart TD
  T308["✓ T-308 · Esquema y perfil: User.theme, tabla Photo c…"]:::done
  T309["✓ T-309 · Tokens de los dos temas con alias de los vi…"]:::done
  T310["✓ T-310 · Tipografía Hanken Grotesk alojada con su li…"]:::done
  T311["✓ T-311 · Tema en base.html, encabezado único (logoti…"]:::done
  T312["✓ T-312 · Línea «Hay · Falta», portada que redirige a…"]:::done
  T313["✓ T-313 · Componente de tablero: contrato Tile, mosai…"]:::done
  T314["✓ T-314 · Siete gráficos SVG y orden económico (chart…"]:::done
  T315["✓ T-315 · Tablero de Ofertas con el detalle «Ofertas…"]:::done
  T316["○ T-316 · Medición del corte vertical: contraste, 2 s…"]:::todo
  T317["○ T-317 · Correcciones de la medición del corte verti…"]:::todo
  T318["✓ T-318 · Pendientes con acción a mano: Item.why/open…"]:::done
  T319["✓ T-319 · Fotos: normalización por histograma, subida…"]:::done
  T320["✓ T-320 · Mis fotos: página del perfil, quitar, servi…"]:::done
  T321["✓ T-321 · Primer panel: foto de fondo, datos principa…"]:::done
  T322["✓ T-322 · Primer panel: orden económico, plazos impor…"]:::done
  T323["✓ T-323 · Mosaicos de la sección Procedimiento: Datos…"]:::done
  T324["✓ T-324 · Listado de procedimientos, alta y borrador…"]:::done
  T325["✓ T-325 · Tablero de Pliego y matriz"]:::done
  T326["✓ T-326 · Resto del tablero de Ofertas: hojas de comp…"]:::done
  T327["✓ T-327 · Tablero de Evaluación, parte 1: resultado p…"]:::done
  T328["✓ T-328 · Tablero de Evaluación, parte 2: informe téc…"]:::done
  T329["✓ T-329 · Tablero de Normativas y página general de n…"]:::done
  T330["✓ T-330 · Avance de procesos largos: porcentaje globa…"]:::done
  T331["○ T-331 · Cierre técnico: quitar alias y colores suel…"]:::todo
  T332["○ T-332 · Runbook de despliegue entorno.md: reconstru…"]:::todo
  T333["○ T-333 · Medición final: 2 s con el procedimiento re…"]:::todo
  T334["○ T-334 · Correcciones de la medición final, en una s…"]:::todo
  T335["✓ T-335 · Ajuste de integración de la 017 para la dem…"]:::done
  T336["✓ T-336 · Correcciones del recorrido en 8000: anillo…"]:::done
  T337["✓ T-337 · Cuadros de indicadores arriba y detalle deb…"]:::done
  T338["✓ T-338 · Pliego y matriz más claros: Hay/Falta coher…"]:::done
  T339["✓ T-339 · Renglones técnicos de Evaluación sin repeti…"]:::done
  T510["✓ T-510 · El efecto de hoja queda solo después del in…"]:::done
  T308 --> T311
  T309 --> T311
  T310 --> T311
  T311 --> T312
  T312 --> T313
  T309 --> T314
  T313 --> T315
  T314 --> T315
  T315 --> T316
  T316 --> T317
  T317 --> T318
  T308 --> T319
  T311 --> T320
  T319 --> T320
  T317 --> T321
  T318 --> T321
  T320 --> T321
  T321 --> T322
  T317 --> T323
  T318 --> T323
  T317 --> T324
  T317 --> T325
  T317 --> T326
  T317 --> T327
  T318 --> T327
  T317 --> T328
  T318 --> T328
  T317 --> T329
  T317 --> T330
  T320 --> T331
  T322 --> T331
  T323 --> T331
  T324 --> T331
  T325 --> T331
  T326 --> T331
  T327 --> T331
  T328 --> T331
  T329 --> T331
  T330 --> T331
  T320 --> T332
  T322 --> T332
  T323 --> T332
  T324 --> T332
  T325 --> T332
  T326 --> T332
  T327 --> T332
  T328 --> T332
  T329 --> T332
  T330 --> T332
  T331 --> T333
  T332 --> T333
  T333 --> T334
  T311 --> T335
  T330 --> T335
  T335 --> T336
  T336 --> T337
  T336 --> T338
  T338 --> T339
  T311 --> T510
  classDef done fill:#1a7f37,stroke:#116329,color:#ffffff
  classDef review fill:#0969da,stroke:#0550ae,color:#ffffff
  classDef active fill:#bf8700,stroke:#7d4e00,color:#ffffff
  classDef blocked fill:#cf222e,stroke:#a40e26,color:#ffffff
  classDef todo fill:#eaeef2,stroke:#8c959f,color:#24292f
```

### Requisitos

| Requisito | Descripción | Tareas | Estado |
|---|---|---|---|
| REQ-126 | Cada una de las cinco secciones abre con un tablero de primer nivel: mosaicos con información agregada (cifras grandes y gráficos), cada uno con un detalle. | T-313, T-314, T-315, T-316, T-317, T-323, T-325, T-326, T-327, T-328, T-329, T-333, T-334, T-335, T-337, T-338, T-339 | ▶ en proceso |
| REQ-127 | Al tocar un mosaico, su detalle se despliega debajo de la fila del mosaico, en la misma pantalla; al tocarlo de nuevo se pliega. Solo un detalle abierto a la vez. | T-313, T-315, T-316, T-317, T-335 | ▶ en proceso |
| REQ-128 | El primer panel (sección Procedimiento) es el ingreso a lo importante del procedimiento: sus datos principales (objeto, número, expediente, fecha de autorización, cantidad de ofertas, la oferta más alta y la más baja, avance, días hasta el vencimiento del mantenimiento y cantidad de pendientes), el pendiente general, el orden económico de las ofertas y los plazos importantes. La normativa no aparece en el primer panel: actúa como soporte estático y se consulta en su sección. Es el ingreso de un procedimiento, no una portada de todos los procedimientos. | T-312, T-321, T-322 | ✓ cubierto |
| REQ-129 | Hay un pendiente general en el primer panel, con todo lo que falta hacer en las cinco secciones, y un pendiente propio en cada sección. Cada pendiente dice qué falta, por qué importa, en qué sección está y tiene su acción a mano (aprobar, tomar del Portal, subir, responder, decidir). | T-318, T-321, T-323, T-325, T-326, T-328, T-329, T-335, T-337 | ✓ cubierto |
| REQ-130 | El orden económico muestra las ofertas de menor a mayor total, con la oferta más alta y la más baja como indicadores, y cuánto se aparta cada una de la más baja. No se usa monto estimado. Si todavía no se cargaron las ofertas, el cuadro muestra el día de la apertura y un indicador de pendiente. | T-314, T-315, T-322 | ✓ cubierto |
| REQ-131 | Los plazos importantes muestran al menos la apertura, el día de hoy, el vencimiento del mantenimiento de las ofertas y el dictamen de la Comisión, con lo que ya pasó, lo de hoy y lo que viene. | T-322, T-336 | ✓ cubierto |
| REQ-132 | Siempre se sabe el camino: un recorrido arriba (Procedimientos › procedimiento › sección) y, en cada sección, una línea con qué hay y qué falta completar. Las pestañas muestran cuántos pendientes tiene cada sección. | T-311, T-312, T-321, T-324, T-335, T-336, T-337, T-338 | ✓ cubierto |
| REQ-133 | La estética sigue el modelo 2 de la ronda 3: negro, grises y blanco, verde lima solo para resaltar, cifras grandes, gráficos en colores levemente desaturados y pestañas en píldora. Los estados de cumplimiento siguen siendo íconos de color con forma propia y el nombre al pasar el mouse (guía visual, decisión del 2026-10-07). | T-309, T-310, T-311, T-316, T-317, T-324, T-331, T-333, T-334 | ▶ en proceso |
| REQ-134 | Un selector chico en el encabezado pasa la pantalla a negro (modelo 3) o a gris y blanco (modelo 1). La elección queda guardada en el perfil del usuario y vale en cualquier equipo. El tema de inicio es gris y blanco. | T-308, T-311, T-332 | ▶ en proceso |
| REQ-135 | La foto aparece solo en el primer panel, como fondo muy suave, casi etéreo, pero que se note, detrás de los datos principales del procedimiento. Ocupa a lo sumo el 60 % del ancho que ocupaba en el modelo 2 (un 40 % menos) y se funde con el fondo del panel. | T-321 | ✓ cubierto |
| REQ-136 | Cada usuario tiene en su perfil «Mis fotos»: sube, ve y quita hasta 10 fotos. Si no tiene fotos propias, se muestra la foto de la casa. Las fotos quedan en el equipo, las ve solo su dueño y nunca van al repositorio ni a un servicio externo. | T-308, T-319, T-320, T-332, T-335 | ▶ en proceso |
| REQ-137 | Al subir una foto, el sistema la ajusta para que todas tengan el mismo tono, saturación, temperatura, brillo y contraste: todas quedan en blanco y negro, con el mismo brillo medio y el mismo contraste que la foto de la casa. | T-319 | ✓ cubierto |
| REQ-138 | La foto se elige al azar entre las del usuario y cambia solo al cambiar de pantalla, nunca mientras se está en ella. Entra con una animación sutil. | T-308, T-319, T-321 | ✓ cubierto |
| REQ-139 | Al entrar, la pantalla de ingreso pasa a la primera pantalla con efecto de hoja que gira; entre las demás pantallas el cambio es directo, sin efecto (pedido del responsable del 2026-12-14, T-510; antes el efecto estaba en todo cambio de sección). Con «reducir movimiento» activado en el equipo, el paso es un fundido corto. | T-311, T-316, T-333, T-510 | ▶ en proceso |
| REQ-140 | Mientras corre un proceso largo (evaluar ofertas, proponer la matriz, leer un documento, explorar el Portal), se ve su avance con la estética nueva: porcentaje, dónde va (por ejemplo, oferta 2 de 3, requisito 14 de 23) y los últimos pasos en lenguaje llano, en el primer panel y como indicador chico en el encabezado de todas las secciones. | T-312, T-330, T-336 | ✓ cubierto |
| REQ-141 | Los tableros muestran solo datos que el sistema tiene; lo que todavía no existe se muestra como «falta» o «pendiente», nunca con un valor inventado. Toda propuesta del sistema sigue mostrando su fundamento (P3). | T-313, T-314, T-315, T-318, T-322, T-323, T-325, T-326, T-327, T-328, T-329, T-335, T-336 | ✓ cubierto |
| REQ-142 | La marca sigue siendo el logotipo «EVALU ON» y el isotipo «E + on» aprobados el 2026-10-13, con la misma forma, el efecto vidrio y el halo, recoloreados a la estética nueva: en el tema gris y blanco, la placa EVALU en negro y la de ON en verde lima; en el tema negro, la placa EVALU en gris y la de ON en verde lima. El encabezado muestra la versión del tema elegido y la pestaña del navegador lleva el isotipo. Archivos: `docs/diseno/marca/017/`. | T-310, T-311, T-331 | ▶ en proceso |

<a id="018"></a>

## 018 · El proceso a la vista

**Etapa actual:** Terminada (1 dudas abiertas) · [carpeta](../specs/018-proceso-a-la-vista)

```mermaid
flowchart LR
  E0["✓ 1. Spec"]:::done --> E1["✓ 2. Plan"]:::done --> E2["✓ 3. Tareas"]:::done --> E3["✓ 4. Desarrollo"]:::done --> E4["✓ 5. Verificación"]:::done --> E5["✓ 6. Auditoría"]:::done --> E6["✓ 7. Despliegue"]:::done
  classDef done fill:#1a7f37,stroke:#116329,color:#ffffff
  classDef review fill:#0969da,stroke:#0550ae,color:#ffffff
  classDef active fill:#bf8700,stroke:#7d4e00,color:#ffffff
  classDef blocked fill:#cf222e,stroke:#a40e26,color:#ffffff
  classDef todo fill:#eaeef2,stroke:#8c959f,color:#24292f
```

### Qué falta

- **Próximo paso:** Feature terminada.

### Qué se hizo

- Etapas completas: Spec, Plan, Tareas, Desarrollo, Verificación, Auditoría, Despliegue.
- ✓ T-340 · Armar los fixtures de los tres procedimientos de la tabla con el caso chico (`9faa3726` 2026-11-17)
- ✓ T-341 · Escribir la tabla de 21 estados como test, antes del cálculo (`a8cd09bd` 2026-11-17, `24c1ed15` 2026-11-17)
- ✓ T-342 · Preparar el cálculo sin cambiar comportamiento (origen de renglones, cuentas públicas, dictamen cargado, guarda de esquema) (`3e720175` 2026-11-17, `6fa0663b` 2026-11-17)
- ✓ T-343 · Crear los tipos y nombres de los siete pasos y la marca de vencimientos (`547f8bc6` 2026-11-17)
- ✓ T-344 · Calcular las acciones: pendientes, cierres, faltantes, orden y corte de 6 (`5735e679` 2026-11-18, `5179f1b3` 2026-11-17)
- ✓ T-345 · Calcular el estado de los pasos 1 a 3 y armar `proceso_de` (`dbdd7ae1` 2026-11-18)
- ✓ T-346 · Calcular los pasos 4 a 7, datos, resúmenes y advertencias; pasar 21 de 21 (`04c01e18` 2026-11-18)
- ✓ T-347 · Definir los tokens de «Vence hoy» y «Vencido» y la hoja `proceso.css` (`4fab4860` 2026-11-17, `52812de9` 2026-11-17)
- ✓ T-348 · Dibujar la portada: acciones, lista de pasos, advertencias e «Indicadores» (`be11f91f` 2026-11-18, `18d50b4b` 2026-11-18)
- ✓ T-349 · Escribir la geometría constante del mapa y los hitos de la línea de plazos (`53b7445e` 2026-11-17)
- ✓ T-350 · Dibujar el mapa del proceso, la línea de plazos y el selector Mapa / Lista (`a6e935d0` 2026-11-18, `f7cc7355` 2026-11-18)
- ✓ T-351 · Extraer el panel del par para reutilizarlo y aceptar `desde=cuadro` (`ed1d1d51` 2026-11-18, `8dd73e97` 2026-11-17)
- ✓ T-352 · Dibujar el cuadro de cumplimiento con el panel lado a lado (`d902f407` 2026-11-18, `3fbb0eff` 2026-11-18)
- ✓ T-353 · Llevar pasos y acciones al lugar donde se resuelven (cuadro incluido) (`109d5de5` 2026-11-18)
- ✓ T-354 · Medir el corte vertical con el caso chico y revisar con el Coordinador
- ✓ T-355 · Agregar filtros, grupos resumidos y «Siguiente a decidir» al cuadro (`4c8d73dd` 2026-11-18)
- ✓ T-356 · Separar abiertos y terminados con dos consultas (`e9f29989` 2026-11-18)
- ✓ T-357 · Reemplazar la entrada y la lista «Expedientes» por el inicio (`9819b2e4` 2026-11-18)
- ✓ T-358 · Unificar el vocabulario en pantalla (`d4e5aaca` 2026-11-18, `0fd7f037` 2026-11-18)
- ✓ T-359 · Cierre técnico: guía visual y glosario (`b6e0dad2` 2026-11-18)
- ✓ T-360 · Medición final con el procedimiento del piloto y revisión visual
- ✓ T-361 · Corregir los hallazgos de la medición final (condicional) (`1a18e099` 2026-11-18, `584b952c` 2026-11-18, `dbd4967e` 2026-11-18, `55880748` 2026-11-18, `1796cb31` 2026-11-18, `3598dec3` 2026-11-18)
- ✓ T-362 · Corregir los hallazgos del corte vertical en el cuadro y en Indicadores (`ffdf004c` 2026-11-18)
- ✓ T-363 · Rehacer las tarjetas del mapa: más anchas, tareas sin recorte y alto según el contenido (`8f440574` 2026-11-18, `6c987481` 2026-11-18, `e5e9ec37` 2026-11-18, `a7e941ad` 2026-11-18)

### Mapa de tareas

```mermaid
flowchart TD
  T340["✓ T-340 · Armar los fixtures de los tres procedimient…"]:::done
  T341["✓ T-341 · Escribir la tabla de 21 estados como test,…"]:::done
  T342["✓ T-342 · Preparar el cálculo sin cambiar comportamie…"]:::done
  T343["✓ T-343 · Crear los tipos y nombres de los siete paso…"]:::done
  T344["✓ T-344 · Calcular las acciones: pendientes, cierres,…"]:::done
  T345["✓ T-345 · Calcular el estado de los pasos 1 a 3 y arm…"]:::done
  T346["✓ T-346 · Calcular los pasos 4 a 7, datos, resúmenes…"]:::done
  T347["✓ T-347 · Definir los tokens de «Vence hoy» y «Vencid…"]:::done
  T348["✓ T-348 · Dibujar la portada: acciones, lista de paso…"]:::done
  T349["✓ T-349 · Escribir la geometría constante del mapa y…"]:::done
  T350["✓ T-350 · Dibujar el mapa del proceso, la línea de pl…"]:::done
  T351["✓ T-351 · Extraer el panel del par para reutilizarlo…"]:::done
  T352["✓ T-352 · Dibujar el cuadro de cumplimiento con el pa…"]:::done
  T353["✓ T-353 · Llevar pasos y acciones al lugar donde se r…"]:::done
  T354["✓ T-354 · Medir el corte vertical con el caso chico y…"]:::done
  T355["✓ T-355 · Agregar filtros, grupos resumidos y «Siguie…"]:::done
  T356["✓ T-356 · Separar abiertos y terminados con dos consu…"]:::done
  T357["✓ T-357 · Reemplazar la entrada y la lista «Expedient…"]:::done
  T358["✓ T-358 · Unificar el vocabulario en pantalla"]:::done
  T359["✓ T-359 · Cierre técnico: guía visual y glosario"]:::done
  T360["✓ T-360 · Medición final con el procedimiento del pil…"]:::done
  T361["✓ T-361 · Corregir los hallazgos de la medición final…"]:::done
  T362["✓ T-362 · Corregir los hallazgos del corte vertical e…"]:::done
  T363["✓ T-363 · Rehacer las tarjetas del mapa: más anchas,…"]:::done
  T340 --> T341
  T340 --> T344
  T342 --> T344
  T343 --> T344
  T342 --> T345
  T343 --> T345
  T344 --> T345
  T341 --> T346
  T345 --> T346
  T346 --> T348
  T347 --> T348
  T347 --> T350
  T348 --> T350
  T349 --> T350
  T343 --> T352
  T351 --> T352
  T348 --> T353
  T352 --> T353
  T350 --> T354
  T353 --> T354
  T354 --> T355
  T354 --> T356
  T348 --> T357
  T356 --> T357
  T355 --> T358
  T357 --> T358
  T358 --> T359
  T359 --> T360
  T360 --> T361
  T354 --> T362
  T354 --> T363
  classDef done fill:#1a7f37,stroke:#116329,color:#ffffff
  classDef review fill:#0969da,stroke:#0550ae,color:#ffffff
  classDef active fill:#bf8700,stroke:#7d4e00,color:#ffffff
  classDef blocked fill:#cf222e,stroke:#a40e26,color:#ffffff
  classDef todo fill:#eaeef2,stroke:#8c959f,color:#24292f
```

### Requisitos

| Requisito | Descripción | Tareas | Estado |
|---|---|---|---|
| REQ-143 | El proceso de un procedimiento se muestra en siete pasos, siempre con estos nombres y en este orden de lectura: 1 Carga de pliego, 2 Matriz de requisitos de pliego, 3 Recepción de ofertas, 4 Cumplimiento de ofertas (matriz), 5 Comparación de ofertas, 6 Evaluación Comisión, 7 Dictamen. El número da el orden de lectura, no un orden obligatorio de trabajo. | T-341, T-343, T-346, T-348, T-352, T-357, T-360 | ✓ cubierto |
| REQ-144 | Cada paso tiene su propio estado, independiente del de los demás: «Hecho», «En curso», «Todavía no» o «Con error». Varios pasos pueden estar en curso a la vez. No existe un «paso actual» del procedimiento. | T-340, T-341, T-345, T-346, T-348, T-354 | ✓ cubierto |
| REQ-145 | El estado de cada paso se calcula con los datos que el sistema ya tiene; no se guarda una fase del procedimiento ni se pide a nadie que la marque. Un paso «Hecho» vuelve a «En curso» cuando aparece algo nuevo que le corresponde (por ejemplo, una circular modificatoria o un documento agregado a una oferta). | T-340, T-342, T-345, T-346 | ✓ cubierto |
| REQ-146 | La portada de un procedimiento muestra, en este orden: el mapa del proceso (REQ-158); la lista «Qué se puede hacer ahora»; y los siete pasos, cada uno con un resumen de una línea de lo que ya hay y, si está en curso, lo que le falta con su acción a mano. Los faltantes menores (un dato o un documento opcional que falta completar, como el número de expediente o una hoja de compliance) no cambian el estado del paso: un paso «Hecho» con faltantes muestra el aviso «N advertencias» con su detalle. | T-344, T-346, T-348, T-350, T-354, T-363 | ✓ cubierto |
| REQ-147 | «Qué se puede hacer ahora» lista todo lo que falta y se puede hacer en cualquier paso: los pendientes que el sistema ya cuenta, las acciones de cierre (proponer y validar la matriz, tomar del Portal lo que falta, agregar las ofertas del acta, evaluar las ofertas, resolver un error, cargar el dictamen) y cada faltante que hoy muestra la línea «Hay / Falta» de las secciones. No hay orden obligatorio entre ellas; cada una dice a qué paso pertenece. Una acción que depende de otra todavía no hecha no aparece en la lista: el paso dice de qué depende. | T-342, T-344, T-346, T-348 | ✓ cubierto |
| REQ-148 | Los plazos importantes (REQ-131) se ven en la portada del procedimiento. El tablero de mosaicos del primer panel (REQ-128) deja de ser la portada y queda a un clic con el nombre «Indicadores», sin perder ningún dato. | T-348, T-350 | ✓ cubierto |
| REQ-149 | Las cinco secciones y sus tableros (features 014 y 017) se mantienen. Cada paso y cada acción de la portada llevan al lugar de la sección donde se resuelven. | T-353, T-362 | ✓ cubierto |
| REQ-150 | El inicio de la aplicación es la lista de procedimientos abiertos. Por cada uno muestra: nombre y número, el estado de los siete pasos, qué se puede hacer ahora y el vencimiento más próximo. Enmienda a REQ-128 solo en esto: entrar al sistema ya no abre el último procedimiento visto. Un procedimiento pasa solo a «Terminados» cuando su dictamen está cargado, y vuelve solo a la lista de abiertos si el dictamen se quita; no se guarda un estado final ni lo archiva una persona. | T-356, T-357 | ✓ cubierto |
| REQ-151 | El inicio muestra todas las acciones disponibles de todos los procedimientos abiertos, agrupadas por procedimiento. Cada procedimiento se puede colapsar y expandir: colapsado muestra su línea (REQ-150) y cuántas acciones tiene; expandido lista sus acciones, cada una con un botón que lleva a resolverla. | T-357 | ✓ cubierto |
| REQ-152 | Hay un cuadro de cumplimiento: los requisitos de la matriz vigente en filas, agrupados por tipo, y las ofertas en columnas con su total. Cada celda muestra con texto uno de estos estados: «Cumple», «No cumple», «A decidir», «Espera informe», «Sin resultado» o «No aplica» (no cuenta en los totales). «A decidir» es solo lo que el sistema no pudo concluir (no determinado); un «Cumple» o «No cumple» propuesto que ninguna persona confirmó conserva su texto con la leyenda «sin confirmar». Al pie, cuántos requisitos cumple cada oferta hasta ahora. Se llega desde los pasos 4 y 6. | T-352, T-354, T-362 | ✓ cubierto |
| REQ-153 | El cuadro se puede filtrar por: todos, con algo pendiente, a decidir, no cumple y los que esperan informe técnico. Un grupo donde todas las ofertas cumplen todo se muestra resumido en una línea. | T-355 | ✓ cubierto |
| REQ-154 | Al tocar una celda se ve, sin salir del cuadro: qué pide el pliego (texto y dónde está), qué trajo esa oferta (texto y dónde está), por qué el sistema propone lo que propone, y las mismas acciones de decisión que existen hoy. Desde ahí se pasa al siguiente punto a decidir. | T-351, T-352, T-353, T-354, T-355, T-362 | ✓ cubierto |
| REQ-155 | Vocabulario único en pantalla: «Procedimientos» (no «Expedientes») para la lista; «Matriz de requisitos» para la lista de lo que pide el pliego; «Cuadro de cumplimiento» para requisitos por ofertas. Los nombres de los siete pasos no cambian de una pantalla a otra. | T-358 | ✓ cubierto |
| REQ-156 | Todo estado se muestra con texto además del color, en los dos temas (claro y negro). | T-347, T-350, T-352, T-359, T-362 | ✓ cubierto |
| REQ-158 | El mapa del proceso es un grafo de los siete pasos. Cada paso es una tarjeta con su número, nombre, un dato clave, su estado escrito y con su color, y sus tareas (hasta 3 y «+N más»; las advertencias y lo que espera a otro paso se distinguen). Las líneas muestran de qué depende cada paso: 1→2, 2→4, 3→4, 3→5, 4→5, 4→6, 4→7 y 6→7; una línea llena dice que lo anterior está completo y una punteada, que todavía puede cambiar. Debajo, una línea de plazos con los hitos que el sistema conoce (REQ-131) y el día de hoy. Cada tarjeta y cada tarea llevan a donde se resuelven. Un selector «Mapa / Lista» permite ver solo la lista de pasos, y en pantallas angostas se muestra la lista. «Vence hoy» (lila) y «Vencido» (rojo brillante) marcan la tarjeta y la tarea (REQ-157). No se muestra porcentaje de avance. | T-349, T-350, T-354, T-359, T-360, T-363 | ✓ cubierto |
| REQ-157 | Lo que vence hoy se marca en lila, el color de alerta, con el texto «Vence hoy»: el paso o la acción a la que pertenece el vencimiento, en el inicio y en la portada del procedimiento. En esas pantallas el lila no se usa para ninguna otra cosa. Lo que ya venció y sigue sin resolverse se marca en rojo brillante con el texto «Vencido», hasta que se resuelva. | T-343, T-344, T-347, T-348, T-350, T-357, T-359 | ✓ cubierto |

<a id="019"></a>

## 019 · Las filas técnicas se deciden solo con el ok del informe técnico

**Etapa actual:** Terminada (1 dudas abiertas) · [carpeta](../specs/019-decision-de-filas-tecnicas)

```mermaid
flowchart LR
  E0["✓ 1. Spec"]:::done --> E1["✓ 2. Plan"]:::done --> E2["✓ 3. Tareas"]:::done --> E3["✓ 4. Desarrollo"]:::done --> E4["✓ 5. Verificación"]:::done --> E5["✓ 6. Auditoría"]:::done --> E6["✓ 7. Despliegue"]:::done
  classDef done fill:#1a7f37,stroke:#116329,color:#ffffff
  classDef review fill:#0969da,stroke:#0550ae,color:#ffffff
  classDef active fill:#bf8700,stroke:#7d4e00,color:#ffffff
  classDef blocked fill:#cf222e,stroke:#a40e26,color:#ffffff
  classDef todo fill:#eaeef2,stroke:#8c959f,color:#24292f
```

### Qué falta

- **Próximo paso:** Feature terminada.

### Qué se hizo

- Etapas completas: Spec, Plan, Tareas, Desarrollo, Verificación, Auditoría, Despliegue.
- ✓ T-364 · Rechazar en el servicio de decisión todo pedido sobre una fila técnica por renglón, con el caso chico (`9576cbc0` 2026-11-18)
- ✓ T-365 · Listar las decisiones guardadas sobre filas técnicas (solo lectura) (`19d4cebd` 2026-11-18, `5ddb870c` 2026-11-18)
- ✓ T-366 · Cierre: listado sobre los procedimientos reales (solo la cuenta y el tiempo) y suite completa

### Mapa de tareas

```mermaid
flowchart TD
  T364["✓ T-364 · Rechazar en el servicio de decisión todo pe…"]:::done
  T365["✓ T-365 · Listar las decisiones guardadas sobre filas…"]:::done
  T366["✓ T-366 · Cierre: listado sobre los procedimientos re…"]:::done
  T364 --> T366
  T365 --> T366
  classDef done fill:#1a7f37,stroke:#116329,color:#ffffff
  classDef review fill:#0969da,stroke:#0550ae,color:#ffffff
  classDef active fill:#bf8700,stroke:#7d4e00,color:#ffffff
  classDef blocked fill:#cf222e,stroke:#a40e26,color:#ffffff
  classDef todo fill:#eaeef2,stroke:#8c959f,color:#24292f
```

### Requisitos

| Requisito | Descripción | Tareas | Estado |
|---|---|---|---|
| REQ-159 | El sistema debe rechazar todo pedido de confirmar, corregir o rechazar un cruce requisito–oferta de una fila técnica por renglón. Lo rechaza siempre: llegue por donde llegue el pedido, lo haga quien lo haga, y tenga o no la oferta el ok del informe técnico (dado, retirado o nunca dado). | T-364 | ✓ cubierto |
| REQ-160 | Un pedido rechazado por REQ-159 no debe cambiar nada del cruce: ni su resultado, ni su estado, ni su historial de decisiones. Debe quedar registrado quién lo intentó, cuándo, sobre qué cruce, qué acción pidió y por qué se rechazó. La persona recibe un mensaje en lenguaje llano que dice que esa fila se decide con el ok del informe técnico. | T-364 | ✓ cubierto |
| REQ-161 | Lo demás no cambia: la decisión de la Comisión sobre los cruces de filas no técnicas, y dar o retirar el ok del informe técnico, deben funcionar igual que antes de esta feature. La pantalla no cambia. | T-364 | ✓ cubierto |
| REQ-162 | El sistema debe poder listar las decisiones ya guardadas sobre cruces de filas técnicas por renglón (procedimiento, oferta, requisito, acción, quién y cuándo). El listado no modifica ni borra nada. | T-365, T-366 | ✓ cubierto |

<a id="020"></a>

## 020 · Evi

**Etapa actual:** Terminada (1 dudas abiertas) · [carpeta](../specs/020-evi-guia-del-procedimiento)

```mermaid
flowchart LR
  E0["✓ 1. Spec"]:::done --> E1["✓ 2. Plan"]:::done --> E2["✓ 3. Tareas"]:::done --> E3["✓ 4. Desarrollo"]:::done --> E4["✓ 5. Verificación"]:::done --> E5["✓ 6. Auditoría"]:::done --> E6["✓ 7. Despliegue"]:::done
  classDef done fill:#1a7f37,stroke:#116329,color:#ffffff
  classDef review fill:#0969da,stroke:#0550ae,color:#ffffff
  classDef active fill:#bf8700,stroke:#7d4e00,color:#ffffff
  classDef blocked fill:#cf222e,stroke:#a40e26,color:#ffffff
  classDef todo fill:#eaeef2,stroke:#8c959f,color:#24292f
```

### Qué falta

- **Próximo paso:** Feature terminada.

### Qué se hizo

- Etapas completas: Spec, Plan, Tareas, Desarrollo, Verificación, Auditoría, Despliegue.
- ✓ T-367 · Evi fija: botón en todas las pantallas, circuito con «Usted está aquí», recorrido guiado, textos de los siete pasos y «Qué hacer acá» (`d79b04eb` 2026-11-19)
- ✓ T-368 · «Pregúntele a Evi», experimental: preguntas respondidas por la IA local (`64e2318f` 2026-11-19, `3e0e66af` 2026-11-19)

### Mapa de tareas

```mermaid
flowchart TD
  T367["✓ T-367 · Evi fija: botón en todas las pantallas, cir…"]:::done
  T368["✓ T-368 · «Pregúntele a Evi», experimental: preguntas…"]:::done
  T367 --> T368
  classDef done fill:#1a7f37,stroke:#116329,color:#ffffff
  classDef review fill:#0969da,stroke:#0550ae,color:#ffffff
  classDef active fill:#bf8700,stroke:#7d4e00,color:#ffffff
  classDef blocked fill:#cf222e,stroke:#a40e26,color:#ffffff
  classDef todo fill:#eaeef2,stroke:#8c959f,color:#24292f
```

### Requisitos

| Requisito | Descripción | Tareas | Estado |
|---|---|---|---|
| REQ-163 | Toda pantalla con sesión iniciada debe mostrar el botón de Evi: chico, con el logo de la «E» con galera, con nombre legible para lectores de pantalla y una animación breve y sobria (al cargar la página y al pasar o enfocar, nunca en bucle). | T-367 | ✓ cubierto |
| REQ-164 | Al abrir Evi se debe ver el gráfico del circuito completo: los siete pasos con sus nombres y las uniones entre ellos, entero y sin desplazamiento horizontal en cualquier ancho de pantalla desde 360 px. Con un procedimiento abierto, cada paso muestra su estado (Hecho, En curso, Todavía no, Con error) igual que la portada del procedimiento. | T-367 | ✓ cubierto |
| REQ-165 | El gráfico debe marcar «Usted está aquí» sobre el paso que se resuelve en la pantalla abierta, en todas las pantallas de un procedimiento. Si en esa pantalla se resuelve más de un paso, se marcan todos. En una pantalla sin procedimiento (el inicio y las generales) se muestra el circuito general, sin marca y sin estados. | T-367 | ✓ cubierto |
| REQ-166 | El recorrido debe ser guiado: Evi abre en el paso de la pantalla; con «Anterior», «Siguiente» o tocando un paso, ese paso se destaca, se dibujan sus uniones y cambia la explicación. «Ver el circuito completo» lo recorre solo de punta a punta, con pausa y forma de detenerlo. Todo se puede hacer con teclado, y con la preferencia de menos movimiento activada no hay animación. | T-367 | ✓ cubierto |
| REQ-167 | Cada paso debe explicar, con textos fijos en lenguaje llano: qué es, para qué sirve y qué tiene que hacer. Los términos matriz de requisitos, circular, hoja de compliance, informe técnico, subsanación y dictamen tienen una explicación corta al lado. Los textos salen de un solo lugar y los aprueba el responsable. | T-367 | ✓ cubierto |
| REQ-168 | Con un procedimiento abierto, cada paso debe mostrar «Qué hacer acá»: lo que falta en ese procedimiento, en palabras sencillas y con los mismos números que muestra la portada (por ejemplo, cuántos puntos quedan por decidir y cuántos esperan el informe técnico). No usa IA. | T-367 | ✓ cubierto |
| REQ-170 | Evi se presenta sin explicaciones sobre sí mismo: el panel se titula «Evi» y no lleva subtítulos, lemas ni pies que digan qué es o para qué sirve. | T-367 | ✓ cubierto |
| REQ-171 | Debajo de lo fijo, «Pregúntele a Evi» debe permitir escribir una pregunta y recibir una respuesta redactada por la IA local. El bloque lleva a la vista el rótulo «Experimental», y cada respuesta, el aviso de que puede equivocarse y no reemplaza al pliego ni a la decisión de la Comisión. | T-368 | ✓ cubierto |
| REQ-172 | La respuesta se apoya solo en los textos de la guía y en el estado del procedimiento abierto. Explica qué hay que completar y qué opciones existen; nunca decide ni recomienda: ante un pedido de decisión (por ejemplo, a quién adjudicar o si dar por cumplido un requisito) responde que eso lo decide la Comisión. Usa solo la IA local. | T-368 | ✓ cubierto |
| REQ-173 | Las preguntas no deben afectar al resto: no cambian las instrucciones, la recuperación ni el modelo de la evaluación; se pueden apagar con un ajuste sin tocar lo demás; si la IA no contesta en 60 segundos o está ocupada, Evi lo dice y lo fijo sigue funcionando. Queda registrado quién preguntó, cuándo, la pregunta y la respuesta. | T-368 | ✓ cubierto |
| REQ-169 | Evi no decide ni recomienda: explica qué hay que completar y qué opciones existen. No escribe, no cambia ni guarda nada del procedimiento, y no ofrece a un usuario un enlace que su rol no puede abrir. | T-367 | ✓ cubierto |

<a id="021"></a>

## 021 · Una imagen por proyecto de trabajo

**Etapa actual:** Terminada (1 dudas abiertas) · [carpeta](../specs/021-imagen-por-proyecto)

```mermaid
flowchart LR
  E0["✓ 1. Spec"]:::done --> E1["✓ 2. Plan"]:::done --> E2["✓ 3. Tareas"]:::done --> E3["✓ 4. Desarrollo"]:::done --> E4["✓ 5. Verificación"]:::done --> E5["✓ 6. Auditoría"]:::done --> E6["✓ 7. Despliegue"]:::done
  classDef done fill:#1a7f37,stroke:#116329,color:#ffffff
  classDef review fill:#0969da,stroke:#0550ae,color:#ffffff
  classDef active fill:#bf8700,stroke:#7d4e00,color:#ffffff
  classDef blocked fill:#cf222e,stroke:#a40e26,color:#ffffff
  classDef todo fill:#eaeef2,stroke:#8c959f,color:#24292f
```

### Qué falta

- **Próximo paso:** Feature terminada.

### Qué se hizo

- Etapas completas: Spec, Plan, Tareas, Desarrollo, Verificación, Auditoría, Despliegue.
- ✓ T-369 · El nombre de la imagen de la aplicación sale del proyecto de Compose; el piloto conserva el suyo (`26038390` 2026-11-19)

### Mapa de tareas

```mermaid
flowchart TD
  T369["✓ T-369 · El nombre de la imagen de la aplicación sal…"]:::done
  classDef done fill:#1a7f37,stroke:#116329,color:#ffffff
  classDef review fill:#0969da,stroke:#0550ae,color:#ffffff
  classDef active fill:#bf8700,stroke:#7d4e00,color:#ffffff
  classDef blocked fill:#cf222e,stroke:#a40e26,color:#ffffff
  classDef todo fill:#eaeef2,stroke:#8c959f,color:#24292f
```

<a id="022"></a>

## 022 · Los controles externos del Cuadro de la Comisión

**Etapa actual:** Terminada (1 dudas abiertas) · [carpeta](../specs/022-controles-externos-del-cuadro)

```mermaid
flowchart LR
  E0["✓ 1. Spec"]:::done --> E1["✓ 2. Plan"]:::done --> E2["✓ 3. Tareas"]:::done --> E3["✓ 4. Desarrollo"]:::done --> E4["✓ 5. Verificación"]:::done --> E5["✓ 6. Auditoría"]:::done --> E6["✓ 7. Despliegue"]:::done
  classDef done fill:#1a7f37,stroke:#116329,color:#ffffff
  classDef review fill:#0969da,stroke:#0550ae,color:#ffffff
  classDef active fill:#bf8700,stroke:#7d4e00,color:#ffffff
  classDef blocked fill:#cf222e,stroke:#a40e26,color:#ffffff
  classDef todo fill:#eaeef2,stroke:#8c959f,color:#24292f
```

### Qué falta

- **Próximo paso:** Feature terminada.

### Qué se hizo

- Etapas completas: Spec, Plan, Tareas, Desarrollo, Verificación, Auditoría, Despliegue.
- ✓ T-370 · Catálogo de verificaciones externas: sumar condenas por delitos dolosos y separar sanciones de ARCA de REPSAL (`0ea5de6c` 2026-12-03, `fb13152c` 2026-12-03)
- ✓ T-374 · Catálogo de verificaciones externas: dejar de reconocer por nombre el sistema de consulta de condenas (Atenea, interno de ARCA) (`84585ca8` 2026-12-04)

### Mapa de tareas

```mermaid
flowchart TD
  T370["✓ T-370 · Catálogo de verificaciones externas: sumar…"]:::done
  T374["✓ T-374 · Catálogo de verificaciones externas: dejar…"]:::done
  T370 --> T374
  classDef done fill:#1a7f37,stroke:#116329,color:#ffffff
  classDef review fill:#0969da,stroke:#0550ae,color:#ffffff
  classDef active fill:#bf8700,stroke:#7d4e00,color:#ffffff
  classDef blocked fill:#cf222e,stroke:#a40e26,color:#ffffff
  classDef todo fill:#eaeef2,stroke:#8c959f,color:#24292f
```

### Requisitos

| Requisito | Descripción | Tareas | Estado |
|---|---|---|---|
| REQ-176 | Un requisito del pliego que pide que la Comisión verifique, consulte o constate condenas por delitos dolosos o antecedentes penales del oferente queda como «Falta la hoja de compliance», con el rótulo «condenas por delitos dolosos». | T-370, T-374 | ✓ cubierto |
| REQ-177 | La declaración jurada en la que el propio oferente dice no tener condenas ni causas penales sigue siendo un documento de la oferta y se evalúa por lectura, como hoy. | T-370 | ✓ cubierto |
| REQ-178 | Sanciones de ARCA (suspensión o inhabilitación) y REPSAL se reconocen como dos consultas distintas, cada una con su rótulo: «sanciones de ARCA» y «REPSAL». Un requisito que nombra las dos muestra los dos rótulos. | T-370 | ✓ cubierto |
| REQ-179 | Todo lo que hoy queda como «Falta la hoja de compliance» sigue quedando igual. | T-370 | ✓ cubierto |

<a id="023"></a>

## 023 · Las preguntas a la Comisión, enteras a la vista

**Etapa actual:** Terminada (1 dudas abiertas) · [carpeta](../specs/023-preguntas-a-la-vista)

```mermaid
flowchart LR
  E0["✓ 1. Spec"]:::done --> E1["✓ 2. Plan"]:::done --> E2["✓ 3. Tareas"]:::done --> E3["✓ 4. Desarrollo"]:::done --> E4["✓ 5. Verificación"]:::done --> E5["✓ 6. Auditoría"]:::done --> E6["✓ 7. Despliegue"]:::done
  classDef done fill:#1a7f37,stroke:#116329,color:#ffffff
  classDef review fill:#0969da,stroke:#0550ae,color:#ffffff
  classDef active fill:#bf8700,stroke:#7d4e00,color:#ffffff
  classDef blocked fill:#cf222e,stroke:#a40e26,color:#ffffff
  classDef todo fill:#eaeef2,stroke:#8c959f,color:#24292f
```

### Qué falta

- **Próximo paso:** Feature terminada.

### Qué se hizo

- Etapas completas: Spec, Plan, Tareas, Desarrollo, Verificación, Auditoría, Despliegue.
- ✓ T-371 · La tabla de preguntas y pedidos de subsanación muestra sus cuatro columnas sin desplazar (`a4d06f7d` 2026-11-28)

### Mapa de tareas

```mermaid
flowchart TD
  T371["✓ T-371 · La tabla de preguntas y pedidos de subsanac…"]:::done
  classDef done fill:#1a7f37,stroke:#116329,color:#ffffff
  classDef review fill:#0969da,stroke:#0550ae,color:#ffffff
  classDef active fill:#bf8700,stroke:#7d4e00,color:#ffffff
  classDef blocked fill:#cf222e,stroke:#a40e26,color:#ffffff
  classDef todo fill:#eaeef2,stroke:#8c959f,color:#24292f
```

<a id="024"></a>

## 024 · Pliego, oferta y sistema, separados a la vista

**Etapa actual:** Terminada (1 dudas abiertas) · [carpeta](../specs/024-pliego-oferta-y-sistema-separados)

```mermaid
flowchart LR
  E0["✓ 1. Spec"]:::done --> E1["✓ 2. Plan"]:::done --> E2["✓ 3. Tareas"]:::done --> E3["✓ 4. Desarrollo"]:::done --> E4["✓ 5. Verificación"]:::done --> E5["✓ 6. Auditoría"]:::done --> E6["✓ 7. Despliegue"]:::done
  classDef done fill:#1a7f37,stroke:#116329,color:#ffffff
  classDef review fill:#0969da,stroke:#0550ae,color:#ffffff
  classDef active fill:#bf8700,stroke:#7d4e00,color:#ffffff
  classDef blocked fill:#cf222e,stroke:#a40e26,color:#ffffff
  classDef todo fill:#eaeef2,stroke:#8c959f,color:#24292f
```

### Qué falta

- **Próximo paso:** Feature terminada.

### Qué se hizo

- Etapas completas: Spec, Plan, Tareas, Desarrollo, Verificación, Auditoría, Despliegue.
- ✓ T-372 · Cada pregunta o pedido de subsanación es una ficha que separa pliego, oferta y sistema (`7f4dc2fc` 2026-12-03, `56c0fad0` 2026-12-03)
- ✓ T-373 · Las mismas tres marcas en el detalle de la propuesta y en el fundamento de los descartes (`1213dd8a` 2026-12-03, `28027428` 2026-12-03, `a4f7b117` 2026-12-03)
- ✓ T-375 · El panel del par (Cuadro de cumplimiento y página del par) muestra la pregunta sola y separa pliego, oferta y sistema (`5491c94d` 2026-12-04, `5f0abc3b` 2026-12-04)
- ✓ T-376 · Lo que la pantalla llamaba «descarte» de una oferta o un renglón se llama «observación» (`bd17372b` 2026-12-04, `2d87fcaa` 2026-12-04)

### Mapa de tareas

```mermaid
flowchart TD
  T372["✓ T-372 · Cada pregunta o pedido de subsanación es un…"]:::done
  T373["✓ T-373 · Las mismas tres marcas en el detalle de la…"]:::done
  T375["✓ T-375 · El panel del par (Cuadro de cumplimiento y…"]:::done
  T376["✓ T-376 · Lo que la pantalla llamaba «descarte» de un…"]:::done
  T372 --> T373
  T372 --> T375
  T373 --> T376
  classDef done fill:#1a7f37,stroke:#116329,color:#ffffff
  classDef review fill:#0969da,stroke:#0550ae,color:#ffffff
  classDef active fill:#bf8700,stroke:#7d4e00,color:#ffffff
  classDef blocked fill:#cf222e,stroke:#a40e26,color:#ffffff
  classDef todo fill:#eaeef2,stroke:#8c959f,color:#24292f
```

<a id="025"></a>

## 025 · Por hacer: un solo nombre y un solo número

**Etapa actual:** 6 de 7 · Auditoría (1 dudas abiertas) · [carpeta](../specs/025-por-hacer-un-solo-nombre)

```mermaid
flowchart LR
  E0["✓ 1. Spec"]:::done --> E1["✓ 2. Plan"]:::done --> E2["✓ 3. Tareas"]:::done --> E3["✓ 4. Desarrollo"]:::done --> E4["✓ 5. Verificación"]:::done --> E5["▶ 6. Auditoría"]:::active --> E6["○ 7. Despliegue"]:::todo
  classDef done fill:#1a7f37,stroke:#116329,color:#ffffff
  classDef review fill:#0969da,stroke:#0550ae,color:#ffffff
  classDef active fill:#bf8700,stroke:#7d4e00,color:#ffffff
  classDef blocked fill:#cf222e,stroke:#a40e26,color:#ffffff
  classDef todo fill:#eaeef2,stroke:#8c959f,color:#24292f
```

### Qué falta

- **Próximo paso:** Auditoría: dictamen del auditor en `docs/auditorias/`.

### Qué se hizo

- Etapas completas: Spec, Plan, Tareas, Desarrollo, Verificación.
- ✓ T-377 · Una sola definición de los nombres y las cuentas de la evaluación, usada por todas las pantallas (`a8402a9a` 2026-12-04, `a6e6d94f` 2026-12-04, `7f220300` 2026-12-04)
- ✓ T-378 · La lista «Por hacer» muestra cada punto por decidir con una sola ficha y absorbe el bloque de preguntas (`26577247` 2026-12-05, `071653b0` 2026-12-05, `29d397e2` 2026-12-05, `a9dcbef4` 2026-12-05)

### Mapa de tareas

```mermaid
flowchart TD
  T377["✓ T-377 · Una sola definición de los nombres y las cu…"]:::done
  T378["✓ T-378 · La lista «Por hacer» muestra cada punto por…"]:::done
  T377 --> T378
  classDef done fill:#1a7f37,stroke:#116329,color:#ffffff
  classDef review fill:#0969da,stroke:#0550ae,color:#ffffff
  classDef active fill:#bf8700,stroke:#7d4e00,color:#ffffff
  classDef blocked fill:#cf222e,stroke:#a40e26,color:#ffffff
  classDef todo fill:#eaeef2,stroke:#8c959f,color:#24292f
```

<a id="026"></a>

## 026 · La opinión del sistema, fundada y primero

**Etapa actual:** Terminada (1 dudas abiertas) · [carpeta](../specs/026-opinion-fundada-primero)

```mermaid
flowchart LR
  E0["✓ 1. Spec"]:::done --> E1["✓ 2. Plan"]:::done --> E2["✓ 3. Tareas"]:::done --> E3["✓ 4. Desarrollo"]:::done --> E4["✓ 5. Verificación"]:::done --> E5["✓ 6. Auditoría"]:::done --> E6["✓ 7. Despliegue"]:::done
  classDef done fill:#1a7f37,stroke:#116329,color:#ffffff
  classDef review fill:#0969da,stroke:#0550ae,color:#ffffff
  classDef active fill:#bf8700,stroke:#7d4e00,color:#ffffff
  classDef blocked fill:#cf222e,stroke:#a40e26,color:#ffffff
  classDef todo fill:#eaeef2,stroke:#8c959f,color:#24292f
```

### Qué falta

- **Próximo paso:** Feature terminada.

### Qué se hizo

- Etapas completas: Spec, Plan, Tareas, Desarrollo, Verificación, Auditoría, Despliegue.
- ✓ T-379 · El requisito se muestra con la oración completa del pliego y su número de punto en todas las pantallas (`e1257ddb` 2026-12-05, `ae3b8faa` 2026-12-05, `e3cf7686` 2026-12-05, `cf735636` 2026-12-05)
- ✓ T-380 · Cada punto abre con la opinión del sistema (resultado, por qué, con qué evidencia), con los archivos nombrados, el aviso una vez, los motivos en lenguaje llano y el mismo nombre de resultado que el Cuadro (`b6b1ab99` 2026-12-05, `adaee8ae` 2026-12-05, `b025abbc` 2026-12-05, `d014ebd5` 2026-12-05)
- ✓ T-381 · Un punto sin determinar se llama por su causa (tres nombres en lugar de «No determinado») en todas las pantallas y en sus cuentas (`1e10dfbd` 2026-12-05, `ebacdfe0` 2026-12-05, `f0eff1ec` 2026-12-05)

### Mapa de tareas

```mermaid
flowchart TD
  T379["✓ T-379 · El requisito se muestra con la oración comp…"]:::done
  T380["✓ T-380 · Cada punto abre con la opinión del sistema…"]:::done
  T381["✓ T-381 · Un punto sin determinar se llama por su cau…"]:::done
  T379 --> T380
  T380 --> T381
  classDef done fill:#1a7f37,stroke:#116329,color:#ffffff
  classDef review fill:#0969da,stroke:#0550ae,color:#ffffff
  classDef active fill:#bf8700,stroke:#7d4e00,color:#ffffff
  classDef blocked fill:#cf222e,stroke:#a40e26,color:#ffffff
  classDef todo fill:#eaeef2,stroke:#8c959f,color:#24292f
```

<a id="027"></a>

## 027 · Opiniones que orientan y confirmación en bloque

**Etapa actual:** Terminada (1 dudas abiertas) · [carpeta](../specs/027-opiniones-que-orientan)

```mermaid
flowchart LR
  E0["✓ 1. Spec"]:::done --> E1["✓ 2. Plan"]:::done --> E2["✓ 3. Tareas"]:::done --> E3["✓ 4. Desarrollo"]:::done --> E4["✓ 5. Verificación"]:::done --> E5["✓ 6. Auditoría"]:::done --> E6["✓ 7. Despliegue"]:::done
  classDef done fill:#1a7f37,stroke:#116329,color:#ffffff
  classDef review fill:#0969da,stroke:#0550ae,color:#ffffff
  classDef active fill:#bf8700,stroke:#7d4e00,color:#ffffff
  classDef blocked fill:#cf222e,stroke:#a40e26,color:#ffffff
  classDef todo fill:#eaeef2,stroke:#8c959f,color:#24292f
```

### Qué falta

- **Próximo paso:** Feature terminada.

### Qué se hizo

- Etapas completas: Spec, Plan, Tareas, Desarrollo, Verificación, Auditoría, Despliegue.
- ✓ T-382 · La opinión que no afirma dice qué falta, qué encontró y dónde se buscó, y la consulta externa se llama por su nombre en todas las pantallas (`5aa83833` 2026-12-06, `3b835109` 2026-12-06)
- ✓ T-383 · Confirmar en bloque, por oferta, los puntos que el sistema propone «Cumple» o «No aplica» con fundamento, con el aviso de a cuántos se aplica (`12791cfc` 2026-12-06, `aa898884` 2026-12-06)

### Mapa de tareas

```mermaid
flowchart TD
  T382["✓ T-382 · La opinión que no afirma dice qué falta, qu…"]:::done
  T383["✓ T-383 · Confirmar en bloque, por oferta, los puntos…"]:::done
  T382 --> T383
  classDef done fill:#1a7f37,stroke:#116329,color:#ffffff
  classDef review fill:#0969da,stroke:#0550ae,color:#ffffff
  classDef active fill:#bf8700,stroke:#7d4e00,color:#ffffff
  classDef blocked fill:#cf222e,stroke:#a40e26,color:#ffffff
  classDef todo fill:#eaeef2,stroke:#8c959f,color:#24292f
```

<a id="028"></a>

## 028 · El sistema resuelve lo que puede leer

**Etapa actual:** 4 de 7 · Desarrollo (1 dudas abiertas) · [carpeta](../specs/028-el-sistema-resuelve-lo-que-puede-leer)

```mermaid
flowchart LR
  E0["✓ 1. Spec"]:::done --> E1["✓ 2. Plan"]:::done --> E2["✓ 3. Tareas"]:::done --> E3["▶ 4. Desarrollo"]:::active --> E4["○ 5. Verificación"]:::todo --> E5["○ 6. Auditoría"]:::todo --> E6["○ 7. Despliegue"]:::todo
  classDef done fill:#1a7f37,stroke:#116329,color:#ffffff
  classDef review fill:#0969da,stroke:#0550ae,color:#ffffff
  classDef active fill:#bf8700,stroke:#7d4e00,color:#ffffff
  classDef blocked fill:#cf222e,stroke:#a40e26,color:#ffffff
  classDef todo fill:#eaeef2,stroke:#8c959f,color:#24292f
```

### Qué falta

- **Próximo paso:** Desarrollar: 3 tareas sin terminar.
- ✕ T-399 · Corte vertical: correr el caso inventado de punta a punta con el modelo local (bloqueada)
- ✕ T-405 · Página ilegible: la lectura completa pasa a ser la de los documentos que pueden responder el requisito (parte b) (bloqueada)
- ✕ T-406 · Medir el lote B (parte b de REQ-208) (bloqueada)

### Qué se hizo

- Etapas completas: Spec, Plan, Tareas.
- ✓ T-384 · La herramienta de medición lee las respuestas conocidas por cláusula y por oferente y dice cuántas no pudo ubicar (`d79b3c8e` 2026-12-06, `d615051e` 2026-12-06, `95e0fcaf` 2026-12-06)
- ✓ T-385 · Tomar la línea de base: una corrida de la herramienta con el código actual sobre el caso-00 (Coordinador)
- ✓ T-386 · Esquema y configuración compartida: clase del requisito, motivo «no se pudo evaluar», propósitos y pasada nuevos, versión de reglas y parámetros (`f2479167` 2026-12-06)
- ✓ T-387 · Las cuatro instrucciones nuevas con su versión, su tabla de decisiones y su huella (`5d062705` 2026-12-06, `8ced1d76` 2026-12-06)
- ✓ T-388 · La propuesta de la matriz clasifica cada requisito y guarda la clase (`9f7ecad5` 2026-12-06, `46afd8e2` 2026-12-06)
- ✓ T-389 · La Comisión ve y corrige la clase en la matriz y la valida con el resto (`14204739` 2026-12-06, `6b3961c9` 2026-12-06)
- ✓ T-390 · Ubicar las citas con comparación tolerante, largo mínimo y unicidad (`73f86c59` 2026-12-06, `513ff231` 2026-12-06, `396a821f` 2026-12-06, `9464a467` 2026-12-06)
- ✓ T-391 · Las cuentas las hace el código: garantía sobre el total, tope en módulos del pagaré y plazos en días (`c3313ae6` 2026-12-06, `239413be` 2026-12-06, `f4bce5d3` 2026-12-06, `daf9c7cb` 2026-12-06)
- ✓ T-392 · Un pedido que no responde se reintenta y deja solo ese punto sin determinar (`a6eedfd4` 2026-12-06, `f383d038` 2026-12-06, `7f93a017` 2026-12-06)
- ✓ T-393 · La evaluación no pide los requisitos posteriores a la adjudicación ni los de la Administración (`95333508` 2026-12-06)
- ✓ T-394 · «No aplica» fundado para toda cláusula condicional (`8322765c` 2026-12-06, `b66cc2c2` 2026-12-06, `a895337c` 2026-12-06)
- ✓ T-395 · El cumplimiento por ausencia lo propone el modelo y lo confirma una revisión (`52edbdad` 2026-12-06, `0fe35ae5` 2026-12-06, `50d00e2b` 2026-12-06, `0f1b6efb` 2026-12-06, `5115d89b` 2026-12-06)
- ✓ T-396 · Página ilegible: aviso por punto y alcance por tipo de documento (parte a, sin enmienda) (`0471c12e` 2026-12-06)
- ✓ T-397 · Las pantallas muestran la cuenta, el «No aplica» fundado, la ausencia y el aviso por punto (segunda parte de las pantallas) (`17269a38` 2026-12-07, `e5161877` 2026-12-06, `d7f74ab9` 2026-12-06, `7a2239c4` 2026-12-06, `af635376` 2026-12-06, `3fe4a427` 2026-12-06)
- ✓ T-398 · El caso chico inventado del corte vertical, con el resultado esperado de cada situación escrito antes (`ff75b326` 2026-12-06, `d6430c6b` 2026-12-06, `4bd4ceaf` 2026-12-06, `82e53c48` 2026-12-06)
- ✓ T-400 · Medir el lote A contra las 48 respuestas conocidas del caso-00 (medición base del lote)
- ✓ T-401 · Corregir los hallazgos de T-400 en una sola tarea (ronda 1) (`2d32a1bc` 2026-12-06, `8a7cb085` 2026-12-06, `4839e6e1` 2026-12-06, `933b5224` 2026-12-06, `d9393bc5` 2026-12-06, `b9f52ee0` 2026-12-06, `de856d72` 2026-12-06, `907a312a` 2026-12-06, `93a83d19` 2026-12-06, `dc2434dd` 2026-12-06)
- ✓ T-402 · Medir de nuevo el lote A (ronda 1)
- ✓ T-403 · Solo si T-402 no llegó a un umbral: corregir (ronda 2, la última)
- ✓ T-404 · Solo si hubo T-403: medir de nuevo (ronda 2, la última)
- ✓ T-407 · La herramienta de medición ubica el ancla contenida en la cita y mide la evaluación guardada, punto por punto, sin volver a evaluar (hallazgos de la línea de base) (`d9ed06e6` 2026-12-06, `3436eedd` 2026-12-06)
- ✓ T-408 · Las pantallas muestran «No se pudo evaluar» con su nombre y su acción, la clase del requisito y su cambio en el historial, y cuentan los mismos puntos en todas (primera parte de las pantallas) (`e4a89658` 2026-12-06, `12853d41` 2026-12-06, `f37aa9fa` 2026-12-06, `b573bbdb` 2026-12-06)
- ✓ T-409 · Las consultas externas pendientes y las preguntas abiertas cuentan solo los requisitos que se evalúan en la versión vigente de la matriz (`0e4d3927` 2026-12-06, `7e5316d4` 2026-12-06)
- ✓ T-410 · El caso inventado se alinea con lo decidido en el desarrollo, antes de correr el modelo, y la medición informa situación por situación (`74d3953f` 2026-12-06, `ea765cce` 2026-12-06, `5e903ab7` 2026-12-06)
- ✓ T-411 · La regla de la condición: la cita que prueba que la condición no se da no cuenta como tema mostrado, y la condición que no se pudo saber lo dice aunque la lectura tenga citas (ajustes del ensayo) (`61b3ead8` 2026-12-06, `b7170c9e` 2026-12-06)
- ✓ T-412 · Cumple con aviso cuando lo único que falta es ver la firma, y esos puntos no entran en la confirmación en bloque (`b3454e2a` 2026-12-06, `f58a193c` 2026-12-06)
- ✓ T-413 · Las pantallas dicen que la firma hay que mirarla en el original, con el enlace (`68d4a768` 2026-12-06, `f7616b86` 2026-12-06, `46bdf30f` 2026-12-06)
- ✓ T-414 · La parte del requisito que el pliego impone y la oferta, leída completa, no contradice se da por cumplida (`1942cd14` 2026-12-06, `c20f758e` 2026-12-06)
- ✓ T-415 · Segunda vuelta de ajustes tras la medición: partes impuestas con el comentario del modelo, porcentaje en el nombre del apartado, criterio del IVA con formas fuertes cerradas, rescate de la coincidencia del total y del renglón (`12e72b3d` 2026-12-07, `eb6a9bb6` 2026-12-07, `5e09afcb` 2026-12-07, `bbcb0149` 2026-12-07, `f4f27647` 2026-12-07, `74dc71ba` 2026-12-07, `c2df8f05` 2026-12-07, `0f1196a0` 2026-12-07, `a1d00300` 2026-12-07)
- ✓ T-416 · El comentario libre del modelo deja de ser filtro de las partes impuestas: decide la revisión dirigida, con un veto cerrado (vuelta extra, excepción de ADR-0024 aprobada por el responsable) (`2ebebc1a` 2026-12-07, `d898c46f` 2026-12-07, `e421f8e4` 2026-12-07, `8096ed4e` 2026-12-07, `2cd83f1a` 2026-12-07, `4f746e5d` 2026-12-07)
- ✓ T-417 · La parte «deberán incluir IVA» llega a la revisión dirigida cuando la oferta se leyó en grupos o el comentario termina en punto (dos defectos hallados con los datos reales) (`65c69765` 2026-12-07, `4ce5786a` 2026-12-07)
- ✓ T-418 · Cumple con aviso cuando el contraste solo objeta que la firma no se puede comprobar: instrucción `contraste-v6` con campos cerrados (`1288369f` 2026-12-07, `2a3c6d66` 2026-12-07, `795af9db` 2026-12-07, `96c0bbea` 2026-12-07, `374fe923` 2026-12-07)
- ✓ T-420 · «No aplica» cuando el Portal muestra que la condición no se da, aunque la lectura haya citado un texto sin concluir (ADR-0098, decisión del responsable del 2026-12-08) (`9a5f3754` 2026-12-08, `6d9860af` 2026-12-08, `3fd63434` 2026-12-08, `5cc23b98` 2026-12-08, `c79b365e` 2026-12-08)
- ✓ T-421 · Las pantallas nombran por su causa los puntos sin dato y muestran el motivo guardado: tres frases aprobadas por el responsable (carril liviano) (`7b73c15a` 2026-12-08)
- ✓ T-422 · En las listas de «Por hacer», cada punto en su recuadro, con su número de orden grande y foco en el que se mira (carril liviano) (`170a8a7d` 2026-12-08, `92ce494c` 2026-12-08)
- ✓ T-440 · Los puntos con una conclusión sin corroborar se muestran como «probablemente cumple» o «probablemente no cumple», en todas las pantallas y en la propuesta externa (carril liviano) (`c822a7cf` 2026-12-08)

### Mapa de tareas

```mermaid
flowchart TD
  T384["✓ T-384 · La herramienta de medición lee las respuest…"]:::done
  T385["✓ T-385 · Tomar la línea de base: una corrida de la h…"]:::done
  T386["✓ T-386 · Esquema y configuración compartida: clase d…"]:::done
  T387["✓ T-387 · Las cuatro instrucciones nuevas con su vers…"]:::done
  T388["✓ T-388 · La propuesta de la matriz clasifica cada re…"]:::done
  T389["✓ T-389 · La Comisión ve y corrige la clase en la mat…"]:::done
  T390["✓ T-390 · Ubicar las citas con comparación tolerante,…"]:::done
  T391["✓ T-391 · Las cuentas las hace el código: garantía so…"]:::done
  T392["✓ T-392 · Un pedido que no responde se reintenta y de…"]:::done
  T393["✓ T-393 · La evaluación no pide los requisitos poster…"]:::done
  T394["✓ T-394 · «No aplica» fundado para toda cláusula cond…"]:::done
  T395["✓ T-395 · El cumplimiento por ausencia lo propone el…"]:::done
  T396["✓ T-396 · Página ilegible: aviso por punto y alcance…"]:::done
  T397["✓ T-397 · Las pantallas muestran la cuenta, el «No ap…"]:::done
  T398["✓ T-398 · El caso chico inventado del corte vertical,…"]:::done
  T399["✕ T-399 · Corte vertical: correr el caso inventado de…"]:::blocked
  T400["✓ T-400 · Medir el lote A contra las 48 respuestas co…"]:::done
  T401["✓ T-401 · Corregir los hallazgos de T-400 en una sola…"]:::done
  T402["✓ T-402 · Medir de nuevo el lote A (ronda 1)"]:::done
  T403["✓ T-403 · Solo si T-402 no llegó a un umbral: corregi…"]:::done
  T404["✓ T-404 · Solo si hubo T-403: medir de nuevo (ronda 2…"]:::done
  T405["✕ T-405 · Página ilegible: la lectura completa pasa a…"]:::blocked
  T406["✕ T-406 · Medir el lote B (parte b de REQ-208)"]:::blocked
  T407["✓ T-407 · La herramienta de medición ubica el ancla c…"]:::done
  T408["✓ T-408 · Las pantallas muestran «No se pudo evaluar»…"]:::done
  T409["✓ T-409 · Las consultas externas pendientes y las pre…"]:::done
  T410["✓ T-410 · El caso inventado se alinea con lo decidido…"]:::done
  T411["✓ T-411 · La regla de la condición: la cita que prueb…"]:::done
  T412["✓ T-412 · Cumple con aviso cuando lo único que falta…"]:::done
  T413["✓ T-413 · Las pantallas dicen que la firma hay que mi…"]:::done
  T414["✓ T-414 · La parte del requisito que el pliego impone…"]:::done
  T415["✓ T-415 · Segunda vuelta de ajustes tras la medición:…"]:::done
  T416["✓ T-416 · El comentario libre del modelo deja de ser…"]:::done
  T417["✓ T-417 · La parte «deberán incluir IVA» llega a la r…"]:::done
  T418["✓ T-418 · Cumple con aviso cuando el contraste solo o…"]:::done
  T420["✓ T-420 · «No aplica» cuando el Portal muestra que la…"]:::done
  T421["✓ T-421 · Las pantallas nombran por su causa los punt…"]:::done
  T422["✓ T-422 · En las listas de «Por hacer», cada punto en…"]:::done
  T440["✓ T-440 · Los puntos con una conclusión sin corrobora…"]:::done
  T384 --> T385
  T386 --> T387
  T386 --> T388
  T387 --> T388
  T386 --> T389
  T386 --> T390
  T386 --> T391
  T386 --> T392
  T386 --> T393
  T392 --> T393
  T387 --> T394
  T391 --> T394
  T393 --> T394
  T387 --> T395
  T394 --> T395
  T395 --> T396
  T408 --> T397
  T391 --> T397
  T394 --> T397
  T395 --> T397
  T396 --> T397
  T384 --> T398
  T385 --> T399
  T388 --> T399
  T390 --> T399
  T397 --> T399
  T398 --> T399
  T409 --> T399
  T410 --> T399
  T411 --> T399
  T412 --> T399
  T399 --> T400
  T400 --> T401
  T401 --> T402
  T402 --> T403
  T403 --> T404
  T402 --> T405
  T405 --> T406
  T384 --> T407
  T389 --> T408
  T392 --> T408
  T393 --> T408
  T393 --> T409
  T398 --> T410
  T391 --> T410
  T394 --> T410
  T394 --> T411
  T410 --> T411
  T391 --> T412
  T394 --> T412
  T412 --> T413
  T397 --> T413
  T401 --> T414
  T414 --> T415
  T415 --> T416
  T416 --> T417
  T412 --> T418
  T411 --> T420
  T397 --> T421
  T421 --> T422
  T421 --> T440
  classDef done fill:#1a7f37,stroke:#116329,color:#ffffff
  classDef review fill:#0969da,stroke:#0550ae,color:#ffffff
  classDef active fill:#bf8700,stroke:#7d4e00,color:#ffffff
  classDef blocked fill:#cf222e,stroke:#a40e26,color:#ffffff
  classDef todo fill:#eaeef2,stroke:#8c959f,color:#24292f
```

<a id="030"></a>

## 030 · Segunda pasada con un modelo externo, autorizada por el evaluador

**Etapa actual:** 4 de 7 · Desarrollo · [carpeta](../specs/030-segunda-pasada-externa)

```mermaid
flowchart LR
  E0["✓ 1. Spec"]:::done --> E1["✓ 2. Plan"]:::done --> E2["✓ 3. Tareas"]:::done --> E3["▶ 4. Desarrollo"]:::active --> E4["○ 5. Verificación"]:::todo --> E5["○ 6. Auditoría"]:::todo --> E6["○ 7. Despliegue"]:::todo
  classDef done fill:#1a7f37,stroke:#116329,color:#ffffff
  classDef review fill:#0969da,stroke:#0550ae,color:#ffffff
  classDef active fill:#bf8700,stroke:#7d4e00,color:#ffffff
  classDef blocked fill:#cf222e,stroke:#a40e26,color:#ffffff
  classDef todo fill:#eaeef2,stroke:#8c959f,color:#24292f
```

### Qué falta

- **Próximo paso:** Desarrollar: 3 tareas sin terminar.
- ✕ T-435 · Armar el caso inventado y público con los archivos plantados para el corte vertical (bloqueada)
- ✕ T-436 · Medir el corte vertical con el caso inventado y calibrar el estimador (bloqueada)
- ○ T-438 · Auditar las fallas funcionales y la exposición de datos de la feature (pendiente)

### Qué se hizo

- Etapas completas: Spec, Plan, Tareas.
- ✓ T-423 · Crear la app `second_pass` con su esquema, los hechos de auditoría, los tipos de pedido de la cola y la configuración compartida de la etapa `relectura` (`a18c032a` 2026-12-08, `4b31ed2a` 2026-12-08, `b7bc4b4e` 2026-12-08, `b1364fd3` 2026-12-08, `14ea2d8e` 2026-12-08)
- ✓ T-424 · Preparar la maqueta de las dos pantallas y sus textos como oraciones, para que el responsable la apruebe
- ✓ T-425 · Agregar a la puerta la regla de autorización y al libro el estimador por etapa y el número de la autorización (`39e66686` 2026-12-08, `3723d758` 2026-12-08, `1c7bb1b7` 2026-12-08, `697b713d` 2026-12-08)
- ✓ T-426 · Clasificar con la IA local los documentos de la oferta en la lista cerrada, con segunda lectura de control (`1a4638d1` 2026-12-08, `0b637302` 2026-12-08, `8efab393` 2026-12-08, `db380606` 2026-12-08)
- ✓ T-427 · Elegir los puntos consultables, armar la lista de archivos y autorizar el envío (`ce7d22b8` 2026-12-08, `18feb725` 2026-12-08, `852441a0` 2026-12-08)
- ✓ T-429 · Dar el texto de la subcláusula a la que remite un requisito (`66bbe2dd` 2026-12-08, `f61b205a` 2026-12-08, `3d2fd402` 2026-12-08)
- ✓ T-428 · Armar el pedido externo, interpretar la respuesta con sus citas y guardar la propuesta (`e205e6b1` 2026-12-08, `0bb5ce62` 2026-12-08, `a0aa0e48` 2026-12-08)
- ✓ T-430 · Crear el servicio con salida a internet que atiende la segunda pasada y su archivo de compose (`ec6cccc8` 2026-12-08)
- ✓ T-431 · Hacer la pantalla «Segunda lectura» para ver qué saldría y autorizar (`3020b99d` 2026-12-08)
- ✓ T-432 · Mostrar la propuesta externa en el punto y permitir aceptarla o rechazarla (`483d6e10` 2026-12-08)
- ✓ T-433 · Probar de punta a punta, con el doble del proveedor, que nada sale sin autorización y que apagada la función no cambia nada (`00b364d5` 2026-12-08, `6f9c9826` 2026-12-08, `7bb6a810` 2026-12-08, `b9c027d4` 2026-12-08, `2b7d536c` 2026-12-08)
- ✓ T-434 · Crear el comando de medición de solo lectura con el escáner independiente de la puerta (`50d94139` 2026-12-08, `7c35e39e` 2026-12-08, `3f685600` 2026-12-08)
- ✓ T-437 · Medir con el caso real contra el criterio numérico de la spec
- ✓ T-439 · Desplegar en el piloto con su runbook de habilitación, uso y apagado
- ✓ T-504 · Mostrar en «Segunda lectura» lo que está en curso con el indicador animado y actualizarlo solo (`b69da2f7` 2026-12-11)
- ✓ T-505 · Al terminar, mostrar en «Segunda lectura» el resumen del resultado y llevar a cada punto (`86013dab` 2026-12-11, `9bcff6b2` 2026-12-11)

### Mapa de tareas

```mermaid
flowchart TD
  T423["✓ T-423 · Crear la app second_pass con su esquema, lo…"]:::done
  T424["✓ T-424 · Preparar la maqueta de las dos pantallas y…"]:::done
  T425["✓ T-425 · Agregar a la puerta la regla de autorizació…"]:::done
  T426["✓ T-426 · Clasificar con la IA local los documentos d…"]:::done
  T427["✓ T-427 · Elegir los puntos consultables, armar la li…"]:::done
  T429["✓ T-429 · Dar el texto de la subcláusula a la que rem…"]:::done
  T428["✓ T-428 · Armar el pedido externo, interpretar la res…"]:::done
  T430["✓ T-430 · Crear el servicio con salida a internet que…"]:::done
  T431["✓ T-431 · Hacer la pantalla «Segunda lectura» para ve…"]:::done
  T432["✓ T-432 · Mostrar la propuesta externa en el punto y…"]:::done
  T433["✓ T-433 · Probar de punta a punta, con el doble del p…"]:::done
  T434["✓ T-434 · Crear el comando de medición de solo lectur…"]:::done
  T435["✕ T-435 · Armar el caso inventado y público con los a…"]:::blocked
  T436["✕ T-436 · Medir el corte vertical con el caso inventa…"]:::blocked
  T437["✓ T-437 · Medir con el caso real contra el criterio n…"]:::done
  T438["○ T-438 · Auditar las fallas funcionales y la exposic…"]:::todo
  T439["✓ T-439 · Desplegar en el piloto con su runbook de ha…"]:::done
  T504["✓ T-504 · Mostrar en «Segunda lectura» lo que está en…"]:::done
  T505["✓ T-505 · Al terminar, mostrar en «Segunda lectura» e…"]:::done
  T423 --> T425
  T423 --> T426
  T423 --> T427
  T425 --> T427
  T423 --> T429
  T423 --> T428
  T425 --> T428
  T426 --> T428
  T429 --> T428
  T423 --> T430
  T428 --> T430
  T423 --> T431
  T424 --> T431
  T426 --> T431
  T427 --> T431
  T423 --> T432
  T424 --> T432
  T428 --> T432
  T430 --> T433
  T431 --> T433
  T432 --> T433
  T423 --> T434
  T426 --> T435
  T427 --> T435
  T433 --> T436
  T434 --> T436
  T435 --> T436
  T436 --> T437
  T437 --> T438
  T438 --> T439
  T431 --> T504
  T504 --> T505
  classDef done fill:#1a7f37,stroke:#116329,color:#ffffff
  classDef review fill:#0969da,stroke:#0550ae,color:#ffffff
  classDef active fill:#bf8700,stroke:#7d4e00,color:#ffffff
  classDef blocked fill:#cf222e,stroke:#a40e26,color:#ffffff
  classDef todo fill:#eaeef2,stroke:#8c959f,color:#24292f
```

### Requisitos

| Requisito | Descripción | Tareas | Estado |
|---|---|---|---|
| REQ-215 | El sistema debe ofrecer la segunda pasada solo para los puntos que la evaluación local dejó sin determinar por una causa de lectura. No la ofrece para los que esperan el informe técnico, los que dependen de una consulta externa ni los que ya tienen resultado. | T-424, T-427, T-431, T-435, T-436, T-437 | ✕ bloqueado |
| REQ-216 | Antes de enviar, el sistema debe mostrar al evaluador, por oferta, la lista de archivos que saldrían y la de los que no salen con su motivo, los puntos a consultar, el servicio de destino y el costo estimado. Nada sale sin que el evaluador lo autorice en esa pantalla, para ese procedimiento y esa vez. | T-423, T-424, T-425, T-427, T-430, T-431, T-433, T-434, T-436, T-437, T-438, T-439, T-504, T-505 | ✕ bloqueado |
| REQ-217 | Nunca salen: la hoja de compliance, los documentos que el sistema sugiere como compliance, las respuestas de la Comisión, el informe técnico, los documentos de cumplimiento tributario, previsional o de sanciones y los documentos de identidad de personas. A estos cuatro últimos los reconoce el sistema, que clasifica cada archivo de la oferta con su lectura local en una lista cerrada; un archivo de clasificación dudosa no sale. El evaluador puede quitar de la lista cualquier otro archivo antes de autorizar; no puede agregar uno excluido. | T-423, T-424, T-425, T-426, T-427, T-431, T-434, T-435, T-436, T-437, T-438 | ✕ bloqueado |
| REQ-218 | La respuesta del modelo externo debe quedar en el punto como una propuesta marcada con su origen, con resultado, fundamento y citas. No cambia el resultado vigente: lo decide la Comisión. Una cita que no sea texto literal de un archivo enviado se descarta y el punto lo dice. | T-423, T-424, T-428, T-432, T-433, T-434, T-436, T-437 | ✕ bloqueado |
| REQ-219 | Cuando el requisito remite a otra parte del pliego, el pedido debe llevar también ese texto. | T-429, T-428, T-436, T-437 | ✕ bloqueado |
| REQ-220 | El sistema debe registrar cada envío: quién autorizó, cuándo, qué puntos y qué archivos salieron, a qué servicio, con qué modelo y cuánto costó. Un envío que pasaría el tope de gasto del procedimiento no sale. | T-423, T-424, T-425, T-427, T-428, T-431, T-434, T-436, T-437, T-438 | ✕ bloqueado |
| REQ-221 | La función debe poder apagarse para todo el sistema. Apagada, no aparece en pantalla y la evaluación local no cambia. | T-423, T-424, T-430, T-431, T-432, T-433, T-438, T-439 | ▶ en proceso |

<a id="031"></a>

## 031 · 031 · Vista simple del evaluador

**Etapa actual:** 2 de 7 · Plan · [carpeta](../specs/031-vista-simple)

```mermaid
flowchart LR
  E0["✓ 1. Spec"]:::done --> E1["▶ 2. Plan"]:::active --> E2["○ 3. Tareas"]:::todo --> E3["○ 4. Desarrollo"]:::todo --> E4["○ 5. Verificación"]:::todo --> E5["○ 6. Auditoría"]:::todo --> E6["○ 7. Despliegue"]:::todo
  classDef done fill:#1a7f37,stroke:#116329,color:#ffffff
  classDef review fill:#0969da,stroke:#0550ae,color:#ffffff
  classDef active fill:#bf8700,stroke:#7d4e00,color:#ffffff
  classDef blocked fill:#cf222e,stroke:#a40e26,color:#ffffff
  classDef todo fill:#eaeef2,stroke:#8c959f,color:#24292f
```

### Qué falta

- **Próximo paso:** El planificador entrega `plan.md` (en el carril liviano, el «Plan corto» de la spec); lo aprueba el responsable.

### Qué se hizo

- Etapas completas: Spec.
- ✓ T-442 · Definir la cuenta única de cinco estados, el resumen del evaluador en la portada y en «Evaluación y dictamen», la lista de puntos filtrable y el comando que controla cada número contra su detalle (`7b478c88` 2026-12-09, `ce7b1f52` 2026-12-09, `1b086609` 2026-12-09, `5773d6e5` 2026-12-09, `629780e7` 2026-12-09, `dd0ffe4b` 2026-12-09, `7f2538c5` 2026-12-09)
- ✓ T-443 · Reemplazar los mosaicos de «Pliego y matriz» por la vista simple: documentos, requisitos por tipo que suman el total y accesos directos (`6f286177` 2026-12-09)
- ✓ T-444 · Reemplazar los mosaicos de «Ofertas» por una tarjeta por oferta, la comparación de precios y accesos directos (`22ebe167` 2026-12-09)
- ✓ T-445 · Explicar en pantalla el número de la pestaña del menú y hacer que los botones de «Qué falta» se vean como botones (`6139745d` 2026-12-09, `af51e071` 2026-12-09, `c5e2f26e` 2026-12-09)
- ✓ T-446 · Pasar el Cuadro de cumplimiento a la cuenta única: filtros por los cinco estados y por causa, celdas con el nombre del estado, sin «por decidir» (`1f86f2b5` 2026-12-09)
- ✓ T-447 · Hacer que los accesos directos de las vistas simples se vean como botones (`ca0db5b4` 2026-12-09)
- ✓ T-448 · Escribir el mismo monto igual en el Cuadro, en «Ofertas» y en las observaciones (`f41b1051` 2026-12-09)
- ✓ T-449 · Evitar que el control de grupos del cuadro marque una diferencia cuando no hay ofertas (`94731b4c` 2026-12-09)
- ✓ T-450 · Hacer que el detalle de la portada salga de la cuenta única, igual que el resumen (`b3fa6c82` 2026-12-09)
- ✓ T-451 · Mostrar los cinco estados en las tarjetas de «Ofertas» (`b56d5e5f` 2026-12-09)
- ✓ T-452 · Evitar que el rótulo «Espera un documento» se parta en las tarjetas (`3f0011c4` 2026-12-09)
- ✓ T-453 · Hacer que el detalle de «Evaluación y dictamen» diga lo mismo que el resumen y controlarlo (`887db2b0` 2026-12-09)
- ✓ T-454 · Decir en llano la regla de la confirmación en conjunto, sin su nombre interno (`ef6f2bd3` 2026-12-09)
- ✓ T-455 · Corregir doce puntos de pantalla que salieron de la revisión como usuario con el caso real (`3a68573a` 2026-12-09, `92d2b235` 2026-12-09, `74a49498` 2026-12-09, `90fcb5a0` 2026-12-09, `49873ce5` 2026-12-09, `dce48d8e` 2026-12-09, `8892d270` 2026-12-09, `f1d4c384` 2026-12-09, `a45c667d` 2026-12-09, `2c493a56` 2026-12-09, `f9eeaaf7` 2026-12-09, `ec089c12` 2026-12-09, `902220eb` 2026-12-09, `73a7a5c8` 2026-12-09)
- ✓ T-456 · Hacer que el control de grupos del Cuadro lea el rótulo nuevo del grupo (`9118d638` 2026-12-09)
- ✓ T-457 · Aclarar tres textos de pantalla: tarjeta sin propuesta, páginas leídas con dudas y partes para volver a mirar (`bf7cfc23` 2026-12-09)
- ✓ T-458 · Dejar un solo nombre («Confirmar en conjunto») y ajustar cinco textos y cuentas de exposición (`f7db0c3b` 2026-12-09, `80577693` 2026-12-09, `625950b0` 2026-12-09, `db04f8aa` 2026-12-09, `e0dac166` 2026-12-09, `d3aaec4b` 2026-12-09, `9c8645f8` 2026-12-09, `1f479a3d` 2026-12-09)
- ✓ T-459 · Explicar las marcas de las celdas del Cuadro y estrechar el formato de montos sueltos (`42c0975d` 2026-12-09, `6b09b949` 2026-12-09)
- ✓ T-460 · Decir que el pliego general y su disposición ya están en la normativa, en lugar de «faltan 2» (`2a779b30` 2026-12-09, `d7422be6` 2026-12-09)
- ✓ T-477 · Corregir seis textos de pantalla vistos tras el despliegue de la 032 (decisión de «probablemente cumple», condición entre comillas, evidencia del Portal, montos y nombres de archivo) (`c954bfa6` 2026-12-10)
- ✓ T-511 · La zona «Decisión de la Comisión» va sobre el verde de la marca en la ficha, el detalle del punto y el panel del Cuadro (pedido del responsable del 2026-12-14) (`fa21f78e` 2026-12-14)
- ✓ T-512 · «Accesos directos» en mosaico: icono y una línea de ayuda, dos filas, el más usado primero en oscuro y al doble de ancho (pedido del responsable del 2026-12-14) (`91ecaa14` 2026-12-14)

### Mapa de tareas

```mermaid
flowchart TD
  T442["✓ T-442 · Definir la cuenta única de cinco estados, e…"]:::done
  T443["✓ T-443 · Reemplazar los mosaicos de «Pliego y matriz…"]:::done
  T444["✓ T-444 · Reemplazar los mosaicos de «Ofertas» por un…"]:::done
  T445["✓ T-445 · Explicar en pantalla el número de la pestañ…"]:::done
  T446["✓ T-446 · Pasar el Cuadro de cumplimiento a la cuenta…"]:::done
  T447["✓ T-447 · Hacer que los accesos directos de las vista…"]:::done
  T448["✓ T-448 · Escribir el mismo monto igual en el Cuadro,…"]:::done
  T449["✓ T-449 · Evitar que el control de grupos del cuadro…"]:::done
  T450["✓ T-450 · Hacer que el detalle de la portada salga de…"]:::done
  T451["✓ T-451 · Mostrar los cinco estados en las tarjetas d…"]:::done
  T452["✓ T-452 · Evitar que el rótulo «Espera un documento»…"]:::done
  T453["✓ T-453 · Hacer que el detalle de «Evaluación y dicta…"]:::done
  T454["✓ T-454 · Decir en llano la regla de la confirmación…"]:::done
  T455["✓ T-455 · Corregir doce puntos de pantalla que salier…"]:::done
  T456["✓ T-456 · Hacer que el control de grupos del Cuadro l…"]:::done
  T457["✓ T-457 · Aclarar tres textos de pantalla: tarjeta si…"]:::done
  T458["✓ T-458 · Dejar un solo nombre («Confirmar en conjunt…"]:::done
  T459["✓ T-459 · Explicar las marcas de las celdas del Cuadr…"]:::done
  T460["✓ T-460 · Decir que el pliego general y su disposició…"]:::done
  T477["✓ T-477 · Corregir seis textos de pantalla vistos tra…"]:::done
  T511["✓ T-511 · La zona «Decisión de la Comisión» va sobre…"]:::done
  T512["✓ T-512 · «Accesos directos» en mosaico: icono y una…"]:::done
  T442 --> T443
  T442 --> T444
  T442 --> T445
  T442 --> T446
  T443 --> T447
  T444 --> T447
  T446 --> T448
  T446 --> T449
  T442 --> T450
  T444 --> T451
  T451 --> T452
  T450 --> T453
  T446 --> T454
  T453 --> T455
  T455 --> T456
  T455 --> T457
  T455 --> T458
  T458 --> T459
  T459 --> T460
  T452 --> T511
  T511 --> T512
  classDef done fill:#1a7f37,stroke:#116329,color:#ffffff
  classDef review fill:#0969da,stroke:#0550ae,color:#ffffff
  classDef active fill:#bf8700,stroke:#7d4e00,color:#ffffff
  classDef blocked fill:#cf222e,stroke:#a40e26,color:#ffffff
  classDef todo fill:#eaeef2,stroke:#8c959f,color:#24292f
```

<a id="032"></a>

## 032 · El mismo requisito, tratado igual en todas las ofertas

**Etapa actual:** 4 de 7 · Desarrollo · [carpeta](../specs/032-consistencia-entre-ofertas)

```mermaid
flowchart LR
  E0["✓ 1. Spec"]:::done --> E1["✓ 2. Plan"]:::done --> E2["✓ 3. Tareas"]:::done --> E3["▶ 4. Desarrollo"]:::active --> E4["○ 5. Verificación"]:::todo --> E5["○ 6. Auditoría"]:::todo --> E6["○ 7. Despliegue"]:::todo
  classDef done fill:#1a7f37,stroke:#116329,color:#ffffff
  classDef review fill:#0969da,stroke:#0550ae,color:#ffffff
  classDef active fill:#bf8700,stroke:#7d4e00,color:#ffffff
  classDef blocked fill:#cf222e,stroke:#a40e26,color:#ffffff
  classDef todo fill:#eaeef2,stroke:#8c959f,color:#24292f
```

### Qué falta

- **Próximo paso:** Desarrollar: 1 tarea sin terminar.
- ✕ T-472 · Aplicar las reglas nuevas a las salidas guardadas del caso real, sin evaluar, y contar por causa qué puntos cambiarían (bloqueada)

### Qué se hizo

- Etapas completas: Spec, Plan, Tareas.
- ✓ T-461 · Medir de qué causa viene cada diferencia entre ofertas del caso real, sin modificar nada, y dejar la lista de partida (`4c6cf175` 2026-12-09, `2953ef71` 2026-12-09, `7f520f1c` 2026-12-09)
- ✓ T-462 · Agregar al esquema las dos columnas nuevas, subir la versión de las reglas y copiar los artículos citados a la versión nueva de la matriz (`9d11385a` 2026-12-09, `78e5e2f8` 2026-12-09)
- ✓ T-463 · Leer de la página del Portal qué requisitos de participación se presentan en forma electrónica o en Mesa de Entrada, y completar los procedimientos ya cargados (`3a0d608a` 2026-12-09, `23348e3e` 2026-12-09)
- ✓ T-464 · Decidir el requisito de presentación en papel con el dato del Portal, igual para todas las ofertas, y pasarlo por la segunda lectura (`dac82de0` 2026-12-09, `a2160394` 2026-12-09)
- ✓ T-465 · Tratar «no consta» con la oferta leída completa como condición que no se da, y dejar que la condición mande salvo contradicción (`ba459951` 2026-12-09)
- ✓ T-466 · Hacer que un punto espere la hoja de compliance solo si el pliego nombra una consulta del catálogo, y guardar la opinión del modelo como nota (`472a115a` 2026-12-09)
- ✓ T-467 · Reconocer los artículos que cita un requisito, buscarlos en la base de normativa y guardarlos en la matriz propuesta (`decc1055` 2026-12-09, `30df5afe` 2026-12-09, `b2e96afb` 2026-12-09, `30c00014` 2026-12-09)
- ✓ T-468 · Mostrar en la matriz los artículos asociados a cada requisito, con sus avisos, y permitir quitarlos (`4bc32cdc` 2026-12-09, `6441e7ae` 2026-12-09, `f0981ceb` 2026-12-09)
- ✓ T-469 · Dar al modelo primero los artículos que el requisito cita y registrar cuáles recibió (`1add01fc` 2026-12-09, `b34ab00b` 2026-12-09)
- ✓ T-470 · Mostrar en la ficha del punto qué confirmó y qué no la segunda lectura, las dos conclusiones y la nota del modelo (`4d722f07` 2026-12-10, `bda14672` 2026-12-09)
- ✓ T-471 · Probar que ningún «Cumple» nuevo se salta la segunda lectura y que ninguna regla nueva usa palabras del texto libre del modelo (`a31693a1` 2026-12-09)
- ✓ T-473 · Completar el piloto, abrir la versión nueva de la matriz, evaluar las tres ofertas y medir una sola vez contra el umbral
- ✓ T-474 · Admitir en la base la cita del Portal de clase «requisito de participación», que la regla de presentación necesita guardar (`2b84b22f` 2026-12-09)
- ✓ T-475 · Mandar a «Para revisar» el punto cuya condición quedó «no se da» por un «no consta» con párrafo copiado y sin nada del tema en la lectura del requisito (`a44a73b1` 2026-12-09)
- ✓ T-476 · Mandar a revisión el «no consta» con párrafo escrito y no encontrado, guardar en campos cerrados la respuesta del control local y usarla en la ficha, y poner al día la medición (`b09ef546` 2026-12-10, `f52596a9` 2026-12-10, `a4a93194` 2026-12-10, `a7913ade` 2026-12-10)

### Mapa de tareas

```mermaid
flowchart TD
  T461["✓ T-461 · Medir de qué causa viene cada diferencia en…"]:::done
  T462["✓ T-462 · Agregar al esquema las dos columnas nuevas,…"]:::done
  T463["✓ T-463 · Leer de la página del Portal qué requisitos…"]:::done
  T464["✓ T-464 · Decidir el requisito de presentación en pap…"]:::done
  T465["✓ T-465 · Tratar «no consta» con la oferta leída comp…"]:::done
  T466["✓ T-466 · Hacer que un punto espere la hoja de compli…"]:::done
  T467["✓ T-467 · Reconocer los artículos que cita un requisi…"]:::done
  T468["✓ T-468 · Mostrar en la matriz los artículos asociado…"]:::done
  T469["✓ T-469 · Dar al modelo primero los artículos que el…"]:::done
  T470["✓ T-470 · Mostrar en la ficha del punto qué confirmó…"]:::done
  T471["✓ T-471 · Probar que ningún «Cumple» nuevo se salta l…"]:::done
  T472["✕ T-472 · Aplicar las reglas nuevas a las salidas gua…"]:::blocked
  T473["✓ T-473 · Completar el piloto, abrir la versión nueva…"]:::done
  T474["✓ T-474 · Admitir en la base la cita del Portal de cl…"]:::done
  T475["✓ T-475 · Mandar a «Para revisar» el punto cuya condi…"]:::done
  T476["✓ T-476 · Mandar a revisión el «no consta» con párraf…"]:::done
  T462 --> T463
  T463 --> T464
  T462 --> T467
  T467 --> T468
  T467 --> T469
  T464 --> T470
  T465 --> T470
  T466 --> T470
  T464 --> T471
  T465 --> T471
  T466 --> T471
  T461 --> T472
  T463 --> T472
  T464 --> T472
  T465 --> T472
  T466 --> T472
  T467 --> T472
  T468 --> T472
  T469 --> T472
  T470 --> T472
  T471 --> T472
  T461 --> T473
  T472 --> T473
  T462 --> T474
  T465 --> T475
  T470 --> T476
  T471 --> T476
  T475 --> T476
  classDef done fill:#1a7f37,stroke:#116329,color:#ffffff
  classDef review fill:#0969da,stroke:#0550ae,color:#ffffff
  classDef active fill:#bf8700,stroke:#7d4e00,color:#ffffff
  classDef blocked fill:#cf222e,stroke:#a40e26,color:#ffffff
  classDef todo fill:#eaeef2,stroke:#8c959f,color:#24292f
```

### Requisitos

| Requisito | Descripción | Tareas | Estado |
|---|---|---|---|
| REQ-233 | El sistema debe leer de la página del procedimiento del Portal, por cada requisito que el Portal lista, si requiere documentación electrónica o presentación en Mesa de Entrada, y decidir con ese dato el requisito del pliego que exige presentar en papel solo cuando el Portal lo indica: si ninguno la pide, «Cumple» propuesto con el dato del Portal como evidencia; si alguno la pide, «Para revisar» con la pregunta concreta. El resultado es el mismo para todas las ofertas. | T-461, T-462, T-463, T-464, T-472, T-473, T-474 | ✕ bloqueado |
| REQ-234 | Cuando la lectura responde «no consta» a la condición de un requisito y la oferta se leyó completa, la condición «no se da», haya o no un párrafo copiado junto a la respuesta. El párrafo se muestra en la ficha como lo que el sistema miró. Si hay párrafo copiado y la lectura del requisito no muestra nada sobre el tema, el punto no se propone «No aplica»: va a «Para revisar» con el párrafo a la vista (ADR-0104, punto 9). | T-461, T-465, T-472, T-473, T-475, T-476 | ✕ bloqueado |
| REQ-235 | Si la condición de un requisito no se da, con cita o con dato del Portal, el punto es «No aplica» propuesto aunque la lectura del requisito haya concluido «cumple». Si la lectura concluyó «no cumple», el punto va a «Para revisar» y la ficha muestra las dos conclusiones. | T-461, T-465, T-470, T-472, T-473 | ✕ bloqueado |
| REQ-236 | La tarjeta de un punto «Probablemente cumple, a verificar» o «Probablemente no cumple, a verificar» debe decir en una frase qué confirmó la segunda lectura y qué parte no. El resultado y su cuenta no cambian (REQ-224). | T-470, T-473, T-476 | ✓ cubierto |
| REQ-237 | Un punto queda como consulta externa (espera la hoja de compliance) solo si el texto del pliego nombra una consulta del catálogo, y entonces rige para todas las ofertas. Si el modelo opina que algo se verifica afuera, eso se muestra como nota en la ficha y el punto sigue su lectura. Todo punto que espera la hoja dice qué consulta espera. | T-461, T-466, T-470, T-472, T-473 | ✕ bloqueado |
| REQ-238 | Cuando el texto de un requisito cita un artículo de una norma que está en la base de normativa, el sistema debe asociar ese artículo al requisito al armar la matriz, mostrarlo en la matriz para que la Comisión lo confirme o lo quite, y dárselo al modelo al evaluar antes que los artículos genéricos. Si la norma citada no está en la base, la matriz lo avisa. | T-461, T-462, T-467, T-468, T-469, T-472, T-473 | ✕ bloqueado |
| REQ-239 | Ninguno de estos cambios puede proponer «Cumple» sin pasar por la segunda lectura cuando ella corresponde, ni apoyar una regla en palabras del texto libre que escribe el modelo (ADR-0095). | T-461, T-464, T-465, T-471, T-472, T-473, T-476 | ✕ bloqueado |

<a id="033"></a>

## 033 · Segunda lectura externa de los «Cumple», con las protecciones de la relectura

**Etapa actual:** 7 de 7 · Despliegue · [carpeta](../specs/033-segunda-lectura-externa-protegida)

```mermaid
flowchart LR
  E0["✓ 1. Spec"]:::done --> E1["✓ 2. Plan"]:::done --> E2["✓ 3. Tareas"]:::done --> E3["✓ 4. Desarrollo"]:::done --> E4["✓ 5. Verificación"]:::done --> E5["✓ 6. Auditoría"]:::done --> E6["▶ 7. Despliegue"]:::active
  classDef done fill:#1a7f37,stroke:#116329,color:#ffffff
  classDef review fill:#0969da,stroke:#0550ae,color:#ffffff
  classDef active fill:#bf8700,stroke:#7d4e00,color:#ffffff
  classDef blocked fill:#cf222e,stroke:#a40e26,color:#ffffff
  classDef todo fill:#eaeef2,stroke:#8c959f,color:#24292f
```

### Qué falta

- **Próximo paso:** Despliegue: lo prepara el implementador y lo aprueba el responsable.

### Qué se hizo

- Etapas completas: Spec, Plan, Tareas, Desarrollo, Verificación, Auditoría.
- ✓ T-478 · Contar, sin modificar nada ni enviar nada, cuántos «Cumple» del caso real son candidatos, cuáles se descartan y por qué causa, cuántos documentos citados ya tienen clase y cuántas decisiones de la Comisión hay
- ✓ T-479 · Agregar al esquema la etapa de la autorización y el pedido de cola de la segunda lectura (`467a86e3` 2026-12-10)
- ✓ T-480 · Hacer que la puerta exija la autorización también a esta etapa, la deje solo en modo directo y excluya los documentos de clase reservada o sin clasificar (`28d47e54` 2026-12-10)
- ✓ T-481 · Hacer que el verificador use la decisión previa y la autorización, guarde solo los puntos enviados sin pisar decisiones de la Comisión y no envíe dentro de una evaluación completa (`dd01ca2e` 2026-12-10, `fbfe81c5` 2026-12-10, `c29b32b3` 2026-12-10)
- ✓ T-482 · Armar la lista de lo que saldría, con su costo estimado, y la autorización del evaluador para esta etapa (`bf8aca76` 2026-12-10, `4b2bb31e` 2026-12-10)
- ✓ T-483 · Hacer que el servicio con salida atienda el pedido: enviar punto por punto, guardar todo en una transacción y permitir reintentar sin pagar de nuevo (`a9fcba46` 2026-12-10, `c8436416` 2026-12-10, `51e13b61` 2026-12-10, `5eaddd96` 2026-12-10)
- ✓ T-484 · Mostrar en la sección «Evaluación y dictamen» el mosaico de la segunda lectura, con la lista, el aviso, el costo y el botón para autorizar (`7daf72cc` 2026-12-10, `688e0761` 2026-12-10, `7f74979c` 2026-12-10)
- ✓ T-485 · Probar que no queda un tercer camino por el que esta etapa envíe algo sin autorización ni protección por clase (`16f2a444` 2026-12-10)
- ✓ T-486 · Poner al día los comentarios del servicio de envío y el instructivo para que nombren las dos etapas (`69986873` 2026-12-10, `34bc0a02` 2026-12-10)
- ✓ T-487 · Calcular, sin enviar nada, lo que saldría de los 8 puntos del caso real y comprobar que el mensaje de cada uno no cambió
- ✓ T-488 · Desplegar al piloto, dejar que un evaluador autorice y haga el envío real desde la pantalla y medir una sola vez contra el umbral
- ✓ T-502 · Poner arriba de la lista de puntos, en «Evaluación y dictamen», el recuadro con los accesos a la segunda lectura con un modelo externo (`e2f43d14` 2026-12-11, `0e9f5f28` 2026-12-11)
- ✓ T-503 · Mostrar el envío en curso con un indicador animado, el paso actual y el tiempo, y actualizarlo solo (`9185ba16` 2026-12-11, `09950846` 2026-12-11)

### Mapa de tareas

```mermaid
flowchart TD
  T478["✓ T-478 · Contar, sin modificar nada ni enviar nada,…"]:::done
  T479["✓ T-479 · Agregar al esquema la etapa de la autorizac…"]:::done
  T480["✓ T-480 · Hacer que la puerta exija la autorización t…"]:::done
  T481["✓ T-481 · Hacer que el verificador use la decisión pr…"]:::done
  T482["✓ T-482 · Armar la lista de lo que saldría, con su co…"]:::done
  T483["✓ T-483 · Hacer que el servicio con salida atienda el…"]:::done
  T484["✓ T-484 · Mostrar en la sección «Evaluación y dictame…"]:::done
  T485["✓ T-485 · Probar que no queda un tercer camino por el…"]:::done
  T486["✓ T-486 · Poner al día los comentarios del servicio d…"]:::done
  T487["✓ T-487 · Calcular, sin enviar nada, lo que saldría d…"]:::done
  T488["✓ T-488 · Desplegar al piloto, dejar que un evaluador…"]:::done
  T502["✓ T-502 · Poner arriba de la lista de puntos, en «Eva…"]:::done
  T503["✓ T-503 · Mostrar el envío en curso con un indicador…"]:::done
  T479 --> T480
  T480 --> T481
  T479 --> T482
  T480 --> T482
  T481 --> T483
  T482 --> T483
  T482 --> T484
  T483 --> T484
  T481 --> T485
  T483 --> T485
  T483 --> T486
  T482 --> T487
  T483 --> T487
  T484 --> T488
  T485 --> T488
  T486 --> T488
  T487 --> T488
  T484 --> T502
  T484 --> T503
  classDef done fill:#1a7f37,stroke:#116329,color:#ffffff
  classDef review fill:#0969da,stroke:#0550ae,color:#ffffff
  classDef active fill:#bf8700,stroke:#7d4e00,color:#ffffff
  classDef blocked fill:#cf222e,stroke:#a40e26,color:#ffffff
  classDef todo fill:#eaeef2,stroke:#8c959f,color:#24292f
```

### Requisitos

| Requisito | Descripción | Tareas | Estado |
|---|---|---|---|
| REQ-240 | La segunda lectura externa de los «Cumple» no debe enviar ningún texto de un documento cuya clase sea identidad, tributario, previsional, sanciones o compliance. El punto que cite un documento así no se envía y queda registrado con el motivo. Un documento sin clasificar se trata como reservado. | T-478, T-480, T-481, T-482, T-484, T-485, T-487, T-488 | ✓ cubierto |
| REQ-241 | Nada de esta etapa sale sin una autorización de un evaluador dada en pantalla para ese procedimiento. Antes de autorizar, la pantalla muestra: cuántos puntos se enviarían y cuáles, de qué documentos de cada oferta sale cada cita y su clase, los puntos que no se envían y por qué, el costo estimado y el tope, y un aviso claro de que el texto citado y el nombre de los documentos salen tal cual, sin reemplazar nombres ni datos de contacto. La autorización queda registrada con quién, cuándo y para qué puntos. | T-479, T-480, T-482, T-484, T-485, T-486, T-487, T-488, T-502 | ✓ cubierto |
| REQ-242 | El evaluador debe poder pedir esta segunda lectura desde la pantalla sobre una evaluación ya guardada, sin volver a evaluar. Corre en el proceso del sistema que ya tiene permitida la salida externa, no en el que lee las ofertas. | T-479, T-483, T-484, T-486, T-488, T-503 | ✓ cubierto |
| REQ-243 | El resultado se agrega sin borrar nada: cada punto enviado queda con la respuesta de la segunda lectura; el que no se confirma pasa a «Probablemente cumple, a verificar» con lo que faltó (REQ-236). Las decisiones que la Comisión ya haya tomado sobre un punto no se pierden ni se pisan. | T-478, T-481, T-483, T-488 | ✓ cubierto |
| REQ-244 | La etapa respeta los topes de gasto vigentes y se detiene sin enviar si el costo estimado los supera. Si una respuesta falla, no queda un resultado a medias: o se guarda todo el lote del procedimiento o no se guarda nada, y se puede reintentar sin pagar de nuevo lo ya respondido. | T-478, T-480, T-481, T-482, T-483, T-484, T-487, T-488 | ✓ cubierto |
| REQ-245 | La misma protección por clase de documento rige si la etapa corre dentro de una evaluación completa. No puede quedar un camino de esta etapa que salga sin REQ-240 y REQ-241. | T-480, T-481, T-485, T-488 | ✓ cubierto |

<a id="034"></a>

## 034 · «Probablemente cumple» y «Probablemente no cumple», a la vista

**Etapa actual:** Terminada · [carpeta](../specs/034-probables-a-la-vista)

```mermaid
flowchart LR
  E0["✓ 1. Spec"]:::done --> E1["✓ 2. Plan"]:::done --> E2["✓ 3. Tareas"]:::done --> E3["✓ 4. Desarrollo"]:::done --> E4["✓ 5. Verificación"]:::done --> E5["✓ 6. Auditoría"]:::done --> E6["✓ 7. Despliegue"]:::done
  classDef done fill:#1a7f37,stroke:#116329,color:#ffffff
  classDef review fill:#0969da,stroke:#0550ae,color:#ffffff
  classDef active fill:#bf8700,stroke:#7d4e00,color:#ffffff
  classDef blocked fill:#cf222e,stroke:#a40e26,color:#ffffff
  classDef todo fill:#eaeef2,stroke:#8c959f,color:#24292f
```

### Qué falta

- **Próximo paso:** Feature terminada.

### Qué se hizo

- Etapas completas: Spec, Plan, Tareas, Desarrollo, Verificación, Auditoría, Despliegue.
- ✓ T-490 · Escribir la función única que clasifica un punto como probable a partir de lo ya guardado, y sumar su conteo al comando de medición (`c335bcba` 2026-12-10, `ad6c9c73` 2026-12-10, `8a773e5d` 2026-12-10)
- ✓ T-491 · Ensayar la función, solo lectura, sobre la evaluación guardada del caso real y comparar con los diez puntos de la spec
- ✓ T-492 · Llevar la cuenta única de cinco a siete resultados y hacer que todas las pantallas lean la clasificación de la misma función (`e15d24a1` 2026-12-10, `e4865ed0` 2026-12-10, `327fb1e2` 2026-12-10, `6edbf023` 2026-12-10, `478d81e8` 2026-12-10)
- ✓ T-493 · Mostrar los siete resultados en el resumen, la tabla por oferta, «Ofertas», las listas, «Qué falta para dictaminar», la portada y el menú (`c0fcb4fa` 2026-12-10, `ff0752a6` 2026-12-10)
- ✓ T-494 · Mostrar los dos resultados probables en el Cuadro de cumplimiento, con sus filtros, marcas y resumen por oferta (`577570f4` 2026-12-10, `923ea5a6` 2026-12-10)
- ✓ T-495 · Mostrar los dos resultados probables en las pantallas de detalle, los mosaicos y las donas (`4eea89d2` 2026-12-10, `4ea81d0b` 2026-12-10)
- ✓ T-496 · Decir en la ficha de un probable qué evidencia hay y cuál es la duda, y registrar la decisión de la Comisión cuando lo confirma (`5bad604e` 2026-12-10, `3a41dd8f` 2026-12-10, `523def81` 2026-12-10, `8ca97be6` 2026-12-10)
- ✓ T-497 · Dar color y marca propios a los dos resultados probables en todas las pantallas (`76c8aace` 2026-12-10, `246ac636` 2026-12-10, `24d5ef26` 2026-12-10, `eb88eb18` 2026-12-10)
- ✓ T-498 · Hacer que los controles de números comparen los siete resultados entre pantallas (`c4e5eac9` 2026-12-10, `7291cb70` 2026-12-10)
- ✓ T-499 · Desplegar sin volver a evaluar, medir una vez contra el umbral y mirar las pantallas en el piloto

### Mapa de tareas

```mermaid
flowchart TD
  T490["✓ T-490 · Escribir la función única que clasifica un…"]:::done
  T491["✓ T-491 · Ensayar la función, solo lectura, sobre la…"]:::done
  T492["✓ T-492 · Llevar la cuenta única de cinco a siete res…"]:::done
  T493["✓ T-493 · Mostrar los siete resultados en el resumen,…"]:::done
  T494["✓ T-494 · Mostrar los dos resultados probables en el…"]:::done
  T495["✓ T-495 · Mostrar los dos resultados probables en las…"]:::done
  T496["✓ T-496 · Decir en la ficha de un probable qué eviden…"]:::done
  T497["✓ T-497 · Dar color y marca propios a los dos resulta…"]:::done
  T498["✓ T-498 · Hacer que los controles de números comparen…"]:::done
  T499["✓ T-499 · Desplegar sin volver a evaluar, medir una v…"]:::done
  T490 --> T491
  T490 --> T492
  T491 --> T492
  T492 --> T493
  T492 --> T494
  T492 --> T495
  T492 --> T496
  T492 --> T497
  T493 --> T498
  T494 --> T498
  T495 --> T498
  T496 --> T499
  T497 --> T499
  T498 --> T499
  classDef done fill:#1a7f37,stroke:#116329,color:#ffffff
  classDef review fill:#0969da,stroke:#0550ae,color:#ffffff
  classDef active fill:#bf8700,stroke:#7d4e00,color:#ffffff
  classDef blocked fill:#cf222e,stroke:#a40e26,color:#ffffff
  classDef todo fill:#eaeef2,stroke:#8c959f,color:#24292f
```

### Requisitos

| Requisito | Descripción | Tareas | Estado |
|---|---|---|---|
| REQ-246 | Un punto es «Probablemente cumple» cuando el sistema no puede darlo por «Cumple», hay evidencia para cumple (alguna lectura concluyó «cumple» y encontró una cita en la oferta, o hay un dato del Portal que lo apoya) y no hay evidencia para no cumple (ninguna lectura ni condición dio «no cumple», y no hay una contradicción registrada entre lecturas ni entre la lectura y la condición del requisito). | T-490 | ✓ cubierto |
| REQ-247 | Un punto es «Probablemente no cumple» cuando el sistema no puede darlo por «No cumple», hay evidencia para no cumple y no hay evidencia para cumple. | T-490 | ✓ cubierto |
| REQ-248 | Con evidencia en los dos sentidos, o sin ninguna, el punto sigue «Para revisar» con su motivo de hoy. Cuando hay evidencia en los dos sentidos, la ficha muestra las dos. | T-490, T-496 | ✓ cubierto |
| REQ-249 | «Probablemente cumple» y «Probablemente no cumple» se muestran y se cuentan como resultados propios, junto a «Cumple», «No cumple», «No aplica», «Para revisar» y «Espera un documento», en todas las pantallas donde hoy se ven los cinco: resumen del procedimiento, tabla por oferta, tarjetas de «Ofertas», listas de puntos y sus filtros, Cuadro de cumplimiento y «Qué falta para dictaminar». Los siete suman el total de puntos, igual en todas las pantallas. | T-492, T-493, T-494, T-495, T-497, T-498, T-499 | ✓ cubierto |
| REQ-250 | Un «probable» no cuenta como «Cumple» ni como «No cumple», no entra en la confirmación en conjunto y queda pendiente de la decisión de la Comisión, que lo confirma, lo corrige o lo rechaza desde su ficha. | T-492, T-496 | ✓ cubierto |
| REQ-251 | La ficha de un «probable» dice en una oración qué evidencia hay y cuál es la duda. | T-496 | ✓ cubierto |
| REQ-252 | La clasificación sale de campos cerrados de lo ya guardado y se aplica a la evaluación existente sin volver a evaluar. Los puntos que esperan el informe técnico o la hoja de compliance no cambian. Ninguna regla se apoya en palabras del texto libre del modelo. | T-490, T-491, T-492, T-499 | ✓ cubierto |

<a id="035"></a>

## 035 · Evi al día, con preguntas de la pantalla y respuesta por punto

**Etapa actual:** 6 de 7 · Auditoría · [carpeta](../specs/035-evi-al-dia-y-por-punto)

```mermaid
flowchart LR
  E0["✓ 1. Spec"]:::done --> E1["✓ 2. Plan"]:::done --> E2["✓ 3. Tareas"]:::done --> E3["✓ 4. Desarrollo"]:::done --> E4["✓ 5. Verificación"]:::done --> E5["▶ 6. Auditoría"]:::active --> E6["○ 7. Despliegue"]:::todo
  classDef done fill:#1a7f37,stroke:#116329,color:#ffffff
  classDef review fill:#0969da,stroke:#0550ae,color:#ffffff
  classDef active fill:#bf8700,stroke:#7d4e00,color:#ffffff
  classDef blocked fill:#cf222e,stroke:#a40e26,color:#ffffff
  classDef todo fill:#eaeef2,stroke:#8c959f,color:#24292f
```

### Qué falta

- **Próximo paso:** Auditoría: dictamen del auditor en `docs/auditorias/`.

### Qué se hizo

- Etapas completas: Spec, Plan, Tareas, Desarrollo, Verificación.
- ✓ T-500 · Poner la guía de Evi al día, ofrecer las preguntas de la pantalla abierta y pasarle al modelo local el punto por el que se pregunta, con la instrucción nueva (`b3c48908` 2026-12-11, `4d996826` 2026-12-11, `b9bf8902` 2026-12-11)
- ✓ T-501 · Medir una vez con la IA local y el procedimiento del piloto contra el umbral de la spec, y desplegar

### Mapa de tareas

```mermaid
flowchart TD
  T500["✓ T-500 · Poner la guía de Evi al día, ofrecer las pr…"]:::done
  T501["✓ T-501 · Medir una vez con la IA local y el procedim…"]:::done
  T500 --> T501
  classDef done fill:#1a7f37,stroke:#116329,color:#ffffff
  classDef review fill:#0969da,stroke:#0550ae,color:#ffffff
  classDef active fill:#bf8700,stroke:#7d4e00,color:#ffffff
  classDef blocked fill:#cf222e,stroke:#a40e26,color:#ffffff
  classDef todo fill:#eaeef2,stroke:#8c959f,color:#24292f
```

### Requisitos

| Requisito | Descripción | Tareas | Estado |
|---|---|---|---|
| REQ-253 | La guía de Evi nombra y explica lo que hoy muestran las pantallas, con los mismos nombres: los siete resultados de un punto («Cumple», «Probablemente cumple», «No cumple», «Probablemente no cumple», «No aplica», «Para revisar», «En espera» con el nombre exacto de la pantalla), cómo se confirma un probable, las observaciones, y la segunda lectura de los «Cumple» (qué sale, qué nunca sale y que solo sale lo que el evaluador autoriza). No queda en la guía ningún nombre que las pantallas ya no usan. | T-500 | ✓ cubierto |
| REQ-254 | Las preguntas de ejemplo que ofrece Evi son las de la pantalla desde la que se abre: procedimiento, pliego y matriz, ofertas, cuadro de cumplimiento, ficha de un punto, evaluación y dictamen, normativas, y las generales cuando no hay procedimiento abierto. Tres por pantalla. En la ficha de un punto, las preguntas nombran ese punto. | T-500 | ✓ cubierto |
| REQ-255 | Con un procedimiento abierto, si la pregunta nombra un punto (por número de requisito, con o sin número de oferta) o Evi se abrió desde la ficha de un punto, Evi recibe lo que el sistema ya muestra de ese punto (el requisito, el resultado con su nombre de pantalla, la oración de opinión del sistema con su evidencia y, si la hay, la decisión de la Comisión) y responde sobre ese punto. Si la pregunta nombra un requisito sin oferta, recibe el punto de cada oferta. Sin punto nombrado, recibe además la cuenta de los siete resultados por oferta. Lo que recibe sale de lo mismo que arman las pantallas, no de un cálculo propio. | T-500, T-501 | ✓ cubierto |
| REQ-256 | Evi sigue sin decidir ni recomendar: cuenta qué propone el sistema para el punto y por qué, y dice que la decisión es de la Comisión. No nombra a los oferentes (dice «Oferta N»). Todo se procesa con la IA local; nada sale del equipo. La respuesta dice en qué se basó. | T-500, T-501 | ✓ cubierto |
| REQ-257 | El punto se identifica por datos cerrados: los números de la pregunta contrastados con la matriz validada y las ofertas del procedimiento, o el punto de la pantalla. Un número que no existe no trae ningún punto y Evi lo dice. El registro de cada pregunta guarda qué puntos se le pasaron. | T-500 | ✓ cubierto |

<a id="036"></a>

## 036 · Los puntos externos se resuelven con la hoja de compliance cargada

**Etapa actual:** Terminada · [carpeta](../specs/036-externos-con-la-hoja-cargada)

```mermaid
flowchart LR
  E0["✓ 1. Spec"]:::done --> E1["✓ 2. Plan"]:::done --> E2["✓ 3. Tareas"]:::done --> E3["✓ 4. Desarrollo"]:::done --> E4["✓ 5. Verificación"]:::done --> E5["✓ 6. Auditoría"]:::done --> E6["✓ 7. Despliegue"]:::done
  classDef done fill:#1a7f37,stroke:#116329,color:#ffffff
  classDef review fill:#0969da,stroke:#0550ae,color:#ffffff
  classDef active fill:#bf8700,stroke:#7d4e00,color:#ffffff
  classDef blocked fill:#cf222e,stroke:#a40e26,color:#ffffff
  classDef todo fill:#eaeef2,stroke:#8c959f,color:#24292f
```

### Qué falta

- **Próximo paso:** Feature terminada.

### Qué se hizo

- Etapas completas: Spec, Plan, Tareas, Desarrollo, Verificación, Auditoría, Despliegue.
- ✓ T-506 · Redactar la instrucción `hoja-v1`, registrarla con sus controles y subir las reglas a `reglas-v26` (`1821a8d8` 2026-12-13)
- ✓ T-507 · Leer el punto externo con hoja en un pedido propio, solo con la hoja, y resolverlo por sus condiciones citadas (`430e6eb2` 2026-12-13)
- ✓ T-508 · Probar que el resultado no depende del reparto de la oferta, que la condición manda y que sin hoja nada cambia (`2c06f483` 2026-12-13)
- ✓ T-509 · Decirle al contraste que la cita viene de la hoja de la Comisión y rotular «la hoja no trata este chequeo» solo cuando la lectura dijo que no consta (`9151d052` 2026-12-13, `e36c68ac` 2026-12-13)

### Mapa de tareas

```mermaid
flowchart TD
  T506["✓ T-506 · Redactar la instrucción hoja-v1, registrarl…"]:::done
  T507["✓ T-507 · Leer el punto externo con hoja en un pedido…"]:::done
  T508["✓ T-508 · Probar que el resultado no depende del repa…"]:::done
  T509["✓ T-509 · Decirle al contraste que la cita viene de l…"]:::done
  T506 --> T507
  T507 --> T508
  T508 --> T509
  classDef done fill:#1a7f37,stroke:#116329,color:#ffffff
  classDef review fill:#0969da,stroke:#0550ae,color:#ffffff
  classDef active fill:#bf8700,stroke:#7d4e00,color:#ffffff
  classDef blocked fill:#cf222e,stroke:#a40e26,color:#ffffff
  classDef todo fill:#eaeef2,stroke:#8c959f,color:#24292f
```

### Requisitos

| Requisito | Descripción | Tareas | Estado |
|---|---|---|---|
| REQ-258 | Un punto que el pliego marca como consulta externa (catálogo de REQ-237) y cuya oferta tiene hoja de compliance se resuelve con lo que la hoja asienta para ese control: «Cumple» si asienta que cumple, «No cumple» si asienta que no cumple. El resultado lleva como cita la oración literal de la hoja. | T-506, T-507, T-509 | ✓ cubierto |
| REQ-259 | Para resolver ese punto, la fuente de la verificación es la hoja. Lo que la oferta declare o acompañe sobre el mismo control no lo resuelve ni lo contradice. El resultado no cambia por la cantidad de documentos de la oferta ni por cómo se repartan para leerlos. | T-506, T-508 | ✓ cubierto |
| REQ-260 | Si la hoja no trata el control que pide el punto, o lo asienta como pendiente, el punto queda «no determinado» con la explicación de que la hoja no lo trata (la de REQ-073). El sistema no completa ni infiere el control. | T-506, T-507, T-509 | ✓ cubierto |
| REQ-261 | Un «Cumple» o «No cumple» apoyado en la hoja exige que la cita se ubique en el texto leído de la hoja. Si no se ubica, el punto no se da por resuelto: queda «no determinado» y lo dice. | T-506, T-507, T-509 | ✓ cubierto |
| REQ-262 | Un punto externo que además está condicionado (por ejemplo, «en caso de póliza electrónica») conserva lo que ya vale para las condiciones: si la condición no se da, «No aplica»; si se da, se resuelve con la hoja según REQ-258. | T-508 | ✓ cubierto |
| REQ-263 | Sin hoja cargada nada cambia: el punto espera con «Falta la hoja de compliance» (REQ-063). Los puntos que el pliego no marca como externos no cambian con esta feature. | T-508 | ✓ cubierto |
