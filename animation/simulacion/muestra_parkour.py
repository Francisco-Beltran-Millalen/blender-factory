"""Arma `work/parkour_muestra.blend`: el repertorio entero en fila, con sus obstáculos y una cámara que sigue al goblin.

    blender -b simulacion/work/parkour.blend --python simulacion/muestra_parkour.py      después de `montar_parkour.py`

Hay una marca en la línea de tiempo al comienzo de cada movimiento.
"""
import json
import os

import bpy
from mathutils import Vector

AQUI = os.path.dirname(os.path.dirname(bpy.data.filepath)) if "work" in bpy.data.filepath else os.path.dirname(bpy.data.filepath)
REPERTORIO = os.environ.get("REPERTORIO", "parkour")
TABLA = os.path.join(os.path.dirname(AQUI), "personajes", "goblin", "export", "goblin_%s.json" % REPERTORIO)
PAUSA = 20
LEJOS = Vector((4.6, -0.6, 0.55))      # de la cadera a la cámara
LEJOS_PARED = Vector((-3.6, 2.6, 0.7))  # con una pared de costado: desde el lado libre y un poco atrás

escena = bpy.context.scene
rig = bpy.data.objects["GoblinRig"]
rig.animation_data.action = None
for pista in list(rig.animation_data.nla_tracks):
    pista.mute = True
fila = rig.animation_data.nla_tracks.new()
fila.name = "MUESTRA"
clips = json.load(open(TABLA, encoding="utf-8"))["clips"]
gris = bpy.data.materials.new("Obstáculo")
gris.diffuse_color = (0.45, 0.5, 0.6, 1)
bpy.ops.mesh.primitive_plane_add(size=60, location=(0, -5, 0))
bpy.context.object.name = "Suelo"
cuadro = 1
trozos = []
for nombre, c in clips.items():
    if nombre.endswith("-r") or "enter" not in c:
        continue
    accion = bpy.data.actions[nombre]
    tira = fila.strips.new(nombre, cuadro, accion)
    tira.extrapolation = "HOLD_FORWARD"
    fin = int(tira.frame_end)
    escena.timeline_markers.new(nombre, frame=cuadro)
    for o in c["obstacles"]:
        a, b = (Vector((p[0], -p[2], p[1])) for p in (o["from"], o["to"]))
        bpy.ops.mesh.primitive_cube_add(size=1, location=(a + b) / 2)
        caja = bpy.context.object
        caja.name = "caja " + nombre
        caja.scale = [abs(b[i] - a[i]) for i in range(3)]
        caja.data.materials.append(gris)
        for f, oculta in ((0, True), (cuadro, False), (fin + PAUSA, True)):
            caja.hide_viewport = caja.hide_render = oculta
            caja.keyframe_insert("hide_viewport", frame=f)
            caja.keyframe_insert("hide_render", frame=f)
    de_costado = any(min(o["from"][0], o["to"][0]) > 0.2 for o in c["obstacles"])
    trozos.append((cuadro, fin + PAUSA - 1, LEJOS_PARED if de_costado else LEJOS))
    cuadro = fin + PAUSA
escena.frame_start, escena.frame_end = 1, cuadro - 1

camara = bpy.data.objects.new("Cámara", bpy.data.cameras.new("Cámara"))
escena.collection.objects.link(camara)
camara.data.lens = 38
escena.camera = camara
lugares = []
for f in range(1, cuadro):
    escena.frame_set(f)
    p = (rig.matrix_world @ rig.pose.bones["Root"].matrix).translation
    lugares.append(Vector((0, p.y, 0.75 + 0.6 * p.z)))
for desde, hasta, lejos in trozos:
    camara.rotation_euler = (-lejos + Vector((0, -0.4, 0))).to_track_quat("-Z", "Y").to_euler()
    for f in (desde, hasta):
        camara.keyframe_insert("rotation_euler", frame=f)
    for f in [*range(desde, hasta, 4), hasta]:
        cerca = lugares[max(desde, f - 4) - 1:min(hasta, f + 4)]
        camara.location = sum(cerca, Vector()) / len(cerca) + lejos
        camara.keyframe_insert("location", frame=f)
escena.frame_set(1)
for ventana in bpy.data.screens:
    for area in ventana.areas:
        if area.type == "VIEW_3D":
            area.spaces[0].region_3d.view_perspective = "CAMERA"
            area.spaces[0].shading.color_type = "MATERIAL"
for o in bpy.data.objects:
    if o.name in ("GoblinRig", "GoblinControl", "GoblinMetarig"):
        o.hide_set(True)
    o.select_set(False)
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(AQUI, "work", REPERTORIO + "_muestra.blend"))
print("MUESTRA", len(fila.strips), "movimientos,", round(cuadro / 60, 1), "s")
