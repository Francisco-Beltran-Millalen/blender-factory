#!/usr/bin/env bash
# Abre el visor de clips del taller de Godot (el repo vecino `godot-vfx-sfx`) con el bárbaro y la espada larga, leyendo lo último que dejó `empaquetar.py`. F5 en el visor recarga.
exec godot --path "$(dirname "$(readlink -f "$0")")/../../../godot-vfx-sfx" res://labs/sword/barbarian_viewer.tscn
