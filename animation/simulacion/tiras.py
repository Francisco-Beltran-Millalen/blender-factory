"""Tiras de imágenes para juzgar movimientos sin abrir Blender: doce cuadros de frente, de costado y en tres cuartos.

    blender --gpu-backend opengl -b simulacion/work/magia.blend --python simulacion/tiras.py -- carpeta [clips]

Deja una imagen por cuadro (`clip_vista_00.png`); se juntan con `montage`. El cuadro de cada marcador siempre sale.
"""
import json
import os
import sys

import bpy
from mathutils import Vector

VISTAS = {"f": Vector((0.0, -3.6, 0.35)), "l": Vector((-3.6, 0.0, 0.25)), "q": Vector((-2.3, -2.7, 0.8))}
CUADROS = 12
argumentos = sys.argv[sys.argv.index("--") + 1:]
salida, pedidos = argumentos[0], argumentos[1:]
os.makedirs(salida, exist_ok=True)
escena, rig = bpy.context.scene, bpy.data.objects["GoblinRig"]
nombre = os.path.basename(bpy.data.filepath)[:-6]
raiz = os.path.dirname(os.path.dirname(os.path.dirname(bpy.data.filepath)))
tabla = json.load(open(os.path.join(raiz, "personajes", "goblin", "export", "goblin_%s.json" % nombre), encoding="utf-8"))["clips"]
escena.render.engine = "BLENDER_WORKBENCH"
escena.render.resolution_x = escena.render.resolution_y = 260
escena.render.image_settings.file_format = "PNG"
for o in escena.objects:
    if o.type == "MESH" and o.name != "Goblin":
        o.hide_render = True
bpy.ops.mesh.primitive_plane_add(size=30, location=(0.0, 0.0, 0.0))
camara = bpy.data.objects.new("tiras", bpy.data.cameras.new("tiras"))
escena.collection.objects.link(camara)
escena.camera, camara.data.lens = camara, 62
rig.animation_data.action = None
for pista in rig.animation_data.nla_tracks:
    pista.mute = True
for pista in rig.animation_data.nla_tracks:
    clip = pista.name
    if (pedidos and clip not in pedidos) or (not pedidos and clip.removesuffix("-loop").endswith("-r")):
        continue
    pista.mute = False
    tira = pista.strips[0]
    a, b = int(tira.frame_start), int(tira.frame_end)
    cuadros = {round(a + (b - a) * k / (CUADROS - 1)) for k in range(CUADROS)}
    for marca in tabla.get(clip.removesuffix("-loop"), {}).get("markers", {}).values():     # el más cercano se corre al marcador
        cerca = min(cuadros, key=lambda f: abs(f - a - marca))
        cuadros = cuadros - {cerca} | {a + marca}
    for k, f in enumerate(sorted(cuadros)):
        escena.frame_set(f)
        p = (rig.matrix_world @ rig.pose.bones["Root"].matrix).translation + Vector((0, 0, 0.72))
        for v, d in VISTAS.items():
            camara.location = p + d
            camara.rotation_euler = (-d).to_track_quat("-Z", "Y").to_euler()
            escena.render.filepath = os.path.join(salida, "%s_%s_%02d.png" % (clip, v, k))
            bpy.ops.render.render(write_still=True)
    pista.mute = True
print("TIRAS", salida)
