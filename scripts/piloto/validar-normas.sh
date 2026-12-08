#!/usr/bin/env bash
# Valida las lecturas de normas (runbook, paso 7b) y registra modificatorias y la derogacion
# 247/2022 -> 297/03. Salta la lectura 6 (Anexo II de la 7/2023: planilla sin texto legible) y la 12
# (35/2024: la lectura no tomo el anexo). Los numeros de lectura son los del orden de normas.sh;
# se comprueban con listar_normas antes de correr esto.
source "$(dirname "${BASH_SOURCE[0]}")/comun.sh"
cd "$R"
P="$(cat "$CLAVE_ARCHIVO")"
for n in 1 2 3 4 5 7 8 9 10 11 13 14 15 16 17 18 19; do
  echo "### validar lectura $n"
  printf '%s\nsi\n' "$P" | dc exec -T app python manage.py validar_informe $n --usuario "$U" 2>&1 | grep -E "Se valid|Error|error|No se|rechaz"
done
echo "### modificatorias de la 297/03"
printf '%s\n' "$P" | dc exec -T app python manage.py registrar_modificatorias --alcanzada 1 --archivo corpus/normativa/referencias/disp-afip-297-2003-modificatorias.csv --usuario "$U" 2>&1 | grep -v -e ' Container ' -e 'Password input' -e 'Clave de EVALUON'
echo "### derogacion 247/2022 art-2 sobre 297/03"
printf '%s\n' "$P" | dc exec -T app python manage.py registrar_relacion --tipo deroga --origen 2 --unidad-origen art-2 --alcanzada 1 --fecha 2023-01-02 --usuario "$U" 2>&1 | grep -v -e ' Container ' -e 'Password input' -e 'Clave de EVALUON'
echo "### listado"
printf '%s\n' "$P" | dc exec -T app python manage.py listar_normas --usuario "$U" 2>&1 | grep -v -e ' Container ' -e 'Password input' -e 'Clave de EVALUON'
