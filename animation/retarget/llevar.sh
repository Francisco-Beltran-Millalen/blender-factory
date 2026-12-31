#!/bin/bash
# Lleva la biblioteca a otro cuerpo, en tandas a la vez, y arma la muestra (MUESTRA="categorías"): retarget/llevar.sh humano [categorías]
# Sin categorías, todas. Con SOLO="clip clip" sólo esos, y PARTE=_algo para no pisar lo bueno.
set -euo pipefail
cd "$(dirname "$0")/.."
cuerpo=$1; shift
[ $# -eq 0 ] && set -- magic sword-2h sword-shield bow parkour climb jump locomotion upper-body
export TANDAS=${TANDAS:-6} OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 PARTE=${PARTE:-}
registro=simulacion/work/retarget_log; mkdir -p $registro personajes/$cuerpo; rm -f $registro/[0-9].log
corre() { blender -b --factory-startup --python-exit-code 1 --python "$@"; }
export -f corre
corre retarget/agarres.py -- $cuerpo 2>&1 | grep -E "AGARRE|Error|encontr"
seq 0 $((TANDAS - 1)) | xargs -P $TANDAS -I{} bash -c 'TANDA={}/'$TANDAS' corre retarget/llevar.py -- '"$cuerpo $*"' > '$registro'/{}.log 2>&1 || { echo "FALLA la tanda {}: '$registro'/{}.log"; exit 255; }'
grep -h LLEVADO $registro/[0-9].log | sort > $registro/clips.txt
corre retarget/llevar.py -- --juntar $cuerpo $(seq -f "${PARTE}_%g" 0 $((TANDAS - 1))) 2>&1 | grep -E "JUNTOS|Error"
corre retarget/muestra.py -- $cuerpo ${MUESTRA:-parkour sword-2h sword-shield bow magic} 2>&1 | grep -E "MUESTRA|Error"
[ -n "$PARTE" ] && exit 0
# el glb de cada grupo, y las articulaciones contra `generador/cuerpo.toml`
exporta() {
  corre retarget/exportar.py -- "$@" 2>&1 | grep -E "EXPORTADO|Error"
  python3 generador/revisar_cuerpo.py personajes/$1/export/$1_$2.glb --json simulacion/work/retarget_log/$2.json > simulacion/work/retarget_log/$2.txt
}
export -f exporta
printf '%s\n' "magia magic" "combate sword-2h sword-shield bow" "parkour parkour" "movimiento climb jump locomotion upper-body" |
  xargs -P 4 -I{} bash -c "exporta $cuerpo {}"
python3 retarget/marcas.py "$cuerpo"
python3 clips/clips.py aplicar "$cuerpo"
python3 clips/clips.py revisar "$cuerpo" --corto
