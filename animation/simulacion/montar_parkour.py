"""Pasa el repertorio de `parkour/` al esqueleto del juego, lo revisa contra los obstáculos y lo exporta en su propio glb.

    blender -b personajes/goblin/goblin_v14.blend --python simulacion/montar_parkour.py -- [nombres]

No toca el `.blend` del goblin ni su glb: escribe `personajes/goblin/export/goblin_parkour.{glb,json}` y
`goblin_parkour_markers.json`, los copia a los laboratorios de este repo, y deja `simulacion/work/parkour.blend` para mirar.

- `Root` es la cápsula del juego: va parejo por el suelo, gira sólo si el clip cambia de rumbo, y sube con el cuerpo: en el
  aire hace la misma parábola que el centro de masa, así que sirve de root motion o para comparar con la gravedad del juego.
- Los extremos calzan exacto con el ciclo del que sale y al que vuelve, orejas incluidas.
- Cada clip trae su espejo, `-r`.
"""
import glob
import json
import math
import os
import shutil
import sys
import tomllib

import bpy
from mathutils import Matrix, Quaternion, Vector

AQUI = os.path.normpath(os.path.join(os.path.dirname(bpy.data.filepath), "..", "..", "simulacion"))
RAIZ = os.path.dirname(AQUI)
REPERTORIO = os.environ.get("REPERTORIO", "parkour")
TRABAJO = os.path.join(AQUI, "work", REPERTORIO)
EXPORTA = os.path.join(RAIZ, "personajes", "goblin", "export")
LABORATORIO = os.path.join(RAIZ, "godot", "laboratorio", "goblin")
ruta = os.path.join(RAIZ, "generador", "locomotion.py")
L = {"LOCOMOTION_AUTORUN": False}
with open(ruta, encoding="utf-8") as fh:
    exec(compile(fh.read(), ruta, "exec"), L)
FPS = L["FPS"]
FUNDE = 12           # cuadros en que se reparte lo que falta para calzar con el ciclo
SUAVIZA = 5          # cuadros a cada lado con que se empareja el recorrido de `Root`
HUNDE = 0.03         # metros que una parte de la malla puede entrar en un obstáculo o en el suelo
ESPEJO = Matrix(((-1, 0, 0), (0, 1, 0), (0, 0, 1)))


def otro_lado(n):
    return n.replace("Left", "*").replace("Right", "Left").replace("*", "Right")


def suave(x):
    x = max(0.0, min(1.0, x))
    return x * x * (3 - 2 * x)


def root_con_altura(bag, rig, path):
    """Como `root_keys` de `locomotion.py`, con la altura: (izquierda, adelante, giro, alto)."""
    hueso, clave = L["ROOT"], L["set_keys"]
    rest = rig.ob.data.bones[hueso].matrix_local
    locs, quats = [], []
    for paso in path:
        left, forward, theta = paso[:3]
        z = paso[3] if len(paso) > 3 else 0.0
        basis = rest.inverted() @ Matrix.Translation((left, -forward, z)) @ Matrix.Rotation(theta, 4, "Z") @ rest
        q = basis.to_quaternion()
        if quats and quats[-1].dot(q) < 0:
            q.negate()
        locs.append(basis.translation.copy())
        quats.append(q)
    rig.ob.pose.bones[hueso].rotation_mode = "QUATERNION"
    for i in range(3):
        clave(bag, 'pose.bones["%s"].location' % hueso, i, hueso, [v[i] for v in locs])
    for i in range(4):
        clave(bag, 'pose.bones["%s"].rotation_quaternion' % hueso, i, hueso, [q[i] for q in quats])


L["root_keys"] = root_con_altura


def ciclo(rig, clip, fase):
    """La pose exacta de un ciclo del juego en una fase: giros de cada hueso y la cadera, vistos desde `Root`."""
    accion = bpy.data.actions[clip]
    ad = rig.ob.animation_data
    ad.action = accion
    ad.action_slot = accion.slots[0]
    f = fase % 1.0 * accion.frame_end
    bpy.context.scene.frame_set(int(f), subframe=f - int(f))
    raiz = (rig.ob.pose.bones[L["ROOT"]].matrix @ rig.ob.data.bones[L["ROOT"]].matrix_local.inverted()).inverted()
    D = {b: (raiz @ rig.ob.pose.bones[b].matrix).to_3x3().normalized() @ rig.R[b].inverted() for b in rig.order}
    cadera = raiz @ rig.ob.pose.bones["Hips"].matrix.translation
    ad.action = None
    return D, cadera


def corrimientos(rig, datos, gira):
    """De `Root` a la cadera en cada cuadro. Mientras dura el ciclo de cada extremo es el del ciclo, que se adelanta y se
    atrasa en cada paso: así `Root` entra y sale a la velocidad pareja de la carrera."""
    n = len(datos["cuadros"])
    largo = {k: min(n // 3, int(round(datos["ficha"][k].get("dura", 0.1) * FPS))) for k in ("entra", "sale")}

    def del_ciclo(cual, corre):
        e = datos["ficha"][cual]
        return ciclo(rig, e["clip"], e.get("fase", 0.0) + corre / bpy.data.actions[e["clip"]].frame_end)[1]
    vuelta = Matrix.Rotation(gira, 3, "Z")
    antes = [del_ciclo("entra", f).xy for f in range(largo["entra"] + 1)]
    luego = [(vuelta @ del_ciclo("sale", -k)).xy for k in range(largo["sale"], -1, -1)]
    medio = n - len(antes) - len(luego)
    return antes + [antes[-1].lerp(luego[0], suave((i + 1) / (medio + 1))) for i in range(medio)] + luego


def recorrido(rig, datos):
    """Por dónde va `Root`: (x, y, giro, alto) en cada cuadro."""
    c = datos["cuadros"]
    n = len(c)
    gira = math.radians(datos["ficha"].get("sale", {}).get("gira", 0.0))
    marcas = datos["marcas"]
    a, b = marcas.get("wall", marcas.get("takeoff", 0)), marcas["exit"]
    giro = [gira * suave((f - a) / max(1, b - a)) for f in range(n)]
    # de la cadera a `Root`, igual que en los ciclos de cada extremo
    corre = corrimientos(rig, datos, gira)
    crudo = [Vector(c[f]["cadera"]).xy - corre[f] for f in range(n)]

    def en(k):      # más allá de los extremos sigue derecho a la misma velocidad
        if k < 0:
            return crudo[0] + (crudo[0] - crudo[2]) / 2 * -k
        if k >= n:
            return crudo[-1] + (crudo[-1] - crudo[-3]) / 2 * (k - n + 1)
        return crudo[k]
    pesos = [math.exp(-0.5 * (i / (SUAVIZA / 2)) ** 2) for i in range(-SUAVIZA, SUAVIZA + 1)]
    xy = [sum((en(f + i - SUAVIZA) * p for i, p in enumerate(pesos)), Vector((0, 0))) / sum(pesos) for f in range(n)]
    if datos["ficha"].get("quieto"):     # el cuerpo se echa adelante y vuelve: si la cápsula lo siguiera, el juego la movería por nada
        crudo = xy = [crudo[0]] * n
    e0, e1 = crudo[0] - xy[0], crudo[-1] - xy[-1]
    xy = [v + e0 * (1 - suave(f / FUNDE)) + e1 * (1 - suave((n - 1 - f) / FUNDE)) for f, v in enumerate(xy)]
    # alto: el del piso mientras pisa, y entre un piso y otro lo que sube y baja el centro de masa
    z = [0.0 if x["libre"] else x["suelo"] for x in c]
    pisa = [f for f in range(n) if z[f] == z[f]]
    for f in range(n):
        if z[f] == z[f]:
            continue
        antes = max((k for k in pisa if k < f), default=None)
        luego = min((k for k in pisa if k > f), default=None)
        antes, luego = (luego if antes is None else antes), (antes if luego is None else luego)
        u = (f - antes) / max(1, luego - antes)
        sobra = (c[antes]["centro"][2] - z[antes]) * (1 - u) + (c[luego]["centro"][2] - z[luego]) * u
        # en un vuelo corto entre dos pasos la cápsula sigue en el piso
        z[f] = c[f]["centro"][2] - sobra if luego - antes > 8 or abs(z[antes] - z[luego]) > 0.02 else z[antes]
    return [(xy[f].x, xy[f].y, giro[f], z[f]) for f in range(n)]


def doblar_orejas(rig, cuadros, camino, cajas, espejo):
    """Una oreja que da contra el suelo o una pared se dobla: la punta queda sobre la superficie."""
    def afuera(p):
        p = Vector(p)
        p.z = max(p.z, 0.015)
        for a, b in cajas:
            entra = [(p[i] - a[i] + 0.015, i, a[i] - 0.015) for i in range(3)] + [(b[i] - p[i] + 0.015, i, b[i] + 0.015) for i in range(3)]
            d, i, donde = min(entra)
            if d > 0:
                p[i] = donde
        return p
    for c, (x, y, giro, z) in zip(cuadros, camino):
        R = Matrix.Rotation(giro, 3, "Z")
        for cadena in L["EAR_CHAINS"]:
            quiebre, lugar = Matrix.Identity(3), None
            for b in cadena:
                p = rig.par[b]
                origen = c["pos"][p] + c["D"][p] @ (rig.H[b] - rig.H[p]) if lugar is None else lugar
                D = quiebre @ c["D"][b]
                punta = D @ (rig.T[b] - rig.H[b])
                m = R @ (ESPEJO @ (origen + punta) if espejo else origen + punta) + Vector((x, y, z))
                bien = afuera(m)
                if (bien - m).length > 1e-4:
                    v = R.transposed() @ (bien - Vector((x, y, z)))
                    v = (ESPEJO @ v if espejo else v) - origen
                    gira = punta.rotation_difference(v).to_matrix()
                    D, quiebre = gira @ D, gira @ quiebre
                c["D"][b] = D
                lugar = origen + D @ (rig.T[b] - rig.H[b])


def armar(rig, datos, espejo):
    ficha = datos["ficha"]
    fases = []
    for cual in ("entra", "sale"):
        e = ficha[cual]
        fases.append((e["clip"], e.get("fase", 0.0) + (0.5 if espejo and e["clip"] != "idle-loop" else 0.0)))
    camino = recorrido(rig, datos)
    cuadros = []
    for f, c in enumerate(datos["cuadros"]):
        x, y, giro, z = camino[f]
        vuelve = Matrix.Rotation(-giro, 3, "Z")
        G = {h: vuelve @ Matrix(m) for h, m in c["giros"].items()}
        cadera = vuelve @ (Vector(c["cadera"]) - Vector((x, y, z)))
        if espejo:
            G = {otro_lado(h): ESPEJO @ m @ ESPEJO for h, m in G.items()}
            cadera = ESPEJO @ cadera
        D = {}
        for b in rig.order:
            D[b] = G[b] if b in G else D[rig.par[b]].copy()
        pos = {"Hips": cadera}
        for b in rig.order[1:]:
            p = rig.par[b]
            pos[b] = pos[p] + D[p] @ (rig.H[b] - rig.H[p])
        cuadros.append(dict(D=D, pos=pos))
    L["bake_ears"](cuadros, rig, False)
    doblar_orejas(rig, cuadros, camino, [(Vector(c["de"]), Vector(c["a"])) for c in datos["cajas"]], espejo)
    # lo que le falta a cada extremo para ser el ciclo, repartido en los primeros y los últimos cuadros
    n = len(cuadros)
    peor = 0.0
    for borde, (clip, fase) in zip((0, n - 1), fases):
        D1, cadera1 = ciclo(rig, clip, fase)
        falta = {b: (D1[b] @ cuadros[borde]["D"][b].inverted()).to_quaternion() for b in rig.order}
        corre = cadera1 - cuadros[borde]["pos"]["Hips"]
        peor = max(peor, max(math.degrees(q.angle if q.angle < math.pi else 2 * math.pi - q.angle) for b, q in falta.items() if b in datos["cuadros"][0]["giros"]))
        for q in falta.values():
            if q.w < 0:
                q.negate()
        for k in range(FUNDE):
            w = 1 - suave(k / FUNDE)
            c = cuadros[abs(borde - k)]
            for b in rig.order:
                c["D"][b] = Quaternion().slerp(falta[b], w).to_matrix() @ c["D"][b]
            c["pos"]["Hips"] = c["pos"]["Hips"] + corre * w
    s = -1 if espejo else 1
    # `write_action` cuenta el avance hacia adelante: -Y
    inicio = camino[0]
    return cuadros, [(s * (x - inicio[0]), -(y - inicio[1]), s * g, z) for x, y, g, z in camino], fases, peor, inicio


def en_su_lugar(rig, datos, espejo, piso):
    """Un ciclo no avanza: `Root` está donde estaba en el movimiento del que sale, a la misma distancia de la cadera."""
    cuadros = []
    for c in datos["cuadros"]:
        G = {h: Matrix(m) for h, m in c["giros"].items()}
        cadera = Vector(c["cadera"]) - Vector(piso)
        if espejo:
            G, cadera = {otro_lado(h): ESPEJO @ m @ ESPEJO for h, m in G.items()}, ESPEJO @ cadera
        D = {}
        for b in rig.order:
            D[b] = G[b] if b in G else D[rig.par[b]].copy()
        pos = {"Hips": cadera}
        for b in rig.order[1:]:
            pos[b] = pos[rig.par[b]] + D[rig.par[b]] @ (rig.H[b] - rig.H[rig.par[b]])
        cuadros.append(dict(D=D, pos=pos))
    L["bake_ears"](cuadros, rig, True)
    camino = [(0.0, 0.0, 0.0, 0.0)] * len(cuadros)
    doblar_orejas(rig, cuadros, camino, [], espejo)
    return cuadros, camino


def escribir(rig, nombre, cuadros, camino, marcas):
    accion = L["write_action"](nombre, cuadros, rig, camino)
    for m in list(accion.pose_markers):
        accion.pose_markers.remove(m)
    for k, f in marcas.items():
        accion.pose_markers.new(k).frame = f
    pistas = rig.ob.animation_data.nla_tracks
    pista = pistas.get(nombre) or pistas.new()
    pista.name = nombre
    for tira in list(pista.strips):
        pista.strips.remove(tira)
    pista.strips.new(nombre, 0, accion)
    pista.mute = True
    return accion


def revisar(rig, nombre, cajas, inicio):
    """Cuánto entra la malla en el suelo y en los obstáculos, y dónde."""
    malla = bpy.data.objects["Goblin"]
    ad = rig.ob.animation_data
    ad.action = bpy.data.actions[nombre]
    ad.action_slot = ad.action.slots[0]
    hueso = {g.index: g.name for g in malla.vertex_groups}
    peor = {}
    corre = Vector((inicio[0], inicio[1], 0))
    for f in range(0, int(ad.action.frame_end) + 1, 2):
        bpy.context.scene.frame_set(f)
        e = malla.evaluated_get(bpy.context.evaluated_depsgraph_get())
        m = e.to_mesh()
        for v in m.vertices:
            p = e.matrix_world @ v.co + corre
            hondo, donde = -p.z, "suelo"
            for a, b in cajas:
                d = min(min(p[i] - a[i], b[i] - p[i]) for i in range(3))
                if d > hondo:
                    hondo, donde = d, "obstáculo"
            if hondo > HUNDE:
                g = max(v.groups, key=lambda x: x.weight, default=None)
                k = (donde, hueso[g.group] if g else "?")
                if hondo > peor.get(k, (0,))[0]:
                    peor[k] = (hondo, f)
        e.to_mesh_clear()
    ad.action = None
    return ["%s en %s %.0f cm (%d)" % (k[1], k[0], 100 * v[0], v[1]) for k, v in sorted(peor.items(), key=lambda x: -x[1][0])[:4]]


def a_godot(v):
    return [round(v[0], 4), round(v[2], 4), round(-v[1], 4)]


def main():
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    pocos = [a for a in args if not a.startswith("--")]
    nombres = pocos or sorted(os.path.basename(x)[:-5] for x in glob.glob(os.path.join(AQUI, REPERTORIO, "*.toml")))
    escena = bpy.context.scene
    escena.render.fps, escena.render.fps_base = FPS, 1.0
    ob = bpy.data.objects[L["RIG_NAME"]]
    ob["seguir_rig_de_control"] = 0
    ob.update_tag()
    rig = L["Rig"](ob)
    ajenas = {p.name for p in ob.animation_data.nla_tracks}     # las que ya traía el goblin salen en su propio glb
    tabla, pisos = {}, {}
    for n in nombres:
        datos = json.load(open(os.path.join(TRABAJO, n + ".json"), encoding="utf-8"))
        cajas = [(Vector(c["de"]), Vector(c["a"])) for c in datos["cajas"]]
        for espejo in (False, True):
            nombre = n + ("-r" if espejo else "")
            cuadros, camino, fases, peor, inicio = armar(rig, datos, espejo)
            escribir(rig, nombre, cuadros, camino, datos["marcas"])
            fin = camino[-1]
            velocidad = [round(math.hypot(b[0] - a[0], b[1] - a[1]) * FPS, 3) for a, b in ((camino[0], camino[1]), (camino[-2], camino[-1]))]
            s = -1 if espejo else 1
            tabla[nombre] = {
                "seconds": round((len(cuadros) - 1) / FPS, 4),
                "enter": {"clip": fases[0][0].removesuffix("-loop"), "phase": round(fases[0][1] % 1, 4), "speed_m_s": velocidad[0]},
                "exit": {"clip": fases[1][0].removesuffix("-loop"), "phase": round(fases[1][1] % 1, 4), "speed_m_s": velocidad[1]},
                "travel_m": [round(-fin[0], 4), round(fin[3] - camino[0][3], 4), round(fin[1], 4)],
                "turn_degrees": round(math.degrees(fin[2]), 1),
                "markers": datos["marcas"],
                "obstacles": [{"from": a_godot((s * (c["de" if s > 0 else "a"][0] - inicio[0]), c["de"][1] - inicio[1], c["de"][2])),
                               "to": a_godot((s * (c["a" if s > 0 else "de"][0] - inicio[0]), c["a"][1] - inicio[1], c["a"][2]))}
                              for c in datos["cajas"]],
            }
            tabla[nombre]["travel_m"][0] = round(fin[0], 4)
            if not espejo:
                pisos[n] = [(inicio[0] + p[0], inicio[1] - p[1], p[3]) for p in camino]
                print("PARKOUR %-16s calce %.0f° | %s" % (nombre, peor, "; ".join(revisar(rig, nombre, cajas, inicio)) or "limpio"))
    if pocos:
        return
    for x in tomllib.load(open(os.path.join(AQUI, REPERTORIO, "ciclos", "ciclos.toml"), "rb"))["ciclo"]:
        datos = json.load(open(os.path.join(TRABAJO, x["nombre"] + ".json"), encoding="utf-8"))
        for espejo in (False, True):
            nombre = x["nombre"].removesuffix("-loop") + ("-r-loop" if espejo else "-loop")
            if nombre.removesuffix("-loop") in tabla:     # Godot quita `-loop` al importar
                raise SystemExit("dos clips se llamarían igual en Godot: " + nombre)
            escribir(rig, nombre, *en_su_lugar(rig, datos, espejo, pisos[x["de"]][datos["ciclo"]["cuadro"]]), {})
            tabla[nombre.removesuffix("-loop")] = {"seconds": x["duracion"], "from": x["de"] + ("-r" if espejo else ""),
                                                   "from_frame": datos["ciclo"]["cuadro"], "markers": {}}
    pistas = ob.animation_data.nla_tracks
    for pista in list(pistas):
        if pista.name.removesuffix("-loop") not in tabla or pista.name in ajenas:
            pistas.remove(pista)
    for o in bpy.context.view_layer.objects:
        o.hide_set(o.name not in ("Goblin", "GoblinRig"))
        o.select_set(False)
    for n in ("Goblin", "GoblinRig"):
        bpy.data.objects[n].select_set(True)
    bpy.context.view_layer.objects.active = ob
    ob.animation_data.action = None
    raiz = ob.data.bones[L["ROOT"]]
    antes, raiz.use_deform = raiz.use_deform, True
    glb = os.path.join(EXPORTA, "goblin_%s.glb" % REPERTORIO)
    bpy.ops.export_scene.gltf(filepath=glb, export_format="GLB", use_selection=True, export_animations=True,
                              export_animation_mode="NLA_TRACKS", export_force_sampling=True, export_optimize_animation_size=False,
                              export_skins=True, export_yup=True, export_apply=True, export_def_bones=True)
    raiz.use_deform = antes
    ficheros = [glb]
    for sufijo, contenido in ((".json", {"fps": FPS, "clips": tabla}),
                              ("_markers.json", {"fps": FPS, "clips": {k: v["markers"] for k, v in tabla.items()}})):
        ficheros.append(glb[:-4] + sufijo)
        with open(ficheros[-1], "w", encoding="utf-8") as fh:
            json.dump(contenido, fh, indent=1)
            fh.write("\n")
    for x in ficheros:
        shutil.copy2(x, LABORATORIO)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(AQUI, "work", REPERTORIO + ".blend"), copy=True)
    print("EXPORTADO", len(tabla), "clips", os.path.getsize(glb) // 1024, "KB")


main()
