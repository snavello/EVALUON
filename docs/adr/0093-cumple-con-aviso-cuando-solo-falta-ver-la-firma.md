# ADR-0093 · Cumple con aviso cuando lo único que falta es ver la firma

Estado: aceptado · Fecha: 2026-12-06 · Decidió: responsable del proyecto («Cumple con aviso»)

## Contexto

El sistema lee el texto de los documentos de la oferta. Una firma no está en el texto: es un trazo en una imagen o una firma digital del archivo. Cuando el pliego pide un documento «firmado por el oferente», el modelo encuentra el documento, lo cita y deja el punto sin determinar porque no puede comprobar la firma.

Se midió dos veces. En el ensayo del caso inventado de la feature 028 (2026-12-06), las cuatro ofertas traían la declaración jurada pedida y los cuatro puntos quedaron sin determinar por esa causa. En la línea de base del caso real (T-385), 8 de los 23 puntos sin determinar con respuesta conocida mencionan la firma en su explicación, y en los 23 la respuesta conocida es «cumple». Ninguna de las reglas de la feature 028 lo resolvía.

## Alternativas

### A. Cumple con aviso (elegida)
Si el documento está y lo único que falta es ver la firma, el sistema propone «Cumple» y dice que la firma no se puede comprobar leyendo y que hay que mirarla en el original, con el enlace. Esos puntos no entran en la confirmación en bloque.
Se gana: bajan los puntos sin resolver y lo que queda por mirar está dicho con precisión. Se pierde: el «Cumple» lleva una salvedad que alguien tiene que mirar; no es un «Cumple» pleno.

### B. Dejarlo sin determinar, como hoy
Se gana: ningún «Cumple» con salvedades. Se pierde: cerca de un tercio de los puntos sin resolver siguen así.

### C. Dar por firmado todo lo que llega por el Portal
Se gana: un «Cumple» sin salvedad. Se pierde: es una regla del organismo que nadie decidió, y no vale para lo que se sube como archivo.

## Decisión

La alternativa A, con estas condiciones (criterio del Coordinador, para que el responsable las pueda objetar):

- La regla rige solo cuando todas las condiciones que el requisito pide están en la oferta con su cita ubicada, salvo las que son de firma (lista cerrada de formas: firma, firmado, suscripto, rúbrica y sus variantes), y esas quedaron sin dato. Si falta cualquier otra cosa, el punto queda como hoy.
- Si la lectura dice que el documento no está firmado, o concluye «no cumple», la regla no rige.
- El resultado es «Cumple» con su regla propia y sus citas. La opinión dice qué se comprobó (el documento, con su archivo y su página) y qué no (la firma), y enlaza el original.
- El punto no es confirmable en bloque: la Comisión lo confirma de a uno, después de mirar el original.
- Queda registrado en el punto qué condiciones eran de firma y en qué archivo y página está el documento (P6).

## Consecuencias

- P3: el sistema recomienda y dice con precisión qué no pudo comprobar; la Comisión decide.
- En la medición, estos puntos cuentan como «Cumple» y el Coordinador lee el fundamento de cada uno (criterio 4 de la spec 028).
- Más difícil: la lista de formas de firma es cerrada; una forma que no esté queda sin determinar, como hoy.
- Revertir: sacar la regla de la cadena; los puntos vuelven a quedar sin determinar.
