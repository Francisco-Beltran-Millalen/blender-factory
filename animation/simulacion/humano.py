"""Un cuerpo humano a la medida de un personaje, para MuJoCo: los huesos del personaje, las articulaciones de una persona.

Los largos salen del esqueleto del `.glb`; los límites, de `generador/cuerpo.toml`; cuánto acompaña la clavícula al
subir el brazo, de MyoSim; y el peso de cada parte, de de Leva (1996). Cada articulación es un ángulo anatómico con
nombre, y cero es estar de pie con los brazos colgando y los pulgares adelante.

Ejes: los de Blender, X a la izquierda del personaje, -Y al frente, Z arriba.
"""
import os
import sys

import mujoco as mj
import numpy as np

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(AQUI, "..", "generador")]
from revisar_cuerpo import Cuerpo, C  # noqa: E402

A_BLENDER = np.array([[1.0, 0, 0], [0, 0, -1], [0, 1, 0]])
X, Y, Z = np.eye(3)
ADELANTE, ABAJO = -Y, -Z
LADOS = {"Right": 1.0, "Left": -1.0}   # hacia dónde gira cada eje que se refleja
# de Leva 1996, hombres: parte del peso total. El tronco se reparte entre sus tres huesos
PESOS = {"Hips": 0.112, "Spine": 0.163, "Chest": 0.135, "Neck": 0.009, "Shoulder": 0.008,
         "Head": 0.0694, "UpperArm": 0.0271, "LowerArm": 0.0162,
         "Hand": 0.0061, "UpperLeg": 0.1416, "LowerLeg": 0.0433, "Foot": 0.0117, "Toes": 0.002}
# MyoSim (`sternoclavicular` y `acromioclavicular`): la clavícula sube con el brazo, por radián de elevación
CLAVICULA_SUBE = 0.242
# isquiotibiales: con la rodilla recta la cadera no llega al tope. Aproximado: a 90° de cadera, a la rodilla le faltan
# unos 25° para estirarse (prueba AKE, que da por normal hasta 20-32°)
ISQUIO_RECTA, ISQUIO_POR_RODILLA = 78.0, 0.45


def unidad(v):
    return v / np.linalg.norm(v)


def marco(largo, hacia):
    u = unidad(largo)
    s = unidad(hacia - u * (hacia @ u))
    return np.stack([u, s, np.cross(u, s)], axis=1)


def rango(articulacion, movimiento, minimo=None):
    a, b = C.RANGOS[articulacion, movimiento][:2]
    return (minimo if a is None else a), b


def articulaciones():
    """nombre: (hueso, eje, mínimo, máximo) de lo que se puede elegir, en grados y en el orden en que giran."""
    lista = []

    def poner(hueso, nombre, eje, limites, parte=1.0):
        lista.append((nombre, hueso, eje, limites[0], limites[1], parte))
    for nombre, hueso, limites in (("columna", "Spine", None), ("cuello", "Neck", None)):
        poner(hueso, nombre + " flexion", X, rango(nombre, "flexion"), 0.5)
        poner(hueso, nombre + " lado", Y, rango(nombre, "lado"), 0.5)
        poner(hueso, nombre + " giro", Z, rango(nombre, "giro"), 0.5)
    for lado, s in LADOS.items():
        def en(h):
            return lado + h
        poner(en("UpperArm"), "rumbo " + lado, s * Z, (-60.0, 125.0))
        poner(en("UpperArm"), "elevacion " + lado, s * Y, (0.0, 175.0))
        poner(en("UpperArm"), "rotacion " + lado, -s * Z, rango("hombro", "rotacion"))
        poner(en("LowerArm"), "codo " + lado, -X, rango("codo", "flexion", 0.0))
        poner(en("LowerArm"), "antebrazo " + lado, -s * Z, rango("antebrazo", "giro"))
        poner(en("Hand"), "muneca flexion " + lado, -s * Y, (-60.0, 60.0))
        poner(en("Hand"), "muneca menique " + lado, X, (-20.0, 30.0))
        poner(en("UpperLeg"), "cadera flexion " + lado, -X, rango("cadera", "flexion"))
        poner(en("UpperLeg"), "cadera apertura " + lado, s * Y, rango("cadera", "apertura", -25.0))
        poner(en("UpperLeg"), "cadera rotacion " + lado, -s * Z, rango("cadera", "rotacion"))
        poner(en("LowerLeg"), "rodilla " + lado, X, rango("rodilla", "flexion", 0.0))
        poner(en("Foot"), "tobillo " + lado, -X, rango("tobillo", "flexion"))
        poner(en("Foot"), "pie lado " + lado, s * Y, (-20.0, 20.0))
        poner(en("Toes"), "dedos " + lado, -X, (-30.0, 60.0))
    return lista


# radio de giro en metros de lo que es ancho: sin esto girar el tronco no costaría nada
GORDURA = {"Hips": 0.085, "Spine": 0.085, "Chest": 0.095, "Head": 0.08}


class Humano:
    def __init__(self, glb, masa=40.0, pie=(0.060, 0.045), orden=("giro", "inclina", "ladea")):
        self.cuerpo = Cuerpo(glb)
        lugar = {h: A_BLENDER @ p for h, p in self.cuerpo.lugar.items()}
        self.neutro = self._neutro(lugar)
        padres = {"Hips": None, "Spine": "Hips", "Chest": "Spine", "Neck": "Chest", "Head": "Neck"}
        for l in LADOS:
            padres.update({l + "Shoulder": "Chest", l + "UpperArm": l + "Shoulder", l + "LowerArm": l + "UpperArm",
                           l + "Hand": l + "LowerArm", l + "UpperLeg": "Hips", l + "LowerLeg": l + "UpperLeg",
                           l + "Foot": l + "LowerLeg", l + "Toes": l + "Foot"})
        self.padres = padres
        spec = mj.MjSpec()
        spec.compiler.degree = False
        spec.option.gravity = (0.0, 0.0, -9.81)
        cuerpos = {None: spec.worldbody}
        self.fijas = articulaciones()
        for h, p in padres.items():
            d = lugar[h] if p is None else self.neutro[p].T @ (lugar[h] - lugar[p])
            b = cuerpos[h] = cuerpos[p].add_body(name=h, pos=d)
            if p is None:
                for i, eje in enumerate((X, Y, Z)):
                    b.add_joint(name="raiz " + "xyz"[i], type=mj.mjtJoint.mjJNT_SLIDE, axis=eje)
                for n, eje in ((n, {"giro": Z, "inclina": X, "ladea": Y}[n]) for n in orden):
                    b.add_joint(name="raiz " + n, type=mj.mjtJoint.mjJNT_HINGE, axis=eje)
            if h.endswith("Shoulder"):
                b.add_joint(name="clavicula " + h[:-8], type=mj.mjtJoint.mjJNT_HINGE, axis=LADOS[h[:-8]] * Y)
            for nombre, hueso, eje, *_ in self.fijas:
                if hueso == h:
                    if nombre.startswith("rotacion"):
                        l = nombre.split()[1]
                        b.add_joint(name="contra " + l, type=mj.mjtJoint.mjJNT_HINGE, axis=LADOS[l] * Z)
                    b.add_joint(name=nombre, type=mj.mjtJoint.mjJNT_HINGE, axis=eje)
                if {"Spine": "Chest", "Neck": "Head"}.get(hueso) == h:
                    b.add_joint(name=nombre + " 2", type=mj.mjtJoint.mjJNT_HINGE, axis=eje)
            parte = PESOS.get(h) or PESOS.get(h.replace("Left", "").replace("Right", ""))
            if parte:
                centro = self._centro(h, lugar)
                b.explicitinertial = True
                b.mass, b.ipos = parte * masa, centro
                k = max(GORDURA.get(h, 0.02), 0.63 * np.linalg.norm(centro))
                b.inertia = np.full(3, parte * masa * k * k)
        self.spec = spec     # `juez.py` le agrega el suelo
        self.m = spec.compile()
        self.d = mj.MjData(self.m)
        self.masa = float(self.m.body_mass.sum())
        self.id = {h: self.m.body(h).id for h in padres}
        self.nombres = ["raiz x", "raiz y", "raiz z", "raiz giro", "raiz inclina", "raiz ladea"] + [
            a[0] for a in self.fijas]
        self.indice = {n: i for i, n in enumerate(self.nombres)}
        libre = [(-np.inf, np.inf)] * 6
        self.minimo, self.maximo = np.array(libre + [np.radians(a[3:5]) for a in self.fijas]).T
        # las articulaciones que siguen a otra
        n = len(self.nombres)
        self.T = np.zeros((self.m.nv, n))
        for a in range(6):
            self.T[self.m.joint(self.nombres[a]).dofadr[0], a] = 1.0
        for nombre, hueso, _, _, _, parte in self.fijas:
            i = self.indice[nombre]
            self.T[self.m.joint(nombre).dofadr[0], i] = parte
            if parte != 1.0:
                self.T[self.m.joint(nombre + " 2").dofadr[0], i] = 1.0 - parte
        for l in LADOS:
            self.T[self.m.joint("contra " + l).dofadr[0], self.indice["rumbo " + l]] = -1.0
            self.T[self.m.joint("clavicula " + l).dofadr[0], self.indice["elevacion " + l]] = CLAVICULA_SUBE
        # puntos del pie, en los ejes del hueso
        self.puntos = {}
        for l in LADOS:
            t, b = lugar[l + "Foot"], lugar[l + "Toes"]
            fwd = unidad((b - t) * [1, 1, 0])
            lado = np.cross(Z, fwd)
            talon = np.array([t[0], t[1], 0.0]) - fwd * pie[0]
            bola = np.array([b[0], b[1], 0.0])
            self.puntos[l] = {"talon": (l + "Foot", talon - t), "bola a": (l + "Foot", bola + lado * pie[1] * 0.8 - t),
                              "bola b": (l + "Foot", bola - lado * pie[1] * 0.8 - t),
                              "punta": (l + "Toes", bola + fwd * 0.07 - b)}
            # el centro del puño: 5 cm hacia los dedos y 2 hacia la palma
            self.puntos[l]["dedos"] = (l + "Hand", np.array([LADOS[l] * 0.01, -0.02, -0.135]))
            self.puntos[l]["mano"] = (l + "Hand", np.array([LADOS[l] * 0.02, 0.0, -0.055]))
        # brazos más ágiles que el tronco: lo pesado cambia de velocidad más despacio
        self.poner(np.zeros(n))
        M = np.zeros((self.m.nv, self.m.nv))
        mj.mj_fullM(self.m, self.d, M)
        self.inercia = np.sqrt(np.clip(np.diag(self.T.T @ M @ self.T), 1e-4, None))

    def _neutro(self, lugar):
        """Por hueso, el giro que lleva los ejes del modelo (miembros rectos hacia abajo) al reposo del personaje."""
        salida = {}
        recto = marco(ABAJO, ADELANTE)
        for h in C.HUESOS:
            salida[h] = np.eye(3)
        for l in LADOS:
            ua, la, ha = (lugar[l + h] for h in ("UpperArm", "LowerArm", "Hand"))
            brazo, ante = la - ua, ha - la
            salida[l + "UpperArm"] = marco(brazo, ante) @ recto.T
            salida[l + "LowerArm"] = marco(ante, np.cross(np.cross(brazo, ante), ante)) @ recto.T
            mano = A_BLENDER @ self.cuerpo.giro[l + "Hand"][:, 1]
            salida[l + "Hand"] = marco(mano, ADELANTE) @ recto.T
            for h, s in (("UpperLeg", "LowerLeg"), ("LowerLeg", "Foot")):
                salida[l + h] = marco(lugar[l + s] - lugar[l + h], ADELANTE) @ recto.T
        return salida

    def _centro(self, h, lugar):
        """Centro de masa de cada parte en sus ejes (de Leva: a qué altura del segmento cae)."""
        corto = h.replace("Left", "").replace("Right", "")
        sigue = {"UpperArm": ("LowerArm", 0.577), "LowerArm": ("Hand", 0.457), "UpperLeg": ("LowerLeg", 0.41),
                 "LowerLeg": ("Foot", 0.44), "Foot": ("Toes", 0.5), "Hips": ("Spine", 0.2), "Spine": ("Chest", 0.5),
                 "Chest": ("Neck", 0.5)}.get(corto)
        if sigue is None:
            return {"Head": np.array([0, -0.02, 0.10]), "Hand": np.array([0, 0, -0.05]),
                    "Toes": np.array([0, -0.03, 0]), "Neck": np.array([0, 0, 0.04]), "Shoulder": np.zeros(3)}[corto]
        otro = h[:len(h) - len(corto)] + sigue[0]
        return self.neutro[h].T @ (lugar[otro] - lugar[h]) * sigue[1]

    def poner(self, q):
        self.d.qpos[:] = self.T @ q
        mj.mj_kinematics(self.m, self.d)
        mj.mj_comPos(self.m, self.d)
        mj.mj_crb(self.m, self.d)

    def punto(self, hueso, corrido):
        """Lugar en el mundo y cómo cambia con cada articulación."""
        i = self.id[hueso]
        p = self.d.xpos[i] + self.d.xmat[i].reshape(3, 3) @ corrido
        J = np.empty((3, self.m.nv))
        mj.mj_jac(self.m, self.d, J, None, p, i)
        return p, J @ self.T

    def eje(self, hueso, v):
        """Una dirección fija al hueso, en el mundo."""
        i = self.id[hueso]
        w = self.d.xmat[i].reshape(3, 3) @ v
        J = np.empty((3, self.m.nv))
        mj.mj_jac(self.m, self.d, None, J, self.d.xpos[i], i)
        x, y, z = w
        return w, -np.array([[0, -z, y], [z, 0, -x], [-y, x, 0]]) @ J @ self.T

    def centro(self):
        J = np.empty((3, self.m.nv))
        mj.mj_jacSubtreeCom(self.m, self.d, J, 0)
        return self.d.subtree_com[0].copy(), J @ self.T

    def huesos(self, q):
        """Giro desde el reposo y lugar de cada hueso del personaje, en Blender: lo que lee `mostrar.py`."""
        self.poner(q)
        return ({h: self.d.xmat[i].reshape(3, 3) @ self.neutro[h].T for h, i in self.id.items()},
                {h: self.d.xpos[i].copy() for h, i in self.id.items()})

    def pose_glb(self, qs):
        """Un clip entero como lo mide `revisar_cuerpo.py`."""
        cuadros = [self.huesos(q) for q in qs]
        return {h: (np.stack([A_BLENDER.T @ D[h] @ A_BLENDER @ self.cuerpo.giro[h] for D, _ in cuadros]),
                    np.stack([A_BLENDER.T @ P[h] for _, P in cuadros])) for h in self.id}

    def imitar(self, pose, cuerpo, cuadros, partida=None):
        """Los ángulos que repiten un clip de otro esqueleto: iguala hacia dónde apunta cada hueso, no dónde está."""
        q, salida = np.zeros(len(self.nombres)) if partida is None else partida.copy(), []
        azar = np.random.default_rng(0)
        D = {h: A_BLENDER @ g[cuadros] @ cuerpo.giro[h].T @ A_BLENDER.T for h, (g, _) in pose.items()}
        P = {h: p[cuadros] @ A_BLENDER.T for h, (_, p) in pose.items()}
        for f in range(len(cuadros)):
            metas = []
            for h, peso in (("Hips", 1.0), ("Chest", 1.0), ("Head", 0.7), ("LeftFoot", 0.7), ("RightFoot", 0.7)):
                metas += [(h, Z, D[h][f] @ Z, peso), (h, ADELANTE, D[h][f] @ ADELANTE, peso)]
            for l in LADOS:
                for h, s in (("UpperArm", "LowerArm"), ("LowerArm", "Hand"), ("UpperLeg", "LowerLeg"),
                             ("LowerLeg", "Foot")):
                    metas.append((l + h, ABAJO, unidad(P[l + s][f] - P[l + h][f]), 1.0))
                mano0 = A_BLENDER @ cuerpo.giro[l + "Hand"][:, 1]
                pulgar0 = unidad(ADELANTE - mano0 * (ADELANTE @ mano0))
                metas += [(l + "Hand", ABAJO, D[l + "Hand"][f] @ mano0, 0.5),
                          (l + "Hand", ADELANTE, D[l + "Hand"][f] @ pulgar0, 0.5)]
            q, error = self._calzar(metas, q, 15)
            for _ in range(8 if error > 20 or f == 0 else 0):
                otra = azar.uniform(np.maximum(self.minimo, -0.8) * 0.6, np.minimum(self.maximo, 2.0) * 0.6)
                otra, e = self._calzar(metas, otra, 40)
                if e < error - 3:
                    q, error = otra, e
            salida.append(np.append(q, error))
        return np.array(salida)

    def _calzar(self, metas, q, vueltas):
        for _ in range(vueltas):
            self.poner(q)
            H, g = 1e-3 * np.eye(len(q)), 1e-3 * np.where(np.isinf(self.minimo), 0, q)
            for h, v, meta, peso in metas:
                w, J = self.eje(h, v)
                H += peso * J.T @ J
                g += peso * J.T @ (w - meta)
            # una articulación en su tope no empuja a las demás
            sigue = ~(((q <= self.minimo) & (g > 0)) | ((q >= self.maximo) & (g < 0)))
            paso = np.zeros(len(q))
            paso[sigue] = -np.linalg.solve(H[np.ix_(sigue, sigue)], g[sigue])
            paso = np.clip(paso, -0.4, 0.4)
            q = np.clip(q + paso, self.minimo, self.maximo)
            if np.abs(paso).max() < 1e-3:
                break
        self.poner(q)
        return q, max(np.degrees(np.arccos(np.clip(self.eje(h, v)[0] @ meta, -1, 1))) for h, v, meta, _ in metas)
