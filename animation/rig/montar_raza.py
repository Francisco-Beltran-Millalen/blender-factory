"""Monta una raza de `models/races` sobre el esqueleto del goblin, con sus huesos de ayuda, y le da los pesos del goblin.

    blender -b --factory-startup --python rig/montar_raza.py -- orca

Lee `personajes/<raza>/esqueleto.toml` y escribe `personajes/<raza>/<raza>_cuerpo.blend`: esqueleto y piezas con pesos, sin clips.
No toca el modelo ni el archivo del goblin.

  1. El esqueleto es el de `goblin_v14.blend`: los mismos nombres, jerarquía, ayudas y reglas. Sólo se mudan las articulaciones.
     Cada miembro conserva sus ejes respecto de la anatomía, así las poses de muestra de las ayudas (`HipProbe`, `ArmUpRef`) sirven igual.
  2. El goblin se deforma hueso por hueso hasta las medidas de la raza, y cada vértice nuevo toma los pesos del punto más cercano.
  3. Los pesos se calculan en la piel entera y soldada, y recién después van a cada pieza: los dos bordes de un corte pesan igual.
  4. El faldón, si hay, cuelga de cuatro huesos nuevos que se apoyan en los muslos (`huesos_del_faldon`).
  5. Los dedos, si la ficha nombra las manos: 15 huesos por mano sacados de la malla (`retarget/manos.py`), y sus poses en `dedos.json`.
  6. La ropa copia la piel que tiene debajo. Hasta 8 huesos por vértice, lo más que admite Godot.
"""
import json
import os
import sys
import tomllib

import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

AQUI = os.path.dirname(os.path.abspath(__file__))
ANIMACION = os.path.dirname(AQUI)
TALLER = os.path.dirname(ANIMACION)
sys.path.insert(0, os.path.join(ANIMACION, "retarget"))
import manos as M  # noqa: E402
from llevar import marco, arco, suave  # noqa: E402

GOBLIN = os.path.join(ANIMACION, "personajes", "goblin", "goblin_v14.blend")
LADOS = {"Left": np.ones(3), "Right": np.array([-1.0, 1.0, 1.0])}
CENTRO = ("Hips", "Spine", "Chest", "Neck", "Head")
PULGAR = np.array([0.240, -0.080, 0.580])      # el del goblin, como en `cuerpos.toml`
SIGUE = {"Hips": "Spine", "Spine": "Chest", "Chest": "Neck", "Neck": "Head", "Shoulder": "UpperArm", "UpperArm": "LowerArm", "LowerArm": "Hand",
         "UpperLeg": "LowerLeg", "LowerLeg": "Foot", "Foot": "Toes"}
FINAL = {"Head": "HeadEnd", "Hand": "Palma", "Toes": "ToesEnd", "Ear1": "Ear2", "Ear2": "EarEnd"}
ZONA = {"Head": ("Head", "Neck", "Ear"), "Chest": ("Chest", "Spine", "Neck", "Shoulder", "ArmpitFix", "UpperArm"), "Hips": ("Hips", "Spine", "HipFix", "UpperLeg"),
        "UpperArm": ("Shoulder", "ArmpitFix", "UpperArm", "LowerArm"), "LowerArm": ("LowerArm", "Hand"), "Hand": ("Hand", "LowerArm"),
        "UpperLeg": ("UpperLeg", "HipFix", "LowerLeg"), "LowerLeg": ("LowerLeg", "UpperLeg", "Foot"), "Foot": ("Foot", "Toes", "LowerLeg")}
SUAVIZA = 3
ARRASTRA = 0.4     # cuánto levanta un muslo el lado del faldón que no es suyo
TOPE = 8           # huesos por vértice: lo más que admite Godot


def partir(nombre):
    for l in LADOS:
        if nombre.startswith(l):
            return l, nombre[len(l):]
    return "", nombre


class Medidas:
    """Las articulaciones de un cuerpo y los ejes anatómicos de sus miembros."""

    def __init__(self, puntos):
        self.p = {}
        for n, v in puntos.items():
            for l, s in LADOS.items() if n not in CENTRO + ("HeadEnd",) else (("", np.ones(3)),):
                self.p[l + n] = np.array(v) * s

    def ejes(self, nombre):
        l, h = partir(nombre)
        p = lambda n: self.p[l + n]
        codo = np.cross(p("LowerArm") - p("UpperArm"), p("Hand") - p("LowerArm")) if l else None
        if h in ("UpperArm", "LowerArm"):
            return marco(p(SIGUE[h]) - p(h), codo)
        if h == "Hand":
            return marco(p("Palma") - p("Hand"), p("Pulgar") - p("Hand"))
        frente = (p("Toes") - p("Foot")) * [1, 1, 0] if l else None
        if h in ("UpperLeg", "LowerLeg"):
            return marco(p(SIGUE[h]) - p(h), np.cross([0, 0, 1.0], frente))
        if h in ("Foot", "Toes"):
            return marco(frente, [0, 0, 1.0])
        return None

    def punta(self, nombre):
        l, h = partir(nombre)
        return self.p[l + SIGUE.get(h, FINAL.get(h))]

    def largo(self, nombre):
        return np.linalg.norm(self.punta(nombre) - self.p[nombre])


def gira(suyo, mio, n):
    """El giro que lleva el miembro del goblin a la dirección del nuevo."""
    a, b = suyo.ejes(n), mio.ejes(n)
    if a is not None:
        return b @ a.T
    return np.eye(3) if n in CENTRO else arco(suyo.punta(n) - suyo.p[n], mio.punta(n) - mio.p[n])


def traer_goblin():
    with bpy.data.libraries.load(GOBLIN) as (_, trae):
        trae.objects = ["GoblinRig", "Goblin"]
    rig, goblin = trae.objects
    for o in trae.objects:
        bpy.context.scene.collection.objects.link(o)
    rig.animation_data.action = None
    for pista in list(rig.animation_data.nla_tracks):
        rig.animation_data.nla_tracks.remove(pista)
    for d in list(rig.animation_data.drivers):
        if "Rig de control" in d.data_path:
            rig.animation_data.drivers.remove(d)
    for b in rig.pose.bones:
        for c in list(b.constraints):
            if c.name == "Rig de control":
                b.constraints.remove(c)
        b.matrix_basis = Matrix()
    return rig, goblin


def medir_goblin(rig):
    h = {b.name: np.array(b.head_local) for b in rig.data.bones}
    t = {b.name: np.array(b.tail_local) for b in rig.data.bones}
    puntos = {n: h[n] for n in CENTRO} | {n: h["Left" + n] for n in ("Shoulder", "UpperArm", "LowerArm", "Hand", "UpperLeg", "LowerLeg", "Foot", "Toes", "Ear1", "Ear2")}
    return Medidas(puntos | dict(HeadEnd=t["Head"], Palma=t["LeftHand"], ToesEnd=t["LeftToes"], EarEnd=t["LeftEar2"], Pulgar=PULGAR))


def malla(o):
    """Vértices y caras en el mundo, con modificadores."""
    m = o.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh()
    P = np.array([o.matrix_world @ v.co for v in m.vertices])
    return P, [tuple(f.vertices) for f in m.polygons], [{o.vertex_groups[g.group].name: g.weight for g in v.groups if g.weight > 1e-4} for v in m.vertices]


def radios(P, W, medidas, n):
    """Grosor de un miembro a la mitad de su largo: ancho y fondo no se distinguen."""
    a, b = medidas.p[n], medidas.punta(n)
    d = (b - a) / np.linalg.norm(b - a)
    t = (P - a) @ d / np.linalg.norm(b - a)
    r = np.linalg.norm(P - a - ((P - a) @ d)[:, None] * d, axis=1)
    cual = W & (t > 0.2) & (t < 0.8)
    return np.median(r[cual])


def mover_articulaciones(rig, suyo, mio, crece):
    """Los huesos principales van a su lugar; las ayudas, adonde quedaría ese punto del goblin en el cuerpo nuevo."""
    base = {b.name: np.array(b.matrix_local) for b in rig.data.bones}
    largo = {b.name: b.length for b in rig.data.bones}
    padre = {b.name: b.parent.name if b.parent else None for b in rig.data.bones}
    brazo = mio.p["LeftUpperArm"][0] / suyo.p["LeftUpperArm"][0]
    nuevo = {}
    for n, m in base.items():
        l, h = partir(n)
        R, q = m[:3, :3], m[:3, 3]
        if n in mio.p:
            nuevo[n] = gira(suyo, mio, n) @ R, mio.p[n], mio.largo(n)
        elif n == "Root":
            nuevo[n] = R, q, largo[n]
        elif h == "ShoulderHalf":
            nuevo[n] = gira(suyo, mio, l + "UpperArm") @ R, mio.p[l + "UpperArm"], mio.largo(l + "UpperArm") * 0.4
        elif h.startswith("ArmpitFix"):
            nuevo[n] = R, mio.p[l + "UpperArm"] + (q - suyo.p[l + "UpperArm"]) * brazo, largo[n] * brazo
        elif h == "ArmUpRef":
            nuevo[n] = R, mio.p[l + "UpperArm"], largo[n] * brazo
        elif h.startswith("HipProbeThigh"):
            nuevo[n] = R, mio.p[l + "UpperLeg"], largo[n] * crece
        elif h.startswith("HipProbeChest"):
            nuevo[n] = R, mio.p["Chest"], largo[n] * crece
        elif h.startswith("HipFix"):
            # tres huesos en el mismo punto, uno por cada padre: el punto se muda una sola vez
            c, a = l + "UpperLeg", suyo.p[l + "UpperLeg"]
            if q[2] < a[2]:
                lugar = mio.p[c] + gira(suyo, mio, c) @ (q - a) * mio.largo(c) / suyo.largo(c)
            else:
                alto = (mio.p["Chest"][2] - mio.p["Hips"][2]) / (suyo.p["Chest"][2] - suyo.p["Hips"][2])
                lugar = mio.p[c] + (q - a) * [crece, crece, alto]
            nuevo[n] = (gira(suyo, mio, c) if "Thigh" in h else np.eye(3)) @ R, lugar, largo[n] * crece
        else:
            raise SystemExit("no sé dónde va el hueso " + n)
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode="EDIT")
    for b in rig.data.edit_bones:
        b.use_connect = False
    for n, (R, lugar, l) in nuevo.items():
        b, m = rig.data.edit_bones[n], np.eye(4)
        m[:3, :3], m[:3, 3] = R, lugar
        b.length = max(l, 0.01)
        b.matrix = Matrix(m.tolist())
        b.length = max(l, 0.01)
    bpy.ops.object.mode_set(mode="OBJECT")
    assert padre == {b.name: b.parent.name if b.parent else None for b in rig.data.bones}
    # lo que corre cada ayuda está en metros del goblin
    for d in rig.animation_data.drivers:
        if d.data_path.endswith(".location"):
            k = brazo if "ArmpitFix" in d.data_path else crece
            d.driver.expression = "(%s) * %.4f" % (d.driver.expression, k)


def principal(n):
    """De qué hueso cuelga un peso al deformar el goblin hasta el cuerpo nuevo."""
    l, h = partir(n)
    for parte, entero in (("ShoulderHalf", l + "UpperArm"), ("ArmpitFix", l + "Shoulder"), ("HipFixThigh", l + "UpperLeg"), ("HipFixHip", "Hips"), ("HipFixSpine", "Spine")):
        if h.startswith(parte):
            return entero
    return n


def deformar(P, pesos, suyo, mio, gordo):
    fuera = np.zeros_like(P)
    suma = np.zeros(len(P))
    for n in {principal(k) for w in pesos for k in w}:
        w = np.array([sum(x for k, x in v.items() if principal(k) == n) for v in pesos])
        a, b = suyo.p[n], suyo.punta(n)
        d = (b - a) / np.linalg.norm(b - a)
        t = (P - a) @ d
        ancho = (P - a - t[:, None] * d) * gordo.get(partir(n)[1], 1.0)
        fuera += w[:, None] * (mio.p[n] + (t[:, None] * d * mio.largo(n) / suyo.largo(n) + ancho) @ gira(suyo, mio, n).T)
        suma += w
    return fuera / suma[:, None]


def triangulos(caras):
    return [(f[0], f[k], f[k + 1]) for f in caras for k in range(1, len(f) - 1)]


def mezcla(P, tri, pesos, q):
    """Los pesos en el punto `q` de un triángulo."""
    a, b, c = (P[i] for i in tri)
    M = np.column_stack([a, b, c])
    u = np.clip(np.linalg.lstsq(np.vstack([M, np.ones(3)]), np.append(q, 1.0), rcond=None)[0], 0, None)
    r = {}
    for i, x in zip(tri, u / u.sum()):
        for k, w in pesos[i].items():
            r[k] = r.get(k, 0.0) + x * w
    return r


def normal_de(P, caras):
    N = np.zeros_like(P)
    for f in caras:
        N[list(f)] += np.cross(P[f[2]] - P[f[0]], P[f[-1]] - P[f[1]])
    return N / np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-12)


def cercano(arbol, p, n, alcance):
    """El punto más cercano, castigando lo que mira para otro lado: el muslo no toma pesos del otro muslo."""
    mejor = None
    for q, m, i, d in arbol.find_nearest_range(Vector(p), alcance):
        cuesta = d * (1.0 + 2.0 * (1.0 - m.dot(Vector(n))))
        if mejor is None or cuesta < mejor[0]:
            mejor = cuesta, np.array(q), i
    if mejor is None:
        q, m, i, d = arbol.find_nearest(Vector(p))
        mejor = d, np.array(q), i
    return mejor[1], mejor[2]


def suavizar(pesos, vecinos, veces):
    for _ in range(veces):
        nuevo = []
        for i, w in enumerate(pesos):
            r = {k: x * 0.5 for k, x in w.items()}
            for j in vecinos[i]:
                for k, x in pesos[j].items():
                    r[k] = r.get(k, 0.0) + x * 0.5 / len(vecinos[i])
            nuevo.append(r)
        pesos = nuevo
    return pesos


def poner(o, pesos):
    o.vertex_groups.clear()
    grupos = {}
    for i, w in enumerate(pesos):
        w = dict(sorted(((k, x) for k, x in w.items() if x > 0.004), key=lambda par: -par[1])[:TOPE])
        total = sum(w.values())
        for k, x in w.items():
            grupos.setdefault(k, o.vertex_groups.new(name=k) if k not in grupos else grupos[k]).add([i], x / total, "REPLACE")


def huesos_del_faldon(rig, mio, datos):
    """Cuatro huesos más, que el goblin no tiene: el paño de adelante y el de atrás, cada uno por lado. Cuelgan de `Hips` y una regla los
    apoya en el muslo que empuja. Con `a` lo que gira el muslo, el paño gira `a + curva * a²`: el muslo es ancho y gira más atrás que el
    cinturón. Además el paño se corre hacia afuera `empuja` metros por radián. El otro muslo también levanta su lado, en la parte `ARRASTRA`."""
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode="EDIT")
    for l, s in LADOS.items():
        for cual in ("Front", "Back"):
            b = rig.data.edit_bones.new(l + "Tabard" + cual)
            y, z, abajo = datos[cual]
            b.head, b.tail = (s[0] * 0.06, y, z), (s[0] * 0.06, y, abajo)
            b.align_roll(Vector((0, 1, 0)))      # X local queda en X del mundo
            b.parent = rig.data.edit_bones["Hips"]
    bpy.ops.object.mode_set(mode="OBJECT")
    for l in LADOS:
        for cual, sentido in (("Front", 1), ("Back", -1)):
            pb = rig.pose.bones[l + "Tabard" + cual]
            assert pb.bone.matrix_local.col[0].x > 0.99
            pb.rotation_mode = "XYZ"
            regla, corre = pb.driver_add("rotation_euler", 0).driver, pb.driver_add("location", 2).driver      # Z local va hacia atrás
            regla.type = corre.type = "SCRIPTED"
            sube = []
            for v, q in (("s", l), ("o", "Right" if l == "Left" else "Left")):
                # el eje de lado a lado, visto desde el hueso del muslo: cuánto de su giro es hacia adelante
                eje = np.array(rig.data.bones[q + "UpperLeg"].matrix_local)[:3, :3].T @ np.array([-1.0, 0, 0]) * sentido
                for letra, canal, k in (("x", "ROT_X", 0), ("z", "ROT_Z", 2)):
                    for x in (regla.variables.new(), corre.variables.new()):
                        x.name, x.type = v + letra, "TRANSFORMS"
                        t = x.targets[0]
                        t.id, t.bone_target, t.transform_space, t.transform_type, t.rotation_mode = rig, q + "UpperLeg", "LOCAL_SPACE", canal, "SWING_TWIST_Y"
                sube.append("(%.4f*%sx%+.4f*%sz)" % (eje[0], v, eje[2], v))
            a = "max(%s, %.2f*%s, %.2f)" % (sube[0], ARRASTRA, sube[1], datos["minimo"])
            regla.expression = "%d*(%s + %.2f*%s*%s)" % (-sentido, a, datos["curva"], a, a)      # sin `**`: Blender lo tomaría por Python y lo bloquearía
            corre.expression = "%d*%.3f*max(%s, 0)" % (-sentido, datos["empuja"][cual], a)


def falda(P, mio, piel):
    """El faldón sigue al cuerpo hasta el cinturón, y de ahí cuelga de sus huesos. `piel`: los pesos de lo que tiene debajo."""
    r = []
    alto = mio.p["Hips"][2] + 0.09
    for (x, y, z), w in zip(P, piel):
        abajo = float(suave((alto - z) / 0.07))
        izq = float(suave((x + 0.10) / 0.20))
        cual = "TabardFront" if y < 0 else "TabardBack"
        v = {"Left" + cual: abajo * izq, "Right" + cual: abajo * (1 - izq)}
        for k, c in w.items():       # del tronco para arriba; el muslo ya lo siguen sus huesos
            k = "Hips" if "Leg" in k or "HipFix" in k else k
            v[k] = v.get(k, 0.0) + c * (1 - abajo)
        r.append(v)
    return r


def pelo(P, mio):
    """La cabeza lo lleva; las puntas, que caen sobre el pecho y la espalda, se quedan más con el tronco."""
    hombro = mio.p["Neck"][2] + 0.08
    r = []
    for x, y, z in P:
        c = 0.75 * float(suave((hombro - z) / 0.30))
        r.append({"Head": 1 - c, "Chest": c})
    return r


def dedos(rig, mio, piezas, raza, pulgar):
    """Los huesos de los dedos, y en `dedos.json` cada pose fija de `manos.POSES`: {pose: {lado: {hueso: cuaternión}}}.
    `pulgar`: los ángulos de su pulgar en las poses en que el del goblin no le queda bien."""
    manos = M.poner_dedos(rig, {l: bpy.data.objects[n] for l, n in piezas.items()}, mio.p["LeftPulgar"])
    poses = {n: {l: {b: [round(x, 5) for x in Matrix(G.tolist()).to_quaternion()] for b, G in M.pose_de(m, p[0], pulgar.get(n, p[1]), p[2], desde_reposo=False).items()}
                 for l, m in manos.items()} for n, p in M.POSES.items()}
    with open(os.path.join(ANIMACION, "personajes", raza, "dedos.json"), "w", encoding="utf-8") as fh:
        json.dump(poses, fh, indent=1)


def main():
    raza = sys.argv[sys.argv.index("--") + 1]
    with open(os.path.join(ANIMACION, "personajes", raza, "esqueleto.toml"), "rb") as fh:
        ficha = tomllib.load(fh)
    bpy.ops.wm.open_mainfile(filepath=os.path.join(TALLER, ficha["modelo"]), load_ui=False)
    piezas = [o for c in ficha["colecciones"] for o in bpy.data.collections[c].objects if o.type == "MESH"]
    piel = [o for o in bpy.data.collections[ficha["cuerpo"]].objects if o.type == "MESH"]
    for o in list(bpy.data.objects):
        if o not in piezas:
            bpy.data.objects.remove(o)
    rig, goblin = traer_goblin()
    bpy.context.view_layer.update()
    suyo, mio = medir_goblin(rig), Medidas(ficha["articulaciones"])
    crece = mio.p["LeftUpperLeg"][0] / suyo.p["LeftUpperLeg"][0]

    # la piel entera, soldada
    lugar, P, caras, de_quien, zona = {}, [], [], {}, {}
    for o in piel:
        ids = []
        parte = o.name.split("_")[1]
        for v in o.data.vertices:
            p = o.matrix_world @ v.co
            i = lugar.setdefault(tuple(round(x, 5) for x in p), len(lugar))
            if i == len(P):
                P.append(np.array(p))
            ids.append(i)
            zona.setdefault(i, set()).add((parte, o.name[-1] if o.name[-2] == "_" else ""))
        de_quien[o.name] = ids
        caras += [tuple(ids[k] for k in f.vertices) for f in o.data.polygons]
    P = np.array(P)
    N = normal_de(P, caras)

    # el goblin con las medidas de la raza
    Pg, Cg, Wg = malla(goblin)
    gordo = {}
    for h in ("UpperArm", "LowerArm", "UpperLeg", "LowerLeg"):
        n = "Left" + h
        de = np.array([max(w, key=w.get) == n if w else False for w in Wg])
        mia = np.array([(h, "L") in zona[i] for i in range(len(P))])
        gordo[h] = radios(P, mia, mio, n) / radios(Pg, de, suyo, n)
    gordo.update({"Hips": crece, "Spine": crece * 0.95, "Chest": mio.p["LeftUpperArm"][0] / suyo.p["LeftUpperArm"][0], "Neck": 0.9, "Head": 0.7})
    gordo["Shoulder"] = gordo["Chest"]
    for h in ("Hand", "Foot", "Toes"):
        gordo[h] = mio.largo("Left" + h) / suyo.largo("Left" + h) if h != "Toes" else gordo["Foot"]
    print("MONTAR grosor", {k: round(float(v), 2) for k, v in gordo.items()})
    Pd = deformar(Pg, Wg, suyo, mio, gordo)
    tri = triangulos(Cg)
    dueno = [max((k for i in t for k in Wg[i]), key=lambda k: sum(Wg[i].get(k, 0) for i in t)) for t in tri]
    arboles = {}

    def arbol(parte, lado):
        """Sólo el pedazo de goblin que le corresponde a una pieza: así un brazo no toma pesos del costado."""
        if (parte, lado) not in arboles:
            largo = {"L": "Left", "R": "Right", "": ""}[lado]
            cual = [i for i, d in enumerate(dueno) if partir(d)[1].startswith(ZONA[parte]) and (not largo or partir(d)[0] in ("", largo))]
            arboles[parte, lado] = BVHTree.FromPolygons([Vector(p) for p in Pd], [tri[i] for i in cual]), cual
        return arboles[parte, lado]

    pesos = []
    for i, p in enumerate(P):
        r = {}
        for parte, lado in zona[i]:       # en un corte se promedian las dos piezas
            a, cual = arbol(parte, lado)
            q, t = cercano(a, p, N[i], 0.12)
            for k, x in mezcla(Pd, tri[cual[t]], Wg, q).items():
                r[k] = r.get(k, 0.0) + x / len(zona[i])
        pesos.append(r)
    vecinos = [set() for _ in P]
    for f in caras:
        for a, b in zip(f, f[1:] + f[:1]):
            vecinos[a].add(b)
            vecinos[b].add(a)
    pesos = suavizar(pesos, vecinos, SUAVIZA)
    # la cara no se deforma: la cabeza es rígida por encima de la mandíbula
    for i, p in enumerate(P):
        if ("Head", "") in zona[i]:
            c = float(suave((p[2] - (mio.p["Head"][2] - 0.07)) / 0.05 + (0.5 if p[1] < -0.06 else 0.0)))
            pesos[i] = {k: x * (1 - c) for k, x in pesos[i].items()}
            pesos[i]["Head"] = pesos[i].get("Head", 0.0) + c

    mover_articulaciones(rig, suyo, mio, crece)
    if "faldon" in ficha:
        huesos_del_faldon(rig, mio, ficha["faldon"])
    tri_piel = triangulos(caras)
    arbol_piel = BVHTree.FromPolygons([Vector(p) for p in P], tri_piel)
    for o in piezas:
        Q = np.array([o.matrix_world @ v.co for v in o.data.vertices])
        if o.name in de_quien:
            w = [pesos[i] for i in de_quien[o.name]]
        elif o.name in ficha["rigidas"]:
            h = ficha["rigidas"][o.name]
            w = [{h if h in CENTRO else ("Left" if q[0] > 0 else "Right") + h: 1.0} for q in Q]
        elif "Hair" in o.name:
            w = pelo(Q, mio)
        else:
            w = []
            for q in Q:
                r, _, t, _ = arbol_piel.find_nearest(Vector(q))
                w.append(mezcla(P, tri_piel[t], pesos, np.array(r)))
            lados = [set() for _ in Q]
            for e in o.data.edges:
                a, b = e.vertices
                lados[a].add(b)
                lados[b].add(a)
            w = suavizar(w, [s or {i} for i, s in enumerate(lados)], 2)
            if o.name in ficha.get("faldon", {}).get("piezas", []):
                w = falda(Q, mio, w)
            elif o.name in ficha.get("faldon", {}).get("cuelga", []):      # las puntas del cinturón cruzado van sobre el paño
                panio = falda(Q, mio, w)
                w = [panio[i] if q[1] < -0.10 and abs(q[0]) < 0.15 else w[i] for i, q in enumerate(Q)]
        poner(o, w)
        o.parent = rig
        o.modifiers.clear()
        o.modifiers.new("Armature", "ARMATURE").object = rig

    if "manos" in ficha:
        dedos(rig, mio, ficha["manos"], raza, ficha.get("pulgar", {}))
    rig.name = rig.data.name = ficha["rig"]
    bpy.data.objects.remove(goblin)
    for o in list(bpy.data.objects):
        if o not in piezas and o is not rig:
            bpy.data.objects.remove(o)
    for a in list(bpy.data.actions):
        bpy.data.actions.remove(a)
    malos = [d.data_path for d in rig.animation_data.drivers if not d.driver.is_valid]
    bpy.data.orphans_purge(do_recursive=True)
    salida = os.path.join(ANIMACION, "personajes", raza, raza + "_cuerpo.blend")
    bpy.ops.wm.save_as_mainfile(filepath=salida, compress=True)
    cuantos = [len(v.groups) for o in piezas for v in o.data.vertices]
    print("MONTADO", salida, len(rig.data.bones), "huesos,", len(P), "vértices de piel, hasta", max(cuantos), "huesos por vértice; reglas rotas:", malos)


if __name__ == "__main__":
    main()
