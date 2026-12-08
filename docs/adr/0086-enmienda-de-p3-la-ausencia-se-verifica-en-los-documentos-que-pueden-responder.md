# ADR-0086 · Enmienda de P3: la ausencia se verifica en los documentos que pueden responder el requisito

Estado: aceptado · Fecha: 2026-12-07 · Decidió: responsable del proyecto («1 a   2a (pidiendo autorizacion a evaluador para salir)   3 a», a la opción «A. Aprobar el texto» tal como se le planteó, con el antes y el después de la frase). La constitución pasó a la versión 1.7.

## Contexto

El principio P3 de la constitución (versión 1.6) admite como fundamento «la ausencia verificada en la lectura completa de la oferta». En la práctica, una sola página que no se pudo leer frena toda la oferta: en el procedimiento 9 del piloto, la página ilegible de un pagaré dejó 28 puntos de esa oferta sin poder concluirse, y solo 7 dependían de ese archivo (ADR-0084).

En el diagnóstico del 2026-12-05 el responsable eligió la alternativa «A · Acotar por documento» de la propuesta P4, que decía que pedía enmendar la constitución: «Solo quedan en "no se pudo leer" los requisitos que el archivo ilegible podía responder, por su tipo (garantía, declaración, técnica). El resto se evalúa normal, con el aviso.» El ADR-0084 dejó escrito que la enmienda iría en su propio ADR, con el texto exacto del antes y el después, y que la aprueba el responsable antes del lote que la necesita.

El 2026-12-06 el responsable pidió no recibir más pedidos de autorización para seguir adelante ni para desplegar. El Coordinador entiende que esa instrucción no alcanza al texto de la constitución, que solo cambia con su aprobación expresa («Enmiendas»). Por eso este ADR queda propuesto.

## Alternativas

### 1. No enmendar
La ausencia sigue pidiendo la lectura completa de la oferta. Una página ilegible sigue frenando los puntos que se resuelven por ausencia o por un documento que falta.

### 2. Enmendar P3 como se propone abajo
La elegida en el diagnóstico.

## Decisión

En P3, una sola frase cambia.

Antes:

> la ausencia verificada en la lectura completa de la oferta (para un requisito que se cumple si la oferta no dice algo en contra: se nombran los documentos leídos y que ninguno lo contradice)

Después:

> la ausencia verificada en la lectura de los documentos de la oferta que pueden responder el requisito, nombrando las páginas que no se pudieron leer (para un requisito que se cumple si la oferta no dice algo en contra: se nombran los documentos leídos y que ninguno lo contradice)

El resto de P3 queda igual, incluida la oración «Si no hay fundamento recuperable, el resultado es "no determinado", nunca una afirmación». La constitución pasaría a la versión 1.7.

## Consecuencias

- Pasa a ser más fácil: que una foto mala de un documento no frene decenas de puntos que ese documento no podía responder.
- Pasa a ser más difícil: garantizar que lo ilegible no decía nada sobre otro tema. Se atenúa con el aviso, en cada punto y al pie del Cuadro, de qué páginas no se pudieron leer.
- Impacto sobre specs: habilita la segunda parte de REQ-208 de la feature 028 (dar por verificada una ausencia, o por faltante un documento, sin haber leído toda la oferta). El resto de la 028 no depende de este ADR.
- Para revertir: se restituye la frase anterior y la versión.
