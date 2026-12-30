"""Monta el lagarto sobre el esqueleto del goblin, con sus huesos de ayuda, le suma la cola y le da los pesos.

    blender -b --factory-startup --python rig/montar_lagarto.py

Lee `personajes/lagarto/esqueleto.toml` y escribe `personajes/lagarto/lagarto_cuerpo.blend`: esqueleto y malla con pesos, sin clips.
Usa las piezas de `montar_raza.py`; la diferencia es que el modelo es una sola malla editable (`models/races/lizard.blend`, media con espejo), con el
atributo `origin` que dice de qué parte viene cada vértice: 0 cuerpo, 1 brazo, 2 cabeza, 3 ojos, 4 cresta, 5 orejas, 6 garras.
Las manos son un solo hueso: tiene cuatro dedos y `manos.py` espera cinco.
"""
import os
import sys
import tomllib

import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import montar_raza as R  # noqa: E402

PARTES_BRAZO = ("UpperArm", "LowerArm", "Hand")


def distancia(p, a, b):
    d = b - a
    t = np.clip((p - a) @ d / (d @ d), 0.0, 1.0)
    return np.linalg.norm(p - a - t * d)


def parte_de(p, origen, mio):
    """En qué pedazo del cuerpo está un vértice: de ahí salen los huesos del goblin que puede copiar."""
    lado = "Left" if p[0] >= 0 else "Right"
    if origen == 2:
        return "Head", ""
    if origen == 1:
        cual = min(PARTES_BRAZO, key=lambda h: distancia(p, mio.p[lado + h], mio.punta(lado + h)))
        return cual, lado[0]
    z = p[2]
    if z > mio.p["Neck"][2]:
        return "Head", ""
    if z < 0.17:
        return "Foot", lado[0]
    if z < mio.p["LeftLowerLeg"][2] and abs(p[0]) > 0.08:
        return "LowerLeg", lado[0]
    if z < mio.p["LeftUpperLeg"][2] - 0.02 and abs(p[0]) > 0.03:
        return "UpperLeg", lado[0]
    return ("Hips", "") if z < 0.98 else ("Chest", "")


def cadena_cola(rig, puntos):
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode="EDIT")
    padre, nombres = rig.data.edit_bones["Hips"], []
    for k, (a, b) in enumerate(zip(puntos, puntos[1:]), 1):
        h = rig.data.edit_bones.new("Tail%d" % k)
        h.head, h.tail, h.parent = (0.0, a[0], a[1]), (0.0, b[0], b[1]), padre
        h.align_roll(Vector((1, 0, 0)).cross(h.tail - h.head))
        padre = h
        nombres.append(h.name)
    bpy.ops.object.mode_set(mode="OBJECT")
    return nombres


def pesar_cola(P, pesos, puntos, nombres):
    """Lo que está detrás del cuerpo se reparte a lo largo de la cadena; en la raíz se mezcla con lo que ya traía."""
    linea = np.array([(0.0, y, z) for y, z in puntos])
    largos = np.linalg.norm(np.diff(linea, axis=0), axis=1)
    inicio = np.concatenate([[0], np.cumsum(largos)])
    medios = inicio[:-1] + largos / 2
    for i, p in enumerate(P):
        x, y, z = p
        if y < 0.09 or z > 0.99 or abs(x) > 0.13:
            continue
        cuanto = float(R.suave((y - 0.09) / 0.12))
        mejor = None
        for k, (a, b) in enumerate(zip(linea, linea[1:])):
            t = np.clip((p - a) @ (b - a) / ((b - a) @ (b - a)), 0.0, 1.0)
            d = np.linalg.norm(p - a - t * (b - a))
            if mejor is None or d < mejor[0]:
                mejor = d, inicio[k] + t * largos[k]
        s = float(mejor[1])
        k = int(np.clip(np.searchsorted(medios, s) - 1, 0, len(nombres) - 2))
        u = float(np.clip((s - medios[k]) / (medios[k + 1] - medios[k]), 0.0, 1.0))
        r = {h: w * (1 - cuanto) for h, w in pesos[i].items()}
        r[nombres[k]] = r.get(nombres[k], 0.0) + cuanto * (1 - u)
        r[nombres[k + 1]] = r.get(nombres[k + 1], 0.0) + cuanto * u
        pesos[i] = r


def main():
    with open(os.path.join(R.ANIMACION, "personajes", "lagarto", "esqueleto.toml"), "rb") as fh:
        ficha = tomllib.load(fh)
    bpy.ops.wm.open_mainfile(filepath=os.path.join(R.TALLER, ficha["modelo"]), load_ui=False)
    o = bpy.data.objects["Lizard"]
    bpy.context.view_layer.objects.active = o
    for m in list(o.modifiers):       # el modelo se edita como media malla con espejo
        bpy.ops.object.modifier_apply(modifier=m.name)
    rig, goblin = R.traer_goblin()
    bpy.context.view_layer.update()
    suyo, mio = R.medir_goblin(rig), R.Medidas(ficha["articulaciones"])
    crece = mio.p["LeftUpperLeg"][0] / suyo.p["LeftUpperLeg"][0]

    P = np.array([v.co for v in o.data.vertices])
    origen = [a.value for a in o.data.attributes["origin"].data]
    caras = [tuple(f.vertices) for f in o.data.polygons]
    N = R.normal_de(P, caras)
    zona = [parte_de(p, origen[i], mio) if origen[i] < 3 else None for i, p in enumerate(P)]

    # el goblin con las medidas del lagarto
    Pg, Cg, Wg = R.malla(goblin)
    gordo = {}
    for h in ("UpperArm", "LowerArm", "UpperLeg", "LowerLeg"):
        n = "Left" + h
        de = np.array([max(w, key=w.get) == n if w else False for w in Wg])
        mia = np.array([z == (h, "L") for z in zona])
        gordo[h] = R.radios(P, mia, mio, n) / R.radios(Pg, de, suyo, n)
    gordo.update({"Hips": crece, "Spine": crece * 0.95, "Chest": mio.p["LeftUpperArm"][0] / suyo.p["LeftUpperArm"][0], "Neck": 0.7, "Head": 0.7})
    gordo["Shoulder"] = gordo["Chest"]
    for h in ("Hand", "Foot", "Toes"):
        gordo[h] = mio.largo("Left" + h) / suyo.largo("Left" + h) if h != "Toes" else gordo["Foot"]
    print("MONTAR grosor", {k: round(float(v), 2) for k, v in gordo.items()})
    Pd = R.deformar(Pg, Wg, suyo, mio, gordo)
    tri = R.triangulos(Cg)
    dueno = [max((k for i in t for k in Wg[i]), key=lambda k: sum(Wg[i].get(k, 0) for i in t)) for t in tri]
    arboles = {}

    def arbol(parte, lado):
        if (parte, lado) not in arboles:
            largo = {"L": "Left", "R": "Right", "": ""}[lado]
            cual = [i for i, d in enumerate(dueno)
                    if R.partir(d)[1].startswith(R.ZONA[parte]) and (not largo or R.partir(d)[0] in ("", largo))]
            arboles[parte, lado] = BVHTree.FromPolygons([Vector(p) for p in Pd], [tri[i] for i in cual]), cual
        return arboles[parte, lado]

    pesos = []
    for i, p in enumerate(P):
        if zona[i] is None:
            pesos.append({})
            continue
        a, cual = arbol(*zona[i])
        q, t = R.cercano(a, p, N[i], 0.12)
        pesos.append(R.mezcla(Pd, tri[cual[t]], Wg, q))
    vecinos = [set() for _ in P]
    for f in caras:
        for a, b in zip(f, f[1:] + f[:1]):
            vecinos[a].add(b)
            vecinos[b].add(a)
    pesos = R.suavizar(pesos, vecinos, R.SUAVIZA)

    # la cara no se deforma: la cabeza es rígida por encima de la mandíbula
    for i, p in enumerate(P):
        if origen[i] == 2:
            c = float(R.suave((p[2] - 1.43) / 0.05 + (0.5 if p[1] < -0.08 else 0.0)))
            pesos[i] = {k: x * (1 - c) for k, x in pesos[i].items()}
            pesos[i]["Head"] = pesos[i].get("Head", 0.0) + c

    R.mover_articulaciones(rig, suyo, mio, crece)
    cola = cadena_cola(rig, ficha["cola"]["puntos"])
    piel = [i for i in range(len(P)) if origen[i] == 0]
    w = [pesos[i] for i in piel]
    pesar_cola(P[piel], w, ficha["cola"]["puntos"], cola)
    for i, x in zip(piel, w):
        pesos[i] = x

    # lo que no es piel va rígido
    oreja = np.linalg.norm(mio.p["LeftEar2"] - mio.p["LeftEar1"])
    for i, p in enumerate(P):
        lado = "Left" if p[0] >= 0 else "Right"
        if origen[i] in (3, 4):
            pesos[i] = {"Head": 1.0}
        elif origen[i] == 5:
            u = float(R.suave((np.linalg.norm(p - mio.p[lado + "Ear1"]) - oreja * 0.6) / oreja))
            pesos[i] = {lado + "Ear1": 1 - u, lado + "Ear2": u}
        elif origen[i] == 6:
            pesos[i] = {lado + "Toes": 1.0}

    R.poner(o, pesos)
    o.parent = rig
    o.modifiers.new("Armature", "ARMATURE").object = rig
    rig.name = rig.data.name = ficha["rig"]
    bpy.data.objects.remove(goblin)
    for x in list(bpy.data.objects):
        if x not in (o, rig):
            bpy.data.objects.remove(x)
    for a in list(bpy.data.actions):
        bpy.data.actions.remove(a)
    malos = [d.data_path for d in rig.animation_data.drivers if not d.driver.is_valid]
    bpy.data.orphans_purge(do_recursive=True)
    salida = os.path.join(R.ANIMACION, "personajes", "lagarto", "lagarto_cuerpo.blend")
    bpy.ops.wm.save_as_mainfile(filepath=salida, compress=True)
    sin = sum(not v.groups for v in o.data.vertices)
    print("MONTADO", salida, len(rig.data.bones), "huesos,", len(P), "vértices, hasta", max(len(v.groups) for v in o.data.vertices),
          "huesos por vértice, sin peso:", sin, "; reglas rotas:", malos)


main()
