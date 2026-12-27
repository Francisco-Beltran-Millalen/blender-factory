"""Comprueba el rig de control: en reposo no deforma nada, y los controles mueven el esqueleto del juego.

    blender -b personajes/goblin/goblin_v12.blend --python rig/probar_rig_control.py

No guarda nada.
"""
import json
import os

import bpy
from mathutils import Vector

with open(os.path.join(os.path.dirname(bpy.data.filepath), "personaje.json"), encoding="utf-8") as fh:
    character = json.load(fh)
game = bpy.data.objects[character["rig"]]
control = bpy.data.objects[character["rig"].removesuffix("Rig") + "Control"]
mesh = next(o for o in bpy.data.objects if o.type == "MESH" and o.parent == game)
view = bpy.context.view_layer


def refresh():
    view.update()
    bpy.context.scene.frame_set(bpy.context.scene.frame_current)
    view.update()


def head(name):
    return (game.matrix_world @ game.pose.bones[name].matrix).translation.copy()


def worst_rest_error():
    worst, where = 0.0, ""
    for bone in game.data.bones:
        posed = game.pose.bones[bone.name].matrix
        for row in range(3):
            for col in range(4):
                error = abs(posed[row][col] - bone.matrix_local[row][col])
                if error > worst:
                    worst, where = error, bone.name
    return worst, where


def vertices():
    evaluated = mesh.evaluated_get(bpy.context.evaluated_depsgraph_get())
    return [evaluated.matrix_world @ v.co for v in evaluated.data.vertices]


# sin animación: sólo el rig de control
game.animation_data.action = None
for pb in game.pose.bones:
    pb.location, pb.rotation_quaternion, pb.scale = (0, 0, 0), (1, 0, 0, 0), (1, 1, 1)
game["seguir_rig_de_control"] = 0
refresh()
before = vertices()
game["seguir_rig_de_control"] = 1
game.update_tag()
refresh()
after = vertices()
error, where = worst_rest_error()
moved = max((a - b).length for a, b in zip(before, after))
print("PRUEBA reposo: mayor diferencia de hueso %.6f (%s); la malla se mueve como mucho %.6f m" % (error, where, moved))

controls = control.pose.bones
rest_foot, rest_other, rest_hips, rest_hand = head("LeftFoot"), head("RightFoot"), head("Hips"), head("LeftHand")

m = controls["foot_ik.L"].matrix.copy()
m.translation = m.translation + Vector((0.0, -0.10, 0.08))    # 10 cm adelante (-Y) y 8 arriba
controls["foot_ik.L"].matrix = m
refresh()
print("PRUEBA pie: el control sube 8 cm y avanza 10 -> el tobillo del juego se mueve %s; el otro pie %s" % (
    [round(v, 3) for v in head("LeftFoot") - rest_foot], [round(v, 3) for v in head("RightFoot") - rest_other]))
controls["foot_ik.L"].location = (0, 0, 0)

m = controls["torso"].matrix.copy()
m.translation = m.translation + Vector((0.0, 0.0, -0.06))
controls["torso"].matrix = m
refresh()
print("PRUEBA torso: baja 6 cm -> la cadera del juego se mueve %s; el tobillo %s (debe quedar en su sitio)" % (
    [round(v, 3) for v in head("Hips") - rest_hips], [round(v, 3) for v in head("LeftFoot") - rest_foot]))
controls["torso"].location = (0, 0, 0)
refresh()
error, where = worst_rest_error()
print("PRUEBA vuelta al reposo: mayor diferencia de hueso %.6f (%s)" % (error, where))
print("PRUEBA propiedades de los controles:", {b.name: sorted(b.keys()) for b in controls if len(b.keys()) and not b.name.startswith(("MCH", "ORG", "DEF"))})
