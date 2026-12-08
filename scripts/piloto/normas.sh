#!/usr/bin/env bash
# Carga la normativa publica de corpus/normativa en la base del piloto (runbook, paso 7a).
# Corre en el equipo (Git Bash). La clave se lee de $PILOTO_CARGA_DIR/usuario-clave.txt y va por
# la entrada estandar: nunca como argumento. Cada norma deja una lectura pendiente (numero
# consecutivo); validar-normas.sh valida las que corresponden.
source "$(dirname "${BASH_SOURCE[0]}")/comun.sh"
cd "$R"
N=corpus/normativa
carga() { # archivo tipo numero anio organismo nombre titulo categoria parte pub vig fuente [--regimen-general]
  echo "### $1"; manage cargar_norma "$N/$1" --tipo "$2" --numero "$3" --anio "$4" --organismo "$5" --nombre "$6" --titulo "$7" --categoria "$8" --parte "$9" --fecha-publicacion "${10}" --fecha-vigencia "${11}" --fuente "${12}" ${13:-} --usuario "$U" | grep -E "Se carg|Lectura|Error|error|No se|aviso" ; }
I=https://servicios.infoleg.gob.ar/infolegInternet/anexos
carga disp-afip-297-2003-original.htm Disposición 297 2003 AFIP "Disposición AFIP 297/03" "Régimen General para Contrataciones de Bienes, Servicios y Obras Públicas de la AFIP" regimen_especifico cuerpo 2003-06-13 2003-06-14 $I/85000-89999/86154/norma.htm --regimen-general
carga disp-afip-247-2022-original.htm Disposición 247 2022 AFIP "Disposición AFIP 247/2022" "Régimen General para Contrataciones de Bienes, Servicios y Obras Públicas" regimen_especifico cuerpo 2022-11-30 2023-01-02 $I/375000-379999/375829/norma.htm --regimen-general
carga disp-afip-247-2022-anexo.pdf Disposición 247 2022 AFIP "Disposición AFIP 247/2022" "Régimen General para Contrataciones de Bienes, Servicios y Obras Públicas" regimen_especifico anexo 2022-11-30 2023-01-02 $I/375000-379999/375829/disp247.pdf --regimen-general
S=SDGADF
carga disp-afip-sdgadf-7-2023-original.htm Disposición 7 2023 "SDG ADF" "Disposición SDG ADF 7/2023" "Pautas Procedimentales del Régimen General" otra_normativa cuerpo 2023-01-16 2023-01-16 $I/375000-379999/378362/norma.htm
carga disp-afip-sdgadf-7-2023-anexo-i.pdf Disposición 7 2023 "SDG ADF" "Disposición SDG ADF 7/2023" "Pautas Procedimentales del Régimen General" otra_normativa anexo-i 2023-01-16 2023-01-16 $I/375000-379999/378362/disp7-1.pdf
carga disp-afip-sdgadf-7-2023-anexo-ii.pdf Disposición 7 2023 "SDG ADF" "Disposición SDG ADF 7/2023" "Pautas Procedimentales del Régimen General" otra_normativa anexo-ii 2023-01-16 2023-01-16 $I/375000-379999/378362/disp7-2.pdf
carga disp-afip-sdgadf-32-2023-original.htm Disposición 32 2023 "SDG ADF" "Disposición SDG ADF 32/2023" "Pliego Único de Bases y Condiciones Generales" otra_normativa cuerpo 2023-07-03 2023-07-24 $I/385000-389999/385981/norma.htm
carga disp-afip-sdgadf-32-2023-anexo-i.pdf Disposición 32 2023 "SDG ADF" "Disposición SDG ADF 32/2023" "Pliego Único de Bases y Condiciones Generales" otra_normativa anexo-i 2023-07-03 2023-07-24 $I/385000-389999/385981/disp32-1.pdf
carga disp-afip-sdgadf-32-2023-anexo-ii.pdf Disposición 32 2023 "SDG ADF" "Disposición SDG ADF 32/2023" "Pliego Único de Bases y Condiciones Generales" otra_normativa anexo-ii 2023-07-03 2023-07-24 $I/385000-389999/385981/disp32-2.pdf
carga disp-arca-sdgadf-54-2024-original.htm Disposición 54 2024 "SDG ADF" "Disposición SDG ADF 54/2024" "Modificación del Pliego Único (Disposición 32/2023)" otra_normativa cuerpo 2024-12-13 2024-12-20 $I/405000-409999/407195/norma.htm
carga disp-afip-sdgadf-2-2023-original.htm Disposición 2 2023 "SDG ADF" "Disposición SDG ADF 2/2023" "Portal de Compras AFIP y registro de proveedores" otra_normativa cuerpo 2023-01-04 2023-01-04 $I/375000-379999/377772/norma.htm
carga disp-afip-sdgadf-35-2024-original.htm Disposición 35 2024 "SDG ADF" "Disposición SDG ADF 35/2024" "Reglamentación del artículo 92 (sanciones)" otra_normativa cuerpo 2024-08-08 2024-08-08 $I/400000-404999/402587/norma.htm
carga disp-afip-sdgadf-45-2023-original.htm Disposición 45 2023 "SDG ADF" "Disposición SDG ADF 45/2023" "Prórroga contractual" otra_normativa cuerpo 2023-08-17 2023-08-17 $I/385000-389999/388382/norma.htm
carga disp-afip-sdgadf-66-2023-original.htm Disposición 66 2023 "SDG ADF" "Disposición SDG ADF 66/2023" "Políticas de Integridad en los Procesos de Contratación" otra_normativa cuerpo 2023-11-06 2023-11-21 $I/390000-394999/392730/norma.htm
carga disp-arca-235-2025-original.htm Disposición 235 2025 ARCA "Disposición ARCA 235/2025" "Régimen Económico Financiero" otra_normativa cuerpo 2025-11-18 2025-11-18 $I/420000-424999/420350/norma.htm
carga rg-afip-4164-2017-original.htm "Resolución General" 4164 2017 AFIP "Resolución General AFIP 4164-E/2017" "Incumplimientos tributarios y previsionales de proveedores" otra_normativa cuerpo 2017-12-01 2017-12-01 $I/295000-299999/299887/norma.htm
carga dec-pen-202-2017-original.htm Decreto 202 2017 PEN "Decreto 202/2017" "Conflicto de interés" marco_nacional cuerpo 2017-03-22 2017-03-31 $I/270000-274999/272923/norma.htm
carga res-mjdh-11-2017-original.htm Resolución 11 2017 "Secretaría de Ética Pública" "Resolución 11-E/2017" "Declaración Jurada de Intereses" marco_nacional cuerpo 2017-05-23 2017-05-23 $I/275000-279999/275114/norma.htm
carga dec-pen-820-2020-original.htm Decreto 820 2020 PEN "Decreto 820/2020" "Modificación de los Decretos 1030/2016 y 1344/2007 (valor del módulo)" marco_nacional cuerpo 2020-10-26 2020-11-02 $I/340000-344999/343526/norma.htm
echo "### listado"; manage listar_normas --usuario "$U" | head -80
