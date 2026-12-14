# Tareas 031 · Vista simple del evaluador

Plan: carril liviano (ADR-0081); el plan corto es la propia spec, `specs/031-vista-simple/spec.md`.

Despliegue: aprobado 2026-12-09

> El tablero (`docs/tablero.md`) se genera de este archivo. El responsable pidió el cambio y autorizó por escrito hacerlo y desplegarlo sin consulta («tenés mi autorización para cambiar lo que sea, luego me avisás», 2026-12-09).

Estados: pendiente · en curso · en verificación · terminada · bloqueada

**Ritmo.** Verificación liviana en todas las tareas (solo presentación y conteo); una suite completa al cierre del lote (2026-12-09, sobre el lote combinado: 12275 pasan y 1 falla, que era del control del cuadro en un caso sin ofertas y corrigió T-449; después, las áreas tocadas otra vez sobre main). Cada pantalla se abrió en el piloto con sus datos reales antes de darla por terminada, y `controlar_numeros` controló cada número contra su detalle (101 números, 0 diferencias, el 2026-12-09). Segundo lote del mismo día (T-450 a T-459, de la revisión como usuario al armar el documento del procedimiento con el caso real): suite completa sobre main en 532bf26a, 12372 pasan y 0 fallan; después solo entró T-459, con su área en verde (2741 pasan); control en el piloto, 180 números y 0 diferencias; dictamen de auditoría en `docs/auditorias/031-dictamen.md`, sin hallazgos que impidan funcionar o expongan datos.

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
| T-450 | Hacer que el detalle de la portada salga de la cuenta única, igual que el resumen | REQ-225, REQ-231 | T-442 | terminada |
| T-451 | Mostrar los cinco estados en las tarjetas de «Ofertas» | REQ-230, REQ-231 | T-444 | terminada |
| T-452 | Evitar que el rótulo «Espera un documento» se parta en las tarjetas | REQ-230 | T-451 | terminada |
| T-453 | Hacer que el detalle de «Evaluación y dictamen» diga lo mismo que el resumen y controlarlo | REQ-225, REQ-226, REQ-231 | T-450 | terminada |
| T-454 | Decir en llano la regla de la confirmación en conjunto, sin su nombre interno | REQ-232 | T-446 | terminada |
| T-455 | Corregir doce puntos de pantalla que salieron de la revisión como usuario con el caso real | REQ-226, REQ-227, REQ-228, REQ-229, REQ-230, REQ-231 | T-453 | terminada |
| T-456 | Hacer que el control de grupos del Cuadro lea el rótulo nuevo del grupo | REQ-231 | T-455 | terminada |
| T-457 | Aclarar tres textos de pantalla: tarjeta sin propuesta, páginas leídas con dudas y partes para volver a mirar | REQ-228 | T-455 | terminada |
| T-458 | Dejar un solo nombre («Confirmar en conjunto») y ajustar cinco textos y cuentas de exposición | REQ-226, REQ-228, REQ-229, REQ-231, REQ-232 | T-455 | terminada |
| T-459 | Explicar las marcas de las celdas del Cuadro y estrechar el formato de montos sueltos | REQ-228 | T-458 | terminada |
| T-460 | Decir que el pliego general y su disposición ya están en la normativa, en lugar de «faltan 2» | REQ-227 | T-459 | terminada |
| T-477 | Corregir seis textos de pantalla vistos tras el despliegue de la 032 (decisión de «probablemente cumple», condición entre comillas, evidencia del Portal, montos y nombres de archivo) | REQ-228 | T-470 | terminada |
| T-511 | La zona «Decisión de la Comisión» va sobre el verde de la marca en la ficha, el detalle del punto y el panel del Cuadro (pedido del responsable del 2026-12-14) | REQ-228 | T-452 | terminada |
| T-512 | «Accesos directos» en mosaico: icono y una línea de ayuda, dos filas, el más usado primero en oscuro y al doble de ancho (pedido del responsable del 2026-12-14) | REQ-227, REQ-229, REQ-230 | T-511 | terminada |
