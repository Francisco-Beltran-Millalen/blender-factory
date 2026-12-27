#!/usr/bin/env bash
# Abre el visor del laboratorio con el bárbaro y la espada larga, leyendo lo último que dejó `empaquetar.py`. F5 en el visor recarga.
exec godot --path "$(dirname "$(readlink -f "$0")")/../godot" res://laboratorio/barbarian_viewer.tscn
