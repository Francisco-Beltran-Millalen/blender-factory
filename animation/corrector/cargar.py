"""Activa el addon desde esta carpeta, sin instalarlo, y deja la vista lista: de lado y con la espada elegida."""
import os
import sys

import bpy

sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
import corregir_animaciones  # noqa: E402
from corregir_animaciones.interfaz.estado import clip_de, en_curso  # noqa: E402
from corregir_animaciones.motor import al_dia, manijas  # noqa: E402


def ordenar_vista():
    for ventana in bpy.context.window_manager.windows:
        for area in ventana.screen.areas:
            if area.type != "VIEW_3D":
                continue
            vista = area.spaces.active
            vista.show_region_ui, vista.shading.type, vista.overlay.show_relationship_lines = True, "SOLID", False
            vista.shading.color_type = "MATERIAL"
            r = vista.region_3d
            r.view_perspective, r.view_location, r.view_distance = "PERSP", (0, -.5, .95), 4.2
            r.view_rotation = (.62, .40, .37, .57)
    bpy.ops.golpes.tomar(manija="espada")
    accion = en_curso()[1]
    if accion:
        bpy.context.scene.golpes.clip = clip_de(accion)      # el buscador dice lo que se ve
    return None


corregir_animaciones.register()
al_dia.poner_al_dia(manijas.rig())
if not bpy.app.background:
    bpy.app.timers.register(ordenar_vista, first_interval=.5)
