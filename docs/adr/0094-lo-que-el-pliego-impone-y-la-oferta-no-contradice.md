# ADR-0094 · Lo que el pliego impone y la oferta no contradice se da por cumplido

Estado: aceptado · Fecha: 2026-12-06 · Decidió: responsable del proyecto («Sí, cumplida»)

## Contexto

Muchos requisitos traen partes que el pliego impone y que la oferta no tiene por qué escribir: «los precios serán fijos e inamovibles», «la oferta se mantiene por 60 días», «podrá cotizar una alternativa». La oferta cotiza y no dice nada sobre eso. El sistema buscaba un texto de la oferta que lo confirmara, no lo encontraba y dejaba el punto sin determinar. En la primera medición de la feature 028 con el caso real (2026-12-06) quedaron sin determinar 26 de 44 puntos (59,1 %); unos 9 por esta causa, y en todos la respuesta conocida es «cumple». El ADR-0089 ya resolvía así el requisito que entero es una prohibición; no cubría una parte suelta de un requisito.

## Alternativas

### A. Darla por cumplida si la oferta, leída completa, no la contradice (elegida)
Se gana: se resuelven los puntos donde lo único que faltaba era un texto que ninguna oferta escribe. Se pierde: una contradicción escrita de forma que ni la lectura ni la revisión detecten pasaría como «Cumple»; la Comisión igual confirma cada punto.

### B. Dejarla sin determinar, como hasta ahora
Se gana: ningún «Cumple» sin texto de la oferta. Se pierde: esos puntos siguen para mirar a mano, sin que haya nada que mirar.

## Decisión

La alternativa A, con estas condiciones (criterio del Coordinador, para que el responsable las pueda objetar):

- Rige por parte del requisito (condición), no solo por requisito entero.
- La parte tiene que ser una imposición del pliego: algo que rige sin que la oferta lo escriba. Un pedido de presentar, acompañar, declarar, indicar o constituir algo no lo es. Se reconoce con una lista cerrada de formas y un veto; ante la duda, no rige.
- Solo con la lectura completa de los archivos de la oferta.
- Solo si la lectura no trae ningún texto sobre esa parte y una revisión dirigida no encuentra nada que la contradiga. Un texto dudoso deja el punto para la Comisión con ese texto a la vista.
- El punto sale «Cumple» solo si todas sus demás partes están cumplidas con su fuente. El fundamento dice qué partes se dieron por cumplidas así y que se leyeron completos los N archivos (P6).

## Consecuencias

- P3: el sistema recomienda y dice en qué se apoya; la Comisión decide.
- El umbral de la medición «Cumple por ausencia donde la respuesta conocida no es cumple = 0» cubre también estos casos, y el Coordinador lee el fundamento de cada uno.
- Más difícil: la lista de formas es cerrada; una imposición escrita de otra manera queda sin determinar, como hoy.
- Revertir: sacar la extensión; las partes vuelven a quedar sin dato.
