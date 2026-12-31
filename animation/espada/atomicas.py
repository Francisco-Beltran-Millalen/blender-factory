"""Arma los clips de una sola acción de espada larga, según `atomicas.toml`, con las manijas del corrector.

    blender -b personajes/humano/humano_longsword.blend --python-exit-code 1 --python espada/atomicas.py -- <salida.blend> [guardias=<corregidas.blend>]

Las guardias son poses con nombre propio, en `poses/guard-<cuál>.json`: son la fuente de verdad y todos los golpes las heredan.
Con `guardias=` primero se guardan ahí las de ese archivo. Junto a la salida queda `<salida>_guardias.blend`, con las tres guardias para corregirlas.
Después, `python3 espada/atomicas_empaquetar.py` corta y mide. El archivo de entrada no se escribe.
"""
import json
import math
import os
import shutil
import sys
import tomllib

import bpy
import numpy as np
from mathutils import Matrix, Quaternion, Vector

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(AQUI), "corrector"))
import corregir_animaciones  # noqa: E402
from corregir_animaciones.motor import agarre, al_dia, curvas as K, envio, manijas as M, poses as P  # noqa: E402
from corregir_animaciones.motor import convertir as V  # noqa: E402

PREFIJO, COMO, CRUDO = "longsword-", "longsword-slash-right", os.path.join(AQUI, "work", "crudo")
SUELTAS = ("cadera", "cabeza", "cuello", "pie-izq", "pie-der")      # no cuelgan de otra manija: se corren con el cuerpo
PIERNAS = ("cadera", "pie-izq", "pie-der", "rodilla-izq", "rodilla-der")
PIES = {"izq": "pie-izq", "der": "pie-der"}
DEDOS_PIE = {"pie-izq": "LeftToes", "pie-der": "RightToes"}
LEVANTA, CORTO, PASO = .07, .03, 14             # metros que sube un pie, desde cuántos metros es un paso, y cuadros que toma
ESTIRA, TALON, SUELO = .985, 54, .11           # cuánto se estira una pierna, grados que sube un talón, y metros de la punta al suelo
PASO_MANO, SUAVE_MANO = 10, 9                   # grados entre los giros que se prueban, y los que la mano puede girar por cuadro sin que cueste
VUELTA = 96                                     # cuadros de un vaivén
DESDE_EL_CODO = .8                              # parte del balanceo de la espada que sale del codo y no de la muñeca
HOLGURA = 40                                    # grados que conserva la rodilla al apoyar un pie que flotaba
PLANO = 12                                      # grados: un pie menos inclinado que esto se da por plano
VAIVEN = {"poses": 8, "peso": .046, "costado": .012, "hunde": .032, "puno": .024,       # metros
          "cadera": 4.0, "pecho": 3.4, "dobla": 3.2, "punta": 12.0}                        # grados


class Fuente:
    """Un clip del archivo, o uno de `poses/`, leído como poses de manijas en cualquier cuadro."""

    def __init__(self, ob, nombre):
        if nombre.startswith("poses/"):
            with np.load(os.path.join(AQUI, nombre + ".npz")) as d:
                self.poses, self.claves = json.loads(str(d["poses"])), V.con_rodillas(ob, V.con_hombros(ob, {h: d[h].astype(float) for h in d.files if h != "poses"}))
            return
        a = bpy.data.actions[nombre]
        n = K.largo(a) + 1
        if len(a.golpe_poses):
            self.claves, self.poses = {}, [(p.name, p.cuadro, p.papel) for p in a.golpe_poses]
            for fc in K.curvas(a):
                h = fc.data_path.split('"')[1]
                self.claves.setdefault(h, np.tile([0, 0, 0, 1.0, 0, 0, 0], (n, 1)))[:, fc.array_index + (0 if fc.data_path.endswith("location") else 3)] = [fc.evaluate(c) for c in range(n)]
            V.con_rodillas(ob, V.con_hombros(ob, self.claves))
        else:
            P.mostrar(ob, a)
            G = P.muestrear(ob, M.del_juego(ob), range(n))
            self.claves, self.poses = {h: K.numeros(b) for h, b in V.propias(ob, G).items()}, []

    def __getitem__(self, cuadro):
        return {h: v[cuadro].copy() for h, v in self.claves.items()}


def reposo(ob, h):
    return ob.data.bones[h].matrix_local


def lugar(ob, pose, h):
    """Dónde está una manija que no cuelga de otra."""
    return reposo(ob, h) @ Vector(pose[h][:3])


def bola(ob, pose, pie):
    """La base de los dedos: lo que queda en el suelo cuando el pie gira o levanta el talón."""
    lado, b = "Left" if pie == "pie-izq" else "Right", ob.data.bones
    dedos = b[lado + "Foot"].matrix_local.inverted() @ b[lado + "Toes"].head_local
    return reposo(ob, pie) @ Matrix.LocRotScale(Vector(pose[pie][:3]), Quaternion(pose[pie][3:]).normalized(), None) @ dedos


def plantar(ob, pose, sobre, pie):
    """El pie conserva su giro, con los dedos donde los tiene en `sobre`."""
    falta = bola(ob, sobre, pie) - bola(ob, pose, pie)
    pose[pie] = pose[pie].copy()
    pose[pie][:3] += np.array(reposo(ob, pie).to_3x3().inverted() @ falta)


def correr(ob, pose, paso):
    """El cuerpo entero `paso` metros más allá, sin cambiar de postura."""
    p = {h: v.copy() for h, v in pose.items()}
    for h in SUELTAS:
        p[h][:3] += np.array(reposo(ob, h).to_3x3().inverted() @ Vector(paso))
    return p


def plano(v):
    return Vector((v.x, v.y, 0))


def calzar(ob, pose, sobre, pie):
    """Lleva `pose` adonde su `pie` cae sobre el de la pose `sobre`."""
    return correr(ob, pose, plano(bola(ob, sobre, PIES[pie]) - bola(ob, pose, PIES[pie])))


def con(pose, otra, manijas):
    return {h: (otra if h in manijas else pose)[h].copy() for h in pose}


def mezcla(a, b, t, manijas=None):
    """De `a` a `b`, con el giro por el camino corto."""
    p = {}
    for h in a:
        u = t if manijas is None or h in manijas else 0
        qa, qb = Quaternion(a[h][3:]).normalized(), Quaternion(b[h][3:]).normalized()
        if qa.dot(qb) < 0:
            qb = -qb
        p[h] = np.r_[a[h][:3] * (1 - u) + b[h][:3] * u, qa.slerp(qb, u)]
    return p


def con_pasos(ob, claves):
    """Un pie que cambia de lugar entre dos poses se levanta: una pose más en el medio. Si cambian los dos, sale uno y después el otro."""
    orden = sorted(claves)
    for a, b in zip(orden, orden[1:]):
        va = {p: plano(bola(ob, claves[b], p) - bola(ob, claves[a], p)).length for p in PIES.values()}
        mueven = sorted((p for p in va if va[p] > CORTO), key=lambda p: -va[p])
        alto = [max(bola(ob, claves[c], p).z for c in (a, b)) - ob.data.bones[DEDOS_PIE[p]].head_local.z for p in mueven]      # los dedos: con el talón arriba sigue apoyado
        if not mueven or b - a < 4 or max(alto) > .06:
            continue
        cortes = np.linspace(a, b, len(mueven) + 1).round().astype(int)
        base = claves[a]
        for i, p in enumerate(mueven):
            largo = cortes[i + 1] - cortes[i]
            for c, t, sube in ((cortes[i] + round(largo * .25), .08, LEVANTA * .6), (cortes[i] + round(largo * .5), .5, LEVANTA),
                               (cortes[i] + round(largo * .75), .92, LEVANTA * .6), (cortes[i + 1], 1, 0)):      # primero sube, después viaja
                if c >= b or c in claves and c != cortes[i + 1]:
                    continue
                pose = mezcla(claves[a], claves[b], (c - a) / (b - a))
                for q in PIES.values():
                    hecho = 1 if q in mueven[:i] else t if q == p else 0
                    pose[q] = mezcla(base, claves[b], hecho)[q]
                    if q == p:
                        pose[q][:3] += np.array(reposo(ob, q).to_3x3().inverted() @ Vector((0, 0, sube)))
                claves[int(c)] = pose
    return claves


def rumbo_de(ob, pose, h):
    """El giro de la cadera o del pecho en el mundo."""
    m = reposo(ob, "cadera").to_quaternion() @ Quaternion(pose["cadera"][3:]).normalized()
    if h == "pecho":
        m = m @ (reposo(ob, "cadera").inverted() @ reposo(ob, "pecho")).to_quaternion() @ Quaternion(pose["pecho"][3:]).normalized()
    return m


def girar(ob, pose, cadera, pecho):
    """Gira cada uno en ejes del mundo. El pecho se lleva los brazos y la espada; la cadera, nada más que las piernas."""
    antes = rumbo_de(ob, pose, "pecho")
    pose["cadera"] = np.r_[pose["cadera"][:3], reposo(ob, "cadera").to_quaternion().inverted() @ cadera @ rumbo_de(ob, pose, "cadera")]
    base = rumbo_de(ob, pose, "pecho") @ Quaternion(pose["pecho"][3:]).normalized().inverted()
    pose["pecho"] = np.r_[pose["pecho"][:3], base.inverted() @ pecho @ antes]


def lugar_de(ob, pose, cadena):
    """La matriz en el mundo de la última manija de una cadena que parte de la cadera."""
    m, antes = Matrix(), None
    for h in cadena:
        r = reposo(ob, h) if antes is None else reposo(ob, antes).inverted() @ reposo(ob, h)
        lugar_ = pose[h][:3] if h != "pecho" else (0, 0, 0)
        m, antes = m @ r @ Matrix.LocRotScale(Vector(lugar_), Quaternion(pose[h][3:]).normalized(), None), h
    return m


def alcanzar(ob, pose):
    """La pierna que no llega levanta el talón, girando sobre los dedos; si todavía no llega, la cadera cede."""
    b = ob.data.bones
    for pie in PIES.values():
        lado = "Left" if pie == "pie-izq" else "Right"
        cabo = lambda n: b[lado + n].head_local
        largo = ((cabo("UpperLeg") - cabo("LowerLeg")).length + (cabo("LowerLeg") - cabo("Foot")).length) * ESTIRA
        cadera = lugar_de(ob, pose, ["cadera"]) @ reposo(ob, "cadera").inverted() @ cabo("UpperLeg")
        for _ in range(TALON // 3):
            tobillo = lugar(ob, pose, pie)
            if (cadera - tobillo).length <= largo:
                break
            dedos = bola(ob, pose, pie)
            eje = Vector((0, 0, 1)).cross(plano(dedos - tobillo)).normalized()
            q = reposo(ob, pie).to_quaternion()
            pose[pie] = np.r_[pose[pie][:3], q.inverted() @ Quaternion(eje, math.radians(3)) @ q @ Quaternion(pose[pie][3:]).normalized()]
            pose[pie][:3] += np.array(q.inverted() @ (dedos - bola(ob, pose, pie)))
        falta = lugar(ob, pose, pie) - cadera
        if falta.length > largo:
            pose.update({h: v for h, v in correr(ob, pose, falta * (1 - largo / falta.length)).items() if h in ("cadera", "cabeza", "cuello")})


def sin_enterrar(ob, pose):
    """La hoja gira en el puño lo justo para que la punta no pase del suelo."""
    pecho = lugar_de(ob, pose, ["cadera", "pecho"])
    m = lugar_de(ob, pose, ["cadera", "pecho", "espada"])
    puno, hoja = m.translation, m.to_3x3().col[1] * M.LARGO_HOJA
    if puno.z + hoja.z >= SUELO:
        return
    baja = max(-1, min(1, (SUELO - puno.z) / M.LARGO_HOJA))
    llano = plano(hoja).normalized() * math.sqrt(1 - baja * baja) + Vector((0, 0, baja))
    giro = hoja.normalized().rotation_difference(llano)
    r = (pecho @ reposo(ob, "pecho").inverted() @ reposo(ob, "espada")).to_quaternion()
    pose["espada"] = np.r_[pose["espada"][:3], r.inverted() @ giro @ r @ Quaternion(pose["espada"][3:]).normalized()]


def curva(t, puntos):
    """Pasa por `puntos` (tiempo, valor) sin quiebres."""
    if t <= puntos[0][0]:
        return puntos[0][1]
    for (a, x), (b, y) in zip(puntos, puntos[1:]):
        if t <= b:
            u = (t - a) / (b - a)
            return x + (y - x) * u * u * (3 - 2 * u)
    return puntos[-1][1]


def en_el_aire(ob, claves, pie, desde, hasta):
    """Entre qué cuadros está levantado un pie. Si no se levanta, None."""
    orden = [c for c in sorted(claves) if desde <= c <= hasta]
    alto = {c: bola(ob, claves[c], pie).z for c in orden}
    piso, cima = min(alto.values()), max(orden, key=alto.get)
    if alto[cima] - piso < .025:
        return None
    toca = lambda c: alto[c] - piso < .012
    return max([c for c in orden if c < cima and toca(c)], default=desde), min([c for c in orden if c > cima and toca(c)], default=hasta)


def retiempo(claves, papeles, dura):
    """Las mismas poses con otra duración en cada fase."""
    viejo = [0, papeles["CORTE"], papeles["FIN"], max(claves)]
    nuevo = [0, dura[0], dura[0] + dura[1], sum(dura)]
    return {round(float(np.interp(c, viejo, nuevo))): p for c, p in claves.items()}, {"CORTE": nuevo[1], "FIN": nuevo[2]}


def apuntar(ob, pose, cuanto):
    """La punta mira al rival, aunque el pecho siga girando."""
    base = lugar_de(ob, pose, ["cadera", "pecho"]) @ reposo(ob, "pecho").inverted() @ reposo(ob, "espada")
    q = lugar_de(ob, pose, ["cadera", "pecho", "espada"]).to_quaternion()
    giro = Quaternion().slerp((q @ Vector((0, 1, 0))).rotation_difference(Vector((0, -1, .06)).normalized()), cuanto)
    pose["espada"] = np.r_[pose["espada"][:3], base.to_quaternion().inverted() @ giro @ q]


def barrer(ob, pose, cuanto, lado, atras=50, lejos=.46, caida=.16):
    """Brazos estirados y hoja casi horizontal, arrastrada detrás del giro."""
    pecho = lugar_de(ob, pose, ["cadera", "pecho"])
    m = lugar_de(ob, pose, ["cadera", "pecho", "espada"])
    frente = plano((pecho.to_quaternion() @ reposo(ob, "pecho").to_quaternion().inverted()) @ Vector((0, -1, 0))).normalized()
    rumbo = Quaternion((0, 0, 1), math.radians(-lado * atras)) @ frente
    hoja = (rumbo + Vector((0, 0, -caida))).normalized()
    giro = Quaternion().slerp(m.to_3x3().col[1].normalized().rotation_difference(hoja), cuanto)
    puno = m.translation.lerp(pecho.translation + Quaternion((0, 0, 1), math.radians(-lado * atras * .4)) @ frente * lejos + Vector((0, 0, .02)), cuanto)
    base = pecho @ reposo(ob, "pecho").inverted() @ reposo(ob, "espada")
    pose["espada"] = np.r_[base.inverted() @ puno, base.to_quaternion().inverted() @ giro @ m.to_quaternion()]


def con_fuerza(ob, claves, papeles, ficha):
    """La potencia nace en la cadera: se enrosca y se hunde, arranca antes que el pecho y pasa de largo. El abdomen se arquea y se cierra."""
    f, corte, frena, llega = ficha["fuerza"], papeles["CORTE"], papeles["FIN"], max(claves)
    tb = frena - corte
    lado = 1 if ficha["de"] == "right" else -1
    pasa = PIES["der" if ficha["a"] == "left" else "izq"]
    carga, vuelve = [(0, 0), (corte * .6, 1), (corte, .75), (corte + tb * .5, 0)], [(corte + tb * .3, 0), (frena, 1), (frena + 8, 1.12), (frena + 18, .75), (llega, 0)]
    salida = [(corte * .6, -1), (corte, .1), (corte + tb * .45, 1), (frena, 1), (frena + 18, .7), (llega, 0)]
    enrosca = [(0, 0), (corte * .6, 1)]
    queda = PIES["izq" if ficha["a"] == "left" else "der"]
    viaja = {pasa: en_el_aire(ob, claves, pasa, 0, frena) or (corte, corte + tb * .6), queda: en_el_aire(ob, claves, queda, frena, llega) or (frena, llega)}
    for c, p in claves.items():
        if c in (0, llega):
            continue
        cu, vu = curva(c, carga), curva(c, vuelve)
        cadera = f["giro"] * (-curva(c, enrosca) if c <= corte * .6 else curva(c, salida))
        torso = f["giro"] * (-.5 * cu + .55 * vu)
        dobla = f["dobla"][0] * cu + f["dobla"][1] * vu
        z = lambda g: Quaternion((0, 0, 1), math.radians(lado * g))
        x = lambda g: Quaternion((1, 0, 0), math.radians(g))
        girar(ob, p, x(-.3 * dobla) @ z(cadera), x(dobla) @ z(torso))
        largos = {pie: curva(c, [(a, 0), (b, 1)]) * f["zancada"] / 100 for pie, (a, b) in viaja.items()}
        largo = largos[pasa] * .55 + largos[queda] * .45
        mueve = Vector((0, -largo - f["empuja"] / 100 * vu, -(f["baja"][0] * cu + f["baja"][1] * vu) / 100))
        p.update({h: v for h, v in correr(ob, p, mueve).items() if h in ("cadera", "cabeza", "cuello")})
        for pie, l in largos.items():
            p[pie] = correr(ob, p, Vector((0, -l, 0)))[pie]
        alcanzar(ob, p)
        if ficha.get("apunta"):
            apuntar(ob, p, curva(c, [(corte * .6, 0), (corte + tb * .4, 1), (frena + 9, 1), (frena + 24, 0)]))
        sin_enterrar(ob, p)
    if f["zancada"]:
        claves[llega] = correr(ob, claves[llega], Vector((0, -f["zancada"] / 100, 0)))
    return claves


def rodar(ob, pose, grados):
    """El cuerpo entero gira sobre sí mismo; la cadera no cambia de lugar."""
    r, centro = Quaternion((0, 0, 1), math.radians(grados)), plano(lugar(ob, pose, "cadera"))
    p = {h: v.copy() for h, v in pose.items()}
    for h in SUELTAS:
        q = reposo(ob, h).to_quaternion()
        p[h] = np.r_[reposo(ob, h).inverted() @ (r @ (lugar(ob, pose, h) - centro) + centro), q.inverted() @ r @ q @ Quaternion(pose[h][3:]).normalized()]
    return p


def vuelta(ob, ficha, guardias, fuentes):
    """Un tajo que se lleva el cuerpo entero: el pie izquierdo pasa por detrás, después pasa el derecho, y siempre hay uno en el suelo."""
    nombre, carga, sale, fin = ficha["fuente"]
    f, (ta, tb, tc) = fuentes(nombre), ficha["dura"]
    de, corte, frena, llega = guardias[ficha["de"]], ta, ta + tb, ta + tb + tc
    lado, paso = 1 if ficha["de"] == "right" else -1, ficha["avanza"] / 100
    primero, segundo = ("pie-izq", "pie-der") if lado > 0 else ("pie-der", "pie-izq")
    claves = {0: de, round(ta * .55): f[carga]}
    suelo = {p: bola(ob, de, p) for p in PIES.values()}
    acaba = f[fin]
    # dónde pisa cada pie: el segundo se adelanta mientras se avisa; en la vuelta pasa el primero y después el segundo
    planta = Vector((bola(ob, acaba, segundo).x, suelo[primero].y - .12, 0))
    lejos1 = Vector((bola(ob, acaba, primero).x, planta.y - paso * .55, 0))
    final2 = Vector((bola(ob, acaba, segundo).x, lejos1.y + bola(ob, acaba, segundo).y - bola(ob, acaba, primero).y, 0))
    acaba = correr(ob, acaba, plano(final2 - bola(ob, acaba, segundo)))
    pasos = 13
    for i in range(pasos + 1):
        u = i / pasos
        c = corte + round(tb * u)
        local = f[round(curva(u, [(0, sale), (.18, ficha["estira"]), (.72, ficha["estira"] + 1), (1, fin)]))]
        gira = curva(u, [(0, 0), (.5, ficha["vuelta"] / 2), (1, ficha["vuelta"])]) * .35 + ficha["vuelta"] * u * .65
        centro = (planta + suelo[primero]) / 2 + Vector((0, .04, 0))
        hacia = plano(lugar(ob, acaba, "cadera"))
        aqui = centro.lerp(hacia, u)
        p = rodar(ob, local, lado * gira)
        p = {**p, **{h: v for h, v in correr(ob, p, plano(aqui) - plano(lugar(ob, p, "cadera"))).items() if h in ("cadera", "cabeza", "cuello")}}
        barrer(ob, p, curva(u, [(0, 0), (.22, 1), (.72, 1), (.95, 0)]), lado)
        for h, parte in (("cabeza", 1), ("cuello", .5)):                 # la cabeza llega antes que el cuerpo
            q = reposo(ob, h).to_quaternion()
            antes = Quaternion((0, 0, 1), math.radians(lado * 42 * parte * math.sin(math.pi * u)))
            p[h] = np.r_[p[h][:3], q.inverted() @ antes @ q @ Quaternion(p[h][3:]).normalized()]
        t1, t2 = min(1, max(0, (u - .06) / .46)), min(1, max(0, (u - .54) / .42))
        por_fuera = Vector((-lado * .16, 0, 0))
        metas = {primero: plano(suelo[primero]).lerp(lejos1, curva(t1, [(0, 0), (1, 1)])) + por_fuera * math.sin(math.pi * t1),
                 segundo: planta.lerp(final2, curva(t2, [(0, 0), (1, 1)])) + por_fuera * math.sin(math.pi * t2)}
        for pie, t in ((primero, t1), (segundo, t2)):
            alto = suelo[pie].z + .10 * math.sin(math.pi * t)
            falta = Vector((metas[pie].x, metas[pie].y, alto)) - bola(ob, p, pie)
            p[pie][:3] += np.array(reposo(ob, pie).to_3x3().inverted() @ falta)
        claves[c] = p
    claves[frena].update({h: acaba[h].copy() for h in PIES.values()})
    c = round(ta * .55)
    claves[c] = {h: v.copy() for h, v in claves[c].items()}
    plantar(ob, claves[c], de, primero)
    medio = claves[c][segundo]
    falta = plano(suelo[segundo]).lerp(planta, .5) + Vector((0, 0, suelo[segundo].z + .09)) - bola(ob, claves[c], segundo)
    medio[:3] += np.array(reposo(ob, segundo).to_3x3().inverted() @ falta)
    final = calzar(ob, guardias[ficha["a"]], claves[frena], "der" if ficha["a"] == "left" else "izq")
    claves[frena + 9] = mezcla(claves[frena], final, .07, [h for h in final if h not in PIES.values()])
    claves[llega] = final
    return con_pasos(ob, claves), {"CORTE": corte, "FIN": frena}, 1


def escribir(ob, nombre, claves, titulos=None, papeles=None, origen=None):
    """Una acción con manijas y una clave por pose, igual a las que hace el corrector."""
    if nombre in bpy.data.actions:
        bpy.data.actions.remove(bpy.data.actions[nombre])
    a = bpy.data.actions.new(nombre)
    a.use_fake_user, a["origen"] = True, origen or nombre
    ranura, cuadros = a.slots.new("OBJECT", ob.name), sorted(claves)
    densas = {h: np.zeros((cuadros[-1] + 1, 7)) for h in claves[0]}
    antes = None
    for c in cuadros:
        for h, v in claves[c].items():
            densas[h][c] = np.r_[v[:3], -v[3:]] if antes is not None and v[3:] @ densas[h][antes][3:] < 0 else v
        antes = c
    K.escribir(a, ranura, densas, cuadros)
    papeles = papeles or {}
    if titulos is None:
        titulos = dict(zip(cuadros, V.nombrar(cuadros, papeles.get("CORTE"), papeles.get("FIN"))))
    for c in cuadros:
        p = a.golpe_poses.add()
        p.name, p.cuadro, p.papel = titulos.get(c, "Pose"), c, next((k for k, v in papeles.items() if v == c), "NADA")
    return a


def asentada(ob, pose):
    """La misma pose, con lo que se retocó con Punta, Puño y Filo pasado a la manija Espada."""
    posar(ob, pose)
    pb, p = ob.pose.bones["espada"], {h: v.copy() for h, v in pose.items()}
    propia = pb.matrix_basis @ pb.matrix.inverted() @ ob.pose.bones["espada-filo"].matrix
    p["espada"] = np.r_[propia.to_translation(), propia.to_quaternion()]
    p.update({h: np.array([0, 0, 0, 1.0, 0, 0, 0]) for h in M.DE_LA_ESPADA})
    return p


def doblez(ob, pie):
    """Cuántos grados dobla la rodilla en la pose que está puesta. 0 es la pierna estirada."""
    muslo, rodilla, tobillo = (ob.pose.bones[("Left" if pie == "pie-izq" else "Right") + h].head for h in ("UpperLeg", "LowerLeg", "Foot"))
    return math.degrees((rodilla - muslo).angle(tobillo - rodilla))


def apoyada(ob, pose):
    """La misma pose con los pies en el suelo: conservan su lugar y hacia dónde apuntan; el que está casi plano queda plano.
    El cuerpo no se mueve, salvo que un pie flotara: ahí baja la cadera, para que la pierna no se estire al llegar al suelo."""
    posar(ob, pose)
    doblan = {pie: min(doblez(ob, pie), HOLGURA) for pie in PIES.values()}
    p = {h: v.copy() for h, v in pose.items()}
    for pie in PIES.values():
        r = reposo(ob, pie).to_quaternion()
        q = r @ Quaternion(p[pie][3:]).normalized() @ r.inverted()               # el giro del pie en el mundo
        frente = q @ Vector((0, -1, 0))
        if abs(frente.z) < math.sin(math.radians(PLANO)):
            antes, plana = bola(ob, p, pie), Quaternion((0, 0, 1), math.atan2(frente.x, -frente.y))
            p[pie][3:] = r.inverted() @ plana @ r
            p[pie][:3] += np.array(reposo(ob, pie).to_3x3().inverted() @ (antes - bola(ob, p, pie)))
        sobra = bola(ob, p, pie).z - ob.data.bones[DEDOS_PIE[pie]].head_local.z
        p[pie][:3] -= np.array(reposo(ob, pie).to_3x3().inverted() @ Vector((0, 0, sobra)))
    for _ in range(40):
        posar(ob, p)
        if all(doblez(ob, pie) > d - .5 for pie, d in doblan.items()):
            break
        p["cadera"][:3] -= np.array(reposo(ob, "cadera").to_3x3().inverted() @ Vector((0, 0, .003)))
    return p


def ciclo(ob, pose, propio=None):
    """El vaivén de la guardia: el peso va y vuelve entre los pies, el pecho lo sigue y la espada llega última. Empieza y termina en la guardia.
    `propio`: lo que esta guardia cambia de VAIVEN."""
    vaiven = {**VAIVEN, **(propio or {})}
    pies = plano(bola(ob, pose, "pie-izq") - bola(ob, pose, "pie-der"))
    largo, ancho = pies.normalized(), Vector((-pies.y, pies.x, 0)).normalized()
    adelante = largo if largo.y < 0 else -largo
    lado = 1 if pies.y < 0 else -1                                       # con el otro pie delante, los giros van al revés
    pecho_de = lambda p: lugar_de(ob, p, ["cadera", "pecho"])
    posar(ob, pose)
    rodillas = {r: ob.pose.bones[M.copia(r)].head.copy() for r in M.RODILLAS}
    codo_en_pecho = pecho_de(pose).inverted() @ ob.pose.bones["RightLowerArm"].head
    claves = {}
    for i in range(vaiven["poses"] + 1):
        t = i / vaiven["poses"]
        # la guardia es el centro: cada parte se aparta lo mismo a los dos lados. Todas parten de ella y llegan a los extremos `atraso` de vuelta después
        onda = lambda atraso, veces=1: math.sin(2 * math.pi * veces * (t - atraso * (1 - math.cos(2 * math.pi * t)) / 2))
        baja = (1 - math.cos(4 * math.pi * t)) / 2                       # se hunde al cargar cada pie
        p = {h: v.copy() for h, v in pose.items()}
        mueve = adelante * vaiven["peso"] * onda(0) + ancho * vaiven["costado"] * onda(0, 2) - Vector((0, 0, vaiven["hunde"] * baja))
        p["cadera"][:3] += np.array(reposo(ob, "cadera").to_3x3().inverted() @ mueve)
        gira = lambda eje, grados: Quaternion(eje, math.radians(grados))
        girar(ob, p, gira((0, 0, 1), lado * vaiven["cadera"] * onda(0)), gira((0, 0, 1), -lado * vaiven["pecho"] * onda(.05)) @ gira((1, 0, 0), vaiven["dobla"] * onda(.05)))
        base = lugar_de(ob, p, ["cadera", "pecho"]) @ reposo(ob, "pecho").inverted() @ reposo(ob, "espada")
        q = lugar_de(ob, p, ["cadera", "pecho", "espada"]).to_quaternion()
        punta = gira((1, 0, 0), vaiven["punta"] * onda(.1)) @ gira((0, 1, 0), lado * vaiven["punta"] * .5 * onda(.05, 2))
        medio = Quaternion().slerp(punta, DESDE_EL_CODO)               # casi todo el balanceo sale del codo; el resto, de la muñeca
        puno, codo = lugar_de(ob, p, ["cadera", "pecho", "espada"]).translation, pecho_de(p) @ codo_en_pecho
        lleva = base.to_3x3().inverted() @ (medio @ (puno - codo) - (puno - codo) + Vector((0, 0, vaiven["puno"] * onda(.1))))
        p["espada"] = np.r_[p["espada"][:3] + np.array(lleva), base.to_quaternion().inverted() @ punta @ q]
        posar(ob, p)
        for r, meta in rodillas.items():                                 # la rodilla cede con la cadera, pero no se abre ni se cierra
            V.apuntar(ob, r, meta)
            p[r] = valor(ob, r)
        claves[round(VUELTA * t)] = p
    claves[VUELTA] = {h: v.copy() for h, v in pose.items()}
    return claves


def en_bucle(accion):
    """Las curvas saben que el final sigue en el principio: la vuelta no se frena en la unión."""
    for fc in K.curvas(accion):
        fc.modifiers.new("CYCLES")
        fc.update()


def entre_guardias(ob, claves, papeles, ficha, guardias):
    """Un golpe que ya venía entero, puesto sobre las guardias de hoy: cambian sus extremos y el pie de apoyo."""
    apoyo, llega, frena = PIES["izq" if ficha["de"] != "left" else "der"], max(claves), papeles["FIN"]
    de = guardias[ficha["de"]]
    paso = plano(bola(ob, de, apoyo) - bola(ob, claves[0], apoyo))
    claves = {c: correr(ob, p, paso) for c, p in claves.items()}
    claves[0] = de
    claves[llega] = calzar(ob, guardias[ficha["a"]], claves[frena], "der" if ficha["a"] == "left" else "izq")
    pisar_en_guardia(ob, claves, PIES["izq" if ficha["a"] == "left" else "der"], frena, llega)
    return claves


def pisar_en_guardia(ob, claves, pie, frena, llega):
    """El pie que vuelve en la recovery cae donde lo quiere la guardia, en vez de pisar cerca y arrastrarse hasta ella."""
    aire = en_el_aire(ob, claves, pie, frena, llega)
    if not aire:
        return
    sale, pisa = aire
    falta = {c: plano(bola(ob, claves[llega], pie) - bola(ob, claves[c], pie)) for c in claves if pisa <= c < llega}
    if not falta or max(v.length for v in falta.values()) < CORTO:
        return
    primera = falta[min(falta)]
    for c in claves:
        if c in falta:
            claves[c][pie] = claves[llega][pie].copy()
        elif sale < c < pisa:
            claves[c][pie][:3] += np.array(reposo(ob, pie).to_3x3().inverted() @ (primera * ((c - sale) / (pisa - sale))))


def aliviar(ob, claves, limite):
    """Donde una muñeca se dobla más que `limite`, la espada gira sobre el puño lo justo para aflojarla. Los extremos son guardias y no cambian."""
    ejes = [Vector(e) for e in ((1, 0, 0), (0, 1, 0), (0, 0, 1))]
    for c in sorted(claves)[1:-1]:
        posar(ob, claves[c])
        pb = ob.pose.bones["espada"]
        propia = pb.matrix.copy()

        def cuesta(q):
            pb.matrix = Matrix.Translation(propia.translation) @ q.to_matrix().to_4x4() @ Matrix.Translation(-propia.translation) @ propia
            bpy.context.view_layer.update()
            estira = max((ob.pose.bones[l + "Hand"].matrix.translation - ob.pose.bones[m].matrix.translation).length for l, m in agarre.MANOS.values())
            return sum(max(0, agarre.doblada(ob, l) - limite) for l in ("Left", "Right")) + .12 * math.degrees(q.angle) + 2000 * max(0, estira - .004)
        q, paso = Quaternion(), 16
        mejor = cuesta(q)
        if mejor < 1:
            continue
        while paso >= 2:
            pruebas = [Quaternion(e, math.radians(s * paso)) @ q for e in ejes for s in (1, -1)]
            costos = [cuesta(r) for r in pruebas]
            if min(costos) < mejor - .05:
                mejor, q = min(costos), pruebas[costos.index(min(costos))]
            else:
                paso /= 2
        cuesta(q)
        claves[c]["espada"] = valor(ob, "espada")


def golpe(ob, ficha, guardias, fuentes):
    """Guardia, carga, corte y otra guardia, sobre una sola curva: así las tres fases se unen sin saltar ni frenar."""
    nombre, carga, sale, fin = ficha["fuente"]
    f, (ta, tb, tc) = fuentes(nombre), ficha["dura"]
    de, corte, frena, llega = guardias[ficha["de"]], ta, ta + tb, ta + tb + tc
    sentido = 1 if fin > sale else -1
    propias = sorted({c for _, c, _ in f.poses if min(sale, fin) < c < max(sale, fin)})
    medio = propias or [round(sale + (fin - sale) * t) for t in (.3, .55, .8)]
    cuadro = lambda c: round(corte + tb * (c - sale) / (fin - sale))
    claves = {cuadro(c): f[c] for c in [sale, *medio, fin]}
    claves[corte - max(3, round(ta * .28))] = f[carga]
    base = f[fin] if "pies" not in ficha else f[sale]
    paso = plano(bola(ob, de, PIES[ficha["apoyo"]]) - bola(ob, base, PIES[ficha["apoyo"]]))
    claves = {c: correr(ob, p, paso) for c, p in claves.items()}
    if ficha.get("pies") == "guardia":
        quieta = lugar(ob, claves[corte], "cadera")
        for c in claves:
            claves[c] = con(claves[c], de, PIES.values())
            t = min(1, max(0, (c - corte) / tb))
            falta = quieta + Vector((0, -.10 * t, 0)) - lugar(ob, claves[c], "cadera")
            falta.z = 0
            d = correr(ob, claves[c], falta)
            claves[c] = con(claves[c], d, ("cadera", "cabeza", "cuello"))
    apoyo = PIES[ficha["apoyo"]]
    for c in claves:            # hasta que termina el golpe, el pie de apoyo no se arrastra
        plantar(ob, claves[c], de, apoyo)
    claves[0] = de
    primera = min(c for c in claves if c)
    pasa = PIES["der" if ficha["apoyo"] == "izq" else "izq"]
    if primera >= 9 and plano(bola(ob, claves[primera], pasa) - bola(ob, de, pasa)).length > CORTO:       # el pie que pasa primero sube, después viaja
        c = round(primera * .4)
        claves[c] = mezcla(de, claves[primera], .4)
        plantar(ob, claves[c], de, pasa)
        claves[c][pasa][:3] += np.array(reposo(ob, pasa).to_3x3().inverted() @ Vector((0, 0, LEVANTA * .5)))
        plantar(ob, claves[c], de, apoyo)
    acaba = claves[frena]
    delante = "der" if ficha["a"] == "left" else "izq"
    final = calzar(ob, guardias[ficha["a"]], acaba, delante)
    claves[frena + 9] = mezcla(acaba, final, .07, [h for h in acaba if h not in PIES.values()])      # se sostiene: el golpe pesa
    claves[llega] = final
    return con_pasos(ob, claves), {"CORTE": corte, "FIN": frena}, sentido


def ruta_pose(nombre):
    return os.path.join(AQUI, "poses", nombre)


def guardar_guardias(ob, archivo, cuales):
    """Pasa las guardias corregidas en un `.blend` a `poses/`."""
    with bpy.data.libraries.load(os.path.abspath(archivo)) as (hay, trae):
        faltan = [n for n in cuales if f"{PREFIJO}guard-{n}" not in hay.actions]
        if faltan:
            sys.exit(f"{archivo} no trae estas guardias: {', '.join(faltan)}")
        trae.actions = [f"{PREFIJO}guard-{n}" for n in cuales]
    for n, a in zip(cuales, trae.actions):
        pose = Fuente(ob, a.name)[0]
        filas = ",\n".join(f'  "{h}": {json.dumps([round(float(x), 6) for x in v])}' for h, v in sorted(pose.items()))
        with open(ruta_pose(f"guard-{n}.json"), "w") as fh:
            fh.write("{\n" + filas + "\n}\n")
        bpy.data.actions.remove(a)


def posar(ob, pose):
    M.activar(ob, True)
    if ob.animation_data:
        ob.animation_data.action = None
    for h, v in pose.items():
        ob.pose.bones[h].location, ob.pose.bones[h].rotation_quaternion = v[:3], v[3:]
    bpy.context.view_layer.update()


def valor(ob, h):
    return np.r_[ob.pose.bones[h].location, ob.pose.bones[h].rotation_quaternion]


def leer_manos(ob, pose):
    for h in [h for m in agarre.MANOS for h in (m, *agarre.dedos_de(ob, m))]:
        pose[h] = valor(ob, h)
    return pose


def empunada(ob, pose):
    """La misma pose, con las dos manos rodeando el mango. La que ya agarra se queda como está."""
    posar(ob, pose)
    for manija in ("palma-der", "muneca-izq"):
        agarre.empunar(ob, manija)
    return leer_manos(ob, {h: v.copy() for h, v in pose.items()})


def empunadas(ob, claves):
    """Las manos de un clip entero. Los extremos son guardias y no cambian. En las demás poses la mano puede girar alrededor del mango: se elige
    el recorrido que menos dobla la muñeca sin que la mano salte de una pose a la siguiente."""
    cuadros, opciones = sorted(claves), np.arange(-180, 180, PASO_MANO)
    vuelta_ = lambda g: (g + 180) % 360 - 180
    for manija in ("palma-der", "muneca-izq"):
        lado, camino, costo = agarre.MANOS[manija][0], [], None
        altos = []
        for i, c in enumerate(cuadros):
            posar(ob, claves[c])
            agarre.cerrar(ob, lado)
            giro, alto = agarre.como_esta(ob, manija)
            altos.append(agarre.cabe(ob, manija, alto))
            if i in (0, len(cuadros) - 1):
                propio = np.where(np.abs(vuelta_(opciones - giro)) <= PASO_MANO / 2, 0, 1e6)
            else:
                propio = []
                for g in opciones:
                    agarre.dejar(ob, manija, float(g), altos[-1])
                    propio.append((max(0, agarre.doblada(ob, lado) - 25) / 25) ** 2 + (vuelta_(g - giro) / 90) ** 2)
                propio = np.array(propio)
            if costo is None:
                costo = propio
                continue
            salto = vuelta_(opciones[:, None] - opciones[None, :]) / (SUAVE_MANO * (c - cuadros[i - 1]))
            total = costo[None, :] + salto ** 2
            camino.append(total.argmin(1))
            costo = total.min(1) + propio
        k = int(costo.argmin())
        elegidos = [k]
        for desde in reversed(camino):
            k = int(desde[k])
            elegidos.append(k)
        elegidos.reverse()
        for i, c in list(enumerate(cuadros))[1:-1]:
            posar(ob, claves[c])
            agarre.cerrar(ob, lado)
            agarre.dejar(ob, manija, float(opciones[elegidos[i]]), altos[i])
            leer_manos(ob, claves[c])
    for c in cuadros[1:-1]:                     # donde un brazo no alcanza, la espada se acerca al cuerpo
        posar(ob, claves[c])
        for _ in range(8):
            faltas = [ob.pose.bones[l + "Hand"].matrix.translation - ob.pose.bones[meta].matrix.translation for l, meta in agarre.MANOS.values()]
            falta = max(faltas, key=lambda v: v.length)
            if falta.length < .004:
                break
            pb = ob.pose.bones["espada"]
            base = lugar_de(ob, claves[c], ["cadera", "pecho"]) @ reposo(ob, "pecho").inverted() @ reposo(ob, "espada")
            pb.location += base.to_3x3().inverted() @ (falta * 1.05)
            bpy.context.view_layer.update()
        claves[c]["espada"] = valor(ob, "espada")
    return claves


def leer_guardias(ob, fichas):
    guardias = {}
    for n, g in fichas.items():
        with open(ruta_pose(f"guard-{n}.json")) as fh:
            guardias[n] = V.con_rodillas(ob, V.con_hombros(ob, {h: np.array(v, float) for h, v in json.load(fh).items()}))
        guardias[n] = empunada(ob, asentada(ob, apoyada(ob, guardias[n])))
    return guardias


def solo(ob, nombres, salida, muestra):
    """Guarda un archivo que trae estas acciones y ninguna otra."""
    for a in list(bpy.data.actions):
        if a.name not in nombres:
            bpy.data.actions.remove(a)
    P.mostrar(ob, bpy.data.actions[muestra])
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.mode_set(mode="POSE")
    bpy.ops.pose.paths_clear(only_selected=False)          # el recorrido dibujado era de otro clip
    bpy.ops.wm.save_as_mainfile(filepath=salida, copy=True, compress=True)


def main():
    salida, *mas = sys.argv[sys.argv.index("--") + 1:]
    salida = os.path.abspath(salida)
    if not hasattr(bpy.types.Scene, "golpes"):
        corregir_animaciones.register()
    with open(os.path.join(AQUI, "atomicas.toml"), "rb") as fh:
        T = tomllib.load(fh)
    ob = M.rig()
    al_dia.poner_al_dia(ob)
    for dato in mas:
        guardar_guardias(ob, dato.removeprefix("guardias="), list(T["guardia"]))
    hechas, leidas = {}, {}

    def fuentes(n):
        if n not in leidas:
            leidas[n] = Fuente(ob, n)
        return leidas[n]
    guardias = leer_guardias(ob, T["guardia"])
    for n, p in guardias.items():
        hechas[f"guard-{n}-loop"] = ciclo(ob, p, T["guardia"][n].get("vaiven")), None
    delante = {"right": "izq", "high": "izq", "left": "der"}
    for a in guardias:
        for b in guardias:
            if a != b:
                pie = delante[b]
                fin = calzar(ob, guardias[b], guardias[a], "izq" if delante[a] == delante[b] else "der" if pie == "izq" else "izq")
                hechas[f"guard-{a}-to-{b}"] = con_pasos(ob, {0: guardias[a], 24: fin}), None
    for n, g in T["golpe"].items():
        if "entero" in g:
            f = fuentes(g["entero"])
            hechas[n] = {c: f[c] for _, c, _ in f.poses}, {p: c for _, c, p in f.poses if p != "NADA"}
            if "dura" in g:
                hechas[n] = retiempo(*hechas[n], g["dura"])
            hechas[n] = entre_guardias(ob, *hechas[n], g, guardias), hechas[n][1]
        else:
            hechas[n] = (vuelta if "vuelta" in g else golpe)(ob, g, guardias, fuentes)[:2]
        if "fuerza" in g:
            hechas[n] = con_fuerza(ob, {c: {h: v.copy() for h, v in p.items()} for c, p in hechas[n][0].items()}, hechas[n][1], g), hechas[n][1]
    for n, (claves, _) in hechas.items():
        if n.endswith("-loop"):
            continue                        # la mano no cambia de lugar en el mango: la de la guardia sirve para toda la vuelta
        if len(claves) == 2:
            fin = max(claves)
            claves[fin // 2] = mezcla(claves[0], claves[fin], .5)
        ficha = T["golpe"].get(n, {})
        if "entero" in ficha and "fuerza" not in ficha:
            continue                        # corregido a mano: las manos ya están donde van
        empunadas(ob, claves)
        if "alivia" in ficha:
            aliviar(ob, claves, ficha["alivia"])
    nuevas = {}
    for n, (claves, papeles) in hechas.items():
        nuevas[n] = escribir(ob, "nueva-" + n, claves, papeles=papeles, origen=PREFIJO + n)
        if n.endswith("-loop"):
            en_bucle(nuevas[n])
    for a in list(bpy.data.actions):
        if a not in nuevas.values():
            bpy.data.actions.remove(a)
    shutil.rmtree(CRUDO, ignore_errors=True)
    for n, a in nuevas.items():
        a.name = PREFIJO + n
        P.mostrar(ob, a)
        envio.crudo(ob, a, como=COMO, carpeta=CRUDO)
        print("HECHA", a.name, K.largo(a), hechas[n][1] or "", P.revisar(ob, a) or "")
    solo(ob, {a.name for a in nuevas.values()}, salida, PREFIJO + "slash-right")
    quietas = {escribir(ob, f"{PREFIJO}guard-{n}", {0: p}, titulos={0: "Guardia"}).name for n, p in guardias.items()}
    solo(ob, quietas, salida.removesuffix(".blend") + "_guardias.blend", PREFIJO + "guard-right")


main()
