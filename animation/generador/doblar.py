"""Un ciclo de marcha que dobla: el mismo paso, con el camino curvo.

El pie que apoya queda clavado en el suelo mientras el cuerpo da la vuelta sobre él, y en el vuelo se reacomoda para la pisada que viene, sin
juntarse ni abrirse de más con el otro. El cuerpo entra a la curva, se adelanta a ella y baja, y el brazo de afuera se abre: todo en proporción a
lo cerrado del giro, así las mezclas del juego entre un ciclo y otro quedan en medio. De la misma cuenta salen los arcos (doblan parejo, en
ciclo) y los giros de medio ciclo (empiezan y terminan en la marcha recta).

Todo se mide en la marcha de origen: cuándo apoya cada pie, a qué velocidad va y cuánto miden las piernas. No sabe de nombres de clips.
"""
import math

import numpy as np

TOCA = 0.020                   # metros sobre lo más bajo: hasta ahí la punta apoya
ALCANCE = 0.995                # parte de la pierna que se puede estirar
ARRIBA = np.array([0.0, 0.0, 1.0])
LADO = np.array([1.0, 0.0, 0.0])
FRENTE = np.array([0.0, 1.0, 0.0])        # eje del ladeo: + inclina hacia la izquierda
# Lo que el cuerpo hace de más en la curva más cerrada; en las otras, en proporción. Grados, y metros en lo demás. Los ángulos se acumulan:
# el pecho suma sobre la cadera y la cabeza sobre el pecho. `ladea` entra a la curva, `adelanta` mira hacia ella, `cabecea` echa adelante.
ESTILO = dict(cadera=dict(ladea=8, adelanta=13, cabecea=0), pecho=dict(ladea=10, adelanta=14, cabecea=4),
              cabeza=dict(ladea=-11, adelanta=18, cabecea=-3),
              baja=0.065, entra=0.06, alcance=0.987,
              paso=dict(baja=0.014, ladea=3.5),              # de más al empujar con el pie de afuera, de menos con el otro
              pie=dict(dentro=0.015, fuera=0.075),           # cuánto se aparta cada apoyo de donde pisa al trotar derecho
              base=(0.105, 0.31),                            # entre un tobillo y otro, de lado
              gira_pie=0.4,                                  # parte del giro que el pie apoyado no acompaña: el resto pivota en la punta
              brazo=dict(abre=11, cierra=6, vaiven=0.22, codo=18))    # el de afuera se abre y bracea más; el de adentro se recoge
CIERRA = math.radians(90)      # lo que dobla en medio ciclo la curva más cerrada
PROGRESA = 0.8                 # cómo crece la postura con la curva: menos de 1, la abierta ya se nota sin parecer un giro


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


def suave5(t):
    t = min(1.0, max(0.0, t))
    return t * t * t * (t * (t * 6 - 15) + 10)


def pie(marcha, C, lado, desde, hasta, ciclo, cierra):
    """Por cuadro, lo que hay que mover el pie visto desde `Root`: (giro, x, y de la punta). El que apoya queda clavado; el que vuela va de
    un apoyo al siguiente."""
    pisa, suelta = marcha.apoyos[lado]
    n = marcha.n
    propio = 1 if lado == "Left" else -1
    planes = {}

    def clavado(t, vuelta_):
        if vuelta_ not in planes:
            medio = vuelta_ * n + (pisa + suelta) // 2
            c = cierra(medio)
            quiere = ESTILO["pie"]["dentro" if c * propio > 0 else "fuera"] * abs(c) * propio
            # el apoyo entero se centra donde se quiere: la curva sola lo correría hacia un lado, porque el pie pisa detrás del cuerpo
            sesgo = np.mean([lugar(medio, q, 0.0)[1] for q in range(vuelta_ * n + pisa, vuelta_ * n + suelta + 1)])
            planes[vuelta_] = medio, quiere - sesgo
        return lugar(planes[vuelta_][0], t, planes[vuelta_][1])

    def lugar(medio, t, aparta):
        recto = plano(0, -marcha.v * (t - medio), 0)
        m = np.linalg.inv(C[t]) @ C[medio] @ recto
        p = marcha.cuadro(lado + "Toes", t)[:, 3]
        d = (m @ (p + np.array([aparta, 0, 0, 0])) - p)[:2]
        return np.array([math.atan2(m[1, 0], m[0, 0]) * (1 - ESTILO["gira_pie"]), *d])

    def en(k):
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
        largo = (va * (2 * s ** 3 - 3 * s * s + 1) + da * L * (s ** 3 - 2 * s * s + s) + vb * (3 * s * s - 2 * s ** 3)
                 + db * L * (s ** 3 - s * s))
        # de lado y de giro la velocidad con que sale o llega dura unos cuadros: en todo el vuelo lanzaría el pie hacia adentro
        H = min(5, L)
        u, w = min((k - a) / H, 1.0), max((k - (b - H)) / H, 0.0)
        corto = va + (vb - va) * suave5(s) + H * (da * u * (1 - u) ** 2 + db * w * w * (w - 1))
        return np.array([corto[0], corto[1], largo[2]])

    return [en(k) for k in range(desde, hasta + 1)]


def separar(marcha, pies_, desde, hasta, ciclo):
    """Deja los tobillos entre los límites de base moviendo de lado sólo el pie que vuela."""
    n = marcha.n
    cuadros = range(desde, hasta + 1)

    def tobillo(lado, i, k):
        punta, atras = (marcha.cuadro(lado + h, k)[:3, 3] for h in ("Toes", "Foot"))
        return punta[0] + pies_[lado][i][1] + (giro(ARRIBA, pies_[lado][i][0]) @ (atras - punta))[0]

    def libre(lado, k):
        """0 en el apoyo y 1 a unos cuadros de él."""
        pisa, suelta = marcha.apoyos[lado]
        return min(sstep(min(abs(k - q) for q in (k - (k - pisa) % n + d for d in range(2 * n))
                             if (q - pisa) % n <= suelta - pisa) / 4), 1.0)

    lo, hi = ESTILO["base"]
    for _ in range(4):
        falta = [min(max(b, lo), hi) - b for b in (tobillo("Left", i, k) - tobillo("Right", i, k) for i, k in enumerate(cuadros))]
        mas, menos = (suave([max(s * x, 0.0) for x in falta], ciclo, 2) for s in (1, -1))
        for i, k in enumerate(cuadros):
            wl, wr = libre("Left", k), libre("Right", k)
            if wl + wr > 0:
                d = (mas[i] - menos[i]) * max(wl, wr) / (wl + wr)
                pies_["Left"][i][1] += d * wl
                pies_["Right"][i][1] -= d * wr


def brazos(marcha, X, k, c):
    """El brazo de afuera de la curva se abre y bracea más; el de adentro se recoge y bracea menos."""
    b = ESTILO["brazo"]
    for lado, propio in (("Left", 1), ("Right", -1)):
        hombro, codo = lado + "UpperArm", lado + "LowerArm"
        d = [marcha.cuadro(codo, q)[:3, 3] - marcha.cuadro(hombro, q)[:3, 3] for q in range(marcha.n)]
        medio = np.mean([math.atan2(v[1], -v[2]) for v in d])
        v = d[k % marcha.n]
        adentro = c * propio > 0
        vaiven = (-1 if adentro else 1) * b["vaiven"] * abs(c) * (math.atan2(v[1], -v[2]) - medio)
        abre = math.radians(-b["cierra"] if adentro else b["abre"]) * abs(c) * propio
        if not adentro:                                    # abierto y estirado parecería un palo: el codo se dobla más
            a = X[codo][:3, 3] - X[hombro][:3, 3]
            eje = np.cross(a, X[lado + "Hand"][:3, 3] - X[codo][:3, 3])
            if np.linalg.norm(eje) > 1e-6:
                mover(X, marcha.padres, codo, giro(eje / np.linalg.norm(eje), math.radians(b["codo"]) * abs(c)))
        mover(X, marcha.padres, hombro, giro(FRENTE, -abre) @ giro(LADO, vaiven))


def mover(X, padres, hueso, R, corre=(0.0, 0.0, 0.0)):
    """Gira lo que cuelga de `hueso` sobre su articulación."""
    q = X[hueso][:3, 3]
    T = np.eye(4)
    T[:3, :3], T[:3, 3] = R, q - R @ q + corre
    for h in [h for h in X if cuelga(padres, h, hueso)]:
        X[h] = T @ X[h]


def alinear(M, hacia):
    """La misma orientación, con el eje del hueso (Y) hacia `hacia`, girando lo mínimo."""
    a, b = M[:3, 1] / np.linalg.norm(M[:3, 1]), hacia / np.linalg.norm(hacia)
    eje = np.cross(a, b)
    s = np.linalg.norm(eje)
    return M[:3, :3] if s < 1e-9 else giro(eje / s, math.atan2(s, a @ b)) @ M[:3, :3]


def marco(eje, frente):
    """Los ejes de una pierna: a lo largo, hacia donde sale la rodilla, y el que los cruza."""
    x = eje / np.linalg.norm(eje)
    y = frente - x * (frente @ x)
    y = y / np.linalg.norm(y)
    return np.column_stack([x, y, np.cross(x, y)])


def doblar(marcha, desde, hasta, vuelta, cierra, ciclo):
    """Los cuadros `desde`..`hasta` de la marcha, con el rumbo `vuelta(k)` (radianes, + a la izquierda).

    `cierra(k)`: cuánto se nota la curva en el cuerpo, de -1 (derecha) a 1. Devuelve ({hueso: matrices desde Root}, matrices de Root)."""
    C = camino(marcha, vuelta, desde, hasta)
    cuadros = range(desde, hasta + 1)
    pies_ = {lado: pie(marcha, C, lado, desde, hasta, ciclo, cierra) for lado in ("Left", "Right")}
    separar(marcha, pies_, desde, hasta, ciclo)
    medios = {lado: sum(marcha.apoyos[lado]) / 2 for lado in pies_}
    todo, metas, baja = [], [], []
    for i, k in enumerate(cuadros):
        X = {h: marcha.cuadro(h, k).copy() for h in marcha.G}
        c = cierra(k)
        # cuánto empuja el pie de afuera: 1 en la mitad de su apoyo, -1 en la del otro
        empuja = math.cos(2 * math.pi * (k - medios["Right" if c > 0 else "Left"]) / marcha.n)
        brazos(marcha, X, k, c)
        for hueso, parte in (("Hips", "cadera"), ("Chest", "pecho"), ("Head", "cabeza")):
            e = ESTILO[parte]
            ladea, corre = e["ladea"] * c, (0.0, 0.0, 0.0)
            if parte == "cadera":
                corre = (ESTILO["entra"] * c, 0, -(ESTILO["baja"] + ESTILO["paso"]["baja"] * empuja) * abs(c))
            else:
                ladea += (1 if parte == "pecho" else -1) * ESTILO["paso"]["ladea"] * empuja * c
            mover(X, marcha.padres, hueso, giro(ARRIBA, math.radians(e["adelanta"]) * c) @ giro(FRENTE, math.radians(ladea))
                  @ giro(LADO, math.radians(e["cabecea"]) * abs(c)), corre)
        meta, corto = {}, 0.0
        for lado in ("Left", "Right"):
            a, dx, dy = pies_[lado][i]
            punta = marcha.cuadro(lado + "Toes", k)[:3, 3]
            m = np.eye(4)
            m[:3, :3] = giro(ARRIBA, a)
            m[:3, 3] = punta + (dx, dy, 0) - m[:3, :3] @ punta
            meta[lado] = (m, a)
            for h in ("Foot", "Toes"):
                X[lado + h] = m @ marcha.cuadro(lado + h, k)
            v = X[lado + "UpperLeg"][:3, 3] - X[lado + "Foot"][:3, 3]
            alto = math.sqrt(max((ESTILO["alcance"] * sum(marcha.largos)) ** 2 - v[0] ** 2 - v[1] ** 2, 1e-4))
            corto = max(corto, v[2] - alto)
        todo.append(X)
        metas.append(meta)
        baja.append(corto)
    baja = suave(baja, ciclo)
    for i, k in enumerate(cuadros):
        X = todo[i]
        for h in [h for h in X if cuelga(marcha.padres, h, "Hips")]:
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
    antes = marco(eje, saca)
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
    lleva = marco(n, frente) @ antes.T                  # la pierna gira entera: el muslo queda tan torcido sobre la rodilla como en la marcha
    for h, M, de, a in ((muslo, A, p, rodilla), (canilla, B, rodilla, p + n * d)):
        g = np.eye(4)
        g[:3, :3] = lleva @ M[:3, :3]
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
    c = math.copysign(min(1.0, abs(a) * marcha.n / 2 / CIERRA) ** PROGRESA, a)
    return doblar(marcha, 0, marcha.n, lambda k: a * k, lambda k: c, True)


def paso(marcha, lado, grados):
    """Un giro de medio ciclo que empieza cuando pisa `lado`."""
    pisa = marcha.apoyos[lado][0]
    desde = 0 if pisa <= marcha.n // 4 or pisa > marcha.n * 3 // 4 else marcha.n // 2
    hasta, a = desde + marcha.n // 2, math.radians(grados)
    c = math.copysign(min(1.0, math.sqrt(abs(a) / CIERRA)), a)
    return doblar(marcha, desde, hasta, lambda k: a * sstep((k - desde - 0.5) / (hasta - desde - 2)),
                  lambda k: 1.6 * c * math.sin(math.pi * min(1, max(0, (k - desde) / (hasta - desde)))) ** 2, False)
