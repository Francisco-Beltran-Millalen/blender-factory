"""Saca las armas de `goblin.glb` a `armas.json`: su malla y su mango, en ejes que valen para cualquier mano.

    blender -b --factory-startup --python retarget/armas.py

Los ejes son los de la mano (dedos, pulgar, palma; la palma de la izquierda y la de la derecha miran al mismo lado), con el origen en
medio del mango. `eje` va hacia la punta. Las medidas son las del goblin; quien la lleva la agranda con su brazo.
"""
import json
import os
import tomllib

import bpy
import numpy as np

AQUI = os.path.dirname(os.path.abspath(__file__))
MANO = {"Espada2H": ("sword-2h", "Right"), "Espada1H": ("sword-1h", "Right"), "Escudo": ("shield", "Left"), "Arco": ("bow", "Left")}


def main():
    with open(os.path.join(AQUI, "cuerpos.toml"), "rb") as fh:
        d = tomllib.load(fh)["goblin"]
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=os.path.join(AQUI, "..", "personajes", "goblin", "export", "goblin.glb"))
    rig = next(o for o in bpy.data.objects if o.type == "ARMATURE")
    rig.data.pose_position = "REST"
    bpy.context.view_layer.update()
    armas = {}
    for objeto, (nombre, lado) in MANO.items():
        o, s = bpy.data.objects[objeto], np.array([1.0 if lado == "Left" else -1.0, 1, 1])
        x = np.array(d["palma"]) * s - np.array(d["muneca"]) * s
        x /= np.linalg.norm(x)
        y = np.array(d["pulgar"]) * s - np.array(d["muneca"]) * s
        y -= x * (y @ x)
        y /= np.linalg.norm(y)
        F = np.column_stack([x, y, np.cross(x, y) * s[0]])
        M = np.array(o.matrix_world)
        V = np.array([(M @ np.append(v.co, 1))[:3] - M[:3, 3] for v in o.data.vertices]) @ F
        eje = F.T @ (M[:3, 1] / np.linalg.norm(M[:3, 1]))
        # el importador reparte los vértices por cara: se juntan los que están en el mismo sitio
        unicos, indice = np.unique(V.round(5), axis=0, return_inverse=True)
        caras = [[int(indice[v]) for v in p.vertices] for p in o.data.polygons]
        caras = [c for c in caras if len(set(c)) == len(c)]
        armas[nombre] = {"hand": lado, "eje": eje.round(4).tolist(), "vertices": unicos.tolist(), "caras": caras,
                         "color": [round(c, 3) for c in (o.data.materials[0].diffuse_color if o.data.materials else (.5, .5, .5, 1))]}
        if nombre == "shield":     # sólo era la placa: un mango con dos soportes
            placa, n = unicos[:, 0].min() + 0.004, np.cross(eje, [1.0, 0, 0])
            for a, b, r, u, v in [(-eje * 0.07, eje * 0.07, 0.011, np.array([1.0, 0, 0]), n)] + [
                    (eje * t, eje * t + [placa, 0, 0], 0.009, eje, n) for t in (-0.064, 0.064)]:
                k = len(unicos)
                unicos = np.vstack([unicos, [p + (u * i + v * j) * r for p in (a, b) for i, j in ((-1, -1), (1, -1), (1, 1), (-1, 1))]])
                caras += [[k + i for i in c] for c in ([0, 1, 2, 3], [4, 7, 6, 5], [0, 4, 5, 1], [1, 5, 6, 2], [2, 6, 7, 3], [3, 7, 4, 0])]
            armas[nombre].update(vertices=unicos.tolist())
        h = (unicos @ eje)
        print("ARMA", nombre, lado, "eje", eje.round(2), "de", h.min().round(3), "a", h.max().round(3), len(unicos), "vértices", len(caras), "caras")
        for z in (-0.08, -0.04, 0.0, 0.04, 0.08):
            c = [unicos[a] + (unicos[b] - unicos[a]) * (z - h[a]) / (h[b] - h[a]) for f in caras for a, b in zip(f, f[1:] + f[:1]) if (h[a] - z) * (h[b] - z) < 0]
            if c:
                c = np.array(c) - eje * z
                print("   corte a %.2f:" % z, c.min(0).round(3), c.max(0).round(3))
    with open(os.path.join(AQUI, "armas.json"), "w", encoding="utf-8") as fh:
        json.dump(armas, fh)


main()
