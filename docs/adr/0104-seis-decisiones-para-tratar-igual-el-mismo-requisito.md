# ADR-0104 · Seis decisiones para que el mismo requisito se trate igual en todas las ofertas

Estado: aceptado · Fecha: 2026-12-09 · Decidió: responsable del proyecto (frases literales en cada decisión)

## Contexto

Al revisar el caso del piloto como usuario (feature 031) se corrió un guion de solo lectura sobre las salidas guardadas (ADR-0095). De los 32 requisitos que se evalúan, 15 dan resultados distintos entre las tres ofertas (45 puntos). En 7 requisitos (21 puntos) la diferencia es legítima: las ofertas traen documentos distintos. En 8 requisitos (24 puntos) la diferencia viene de cómo decide el sistema. Un segundo guion mostró además que tres requisitos que citan un artículo de una norma general se evaluaron sin ese artículo a la vista (9 puntos).

Las opciones se presentaron al responsable de a una, con el ejemplo real y la recomendación.

## Decisiones

1. **La marca de presentación sale del Portal** («si la 1»). La página del procedimiento del Portal dice, por requisito, si «Requiere adjuntar documentación electrónica» o «Requiere presentar en Mesa de Entrada». El sistema lee ese dato y decide con él el requisito que pide presentar en papel solo cuando el Portal lo indica: si ningún requisito del Portal pide Mesa de Entrada, el punto es «Cumple» propuesto con el dato del Portal como evidencia; si alguno lo pide, queda «Para revisar» con la pregunta concreta. Vale igual para todas las ofertas.
2. **«No consta» se decide por la respuesta cerrada** («si la 1»). Cuando la lectura responde «no consta» a la condición de un requisito y la oferta se leyó completa, la condición «no se da», haya o no copiado un párrafo. El párrafo se muestra como lo que el sistema miró. Un «Cumple» que resulte de ahí pasa igual por la segunda lectura.
3. **Manda la condición, salvo contradicción** («si tambien la 1»). Si la condición de un requisito no se da, con cita o dato del Portal, el punto es «No aplica» propuesto aunque la lectura del requisito haya concluido «cumple». Si la lectura concluyó «no cumple», va a «Para revisar» con las dos cosas a la vista.
4. **La barrera de la segunda lectura se mantiene y se explica mejor** («si»). «Probablemente cumple, a verificar» (ADR-0103) no cambia. La tarjeta dice en una frase qué confirmó la segunda lectura y qué parte no. Solo exposición.
5. **Un punto es de consulta externa solo por el texto del pliego** («uno»). Espera la hoja de compliance únicamente si el pliego nombra una consulta del catálogo, igual para todas las ofertas. La opinión del modelo de que algo «se verifica afuera» queda como nota en la ficha y el punto sigue su lectura.
6. **El artículo que el requisito cita se asocia solo** («uno sin dudas»). Cuando el texto del requisito cita un artículo de una norma que está en la base de normativa, el sistema lo asocia al armar la matriz, lo muestra para que la Comisión lo confirme y se lo da al modelo antes que los artículos genéricos.

7. **Sin caso inventado para esta feature** («por que un caso inventado, hagamoslo sobre el real, el invento puede no ser adecuado, este ya sabemos que lo es», al revisar el plan). La prueba y la medición van directo sobre el caso real; antes de evaluar, un ensayo de solo lectura aplica las reglas nuevas a las salidas guardadas. Excepción al corte vertical del ADR-0025; los tests siguen con datos inventados (P4).

8. **Las frases nuevas de pantalla, aprobadas** («1 ok las 13 frases», 2026-12-09). Son las trece presentadas con ejemplos del caso real: cinco de la matriz (artículo asociado, norma no cargada, artículo no hallado, inciso no hallado, artículo con modificaciones vigentes) y ocho de la ficha (presentación por el Portal en sus dos formas, «No aplica» con la lectura que había concluido que cumple, «Falta saber si este punto aplica» por contradicción, «Lo que el sistema miró», las dos de «probablemente cumple» y la nota de consulta externa). Quedan copiadas en `specs/032-consistencia-entre-ofertas/tasks.md`.
9. **El caso riesgoso de la condición va a revisión** («2 si el caso es riesgoso a verificar», 2026-12-09). Ajusta la decisión 2: cuando la lectura respondió «no consta» a la condición y copió un párrafo de la oferta, y la lectura del requisito no muestra nada sobre el tema, el punto no queda «No aplica» propuesto: va a «Para revisar» como «Falta saber si este punto aplica», con el párrafo a la vista. Motivo: la verificación de T-465 mostró que ese es el único camino por el que una condición que sí se da podía terminar en «No aplica» sin ningún control posterior. El resto de la decisión 2 no cambia: si la lectura del requisito sí muestra el tema, el punto se evalúa normalmente.

10. **La segunda lectura externa de los «Cumple» se activa en el piloto después de medir esta feature** («1», a la opción «Activarlo después de medir la feature», 2026-12-09). La línea de base mostró que en el piloto la etapa del verificador externo está apagada: ningún «Cumple» pasó por ella, y 9 de los 49 propuestos serían sus candidatos. Orden decidido: primero se vuelve a evaluar y se mide la feature 032 con la etapa apagada, igual que la línea de base; después se activa y se mide aparte cuántos «Cumple» objeta. Es el visto bueno expreso del responsable para que salgan a la API externa los párrafos citados de esos puntos, con las reglas vigentes: nada sale sin la autorización del evaluador en pantalla, los documentos de identidad, impositivos, previsionales y de sanciones nunca salen, y rige el tope de 5 USD por procedimiento (ADR-0103). El umbral 3 de la spec («Cumple» sin segunda lectura cuando correspondía: 0) se mide con la etapa activa, en ese segundo paso.

11. **Frases 14 a 17 aprobadas, y la 7 queda como salió** («Están ok todas», 2026-12-10). 14: cita que puede corresponder a más de un texto de la norma. 15: el requisito cita más artículos que el tope. 16: el caso riesgoso de la condición que va a revisión. 17: los artículos que el sistema tuvo a la vista, en «Ver el detalle». La frase 7 empieza con el nombre del motivo («Sin dato suficiente para decidir.») en lugar de «Para revisar.», que ya figura como estado de la tarjeta. Los textos quedan copiados en `specs/032-consistencia-entre-ofertas/tasks.md`.
12. **El párrafo escrito pero no encontrado también va a revisión** (Coordinador, 2026-12-10, en aplicación del punto 9). La verificación de T-475 concluyó que es el mismo riesgo: la lectura respondió «no consta» y escribió un párrafo que el sistema no pudo ubicar en los archivos; con lectura completa y sin nada del tema en la lectura del requisito, el punto terminaba «No aplica» propuesto. Va a «Para revisar» (T-476). El responsable fue informado antes de hacerlo.

## Alternativas

En cada decisión se ofrecieron «dejarlo como está» y una variante intermedia (solo cambiar la pregunta; frenar siempre; solo con dato del Portal; destrabar con el Portal; marcar para todas; solo avisar). Se descartaron porque dejaban el trabajo manual o la inconsistencia a medias; la variante que destrababa «probablemente cumple» con un dato del Portal se descartó porque debilita la barrera del ADR-0103.

## Consecuencias

- Feature 032, carril completo para las decisiones 1, 2, 3, 5 y 6 (tocan lógica de evaluación y matriz); la 4 es de exposición.
- Según el diagnóstico, cambiarían unos 9 puntos del caso del piloto (2 + 2 + 4 + 1) y 9 puntos se vuelven a evaluar con su artículo a la vista. Son conteos del guion, no una medición: se mide una vez, con el caso real, al cierre (ADR-0024, ADR-0095).
- Las reglas se apoyan en el texto del pliego, en datos del Portal y en campos cerrados de la respuesta; ninguna en palabras del texto libre del modelo.
- El pliego general y su disposición no hay que subirlos por caso: están en la normativa. Las pantallas dejan de decir que «faltan» (T-460).
- Revertir: cada decisión es una regla separada y se puede volver atrás sola.
