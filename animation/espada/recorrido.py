"""Cuánto viaja la punta y qué tan rápido, para comparar versiones: blender -b x.blend --python espada/recorrido.py"""
import bpy
import numpy as np

rig, e = bpy.data.objects["HumanRig"], bpy.context.scene
punta, hoja, cadera = [], [], []
for f in range(e.frame_end + 1):
    e.frame_set(f)
    m = rig.pose.bones["Weapon"].matrix
    d = np.array(m.col[1][:3])
    hoja.append(d)
    punta.append(np.array(m.translation) + d * 1.05)
    cadera.append(rig.pose.bones["Hips"].matrix.translation.z)
paso = np.linalg.norm(np.diff(punta, axis=0), axis=1)
gira = np.degrees(np.arccos(np.clip(np.sum(np.array(hoja[1:]) * hoja[:-1], axis=1), -1, 1)))
for m in e.timeline_markers:
    a, b = max(0, m.frame - 15), min(len(paso), m.frame + 15)
    print("RECORRIDO %-9s punta %.1f m, hoja %4.0f°, máxima %.0f m/s; cadera %.2f a %.2f" % (
        m.name, paso[a:b].sum(), gira[a:b].sum(), paso[a:b].max() * 60, min(cadera[a:b]), max(cadera[a:b])))
