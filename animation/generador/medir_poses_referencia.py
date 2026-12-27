"""Mide las poses clave de caminar en la referencia y las guarda para `poses.py`.

    blender -b --python generador/medir_poses_referencia.py -- personajes/goblin/poses_walk.json

De cada pierna del `Walk_Loop` de Quaternius (UAL1_Standard_RM.glb, en referencias/) se mide el ángulo
de muslo, pierna, pie y dedos en el plano de avance, contra su propia postura de reposo. Un ángulo no
depende de las proporciones: una rodilla doblada 35° es igual en un humano que en el goblin, aunque sus
huesos midan distinto. Por eso se toman ángulos y no posiciones.

Se guardan sólo las poses clave (KEYS, fracciones del ciclo desde que pisa el talón izquierdo); lo del
medio lo rellenan curvas suaves en `poses.py`, como hace un animador pose a pose.
"""
import glob
import json
import math
import os
import sys

import bpy

HERE = os.path.dirname(os.path.abspath(__file__))
CLIP = "Walk_Loop"
KEYS = [0.0, 0.1, 0.25, 0.4, 0.5, 0.62, 0.75, 0.9]
PARTS = ("thigh", "shin", "foot", "toe")
BONES = ("thigh_l", "calf_l", "foot_l", "ball_l")
TOE_OFF = 0.625               # el pie izquierdo despega en el cuadro 25 de 40


def main(argv):
    out = argv[argv.index("--") + 1]
    path = glob.glob(os.path.join(HERE, "..", "referencias", "*", "Unreal-Godot", "UAL1_Standard_RM.glb"))[0]
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.render.fps = 30
    bpy.ops.import_scene.gltf(filepath=path)
    arm = [o for o in bpy.data.objects if o.type == "ARMATURE"][0]
    action = next(a for a in bpy.data.actions if a.name == CLIP or a.name.endswith("|" + CLIP) or "|" + CLIP + "|" in a.name)
    arm.animation_data_create()
    arm.animation_data.action = action
    if action.slots:
        arm.animation_data.action_slot = action.slots[0]

    def joint(bone, tail=False):
        pb = arm.pose.bones[bone]
        return arm.matrix_world @ (pb.tail if tail else pb.head)

    def angles():
        points = [joint(b) for b in BONES] + [joint(BONES[-1], True)]
        return [math.degrees(math.atan2(-(b - a).y, -(b - a).z)) for a, b in zip(points, points[1:])]

    arm.data.pose_position = "REST"
    bpy.context.view_layer.update()
    rest = angles()
    arm.data.pose_position = "POSE"
    bpy.context.view_layer.update()
    start, end = (int(round(v)) for v in action.frame_range)
    n = end - start
    rows = []
    for f in range(start, end + 1):
        bpy.context.scene.frame_set(f)
        rows.append([a - r for a, r in zip(angles(), rest)])

    def at(p):
        x = p * n
        i = min(int(x), n - 1)
        return [a + (b - a) * (x - i) for a, b in zip(rows[i], rows[i + 1])]

    keys = [at(p) for p in KEYS]
    data = {
        "source": "Walk_Loop de Quaternius (UAL1_Standard_RM.glb), medido por generador/medir_poses_referencia.py",
        "note": "grados contra la postura de reposo, en el plano de avance; + = la punta del hueso hacia adelante",
        "frames_measured": n, "toe_off": TOE_OFF, "phases": KEYS,
        "left": {part: [round(k[i], 2) for k in keys] for i, part in enumerate(PARTS)},
    }
    with open(out, "w", encoding="utf-8") as fh:
        json.dump(data, fh, indent=2, ensure_ascii=False)
        fh.write("\n")
    print("POSES", json.dumps(data["left"]))


if __name__ == "__main__":
    main(sys.argv)
