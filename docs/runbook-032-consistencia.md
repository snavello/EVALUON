# Runbook · despliegue de la feature 032 en el piloto (puerto 8000, proyecto `evaluon`)

Sacado de lo hecho el 2026-12-10 (despliegue aprobado por el responsable, ADR-0106). Los guiones y el registro con hora quedan fuera del repositorio, en la carpeta local del Coordinador. Registro con hora: `registros/pasos.txt` (misma carpeta).

## Requisitos previos
- Respaldo de la base hecho y comprobado (`piloto-carga-028/respaldos/piloto-antes-032-20261210.dump`). Nada se borra.
- Sin pedidos en curso: `Job` sin `queued` ni `running` y sin pedidos de evaluación a medias.
- Equipo enchufado: `(Get-CimInstance Win32_Battery).BatteryStatus` debe dar 2.
- Usar siempre `coord/piloto-carga-028/dc.sh` (no `docker compose config`, no `down`, no abrir `.env`).

## Pasos reales
1. Parar el código de la aplicación PRIMERO y después hacer el pull. En esta corrida se hizo al revés
   por un error: el pull entró con la aplicación aún corriendo con código viejo (sin consecuencias porque
   gunicorn no recarga y no se atendió a nadie, pero no repetir ese orden).
   `bash dc.sh stop app worker portal_worker` y además `docker stop evaluon-segunda_pasada_worker-1`.
   AJUSTE: `segunda_pasada_worker` NO es un servicio de los archivos compose de `dc.sh` (es un contenedor
   huérfano del proyecto, con la imagen `evaluon-app:local`); `dc.sh stop` con ese nombre falla entero y
   no para nada. Se para y se arranca con `docker stop` / `docker start`.
2. `git -C C:/Users/snave/Documents/dev/EVALUON pull --ff-only` (de b45db8e4 a 62d899a9).
3. Plan de migraciones sin levantar la aplicación (contenedor suelto que se borra solo al terminar):
   `bash dc.sh run --rm --no-deps -T app python manage.py migrate --plan`
   Debe listar exactamente `assessment.0007`, `portal.0005`, `tenders.0014`.
4. `bash dc.sh run --rm --no-deps -T app python manage.py migrate`
5. `bash dc.sh up -d app worker portal_worker` y `docker start evaluon-segunda_pasada_worker-1`.
   (El `up` avisa del contenedor huérfano: es normal; NO usar `--remove-orphans`.)
6. Esperar `healthy` (unos 40 s); `showmigrations portal tenders assessment` y `check`.

## Humo sin evaluar
- `controlar_numeros 1 --usuario desarrollo-comision`: 180 números, 0 diferencias.
- `medir_consistencia --procedimiento A0PC000000-0004-LPU25` igual a `medicion-032/partida.txt`, salvo cinco líneas nuevas (motivos de la feature y citas escritas sin ubicar).
- `ver_pantallas.py`: 12 pantallas en 200.

## Dato del Portal y matriz
- `completar_requisitos_portal --procedimiento A0PC000000-0004-LPU25` (lee la página guardada): 1 completado, 2 requisitos.
- Con el usuario `carga-028` por servicios (nunca con clave): `validation.open_new_version` (canal COMMAND) -> `norm_citations.fill_version(version, procedure.authorization_date, audit.current_corpus_version())` + `audit.record` como hace `proponer_normas_citadas` -> `validation.validate`. Guiones: `guion4a.py`, `guion4b.py`. Resultado: versión 2, 18 artículos en 9 requisitos, todos `resuelta`.
- AJUSTE: el campo `previous` de cada requisito difiere entre la versión 1 y la 2 por diseño (apunta a su antecesor); todo lo demás es idéntico.

## Evaluación (de a una oferta, una sola corrida en la GPU)
- `guion5a.py` / `guion6a.py` / `guion6b.py`: `evaluate.request_evaluation(user, procedure, offers=[oferta])` encola el trabajo y lo toma `evaluon-worker-1` (no se usa `evaluar_ofertas`, que pide clave).
- Espera: `sondeo.sh JOB_ID` (sondea hasta 170 s; repetir) o `esperar.sh JOB_ID`.
- Duraciones reales: oferta 2 28 min, oferta 1 31 min, oferta 3 57 min.
- Revisión al terminar: `revisar.py` (resultados, dudas, pedidos al modelo, anomalías) y `medir_consistencia`.

## Medición y control final
- `medir_consistencia --procedimiento ... --partida 2` (2 = pedido de la corrida anterior vigente) -> `medicion-032/final.txt`.
- `controlar_numeros 1 --usuario desarrollo-comision`; `ver_pantallas.py` y `docker cp evaluon-app-1:/tmp/pantallas/. entregables/piloto-pantallas/`.

## Cómo volver atrás
1. Parar app, worker, portal_worker y segunda_pasada_worker.
2. `git -C raíz checkout --detach b45db8e4` NO: la raíz debe quedar en `main`; usar en su lugar un `git reset --hard b45db8e4` solo con confirmación del responsable.
3. Restaurar la base desde `piloto-antes-032-20261210.dump` (pierde la versión 2 de la matriz y los pedidos 3, 4 y 5): requiere confirmación del responsable, porque reemplaza datos.
   Alternativa sin pérdida: dejar el código nuevo; las migraciones de esta feature solo agregan campos/ajustan una restricción.

## Pendiente de aclarar para el runbook definitivo
- Dónde vive `segunda_pasada_worker` (qué archivo compose lo define) para que `dc.sh` lo incluya.
- Reversa probada de las tres migraciones: no se probó en este despliegue.
