# ADR-0106 · Cierre de la feature 032: el responsable delega las decisiones que faltan y aprueba el despliegue

Estado: aceptado · Fecha: 2026-12-10 · Decidió: responsable del proyecto («Empezá a cerrar de una vez, toma vos las decisiones que faltan, ya tenés mi criterio, y desplega y sigamos así terminamos de una vez. Necesito una versión cerrada si o si»)

## Contexto

La feature 032 tenía catorce tareas integradas, una en verificación y quedaban el despliegue, la evaluación del piloto y la medición. Había decisiones menores abiertas y el responsable pidió cerrar la versión sin más rondas.

## Decisiones

1. **Aprobación del despliegue** de la feature 032 en el piloto: la frase de arriba.
2. **Delegación:** las decisiones que falten para cerrar esta versión las toma el Coordinador con el criterio ya fijado por el responsable (ADR-0084, ADR-0095, ADR-0104) y las registra acá. No cubre el texto de la constitución, ni salidas a servicios externos distintas de la ya decidida (ADR-0104, punto 10), ni decisiones de otra feature.

Decisiones tomadas por el Coordinador bajo esa delegación:

3. **Umbral 1 de la spec corregido antes de medir:** «requisitos cuyo resultado difiere entre ofertas por la forma de decidir del sistema: de 10 a 4 o menos». La spec decía «de 8 a 3 o menos» sobre un conteo hecho a mano; la línea de base medida con el comando (T-461) dio 10, de los cuales 4 son «probablemente cumple» (requisitos 3, 5, 7 y 17), que por la decisión 4 del ADR-0104 no cambian.
4. **Umbral 3** («Cumple» sin segunda lectura cuando correspondía: 0): se mide en el paso aparte en que se activa la etapa externa (ADR-0104, punto 10); con la etapa apagada el comando los informa como candidatos, no como incumplimiento.
5. **Frase del párrafo escrito y no encontrado, aprobada:** «Falta saber si este punto aplica. La lectura no encontró que se dé la condición, pero escribió un párrafo que el sistema no pudo ubicar en los archivos de la oferta. Indique si el punto rige para esta oferta.» Sigue el molde de la frase 16 que el responsable aprobó.
6. **Sin ensayo previo sin placa (T-472):** se reemplaza por una prueba directa sobre el caso real: tras desplegar se evalúa primero la oferta más chica; si sale bien de forma, las otras dos. El comando de medición compara contra la línea de base.
7. **Suite de cierre:** suite completa sobre main en `5c318916` (12.827 pasan, 2 fallan: el mismo caso, un nombre de motivo que T-476 corrige). T-476 toca solo `assessment` y `journey`, y su verificación corrió esas dos carpetas completas sobre una rama que ya traía todo lo demás (3.899 y 2.809 pasan). No se repite la suite completa antes de desplegar.
8. **Dos reglas anteriores que leen texto libre del modelo quedan como están en esta versión**, como excepción conocida al ADR-0095: la lista de frases de `criteria.says_no_content` sobre el campo `dato` (interviene en «No aplica» por condición y en los «Cumple» por ausencia y con partes impuestas, con la revisión local como barrera) y las frases de `signature.py` (llevan a «Cumple, falta mirar la firma», que la Comisión confirma de a uno, ADR-0093). Motivo: cambiarlas abre otra ronda de medición y el responsable pidió una versión cerrada. Se revisan después de la primera prueba con la Comisión.

## Alternativas

Seguir consultando cada punto (más rondas, sin versión cerrada); repetir la suite completa tras T-476 (hora y media más, sin cobertura adicional); hacer el ensayo sin placa (una tarea de desarrollo más antes de ver un resultado real).

## Consecuencias

- La spec 032 se actualiza con el umbral corregido.
- Quedan para la versión siguiente: las dos excepciones del punto 8, la reversibilidad de «Quitar» un artículo en la matriz, la puerta de la salida externa frente a la marca del modelo, y los hallazgos menores de las verificaciones de T-471 y T-476.
