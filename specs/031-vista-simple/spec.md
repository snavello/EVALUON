# 031 · Vista simple del evaluador

Estado: aprobada por el responsable el 2026-12-09 (pedido y autorización por escrito, ver «Origen»). Carril liviano: solo presentación y conteo; no toca lógica de evaluación, datos, esquema, instrucciones al modelo ni seguridad.

## Origen (literal, 2026-12-08 y 2026-12-09)

«tenemos que armar algo más sencillo de ver, los tableros muestran cosas irrelevantes. Las opciones que dicen que cumplen dicen igual por decidir. Simplificá los datos del pliego, cantidad de requisitos, cuántos cumplen, no cumplen u otros estados por oferta. Cantidad de documentos del pliego, de las ofertas (no importa si en primera o segunda pasada, eso es operativo). Posicionate en un evaluador, ¿qué necesitarías ver? Tampoco vi el listado de los puntos que te pedí separados y que se marque el foco. En el acápite ofertas está desordenado, mucha información en una sola vista.»

«quiero que evalúes también la pantalla de pliego, oferta y dictamen y la diseñes simple y con accesos directos y que los números sean consistentes. […] La matriz que nombrás es simple y consistente, ahora reflejala en el formato y diseño del prototipo. […] Volvamos a lo simple que podamos explicar fácilmente; después, si es necesario, agregamos cosas. Tengo que poder explicarlo a autoridades. […] tenés mi autorización para cambiar lo que sea, luego me avisás.»

## Qué y por qué

Hoy cada sección abre con un tablero de mosaicos (15 en «Evaluación y dictamen», 11 en «Ofertas»), los números no coinciden entre pantallas («por decidir: 78» cuenta 49 puntos que el sistema ya propone como «Cumple» o «No aplica») y la lista de puntos queda escondida detrás de un mosaico. El evaluador necesita ver de un vistazo qué hay cargado, cómo está cada oferta y qué le falta hacer, y poder explicar cada número.

Prototipo de referencia (local, fuera del repositorio): `entregables/2026-12-08/maqueta-vista-evaluador.html`.

## Requisitos

- **REQ-225 · Una sola cuenta, cinco estados.** Cada punto (un requisito que se evalúa, mirado en una oferta) está en exactamente uno de cinco estados, con estos nombres en todas las pantallas: «Cumple», «No cumple», «No aplica», «Para revisar» (el sistema no pudo decidir solo: sin dato, falta saber si aplica, falta el documento, probablemente cumple o no cumple, evidencia insuficiente, no se pudo evaluar) y «Espera un documento» (el informe técnico del área o la hoja de compliance). El estado sale del resultado vigente del punto; si la Comisión ya decidió, vale su decisión. La cuenta se define en un solo módulo y todas las pantallas la toman de ahí. Por oferta, la suma de los cinco es la cantidad de requisitos que se evalúan. Test: suma por oferta y mismo número en todas las pantallas.
- **REQ-226 · «Para revisar» no incluye lo que el sistema ya propone.** Lo que el sistema propone como «Cumple», «No cumple» o «No aplica» y la Comisión todavía no confirmó se muestra aparte, como «propuesto por el sistema, sin confirmar», con la confirmación en conjunto que ya existe; no se suma a lo que espera revisión. Ninguna pantalla vuelve a decir «N puntos por decidir» mezclando las dos cosas. La decisión sigue siendo de la Comisión (P3): nada se da por confirmado solo. Test: con puntos propuestos y sin decidir, el número de «Para revisar» no los cuenta.
- **REQ-227 · Resumen del evaluador.** La portada del procedimiento y «Evaluación y dictamen» abren con el mismo resumen, en este orden: (1) qué hay cargado: documentos del pliego, requisitos que se evalúan (y cuántos no), ofertas, documentos de las ofertas; (2) una tabla con una fila por oferta y una columna por estado, más una barra con las mismas cinco partes; (3) qué falta para dictaminar, una línea por cosa con su cantidad y su botón; (4) en «Evaluación y dictamen», la lista de puntos. Reemplaza al tablero de mosaicos de esas dos pantallas. El mapa de pasos, los plazos y los gráficos quedan detrás de un acceso «Más detalle». Test: presencia y orden de los cuatro bloques.
- **REQ-228 · Lista de puntos a la vista.** La lista de puntos está en la misma pantalla que la tabla, se filtra por oferta y por estado al tocar cualquier número de la tabla, y cada punto es una tarjeta separada de la siguiente, con su número de orden grande al margen derecho y resaltada (borde y sombra) cuando es la que se está mirando o tiene el foco. Test: filtro por oferta y estado; la cantidad de tarjetas es el número tocado.
- **REQ-229 · «Pliego y matriz» simple.** Abre con: documentos del pliego (pliego, anexos, circulares), requisitos (total, cuántos se evalúan contra las ofertas, cuántos de cada tipo), versión vigente de la matriz y si está validada; debajo, accesos directos a ver el pliego, ver la matriz, los documentos y subir una circular. Sin mosaicos. Test: los números coinciden con REQ-225 y con la matriz.
- **REQ-230 · «Ofertas» simple.** Una tarjeta por oferta, todas con lo mismo en el mismo orden: total, documentos leídos sobre cargados, hoja de compliance (está o falta), informe técnico (está o falta), cuántos puntos cumple sobre los que se evalúan y cuántos esperan revisión; dentro de la tarjeta, sus acciones (ver documentos, subir la hoja, subir más documentos). Una línea de comparación de precios. Lo demás (fichas opcionales, anexos, circulares, alta de ofertas) va como accesos directos, sin repetirse. Test: una tarjeta por oferta y ningún bloque repetido.
- **REQ-231 · Todo número lleva a su detalle y coincide con él.** Cada número de las vistas simples es un acceso directo al listado que lo explica, y la cantidad de filas de ese listado es el número. Un comando de solo lectura recorre un procedimiento y controla cada número contra su detalle y entre pantallas; cualquier diferencia es un error. Test: el comando sobre un caso inventado termina sin diferencias y detecta una diferencia sembrada.
- **REQ-232 · Nada operativo en la vista simple.** No se muestra en qué pasada, con qué reglas o en qué etapa interna se obtuvo un resultado, ni avisos de procesos terminados, ni plazos ya vencidos de un procedimiento con dictamen. Eso queda en «Más detalle» y en el historial de cada punto. Test: los textos operativos no aparecen en las vistas simples.

## Fuera de alcance

Cambios a cómo se evalúa cada punto. Las respuestas distintas del mismo requisito entre ofertas y la marca «Requiere presentar en Mesa de Entrada» del Portal se tratan aparte, con su conteo por causa (ADR-0095).

## Criterio de aceptación

Sobre el procedimiento del piloto: el comando de REQ-231 no informa diferencias; las cuatro pantallas se revisan en el navegador con sus datos reales; la suma por oferta da 32 en las tres ofertas.
