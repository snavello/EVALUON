# Runbook · Segunda pasada con un modelo externo (feature 030)

Para la segunda lectura externa de los «Cumple» (feature 033), ver `docs/runbook-033-segunda-lectura.md`.

Qué es: un servicio aparte, `segunda_pasada_worker`, que atiende en segundo plano los pedidos de la segunda
lectura externa (ADR-0099). Es el único con la clave del proveedor y, junto con `portal_worker`, el único con
salida a internet. `app` y `worker` no reciben la clave ni la red de salida. Apagada la función, nada de esto
existe ni cambia la evaluación local.

## Habilitar

1. Crear el archivo de la clave **fuera del repositorio** (por ejemplo en la carpeta local de configuración del
   equipo), con una sola línea: `ANTHROPIC_API_KEY=<clave>`. La carga el responsable; no se pasa por argumento,
   no se escribe en `.env` ni se muestra. El archivo no lleva otras variables.
2. Levantar el servicio con el complemento, **antes** de encender nada. La variable con la ruta del archivo no
   tiene valor por omisión: sin ella, `docker compose` se detiene con un mensaje claro.

```
export SEGUNDA_PASADA_ENV_FILE=<ruta del archivo de la clave, fuera del repositorio>
docker compose -f docker-compose.yml -f docker-compose.segunda-pasada.yml up -d segunda_pasada_worker
```

3. Recién con el servicio en marcha, en el `.env` del piloto (el mismo que lee `app`), encender los interruptores:
   `EXTERNAL_ENABLED=true` y `EXTERNAL_STAGE_RELECTURA=externo`. Los topes de gasto (`EXTERNAL_CASE_CAP_USD`, hoy 5
   USD por procedimiento, y `EXTERNAL_MONTH_CAP_USD`, 10 USD por mes) se revisan antes de la primera corrida.

**Si la función queda encendida sin el servicio, los pedidos quedan en espera**: la pestaña deja autorizar, el
pedido se encola y nadie lo atiende hasta que el servicio arranque (y mientras tanto no se puede autorizar otro).

Cada comando de `docker compose` que use los dos archivos necesita la variable definida; los de operación
diaria del piloto siguen usando solo `docker-compose.yml`. No correr `docker compose config` con estos archivos:
imprime los valores de las variables, la clave incluida.

Si `app` ya estaba en marcha, recrearla para que lea los interruptores: `docker compose up -d app`.

## Usar

La Comisión pide «Ver qué saldría» y autoriza el envío desde la pestaña «Segunda lectura». El servicio toma el
pedido `second_pass` autorizado, lo atiende y deja el resultado como propuesta; nada cambia el resultado vigente
hasta que la Comisión acepta. Ver el servicio: `docker compose -f docker-compose.yml -f
docker-compose.segunda-pasada.yml logs --tail 50 segunda_pasada_worker`. El registro nunca incluye la clave.

Con la función apagada o sin la clave, el servicio arranca, escribe «Segunda pasada sin atender pedidos: <motivo>»
y espera sin tomar ni marcar ningún pedido.

## Apagar y cortar la salida

- Apagar la función sin cortar el servicio: `EXTERNAL_STAGE_RELECTURA=local` (o `EXTERNAL_ENABLED=false`) en el `.env`
  y recrear `app` y `segunda_pasada_worker`.
- Cortar la salida: `docker compose -f docker-compose.yml -f docker-compose.segunda-pasada.yml stop segunda_pasada_worker`
  (o dar de baja con `rm -sf`), y revocar la clave en la consola del proveedor. Sin el complemento, el compose del
  piloto queda como antes: solo `portal_worker` tiene salida.
- Los pedidos ya registrados quedan como registro de auditoría.

## Comprobaciones sin levantar nada

`tests/second_pass/test_network_overlay.py` lee los dos archivos y comprueba que solo `segunda_pasada_worker` recibe
la clave, que la red de salida llega solo a ese servicio y a `portal_worker`, y que el compose base no cambia.
