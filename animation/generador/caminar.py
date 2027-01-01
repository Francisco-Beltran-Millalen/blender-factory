"""El set de caminar completo de un cuerpo, todo junto: ciclos en 8 direcciones, arranques, frenadas, cambios de sentido y giros.

    blender -b --factory-startup --python-exit-code 1 personajes/humano/humano.blend --python generador/caminar.py

    blender -b --factory-startup --python-exit-code 1 personajes/orca/orca_marcha.blend --python generador/caminar.py

El segundo ya trae sus ciclos hechos (`ocho_direcciones.py`): se usan tal cual y sólo se agregan las transiciones.

No guarda nada en el `.blend` del cuerpo: escribe `generador/work/<cuerpo>_caminar.{blend,glb,json}`. El `.json` dice en qué fase del ciclo
entra y sale cada clip y dónde apoya cada pie, que es lo que necesita el juego para empalmarlos.

  ciclos         `ocho_direcciones.py` con `personajes/<cuerpo>/marcha.toml`; el derecho es el izquierdo en espejo y las diagonales, un giro
  transiciones   `transiciones.py`: una función para todas, sobre un pie o sobre el otro
  reposo         el `idle-loop` del propio cuerpo; de él salen también cómo le cuelgan los brazos y los dedos (`Brazos`)
"""
import json
import math
import os
import sys

import bpy
from mathutils import Matrix, Vector

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)
import transiciones as T  # noqa: E402

M = {"OCHO_AUTORUN": False, "__file__": os.path.join(AQUI, "ocho_direcciones.py")}
with open(M["__file__"], encoding="utf-8") as _fh:
    exec(compile(_fh.read(), "ocho_direcciones.py", "exec"), M)
L, FICHA, CUERPO, FPS = M["L"], M["FICHA"], M["RAZA"], M["FPS"]
K = FICHA["transicion"]
DIRECCIONES = M["DIRECCIONES"]
CONTRARIA = {"forward": "back", "forward-left": "back-right", "left": "right", "back-left": "forward-right"}
CONTRARIA.update({v: k for k, v in CONTRARIA.items()})
SUELO = 0.004       # metros: con la planta más abajo que esto, el pie apoya


class Brazos:
    """`solve` supone los brazos colgando en la pose de reposo. Si el cuerpo los tiene abiertos, los cuelga como en su `idle-loop`."""

    def __init__(self, rig, quieto):
        self.solve, self.rig = L["solve"], rig
        D, _, _ = L["solve"](L["idle"](0.0, rig), rig)
        self.cuelga = {b: D[b].transposed() @ quieto["D"][b] for b in rig.order if any(p in b for p in ("Shoulder", "Arm", "Hand", "Thumb", "Index", "Middle", "Ring", "Little"))}
        for b in rig.order:      # los dedos cuelgan de la mano, así que su giro ya viene completo
            if b in self.cuelga and rig.par[b] in self.cuelga:
                p = rig.par[b]
                rig.H[b] = rig.H[p] + self.cuelga[p] @ (self.real(b) - self.real(p))

    def real(self, b):
        return self.rig.ob.data.bones[b].head_local

    def __call__(self, sp, rig):
        D, pos, corta = self.solve(sp, rig)
        for b, q in self.cuelga.items():
            D[b] = D[b] @ q
        return D, pos, corta


def leer_accion(rig, nombre):
    """Los cuadros de una acción del `.blend`, vistos desde `Root`."""
    a, ob, cuadros = bpy.data.actions[nombre], rig.ob, []
    ob.animation_data_create()
    ob.animation_data.action, ob.animation_data.action_slot = a, a.slots[0]
    for i in range(round(a.frame_range[1]) + 1):
        bpy.context.scene.frame_set(i)
        raiz = ob.pose.bones["Root"].matrix @ ob.data.bones["Root"].matrix_local.inverted()
        D, pos = {}, {}
        for b in rig.order:
            m = raiz.inverted() @ ob.pose.bones[b].matrix
            D[b] = m.to_3x3().normalized() @ rig.R[b].transposed()
            pos[b] = m.translation.copy()
        cuadros.append(dict(D=D, pos=pos))
    return cuadros


def ciclos(rig):
    """{dirección: (cuadros, camino)}; todos duran lo mismo y el pie izquierdo pisa en la misma fase."""
    adelante, g = M["marcha"]("walk", rig)
    meta = adelante.alinear(rig, None)
    atras, _ = M["marcha"]("walk", rig, True)
    atras.alinear(rig, meta)
    izquierda = M["costado"]("walk", g, rig)
    izquierda.alinear(rig, meta)
    n, espejo = adelante.n, L["mirror_spec"]
    hechos = {}
    for d, fichas, v in (("forward", adelante.fichas, adelante.paso()), ("back", atras.fichas, atras.paso()), ("left", izquierda.fichas, izquierda.paso()),
                         ("right", lambda u: espejo(izquierda.fichas(u + 0.5)), (-izquierda.paso()[0], 0.0))):
        cuadros, corta = M["resolver"](rig, [fichas(i / n) for i in range(n + 1)], "reposo")
        if corta:
            print("AVISO walk-%s: la pierna no llega en %d cuadros" % (d, corta))
        hechos[d] = cuadros, [(v[0] * i, v[1] * i, 0.0) for i in range(n + 1)]
    for d, grados in DIRECCIONES.items():
        if d not in hechos:
            base, gira = ("forward", grados) if abs(grados) < 90 else ("back", grados - math.copysign(180, grados))
            hechos[d] = M["girar"](rig, *hechos[base], gira, FICHA["giro"])
    return hechos


def ciclos_hechos(rig):
    """Los ciclos que el `.blend` ya trae hechos (`<cuerpo>_marcha.blend`): se leen tal cual, con lo que se les haya corregido."""
    with open(os.path.join(M["CARPETA"], "marcha.json"), encoding="utf-8") as fh:
        medidas = json.load(fh)
    hechos = {}
    for d in DIRECCIONES:
        cuadros, m = leer_accion(rig, "walk-%s-loop" % d), medidas["walk-%s-loop" % d]
        n = len(cuadros) - 1
        hechos[d] = cuadros, [(m["izquierda_m"] * i / n, m["adelante_m"] * i / n, 0.0) for i in range(n + 1)]
    return hechos


def ubicar(rig, cuadros):
    for c in cuadros:
        pos = {}
        for b in rig.order:
            p = rig.par[b]
            pos[b] = c["pos"]["Hips"] if p is None else pos[p] + c["D"][p] @ (rig.ob.data.bones[b].head_local - rig.ob.data.bones[p].head_local)
        c["pos"] = pos


def pisadas(pies, cuadros, ciclo):
    """{pie: [apoya en cada cuadro]}. En un ciclo el último cuadro es el primero."""
    r = {}
    for l in "LR":
        r[l] = [pies.bajo(pies.leer(c, l)) < SUELO for c in cuadros]
        if ciclo:
            r[l] = r[l][:-1]
    return r


def pisa(apoya):
    n = len(apoya)
    return next(i for i in range(n) if apoya[i] and not apoya[i - 1])


def suelta(apoya, desde):
    n = len(apoya)
    return next(j for j in range(1, n) if not apoya[(desde + j) % n])


def transiciones(rig, pies, quieto, vueltas):
    """{nombre: (cuadros, camino, datos)}"""
    clips = {}
    reposo = T.Punta(quieto)
    info = {}
    for d, (cuadros, camino) in vueltas.items():
        ap = pisadas(pies, cuadros, True)
        v = (camino[-1][0] * FPS / (len(cuadros) - 1), camino[-1][1] * FPS / (len(cuadros) - 1))
        info[d] = dict(cuadros=cuadros, v=v, pisa={l: pisa(ap[l]) for l in "LR"}, apoya=ap)

    def punta(d, l):
        """El ciclo `d` justo cuando pisa el pie `l`."""
        i = info[d]
        return T.Punta(i["cuadros"], i["pisa"][l], i["v"], suelta(i["apoya"][T.OTRO[l]], i["pisa"][l]))

    def hacer(nombre, a, b, clavado, giro, segundos, asienta=0.0, entra=None, sale=None):
        cuadros, camino, falta = T.paso(pies, a, b, clavado, giro, segundos, K, FPS, asienta)
        clips[nombre] = cuadros, camino, dict(pie=clavado, giro=giro, falta=falta, entra=entra, sale=sale)

    def fase(d, l):
        return info[d]["pisa"][l]

    def dura(d, l, llega, entre):
        """Lo que tarda en ganar o perder la velocidad del ciclo en el tramo que deja el pie clavado."""
        p = T.Punta(info[d]["cuadros"], fase(d, l), info[d]["v"])
        q = pies.apoyo(pies.leer(p.pose(), clava))
        r = pies.apoyo(pies.leer(quieto[0], clava))
        tramo = (r - q if llega else q - r)
        v = p.v
        return max(entre[0], min(entre[1], 2 * tramo.dot(v) / v.length ** 2)) if v.length else entre[0]

    def avance(pie, giro):
        """Metros que un arranque sobre ese pie, girando, deja al cuerpo hacia donde sale."""
        R = T.rz(math.radians(giro))
        fin = pies.apoyo(pies.leer(quieto[0], pie)) - R @ pies.apoyo(pies.leer(punta("forward", T.OTRO[pie]).pose(), pie))
        return fin.dot(R @ Vector((0, -1, 0)))

    for d in DIRECCIONES:
        for cola, da in (("", "L"), ("-r", "R")):           # arranca con el izquierdo; `-r`, con el derecho
            clava = T.OTRO[da]
            hacer("walk-%s-start%s" % (d, cola), reposo, punta(d, da), clava, 0, dura(d, da, True, K["arranque"]), sale=[d, fase(d, da)])
        for cola, clava in (("", "L"), ("-r", "R")):        # frena sobre el izquierdo recién apoyado; `-r`, sobre el derecho
            hacer("walk-%s-stop%s" % (d, cola), punta(d, clava), reposo, clava, 0, dura(d, clava, False, K["frenada"]), K["asienta"], entra=[d, fase(d, clava)])
            o = CONTRARIA[d]
            hacer("walk-%s-pivot%s" % (d, cola), punta(d, clava), punta(o, T.OTRO[clava]), clava, 0, K["sentido"], entra=[d, fase(d, clava)],
                  sale=[o, fase(o, T.OTRO[clava])])
    for lado, signo, clava in (("left", 1, "R"), ("right", -1, "L")):      # el pie de apoyo es el de adentro del giro contrario (contrato de giro)
        da = T.OTRO[clava]
        for g, s in K["arranque_girando"].items():
            # sobre el pie que deja al cuerpo más lejos hacia donde sale: sobre el otro avanza, vuelve y recién parte
            # (y a un lado y al otro, sobre pies contrarios: el juego espera que uno sea el espejo del otro)
            izquierda = max("LR", key=lambda p: avance(p, int(g)) + avance(T.OTRO[p], -int(g)))
            pie = izquierda if lado == "left" else T.OTRO[izquierda]
            hacer("walk-start-%s-%s" % (lado, g), reposo, punta("forward", T.OTRO[pie]), pie, signo * int(g), s, sale=["forward", fase("forward", T.OTRO[pie])])
        for g, s in K["girando"].items():
            for cola, pie in (("", clava), ("-r", da)):      # `-r`, sobre el otro pie: así se gira en el paso que venga
                hacer("walk-turn-%s-%s%s" % (lado, g, cola), punta("forward", pie), punta("forward", T.OTRO[pie]), pie, signo * int(g), s,
                      entra=["forward", fase("forward", pie)], sale=["forward", fase("forward", T.OTRO[pie])])
        for g, s in K["en_el_lugar"].items():
            hacer("idle-turn-%s-%s" % (lado, g), reposo, reposo, clava, signo * int(g), s)
    return clips, info


def medir(rig, pies, nombre, cuadros, camino, ciclo):
    """Lo que se puede medir: cuánto resbala un pie apoyado, cuánto se hunde y el salto más grande de una articulación entre dos cuadros."""
    n = len(cuadros)
    peor, hunde = 0.0, 0.0
    toca = {"L": [], "R": []}
    for l in "LR":
        antes = None
        for i, c in enumerate(cuadros):
            p = pies.leer(c, l)
            bajo = pies.bajo(p)
            hunde = min(hunde, bajo)
            x, y, th = camino[i]
            mundo = lambda q: Vector((x, -y, 0)) + T.rz(th) @ q
            G = T.rz(p["rumbo"]) @ T.rx(p["cabeceo"])
            puntos = [mundo(p["base"]), mundo(p["tobillo"] + G @ pies.talon)]
            altos = [p["base"].z - pies.alto, puntos[1].z]
            toca[l].append(bajo < SUELO)
            if antes:
                for j in (0, 1):
                    if altos[j] < SUELO and antes[1][j] < SUELO:
                        peor = max(peor, (puntos[j] - antes[0][j]).to_2d().length)
            antes = puntos, altos
    salto, hueso = 0.0, ""
    for i in range(1, n):
        for b in rig.order:
            p = rig.par[b]
            q = [((c["D"][p].transposed() if p else Matrix.Identity(3)) @ c["D"][b]).to_quaternion() for c in cuadros[i - 1:i + 1]]
            g = math.degrees(q[0].rotation_difference(q[1]).angle)
            g = min(g, 360 - g)
            if g > salto:
                salto, hueso = g, "%s@%d" % (b, i)
    return dict(cuadros=n - 1, segundos=round((n - 1) / FPS, 3), izquierda_m=round(camino[-1][0], 3), adelante_m=round(camino[-1][1], 3),
                gira=round(math.degrees(camino[-1][2]), 1), resbala_mm=round(peor * 1000, 1), hunde_mm=round(-hunde * 1000, 1), salto=round(salto, 1), hueso=hueso,
                apoya={l: tramos(toca[l]) for l in "LR"})


def tramos(v):
    r = []
    for i, x in enumerate(v):
        if x and (i == 0 or not v[i - 1]):
            r.append([i, i])
        elif x:
            r[-1][1] = i
    return [[round(a / FPS, 4), round(b / FPS, 4)] for a, b in r]


def tabla(datos, caminos):
    """Lo que el juego necesita para mover el cuerpo con estos clips: la misma tabla que escribe `export_godot.py`, más `rings`, la
    velocidad de cada ciclo hacia su lado (derecha, adelante), que ubica las 8 direcciones de cada marcha en la mezcla."""
    with open(os.path.join(M["CARPETA"], "marcha.json"), encoding="utf-8") as fh:
        medidas = json.load(fh)
    r = dict(fps=FPS, gaits={}, rings={})
    for m in FICHA["marcha"]:
        g = medidas["%s-forward-loop" % m]
        r["gaits"][m] = dict(cycle_seconds=g["segundos"], stride_m=g["adelante_m"], speed_m_s=g["velocidad_m_s"])
        r["rings"][m] = {"%s-%s" % (m, d): [round(-c["izquierda_m"] / c["segundos"], 3), round(c["adelante_m"] / c["segundos"], 3)]
                         for d in DIRECCIONES for c in [medidas["%s-%s-loop" % (m, d)]]}
    r["directions"] = {"left": dict(speed_m_s=medidas["walk-left-loop"]["velocidad_m_s"])}
    ciclo = datos["walk-forward-loop"]["cuadros"]
    for clase, clip in (("turn", "walk-start-right-180"), ("pivot", "walk-turn-right-180")):
        c = caminos[clip]
        v = [math.dist(c[i][:2], c[i - 1][:2]) for i in range(1, len(c))]
        r["gaits"]["walk"][clase] = dict(clip=clip, exit_phase=round(datos[clip]["sale"][1] / ciclo, 4), brake_seconds=round(v.index(min(v)) / FPS, 4) if clase == "pivot" else 0.0)
    return r


def exportar(ob, nombres, ruta):
    datos = ob.animation_data
    datos.action = None
    for pista in list(datos.nla_tracks):
        datos.nla_tracks.remove(pista)
    for n in nombres:
        a = bpy.data.actions[n]
        pista = datos.nla_tracks.new()
        pista.name = n
        pista.strips.new(n, 0, a).action_slot = a.slots[0]
    ob.data.bones["Root"].use_deform = True
    bpy.context.scene.render.fps = FPS
    for o in bpy.data.objects:
        o.select_set(o is ob or o.type == "MESH" and o.find_armature() is ob)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.export_scene.gltf(filepath=ruta, export_format="GLB", use_selection=True, export_animations=True, export_animation_mode="NLA_TRACKS",
                              export_force_sampling=True, export_optimize_animation_size=False, export_skins=True, export_all_influences=True, export_yup=True, export_def_bones=True)


def main():
    ob = bpy.data.objects[L["RIG_NAME"]]
    rig = L["Rig"](ob)
    hechos = "walk-forward-loop" in bpy.data.actions
    if hechos:
        rig.order = [b for b in rig.order if not any(a in b for a in M["AYUDAS"])]
    quieto = leer_accion(rig, "idle-loop")
    if not hechos:
        L["solve"] = M["Piernas"](rig)
        L["solve"] = Brazos(rig, quieto[0])
    pies = T.Pies(rig, L["HEEL_BACK"], L["BALL_FWD"], (rig.T["LeftToes"] - rig.H["LeftToes"]).length)
    vueltas = ciclos_hechos(rig) if hechos else ciclos(rig)
    for cuadros, _ in vueltas.values():
        ubicar(rig, cuadros)
    for b in rig.order:      # desde aquí se escribe: las articulaciones de verdad
        rig.H[b] = ob.data.bones[b].head_local.copy()
    pasos, info = transiciones(rig, pies, quieto, vueltas)
    datos = {}
    todo = {"idle-loop": (quieto, [(0.0, 0.0, 0.0)] * len(quieto), {})}
    todo.update({"walk-%s-loop" % d: (c, r, dict(pisa=info[d]["pisa"])) for d, (c, r) in vueltas.items()})
    todo.update(pasos)
    for a in list(bpy.data.actions):
        bpy.data.actions.remove(a)
    for n, (cuadros, camino, extra) in todo.items():
        ubicar(rig, cuadros)
        L["write_action"](n, cuadros, rig, camino)
        datos[n] = dict(extra, **medir(rig, pies, n, cuadros, camino, n.endswith("-loop")))
        # el empalme: la primera y la última pose contra el ciclo o el reposo que toca
        for clave, i in (("entra", 0), ("sale", -1)):
            if clave not in extra:
                continue
            ref = quieto[0] if extra[clave] is None else vueltas[extra[clave][0]][0][extra[clave][1]]
            peor = max((math.degrees(min(x, 2 * math.pi - x)), b) for b in rig.order for x in [cuadros[i]["D"][b].to_quaternion().rotation_difference(ref["D"][b].to_quaternion()).angle])
            datos[n]["empalme_" + clave] = [round(peor[0], 1), peor[1], round((cuadros[i]["pos"]["Hips"] - ref["pos"]["Hips"]).length * 1000, 1)]
    os.makedirs(os.path.join(AQUI, "work"), exist_ok=True)
    base = os.path.join(AQUI, "work", CUERPO + "_caminar")
    with open(base + ".json", "w", encoding="utf-8") as fh:
        json.dump(datos, fh, indent=1, ensure_ascii=False)
    if hechos:
        with open(os.path.join(AQUI, "work", CUERPO + "_locomotion.json"), "w", encoding="utf-8") as fh:
            json.dump(tabla(datos, {n: t[1] for n, t in todo.items()}), fh, indent=1)
    for n, d in datos.items():
        print("CLIP %-30s %.2f s  izq %+.2f  ad %+.2f  gira %+4.0f | resbala %4.1f  hunde %4.1f  salto %4.1f %-20s falta %3.0f  %s %s" % (
            n, d["segundos"], d["izquierda_m"], d["adelante_m"], d["gira"], d["resbala_mm"], d["hunde_mm"], d["salto"], d["hueso"],
            d.get("falta", 0) * 1000, d.get("empalme_entra", ""), d.get("empalme_sale", "")))
    # los ciclos hechos ya salen en el glb de su marcha (`exportar_marcha.py`): acá van sólo los clips nuevos
    exportar(ob, list(pasos if hechos else todo), base + ".glb")
    L["show_action"](ob, "walk-forward-loop")
    bpy.ops.wm.save_as_mainfile(filepath=base + ".blend", compress=True, copy=True)


main()
