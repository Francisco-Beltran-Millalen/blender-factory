"""Cuánto se abren los brazos: blender -b x.blend --python espada/apertura.py

`sube`: ángulo del brazo con el tronco (0 pegado al costado, 90 a la altura del hombro). `codo`: 180 es el brazo estirado.
`lejos`: del codo al eje del tronco, en cm. `alto`: del codo respecto a su hombro, en cm (positivo, por encima).
"""
import bpy
import numpy as np

rig, e = bpy.data.objects["HumanRig"], bpy.context.scene
filas = []
for f in range(e.frame_end + 1):
    e.frame_set(f)
    p = {b.name: np.array(b.matrix.translation) for b in rig.pose.bones}
    medio = (p["LeftUpperArm"] + p["RightUpperArm"]) / 2
    tronco = p["Hips"] - medio
    tronco /= np.linalg.norm(tronco)
    fila = []
    for l in ("Left", "Right"):
        S, C, M = p[l + "UpperArm"], p[l + "LowerArm"], p[l + "Hand"]
        u, a = (C - S) / np.linalg.norm(C - S), (M - C) / np.linalg.norm(M - C)
        r = C - medio
        fila += [np.degrees(np.arccos(np.clip(u @ tronco, -1, 1))), 180 - np.degrees(np.arccos(np.clip(u @ a, -1, 1))),
                 100 * np.linalg.norm(r - tronco * (r @ tronco)), 100 * (C - S)[2]]
    filas.append(fila)
filas = np.array(filas)
print("APERTURA             izq: sube codo lejos alto | der: sube codo lejos alto")
for m in sorted(e.timeline_markers, key=lambda m: m.frame):
    for nombre, d in (("prepara", -14), ("sale", -5), ("impacto", 0), ("arriba", 6)):
        v = filas[min(max(m.frame + d, 0), len(filas) - 1)]
        print("APERTURA %-15s %-8s %4.0f %4.0f %4.0f %4.0f  |  %4.0f %4.0f %4.0f %4.0f" % (m.name, nombre, *v))
print("APERTURA media", filas.mean(0).round())
