# ADR-0108 · La segunda lectura de los «Cumple» es una etapa con autorización: la puerta la exige, corre solo directa y solo desde la pantalla

Estado: aceptado · Fecha: 2026-12-10 · Decidió: Coordinador, dentro del plan 033 (decisiones técnicas; el qué lo decidió el responsable en el ADR-0107 y en la spec 033)

## Contexto

La spec 033 pide que la segunda lectura externa de los «Cumple» tenga las protecciones de la relectura. El plan encontró que la autorización del evaluador solo se mira para la relectura, que la evaluación derivada actual copia todos los resultados de la oferta (y con eso deja sin verse las decisiones de la Comisión), y que el cobro «una vez por punto» solo existe en modo directo.

## Decisión

1. La regla de autorización de la puerta vale para la relectura y para esta etapa; la autorización guarda a qué etapa corresponde. Se reutiliza la tabla y el hecho de auditoría de la relectura, con una columna que dice la etapa.
2. Esta etapa corre solo en modo directo (un pedido por punto), no en lotes: es lo que permite reintentar sin pagar dos veces.
3. Dentro de una evaluación completa la etapa no envía: corre la misma exclusión previa, deja el motivo y los «Cumple» quedan para pedirlos desde la pantalla. No hay autorización posible para resultados que todavía no existen.
4. La evaluación derivada de esta etapa contiene solo los puntos enviados. Los puntos que la Comisión ya decidió no se envían. Antes de guardar se vuelve a comprobar que no haya aparecido una decisión.
5. Un punto que no responde queda sin cambios; el guardado es todo o nada a nivel de transacción, y se puede pedir de nuevo con una autorización nueva que no incluye lo ya respondido.
6. Se comprueba la clase de los documentos citados, que son los que salen. La clasificación que falte se pide junto con la de la relectura.
7. Se retira el arnés `medir_evaluacion --verificador-sobre`: era un camino de envío sin autorización.

## Alternativas

Trasladar la decisión de la Comisión al resultado nuevo, o leer las decisiones por oferta y requisito: resuelven más casos, a cambio de un cambio de fondo en cómo se guardan las decisiones. Enviar en lotes: mitad de precio, sin cobro por punto ni reintento seguro. Autorización previa para la evaluación completa: más capacidad, pero se autoriza algo que nadie vio. Repetir con la misma autorización los puntos que fallan: obliga a relajar la regla de «una vez por punto» de la puerta, que también protege a la relectura.

## Consecuencias

- Dos migraciones chicas (la etapa en la autorización y un tipo de pedido de cola), a cargo de un solo agente.
- Difícil de revertir: agrega una columna a una tabla de solo inserción y cambia el contrato de la puerta.
- El envío real lo autoriza un evaluador en la pantalla; ningún agente lo hace.
