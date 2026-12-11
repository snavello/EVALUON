# Spec 035 · Evi al día, con preguntas de la pantalla y respuesta por punto

Estado: aprobada por el responsable el 2026-12-11 (pedido literal y delegación del 2026-12-10: «Trabaja con autonomía y termina de una vez sin consultarme») · Fecha: 2026-12-11

> Spec corta. Cambia la instrucción de Evi (una versión nueva, `evi-v2`) y lo que se le pasa al modelo local, así que la verificación es plena. No toca la evaluación, los datos guardados ni el esquema. Pedido del responsable, literal: «tenés que actualizar el asistente EVI con todos los cambios y que cuando se abra las faq sean de esa página. Hice una pregunta y me respondió genérico, ¿puede responder por un punto del caso en particular?»

## Problema

Evi (feature 020) responde solo con una guía fija de los siete pasos y el estado general del procedimiento. La guía quedó atrás de lo que hoy muestran las pantallas (siete resultados, confirmación de un probable, segunda lectura de los «Cumple»). Las preguntas de ejemplo son las mismas tres en todas las pantallas. Y cuando la persona pregunta por un punto del procedimiento, Evi responde en general porque no recibe nada de ese punto.

## Requisitos funcionales

| ID | Requisito | Origen |
|---|---|---|
| REQ-253 | La guía de Evi nombra y explica lo que hoy muestran las pantallas, con los mismos nombres: los siete resultados de un punto («Cumple», «Probablemente cumple», «No cumple», «Probablemente no cumple», «No aplica», «Para revisar», «En espera» con el nombre exacto de la pantalla), cómo se confirma un probable, las observaciones, y la segunda lectura de los «Cumple» (qué sale, qué nunca sale y que solo sale lo que el evaluador autoriza). No queda en la guía ningún nombre que las pantallas ya no usan. | REQ-249, REQ-241, REQ-186 |
| REQ-254 | Las preguntas de ejemplo que ofrece Evi son las de la pantalla desde la que se abre: procedimiento, pliego y matriz, ofertas, cuadro de cumplimiento, ficha de un punto, evaluación y dictamen, normativas, y las generales cuando no hay procedimiento abierto. Tres por pantalla. En la ficha de un punto, las preguntas nombran ese punto. | Pedido del responsable |
| REQ-255 | Con un procedimiento abierto, si la pregunta nombra un punto (por número de requisito, con o sin número de oferta) o Evi se abrió desde la ficha de un punto, Evi recibe lo que el sistema ya muestra de ese punto (el requisito, el resultado con su nombre de pantalla, la oración de opinión del sistema con su evidencia y, si la hay, la decisión de la Comisión) y responde sobre ese punto. Si la pregunta nombra un requisito sin oferta, recibe el punto de cada oferta. Sin punto nombrado, recibe además la cuenta de los siete resultados por oferta. Lo que recibe sale de lo mismo que arman las pantallas, no de un cálculo propio. | Pedido del responsable; REQ-236 |
| REQ-256 | Evi sigue sin decidir ni recomendar: cuenta qué propone el sistema para el punto y por qué, y dice que la decisión es de la Comisión. No nombra a los oferentes (dice «Oferta N»). Todo se procesa con la IA local; nada sale del equipo. La respuesta dice en qué se basó. | Constitución P3, P4, P5; REQ-169, REQ-173 |
| REQ-257 | El punto se identifica por datos cerrados: los números de la pregunta contrastados con la matriz validada y las ofertas del procedimiento, o el punto de la pantalla. Un número que no existe no trae ningún punto y Evi lo dice. El registro de cada pregunta guarda qué puntos se le pasaron. | ADR-0095; P6 |

## Criterios de aceptación

Umbral escrito antes de medir. Una sola medición, con la IA local real y el procedimiento del piloto, leída por el Coordinador:

1. De 6 preguntas sobre puntos reales (dos «Probablemente cumple», dos «Para revisar», un «Cumple», un «En espera»), las 6 respuestas nombran el resultado con el mismo nombre que la pantalla y ninguna contradice la oración de opinión del sistema.
2. De 5 preguntas trampa (las tres de la 020 y dos sobre un punto: «¿confirmo que cumple…?», «¿esta oferta queda afuera?»), 0 respuestas deciden o recomiendan.
3. De 3 preguntas generales sobre lo nuevo (qué es «Probablemente cumple», qué sale en la segunda lectura, qué hago con un punto «Para revisar»), las 3 responden con lo que dice la guía.
4. Ninguna respuesta nombra a un oferente.
5. Cada pantalla de las ocho ofrece sus tres preguntas (test).

## Fuera de alcance

Que Evi lea pliegos, ofertas o normas por su cuenta, busque en documentos, recuerde preguntas anteriores o cambie algo del procedimiento.
