"""Activa el addon desde esta carpeta, sin instalarlo, y deja la vista lista: de lado y con la espada elegida."""
import os
import sys

import bpy

sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
import corregir_animaciones  # noqa: E402
from corregir_animaciones.interfaz.estado import clip_de, en_curso  # noqa: E402
from corregir_animaciones.motor import al_dia  # noqa: E402
from corregir_animaciones.motor import manijas as M  # noqa: E402


def ordenar_vista():
    if M.rig() is None:
        return None
    for ventana in bpy.context.window_manager.windows:
        for area in ventana.screen.areas:
            if area.type != "VIEW_3D":
                continue
            vista = area.spaces.active
            vista.show_region_ui, vista.shading.type, vista.overlay.show_relationship_lines = True, "SOLID", False
            vista.shading.color_type = "MATERIAL"
            vista.overlay.show_overlays = vista.overlay.show_bones = vista.show_object_viewport_armature = True
            r = vista.region_3d
            r.view_perspective, r.view_location, r.view_distance = "PERSP", (0, -.5, .95), 4.2
            r.view_rotation = (.62, .40, .37, .57)
            if M.MIRA in M.rig().data.bones:             # un cuerpo que avanza: la vista va con él (Vista > Bloqueo de vista)
                vista.overlay.show_floor, r.view_distance = True, 3.2
                vista.lock_object, vista.lock_bone = M.rig(), M.MIRA
    bpy.ops.golpes.tomar(manija="espada" if M.con_arma() else "cadera")
    accion = en_curso()[1]
    if accion:
        bpy.context.scene.golpes.clip = clip_de(accion)      # el buscador dice lo que se ve
    return None


corregir_animaciones.register()
al_dia.poner_al_dia(M.rig())


@bpy.app.handlers.persistent
def al_abrir(*_):
    """También con Archivo > Abrir: cada archivo guarda su propia vista, y puede traer las manijas apagadas."""
    if M.rig():
        al_dia.poner_al_dia(M.rig())
        bpy.app.timers.register(ordenar_vista, first_interval=.5)


if not bpy.app.background:
    bpy.app.handlers.load_post.append(al_abrir)
    bpy.app.timers.register(ordenar_vista, first_interval=.5)
