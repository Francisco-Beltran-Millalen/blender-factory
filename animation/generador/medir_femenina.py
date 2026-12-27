"""Mide marchas de referencia en 8 direcciones, para saber qué cambia entre la versión femenina y la masculina de un mismo animador.

    blender -b --factory-startup --python generador/medir_femenina.py -- salida.json F|M

Los clips de Kevin Iglesias sólo se miden (ver `referencias/README.md`): de acá salen amplitudes, fases y ángulos medios, no curvas.
Largos en alturas de cadera, ángulos en grados. La fase 0 es cuando pisa el pie izquierdo. Ejes: X a la izquierda, -Y al frente.
De cada curva: `med` la media, `a1` y `f1` la amplitud y la fase del máximo una vez por ciclo, `a2` y `f2` lo mismo dos veces por ciclo.
"""
import json
import math
import os
import sys

import bpy
import numpy as np

BASE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "referencias", "Kevin Iglesias Human Animations 2.0 FREE", "Animations")
DIRES = ["Forward", "ForwardLeft", "Left", "BackwardLeft", "Backward", "BackwardRight", "Right", "ForwardRight"]
N = 64
salida, sexo = sys.argv[sys.argv.index("--") + 1:]


def clips():
    lado = "Female" if sexo == "F" else "Male"
    for marcha in ("Walk", "Run"):
        for d in DIRES:
            yield marcha + d, os.path.join(BASE, lado, "Movement", marcha, "RootMotion", "Human%s@%s01_%s [RM].fbx" % (sexo, marcha, d))
    for d in ("Left", "ForwardLeft", "BackwardLeft"):
        yield "Strafe" + d, os.path.join(BASE, lado, "Movement", "Strafe", "StrafeRun", "Human%s@StrafeRun01_%s.fbx" % (sexo, d))


def armonicos(v):
    c = np.fft.rfft(v) / len(v)
    r = {"med": c[0].real}
    for k in (1, 2):
        r["a%d" % k] = 2 * abs(c[k])
        r["f%d" % k] = float((-np.angle(c[k]) / (2 * math.pi * k)) % (1 / k))
    return {k: round(float(x), 3) for k, x in r.items()}


def euler(D):
    """Giro (izquierda +), ladeo (hacia la izquierda +: el costado izquierdo baja) e inclinación (adelante +), en ese orden."""
    f, u = D @ np.array([0, -1.0, 0]), D @ np.array([0, 0, 1.0])
    l = D @ np.array([1.0, 0, 0])
    giro = math.degrees(math.atan2(l[1], l[0]))
    ladeo = math.degrees(math.asin(np.clip(-l[2], -1, 1)))
    c = math.radians(giro)
    frente = np.array([math.sin(c), -math.cos(c), 0])
    return giro, ladeo, math.degrees(math.atan2(u @ frente, u[2]))


todo = {}
for nombre, ruta in clips():
    if not os.path.exists(ruta):
        print("FALTA", ruta)
        continue
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=ruta)
    e, rig = bpy.context.scene, next(o for o in bpy.data.objects if o.type == "ARMATURE")
    a = rig.animation_data.action
    ini, fin = a.frame_range
    huesos = ["B-hips", "B-chest", "B-head"] + ["B-%s.%s" % (h, l) for h in ("shoulder", "upperArm", "forearm", "hand", "thigh", "shin", "foot", "toe") for l in "LR"]
    M = {h: [] for h in huesos + ["B-root"]}
    for i in range(N + 1):
        t = ini + (fin - ini) * i / N
        e.frame_set(int(t), subframe=t - int(t))
        for h in M:
            M[h].append(np.array(rig.matrix_world @ rig.pose.bones[h].matrix))
    M = {h: np.array(v) for h, v in M.items()}
    W = np.array(rig.matrix_world)
    # la pose de reposo de estos FBX viene acostada (arriba es -Y y el frente -Z): se para antes de comparar
    W = np.array([[1, 0, 0, 0], [0, 0, 1, 0], [0, -1, 0, 0], [0, 0, 0, 1.0]]) @ W
    reposo = {h: (W @ np.array(rig.data.bones[h].matrix_local))[:3, :3] for h in M}
    cabeza0 = {h: (W @ np.array(rig.data.bones[h].matrix_local))[:3, 3] for h in M}
    norm = lambda R: R / np.linalg.norm(R, axis=0)
    alto = (cabeza0["B-thigh.L"][2] + cabeza0["B-thigh.R"][2]) / 2
    G = {h: [norm(m[:3, :3]) @ norm(reposo[h]).T for m in M[h]] for h in ("B-hips", "B-chest", "B-head")}
    P = {h: M[h][:, :3, 3] / alto for h in M}
    avance = P["B-root"][-1] - P["B-root"][0]
    seg = (fin - ini) / e.render.fps * e.render.fps_base
    cuerpo = P["B-root"]
    # pisa: la base de los dedos o el tobillo cerca de su altura de reposo, y quieto en el mundo
    zt, zf = cabeza0["B-toe.L"][2] / alto, cabeza0["B-foot.L"][2] / alto
    apoyo = {}
    for l in "LR":
        baja = np.minimum(P["B-toe." + l][:N, 2] - P["B-toe." + l][:N, 2].min(), P["B-foot." + l][:N, 2] - P["B-foot." + l][:N, 2].min()) < 0.02
        apoyo[l] = baja
    sube = [i for i in range(N) if apoyo["L"][i] and not apoyo["L"][i - 1]]
    cero = sube[0] if sube else 0
    gira = lambda v: np.roll(np.asarray(v, float)[:N], -cero)
    r = dict(segundos=round(seg, 3), avance=[round(float(x), 3) for x in avance], altura=round(float(alto), 3),
             apoyo={l: round(float(apoyo[l].mean()), 3) for l in "LR"}, pisa_R=round((next((i for i in range(N) if apoyo["R"][i] and not apoyo["R"][i - 1]), 0) - cero) / N % 1, 3))
    c = {}
    for h, corto in (("B-hips", "cadera"), ("B-chest", "pecho"), ("B-head", "cabeza")):
        E = np.array([euler(g) for g in G[h]])
        for j, q in enumerate(("giro", "ladeo", "inclina")):
            c[corto + "_" + q] = armonicos(gira(np.degrees(np.unwrap(np.radians(E[:N, j])))))
    centro = (P["B-thigh.L"] + P["B-thigh.R"]) / 2 - cuerpo
    c["cadera_lado"], c["cadera_frente"], c["cadera_alto"] = armonicos(gira(centro[:, 0])), armonicos(gira(-centro[:, 1])), armonicos(gira(centro[:, 2]))
    for l in "LR":
        s = 1 if l == "L" else -1
        Dh = [norm(m[:3, :3]) @ norm(reposo["B-chest"]).T for m in M["B-chest"]]
        v = np.array([d.T @ x for d, x in zip(Dh, P["B-forearm." + l] - P["B-upperArm." + l])])
        c["brazo_%s_frente" % l] = armonicos(gira(np.degrees(np.arctan2(-v[:, 1], -v[:, 2]))))
        c["brazo_%s_afuera" % l] = armonicos(gira(np.degrees(np.arctan2(s * v[:, 0], np.hypot(v[:, 1], v[:, 2])))))
        w = P["B-hand." + l] - P["B-forearm." + l]
        x = P["B-forearm." + l] - P["B-upperArm." + l]
        cs = (w * x).sum(1) / np.linalg.norm(w, axis=1) / np.linalg.norm(x, axis=1)
        c["codo_%s" % l] = armonicos(gira(np.degrees(np.arccos(np.clip(cs, -1, 1)))))
        x, w = P["B-shin." + l] - P["B-thigh." + l], P["B-foot." + l] - P["B-shin." + l]
        cs = (w * x).sum(1) / np.linalg.norm(w, axis=1) / np.linalg.norm(x, axis=1)
        rod = gira(np.degrees(np.arccos(np.clip(cs, -1, 1))))
        c["rodilla_" + l] = armonicos(rod)
        r["rodilla_%s_curva" % l] = [round(float(z)) for z in rod[::4]]
        pie = P["B-toe." + l] - cuerpo
        c["pie_%s_lado" % l], c["pie_%s_frente" % l] = armonicos(gira(pie[:, 0])), armonicos(gira(-pie[:, 1]))
        r["pie_%s_apoyado" % l] = [round(float(z), 3) for z in (pie[:N, 0][apoyo[l]].mean(), -pie[:N, 1][apoyo[l]].mean())]
        dirige = P["B-toe." + l] - P["B-foot." + l]
        r["pie_%s_punta" % l] = round(float(np.degrees(np.arctan2(dirige[:N, 0][apoyo[l]].mean() , -dirige[:N, 1][apoyo[l]].mean()))), 1)
    r["curvas"] = c
    todo[nombre] = r
with open(salida, "w", encoding="utf-8") as fh:
    json.dump(todo, fh, indent=1, ensure_ascii=False)
print("MEDIDOS", len(todo))
