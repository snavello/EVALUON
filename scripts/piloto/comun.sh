#!/usr/bin/env bash
# Comun a los guiones de la carga limpia del piloto (docs/runbook-piloto-carga-limpia.md).
# Se incluye con `source`. Variables:
#   EVALUON_RAIZ        raiz del piloto (la que monta el compose). Por omision, la del repositorio de este archivo.
#   PILOTO_CARGA_DIR    carpeta local (fuera del repositorio) con usuario-clave.txt y los registros. Obligatoria.
#   EVALUON_USUARIO     usuario que queda como autor de la carga (por omision carga-028).
#   EVALUON_PROCEDIMIENTO  numero del procedimiento del Portal (solo los guiones de ofertas y matriz).
set -u
export MSYS_NO_PATHCONV=1
AQUI_SCRIPTS="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
R="${EVALUON_RAIZ:-$(cd "$AQUI_SCRIPTS/../.." && pwd -W 2>/dev/null || cd "$AQUI_SCRIPTS/../.." && pwd)}"
: "${PILOTO_CARGA_DIR:?Falta PILOTO_CARGA_DIR (carpeta local con usuario-clave.txt)}"
U="${EVALUON_USUARIO:-carga-028}"
CLAVE_ARCHIVO="$PILOTO_CARGA_DIR/usuario-clave.txt"
SCRIPTS_WIN="$(cd "$AQUI_SCRIPTS" && pwd -W 2>/dev/null || pwd)"

# docker compose del piloto: los mismos archivos que usa el piloto en marcha
# (etiqueta com.docker.compose.project.config_files de evaluon-app-1) y el complemento de estilos.
dc() {
  docker compose -p evaluon --project-directory "$R" \
    -f "$R/docker-compose.yml" -f "$R/docker-compose.qwen38-27b.yml" \
    -f "$R/docker-compose.razonamiento.yml" -f "$R/docker-compose.consulta-27b.yml" \
    -f "$SCRIPTS_WIN/docker-compose.piloto-estilos.yml" \
    --env-file "$R/.env" "$@"
}
# manage.py dentro del servicio app, con la clave por la entrada estandar (nunca como argumento).
manage() { cat "$CLAVE_ARCHIVO" | dc exec -T app python manage.py "$@" 2>&1 | grep -v -e '^Warning: Password' -e '^Clave de EVALUON' -e ' Container ' -e 'Password input' -e 'getpass'; }
# Consulta de solo lectura.
sql() { printf '%s\n' "$1" | dc exec -T db sh -c 'PGOPTIONS="-c default_transaction_read_only=on" psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -At -F" | "'; }
# Guion Python del repositorio (scripts/piloto/*.py) en un contenedor aparte, con la clave por stdin.
pyscript() { local f="$1"; shift; cat "$CLAVE_ARCHIVO" | dc run --rm --no-deps -T -v "$SCRIPTS_WIN:/guiones:ro" -e PYTHONPATH=/app app python "/guiones/$f" "$@"; }
