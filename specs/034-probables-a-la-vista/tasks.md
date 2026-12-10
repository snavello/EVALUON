# Tareas 034 · «Probablemente cumple» y «Probablemente no cumple», a la vista

Plan: `specs/034-probables-a-la-vista/plan.md`

Despliegue: aprobado 2026-12-10

> El tablero (`docs/tablero.md`) se genera de este archivo.

Estados: pendiente · en curso · en verificación · terminada · bloqueada

**Ritmo.** Carril completo. Aprobación de spec, plan, frases de pantalla y despliegue por delegación del responsable del 2026-12-10 («Trabaja con autonomía y termina de una vez sin consultarme…»). Verificación plena en la función de clasificación, la cuenta, la decisión sobre un probable y los controles; liviana en estilos. Cada desarrollador corre los tests de su área, de a una corrida; la suite completa, una vez al cierre. Umbral de la medición, escrito antes de medir (spec): sobre la evaluación guardada del piloto, Cumple 22, Probablemente cumple 10 —(3,1), (3,2), (3,3), (5,1), (6,1), (7,3), (13,1), (17,3), (23,2), (23,3)—, No cumple 0, Probablemente no cumple 0, No aplica 23, Para revisar 15, Espera un documento 26; control de números con 0 diferencias. Sin caso inventado: los tests usan datos mínimos inventados; el ensayo y la medición van sobre el caso real, cuyo texto no va a tests, commits ni informes. Ninguna regla se apoya en palabras del texto libre del modelo. El detalle de cada pieza (archivos que toca, qué no toca, cómo se comprueba) está en la tabla «Orden, dependencias y paralelismo» del plan, y los nombres, marcas y frases de pantalla aprobados, en su anexo.

| Tarea | Qué | Requisitos | Depende de | Estado |
|---|---|---|---|---|
| T-490 | Escribir la función única que clasifica un punto como probable a partir de lo ya guardado, y sumar su conteo al comando de medición | REQ-246, REQ-247, REQ-248, REQ-252 | — | terminada |
| T-491 | Ensayar la función, solo lectura, sobre la evaluación guardada del caso real y comparar con los diez puntos de la spec | REQ-252 | T-490 | terminada |
| T-492 | Llevar la cuenta única de cinco a siete resultados y hacer que todas las pantallas lean la clasificación de la misma función | REQ-249, REQ-250, REQ-252 | T-490, T-491 | terminada |
| T-493 | Mostrar los siete resultados en el resumen, la tabla por oferta, «Ofertas», las listas, «Qué falta para dictaminar», la portada y el menú | REQ-249 | T-492 | terminada |
| T-494 | Mostrar los dos resultados probables en el Cuadro de cumplimiento, con sus filtros, marcas y resumen por oferta | REQ-249 | T-492 | terminada |
| T-495 | Mostrar los dos resultados probables en las pantallas de detalle, los mosaicos y las donas | REQ-249 | T-492 | terminada |
| T-496 | Decir en la ficha de un probable qué evidencia hay y cuál es la duda, y registrar la decisión de la Comisión cuando lo confirma | REQ-250, REQ-251, REQ-248 | T-492 | terminada |
| T-497 | Dar color y marca propios a los dos resultados probables en todas las pantallas | REQ-249 | T-492 | terminada |
| T-498 | Hacer que los controles de números comparen los siete resultados entre pantallas | REQ-249 | T-493, T-494, T-495 | terminada |
| T-499 | Desplegar sin volver a evaluar, medir una vez contra el umbral y mirar las pantallas en el piloto | REQ-249, REQ-252 | T-496, T-497, T-498 | terminada |

Correspondencia con las piezas del plan: T-490 A · T-491 M · T-492 B · T-493 C1 · T-494 C2 · T-495 C3 · T-496 E · T-497 F · T-498 D · T-499 N. La pieza P (prototipo y frases) quedó resuelta con la aprobación por delegación del anexo del plan.

## Cierre (Coordinador)

Suite completa, control de números, auditoría, tablero, y actualizar el tutorial del caso real (capturas y cifras) con los siete resultados. El tutorial es local y no va al repositorio.
