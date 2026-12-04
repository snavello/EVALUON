# Comprobación en pantalla de la feature 024 (criterios 2, 5 y 9)

Fecha: 2026-12-03 · Hizo: Coordinador · Responde al hallazgo 1 del dictamen `docs/auditorias/024-dictamen.md`

## Cómo se hizo

- Página de «Evaluación y dictamen» de la segunda demo (caso 00 evaluado: 3 ofertas, 53 preguntas y pedidos de subsanación), pedida como evaluador y renderizada con el código de la rama, sin tocar la copia raíz ni el piloto. Solo lectura.
- Las hojas de estilo, de la misma rama. Navegador a 1280 × 900 y a 860 × 900, en el tema gris y blanco y en el negro.
- Las demos no tienen observaciones (descartes propuestos): ese bloque se miró con una página de datos inventados que armó el desarrollador de T-373 (una oferta con dos motivos, uno con texto de la oferta y otro con un dato del Portal).
- Las capturas tienen textos del caso y quedan fuera del repositorio (P4), en la carpeta local de entregables del 2026-12-03. Acá van las medidas.

## Medidas

| Qué | 1280 de ancho | 860 de ancho |
|---|---|---|
| Ancho de la página contra el de la pantalla (preguntas) | 1265 de 1265, sin desplazamiento | 845 de 845, sin desplazamiento |
| Ancho de cada ficha | 1088, igual al del bloque | una columna |
| Fichas con sus tres rótulos | 53 de 53 | — |
| Elementos que se salen de su ficha | 0 | — |
| Tabla de la propuesta contra su contenedor | 1088 de 1088 | 705 de 705 |
| Tabla de observaciones contra su contenedor (datos inventados) | 1088 de 1088 | 705 de 705 |

- Frases del párrafo viejo («Conclusión del sistema:», «Texto de la oferta:») en el bloque de preguntas: ninguna.
- Códigos de motivo a la vista (`sin_dato` y similares): ninguno; el motivo figura por su nombre en la caja del sistema.
- Datos del Portal de una misma página con dos etiquetas («cuadro comparativo» y «acta de apertura»): dos grupos, cada dato bajo su fuente.
- Propuesta: 24 pares revisados, los 24 con «La oferta dice» y «El sistema propone», y la caja del sistema con el nombre del resultado propuesto; en los pares corregidos por la Comisión conserva el resultado que propuso el sistema.
- Caja del pliego sobre el fondo gris de la propuesta y de las observaciones: `rgb(236, 236, 236)` sobre `rgb(244, 244, 244)` en el tema claro; `rgb(31, 33, 38)` en el negro.

## Comparación con el prototipo (criterio 2)

Las cinco fichas del prototipo aprobado (pregunta con citas, sin texto de la oferta, con más de tres datos del Portal, respondida y subsanación por decidir) se ven igual en la rama, con dos diferencias a favor: la explicación del sistema va completa (el prototipo la traía recortada en una ficha) y la fuente de cada dato del Portal usa el texto del parcial existente.

## Lo que no se miró

- El tema negro en la propuesta con datos reales después del último ajuste (se miró en las preguntas y en las observaciones).
- El bloque de observaciones con datos reales: no hay ninguno en las demos.
- El piloto: la comprobación fue sobre la demo y se repite al desplegar.
