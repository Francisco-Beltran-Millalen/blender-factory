#!/usr/bin/env bash
# Abre los golpes del duelo en Blender con el panel «Golpes». No instala nada. Uso: duelo/abrir.sh
taller="$(dirname "$(readlink -f "$0")")"
exec blender "$taller/espada_larga.blend" --python "$taller/cargar.py"
