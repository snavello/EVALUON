# Spec 023 · Las preguntas a la Comisión, enteras a la vista

Estado: aprobada · Fecha: 2026-11-28 · Aprobó: responsable del proyecto (2026-11-28, «Sí, aprobada») · Carril: liviano (ADR-0081, elegido por el responsable el 2026-11-28)

> La spec dice qué se necesita y por qué. Cada duda se marca `[A ACLARAR: pregunta concreta]`.

## Problema

En «Evaluación y dictamen», el bloque «Preguntas a la Comisión y pedidos de subsanación» muestra una tabla de cuatro columnas: Asunto, Oferta · requisito, Estado y Respuesta registrada / acción. Con el caso 00 evaluado (2026-11-28, 41 preguntas abiertas) la columna Asunto ocupa sola más que todo el ancho disponible, y las otras tres quedan fuera de la pantalla. Quien evalúa no ve a qué oferta y requisito se refiere cada pregunta, ni su estado, ni el botón para responder, salvo que descubra que la tabla se desplaza hacia el costado.

Medido en pantallas de 1280, 1440 y 1920 de ancho: el espacio de la tabla es de 1.088 puntos, la tabla mide 1.863 y la columna Asunto 1.373. Pasa en los tres anchos.

## Qué se necesita

- **REQ-180 · Las cuatro columnas se ven sin desplazar.** En una pantalla de 1280 de ancho o más, la tabla de preguntas y pedidos de subsanación muestra sus cuatro columnas completas dentro del bloque, sin desplazamiento hacia el costado. El texto largo del asunto baja de renglón en lugar de ensanchar la columna. No se pierde ni se recorta ningún texto.

## Fuera de alcance

- Qué preguntas se generan, su texto, su estado y las acciones disponibles.
- Las demás tablas de la aplicación.
- Los textos que el Portal publica con caracteres dañados: se conservan tal cual, con su aviso (ADR-0032).
- Pantallas de menos de 1280 de ancho: ahí la tabla puede seguir desplazándose.

## Criterios de aceptación

1. A 1280 de ancho, con un asunto de más de 300 caracteres, la tabla no es más ancha que el espacio que la contiene.
2. A 1280 de ancho, el botón «Responder» de la primera pregunta abierta queda dentro de la pantalla.
3. El texto completo del asunto y del motivo sigue presente en la página.
4. Un test falla antes del cambio y pasa después.
5. Comprobación real del Coordinador: captura del bloque a 1280 de ancho en la segunda demo (caso 00), antes y después.

## Plan corto

Una tarea (T-371): ajustar la presentación de la tabla de ese bloque para que el asunto baje de renglón y las cuatro columnas entren. Solo la plantilla y la hoja de estilos del bloque; sin cambios en datos, lógica ni esquema. Verificación liviana.
