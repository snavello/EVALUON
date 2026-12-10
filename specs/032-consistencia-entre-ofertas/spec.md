# Spec 032 · El mismo requisito, tratado igual en todas las ofertas

Estado: aprobada por el responsable el 2026-12-09 («Aprobada», por el carril completo) · Fecha: 2026-12-09

> Carril completo (toca lógica de evaluación y matriz), salvo REQ-236, que es de exposición. Decisiones del responsable en ADR-0104, copiadas literal abajo.

## Problema

En el caso del piloto, 8 de los 32 requisitos dan resultados distintos entre las tres ofertas por la forma en que el sistema decide, no por lo que las ofertas traen (24 puntos, según el guion de solo lectura del 2026-12-09). La Comisión ve el mismo requisito como «Cumple» en una oferta, «Para revisar» en otra y «Espera un documento» en la tercera, sin un motivo de fondo. Eso le quita confianza a la opinión del sistema y le suma revisión manual.

Además, tres requisitos que citan un artículo de una norma general se evaluaron sin ese artículo a la vista (9 puntos): la norma está en la base del sistema, pero nadie la asoció al requisito.

## Usuarios y escenarios

**Escenario 1 · presentación en papel.** Como evaluador, cuando el pliego pide presentar en Mesa de Entrada solo si el Portal lo indica, necesito que el sistema mire lo que el Portal indica, para no responder a mano lo mismo en cada oferta.

**Escenario 2 · requisitos que rigen «solo si…».** Como evaluador, cuando la condición de un requisito no se da en una oferta, necesito verlo como «No aplica» en todas las ofertas en que no se da, para no revisar puntos que no rigen.

**Escenario 3 · consulta externa.** Como evaluador, necesito que un requisito espere la hoja de compliance en todas las ofertas o en ninguna, y saber qué consulta hay que hacer.

**Escenario 4 · artículo citado.** Como evaluador, cuando el requisito dice «según el artículo N de la norma X», necesito que la opinión del sistema se haya formado con ese artículo a la vista, y verlo asociado en la matriz.

**Escenario 5 · «probablemente cumple».** Como evaluador, cuando la segunda lectura no confirma del todo, necesito leer en una frase qué confirmó y qué no, para resolverlo sin releer todo.

## Requisitos funcionales

| ID | Requisito | Origen normativo |
|---|---|---|
| REQ-233 | El sistema debe leer de la página del procedimiento del Portal, por cada requisito que el Portal lista, si requiere documentación electrónica o presentación en Mesa de Entrada, y decidir con ese dato el requisito del pliego que exige presentar en papel solo cuando el Portal lo indica: si ninguno la pide, «Cumple» propuesto con el dato del Portal como evidencia; si alguno la pide, «Para revisar» con la pregunta concreta. El resultado es el mismo para todas las ofertas. | Pliego particular, punto de presentación de documentación |
| REQ-234 | Cuando la lectura responde «no consta» a la condición de un requisito y la oferta se leyó completa, la condición «no se da», haya o no un párrafo copiado junto a la respuesta. El párrafo se muestra en la ficha como lo que el sistema miró. Si hay párrafo copiado y la lectura del requisito no muestra nada sobre el tema, el punto no se propone «No aplica»: va a «Para revisar» con el párrafo a la vista (ADR-0104, punto 9). | — |
| REQ-235 | Si la condición de un requisito no se da, con cita o con dato del Portal, el punto es «No aplica» propuesto aunque la lectura del requisito haya concluido «cumple». Si la lectura concluyó «no cumple», el punto va a «Para revisar» y la ficha muestra las dos conclusiones. | — |
| REQ-236 | La tarjeta de un punto «Probablemente cumple, a verificar» o «Probablemente no cumple, a verificar» debe decir en una frase qué confirmó la segunda lectura y qué parte no. El resultado y su cuenta no cambian (REQ-224). | — |
| REQ-237 | Un punto queda como consulta externa (espera la hoja de compliance) solo si el texto del pliego nombra una consulta del catálogo, y entonces rige para todas las ofertas. Si el modelo opina que algo se verifica afuera, eso se muestra como nota en la ficha y el punto sigue su lectura. Todo punto que espera la hoja dice qué consulta espera. | — |
| REQ-238 | Cuando el texto de un requisito cita un artículo de una norma que está en la base de normativa, el sistema debe asociar ese artículo al requisito al armar la matriz, mostrarlo en la matriz para que la Comisión lo confirme o lo quite, y dárselo al modelo al evaluar antes que los artículos genéricos. Si la norma citada no está en la base, la matriz lo avisa. | Normas citadas por el pliego |
| REQ-239 | Ninguno de estos cambios puede proponer «Cumple» sin pasar por la segunda lectura cuando ella corresponde, ni apoyar una regla en palabras del texto libre que escribe el modelo (ADR-0095). | Constitución; ADR-0095 |

## Criterios de aceptación

Criterio numérico de la feature, medido una vez con el caso del piloto después de volver a evaluar (umbral escrito antes de medir, ADR-0024):

- Requisitos cuyo resultado difiere entre ofertas por la forma de decidir del sistema: de 10 a 4 o menos. La línea de base medida con el comando dio 10 (no 8, que era un conteo a mano); 4 son los de «probablemente cumple», que no cambian por decisión (umbral corregido antes de medir, ADR-0106, punto 3).
- Puntos «Para revisar»: de 20 a 18 o menos.
- Puntos que pasan a «Cumple» sin segunda lectura cuando correspondía: 0. Se mide en el paso aparte en que se activa la segunda lectura externa (ADR-0104, punto 10; ADR-0106, punto 4).
- Control de números: 0 diferencias.

Por requisito:

- **REQ-233.** Dado un procedimiento cuya página del Portal lista dos requisitos y ambos dicen que requieren documentación electrónica, cuando se evalúa el requisito de presentación, entonces las tres ofertas quedan «Cumple, propuesto por el sistema» con el dato del Portal citado. Dado que uno pide Mesa de Entrada, entonces las tres quedan «Para revisar» con la pregunta que nombra ese requisito del Portal.
- **REQ-234.** Dadas dos ofertas leídas completas en las que la lectura respondió «no consta» a la misma condición, una con párrafo copiado y otra sin él, cuando se combina el resultado, entonces las dos tienen la condición «no se da» y el mismo estado.
- **REQ-235.** Dado un requisito cuya condición no se da (con dato del Portal) y cuya lectura concluyó «cumple», entonces el punto es «No aplica, propuesto por el sistema». Dado el mismo caso con lectura «no cumple», entonces es «Para revisar» y la ficha muestra ambas.
- **REQ-236.** Dado un punto «Probablemente cumple, a verificar», cuando se abre su tarjeta, entonces se lee una frase con lo confirmado y lo no confirmado por la segunda lectura, y los números del resumen no cambian.
- **REQ-237.** Dado un requisito cuyo texto no nombra ninguna consulta del catálogo y que el modelo marcó como externo en una sola oferta, entonces en ninguna oferta espera la hoja, y la ficha de esa oferta muestra la nota. Dado un requisito que nombra el Registro de Proveedores, entonces espera la hoja en todas las ofertas sin hoja y la tarjeta nombra la consulta.
- **REQ-238.** Dado un requisito que cita «artículo 7, inciso m» de una norma cargada, cuando se arma la matriz, entonces ese artículo figura asociado al requisito y, al evaluar, forma parte de lo que recibe el modelo. Dado que cita una norma que no está en la base, entonces la matriz lo avisa y no asocia nada.
- **REQ-239.** Dado cualquier punto que estos cambios lleven a «Cumple», entonces tiene registrada su segunda lectura cuando la regla la exige.

Sin caso inventado, por decisión del responsable del 2026-12-09 (ADR-0104, punto 7): antes de evaluar, un ensayo de solo lectura aplica las reglas nuevas a las salidas guardadas del caso real; después, la evaluación y la medición.

## Requisitos no funcionales

- Una sola medición con el caso real al cierre; como máximo dos rondas de ajuste (ADR-0024). Antes de cualquier ajuste, guion de solo lectura con el conteo por causa (ADR-0095).
- Volver a evaluar el caso del piloto no debe llevar más que la evaluación original del caso.
- Las reglas nuevas no agregan llamadas a servicios externos.

## Fuera de alcance

- Cambiar la barrera de la segunda lectura o el tratamiento de «probablemente cumple» (ADR-0103).
- Las diferencias legítimas entre ofertas (documentos distintos o faltantes).
- Ampliar el catálogo de consultas externas.
- Los hallazgos abiertos de la revisión de pantallas que no son de consistencia entre ofertas.

## Datos involucrados

El caso del piloto (documentos del procedimiento y de las ofertas) es material local: no va al repositorio ni a tests, commits o informes (P4). Los tests usan casos inventados. La página del procedimiento del Portal es pública.

## Preguntas abiertas

Ninguna.
