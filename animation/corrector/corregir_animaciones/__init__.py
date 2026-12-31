"""Corregir animaciones con quince manijas y pocas poses. En la vista 3D: tecla N, pestaña «Corregir». Uso: `corrector/LEEME.md`.

`motor/` hace el trabajo y no sabe de botones. `interfaz/` es lo que se ve, y sólo llama a `motor/`.
"""
import bpy

from .interfaz import atajos, botones_clip, botones_manijas, botones_poses, paneles, propiedades, selector
from .motor import camara_lenta

MODULOS = (propiedades, botones_clip, botones_poses, botones_manijas, selector, paneles, atajos)


def register():
    for modulo in MODULOS:
        for clase in getattr(modulo, "CLASES", ()):
            bpy.utils.register_class(clase)
        getattr(modulo, "registrar", lambda: None)()


def unregister():
    camara_lenta.parar()
    for modulo in reversed(MODULOS):
        getattr(modulo, "quitar", lambda: None)()
        for clase in reversed(getattr(modulo, "CLASES", ())):
            bpy.utils.unregister_class(clase)
