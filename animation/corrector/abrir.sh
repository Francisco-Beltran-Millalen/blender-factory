#!/usr/bin/env bash
# Abre en Blender un archivo con manijas y su panel «Corregir». No instala nada. Uso: corrector/abrir.sh [archivo.blend]
corrector="$(dirname "$(readlink -f "$0")")"
exec blender "${1:-$corrector/../personajes/humano/humano_longsword.blend}" --python "$corrector/cargar.py"
