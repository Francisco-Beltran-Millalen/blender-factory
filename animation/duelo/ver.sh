#!/usr/bin/env bash
# Importa los golpes en duelo-godot y abre el visor con uno corregido. Uso: duelo/ver.sh slash-right-mano
# Cierra antes el visor que haya abierto este mismo guion: la importación espera a que no quede ninguno.
[[ "$(ps -o sid= -p $$ | tr -d ' ')" == "$$" ]] || exec setsid --wait "$0" "$@"
taller="$(dirname "$(readlink -f "$0")")"
juego="$(readlink -f "${DUELO:-$taller/../../../duelo-godot}")"
mkdir -p "$taller/work"
sesion="$taller/work/visor.sesion"
if [[ -f "$sesion" ]]; then
	vieja="$(<"$sesion")"
	if ps -o args= -s "$vieja" 2>/dev/null | grep -q strike_viewer; then
		pkill -TERM -s "$vieja"
		for _ in {1..50}; do ps -s "$vieja" >/dev/null 2>&1 || break; sleep .1; done
	fi
fi
echo $$ >"$sesion"
"$juego/tools/godot.sh" --headless --import >"$taller/work/import.log" 2>&1
GODOT_TIMEOUT="${GODOT_TIMEOUT:-1800}" exec "$juego/tools/godot.sh" res://src/duel/strike_viewer.tscn -- "$1" >"$taller/work/visor.log" 2>&1
