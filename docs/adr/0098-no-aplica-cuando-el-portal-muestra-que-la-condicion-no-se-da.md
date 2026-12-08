# ADR-0098 · «No aplica» cuando el Portal muestra que la condición no se da, aunque la lectura haya citado un texto

Estado: aceptado · Fecha: 2026-12-08 · Decidió: responsable del proyecto («si aplicalo», a la propuesta del Coordinador con el ejemplo del punto 17.3.1)

Enmienda el ADR-0087 (la doble llave del «No aplica» fundado, REQ-205).

## Contexto

El responsable observó en el piloto que muchos puntos decían «No encontrado en la oferta» sin que faltara nada. El diagnóstico de solo lectura sobre la evaluación del piloto (2026-12-08, 96 puntos) contó 19 con ese rótulo:

| Causa real | Puntos |
|---|---|
| El sistema comprobó con el Portal que la condición no se da y no salió «No aplica» | 7 |
| No se pudo saber si la condición se da | 3 |
| El punto pide un acto que no está en los archivos de la oferta | 3 |
| La lectura no halló el documento o el dato | 6 |

Los 7 primeros salen de la doble llave del ADR-0087: un requisito condicional es «No aplica» solo si la condición no se da y, además, la lectura propia del requisito no citó nada ni concluyó nada. En esos 7 la lectura citó un texto sin llegar a ninguna conclusión, y la sola cita bloqueó el «No aplica», aunque el dato del Portal era claro (la oferta cotizó todos los renglones por la cantidad pedida).

## Alternativas

### A. Dejar la doble llave como está
Prudente; deja 7 puntos mal nombrados y a cargo de la Comisión.

### B. Con un dato del Portal, la cita sola no bloquea (elegida)
Se gana: esos puntos salen «No aplica» con su fundamento. Se pierde: si el Portal estuviera mal cargado y la oferta lo desmintiera sin que la lectura concluya nada, saldría un «No aplica» de más; la Comisión lo confirma o lo corrige igual.

### C. Lo mismo para toda condición, también las que lee el modelo
Más alcance y más riesgo: el «no se da» del modelo es menos firme que un dato del Portal.

## Decisión

Cuando el «no se da» de la condición está fundado en un dato del Portal, las citas de la lectura propia del requisito dejan de bloquear el «No aplica». Lo sigue bloqueando una conclusión propia de la lectura («cumple» o «no cumple»): el punto se evalúa normal y la Comisión ve la contradicción. Las condiciones cuyo «no se da» sale de lo que leyó el modelo conservan la doble llave entera. Lo que se dejó de lado queda guardado en el punto (P6).

## Consecuencias

- Tarea T-420 (REQ-205), con verificación plena; reglas `reglas-v24`.
- Los otros 12 puntos mal nombrados no los resuelve esta regla: la pantalla pasa a decir la causa y el motivo guardado de cada uno (decisión del responsable del mismo día: «Me parece bien poner los motivos realies cuando es forzado agruparlos»), con las frases aprobadas por él antes de programar.
- El efecto se ve al volver a evaluar el piloto, una vez por lote.
- Revertir: volver a `reglas-v23`.
