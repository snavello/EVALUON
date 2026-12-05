# Hoja de ruta de EVALUON

Estado: aprobada · Fecha: 2026-10-03 · Aprobó: responsable del proyecto · Versión 2, reformulada según el ADR-0008 · Ajuste: 2026-10-03, feature 009 (ADR-0016), decisión del responsable · Reordenada: 2026-10-03, el núcleo (003, 008, 004) antes que la 005 y la 009 (ADR-0017), decisión del responsable · 2026-10-03: feature 010, asistente técnico, como mejora futura, decisión del responsable · 2026-10-07: feature 014, aplicación por secciones, decisión del responsable (ADR-0047) · 2026-10-04: feature 011, pautas para documentos legibles por IA, como etapa posterior, decisión del responsable · 2026-10-10: feature 015, uso y elección del modelo, decisión del responsable · 2026-10-14: feature 016, calidad medible con verdad ampliada, instrucciones simples y modelos externos por clase de dato, decisión del responsable (ADR-0065) · 2026-10-21: feature 017, tableros de primer nivel y estética nueva, decisión del responsable

Las features del proyecto, en el orden en que se construyen. Cada una tiene su carpeta en `specs/` cuando se empieza a trabajar. El tablero (`docs/tablero.md`) lee esta tabla para mostrar el mapa del proyecto.

El eje es el **procedimiento de compra**: su fecha de autorización (que fija el régimen aplicable), su pliego borrador y su pliego final, sus ofertas, sus hojas de compliance y su evaluación. Todo lo que el sistema hace cuelga de un procedimiento.

| N.º | Feature | Qué entrega | Depende de |
|---|---|---|---|
| 001 | Normativa consultable con cita | Las normas de compras cargadas, versionadas y consultables, con cada respuesta respaldada por el artículo que la sostiene | — |
| 003 | Procedimiento, pliego final y matriz de cumplimiento | El procedimiento con su fecha de autorización; la carga del pliego final publicado; la matriz de cumplimiento (requisitos formales, económicos y técnicos que debe cumplir la oferta, cada uno con su cita al pliego) armada desde el pliego final y validada por la Comisión | 001 |
| 008 | Ofertas y ficha por oferta | La carga de cada oferta en varios documentos (PDF con texto o escaneado) y una ficha por oferta: síntesis de lo ofrecido frente a cada requisito de la matriz, con los documentos y fragmentos que lo respaldan | 003 |
| 012 | Importación asistida desde el Portal de Compras | El sistema explora la página pública del proceso en el Portal de Compras (datos, renglones, documentos, ofertas con totales, garantías y cotización por renglón), propone la carga y la Comisión la aprueba en el momento; revisión periódica de los procesos en curso | 003, 008 |

| 013 | Recorrido del procedimiento (aplicación mínima) | Una entrada con los procedimientos y, por procedimiento, sus etapas en orden con su estado, el avance en vivo de lo que corre en segundo plano y el acceso a cada decisión de la Comisión | 003, 004, 008, 012 |
| 014 | Aplicación por secciones | La aplicación organizada en cinco secciones sin orden obligatorio (procedimiento, pliego y matriz, ofertas, evaluación y dictamen, normativas), cada una con subir archivos o tomarlos del Portal; reemplaza la organización por etapas de la 013 (ADR-0047) | 013 |
| 015 | Uso y elección del modelo | Corregir cómo se usa el modelo (instrucciones, citas de oración completa, encabezados, dato del Portal, preguntas a la Comisión) y comparar modelos locales con el uso corregido, para que la matriz propuesta y la evaluación sirvan a la Comisión (decisión del responsable del 2026-10-10) | 003, 004, 014 |
| 016 | Calidad medible y modelos por clase de dato | Verdad celda por celda para más casos públicos, instrucciones y reglas simplificadas, y uso medido de un modelo externo por etapa (matriz, verificación de citas) solo donde mejora, con lo reservado siempre local (ADR-0065); se trabaja en un clon aparte del piloto | 004, 015 |
| 017 | Tableros de primer nivel y estética nueva | Cada sección abre con un tablero de información agregada y el detalle se despliega debajo del mosaico; ingreso con pendiente general, orden económico y plazos; estética negro, grises y blanco con verde lima, selector de tema, fotos del perfil con tono unificado y avance de los procesos largos (decisión del responsable del 2026-10-21) | 014 |
| 018 | El proceso a la vista | Inicio con la lista de procedimientos y sus acciones, portada del procedimiento como foto del estado de los siete pasos (varios en curso a la vez) y cuadro de cumplimiento requisitos por ofertas con pliego y oferta lado a lado; solo cambia la exposición (decisión del responsable del 2026-11-17) | 017 |
| 019 | Las filas técnicas se deciden solo con el ok del informe técnico | El sistema rechaza y deja anotado todo pedido de confirmar, corregir o rechazar un cruce de una fila técnica por renglón, llegue por donde llegue; la pantalla no cambia (decisión del responsable del 2026-11-18, carril completo) | 004 |
| 020 | Evi, la guía del procedimiento | Un botón en cada pantalla abre el circuito de los siete pasos con «Usted está aquí», la explicación de cada paso y qué hacer en ese procedimiento; textos fijos, sin IA (decisión del responsable del 2026-11-18, carril liviano). Las preguntas respondidas por la IA local quedan para una segunda entrega experimental | 018 |
| 021 | Una imagen por proyecto de trabajo | Construir desde una copia de trabajo ya no pisa la imagen del piloto; el piloto conserva su nombre de imagen (falla hallada en el despliegue de la 020; decisión del responsable del 2026-11-19, carril liviano) | — |
| 022 | Los controles externos del Cuadro de la Comisión | La consulta de condenas por delitos dolosos queda como «Falta la hoja de compliance», y sanciones de ARCA y REPSAL se reconocen como dos consultas con su rótulo (Cuadro de cumplimiento de la Comisión del 2026-11-19; decisión del responsable del 2026-11-27, carril liviano) | 004 |
| 023 | Las preguntas a la Comisión, enteras a la vista | La tabla de preguntas y pedidos de subsanación muestra sus cuatro columnas sin desplazar hacia el costado (falla vista al preparar la demo del caso 00; decisión del responsable del 2026-11-28, carril liviano) | 014 |
| 024 | Pliego, oferta y sistema, separados a la vista | Cada pregunta a la Comisión y cada pedido de subsanación es una ficha que separa, con rótulo, ícono y forma propios, lo que pide el pliego, lo que dice la oferta y lo que propone el sistema; las mismas marcas en la propuesta y en los descartes (pedido del responsable del 2026-12-03, carril liviano) | 014 |
| 025 | Por hacer: un solo nombre y un solo número | Lo que falta hacer en la evaluación se llama y se cuenta igual en todas las pantallas: «punto» en lugar de «par», una sola lista «Por hacer» con puntos por decidir, informes técnicos por cargar y observaciones por decidir, y una sola ficha por punto, que incluye su pregunta o su subsanación (pedido del responsable del 2026-12-04, carril liviano) | 024 |
| 004 | Evaluación asistida de ofertas | Por cada oferta y cada requisito de la matriz, una propuesta de cumple, no cumple o no determinado con su fundamento (pliego, oferta, compliance, normativa o respuesta de la Comisión) y preguntas a la Comisión sobre lo que no puede resolver; la Comisión confirma, corrige o rechaza | 003, 008 (la 005 suma el compliance como fundamento cuando esté) |
| 005 | Hojas de compliance | La carga, por la Comisión, del documento de compliance de cada oferta: lo verificado en sistemas no integrados (por ejemplo, que la póliza de garantía presentada esté vigente o que no haya deudas) | 008 |
| 009 | Validación continua con la Comisión | Un circuito único para que la Comisión responda y valide preguntas y respuestas del sistema, y registre sus respuestas. Cada cuestión resuelta puede quedar como fundamento (ADR-0009), como caso para medir al sistema o como pedido de cargar una norma o un documento. Lo que queda sin validar se ve como pendiente. Uso intensivo al principio, y después ante cuestiones que no se saben resolver | 001 |
| 002 | Análisis del pliego borrador | Opcional: un informe de cumplimiento de un pliego borrador contra la normativa, con preguntas a la Comisión sobre lo que no puede resolver, y su matriz de cumplimiento preliminar | 001, 003 |
| 006 | Salidas de la evaluación | Planilla por oferta y cuadro comparativo; el borrador de acta queda diferido | 004 |
| 007 | Acceso por red | Uso de la pantalla desde otras computadoras, con conexión cifrada y bloqueo tras intentos fallidos de clave | 001 |
| 010 | Asistente técnico | Un asistente que compara la parte técnica de cada oferta con las especificaciones del pliego, renglón por renglón, para ayudar a la Comisión a revisar el informe técnico del área requirente. No es vinculante: el resultado técnico sigue siendo el del área requirente | 003, 008 |
| 011 | Pautas para documentos legibles por IA | Una sección que, con el sistema maduro, genera recomendaciones para redactar pliegos, circulares y aclaraciones de modo que la IA los analice mejor ("AI friendly"), sin perder sentido ni rigor técnico ni legal. Las pautas salen de lo aprendido al leer y medir casos reales en la 003 y siguientes (por ejemplo: circulares con "Donde dice / Debe decir" por cláusula numerada, anexos con título propio, una condición por oración, tablas legibles) y se validan con la Comisión antes de proponerlas | 003, 009 |

Los números 002 a 007 se conservan con el sentido más cercano al que tenían; la 008 es nueva. Ninguna de ellas había empezado.

## Preguntas a la Comisión

El análisis del pliego y la evaluación pueden hacerle preguntas a la Comisión sobre lo que no resuelven con la normativa, el pliego, la oferta o el compliance. La Comisión responde cuando tiene el dato; una pregunta puede quedar sin responder, y entonces el punto queda como "no determinado" y la falta de respuesta se informa. Una respuesta registrada, con quién respondió y cuándo, puede servir de fundamento (ADR-0009).

## Alcance del piloto

El piloto de evaluación guiada necesita la 001, la 003, la 008 y la 004, y la 007 para que la Comisión entre desde sus computadoras; la 005 y la 009 lo completan (ADR-0017). Si la 004 necesita registrar respuestas de la Comisión como fundamento (ADR-0009) antes de la 009, se hace una versión mínima de ese registro dentro de la 004. La 002 y la 006 lo completan y pueden entrar después de la primera prueba en paralelo con la evaluación habitual.

Material de referencia para construir: un caso público completo (pliego, ofertas y evaluación terminada) que aporta el responsable, y un acta de evaluación como ejemplo del resultado final del proceso.

## Decisiones diferidas

- **Borrador de acta.** El acta de evaluación aportada es un ejemplo de cómo termina el proceso; por ahora el sistema no la redacta (decisión del responsable del 2026-10-03).
- **Texto ordenado de las normas.** La feature 001 reúne las normas tal como fueron publicadas y registra sus modificaciones. Queda por decidir si más adelante el sistema arma además el texto vigente con las modificaciones aplicadas, y si para eso se usa una IA externa (permitido, por ser normativa pública) con validación de una persona. Se construiría sobre lo que la 001 deja guardado, como una feature nueva.
- **Revisión con el primer producto.** Lo menor de la 003 (filtro y sobrantes, tablas pendientes, líneas de formulario, T-122) se revisa con la 008 y la 004 terminadas; hasta el piloto los sobrantes se informan y no bloquean (ADR-0024, decisión del responsable del 2026-10-05).

- **Portal de Compras como primera fuente (2026-10-05).** Decisión de la Comisión y del responsable: la información pública del Portal es la primera fuente del proceso; la 012 va antes de la 004 (ADR-0029).

- **Auditoría completa después de la revisión de la Comisión (2026-10-10).** Por feature se auditan solo errores y fallas funcionales; la auditoría completa se hace una vez, después de la primera revisión de la Comisión Evaluadora y sus cambios (ADR-0052, reemplaza en parte a ADR-0036).

- **Caso en curso para la prueba a ciegas (2026-10-05).** El responsable reservó un proceso de compra que todavía no terminó, para seguirlo y evaluarlo con el producto más cerrado sin conocer el resultado: `https://afipcompras.afip.gob.ar/PLIEGO/VistaPreviaPliegoCiudadano.aspx?qs=BQoBkoMoEhxvHtev2mhsoLPzLyDZRnlJlJ/3u47YSgnYkqdbRNSGG5hRRUBqIsoU1b8E1T25o2rd23ytZ3mhlSIXalFI7R53b1XoV1Y2GBi/RWbdPEJla29xxLz2|JL1|fYUuzOJhxk=`. Se usa cuando estén la 012, la 004 y la carga de ofertas: importarlo desde el Portal, seguir sus novedades con la revisión diaria y evaluarlo a ciegas. Nadie lo carga ni lo mira antes.

## Cómo se modifica

Agregar, quitar o reordenar features se hace en esta tabla, con aprobación del responsable. La numeración no se reutiliza.
