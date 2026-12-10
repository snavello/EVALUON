# ADR-0107 · La segunda lectura externa de los «Cumple» no se corre hasta que tenga las protecciones de la relectura

Estado: aceptado · Fecha: 2026-12-10 · Decidió: responsable del proyecto («1», a la opción «No correrla ahora y hacerla bien»)

## Contexto

El ADR-0104, punto 10, registró el visto bueno del responsable para activar en el piloto la segunda lectura externa de los «Cumple» después de medir la feature 032, «con las reglas vigentes: nada sale sin la autorización del evaluador en pantalla, los documentos de identidad, impositivos, previsionales y de sanciones nunca salen». El Coordinador se lo había presentado así.

La preparación del paso, hecha sin enviar nada (guiones de solo lectura sobre el piloto), mostró que esas reglas no rigen para esta etapa:

- La autorización del evaluador en pantalla existe solo para la relectura de puntos sin determinar. La etapa del verificador sale sin ella.
- La puerta de la salida, en esta etapa, retiene solo la hoja de compliance. No mira la clase del documento (identidad, tributario, previsional, sanciones).
- No hay seudonimización: en 6 de los 8 mensajes del caso iría el nombre del oferente en el título del documento citado, y en los párrafos citados hay datos con forma de CUIT, DNI, teléfono y correo.
- Lo que escribe no se deshace desde la aplicación, y no hay un camino previsto para correrlo en el piloto sin volver a evaluar.
- En los 8 puntos del caso ningún documento citado es de una clase reservada, pero por los datos del caso y no por una garantía del sistema.

## Decisión

1. No se corre la segunda lectura externa de los «Cumple» en el piloto con el código actual. Queda sin efecto, hasta nuevo aviso, la activación del ADR-0104, punto 10.
2. Se desarrolla antes (feature 033, carril completo: toca seguridad) que esa etapa use las mismas dos protecciones que la relectura: exclusión por clase de documento y autorización del evaluador en pantalla, y que se pueda pedir desde la pantalla sobre una evaluación ya guardada.
3. Recién con eso desplegado se corre, desde la pantalla y por un evaluador.

## Alternativas

Correrla ya para los 8 puntos con la aprobación escrita como única autorización (rápido y barato, unos 0,07 USD estimados, pero sin garantía del sistema y sin poder deshacerlo); dejarla apagada sin más (los «Cumple» quedan solo con el control local).

## Consecuencias

- La versión cerrada del piloto (feature 032) queda con el control local como única segunda lectura. El umbral «ningún Cumple sin segunda lectura cuando correspondía» sigue sin medirse.
- La pantalla «Segunda lectura» (relectura externa) quedó apagada en la aplicación después del despliegue de la 032; se restaura con el despliegue de la 033 o antes si el responsable lo pide.
- Error de proceso del Coordinador, para no repetir: describió las protecciones de una etapa externa sin haberlas comprobado en el código de esa etapa.
