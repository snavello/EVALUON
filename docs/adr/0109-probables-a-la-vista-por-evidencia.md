# ADR-0109 · «Probablemente cumple» y «Probablemente no cumple» son resultados a la vista, y se llega a ellos por evidencia

Estado: aceptado · Fecha: 2026-12-10 · Decidió: responsable del proyecto (frases literales abajo)

## Contexto

La versión de la feature 032 dejó el caso del piloto en 22 «Cumple», 23 «No aplica», 25 «Para revisar» y 26 «Espera un documento» (antes 28, 21, 20 y 27). El procedimiento del piloto fue aprobado en la realidad. Al verlo, el responsable dijo:

«Debemos mostrar los probablemente cumple y los probablemente no cumple. A verificar solo no lo contemple. Una cosa es que haya que verificar igual pero al menos damos más certezas. Pensá que este fue un procedimiento aprobado y estamos observando detalles que en la realidad no se aplican. Si tenemos evidencia para cumple, no tenemos para no cumple, y hay alguna duda, VA A PROBABLEMENTE CUMPLE a verificar.»

Hasta hoy «Probablemente cumple» era un motivo dentro de «Para revisar», y salía en un solo caso: la primera lectura concluyó «cumple» con cita y el control local no la corroboró (ADR-0103, punto 3).

Un guion de solo lectura sobre los 25 puntos «Para revisar» del caso midió el criterio con datos cerrados (ADR-0095): 10 pasarían a «Probablemente cumple», ninguno a «Probablemente no cumple», 12 no tienen evidencia guardada en ningún sentido y 3 tienen evidencia en los dos sentidos. Una definición estricta y una amplia de «evidencia» dieron los mismos 10 puntos.

## Decisión

1. «Probablemente cumple» y «Probablemente no cumple» dejan de ser un motivo de «Para revisar» y pasan a ser resultados que se muestran y se cuentan aparte en todas las pantallas.
2. Definición, aprobada por el responsable («Sí, esa»):
   - Hay evidencia para cumple si alguna lectura concluyó «cumple» y encontró una cita en la oferta, o hay un dato del Portal que lo apoya.
   - Hay evidencia para no cumple si alguna lectura o condición dio «no cumple».
   - Con evidencia para cumple y sin evidencia para no cumple, y sin que el sistema pueda dar el «Cumple»: «Probablemente cumple». Al revés: «Probablemente no cumple».
   - Con evidencia en los dos sentidos, o sin ninguna: sigue «Para revisar». Los tres puntos del caso con las dos cosas a la vez (una lectura dice «cumple» y otra dice que la condición del requisito no se da) quedan en revisión.
3. Un «probable» hay que verificarlo igual: no cuenta como «Cumple» ni como «No cumple», no entra en la confirmación en conjunto y lo decide la Comisión.
4. Los puntos que esperan el informe técnico o la hoja de compliance no cambian.
5. La evidencia sale de campos cerrados de lo ya guardado, nunca de palabras del texto libre del modelo.

## Alternativas

Dejar los «probables» como motivo de «Para revisar» (la Comisión no ve a simple vista hacia dónde se inclina el sistema). Contar a favor también los tres puntos con evidencia en los dos sentidos (13 en vez de 10, a cambio de esconder una contradicción real). Exigir que el «cumple» sobreviva al control de citas (9 en vez de 10).

## Consecuencias

- Feature 034. Es clasificación sobre lo ya guardado: se aplica a la evaluación existente sin volver a evaluar.
- La cuenta única pasa de cinco a siete resultados; cambian tablas, tarjetas, Cuadro, filtros y control de números.
- Quedan fuera de este criterio los 12 puntos del caso sin evidencia guardada: son otro problema (requisitos que la oferta no puede probar, o reglas con fallas conocidas) y se tratan aparte.
- La segunda lectura, local o externa, deja de «anular» un resultado: a lo sumo lo deja en «Probablemente cumple», que ahora es un resultado visible y favorable.
