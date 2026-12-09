# ADR-0105 · El artículo citado y los requisitos del Portal se guardan en el dato que ya existe

Estado: aceptado · Fecha: 2026-12-09 · Decidió: Coordinador, dentro del plan 032 (decisión técnica; el qué lo decidió el responsable en el ADR-0104)

## Contexto

La feature 032 necesita guardar dos datos nuevos: lo que la página del procedimiento del Portal dice de cada requisito de participación (si pide documentación electrónica o Mesa de Entrada) y los artículos de normas que el texto de cada requisito cita.

## Decisión

1. Los requisitos del Portal se guardan en una columna nueva del dato del procedimiento que ya se importa del Portal; los artículos citados, en una columna nueva del requisito de la matriz. Sin tablas nuevas.
2. El artículo citado se reconoce con un analizador determinista sobre el texto del pliego (artículo, inciso y norma con tipo, número y año) y se resuelve contra la base de normativa vigente a la fecha del procedimiento. Sin modelo.
3. Una matriz ya validada no se modifica: para llevarle los artículos citados se abre una versión nueva, que la Comisión confirma y valida, y se evalúa de nuevo. Nada de lo evaluado antes se borra.

## Alternativas

- Tablas propias: más estructura y mejor consulta por artículo, a cambio de más migraciones para un dato chico.
- Reconocer la cita al evaluar, sin guardarla: no deja mostrarla en la matriz para confirmarla ni queda registro.
- Usar la asociación de respaldo normativo que ya existe: exige datos de la búsqueda (paso y puntaje) que una cita literal no tiene.

## Consecuencias

- Dos migraciones chicas, a cargo de un solo agente (pieza B del plan 032).
- La versión de reglas pasa de `reglas-v24` a `reglas-v25`.
- Las dos columnas no se quitan sin otra migración.
