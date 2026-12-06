# ADR-0090 · Ubicar las citas del modelo con comparación tolerante por niveles, largo mínimo y unicidad

Estado: aceptado · Fecha: 2026-12-06 · Decidió: Coordinador, dentro del plan de la feature 028, aprobado por adelantado por el responsable («ya te di todas las indicaciones, no me pidas mas autorizaciones para seguir adelante ni para desplegar»); desarrolla una decisión suya del ADR-0084

## Contexto

REQ-209 pide ubicar la cita aunque difiera en la forma (mayúsculas, acentos, diferencias chicas de escaneo), guardar y mostrar siempre el recorte literal del archivo, exigir un largo mínimo y no ubicar la cita que coincide con más de un lugar. Hoy `citations.locate_text` ubica en dos niveles: `quotes.locate` (literal, con los espacios colapsados; si aparece varias veces toma la primera) y, si no, la comparación sin espacios ni ruido de escaneo, sin cid, sin guiones de corte de línea y con un mínimo de 12 caracteres (`MIN_FOLDED_CHARS`, T-156, T-157, T-285). El texto guardado es siempre `reading.canonical_text[start:end]` (`citations._make`, `Located.text`). 9 de las 101 conclusiones sin determinar del procedimiento 9 eran lecturas concluidas cuya cita no se ubicó.

## Alternativas

### A. Dos niveles nuevos sobre los existentes, con unicidad en los tolerantes (propuesta)
Nivel 3: sin mayúsculas ni acentos (descomposición NFKD por carácter, con el mapa de posiciones al original). Nivel 4: diferencias chicas por semilla y verificación: se buscan, en el texto normalizado, el comienzo y el final de la cita (12 caracteres cada uno), se toma el tramo entre ambos con largo parecido y se acepta si `difflib.SequenceMatcher` da una razón de al menos 0,92. Los niveles 3 y 4 exigen largo mínimo (30 caracteres normalizados, valor en configuración) y un solo candidato; con dos o más, la cita no se ubica y queda la anomalía `cita_ambigua`. El nivel 1 (literal) conserva su comportamiento. Se gana: más citas ubicadas sin guardar nunca texto del modelo; stdlib, sin dependencia nueva; todo en `citations.py`. Se pierde: un falso positivo es posible en el nivel 4 si dos tramos casi iguales se parecen más de 0,92 (por eso la unicidad y el mínimo).

### B. Coincidencia difusa libre (ventana deslizante con razón alta)
Se gana: ubica casi todo. Se pierde: lento sobre documentos de cien mil caracteres y propenso a ubicar en el lugar equivocado; contradice el largo mínimo y la unicidad.

### C. Solo mayúsculas y acentos
Se gana: simple y casi sin riesgo. Se pierde: no resuelve las diferencias de escaneo, que el caso mostró.

## Decisión (propuesta)

A. Valores iniciales (30 caracteres, 0,92, semillas de 12) en `settings.py`, escritos como umbral antes de medir; se ajustan como máximo dos veces (ADR-0025). Pregunta abierta para el Coordinador: la unicidad se aplica a los niveles tolerantes; si también debe aplicarse al literal (la spec lo dice sin distinguir), una frase repetida en dos páginas dejaría de ubicarse donde hoy se ubica en la primera.

## Consecuencias

- Más fácil: la revisión recibe citas ubicadas donde antes caía en «sin cita ubicada».
- Más difícil: probar que ninguna cita mostrada es texto del modelo (umbral 5): un test recorre todas las citas guardadas y compara con el archivo.
- Revertir: apagar los niveles 3 y 4 con el mínimo en 0 (la función vuelve a dos niveles).

## Enmienda del 2026-12-06 · El nivel que tolera el escaneo no es una comparación aproximada

Decidió: Coordinador, dentro del plan de la feature 028 (aprobado por adelantado por el responsable), al recibir la verificación de T-390. Queda a la vista para que el responsable la pueda objetar.

La verificación encontró que el cuarto nivel de este ADR (diferencias chicas por razón de `difflib`, 0,92) ubicaba citas de sentido contrario: «deberá» sobre «no deberá», «incluye» sobre «excluye», «con» sobre «sin», «mayor» sobre «menor», «mínimo» sobre «máximo», y un apellido sobre otro parecido. Ningún largo mínimo ni ninguna razón lo evita: una razón mide cuánto cambió el texto, no el sentido. La Comisión habría visto como fundamento un recorte literal del archivo que afirma lo contrario de lo que el sistema concluyó (P3). Además el tiempo crecía de forma cuadrática: 205 segundos para descartar una cita de 977 caracteres en un texto de 300.000.

El cuarto nivel pasa a ser un pliegue determinista seguido de una coincidencia exacta:

- Sobre el texto ya normalizado como en el tercer nivel, se pliega solo una lista cerrada de confusiones de lectura dentro de una palabra con letras (un `1` por una `l` o una `i`, un `0` por una `o`, un `5` por una `s`, un `8` por una `b`, `rn` por `m`, `vv` por `w`, `cl` por `d`) y se quita el guion de corte de palabra al final de una línea.
- Un número no se pliega: tiene que estar igual y en el mismo orden.
- Después del pliegue la cita tiene que estar tal cual, con el largo mínimo y un solo candidato. No se admite ninguna palabra agregada, quitada o cambiada. Si el escaneo se comió o agregó una letra, la cita no se ubica y el sistema se abstiene.

Se gana: nunca se muestra como fundamento un texto de sentido distinto, y el tiempo deja de depender del largo de la cita. Se pierde: se recuperan menos citas que con la comparación aproximada. Los parámetros `ASSESSMENT_CITATION_FUZZY_RATIO` y `ASSESSMENT_CITATION_FUZZY_SEED_CHARS` dejan de existir.

## Segunda enmienda del 2026-12-06 · Sin equivalencia entre «l» e «i», y sin cifras cortadas

Decidió: Coordinador, dentro del plan de la feature 028, al recibir la reverificación de T-390. Queda a la vista para que el responsable la pueda objetar.

La reverificación midió, sobre la normativa cargada y sobre los documentos del proyecto, cuántas palabras reales distintas iguala cada clase de la lista de confusiones. La equivalencia entre una `l` y una `i` que son letras en los dos lados igualaba 60 pares de palabras de sentido distinto (había y habla, regla y regia, verla y vería). Las demás clases igualan, entre todas, unos 11 pares poco frecuentes.

- Una `l` y una `i` que son letras en los dos lados ya no se pliegan entre sí. Los caracteres de escaneo `1`, `|` y `!` pegados a una letra se prueban como `l` y como `i`, y la cita se ubica solo si hay un único candidato.
- Quedan `0` por `o`, `5` por `s`, `8` por `b`, `rn` por `m`, `vv` por `w` y `cl` por `d`. Las citas ubicadas por `rn` o `cl` se leen una por una en la medición del lote.
- En todos los niveles, una coincidencia que empieza o termina en una cifra y cuyo vecino en el archivo también es una cifra no vale como ubicación: «500» no se ubica dentro de «1500».

Se pierde: alguna cita con una `l` leída como `i` deja de ubicarse y el punto queda sin determinar. Se gana: no se muestra como fundamento un texto con otra palabra u otro número.

