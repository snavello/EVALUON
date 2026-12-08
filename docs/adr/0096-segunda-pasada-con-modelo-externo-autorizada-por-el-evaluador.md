# ADR-0096 · Prueba de una segunda pasada con un modelo externo, autorizada por el evaluador

Estado: aceptado · Fecha: 2026-12-07 · Decidió: responsable del proyecto («1 a   2a (pidiendo autorizacion a evaluador para salir)   3 a»)

## Contexto

Con la feature 028 el caso real quedó con 10 de 44 puntos sin determinar (22,7 %), todos con respuesta conocida «cumple»: cinco donde el contraste local no corrobora o duda (anexos por confirmar, una cita incompleta, dos de firma), dos por una condición que no se pudo saber, dos sin dato en la lectura y uno de garantía individualizada. Son puntos donde el modelo local lee corto, no defectos de las reglas.

El responsable preguntó si conviene usar un modelo externo solo para esos pendientes, cuánto cuesta y si habría que enviar datos tributarios o reservados. El Coordinador estimó, sin medir, que un modelo más fuerte resolvería 3 a 5 de los que dependen de la lectura, a un costo de 1 a 4 dólares por procedimiento de este tamaño.

P4 de la constitución (ADR-0065) ya lo admite: lo publicado por el Estado sin autenticación, incluidas las ofertas con sus documentos, puede usar una API externa cuando una medición con umbral previo muestra que mejora la calidad, prefiriendo la IA local a calidad igual. La hoja de compliance y toda consulta de cumplimiento tributario, previsional o de sanciones no salen del equipo.

## Alternativas

### A. Probar con el texto tal cual de los documentos publicados (elegida, con la condición del responsable)
Se gana: la mejor lectura posible y una prueba barata. Se pierde: el texto de esos documentos sale del equipo.

### B. Lo mismo con seudonimización
Más resguardo; pide un desarrollo previo y puede bajar la calidad de la lectura.

### C. No probar
Los pendientes los resuelve la Comisión a mano.

## Decisión

La alternativa A, con la condición que puso el responsable: **el sistema le pide autorización al evaluador antes de que algo salga del equipo.**

1. La segunda pasada externa se aplica solo a los puntos que la evaluación local dejó sin determinar por una causa de lectura. Nunca reemplaza a la evaluación local (P5).
2. Solo salen documentos de la oferta publicados en el Portal. Se excluye, antes de pedir la autorización, todo documento de cumplimiento tributario, previsional o de sanciones y la hoja de compliance (P4).
3. Nada sale sin la autorización expresa de un evaluador de la Comisión, dada en pantalla para ese procedimiento, viendo qué puntos y qué documentos se enviarían y a qué servicio. Queda registrado quién autorizó, cuándo y qué se envió (P6).
4. El resultado de la pasada externa es una propuesta con su fundamento y su cita, marcada con su origen; la decisión sigue siendo de la Comisión (P3).
5. Umbral escrito antes de medir, sobre los 10 puntos pendientes del caso real: resolver al menos 4 sin ninguna propuesta contraria a la respuesta conocida. Si no llega, la función queda apagada.
6. Va por el carril completo (toca seguridad y datos; ADR-0081 no admite el liviano). Es una feature nueva, con su spec.

## Consecuencias

- Hace falta una clave de API vigente; la anterior venció en noviembre de 2026. La carga el responsable en el equipo; no va al repositorio.
- Más difícil: explicar en pantalla, en lenguaje llano, qué sale y qué no.
- Revertir: apagar la función por configuración; el camino local no cambia (P4, consecuencia de diseño).
