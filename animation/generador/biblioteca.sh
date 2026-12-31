#!/bin/bash
# generador/biblioteca.sh [goblin|humano|orca]
# Rehace la biblioteca de un cuerpo entera: exporta cada categoría, dibuja las vistas, arma el catálogo y lo revisa. La anterior no se borra:
# queda en simulacion/work/biblioteca_<cuerpo>_<fecha>. Si algo falla, la que estaba no se toca. Con `SIN_VISTAS=1` reusa las vistas que ya
# hay (de una corrida sin terminar o de la biblioteca) y dibuja sólo las que faltan: así se retoma una corrida cortada.
# De a dos Blender (`A_LA_VEZ`): con cuatro, el computador se quedó sin memoria y se congeló.
set -euo pipefail
cd "$(dirname "$0")/.."
A_LA_VEZ="${A_LA_VEZ:-2}"
export CUERPO="${1:-goblin}"
destino=personajes/$CUERPO/biblioteca
[ "$CUERPO" != orca ] || blender -b --factory-startup --python-exit-code 1 --python generador/exportar_marcha.py -- orca | grep EXPORTADO
python3 clips/clips.py aplicar "$CUERPO"          # lo corregido a mano y lo retirado, encima de lo generado
python3 clips/clips.py revisar "$CUERPO" --corto
export BIBLIOTECA="$PWD/simulacion/work/biblioteca_nueva_$CUERPO" OMP_NUM_THREADS=2 PYTHONDONTWRITEBYTECODE=1
registro=simulacion/work/biblioteca_log_$CUERPO
vistas=$destino
if [ -e "$BIBLIOTECA" ]; then
    vistas="simulacion/work/biblioteca_sin_terminar_$(date +%s)"
    mv "$BIBLIOTECA" "$vistas"
fi
mkdir -p "$BIBLIOTECA" "$registro"
categorias=$(python3 generador/categorias.py | awk '{print $1}')
exporta() { blender -b --factory-startup --python-exit-code 1 --python generador/biblioteca.py -- "$1" > "$2/$1.log" 2>&1 || { echo "FALLA exportar $1: $2/$1.log"; exit 255; }; }
dibuja() { blender --gpu-backend opengl -b --factory-startup --python-exit-code 1 --python generador/vistas.py -- $1 > "$2/vistas_${1// /_}.log" 2>&1 || { echo "FALLA vistas $1"; exit 255; }; }
export -f exporta dibuja
echo "$categorias" | xargs -P "$A_LA_VEZ" -I{} bash -c 'exporta {} '"$registro"
if [ -n "${SIN_VISTAS:-}" ]; then
    for c in $categorias; do [ ! -d "$vistas/$c/preview" ] || cp -r "$vistas/$c/preview" "$BIBLIOTECA/$c/"; done
fi
tandas=$(for c in $categorias; do case $c in parkour|sword-2h|locomotion|sword-heroic) for k in 0 1 2; do echo "$c $k 3"; done;;
    longsword) for k in 0 1 2 3 4 5; do echo "$c $k 6"; done;; *) echo "$c 0 1";; esac; done)
[ -z "$tandas" ] || echo "$tandas" | xargs -P "$A_LA_VEZ" -I{} bash -c 'dibuja "{}" '"$registro"
for g in $(python3 -c "import sys; sys.path.insert(0, 'generador'); import categorias; print(*categorias.FUENTES)"); do
    python3 generador/revisar_cuerpo.py personajes/$CUERPO/export/$g.glb --json "$registro/$g.json" > "$registro/$g.txt" &
done
wait
python3 generador/catalogo.py "$registro"
[ -e "$destino" ] && mv "$destino" "simulacion/work/biblioteca_${CUERPO}_$(date +%Y%m%d_%H%M%S)"
mv "$BIBLIOTECA" "$destino"
echo "LISTA $destino"
