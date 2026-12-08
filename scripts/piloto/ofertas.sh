#!/usr/bin/env bash
# Carga los archivos de cada oferta (runbook, paso 9) con `cargar_oferta`, asociando cada carpeta
# de ofertas a la oferta que creo el Portal (mismo nombre de oferente, EXACTO, con sus acentos).
# Uso: ofertas.sh CARPETA_DE_OFERTAS_EN_EL_EQUIPO CARPETA_DE_OFERTAS_EN_EL_CONTENEDOR LISTA
#   p. ej.: ofertas.sh "$EVALUON_RAIZ/corpus/casos/caso-00/ofertas" /app/corpus/casos/caso-00/ofertas lista.txt
#   LISTA   archivo LOCAL (fuera del repositorio) con una linea por oferta: carpeta|oferente
# Requiere EVALUON_PROCEDIMIENTO. Los nombres de los oferentes son datos del caso: no van al repositorio.
# Dentro de cada carpeta los archivos van en orden alfabetico y los .zip al final (el sistema los
# rechaza: no son PDF, Word ni imagen, y el comando se detiene en el primer rechazado).
source "$(dirname "${BASH_SOURCE[0]}")/comun.sh"
: "${EVALUON_PROCEDIMIENTO:?Falta EVALUON_PROCEDIMIENTO}"
HOST_DIR="$1"; CONT_DIR="$2"; LISTA="$3"; P="$(cat "$CLAVE_ARCHIVO")"
while IFS='|' read -r dir name; do
  name="${name%$'\r'}"; [ -z "$dir" ] && continue
  args=(); f=
  for f in "$HOST_DIR/$dir"/*; do [ -f "$f" ] && [[ "$f" != *.zip ]] && args+=("$CONT_DIR/$dir/$(basename "$f")"); done
  for f in "$HOST_DIR/$dir"/*.zip; do [ -f "$f" ] && args+=("$CONT_DIR/$dir/$(basename "$f")"); done
  echo "### $dir (${#args[@]} archivos)"
  printf '%s\n' "$P" | dc exec -T app python manage.py cargar_oferta --usuario "$U" --procedimiento "$EVALUON_PROCEDIMIENTO" --oferente "$name" "${args[@]}" 2>&1 \
    | grep -v -e ' Container ' -e 'Password input' -e 'Clave de EVALUON' -e 'getpass' -e 'fallback_getpass'
done < "$LISTA"
