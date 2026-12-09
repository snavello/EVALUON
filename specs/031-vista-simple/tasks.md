# Tareas 031 · Vista simple del evaluador

Plan: carril liviano (ADR-0081); el plan corto es la propia spec, `specs/031-vista-simple/spec.md`.

Despliegue: aprobado 2026-12-09

> El tablero (`docs/tablero.md`) se genera de este archivo. El responsable pidió el cambio y autorizó por escrito hacerlo y desplegarlo sin consulta («tenés mi autorización para cambiar lo que sea, luego me avisás», 2026-12-09).

Estados: pendiente · en curso · en verificación · terminada · bloqueada

**Ritmo.** Verificación liviana en todas las tareas (solo presentación y conteo); una suite completa al cierre del lote (2026-12-09, sobre el lote combinado: 12275 pasan y 1 falla, que era del control del cuadro en un caso sin ofertas y corrigió T-449; después, las áreas tocadas otra vez sobre main). Cada pantalla se abrió en el piloto con sus datos reales antes de darla por terminada, y `controlar_numeros` controló cada número contra su detalle (101 números, 0 diferencias, el 2026-12-09).

| Tarea | Qué hace | Requisitos | Depende de | Estado |
|---|---|---|---|---|
| T-442 | Definir la cuenta única de cinco estados, el resumen del evaluador en la portada y en «Evaluación y dictamen», la lista de puntos filtrable y el comando que controla cada número contra su detalle | REQ-225, REQ-226, REQ-227, REQ-228, REQ-231, REQ-232 | — | terminada |
| T-443 | Reemplazar los mosaicos de «Pliego y matriz» por la vista simple: documentos, requisitos por tipo que suman el total y accesos directos | REQ-229, REQ-231, REQ-232 | T-442 | terminada |
| T-444 | Reemplazar los mosaicos de «Ofertas» por una tarjeta por oferta, la comparación de precios y accesos directos | REQ-230, REQ-231, REQ-232 | T-442 | terminada |
| T-445 | Explicar en pantalla el número de la pestaña del menú y hacer que los botones de «Qué falta» se vean como botones | REQ-227, REQ-231 | T-442 | terminada |
| T-446 | Pasar el Cuadro de cumplimiento a la cuenta única: filtros por los cinco estados y por causa, celdas con el nombre del estado, sin «por decidir» | REQ-225, REQ-226, REQ-231, REQ-232 | T-442 | terminada |
| T-447 | Hacer que los accesos directos de las vistas simples se vean como botones | REQ-229, REQ-230 | T-443, T-444 | terminada |
| T-448 | Escribir el mismo monto igual en el Cuadro, en «Ofertas» y en las observaciones | REQ-231 | T-446 | terminada |
| T-449 | Evitar que el control de grupos del cuadro marque una diferencia cuando no hay ofertas | REQ-231 | T-446 | terminada |
