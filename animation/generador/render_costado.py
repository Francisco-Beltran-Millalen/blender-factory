"""Tira de cuadros de un clip visto de costado, para revisarlo a ojo.

Importa el GLB exportado (lo mismo que reproduce el juego), sigue a `Root` con una cámara ortográfica a la altura
de las piernas y renderiza los cuadros pedidos; si está ImageMagick (`magick`), los une en una sola imagen.
Así se encontró que en `walk` la pierna de atrás quedaba colgando en el aire después de despegar (11-dic).

    blender -b --python generador/render_costado.py -- <glb> <clip> <cuadros> <carpeta> [lado] [escala] [altura]

`cuadros` va separado por comas (p. ej. 28,30,32,1,2,3,4); `lado` -1 o 1 elige de qué costado mira la cámara;
`escala` es el ancho visible en metros (0,75 enfoca las piernas) y `altura` la del centro de la cámara.
"""
import math
import os
import shutil
import subprocess
import sys

import bpy
from mathutils import Vector


def render(glb, clip, frames, folder, side=-1.0, scale=0.75, height=0.3):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.fps = 60
    bpy.ops.import_scene.gltf(filepath=glb)
    arm = next(o for o in bpy.data.objects if o.type == "ARMATURE")
    action = next(a for a in bpy.data.actions if a.name == clip or a.name.startswith(clip + "-loop") or a.name.startswith(clip))
    arm.animation_data.action = action
    if arm.animation_data.action_slot is None:
        arm.animation_data.action_slot = action.slots[0]
    lens = bpy.data.cameras.new("costado")
    lens.type = "ORTHO"
    lens.ortho_scale = scale
    camera = bpy.data.objects.new("costado", lens)
    scene.collection.objects.link(camera)
    scene.camera = camera
    bpy.ops.mesh.primitive_plane_add(size=20)
    scene.render.engine = "BLENDER_WORKBENCH"
    scene.display.shading.light = "STUDIO"
    scene.render.resolution_x, scene.render.resolution_y = 360, 420
    os.makedirs(folder, exist_ok=True)
    paths = []
    for frame in frames:
        scene.frame_set(frame)
        root = arm.matrix_world @ arm.pose.bones["Root"].head
        camera.location = Vector((side * 3.0, root.y, height))
        camera.rotation_euler = (math.radians(90), 0.0, math.radians(90 if side > 0 else -90))
        scene.render.filepath = os.path.join(folder, "%s_%02d.png" % (clip, frame))
        bpy.ops.render.render(write_still=True)
        paths.append(scene.render.filepath)
    strip = os.path.join(folder, clip + "_tira.png")
    if shutil.which("magick"):
        subprocess.run(["magick", *paths, "+append", strip], check=True)
    return strip


if "--" in sys.argv:
    args = sys.argv[sys.argv.index("--") + 1:]
    extra = [float(a) for a in args[4:7]]
    print("TIRA", render(args[0], args[1], [int(f) for f in args[2].split(",")], args[3], *extra))
