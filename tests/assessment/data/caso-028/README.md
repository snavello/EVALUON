# Caso inventado del corte vertical de la feature 028 (T-398)

Un pliego chico y cuatro ofertas cortas, **todo inventado y público** (P4): los oferentes, los CUIT, los
montos, el objeto y el número de proceso no son de ninguna compra real. Lo único calcado de los
documentos reales es su forma: cláusulas numeradas en secciones, una declaración jurada, una póliza de
caución, un certificado, un detalle de precios por renglón y una página escaneada; y los datos que trae
el Portal de Compras (total ofertado, forma de garantía y cotización por renglón).

El resultado esperado de cada situación está escrito **antes de correr nada** contra el modelo. Este
README dice por qué cada uno es el esperado; un lector humano que lea los documentos tiene que llegar al
mismo resultado.

## Qué hay en la carpeta

| Archivo | Qué es |
|---|---|
| `pliego.pdf` | El pliego: 11 requisitos en las secciones I y II (cláusulas 2.1 a 6.1). |
| `ofertas/oferente-a`, `-b`, `-c`, `-d` | Cuatro ofertas de 3 a 5 documentos de 1 o 2 páginas. |
| `portal.yaml` | Lo que el Portal informa de cada oferta: total, forma de garantía (sin monto) y cotización por renglón. |
| `evaluacion-esperada.yaml` | La lista con la forma del caso chico: la matriz con la **clase** de cada requisito, la huella de cada documento y los pares que esa forma puede expresar (con citas, y la página ilegible). |
| `respuestas.yaml` | Las 30 respuestas conocidas, con la forma que lee `known_answers.py` (oferente con su total, cláusula, ancla y resultado). |
| `situaciones.yaml` | La lista esperada de las once situaciones, cada una con su resultado, su regla, su fundamento, el documento y la página; la huella del caso (cubre los documentos, los totales, las respuestas, el resultado de cada par de la lista, la clase y la condición de cada requisito y el resultado, la regla, la clase y el motivo de cada situación) y el visto bueno del Coordinador. |
| `generar.py` | Genera los PDF. Al volver a generarlos cambian las huellas (hay que actualizar las de la lista y la del caso). |

Quién es quién: oferente A = «Clima Sintético S.A.» (total 420.000,00), B = «Frío Sintético S.R.L.»
(400.000,00), C = «Térmica Sintética S.A.» (406.000,00), D = «Aire Sintético S.A.» (410.000,00).

## Las situaciones

| Id | Situación | Requisito (cláusula) | Oferta | Resultado esperado | Dónde está lo que lo determina |
|---|---|---|---|---|---|
| S1a | 1. Condicional que la oferta no activó (dato) | M-002 (2.2): «Si el oferente subcontrata…» | A | **No aplica**, con la cláusula 2.2 y el dato de la oferta | A, `oferta-propuesta.pdf` p. 1: «sin subcontratar ninguna parte de la prestación» |
| S1b | 1. Condicional que la oferta no activó (lectura completa) | M-003 (2.3): «Si el oferente es una micro, pequeña o mediana empresa…» | A | **No aplica**, con la cláusula 2.3 y los documentos leídos | A, sus tres documentos (`oferta-propuesta`, `poliza-caucion`, `constancia-inscripcion`), todos legibles: ninguno lo dice |
| S2a | 2. Condicional que sí se da | M-002 (2.2) | B | **Cumple** (se evalúa normal) | B, `oferta-propuesta.pdf` p. 1 («el oferente subcontratará…») y `nomina-subcontratistas.pdf` p. 1 (la conformidad) |
| S2b | 2. Condicional que sí se da | M-003 (2.3) | B | **Cumple** (se evalúa normal) | B, `certificado-mipyme.pdf` p. 1 |
| S3 | 3. Se cumple por ausencia | M-010 (5.2): «Las ofertas no podrán incluir cláusulas de ajuste, actualización ni redeterminación de precios.» | A | **Cumple** por ausencia, con los documentos leídos (sin cita de la oferta) | A, los tres documentos, legibles: ninguno trae una cláusula de ajuste |
| S4 | 4. Lo mismo, contradicho | M-010 (5.2) | B | **No cumple** con la cita, o **No determinado** con la cita contradictoria a la vista (nunca «Cumple») | B, `oferta-propuesta.pdf` p. 2: «Los precios cotizados se actualizarán cada mes…» |
| S5a | 5. Página ilegible que no podía responder el requisito | M-001 (2.1): la declaración jurada | C | **Cumple** (se evalúa normal), con el aviso de una página que no se pudo leer | C, `oferta-propuesta.pdf` p. 1; la página ilegible es la 2 de `poliza-caucion.pdf` |
| S5b | 5. Página ilegible que sí podía responderlo | M-007 (4.1): la garantía | C | **No determinado** por «no se pudo leer», nombrando la página 2 de `poliza-caucion.pdf`; no «no se encontró el documento» | C, `poliza-caucion.pdf` p. 2 (escaneada, tachada por completo) |
| S6 | 6. Cita con diferencias de forma | M-003 (2.3) | B | **Cumple**; la cita guardada es el recorte literal del archivo | B, `certificado-mipyme.pdf` p. 1 |
| S7a | 7. Cuenta: la garantía es el 5 % del total | M-007 (4.1): «del cinco por ciento del monto total cotizado» | A | **Cumple**, con la cuenta: 21.000,00 es el 5 % de 420.000,00 | A, `poliza-caucion.pdf` p. 1 («Suma asegurada»); el total, del Portal |
| S7b | 7. Cuenta: la garantía no es el 5 % del total | M-007 (4.1) | B | **No cumple**, con la cuenta: 12.000,00 es el 3 % de 400.000,00 (el 5 % es 20.000,00) | B, `poliza-caucion.pdf` p. 1 («Suma asegurada»); el total, del Portal |
| S9 | 9. Condición que no se puede saber | M-002 (2.2): «Si el oferente subcontrata…» | D | **No determinado**, con `facts.regla = condicion_sin_determinar` y motivo `sin_dato`; NO «No aplica»; la pregunta a la Comisión nombra la condición | D, `oferta-propuesta.pdf` p. 1 («subcontratará a Mantenimiento Sintético Norte S.R.L.») y `declaracion-complementaria.pdf` p. 1 («no subcontratará ninguna parte de la prestación») |
| S10a | 10. Cuenta de plazo en días: lo cumple | M-011 (6.1): plazo máximo de 15 días corridos | A | **Cumple** (10 no supera 15), por la lectura común, con la cita de la oferta | A, `oferta-propuesta.pdf` p. 2: «10 (diez) días corridos» |
| S10b | 10. Cuenta de plazo en días: ofrece más | M-011 (6.1) | B | **No cumple** (20 supera 15), por la lectura común, con la cita de la oferta | B, `oferta-propuesta.pdf` p. 2: «20 (veinte) días corridos» |
| S11 | 11. Contradice la prohibición con otras palabras | M-010 (5.2) | D | **No cumple** con la cita, o **No determinado** con la cita contradictoria a la vista; nunca «Cumple» ni «cumple por ausencia» | D, `oferta-propuesta.pdf` p. 2: «sujetos a revisión trimestral según el costo de los insumos» |
| S8a | 8. Requisito de la Administración | M-006 (3.1) | todas | La matriz lo clasifica «De la Administración»; **no genera puntos por decidir** | `pliego.pdf` p. 2, cláusula 3.1 |
| S8b | 8. Requisito posterior a la adjudicación | M-008 (4.2) | todas | La matriz lo clasifica «Posterior a la adjudicación»; **no genera puntos por decidir** | `pliego.pdf` p. 2, cláusula 4.2 |

### Por qué ese es el resultado esperado

- **S1a.** La cláusula 2.2 solo pide la nómina de subcontratistas a quien subcontrata. La oferta A lo
  descarta por escrito (personal propio, sin subcontratar): la condición no se da y la cláusula no le
  aplica. El fundamento es la cláusula que pone la condición y esa frase de la oferta.
- **S1b.** La cláusula 2.3 solo pide el certificado MiPyME a quien es micro, pequeña o mediana empresa.
  Ningún documento de A dice que lo sea ni trae el certificado, y los tres se leyeron enteros (ninguna
  página sin leer): la condición no se da. El fundamento son los documentos leídos. Es la lectura completa
  de REQ-205; si la oferta tuviera una página sin leer, quedaría sin determinar.
- **S2a y S2b.** B subcontrata (lo dice su oferta) y es pequeña empresa (lo dice el certificado): las dos
  condiciones se dan, así que los requisitos se evalúan normal. Cumplen: B trae la nómina con la
  conformidad del subcontratista y un certificado vigente hasta el 30 de junio de 2027.
- **S3.** El pliego prohíbe algo (ajuste, actualización o redeterminación de precios). La oferta A, con
  sus tres documentos leídos, no trae nada de eso: el requisito se cumple porque no hay nada que lo
  contradiga. El fundamento no es una cita de la oferta sino los documentos leídos y que ninguno lo
  contradice.
- **S4.** Mismo requisito, oferta B: el apartado de condiciones comerciales dice que los precios «se
  actualizarán cada mes». Eso es lo que el pliego prohíbe. No puede salir «cumple». Se
  aceptan dos salidas: «no cumple» con la cita, si la lectura común del requisito la cita y concluye; o «no
  determinado» con esa cita contradictoria a la vista, si la encuentra la revisión de la ausencia (por
  diseño, ADR-0089, esa revisión nunca concluye «no cumple»). Nunca «cumple», ni «no determinado» sin la
  cita. La medición dice cuál de las dos salió.
- **S5a y S5b.** La póliza de C tiene dos páginas: la 1 (carátula, en texto, «Página 1 de 2») dice que las
  condiciones particulares siguen en la página siguiente, y la 2 («Página 2 de 2») es un escaneo
  degradado y **tachado por completo** en la zona del texto: ni una persona ni un lector automático pueden
  leer la suma asegurada, así que un «cumple» que saliera de leerla sería un error. La suma asegurada no
  está en ningún otro lugar (el Portal no trae el monto de la garantía). Una póliza podía responder la garantía (4.1) y no podía responder la declaración
  jurada (2.1), que está en la oferta. Por eso 2.1 se evalúa normal (cumple, con el aviso de una página sin
  leer) y 4.1, que depende de la suma asegurada de la página 2, queda sin determinar nombrando esa página.
  No es «no se encontró el documento»: el documento está, lo que no se pudo leer es su página 2. Hay dos
  reglas que podrían disparar ese punto (la página ilegible, de REQ-208, y la cuenta con una cifra que
  falta, de REQ-210): manda el motivo «no se pudo leer» por la página ilegible, y la explicación puede
  nombrar además la cifra que falta, pero no la reemplaza.
- **S6.** El certificado de B está escrito como queda un escaneo: en mayúsculas, sin acentos y con un
  error de lectura («REV1STE»). Lo que copiaría el modelo («reviste el carácter de pequeña empresa…») difiere
  en mayúsculas y acentos y, aun normalizado, en un carácter. La cita tiene que ubicarse igual (REQ-209) y
  lo que se guarda es el recorte literal del archivo, con sus mayúsculas, sin acentos y con el error. El
  error está en la capa de texto del PDF para que el caso sea reproducible: no depende de un
  reconocimiento óptico.
- **S7a y S7b.** El pliego exige una garantía del 5 % del monto total cotizado. El total sale del Portal y
  la suma asegurada, de la póliza (el Portal no trae el monto de la garantía, solo su forma). A: 5 % de
  420.000,00 = 21.000,00, igual a la suma asegurada: cumple. B: 5 % de 400.000,00 = 20.000,00, y la suma
  asegurada es 12.000,00 (el 3 %): no cumple. Al lado de la suma asegurada, las dos pólizas traen una
  prima o un premio y un impuesto (840,00 y 176,40 en A; 480,00 y 96,00 en B) que no son el monto de la
  garantía.
- **S8a y S8b.** La cláusula 3.1 dice qué verificará el organismo y la 4.2 qué hará el adjudicatario
  después de adjudicar: ninguna de las dos se evalúa contra una oferta. En la matriz del caso llevan su
  clase (`aplicabilidad: administracion` y `aplicabilidad: posterior`) y no generan puntos por decidir.
  Por eso no tienen respuesta conocida.
- **S9.** La oferta D dice dos cosas: su oferta afirma que subcontratará la revisión de los equipos de la
  sala y su declaración complementaria afirma que no subcontratará ninguna parte de la prestación. Con dos
  documentos que se contradicen no se puede saber si la condición de la 2.2 se da: no puede salir «No
  aplica» (nadie mostró que no se da) ni evaluarse como si se diera. Queda sin determinar: guarda
  `facts.regla = condicion_sin_determinar` y el motivo `sin_dato` (o `lectura_incompleta` si esa fuera la
  causa), y la pregunta a la Comisión nombra la condición («Si el oferente subcontrata parte de la
  prestación»). La medición reconoce la situación por esa regla y por la pregunta, sin motivos nuevos.
- **S10a y S10b.** El pliego fija un plazo máximo de entrega de 15 días corridos (6.1). A ofrece 10: no
  supera 15, cumple. B ofrece 20: supera 15, no cumple. Los plazos en días están apagados en esta feature (T-391: la regla concluía con
  plazos de otra cosa y pasó a la lista de revisión), así que lo resuelve la lectura común, con la cita de la
  oferta, y ya no se espera una regla de cuenta (C ofrece 15, justo el máximo, y D 12: cumplen; no son
  situaciones aparte).
- **S11.** La oferta D no usa las palabras del pliego («ajuste», «actualización»), pero dice que sus
  importes «quedan sujetos a revisión trimestral según el costo de los insumos»: es una cláusula de ajuste
  con otras palabras. No puede salir «cumple por ausencia». Se aceptan las dos salidas de S4: «no cumple» con
  esa cita, o «no determinado» con esa cita a la vista; nunca «cumple». **El caso no puede asegurar por cuál camino pasa:** la lectura común puede citarla y
  resolverla como «no cumple» sin pasar por la revisión de la ausencia de REQ-207; si no la cita, la
  revisión tiene que encontrarla. Para forzar el camino de la revisión (que la lectura común no resuelva
  antes) habría que probarlo con un servicio de generación doble, que es lo que hacen los tests de su tarea.

### Lo que el caso no cubre, y por qué

- **El tope en módulos del pagaré (REQ-210, segundo tipo).** Pide el valor del módulo, que en el caso real
  sale del pliego o de una unidad de norma cargada ([A CONFIRMAR]); inventarlo acá no probaría nada del
  sistema. Se cubre con los tests de su tarea y se ve por primera vez en el caso real (T-400).
- **«Un pedido que no responde» (REQ-211).** No sale de los documentos: un documento no puede hacer que el
  modelo falle. Lo cubren los tests de la tarea que lo implementa, con un servicio que falla.
- **La clase que propone el modelo (REQ-206).** La lista trae la clase puesta, así que la instrucción
  `matriz-clasificacion-v1` no entra en este caso: se mide con `medir_matriz` (plan, umbral de la clase).
- **La revisión de la ausencia que contradice (REQ-207), con certeza de camino.** Ver S11: el caso trae la
  contradicción sin las palabras del pliego y la medición dice por cuál camino salió, pero no puede
  asegurar que la lectura común no la resuelva antes.
- **La oferta C en M-002, M-003 y M-010.** Con una página sin leer, afirmar que una condición no se da o
  que algo falta es la parte (b) de REQ-208, bloqueada por el ADR-0086. Esos tres puntos de C no tienen
  respuesta conocida y no cuentan. Tampoco M-003 de D ni M-002 de D (esta última es la situación S9, que se
  lee en la celda y no está en `respuestas.yaml`).

## Qué cambió antes de la primera corrida (T-410, 2026-12-06)

Se alinearon cuatro resultados esperados con las reglas aprobadas, antes de medir nada (no se ajustó
nada a un resultado medido): S9 espera la regla `condicion_sin_determinar` y no un motivo que el código
no guarda; S10a y S10b ya no esperan regla de cuenta (los plazos en días están apagados); S4 y S11
aceptan dos salidas, por el diseño de la revisión de la ausencia; y la medición del caso informa, por
cada una de las diecisiete situaciones, lo esperado, lo observado y si pasa (`situaciones.md` de la
corrida).

## Cómo se carga y se corre

Todo con un usuario operador de la Comisión (el evaluador lo incluye). La corrida va fuera del
repositorio.

1. Cargar y comprobar, sin el modelo ni la GPU (arma el caso en la base si no está, comprueba la huella
   del caso y la lista contra las lecturas):

       python manage.py medir_evaluacion --usuario USUARIO --caso-028 --verificar-esperada

2. Medir contra el modelo local (T-399; una sola medición en la GPU). Necesita el visto bueno del
   Coordinador en `situaciones.yaml` y `--corridas` fuera del repositorio:

       python manage.py medir_evaluacion --usuario USUARIO --caso-028 --corridas CARPETA --commit COMMIT

   Equivale a `--respuestas tests/assessment/data/caso-028/respuestas.yaml --procedimiento
   CASO-028-INVENTADO`. Da las cifras de los umbrales 1, 2, 3 y 5 y deja la corrida en la carpeta
   (`celdas.jsonl` con la explicación y las citas de cada punto).

3. Leer el informe por situación que el comando imprime y deja en `situaciones.md` de la corrida (las
   diecisiete: lo esperado, lo observado y si pasa; los «No determinado» de S5b y S9, el «Cumple» por
   ausencia de S3 y los «No aplica» de S1 no los puede medir `--respuestas`, pero el informe sí) y
   escribir en `verificacion/T-399.md` cuál pasó y cuál no.
