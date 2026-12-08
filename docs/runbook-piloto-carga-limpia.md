# Runbook · Carga limpia del piloto (proyecto Docker `evaluon`, puerto 8000)

Decisión: ADR-0085 («Una sola base limpia en el piloto»). Es el runbook único para repetir la carga de cero del piloto: base nueva, normativa, usuarios, el caso completo con el Portal y los archivos, la matriz propuesta por el modelo vigente y validada, y el pedido de evaluación.

Hecho por primera vez el 2026-12-07 (reloj local, de 23:08 a 23:42) sobre el commit `9b38aba3` de `main`, con el ensayo del 2026-12-06 en `evaluon-m028` como referencia de cifras. Sin secretos y sin datos del caso: las claves y los nombres de los oferentes viven en una carpeta local fuera del repositorio.

## Reglas de esta carga

- Nada se borra: la base anterior se conserva dos veces (un `pg_dump -Fc` a archivo y la base misma renombrada dentro del servidor).
- No se tocan las demos (`evaluon-demo`, `evaluon-demo2`), el entorno `evaluon-m028` ni los motores (`embeddings`, `reranker`, `generation_batch`): los comparten. No se reinician.
- Una sola tarea de GPU a la vez. Antes de cada paso con modelo: cargador conectado, motor de generación sano y ningún pedido en curso en ningún entorno.
- Las claves nunca van a la pantalla, a un informe ni a un argumento de comando: se leen de un archivo local y entran por la entrada estándar.
- No se inicia sesión por el navegador con las cuentas de la Comisión: todo es por `manage.py` y por los servicios del sistema (guiones).

## Carpeta de trabajo local (fuera del repositorio)

`C:/Users/snave/Documents/dev/evaluon-local/coord/piloto-carga-028/` con `respaldos/`, `registros/`, `usuario-clave.txt` (la clave del usuario de trabajo, `umask 077`) y `ofertas-lista.txt` (una línea por oferta, `carpeta|nombre exacto del oferente`; son datos del caso).

Los guiones están en el repositorio, en `scripts/piloto/`, y se corren en Git Bash con estas variables:

```
export PILOTO_CARGA_DIR=<carpeta local de arriba>
export EVALUON_RAIZ=C:/Users/snave/Documents/dev/EVALUON       # la raíz que monta el piloto
export EVALUON_PROCEDIMIENTO=<número del procedimiento del Portal>   # solo pasos 9 a 12
source scripts/piloto/comun.sh      # define dc, manage, sql, pyscript y $U
```

`dc` es `docker compose -p evaluon` con exactamente los archivos con los que corre el piloto (se leen de la etiqueta `com.docker.compose.project.config_files` de `evaluon-app-1`: `docker-compose.yml`, `docker-compose.qwen38-27b.yml`, `docker-compose.razonamiento.yml`, `docker-compose.consulta-27b.yml`) más `scripts/piloto/docker-compose.piloto-estilos.yml`, y el `.env` de la raíz como archivo de entorno (nunca se lee ni se muestra). Si el piloto cambia de archivos compose, actualizar `comun.sh`.

Atención: `docker compose config` imprime las claves del `.env`. No usarlo en una sesión que se registre.

## Tiempos de la corrida del 2026-12-07

| Paso | Qué | Hora (inicio–fin) | GPU |
|---|---|---|---|
| 0 | Comprobaciones | 23:07–23:08 | no |
| 1 | Respaldo a archivo | 23:08 | no |
| 2 | Guardar usuarios | 23:09 | no |
| 3 | Detener servicios y renombrar la base | 23:09 | no |
| 4 | Desplegar código | 23:09 | no |
| 5 | Migrar y levantar | 23:09–23:11 | no |
| 6 | Usuarios | 23:11 | no |
| 7 | Normativa: cargar (19 documentos, 5 min) y validar (3 min) | 23:12–23:20 | embeddings |
| 8 | Portal (páginas guardadas) | 23:20 | no |
| 9 | Archivos de las ofertas y lectura (26 documentos, 70 páginas) | 23:20–23:22 | embeddings |
| 10 | Matriz: propuesta (18 min) y validación neutra | 23:22–23:40 | generación (Qwen 27B) |
| 11 | Respaldo y comparación | 23:41 | no |
| 12 | Pedir la evaluación | 23:41 | generación (unas 2 horas) |

## 0. Comprobaciones

1. Docker andando; `embeddings`, `reranker` y `generation_batch` sanos (`docker ps`). El motor de generación dice `qwen3.8-27b-ud-q4_k_m` y `n_ctx` 32768 en `docker exec evaluon-generation_batch-1 curl -s localhost:8080/props`.
2. Cargador conectado: `powershell.exe -NoProfile -Command "(Get-CimInstance Win32_Battery).BatteryStatus"` da `2`.
3. Ningún pedido en curso en el piloto ni en los demás entornos: `sql "select count(*) from tenders_job where status not in ('done','failed')"` da 0 (repetirla en las bases de `evaluon-m028`, `evaluon-demo` y `evaluon-demo2`, en solo lectura).
4. `corpus/casos/<caso>/` de la raíz tiene `portal/` (páginas guardadas), `ofertas/` y `esperado/respuestas-conocidas-*.yaml`. `corpus/casos/` está en `.gitignore`: se copia desde la carpeta local del ensayo (`coord/clon-casos/<caso>`) si falta algo.

## 1. Respaldo a archivo

```
dc exec -T db sh -c 'pg_dump -Fc -U "$POSTGRES_USER" "$POSTGRES_DB"' > respaldos/piloto-antes-carga-limpia-AAAAMMDD-HHMM.dump
docker exec -i evaluon-db-1 pg_restore -l < respaldos/<ese archivo> | grep -vc '^;'     # entradas
```

Corrida: 152 MB, 854 entradas.

## 2. Guardar usuarios (solo datos)

Las tablas de cuentas son `accounts_user` y `accounts_photo`; los grupos y permisos de Django (`auth_group`, `auth_group_permissions`) existen pero no se usan (0 filas). El rol y el rol de la Comisión son columnas de `accounts_user`.

```
dc exec -T db sh -c 'pg_dump -Fc --data-only -t accounts_user -t accounts_photo -t auth_group -t auth_group_permissions -U "$POSTGRES_USER" "$POSTGRES_DB"' > respaldos/piloto-usuarios.dump
```

El volcado incluye el valor de la secuencia de identificadores. No se muestra su contenido.

## 3. Detener y renombrar la base (punto sin retorno fácil: ver «Volver atrás»)

```
dc stop app worker portal_worker
dc exec -T db sh -c 'psql -U "$POSTGRES_USER" -d postgres -At -v ON_ERROR_STOP=1 \
  -c "ALTER DATABASE \"$POSTGRES_DB\" RENAME TO \"${POSTGRES_DB}_antes_028\"" \
  -c "CREATE DATABASE \"$POSTGRES_DB\" OWNER \"$POSTGRES_USER\"" \
  -c "select datname, pg_get_userbyid(datdba) from pg_database order by 1"'
```

Comprobar que existen `evaluon` y `evaluon_antes_028`, con el mismo dueño. Si hubiera conexiones abiertas el `RENAME` falla sin cambiar nada.

## 4. Desplegar el código

La raíz del piloto es la copia de trabajo que monta el compose (`./evaluon`, `./corpus`, `./tests`, `./specs`, `./scripts`) y está siempre en `main`: `git pull` en la raíz ES desplegar. Nunca se cambia de rama en la raíz ni se hace commit en ella.

```
git -C "$EVALUON_RAIZ" fetch origin
git -C "$EVALUON_RAIZ" pull --ff-only origin main
git -C "$EVALUON_RAIZ" log -1 --format=%H
```

Corrida: de `6d14317d` a `9b38aba3`. Trae `tenders/0012` y `assessment/0006` (aditivas); no cambian la imagen ni el compose.

## 5. Migrar y levantar

```
dc run --rm --no-deps -T migrate               # base vacía: aplica todas las migraciones y termina
dc up -d --no-deps app worker portal_worker
```

Estilos: la imagen `evaluon-app:local` trae los de cuando se construyó; el código montado trae los nuevos. El complemento `scripts/piloto/docker-compose.piloto-estilos.yml` hace que `app` corra `collectstatic` al arrancar (igual que el ensayo) y después gunicorn con los mismos argumentos del compose. Sin él, tras recrear `app` los estilos quedan viejos. Se resuelve de raíz reconstruyendo la imagen (`docker compose build app`), que esta carga no hace.

El `worker` y el `portal_worker` leen el código al arrancar: por eso se detienen antes de desplegar y se levantan después.

Comprobar (la corrida dio todo en orden):

```
dc ps --format '{{.Name}} {{.Status}}'                                   # app healthy
curl -s -o /dev/null -w '%{http_code}\n' http://127.0.0.1:8000/ingresar/   # 200
dc exec -T app python manage.py migrate --check                          # sin pendientes
curl -s http://127.0.0.1:8000/static/css/evaluon.css | md5sum            # igual a md5sum "$EVALUON_RAIZ/evaluon/static/css/evaluon.css"
```

## 6. Usuarios

Restaurar los guardados en el paso 2 (con los mismos identificadores y claves):

```
dc exec -T db sh -c 'pg_restore --data-only --exit-on-error -U "$POSTGRES_USER" -d "$POSTGRES_DB"' < respaldos/piloto-usuarios.dump
sql "select count(*) from accounts_user"          # la cantidad guardada (4 en la corrida)
```

Usuario de trabajo, que queda registrado como autor de la carga (rol de lectura y escritura, rol de evaluador en la Comisión):

```
( umask 077; openssl rand -hex 12 | tr -d '\r' > "$PILOTO_CARGA_DIR/usuario-clave.txt" )
P=$(cat "$PILOTO_CARGA_DIR/usuario-clave.txt"); printf '%s\n%s\n' "$P" "$P" | dc exec -T app python manage.py crear_usuario carga-028 --rol lectura-escritura --rol-comision evaluador
```

IMPORTANTE: `tr -d '\r'`; el `openssl` de Windows termina la línea con CR LF y la clave guardada no coincidiría con la leída. La clave se pide dos veces (confirmación).

## 7. Normativa

```
scripts/piloto/normas.sh          > "$PILOTO_CARGA_DIR/registros/normas-carga.log" 2>&1       # ~5 min, 19 documentos, 14 normas
scripts/piloto/validar-normas.sh  > "$PILOTO_CARGA_DIR/registros/validar-normas.log" 2>&1      # ~3 min
```

`normas.sh` carga con `cargar_norma` los 19 archivos de `corpus/normativa` con los datos del manifiesto (la 297/03 y la 247/2022 son régimen general; vigencia de la 247/2022 el 2023-01-02). Deja las lecturas 1 a 19 pendientes. Comprobar: lecturas 1 a 19; 403 unidades la 297/03, 13 el cuerpo de la 247/2022, 335 su anexo.

`validar-normas.sh` valida las lecturas 1-5, 7-11 y 13-19 (la 6, planilla sin texto legible, y la 12, cuya lectura no tomó el anexo, quedan sin validar), registra las 33 modificatorias anotadas de la 297/03 y la derogación de la 297/03 por la 247/2022. Resultado: 17 lecturas validadas, 2 sin validar, 32 modificatorias sin cargar. Si cambian el orden o la cantidad de archivos de `normas.sh`, cambiar la lista de números del guion (se comprueba con `listar_normas`).

## 8. Portal (páginas guardadas)

Diferencia con lo que dice el ADR-0085: la decisión original era explorar el Portal en vivo, pero el Coordinador resolvió usar las páginas guardadas del caso (`evaluon.portal.evaluation.ReplayTransport`), porque es lo que se midió y no depende de que el Portal responda ese día. No hay salida a internet en este paso.

IMPORTANTE: antes de correrlo, detener `portal_worker`. Es el único servicio con salida a internet y atiende los pedidos de exploración: si está andando, toma el pedido que crea el guion y explora el Portal en vivo.

```
dc stop portal_worker
pyscript portal.py "$U" > "$PILOTO_CARGA_DIR/registros/portal-carga.log" 2>&1
dc up -d --no-deps portal_worker        # recién cuando termine el paso 9 y no haya pedidos del Portal; es seguro hacerlo antes de la GPU
```

El guion registra el enlace del proceso, atiende el pedido `portal_explore` con el transporte de páginas guardadas y aprueba todo con la fecha de autorización que propone el sistema, todo por los servicios (`links.register_link`, `explore.run_explore`, `approval.approve_all`). Corrida: 11 ítems propuestos (1 procedimiento, 1 renglones, 6 documentos, 3 ofertas), 2 anomalías (el Portal responde su pantalla de error en lugar del Pliego de Condiciones Generales y de la Disposición Aprobatoria; quedan para carga manual), 6 cargados y 5 «guardado como archivo». Igual que el ensayo.

## 9. Archivos de las ofertas y su lectura

```
scripts/piloto/ofertas.sh "$EVALUON_RAIZ/corpus/casos/<caso>/ofertas" /app/corpus/casos/<caso>/ofertas "$PILOTO_CARGA_DIR/ofertas-lista.txt" > "$PILOTO_CARGA_DIR/registros/ofertas-carga.log" 2>&1
```

Cada nombre de oferente tiene que ser EXACTAMENTE el que guardó el Portal, con su acento mal puesto si lo tiene: así los archivos se suman a la oferta que ya creó el Portal en lugar de crear otra (comprobar `sql "select count(*) from offers_offer"` = 3). Cada carpeta termina con un `original.zip` que el sistema rechaza; el guion lo pasa último a propósito porque el comando se detiene en el primer rechazado. Los archivos repetidos se omiten.

El `worker` lee solo. Esperar a que la cola quede vacía y sin fallados:

```
sql "select status, kind, count(*) from tenders_job group by 1,2"       # 26 read_offer_document en done, ninguno failed
```

Corrida: 26 documentos, 70 páginas, 2 minutos. La lectura por visión no forma parte de la carga: la hace la evaluación sola.

## 10. Matriz: propuesta y validación

Antes: cargador (`BatteryStatus` 2), motor sano, cola vacía en todos los entornos, y respaldo (`respaldos/piloto-antes-matriz.dump`, 24 MB):

```
dc exec -T db sh -c 'pg_dump -Fc -U "$POSTGRES_USER" "$POSTGRES_DB"' > respaldos/piloto-antes-matriz.dump
pyscript matriz-pedir.py "$U" "$EVALUON_PROCEDIMIENTO"
```

Es lo que hace el botón «Proponer matriz». El `worker` atiende el pedido con el motor de generación (Qwen 27B); no lanzar otra tarea de GPU mientras corre (18 minutos). Seguir el avance: `sql "select status from tenders_job where kind='propose_matrix'"` (`done` al terminar) y `sql "select pass_name, count(*) from tenders_run_step group by 1"`.

Revisión neutra y validación (5 s), con la regla aplicada tal cual por los servicios `suggestions`, `review`, `consequences` y `validation`, sin quitar ni agregar ningún requisito a mano:

```
pyscript matriz-validar.py "$U" "$EVALUON_PROCEDIMIENTO"
```

1. Se confirma todo requisito propuesto; los sugeridos se pasan primero a requisito.
2. Cada tramo pendiente de revisión se resuelve «revisado, sin requisitos».
3. La consecuencia de cada requisito es la primera opción de origen «sistema» que no sea «no determinada»; si no hay, «El pliego no indica consecuencia».
4. Se valida (`validation.validate`). Si el sistema pide otra decisión, el guion se detiene con el motivo.

## 11. Respaldo y comparación

```
dc exec -T db sh -c 'pg_dump -Fc -U "$POSTGRES_USER" "$POSTGRES_DB"' > respaldos/piloto-cargado-matriz-validada.dump
```

Cifras de la corrida, contra el ensayo:

| | Ensayo (`evaluon-m028`) | Piloto |
|---|---|---|
| Normas / lecturas | 14 / 19 | 14 / 19 (17 validadas, 2 sin validar) |
| Modificatorias sin cargar | 32 | 32 |
| Documentos de ofertas / páginas | 26 / 70 | 26 / 70 |
| Requisitos de la matriz | 33 (30 firmes + 3 sugeridos) | 33 (30 firmes + 3 sugeridos) |
| Tramos pendientes resueltos | 5 | 5 |
| Consecuencias | 18 desestimación, 13 intimación a subsanar, 2 otra del pliego | igual |
| Clasificación por clase (feature 028) | no disponible en el ensayo | 20 para todos, 12 condicional, 1 de la Administración, 0 posterior a la adjudicación |

## 12. Pedir la evaluación

Antes: lo mismo que antes de cada paso con modelo. Se pide lo que hace el botón «Evaluar todas las ofertas» (`evaluon.assessment.services.matrix.request_all`), con el usuario de trabajo; el `worker` del piloto la atiende. No se espera a que termine (unas 2 horas).

```
pyscript evaluar-pedir.py "$U" "$EVALUON_PROCEDIMIENTO"
```

Ver el avance (solo lectura):

```
sql "select id, status, started_at, finished_at from tenders_job where kind='evaluate_offers'"    # running -> done
sql "select (select count(*) from assessment_run) as ofertas_guardadas, (select count(*) from assessment_step) as pasos, (select count(*) from assessment_result) as resultados"
dc logs --tail 5 worker
```

Terminó cuando el pedido pasa a `done` y `assessment_run` tiene una fila por oferta (tres). Si pasa a `failed`, el motivo está en la columna `error` del pedido; no relanzar sin informar.

## Volver atrás

La base anterior sigue en el servidor como `evaluon_antes_028` y en `respaldos/piloto-antes-carga-limpia-*.dump`.

1. `dc stop app worker portal_worker`.
2. Renombrar la nueva y devolver el nombre a la anterior:
   ```
   dc exec -T db sh -c 'psql -U "$POSTGRES_USER" -d postgres -At -v ON_ERROR_STOP=1 \
     -c "ALTER DATABASE \"$POSTGRES_DB\" RENAME TO \"${POSTGRES_DB}_carga_fallida\"" \
     -c "ALTER DATABASE \"${POSTGRES_DB}_antes_028\" RENAME TO \"$POSTGRES_DB\""'
   ```
3. `dc up -d --no-deps app worker portal_worker`.
4. El código: volver la raíz a un commit anterior lo decide el Coordinador; no se hace desde este runbook. Las migraciones nuevas (`tenders/0012`, `assessment/0006`) son aditivas: el código anterior corre sobre la base anterior, que no las tiene.
5. Si la base anterior se perdiera: `pg_restore -Fc` del archivo de `respaldos/` sobre una base vacía.

Para repetir la carga desde un estado intermedio sin rehacer todo: restaurar `respaldos/piloto-cargado-matriz-validada.dump` sobre una base vacía.

## Fallas conocidas

- Con el equipo a batería la GPU queda limitada y las evaluaciones fallan por tiempo: comprobar `BatteryStatus` = 2 antes de cada paso con modelo.
- `portal_worker` andando durante el paso 8 explora en vivo y rompe la carga por páginas guardadas: detenerlo antes.
- Clave con CR al final (`openssl` de Windows): usar `tr -d '\r'`.
- Estilos viejos tras recrear `app` sin el complemento de estilos.
- `evaluar-pedir.py`: la lista de requisitos del pedido es «todos» y se guarda como nulo; el guion lo informa así.
