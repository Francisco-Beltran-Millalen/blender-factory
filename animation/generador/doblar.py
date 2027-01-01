"""Un ciclo de marcha que dobla: el mismo paso, con el camino curvo.

El pie que apoya queda clavado en el suelo mientras el cuerpo da la vuelta sobre él, y en el vuelo se reacomoda para la pisada que viene. De
la misma cuenta salen los arcos (doblan parejo, en ciclo) y los giros de medio ciclo (empiezan y terminan en la marcha recta).

Todo se mide en la marcha de origen: cuándo apoya cada pie, a qué velocidad va y cuánto miden las piernas. No sabe de nombres de clips.
"""
import math

import numpy as np

TOCA = 0.020                   # metros sobre lo más bajo: hasta ahí la punta apoya
ALCANCE = 0.995                # parte de la pierna que se puede estirar
ARRIBA = np.array([0.0, 0.0, 1.0])
# lo que se aparta el cuerpo en la curva más cerrada, hacia adentro. Grados, y metros en `baja` y `entra`
ESTILO = dict(cadera=dict(ladea=5, adelanta=8), pecho=dict(ladea=12, adelanta=14), cabeza=dict(ladea=-6, adelanta=22), baja=0.05, entra=0.05, abre=0.05)
CIERRA = math.radians(90)      # lo que dobla en medio ciclo la curva más cerrada


def giro(eje, a):
    x, y, z = eje
    K = np.array([[0, -z, y], [z, 0, -x], [-y, x, 0]])
    return np.eye(3) + math.sin(a) * K + (1 - math.cos(a)) * K @ K


def plano(x, y, a):
    m = np.eye(4)
    m[:3, :3], m[:2, 3] = giro(ARRIBA, a), (x, y)
    return m


def sstep(t):
    t = min(1.0, max(0.0, t))
    return t * t * (3 - 2 * t)


class Marcha:
    """El ciclo de origen. `huesos`: {hueso: [matriz por cuadro]} vistas desde `Root`; `padres`: {hueso: padre}; `reposo`: {hueso: matriz}."""

    def __init__(self, huesos, padres, reposo, avance):
        self.G = {h: np.array(v) for h, v in huesos.items()}
        self.padres, self.reposo = padres, reposo
        self.n = len(self.G["Hips"]) - 1
        self.v = avance / self.n
        self.largos = [np.linalg.norm(reposo["Left" + a][:3, 3] - reposo["Left" + b][:3, 3]) for a, b in (("UpperLeg", "LowerLeg"), ("LowerLeg", "Foot"))]
        self.apoyos = {l: self._apoyo(l) for l in ("Left", "Right")}

    def _apoyo(self, lado):
        """(cuadro en que pisa, cuadro en que suelta) del pie: el tramo más largo con la punta abajo."""
        z = self.G[lado + "Toes"][:self.n, 2, 3]
        abajo = z < z.min() + TOCA
        mejor = (0, 0)
        for k in range(self.n):
            if abajo[k] and not abajo[k - 1]:
                largo = 0
                while abajo[(k + largo) % self.n]:
                    largo += 1
                if largo > mejor[1] - mejor[0]:
                    mejor = (k, k + largo - 1)
        return mejor

    def cuadro(self, hueso, k):
        return self.G[hueso][k % self.n]


def camino(marcha, vuelta, desde, hasta):
    """`Root` en cada cuadro, a la velocidad de la marcha, con el rumbo `vuelta(k)`. Antes y después sigue derecho."""
    margen = 2 * marcha.n
    fuera, x, y, partes = {}, 0.0, 0.0, 8
    for k in range(desde - margen, hasta + margen + 1):
        fuera[k] = plano(x, y, vuelta(k))
        for j in range(partes):
            a = vuelta(k + (j + 0.5) / partes)
            x += math.sin(a) * marcha.v / partes
            y -= math.cos(a) * marcha.v / partes
    cero = np.linalg.inv(fuera[desde])
    return {k: cero @ m for k, m in fuera.items()}


def pie(marcha, C, lado, k, desde, hasta, ciclo, abre):
    """Lo que hay que mover el pie, visto desde `Root`: (giro, corrimiento de la punta)."""
    pisa, suelta = marcha.apoyos[lado]
    n = marcha.n

    def clavado(t, vuelta_):
        medio = vuelta_ * n + (pisa + suelta) // 2
        recto = plano(0, -marcha.v * (t - medio), 0)
        m = np.linalg.inv(C[t]) @ C[medio] @ recto
        p = marcha.cuadro(lado + "Toes", t)[:, 3]
        afuera = np.array([abre(medio), 0, 0, 0])                     # pisa más abierto, y ahí se queda
        return np.array([math.atan2(m[1, 0], m[0, 0]), *(m @ (p + afuera) - p)[:2]])

    vuelta_ = math.floor((k - pisa) / n)
    if k - vuelta_ * n <= suelta:
        return clavado(k, vuelta_)
    a, b = vuelta_ * n + suelta, (vuelta_ + 1) * n + pisa
    va, vb = clavado(a, vuelta_), clavado(b, vuelta_ + 1)
    da, db = va - clavado(a - 1, vuelta_), clavado(b + 1, vuelta_ + 1) - vb
    if not ciclo:                                      # las puntas son la marcha recta
        if a < desde:
            a, va, da = desde, np.zeros(3), np.zeros(3)
        if b > hasta:
            b, vb, db = hasta, np.zeros(3), np.zeros(3)
    s, L = (k - a) / (b - a), b - a
    return va * (2 * s ** 3 - 3 * s * s + 1) + da * L * (s ** 3 - 2 * s * s + s) + vb * (3 * s * s - 2 * s ** 3) + db * L * (s ** 3 - s * s)


def alinear(M, hacia):
    """La misma orientación, con el eje del hueso (Y) hacia `hacia`, girando lo mínimo."""
    a, b = M[:3, 1] / np.linalg.norm(M[:3, 1]), hacia / np.linalg.norm(hacia)
    eje = np.cross(a, b)
    s = np.linalg.norm(eje)
    return M[:3, :3] if s < 1e-9 else giro(eje / s, math.atan2(s, a @ b)) @ M[:3, :3]


def doblar(marcha, desde, hasta, vuelta, cierra, ciclo):
    """Los cuadros `desde`..`hasta` de la marcha, con el rumbo `vuelta(k)` (radianes, + a la izquierda).

    `cierra(k)`: cuánto se nota la curva en el cuerpo, de -1 (derecha) a 1. Devuelve ({hueso: matrices desde Root}, matrices de Root)."""
    C = camino(marcha, vuelta, desde, hasta)
    cuadros = range(desde, hasta + 1)
    hijos = {h: [x for x in marcha.G if cuelga(marcha.padres, x, h)] for h in ("Hips", "Chest", "Head")}
    todo, metas, baja = [], [], []
    for k in cuadros:
        X = {h: marcha.cuadro(h, k).copy() for h in marcha.G}
        c = cierra(k)
        for hueso, parte in (("Hips", "cadera"), ("Chest", "pecho"), ("Head", "cabeza")):
            e = ESTILO[parte]
            R = giro(ARRIBA, math.radians(e["adelanta"]) * c) @ giro(np.array([0.0, 1.0, 0.0]), math.radians(e["ladea"]) * c)
            T = np.eye(4)
            q = X[hueso][:3, 3]
            T[:3, :3], T[:3, 3] = R, q - R @ q
            if hueso == "Hips":
                T[:3, 3] += (ESTILO["entra"] * c, 0, -ESTILO["baja"] * abs(c))
            for h in hijos[hueso]:
                X[h] = T @ X[h]
        meta, corto = {}, 0.0
        for lado in ("Left", "Right"):
            hacia = ESTILO["abre"] * (1 if lado == "Left" else -1)
            a, dx, dy = pie(marcha, C, lado, k, desde, hasta, ciclo, lambda t: hacia * abs(cierra(t)))
            punta = marcha.cuadro(lado + "Toes", k)[:3, 3]
            m = np.eye(4)
            m[:3, :3] = giro(ARRIBA, a)
            m[:3, 3] = punta + (dx, dy, 0) - m[:3, :3] @ punta
            meta[lado] = (m, a)
            for h in ("Foot", "Toes"):
                X[lado + h] = m @ marcha.cuadro(lado + h, k)
            v = X[lado + "UpperLeg"][:3, 3] - X[lado + "Foot"][:3, 3]
            alto = math.sqrt(max((ALCANCE * sum(marcha.largos)) ** 2 - v[0] ** 2 - v[1] ** 2, 1e-4))
            corto = max(corto, v[2] - alto)
        todo.append(X)
        metas.append(meta)
        baja.append(corto)
    baja = suave(baja, ciclo)
    for i, k in enumerate(cuadros):
        X = todo[i]
        for h in hijos["Hips"]:
            if not h.endswith(("Foot", "Toes")):
                X[h][2, 3] -= baja[i]
        for lado in ("Left", "Right"):
            pierna(marcha, X, lado, k, metas[i][lado][1], cierra(k))
    return {h: [X[h] for X in todo] for h in marcha.G}, [C[k] for k in cuadros]


def pierna(marcha, X, lado, k, a_pie, c):
    muslo, canilla, tobillo = (lado + h for h in ("UpperLeg", "LowerLeg", "Foot"))
    A, B, D = (marcha.cuadro(h, k) for h in (muslo, canilla, tobillo))
    eje = (D[:3, 3] - A[:3, 3]) / np.linalg.norm(D[:3, 3] - A[:3, 3])
    saca = B[:3, 3] - A[:3, 3]
    saca = saca - eje * (saca @ eje) + 0.02 * D[:3, 1] * (1, 1, 0)      # casi recta, la rodilla apunta como el pie
    medio = giro(ARRIBA, (a_pie + math.radians(ESTILO["cadera"]["adelanta"]) * c) / 2)
    p, q = X[muslo][:3, 3], X[tobillo][:3, 3]
    v = q - p
    l1, l2 = marcha.largos
    d = min(np.linalg.norm(v), 0.9995 * (l1 + l2))
    n = v / np.linalg.norm(v)
    frente = medio @ saca
    frente = frente - n * (frente @ n)
    frente /= np.linalg.norm(frente)
    x = (l1 * l1 - l2 * l2 + d * d) / (2 * d)
    rodilla = p + n * x + frente * math.sqrt(max(l1 * l1 - x * x, 0.0))
    for h, M, de, a in ((muslo, A, p, rodilla), (canilla, B, rodilla, p + n * d)):
        g = np.eye(4)
        g[:3, :3] = medio @ M[:3, :3]
        X[h][:3, :3], X[h][:3, 3] = alinear(g, a - de), de
    X[tobillo][:3, 3] = p + n * d
    dedos = lado + "Toes"
    X[dedos] = X[tobillo] @ np.linalg.inv(D) @ marcha.cuadro(dedos, k)


def suave(x, ciclo, r=4):
    n = len(x)
    if ciclo:
        x = x[:-1]
        toma = lambda y, i: y[i % len(y)]
    else:
        toma = lambda y, i: y[min(max(i, 0), len(y) - 1)]
    m = [max(toma(x, i + j) for j in range(-r, r + 1)) for i in range(len(x))]
    m = [sum(toma(m, i + j) for j in range(-r, r + 1)) / (2 * r + 1) for i in range(len(m))]
    if ciclo:
        return m + m[:1]
    return [y * sstep(min(i, n - 1 - i) / 3) for i, y in enumerate(m)]


def cuelga(padres, h, de):
    while h:
        if h == de:
            return True
        h = padres.get(h)
    return False


def arco(marcha, grados):
    """El ciclo entero, doblando `grados` por paso (medio ciclo)."""
    a = math.radians(grados) * 2 / marcha.n
    c = max(-1.0, min(1.0, math.radians(grados) / CIERRA))
    return doblar(marcha, 0, marcha.n, lambda k: a * k, lambda k: c, True)


def paso(marcha, lado, grados):
    """Un giro de medio ciclo que empieza cuando pisa `lado`."""
    pisa = marcha.apoyos[lado][0]
    desde = 0 if pisa <= marcha.n // 4 or pisa > marcha.n * 3 // 4 else marcha.n // 2
    hasta, a = desde + marcha.n // 2, math.radians(grados)
    c = math.copysign(min(1.0, math.sqrt(abs(a) / CIERRA)), a)
    return doblar(marcha, desde, hasta, lambda k: a * sstep((k - desde - 0.5) / (hasta - desde - 2)),
                  lambda k: 1.6 * c * math.sin(math.pi * min(1, max(0, (k - desde) / (hasta - desde)))) ** 2, False)
