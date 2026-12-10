# ADR-0110 · La clasificación de «probable» se calcula al leer, y «Confirmar» un probable registra la decisión de la Comisión

Estado: aceptado · Fecha: 2026-12-10 · Decidió: Coordinador, dentro del plan 034 (decisiones técnicas; el qué lo decidió el responsable en el ADR-0109 y en la spec 034)

## Contexto

La spec 034 pide que «Probablemente cumple» y «Probablemente no cumple» se apliquen a la evaluación ya guardada sin volver a evaluar, y que la Comisión pueda confirmarlos, corregirlos o rechazarlos. Los resultados guardados son de solo inserción. Hoy «confirmar» sobre un punto sin determinar no lo mueve.

## Decisión

1. La clasificación se calcula al leer, con una sola función que usan todas las pantallas y la medición, a partir de campos cerrados ya guardados. Sin columna ni migración. Un campo que falta en una corrida vieja cuenta como «sin evidencia»: nunca fabrica un probable.
2. «Confirmar» un probable registra una decisión de la Comisión con el resultado que el sistema veía probable, por el camino de corrección que ya existe, con una nota editable y la marca de que venía de un probable en el registro de auditoría. Sin esquema nuevo.
3. Un probable no es una propuesta: no suma a «Cumple» ni a «No cumple» y no entra en la confirmación en conjunto. Suma al número del menú como trabajo por hacer.

## Alternativas

Guardar la clasificación en el resultado al evaluar (no alcanza a lo ya guardado y obliga a volver a evaluar). Una acción nueva de decisión para los probables (cambia el esquema por algo que la corrección ya cubre).

## Consecuencias

- Una consulta más por pantalla, memorizada por pedido.
- Reversible sin migración: quitar la función devuelve los puntos a «Para revisar».
