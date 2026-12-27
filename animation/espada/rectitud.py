"""Qué tan recta sale una estocada: blender -b x.blend --python espada/rectitud.py -- marca...

`viaja`: lo que avanza la punta desde que arranca hasta el impacto. `tuerce`: cuánto se aparta la hoja de la dirección en que viaja.
"""
import sys

import bpy
import numpy as np

rig, e = bpy.data.objects["HumanRig"], bpy.context.scene
marcas = sys.argv[sys.argv.index("--") + 1:]
for m in e.timeline_markers:
    if m.name not in marcas:
        continue
    P, D = [], []
    for f in range(m.frame - 13, m.frame + 9):
        e.frame_set(f)
        M = rig.pose.bones["Weapon"].matrix
        d = np.array(M.col[1][:3])
        P.append(np.array(M.translation) + d * 1.05)
        D.append(d)
    P, D = np.array(P), np.array(D)
    v = np.diff(P, axis=0)
    r = np.linalg.norm(v, axis=1)
    rapido = np.flatnonzero(r[:14] > .35 * r[:14].max())
    ang = [np.degrees(np.arccos(np.clip(v[i] @ D[i] / r[i], -1, 1))) for i in rapido]
    viaje = P[13] - P[0]
    print("RECTA %-20s viaja %.2f m, máxima %.1f m/s; tuerce %.0f° de media, %.0f° máx.; hoja cambia %.0f°; altura de la punta %.2f m; se corre de lado %.0f cm" % (
        m.name, -viaje[1], r.max() * 60, np.mean(ang), max(ang), max(np.degrees(np.arccos(np.clip(D[:14] @ D[13], -1, 1)))), P[13][2], 100 * np.ptp(P[:14, 0])))
