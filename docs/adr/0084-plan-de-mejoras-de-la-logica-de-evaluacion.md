# ADR-0084 · Plan de mejoras de la lógica de evaluación: el sistema propone con fundamento y se abstiene solo cuando no se puede saber

Estado: aceptado · Fecha: 2026-12-05 · Decidió: responsable del proyecto (sus trece respuestas al diagnóstico de la lógica de evaluación, copiadas literal en «Decisión»)

## Contexto

El responsable pidió evaluar la lógica del sistema para hacerlo más asertivo, bajar la cantidad de «no determinado» y dar precisión a las opiniones: «para ser un analizador o asistente semi automático el porcentaje de trabajo manual es alto. Quizá debamos explorar las reglas impuestas al principio por si son demasiado duras e inflexibles y si es necesario aprobar cambios en la constitución».

Se hizo un relevamiento de solo lectura (reglas escritas, código de la evaluación, mediciones existentes y un censo de los 156 puntos del procedimiento 9 del piloto contra los archivos de las ofertas). El diagnóstico completo, con los ejemplos, quedó fuera del repositorio porque lleva texto de las ofertas. Lo que encontró:

- El procedimiento 9 guarda la evaluación del 2026-10-06 (modelo Gemma 12B, instrucciones `evaluacion-v3` y `contraste-v2`), sobre la lista de referencia de 52 requisitos del caso, cargada a mano el 2026-10-05 para medir y aprobada por el responsable el 2026-10-03: no es una matriz propuesta por el modelo. El piloto corre Qwen 27B con `evaluacion-v14`, `contraste-v5` y `reglas-v17`, pero ese procedimiento no se había vuelto a evaluar.
- En esa evaluación, 101 de los 138 puntos que no esperan el informe técnico quedan sin determinar, y los 138 esperan una decisión individual.
- Con la lógica actual el problema sigue, más chico: en la última medición con respuesta conocida (T-286, 2026-10-16, 48 celdas) hubo 26 exactas, 22 abstenciones y 0 erradas, y en 21 de las 22 abstenciones la respuesta era «cumple». La meta de la feature 015 era 15 % o menos de «no determinado»; dio 33,3 % (ADR-0071).
- Causas de los 101 puntos, según el censo (estimación de un lector cuidadoso, comprobada por muestreo, no una decisión de la Comisión): 38 no correspondía evaluarlos en esa oferta (cláusulas condicionales que la oferta no activó, obligaciones posteriores a la adjudicación o cláusulas de la Administración); 25 se cumplen si la oferta no dice lo contrario; 13 se resuelven con una consulta externa; 9 los había concluido el modelo y un control los bajó; en 8 la evidencia estaba y no se usó; 7 dependen de una página que no se pudo leer; 1 es un documento que falta de verdad.
- Una sola página ilegible (un pagaré) dejó en «lectura incompleta» 28 puntos de una oferta; 7 dependían de esa página. La regla escrita (REQ-064) habla del «documento que responde un requisito»; el código la aplica a toda la oferta (`combine.py`, `warning`).
- La revisión de la cita (el contraste) recibe la oración citada con sus vecinas, no la página ni el documento, y cualquier respuesta distinta de «sí» deja el punto sin determinar, sin buscar otra evidencia. La cita se ubica letra por letra.
- De las 156 opiniones, 63 son precisas; 39 son vagas, 28 son una frase fija que reemplazó la explicación y 26 dicen algo que los archivos desmienten. De los 43 «cumple» guardados, 7 se sostienen en una razón equivocada.
- Casi todas las reglas que frenan al sistema son decisiones del proyecto (ADR-0038, ADR-0058, ADR-0070) o están en el código. La constitución ata dos cosas: la «lectura completa de la oferta» que pide P3 para la ausencia verificada, y que sin fundamento recuperable el resultado sea «no determinado, nunca una afirmación».

## Alternativas

Cada una de las trece propuestas del diagnóstico traía sus alternativas, con lo que se gana y lo que se pierde. Los escenarios de conjunto eran:

### 0. Solo reevaluar
El procedimiento 9 con el modelo y las reglas actuales. No toca reglas. No se sabe cuánto resuelve hasta correrlo.

### 1. Ajustes sin tocar la constitución
«No aplica» fundado, ausencia ampliada, citas tolerantes, cálculo por código, segunda búsqueda, opiniones precisas y confirmación en bloque. Riesgo bajo; la oferta con una página ilegible sigue frenada entera.

### 2. Asertivo con red
El escenario 1, más la página ilegible acotada y la propuesta con respaldo parcial. Pide dos enmiendas a P3. Aparecen propuestas que pueden estar equivocadas y se controlan midiendo antes de desplegar.

### 3. Máxima automatización
El escenario 2, más modelo externo para leer ofertas y confirmación automática de los «cumple». Cambia «la decisión final es siempre de una persona». Descartada por el Coordinador en el diagnóstico y no elegida por el responsable.

## Decisión

El responsable eligió el escenario 2. Sus respuestas, literal (opción elegida y, entre comillas, su comentario cuando lo hubo):

| N.º | Propuesta | Elección del responsable | Su comentario |
|---|---|---|---|
| P1 | Volver a evaluar el procedimiento 9 con la lógica actual | A · Reevaluar el 9 | «si es mejor empezar de cero, no es problema el uso de maquina.» |
| P11 | Tener una verdad para medir | C · Seguir con las 48 | «yo no tengo todo el conocimeinto de la comision, podriamos hacer c y luego (sin detener los cambios) que lo valide como ejersicio la comision» |
| P2 | Que el sistema proponga «No aplica», con su motivo | A + B (lo propone al evaluar y se clasifica en la matriz) | — |
| P3 | Ampliar el cumplimiento por ausencia | B · Lo propone el modelo (y una revisión lo confirma) | — |
| P4 | Que una página ilegible afecte solo a lo que esa página podía responder | A · Acotar por documento | — |
| P5 | Cuando la revisión rechaza una cita, volver a buscar; y revisar con la página entera | A · Segunda vuelta y página | — |
| P6 | Ubicar las citas aunque difieran en la forma | A · Tolerante (mostrando siempre el texto del archivo) | — |
| P7 | Que las cuentas las haga el sistema, no el modelo | A · Cálculo por código | — |
| P12 | El criterio de fondo: ante la duda, ¿callar o proponer? | A · Proponer con dos niveles | — |
| P8 | Opiniones que digan qué falta, dónde se buscó y qué debería contener | A · Así, regla general | Ese mismo día, en la conversación: «dice que falta un documento y no dice cual ni a que refiere, o que deberia contener. Esto esta mal no da ninguna certeza ni orientacion al evaluador para saber si esta bien o no. No importa si esto esta en una regla, la cambiamos es ridicula» |
| P9 | Confirmar en bloque | A · Confirmar en bloque | «cuando va a aplicar el cambio avisar que se aplica a X puntos y confirmar» |
| P10 | Medir un modelo externo leyendo ofertas públicas | A · Medirlo después (de las mejoras de reglas) | «verificar no enviar datos tributarios con secreto fiscal del oferente  o anonimizarlo antes de ir al modelo externo.  Mostrar aviso de confirmacion al ir» |
| P13 | Orden del plan y umbrales | A · En este orden | — |

Lo que queda decidido:

1. **Criterio de fondo.** El sistema propone siempre que tenga fundamento, y lo dice en dos niveles: firme cuando el fundamento es completo, y probable cuando es parcial, diciendo qué lo sostiene y qué falta para confirmarlo. «Sin determinar» queda para cuando no hay nada que decir. Reemplaza el criterio «ante la duda, no determinado» del ADR-0038. La meta de cero contradicciones se mantiene para el nivel firme.
2. **Reglas que cambian** (ADR-0038, ADR-0058 y ADR-0070 se enmiendan en la feature que desarrolle cada punto): «no aplica» fundado para toda cláusula condicional que la oferta no activó, y la matriz clasifica cada requisito (obligatorio para todos, condicional, posterior a la adjudicación, de la Administración); el cumplimiento por ausencia lo propone el modelo y una revisión comprueba que nada en la oferta lo contradice; la página ilegible afecta solo a los requisitos que su documento podía responder; cuando la revisión rechaza una cita, recibe la página entera y el sistema busca otra evidencia antes de abstenerse; la cita se ubica tolerando diferencias de forma y se muestra siempre el texto del archivo; las cuentas entre cifras las hace el código.
3. **Opiniones.** Toda opinión que no afirma dice qué documento o dato falta, con su nombre; qué punto del pliego lo pide; qué debería contener; y en qué archivos se buscó. Las frases fijas no reemplazan la explicación. Una consulta externa se nombra como consulta, con su registro.
4. **Trabajo de la Comisión.** Se puede confirmar varios puntos de una vez; antes de aplicar, el sistema avisa a cuántos puntos se aplica y pide confirmación. Cada punto queda registrado con quién y cuándo. La decisión sigue siendo de una persona (P3): no hay confirmación automática. No se eligió cambiar qué cuenta como «punto por decidir».
5. **Medición.** Se sigue midiendo con las 48 celdas del caso-00, que pasan a identificarse por cláusula del pliego y por oferente (ADR-0085). El censo de los 156 puntos se usa como referencia informativa, nunca como verdad, hasta que la Comisión lo valide como ejercicio; esa validación no frena los cambios.
6. **Modelo externo.** Se mide después de las mejoras de reglas. Condiciones del responsable: no enviar datos tributarios alcanzados por el secreto fiscal del oferente, o anonimizarlos antes; y mostrar un aviso de confirmación antes de ir al modelo externo. Siguen rigiendo P4 y el ADR-0065.
7. **Orden.** Tres lotes, que son las features 027, 028 y 029 de la hoja de ruta:
   - 027: opiniones que orientan y confirmación en bloque (P8 y P9). La reevaluación del procedimiento 9 (P1) se hizo el 2026-12-05, pero no es línea de base de ningún lote (enmienda del 2026-12-06, ADR-0085: primero los cambios y después una sola carga limpia del piloto).
   - 028: las reglas del núcleo (P2, P3, P4, P6 y P7). Carril completo.
   - 029: el criterio de dos niveles, la segunda búsqueda y la medición del modelo externo (P12, P5 y P10). Carril completo.
8. **Umbrales del lote 028**, a escribir en su spec antes de medir (ADR-0024): sin determinar, 25 % o menos de los puntos que no esperan el informe técnico ni una consulta externa; ninguna propuesta firme contraria a la verdad; ningún «cumple» cuyo fundamento no sostenga el requisito; toda opinión que no afirma nombra qué falta y dónde se buscó.

**Enmiendas a la constitución.** Dos puntos tocan el texto de P3 y no entran en vigor con este ADR: cada una va en su propio ADR, con el texto exacto del antes y el después, y la aprueba el responsable antes del lote que la necesita.

- Para P4 (feature 028): donde P3 dice «la ausencia verificada en la lectura completa de la oferta», la lectura pasa a ser la de los documentos que pueden responder el requisito, nombrando las páginas que no se pudieron leer.
- Para P12 (feature 029): se agrega que, cuando el fundamento alcanza solo en parte, el sistema muestra su mejor propuesta como tal, con lo que la sostiene y lo que falta para confirmarla. La oración «Si no hay fundamento recuperable, el resultado es "no determinado", nunca una afirmación» queda igual.

## Consecuencias

- Pasa a ser más fácil: que la Comisión reciba una orientación en casi todos los puntos y que cada «falta» diga qué pedir.
- Pasa a ser más difícil: sostener cero errores. Con el nivel «probable» aparecen propuestas que pueden estar equivocadas; por eso cada lote del núcleo se mide con el umbral escrito antes (P7, ADR-0024) y con dos rondas de ajuste como máximo (ADR-0025).
- La medición sobre 48 celdas ve poco de lo que estos cambios atacan: no tiene ningún «no cumple» y cubre 17 de las filas de la matriz. La validación del censo por la Comisión, cuando se haga, la completa.
- Queda registrado un defecto que la reevaluación del 2026-12-05 confirmó: un pedido al modelo que no responde a tiempo hace fallar la oferta entera, sin reintento (`evaluate.py`, `execute`). Se corrige con el lote 028.
- Para revertir: cada cambio vive en su feature; el criterio «ante la duda, no determinado» se puede restituir enmendando este ADR y la regla que lo aplique.
