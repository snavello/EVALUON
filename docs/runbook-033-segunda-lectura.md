# Runbook · Segunda lectura externa protegida (feature 033)

Instructivo de despliegue y operación de la segunda lectura de los «Cumple» (ADR-0107, ADR-0108; REQ-241, REQ-242).
Completa a `docs/runbook-segunda-pasada.md` (el servicio con salida y la relectura) y a
`docs/runbook-032-consistencia.md` (el modo de desplegar en el piloto con `dc.sh`). Este documento nombra variables
y archivos, nunca valores: ninguna clave se escribe, se abre ni se muestra.

## Índice

1. Qué es y qué lo protege
2. Variables de entorno y en qué servicio van
3. Migraciones de la feature
4. Orden de despliegue
5. Comprobar sin enviar nada
6. Cómo se usa
7. Qué queda registrado en la auditoría
8. Cómo apagarla
9. Cómo volver atrás
10. Si algo falla

## 1. Qué es y qué lo protege

El servicio `segunda_pasada_worker` atiende **dos etapas** con un modelo externo, cada una con su pedido y su pantalla:

- **Relectura** (`relectura`, pedido `second_pass`): relee los puntos que quedaron sin determinar (feature 030).
- **Segunda lectura de los «Cumple»** (`verificador`, pedido `second_reading`): un modelo externo lee la cita de cada
  punto que el sistema dio por «Cumple» y dice si la sostiene. El resultado se guarda como una evaluación derivada
  aparte; nunca cambia por su cuenta una decisión de la Comisión.

Protecciones de la segunda lectura:

- **Clases de documento que nunca salen:** identidad, tributario, previsional, sanciones, los dudosos, los que no
  tienen clase y la hoja de compliance. Solo sale lo clasificado como «otro». La clase se comprueba dos veces: en la
  lista que ve el evaluador y en la puerta de salida, que lo repite desde la base y bloquea lo que la lista dejara pasar.
- **Solo sale lo autorizado:** un evaluador de la Comisión (nadie más) autoriza en pantalla una lista exacta de puntos
  y documentos. Si la lista cambió desde que la vio, hay que volver a mirarla. El pedido guarda el número de esa
  autorización y la puerta bloquea cualquier punto que no esté en ella.
- **Sin autorización no hay envío:** ni el servicio web ni el `worker` pueden enviar nada; no tienen clave ni red de salida.
- **Tope de gasto:** 5 USD por procedimiento y 10 USD por mes (valores por omisión). Si el estimado de la lista pasa
  un tope, no se puede autorizar. El libro de gasto bloquea un envío que lo haría pasar.
- Lo que sale es la oración citada de la oferta con la anterior y la siguiente, el nombre de cada archivo y los datos
  del Portal citados. La pantalla lo avisa antes de autorizar.

## 2. Variables de entorno y en qué servicio van

Se leen de `evaluon/settings.py` y están declaradas en `docker-compose.yml` (apagadas por omisión).

| Variable | Qué hace | Va en |
|---|---|---|
| `EXTERNAL_ENABLED` | Interruptor general. Apagado, nada sale. | `.env` del piloto (lo leen `app`, `worker`, `portal_worker` y el servicio con salida) |
| `EXTERNAL_STAGE_VERIFICADOR` | Etapa de la segunda lectura de los «Cumple»: `local` o `externo`. Tiene que ser `externo`. | `.env` del piloto |
| `EXTERNAL_STAGE_RELECTURA` | Etapa de la relectura: `local` o `externo`. | `.env` del piloto |
| `EXTERNAL_MODEL_VERIFICADOR` | Modelo de la segunda lectura. Por omisión el de `docker-compose.yml`; no se cambia sin decisión. | `.env` del piloto |
| `EXTERNAL_EFFORT_VERIFICADOR`, `EXTERNAL_THINKING_VERIFICADOR` | Esfuerzo y pensamiento del modelo. | `.env` del piloto (no se tocan) |
| `EXTERNAL_CASE_CAP_USD` | Tope por procedimiento. | `.env` del piloto (no se toca) |
| `EXTERNAL_MONTH_CAP_USD` | Tope por mes calendario. | `.env` del piloto (no se toca) |
| `EXTERNAL_STAGE_ESTIMATE_VERIFICADOR_USD`, `EXTERNAL_STAGE_STOP_FACTOR` | Estimado por etapa y factor de corte del libro de gasto. | `.env` del piloto (no se tocan) |
| `ANTHROPIC_API_KEY` | La clave del proveedor. | **Solo** el archivo que nombra `SEGUNDA_PASADA_ENV_FILE`, fuera del repositorio, y solo para `segunda_pasada_worker` |
| `SEGUNDA_PASADA_ENV_FILE` | Ruta del archivo de la clave. Sin ella el compose complementario se detiene. | Entorno de quien corre `docker compose` |

Reparto de servicios: **el servicio web (`app`) no lleva la clave**, ni el `worker` ni el `portal_worker`; solo el servicio
con salida (`segunda_pasada_worker`, con `docker-compose.segunda-pasada.yml`) tiene la clave y la red `egress`.
`app` necesita los interruptores solo para dibujar la pantalla y rechazar si la función está apagada.
`tests/second_pass/test_network_overlay.py` comprueba este reparto.

## 3. Migraciones de la feature

- `evaluon/second_pass/migrations/0002_etapa_de_la_autorizacion.py`: columna `stage` de la autorización (por omisión
  `relectura`, así que las filas anteriores quedan bien) y una restricción de valores válidos.
- `evaluon/tenders/migrations/0015_segunda_lectura.py`: agrega el tipo de pedido `second_reading` a la lista de tipos
  válidos de la cola.

Las dos son **aditivas**: no borran ni reescriben ninguna fila ni columna. La primera agrega una columna con valor por
omisión (no dispara el aviso de «solo inserción» de la tabla); la segunda amplía una lista de valores permitidos.
Dejarlas aplicadas con la función apagada no cambia nada de lo que el sistema hace hoy.

## 4. Orden de despliegue

Requisitos previos: Docker en marcha; notebook enchufada; respaldo de la base hecho; sin pedidos en curso; despliegue
aprobado por el responsable. Usar siempre `dc.sh` del piloto. No correr `docker compose config` (imprime variables) ni
abrir `.env`.

1. Integrar en `main` desde un worktree aparte (la raíz monta `./evaluon` y debe quedar en `main`).
2. **Frenar** `app`, `worker`, `portal_worker` y `segunda_pasada_worker` (este último es un contenedor del proyecto
   que se para con `docker stop`; ver `runbook-032-consistencia.md`).
3. Hacer el `pull` de `main` (después de frenar, no antes).
4. **Ver el plan:** `bash dc.sh run --rm --no-deps -T app python manage.py migrate --plan`. Tiene que listar exactamente
   `second_pass.0002_etapa_de_la_autorizacion` y `tenders.0015_segunda_lectura`. Si lista otra cosa, parar y consultar.
5. Aplicar: `bash dc.sh run --rm --no-deps -T app python manage.py migrate`.
6. En el `.env` del piloto (fuera del repositorio) dejar `EXTERNAL_ENABLED=true`, `EXTERNAL_STAGE_RELECTURA=externo`
   y `EXTERNAL_STAGE_VERIFICADOR=externo`. No tocar los topes.
7. El responsable confirma que el archivo de la clave tiene una clave **vigente**. Nadie la abre ni la muestra.
8. Levantar `app`, `worker` y `portal_worker` (recrearlos para que lean los interruptores) y el servicio con salida con
   los dos archivos compose y `SEGUNDA_PASADA_ENV_FILE` definida.
9. **Salud:** esperar `healthy` de `app` (unos 40 s), `showmigrations second_pass tenders` y `check` sin errores;
   el registro del servicio con salida dice «Esperando pedidos de la segunda pasada.» (si dice «sin atender pedidos»,
   explica por qué: falta un interruptor o la clave).

## 5. Comprobar sin enviar nada

1. Antes: anotar la cuenta de hechos `external_request` de la base.
2. Entrar como evaluador al piloto y abrir **Evaluación y dictamen**, mosaico **«Segunda lectura de los «Cumple»»**.
3. La pantalla tiene que mostrar la lista de puntos, el aviso de lo que sale, el destino, el costo estimado y lo ya
   gastado. Si falta clasificar algún documento citado, dice que está revisando; esperar.
4. «Ver qué saldría» solo arma la lista: no autoriza ni envía.
5. Después: la cuenta de `external_request` tiene que ser la misma (**0 pedidos nuevos**).
6. Abrir la pantalla como evaluador y comprobar que no queda ninguna pantalla en error.

## 6. Cómo se usa

1. El evaluador abre «Segunda lectura de los «Cumple»» y mira la lista por oferta: los puntos que salen, los archivos
   con su clase, los que no salen y el motivo de cada uno, y el costo estimado con el tope.
2. Si está de acuerdo, **autoriza el envío**. Esa acción es la que deja salir los puntos de la lista, y solo esos.
   Si la lista cambió, la pantalla pide volver a mirarla.
3. Estados: `sin pedido` (autorizada, todavía sin encolar), `en cola`, `en curso`, `terminada` (con las cuentas:
   respondidos, confirmados, no confirmados, sin respuesta y cambiados mientras tanto, y el costo) y `fallida` (con su motivo).
4. Al terminar se guarda una evaluación derivada por oferta con solo los puntos enviados; la evaluación vigente y las
   decisiones de la Comisión siguen visibles.
5. **Reintentar** (solo si falló) usa la **misma autorización**: lo que ya se respondió se lee del registro y **no se
   vuelve a pagar**. Un punto que quedó en vuelo o con error cuenta como usado y no se reenvía; un punto sin respuesta
   válida se pide de nuevo con una autorización nueva.
6. Mientras haya una autorización sin guardar no se puede autorizar otra para el mismo procedimiento.

Los agentes no autorizan, no presionan el botón ni usan credenciales: el envío real lo hace un evaluador en la
pantalla del piloto.

## 7. Qué queda registrado en la auditoría

| Paso | Hecho |
|---|---|
| Autorizar | `second_pass_auth` (resultado `ok`, etapa `verificador`): puntos, documentos, huella de la lista, estimado, tope y puntos no enviados con su motivo |
| Rechazos (lista cambiada, tope, sin puntos, función apagada...) | `second_pass_auth` con resultado `rejected` y el motivo |
| Cada pedido al proveedor | `external_request` del libro de gasto, con el número de autorización; el bloqueado queda sin texto |
| Guardar | `eval_build` por oferta (evaluación derivada, origen, `externo`) y `second_pass_prop` (etapa `verificador`) con las cuentas y el costo |
| Reintentar | `second_pass_auth` con `detalle.accion = reintento` |
| Una falla | `second_pass_prop` con la fase (`preparacion`, `envio`, `guardado`) y el motivo cerrado; nunca texto de documentos ni mensajes de error, solo el nombre de la clase del error |
| Intento de alguien sin rol de evaluador | `rejected` |

Gasto real por etapa: `python manage.py gasto_externo --por-etapa` (corrido por `dc.sh`).

## 8. Cómo apagarla

- Solo esta etapa: `EXTERNAL_STAGE_VERIFICADOR=local` en el `.env` del piloto y recrear `app` y `segunda_pasada_worker`.
  La pantalla rechaza autorizar y el servicio no envía nada.
- Todo lo externo: `EXTERNAL_ENABLED=false`, mismo recreado.
- Cortar la salida: parar `segunda_pasada_worker` y, si hace falta, revocar la clave en la consola del proveedor.
- Lo ya registrado queda como registro de auditoría. Un pedido en cola que nadie atiende no cambia ningún resultado.

## 9. Cómo volver atrás

1. Apagar el interruptor (sección 8) y parar el servicio con salida. Con eso el sistema vuelve a lo anterior, sin tocar la base.
2. El código nuevo con la función apagada convive con las migraciones, porque son **aditivas** (ver la sección 3): no
   hace falta deshacerlas para volver a operar.
3. Deshacer las migraciones solo si es imprescindible, y con confirmación del responsable. `second_pass.0002` se deshace
   sin problema; `tenders.0015` se deshace solo si no hay pedidos `second_reading` en la cola (la lista anterior de
   tipos los rechazaría). Restaurar la base desde el respaldo reemplaza datos: también requiere confirmación.
4. La raíz queda siempre en `main`; no cambiar de rama en ella.

## 10. Si algo falla

El pedido queda `fallida` con uno de estos motivos (`reading_run.FAILURES`). Todos se reintentan desde la pantalla
cuando se resuelve la causa, salvo `ya_guardada` y `autorizacion_vencida`, que no se reintentan.

| Motivo | Qué significa |
|---|---|
| `funcion_apagada` | El interruptor general o la etapa están apagados, o el servicio no tiene la clave. Revisar las variables y el archivo de la clave (sin abrirlo). |
| `autorizacion_invalida` | La autorización no existe, es de otro procedimiento o de otra etapa. |
| `autorizacion_vencida` | Hay una autorización más nueva para el procedimiento; esta ya no se usa y no se reintenta: se autoriza de nuevo desde la pantalla. |
| `ya_guardada` | La autorización ya tiene su guardado: no hay nada más que enviar ni guardar. |
| `otro_en_curso` | Hay otro pedido corriendo para la misma autorización; esperar a que termine. |
| `lista_vacia` | Ningún punto autorizado puede salir ahora (cambiaron, se decidieron o ya no cumplen las reglas). Volver a mirar la lista. |
| `configuracion` | Falta o está mal una variable o un dato de configuración del servicio. Ver el registro del servicio. |
| `fallo_el_envio` | Falló la comunicación con el proveedor en el envío. Reintentar: lo ya respondido no se paga de nuevo. |
| `fallo_el_guardado` | Se envió pero no se pudo guardar; se deshizo todo el guardado. Reintentar: no vuelve a pagar. |
| `interrumpido` | El servicio se detuvo con el pedido en curso. Reintentar. |
| `error_inesperado` | Error antes del envío que no es ninguno de los anteriores; el hecho de auditoría trae el nombre de la clase del error. Informar al desarrollador. |

Al autorizar, la pantalla puede rechazar por `lista_cambiada` (la lista ya no es la que vio), `sin_puntos`, `autorizacion_vigente`
(hay otra sin guardar), `sin_precio`, `configuracion` o `tope_superado` (el estimado pasa el tope del procedimiento o del mes).

Ver el servicio: `docker logs --tail 50 evaluon-segunda_pasada_worker-1`. El registro nunca incluye la clave.
