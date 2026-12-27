"""Lleva los clips de la biblioteca a otro cuerpo con el mismo esqueleto humanoide y otras proporciones.

    blender -b --factory-startup --python retarget/llevar.py -- humano magic parkour sword-2h sword-shield

Lee `personajes/goblin/biblioteca/<categoría>/<categoría>.glb`, lo mismo que recibiría cualquiera, y escribe
`personajes/<cuerpo>/<cuerpo>.blend` con todos los clips, y `medidas.json` con lo que quedó mal de cada uno.

Copiar los ángulos no alcanza: con piernas 1,35 veces más largas y brazos 1,2, las manos no llegan adonde deben. Se conserva
lo que el movimiento necesita (`RETARGET.md`):
  1. hacia dónde apunta cada miembro y cómo se dobla, en ejes del cuerpo y no del hueso (`marcos`);
  2. el recorrido, la altura de la cadera y los obstáculos crecen con la pierna;
  3. la distancia de cada suela y cada mano a lo que tiene cerca: lo que tocaba sigue tocando (`acercar`);
  4. la mano que sujeta un arma sigue en el arma, que crece con el brazo (`ARMAS`);
  5. si no se alcanza, se mueve la cadera antes que estirar un miembro (`alcanzar`).
Ejes de Blender: X a la izquierda, -Y al frente, Z arriba.
"""
import json
import os
import sys
import tomllib

import bpy
import numpy as np
from bpy_extras import anim_utils

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)
import manos as M  # noqa: E402
ANIMACION = os.path.dirname(AQUI)
BIBLIOTECA = os.path.join(ANIMACION, "personajes", "goblin", "biblioteca")
FPS = 60
LADOS = ("Left", "Right")
ORDEN = ["Root", "Hips", "Spine", "Chest", "Neck", "Head"] + [l + h for l in LADOS for h in (
    "Shoulder", "UpperArm", "LowerArm", "Hand", "UpperLeg", "LowerLeg", "Foot", "Toes")]
CERCA, TOCA = 0.12, 0.03            # metros del cuerpo de origen: desde dónde empieza a mandar una superficie, y desde dónde manda del todo
ESTIRADO = 0.995                    # parte del largo de un miembro que se puede usar
RECTO = 0.2                 # codo o rodilla a menos de esta parte del miembro de la línea recta: no se le cree del todo
PIE_LIBRE = float(os.environ.get("PIE_LIBRE", 0.25))     # más lejos que esto de todo, la pierna copia los ángulos y no el lugar
PIES_CEDEN = 0.9            # cuánto sueltan los pies cuando las manos sostienen
VUELTAS = 14
SUAVE_CADERA = 5                    # cuadros con que se reparte lo que se corre la cadera
DOS_MANOS = {"sword-2h": ("sword-2h", "Right", "Left")}      # el arma, la mano que la lleva y la que la acompaña
CLAVICULA = 22.0
SUAVE_MANO = 2                      # cuadros con que se suaviza la inclinación de la mano apoyada
GROSOR = 0.07                       # media mano, en largos de mano
CAMBIA = 10                         # cuadros que tarda una mano en cambiar de agarre
ESPEJO = np.array([-1.0, 1.0, 1.0])


def unidad(v):
    return v / max(np.linalg.norm(v), 1e-9)


def marco(largo, otro):
    """Tres ejes: a lo largo, y el segundo lo más cerca posible de `otro`."""
    x = unidad(np.asarray(largo, float))
    y = unidad(np.asarray(otro, float) - x * (np.asarray(otro, float) @ x))
    return np.column_stack([x, y, np.cross(x, y)])


def arco(a, b):
    """El giro más corto que lleva `a` a `b`."""
    a, b = unidad(a), unidad(b)
    v, c = np.cross(a, b), a @ b
    K = np.array([[0, -v[2], v[1]], [v[2], 0, -v[0]], [-v[1], v[0], 0]])
    return np.eye(3) + K + K @ K / (1 + c) if c > -0.9999 else np.eye(3)


def suave(x):
    x = np.clip(x, 0.0, 1.0)
    return x * x * (3 - 2 * x)


class Cuerpo:
    """El reposo de un esqueleto: dónde está cada articulación y los ejes propios de cada miembro."""

    def __init__(self, rig, datos):
        W = rig.matrix_world
        self.H = {b: np.array(W @ rig.data.bones[b].head_local) for b in ORDEN}
        self.padre = {b: rig.data.bones[b].parent.name if rig.data.bones[b].parent else None for b in ORDEN}
        self.R = {b: np.array(rig.data.bones[b].matrix_local.to_3x3()) for b in ORDEN}
        self.base = {b: np.array(rig.data.bones[b].matrix_local) for b in ORDEN}
        H = self.H
        self.marcos, self.suela, self.palma = {}, {}, {}
        for l, s in zip(LADOS, (np.ones(3), ESPEJO)):
            brazo, ante = H[l + "LowerArm"] - H[l + "UpperArm"], H[l + "Hand"] - H[l + "LowerArm"]
            codo = np.cross(brazo, ante)
            palma = np.array(datos["palma"]) * s - np.array(datos["muneca"]) * s if "palma" in datos else ante
            pulgar = np.array(datos["pulgar"]) * s - H[l + "Hand"]
            frente = (H[l + "Toes"] - H[l + "Foot"]) * [1, 1, 0]
            costado = np.cross([0, 0, 1.0], frente)
            self.marcos.update({
                l + "UpperArm": marco(brazo, codo), l + "LowerArm": marco(ante, codo), l + "Hand": marco(palma, pulgar),
                l + "UpperLeg": marco(H[l + "LowerLeg"] - H[l + "UpperLeg"], costado),
                l + "LowerLeg": marco(H[l + "Foot"] - H[l + "LowerLeg"], costado),
                l + "Foot": marco(frente, [0, 0, 1.0]), l + "Toes": marco(frente, [0, 0, 1.0])})
            talon, punta, z = datos["suela"]
            f, bola = unidad(frente), H[l + "Toes"]
            en = lambda y: bola + f * (y - bola[1]) / f[1]
            self.suela[l] = {"talon": np.append(en(talon)[:2], z), "bola": np.append(bola[:2], z), "punta": np.append(en(punta)[:2], z)}
            self.palma[l] = H[l + "Hand"] + unidad(palma) * datos["mano"] * 0.5
            self.dedos = datos["mano"]
        self.largo = {l + m: [np.linalg.norm(H[l + b] - H[l + a]) for a, b in t] for l in LADOS for m, t in (
            ("Arm", (("UpperArm", "LowerArm"), ("LowerArm", "Hand"))), ("Leg", (("UpperLeg", "LowerLeg"), ("LowerLeg", "Foot"))))}
        self.pierna = H["LeftUpperLeg"][2]
        self.brazo = sum(self.largo["LeftArm"])


def cajas_de(ficha, k):
    r = []
    for o in ficha["obstacles"]:
        a, b = (np.array([p[0], -p[2], p[1]]) * k for p in (o["from"], o["to"]))
        r.append((np.minimum(a, b), np.maximum(a, b)))
    return r


def superficies(p, cajas):
    """[(normal, distancia)] de lo que un punto tiene enfrente: el suelo y las caras de los obstáculos."""
    r = [(np.array([0, 0, 1.0]), p[2])]
    for a, b in cajas:
        caras = []
        for eje in range(3):
            for lado, donde in ((-1, a[eje]), (1, b[eje])):
                if not (eje == 2 and lado < 0 and a[2] < 0.01):     # la cara que apoya en el suelo no se toca
                    n = np.zeros(3)
                    n[eje] = lado
                    caras.append((n, lado * (p[eje] - donde)))
        fuera = [(n, d) for n, d in caras if d > 0]
        if not fuera:     # adentro: sale por la cara más cercana
            r.append(max(caras, key=lambda x: x[1]))
        # una cara está enfrente si el punto no queda pasado de su borde
        # y el canto de arriba no es pared: ahí un talón pasa de estar encima a estar al costado
        r += [(n, d) for n, d in fuera if all(e < 0.06 for m, e in fuera if m is not n) and (n[2] or p[2] < b[2] - 0.03)]
    return r


def cara(n, d, p):
    """Una superficie sin el punto: su normal y a qué altura está."""
    return tuple(n), round(float(n @ p - d), 4)


def acercar(suyos, mios, cajas, k, arriba=None, grosor=0.0):
    """Cuánto correr los puntos `mios` para que queden de cada superficie a la distancia de `suyos`, por `k`; cuánto manda; y
    cuánto agarra (lo mismo, contando sólo lo que sostiene desde arriba de un obstáculo).

    Cada punto se compara con su par: el talón con el talón. `arriba` es el dorso del pie: una cara que la suela no pisa
    sólo empuja para no atravesarla, no atrae. `grosor` es media mano: los puntos van por el centro, y la piel es la que toca.
    """
    corre, manda, agarra = np.zeros(3), 0.0, 0.0
    por_cara = {}
    for i, p in enumerate(suyos):
        for n, d in superficies(p, cajas):
            por_cara.setdefault(cara(n, d, p), []).append((d, i))
    for (n, donde), puntos in por_cara.items():
        n, d = np.array(n), min(d for d, _ in puntos)
        w = float(suave((CERCA - d) / (CERCA - TOCA)))
        if w > 0:
            falta = max(d * k, grosor) - min(n @ mios[i] - donde * k for _, i in puntos)
            if arriba is not None:
                pisa = float(suave((n @ arriba - 0.2) / 0.4))
                falta = falta * pisa + max(falta, 0.0) * (1 - pisa)
            corre += n * w * falta
            manda = max(manda, w)
            if n[2] > 0.7 and donde > 0.05:
                agarra = max(agarra, w)
    return corre, manda, agarra


class Pose:
    """Un cuadro del cuerpo de destino: giros desde el reposo (`D`) y lugar de cada articulación."""

    def __init__(self, cuerpo, D, raiz, cadera):
        self.c, self.D, self.toca, self.clavicula = cuerpo, D, {}, {}
        self.P = {"Root": raiz, "Hips": cadera}
        self.poner("Hips")

    def poner(self, desde):
        """Recalcula los lugares de lo que cuelga de `desde`."""
        c = self.c
        listos = {desde}
        for b in ORDEN[2:]:
            p = c.padre[b]
            if p in listos:
                self.P[b] = self.P[p] + self.D[p] @ (c.H[b] - c.H[p])
                listos.add(b)

    def en(self, hueso, reposo):
        return self.P[hueso] + self.D[hueso] @ (reposo - self.c.H[hueso])

    def adelantar_hombro(self, lado, meta):
        """Lo que al brazo le falta lo pone la clavícula, hasta `CLAVICULA` grados."""
        for _ in range(3):
            A, base = self.P[lado + "UpperArm"], self.P[lado + "Shoulder"]
            falta = np.linalg.norm(meta - A) - sum(self.c.largo[lado + "Arm"]) * ESTIRADO
            if falta <= 0:
                return
            va, viene = A - base, A - base + unidad(meta - A) * falta * 1.3
            G = arco(va, viene)
            total = G @ self.D[lado + "Shoulder"]
            if np.trace(total @ self.clavicula.setdefault(lado, self.D[lado + "Shoulder"]).T) < 1 + 2 * np.cos(np.radians(CLAVICULA)):
                return
            self.D[lado + "Shoulder"] = total
            self.poner(lado + "Shoulder")

    def doblar(self, lado, miembro, meta):
        """Codo o rodilla para que la muñeca o el tobillo llegue a `meta`, en el plano en que ya se doblaba. Cuánto faltó."""
        a, m, f = (lado + x for x in (("UpperArm", "LowerArm", "Hand") if miembro == "Arm" else ("UpperLeg", "LowerLeg", "Foot")))
        A, M, F = self.P[a], self.P[m], self.P[f]
        u, v = self.c.largo[lado + miembro]
        hacia = meta - A
        pide = np.linalg.norm(hacia)
        d = np.clip(pide, abs(u - v) * 1.02, (u + v) * ESTIRADO)
        e = unidad(hacia)
        giro = arco(F - A, e)
        lado_ = giro @ (M - A)
        lado_ = lado_ - e * (lado_ @ e)
        # casi recto, el codo no dice hacia dónde se dobla y un milímetro lo da vuelta: ahí manda la bisagra
        bisagra = unidad(np.cross(e, giro @ self.D[a] @ self.c.marcos[a][:, 1]))
        w = float(suave(np.linalg.norm(lado_) / (RECTO * u)))
        lado_ = unidad(lado_) * w + bisagra * (1 - w)
        lado_ = lado_ - e * (lado_ @ e)
        x = (u * u - v * v + d * d) / (2 * d)
        nuevo = A + e * x + unidad(lado_) * np.sqrt(max(u * u - x * x, 0.0))
        final = A + e * d
        self.D[a] = arco(giro @ (M - A), nuevo - A) @ giro @ self.D[a]
        self.D[m] = arco(giro @ (F - M), final - nuevo) @ giro @ self.D[m]
        self.P[m], self.P[f] = nuevo, final
        for b in ORDEN[2:]:
            if self.c.padre[b] == f:
                self.P[b] = self.P[f] + self.D[f] @ (self.c.H[b] - self.c.H[f])
        return max(0.0, pide - (u + v) * ESTIRADO)


def apoyar_manos(mio, poses, cajas, k):
    """La mano apoyada se inclina lo justo para que ni la palma ni los dedos entren en la superficie: gira sobre el medio
    de la palma, que ya está en su lugar, y el brazo la sigue. Los dedos van rectos (agarre `flat`)."""
    cajas = [(a * k, b * k) for a, b in cajas]
    grados = [(c, r) for c in range(-50, 51, 5) for r in range(-20, 21, 5)]
    for l in LADOS:
        L, T, N = mio.marcos[l + "Hand"].T
        medio = mio.palma[l] - mio.H[l + "Hand"]
        puntos = np.array([L * x + T * y + N * z for x in (-0.35, 0.0, 0.2, 0.35, 0.5) for y in (-0.2, 0.0, 0.2) for z in (-GROSOR, GROSOR)]) * mio.dedos
        giros = np.array([giro_de(T, c) @ giro_de(L, r) for c, r in grados])
        nubes = np.einsum("gij,pj->gpi", giros, puntos)
        cuesta = np.array([(c / 50) ** 2 + (r / 20) ** 2 for c, r in grados]) * 1e-5
        pide = np.zeros((len(poses), 3))
        for f, pose in enumerate(poses):
            if pose.toca.get(l, 0.0) <= 0:
                continue
            Q = pose.P[l + "Hand"] + pose.D[l + "Hand"] @ medio + nubes @ pose.D[l + "Hand"].T
            hunde = np.maximum(-Q[..., 2], 0.0)
            for a, b in cajas:
                hunde = np.maximum(hunde, np.minimum(Q - a, b - Q).min(2))
            pide[f, :2] = grados[int(np.argmin((np.maximum(hunde, 0.0) ** 2).max(1) + cuesta))]
        if not pide.any():
            continue
        for pose, (c, r, _) in zip(poses, filtrar(pide, SUAVE_MANO)):
            if abs(c) + abs(r) > 0.1:
                centro = pose.P[l + "Hand"] + pose.D[l + "Hand"] @ medio
                pose.D[l + "Hand"] = pose.D[l + "Hand"] @ giro_de(T, c) @ giro_de(L, r)
                pose.doblar(l, "Arm", centro - pose.D[l + "Hand"] @ medio)


def giro_de(eje, grados):
    a, (x, y, z) = np.radians(grados), eje
    K = np.array([[0, -z, y], [z, 0, -x], [-y, x, 0]])
    return np.eye(3) + np.sin(a) * K + (1 - np.cos(a)) * K @ K


def filtrar(v, n):
    if n < 1:
        return v
    pesos = np.exp(-0.5 * (np.arange(-2 * n, 2 * n + 1) / n) ** 2)
    ancho = np.pad(v, ((2 * n, 2 * n), (0, 0)), mode="edge")
    return np.stack([np.convolve(ancho[:, i], pesos / pesos.sum(), "valid") for i in range(3)], 1)


def leer(rig, accion):
    """(giros desde el reposo, lugares) de cada cuadro del cuerpo de origen."""
    rig.animation_data.action, rig.animation_data.action_slot = accion, accion.slots[0]
    inicio, fin = (round(f) for f in accion.frame_range)
    reposo = {b: np.array((rig.matrix_world @ rig.data.bones[b].matrix_local).to_3x3().normalized()) for b in ORDEN}
    cuadros = []
    for f in range(inicio, fin + 1):
        bpy.context.scene.frame_set(f)
        D, P = {}, {}
        for b in ORDEN:
            m = rig.matrix_world @ rig.pose.bones[b].matrix
            D[b], P[b] = np.array(m.to_3x3().normalized()) @ reposo[b].T, np.array(m.translation)
        cuadros.append((D, P))
    return cuadros


def metas(suyo, mio, D, P, pose, cajas, k, categoria):
    """Adónde van tobillos y muñecas: {(lado, miembro): (lugar, cuánto manda, cuánto agarra)}"""
    r = {}
    for l in LADOS:
        en = lambda hueso, q: P[hueso] + D[hueso] @ (q - suyo.H[hueso])
        suela = [en(l + "Foot", suyo.suela[l]["talon"]), en(l + "Foot", suyo.suela[l]["bola"]), en(l + "Toes", suyo.suela[l]["punta"])]
        Dp, Dt = pose.D[l + "Foot"], pose.D[l + "Toes"]
        # el pie va por la base de los dedos: es lo que queda quieto entre que el talón pisa y la punta despega
        tobillo = suela[1] * k - Dp @ (mio.suela[l]["bola"] - mio.H[l + "Foot"])
        toes = tobillo + Dp @ (mio.H[l + "Toes"] - mio.H[l + "Foot"])
        mia = [tobillo + Dp @ (mio.suela[l][x] - mio.H[l + "Foot"]) for x in ("talon", "bola")] + [toes + Dt @ (mio.suela[l]["punta"] - mio.H[l + "Toes"])]
        corre, _, _ = acercar(suela, mia, cajas, k, D[l + "Foot"][:, 2])
        cerca = min(d for q in suela for _, d in superficies(q, cajas))
        r[l, "Leg"] = tobillo + corre, float(suave((PIE_LIBRE - cerca) / (PIE_LIBRE - TOCA))), 0.0
        # el medio de la palma, los nudillos y las puntas: con dos puntos, una mano en un borde corta la esquina
        partes = (1.0, 1.4, 2.0)
        mano = [en(l + "Hand", suyo.H[l + "Hand"] + x * (suyo.palma[l] - suyo.H[l + "Hand"])) for x in partes]
        Dm = pose.D[l + "Hand"]
        muneca = mano[0] * k - Dm @ (mio.palma[l] - mio.H[l + "Hand"])
        mia = [muneca + x * Dm @ (mio.palma[l] - mio.H[l + "Hand"]) for x in partes]
        corre, manda, agarra = acercar(mano, mia, cajas, k, grosor=GROSOR * mio.dedos)
        r[l, "Arm"] = muneca + corre, manda, agarra
    return r


def lejos_del_mango(suyo, cuadro, agarres, arma, lleva, sigue):
    """A cuánto del eje del arma pasa la otra mano en el original."""
    D, P = cuadro
    palma = lambda l: P[l + "Hand"] + D[l + "Hand"] @ (suyo.palma[l] - suyo.H[l + "Hand"])
    ejes = suyo.marcos[lleva + "Hand"] * [1, 1, 1 if lleva == "Left" else -1]
    eje, d = D[lleva + "Hand"] @ ejes @ np.array(agarres["eje"][arma]), palma(sigue) - palma(lleva)
    return np.linalg.norm(d - eje * (d @ eje))


def acompanar(suyo, mio, D, P, pose, agarres, arma, lleva, sigue):
    """La muñeca de la mano que acompaña, para que su puño quede en el mismo mango que lleva la otra."""
    ficha, ejes = agarres["armas"][arma], {l: np.array(e) for l, e in agarres["ejes"].items()}
    palma = lambda l: P[l + "Hand"] + D[l + "Hand"] @ (suyo.palma[l] - suyo.H[l + "Hand"])
    eje = pose.D[lleva + "Hand"] @ ejes[lleva] @ np.array(agarres["eje"][arma])
    # a qué distancia va por el mango: la del original, agrandada, y sin encimar las manos
    entre = (palma(sigue) - palma(lleva)) @ eje * ficha["escala"]
    entre = -max(-entre, agarres["ancho_mano"])
    puno = pose.en(lleva + "Hand", np.array(ficha["puno"][lleva])) + eje * entre
    return puno - pose.D[sigue + "Hand"] @ (np.array(ficha["puno"][sigue]) - mio.H[sigue + "Hand"])


def dedos_de(ficha, poses, agarres):
    """{hueso: [cuaternión por cuadro]}: qué hacen los dedos en un clip, según `agarres.toml`."""
    n, marcas, r = len(poses), dict(ficha["markers"]), {}
    regla = dict(agarres["reglas"][ficha["category"]])
    regla.update(regla.get("clips", {}).get(ficha["name"], {}))
    marcas.update(inicio=0, fin=n - 1)
    t = np.arange(n)
    for lado in LADOS:
        base = regla[lado.lower()]
        if not ficha["markers"] and "sin_marcas" in regla:
            base = regla["sin_marcas"]
        de = lambda agarre: agarres["poses"][agarre][lado]
        capas = []
        for desde, hasta, agarre, cual in regla.get("entre", []):
            if cual in ("both", lado.lower()) and desde in marcas and hasta in marcas:
                suelta = 3 if agarre == "string" else CAMBIA     # la cuerda se suelta de golpe
                capas.append((agarre, suave((t - marcas[desde]) / CAMBIA) * suave((marcas[hasta] + suelta - t) / suelta)))
        if "contacto" in regla:
            toca = np.array([p.toca.get(lado, 0.0) for p in poses])
            capas.append((regla["contacto"], filtrar(np.repeat(toca[:, None], 3, 1), 2)[:, 0]))
        for b, q in de(base).items():
            Q = np.tile(np.array(q), (n, 1))
            for agarre, w in capas:
                otro = np.array(de(agarre)[b])
                otro = otro * np.where((Q @ otro) < 0, -1, 1)[:, None]
                Q = Q * (1 - w[:, None]) + otro * w[:, None]
                Q /= np.linalg.norm(Q, axis=1)[:, None]
            r[b] = Q
    return r


def llevar(suyo, mio, cuadros, ficha, agarres):
    copia = "COPIA" in os.environ     # sólo los ángulos y el recorrido, sin corregir nada: para saber cuánto aporta lo demás
    k, crece = mio.pierna / suyo.pierna, mio.brazo / suyo.brazo
    cajas = cajas_de(ficha, 1.0)
    medio = lambda c, X: (X["LeftUpperLeg"] + X["RightUpperLeg"]) / 2
    baja = medio(mio, mio.H) - mio.H["Hips"]
    giros, caderas = [], []
    for D, P in cuadros:
        D1 = {b: D[b] @ suyo.marcos[b] @ mio.marcos[b].T if b in mio.marcos else D[b].copy() for b in ORDEN}
        giros.append(D1)
        caderas.append(medio(suyo, P) * k - D1["Hips"] @ baja)
    caderas = np.array(caderas)

    def armar(f, corre):
        return Pose(mio, {b: m.copy() for b, m in giros[f].items()}, cuadros[f][1]["Root"] * k, caderas[f] + corre)
    # lo que no se alcanza lo pone la cadera, repartido en el tiempo para que no salte
    corrida = np.zeros_like(caderas)
    for _ in range(0 if copia else VUELTAS):
        falta = np.zeros_like(caderas)
        for f, (D, P) in enumerate(cuadros):
            pose = armar(f, corrida[f])
            todas = metas(suyo, mio, D, P, pose, cajas, k, ficha["category"])
            agarra = max(todas[l, "Arm"][2] for l in LADOS)
            for (l, m), (meta, manda, _) in todas.items():
                if m == "Leg":     # colgado no alcanzan a la vez las manos y los pies: mandan las manos
                    manda *= 1 - PIES_CEDEN * agarra
                A = pose.P[l + ("UpperArm" if m == "Arm" else "UpperLeg")]
                v = meta - A
                sobra = np.linalg.norm(v) - sum(mio.largo[l + m]) * ESTIRADO
                if sobra > 0 and manda > 0:
                    falta[f] += unidad(v) * sobra * manda * 0.6
        if np.linalg.norm(falta, axis=1).max() < 0.004:
            break
        corrida += filtrar(falta, SUAVE_CADERA)
    sostiene = ficha["category"] in DOS_MANOS and lejos_del_mango(suyo, cuadros[0], agarres, *DOS_MANOS[ficha["category"]]) < 0.08     # hay clips que sólo mueven los pies
    poses, medidas = [], {"cadera_corrida_cm": 100 * float(np.linalg.norm(corrida, axis=1).max())}
    armadas = [armar(f, corrida[f]) for f in range(len(cuadros))]
    peor = {"pie_no_llega_cm": 0.0, "mano_no_llega_cm": 0.0, "mano_del_arma_cm": 0.0}
    for f, (D, P) in enumerate(cuadros):
        pose = armadas[f]
        for (l, m), (meta, manda, _) in metas(suyo, mio, D, P, pose, cajas, k, ficha["category"]).items():
            if m == "Arm":
                pose.toca[l] = manda
            if manda > 0 and not copia:
                punta = l + ("Hand" if m == "Arm" else "Foot")
                falta = pose.doblar(l, m, pose.P[punta] * (1 - manda) + meta * manda)
                cual = "mano_no_llega_cm" if m == "Arm" else "pie_no_llega_cm"
                peor[cual] = max(peor[cual], 100 * falta * manda)
        if ficha["category"] in DOS_MANOS and not copia and sostiene:
            sigue = DOS_MANOS[ficha["category"]][2]
            meta = acompanar(suyo, mio, D, P, pose, agarres, *DOS_MANOS[ficha["category"]])
            pose.adelantar_hombro(sigue, meta)
            falta = pose.doblar(sigue, "Arm", meta)
            peor["mano_del_arma_cm"] = max(peor["mano_del_arma_cm"], 100 * falta)
        elif ficha["category"] in DOS_MANOS and sostiene:
            sigue = DOS_MANOS[ficha["category"]][2]
            peor["mano_del_arma_cm"] = max(peor["mano_del_arma_cm"], 100 * np.linalg.norm(
                acompanar(suyo, mio, D, P, pose, agarres, *DOS_MANOS[ficha["category"]]) - pose.P[sigue + "Hand"]))
        poses.append(pose)
    if not copia and ficha["category"] not in DOS_MANOS:
        apoyar_manos(mio, poses, cajas, k)
    medidas.update(peor)
    medidas.update(revisar(suyo, mio, cuadros, poses, cajas, k))
    return poses, {n: round(float(v), 2) for n, v in medidas.items()}


def revisar(suyo, mio, cuadros, poses, cajas, k):
    """Lo que un ojo vería mal: un pie quieto que ahora resbala, algo que atraviesa, una mano que ya no toca."""
    r = {"pie_resbala_cm": 0.0, "suela_hundida_cm": 0.0, "mano_lejos_cm": 0.0}
    antes = {}

    def contra(a, b, hasta):
        """De cada superficie que el original tenía a menos de `hasta`: (a qué distancia debía estar, a cuál está)"""
        for n, d in superficies(a, cajas):
            if d < hasta:
                yield d * k, float(n @ b - cara(n, d, a)[1] * k)
    for (D, P), pose in zip(cuadros, poses):
        for l in LADOS:
            for x, hueso in (("talon", "Foot"), ("bola", "Foot"), ("punta", "Toes")):
                a = P[l + hueso] + D[l + hueso] @ (suyo.suela[l][x] - suyo.H[l + hueso])
                b = pose.en(l + hueso, mio.suela[l][x])
                for debe, esta in contra(a, b, CERCA):
                    r["suela_hundida_cm"] = max(r["suela_hundida_cm"], 100 * (max(-esta, 0) - max(-debe, 0)))
                if x == "bola":
                    toca = any(d < 0.02 for _, d in superficies(a, cajas))
                    if l in antes and toca and np.linalg.norm(a - antes[l][0]) < 0.004:
                        r["pie_resbala_cm"] = max(r["pie_resbala_cm"], 100 * float(np.linalg.norm(b - antes[l][1]) - k * np.linalg.norm(a - antes[l][0])))
                    antes[l] = a, b
            a = P[l + "Hand"] + D[l + "Hand"] @ (suyo.palma[l] - suyo.H[l + "Hand"])
            b = pose.en(l + "Hand", mio.palma[l])
            for debe, esta in contra(a, b, TOCA):
                r["mano_lejos_cm"] = max(r["mano_lejos_cm"], 100 * max(0.0, abs(esta - max(debe, GROSOR * mio.dedos)) - (0.0 if esta > debe else GROSOR * mio.dedos)))
    return r


def escribir(rig, mio, nombre, poses):
    accion = bpy.data.actions.get(nombre) or bpy.data.actions.new(nombre)
    accion.use_fake_user = True
    ranura = accion.slots[0] if len(accion.slots) else accion.slots.new(id_type="OBJECT", name=rig.name)
    bolsa = anim_utils.action_ensure_channelbag_for_slot(accion, ranura)
    for c in list(bolsa.fcurves):
        bolsa.fcurves.remove(c)
    valores = {}
    from mathutils import Matrix
    for pose in poses:
        M = {}
        for b in ORDEN:
            m = np.eye(4)
            m[:3, :3], m[:3, 3] = pose.D[b] @ mio.R[b], pose.P[b]
            M[b] = m
            p = mio.padre[b]
            base = np.linalg.inv(mio.base[b]) @ (mio.base[p] @ np.linalg.inv(M[p]) if p else np.eye(4)) @ m
            q = Matrix(base[:3, :3].tolist()).to_quaternion()
            v = valores.setdefault(b, ([], []))
            if v[0] and v[0][-1].dot(q) < 0:
                q.negate()
            v[0].append(q)
            v[1].append(base[:3, 3])
    t = np.arange(len(poses), dtype=float)

    def curva(camino, i, hueso, v):
        c = bolsa.fcurves.new(camino, index=i, group_name=hueso)
        c.keyframe_points.add(len(v))
        c.keyframe_points.foreach_set("co", np.column_stack([t, v]).ravel())
        c.keyframe_points.foreach_set("interpolation", [1] * len(v))
        c.update()
    for b, (giros, lugares) in valores.items():
        rig.pose.bones[b].rotation_mode = "QUATERNION"
        for i in range(4):
            curva('pose.bones["%s"].rotation_quaternion' % b, i, b, [q[i] for q in giros])
        if b in ("Root", "Hips"):
            for i in range(3):
                curva('pose.bones["%s"].location' % b, i, b, [v[i] for v in lugares])
    accion.use_frame_range = True
    accion.frame_start, accion.frame_end = 0, len(poses) - 1
    accion.use_cyclic = nombre.endswith("-loop")


def escribir_dedos(rig, nombre, dedos):
    accion = bpy.data.actions[nombre]
    bolsa = anim_utils.action_ensure_channelbag_for_slot(accion, accion.slots[0])
    for b, Q in dedos.items():
        rig.pose.bones[b].rotation_mode = "QUATERNION"
        quieto = np.abs(Q - Q[0]).max() < 1e-5
        for i in range(4):
            v = Q[:1, i] if quieto else Q[:, i]
            c = bolsa.fcurves.new('pose.bones["%s"].rotation_quaternion' % b, index=i, group_name=b)
            c.keyframe_points.add(len(v))
            c.keyframe_points.foreach_set("co", np.column_stack([np.arange(len(v)), v]).ravel())
            c.keyframe_points.foreach_set("interpolation", [1] * len(v))
            c.update()


def abrir_cuerpo(datos):
    """El esqueleto y las piezas del cuerpo de destino, sin las acciones que traía."""
    ruta = os.path.normpath(os.path.join(ANIMACION, datos["archivo"]))
    quiere = [datos["esqueleto"]] + datos.get("piezas", [])
    with bpy.data.libraries.load(ruta) as (hay, trae):
        if "piezas" not in datos:      # sin lista, todo lo que haya en el archivo
            quiere += [o for o in hay.objects if o != datos["esqueleto"]]
        faltan = set(quiere) - set(hay.objects)
        if faltan:
            raise SystemExit("%s no tiene %s" % (ruta, ", ".join(sorted(faltan))))
        trae.objects = quiere
    for o in trae.objects:
        bpy.context.scene.collection.objects.link(o)
        o.hide_render = False
        o.hide_set(False)
    rig = bpy.data.objects[datos["esqueleto"]]
    if datos.get("ayudas"):      # las reglas de los huesos de ayuda viven en el esqueleto
        rig.animation_data.action = None
    else:
        rig.animation_data_clear()
    for a in list(bpy.data.actions):
        bpy.data.actions.remove(a)
    for b in rig.pose.bones:
        b.matrix_basis.identity()
    for pieza, alto in datos.get("corta", {}).items():
        import bmesh
        malla = bpy.data.objects[pieza].data
        bm = bmesh.new()
        bm.from_mesh(malla)
        bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.calc_center_median().z < alto], context="FACES")
        bm.to_mesh(malla)
        bm.free()
    return rig, M.poner_dedos(rig, bpy.data.objects[datos["piel"]], datos["pulgar"]) if "piel" in datos else None


def main():
    nombre, *categorias = sys.argv[sys.argv.index("--") + 1:]
    with open(os.path.join(AQUI, "cuerpos.toml"), "rb") as fh:
        cuerpos = tomllib.load(fh)
    with open(os.path.join(BIBLIOTECA, "manifest.json"), encoding="utf-8") as fh:
        fichas = {c["name"]: c for c in json.load(fh)["clips"]}
    bpy.ops.wm.read_factory_settings(use_empty=True)
    escena = bpy.context.scene
    escena.render.fps = FPS
    rig, _ = abrir_cuerpo(cuerpos[nombre])
    dedos, agarres = "piel" in cuerpos[nombre], {}
    if dedos:
        with open(os.path.join(ANIMACION, "personajes", nombre, "agarres.json"), encoding="utf-8") as fh:
            agarres = json.load(fh)
    elif set(categorias) & set(DOS_MANOS):
        raise SystemExit("%s no tiene dedos ni agarres: no puede llevar un arma a dos manos" % nombre)
    with open(os.path.join(AQUI, "agarres.toml"), "rb") as fh:
        agarres["reglas"] = tomllib.load(fh)
    with open(os.path.join(AQUI, "armas.json"), encoding="utf-8") as fh:
        agarres["eje"] = {n: a["eje"] for n, a in json.load(fh).items()}
    mio, medidas = Cuerpo(rig, cuerpos[nombre]), {}
    solo = os.environ.get("SOLO", "").split()
    cual, tandas = (int(x) for x in os.environ.get("TANDA", "0/1").split("/"))
    toca = {c["name"] for c in sorted((c for c in fichas.values() if c["category"] in categorias and (not solo or c["name"] in solo)),
                                     key=lambda c: (c["category"] == "parkour", c["frames"]))[cual::tandas]}
    for categoria in categorias:
        antes, objetos = set(bpy.data.actions), set(bpy.data.objects)
        bpy.ops.import_scene.gltf(filepath=os.path.join(BIBLIOTECA, categoria, categoria + ".glb"))
        nuevos = [o for o in bpy.data.objects if o not in objetos]
        otro = next(o for o in nuevos if o.type == "ARMATURE")
        for pista in list(otro.animation_data.nla_tracks):
            otro.animation_data.nla_tracks.remove(pista)
        suyo = Cuerpo(otro, cuerpos["goblin"])
        leidos = {a.name.split(".")[0]: leer(otro, a) for a in set(bpy.data.actions) - antes if a.name in toca}
        for a in set(bpy.data.actions) - antes:
            bpy.data.actions.remove(a)
        for o in nuevos:
            bpy.data.objects.remove(o)
        for clip, cuadros in sorted(leidos.items()):
            poses, medidas[clip] = llevar(suyo, mio, cuadros, fichas[clip], agarres)
            escribir(rig, mio, clip, poses)
            if dedos:
                escribir_dedos(rig, clip, dedos_de(fichas[clip], poses, agarres))
            print("LLEVADO %-28s %s" % (clip, medidas[clip]), flush=True)
    salida = os.path.join(ANIMACION, "personajes", nombre)
    os.makedirs(salida, exist_ok=True)
    datos = dict(escala=round(float(mio.pierna / suyo.pierna), 4), escala_del_arma=round(float(mio.brazo / suyo.brazo), 4), clips=medidas)
    rig["escala"], rig["escala_del_arma"] = datos["escala"], datos["escala_del_arma"]
    parte = os.environ.get("PARTE", "") + ("_%d" % cual if tandas > 1 else "")
    with open(os.path.join(salida, "medidas%s.json" % parte), "w", encoding="utf-8") as fh:
        json.dump(datos, fh, indent=1, ensure_ascii=False)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(salida, nombre + parte + ".blend"), compress=True)



def juntar(nombre, *partes):
    """Une lo que hizo cada tanda en un solo archivo."""
    salida = os.path.join(ANIMACION, "personajes", nombre)
    bpy.ops.wm.open_mainfile(filepath=os.path.join(salida, nombre + partes[0] + ".blend"), load_ui=False)
    datos = None
    for parte in partes:
        if parte != partes[0]:
            with bpy.data.libraries.load(os.path.join(salida, nombre + parte + ".blend")) as (hay, trae):
                trae.actions = hay.actions
            for a in trae.actions:
                a.use_fake_user = True
        with open(os.path.join(salida, "medidas%s.json" % parte), encoding="utf-8") as fh:
            suyo = json.load(fh)
        if datos:
            datos["clips"].update(suyo["clips"])
        datos = datos or suyo
    datos["clips"] = dict(sorted(datos["clips"].items()))
    destino = partes[0].rsplit("_", 1)[0]
    with open(os.path.join(salida, "medidas%s.json" % destino), "w", encoding="utf-8") as fh:
        json.dump(datos, fh, indent=1, ensure_ascii=False)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(salida, nombre + destino + ".blend"), compress=True)
    for parte in partes:
        for ruta in (nombre + parte + ".blend", "medidas%s.json" % parte):
            os.remove(os.path.join(salida, ruta))
    print("JUNTOS", len(datos["clips"]), "clips;", len(bpy.data.actions), "acciones")


if __name__ == "__main__":
    if "--juntar" in sys.argv:
        juntar(*sys.argv[sys.argv.index("--juntar") + 1:])
    else:
        main()
