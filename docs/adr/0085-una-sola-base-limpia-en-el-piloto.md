# ADR-0085 · Una sola base limpia en el piloto: primero los cambios, después una carga de cero

Estado: aceptado · Fecha: 2026-12-06 · Decidió: responsable del proyecto («Sí, así», a la pregunta «¿Vamos así: primero los cambios y después una sola carga limpia de 8000?»)

## Contexto

El ADR-0084 (plan de mejoras de la lógica de evaluación) tomaba la reevaluación del procedimiento 9 del piloto como línea de base. Se hizo el 2026-12-05 (Qwen 27B, `evaluacion-v14`, `contraste-v5`, `reglas-v17`; 105 minutos, sin fallas), sobre la misma lista de 52 requisitos:

- En los 138 puntos que no esperan el informe técnico, «cumple» pasó de 37 a 30 y «sin determinar» de 93 a 105; ningún punto salió «no aplica».
- Contra las 48 respuestas conocidas, llevadas a la lista de 52 con un cruce por cláusula del pliego hecho por el Coordinador (60 puntos): la evaluación de octubre acertaba 19, no respondía 34 y se equivocaba en 7; la nueva acierta 13, no responde 45 y se equivoca en 2.

Al hacerla y compararla, el Coordinador le rectificó cuatro veces al responsable lo que le había informado:

1. La lista de 52 requisitos del procedimiento 9 no la propuso el modelo: es la lista de referencia cargada a mano (ya corregido en el ADR-0084).
2. Las ofertas 2 y 3 están numeradas al revés entre el procedimiento 9 y el 10.
3. El procedimiento 9 no tiene cargados los datos del Portal, así que las reglas que usan el Portal o la forma de garantía no pueden actuar. En la segunda demo, que sí los tiene, 20 de los 25 puntos resueltos salen de esas reglas.
4. El sistema ata cada proceso del Portal a un solo procedimiento (el de su mismo número, y el enlace se registra una sola vez): no se puede cargar en el 9 sin escribir en la base por fuera de los servicios.

El inventario del piloto, hecho en solo lectura el 2026-12-06, explica la causa común. Tiene 10 procedimientos, todos cargados entre el 4 y el 10 de octubre de 2026:

| Procedimientos | Cargados | Estado |
|---|---|---|
| 8 «caso-…-medicion» | 4 y 5 de octubre | Restos de mediciones, sin ofertas |
| 9 (el que revisa el responsable) | 5 de octubre | Lista cargada a mano, sin datos del Portal, número cambiado |
| 10 | 10 de octubre | Con el Portal; matriz y evaluación del modelo Gemma 12B |

Ninguno está cargado con el sistema actual. El código es uno solo y lo comparten el piloto y las dos demos; lo que difiere son los datos de cada base, de épocas distintas. Evaluar datos viejos con código nuevo da mezclas, y cada mezcla pidió una corrección. Las 48 respuestas conocidas tienen el mismo problema: se identifican por el número de fila y el número de oferta del procedimiento 10.

El responsable, literal: «te estas rectificando a cada paso sin tener una vision general , tal vez hay que empezar todo el proceso desde cero como te dije, cargando todos los datos del portal y de los archivos del proyecto y hacer todo otra vez. lo estamos complicando demasiado con las versiones en 8000 1 2 demo etc. necesitamos arreglar el sistema general que esta en 8000 luego pasaremos a las demo pero esta cada vez mas complicado con los arreglos y parches. Hace una pausa y reevalua. Sintesis Tenemos un desarrollo hecho, datos de procediemientos cargados y resultados discutidos por eso te pido evaluar si no conviene aplicar los cambios, y cargar todo de nuevo y evaluar?»

## Alternativas

### 1. Seguir evaluando sobre lo cargado
Evaluar el procedimiento 10, o copiar los datos del Portal al 9 con un guion. Da un número enseguida. Es otro arreglo sobre datos de octubre; la copia, además, escribe en la base por fuera de los servicios, sin registro de quién cargó cada dato.

### 2. Cargar el piloto de cero ya, y otra vez después de la feature 028
Da un antes y un después en pantalla sobre el mismo caso limpio y prueba hoy la carga real. Cuesta cerca de un día de carga y una validación de matriz que la feature 028 deja vieja, porque cambia cómo se arma la matriz. El resultado repetiría lo que ya muestra la segunda demo.

### 3. Primero los cambios, después una sola carga limpia
La elegida.

## Decisión

1. **No se evalúa ni se corrige más sobre lo cargado en octubre.** Ni en el piloto ni en las demos, como base para medir. No se copian datos del Portal al procedimiento 9 ni se reevalúa el 10.
2. **Sigue en pie el ADR-0084**: el diagnóstico y las trece decisiones. Sus causas están en las reglas y en el código, no en qué procedimiento se usó. Cambia una cosa: la reevaluación del procedimiento 9 (P1) quedó hecha y su resultado está en el contexto de este ADR, pero no es la línea de base de ningún lote. Cada lote se mide con las respuestas conocidas del caso, con el umbral escrito antes (ADR-0024).
3. **Las respuestas conocidas se identifican por cláusula del pliego y por oferente**, no por número de fila ni de oferta, para que sirvan sobre cualquier carga y cualquier matriz. El Coordinador convierte los datos; la herramienta de medición las lee así desde la primera feature que mida con ellas.
4. **Orden.** Features 027 y 028. Después de la 028 se carga el piloto de cero: base nueva (la actual queda guardada como respaldo, no se borra), normas, usuarios y el caso completo como lo haría un usuario, con el Portal y los archivos, la matriz propuesta por el modelo vigente y validada, y la evaluación. Queda un procedimiento, una evaluación y un solo runbook para repetirlo. La feature 029 se mide sobre esa base.
5. **Las demos no se tocan** hasta que el piloto esté bien; después se rehacen con el mismo runbook.

La carga limpia va después de la 028 y no antes porque esa feature clasifica cada requisito de la matriz (obligatorio para todos, condicional, posterior a la adjudicación, de la Administración): una matriz validada antes habría que rehacerla.

## Consecuencias

- Pasa a ser más fácil: saber dónde mirar (un solo procedimiento en el piloto) y comparar un lote con otro con una vara que no depende de cómo se cargó cada base.
- Pasa a ser más difícil: no hay un antes y un después en pantalla sobre el mismo caso; el antes es la medición de cada lote.
- Hasta la carga limpia, el procedimiento 9 muestra la evaluación del 2026-12-05, que no usa el Portal. Sirve para leer las opiniones de la feature 027, no para juzgar cuánto resuelve el sistema.
- Con la base nueva, las 53 decisiones guardadas (el ejercicio de la Comisión de prueba y la corrección del responsable del 2026-12-05) y los procedimientos de octubre quedan solo en el respaldo.
- Falta escribir el runbook único: hoy hay ocho, uno por feature, y ninguno levanta el piloto entero desde cero. Se escribe con la carga limpia.
- La carga limpia vuelve a explorar el proceso en el Portal: depende de que el Portal responda ese día.
- Para revertir: se restaura el respaldo de la base anterior.
