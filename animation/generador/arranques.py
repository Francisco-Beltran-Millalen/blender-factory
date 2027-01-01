"""Arranques del trote, por pisadas planificadas.

Del reposo (primer cuadro de `idle-loop`) al trote hacia 0, 45, 90, 135 y 180 grados a cada lado, saliendo con cada pie.
Son un borrador para corregir a mano. Las frenadas están en `frenadas.py`.

    blender -b <copia de goblin_trote.blend> --python generador/arranques.py -- <carpeta>      # escribe <carpeta>/arranques.glb, no guarda

Todo sale de tres datos: la pose de reposo, el trote elegido y las tablas de abajo (cuándo pisa y suelta cada pie, y las curvas de la salida). `Root` lleva el camino,
el tronco mezcla el reposo con el trote y adelanta la mirada, los pies se planifican en el suelo y las piernas se resuelven al final. La
izquierda y la derecha son la misma cuenta con el signo cambiado.

Antes de resolver las piernas, todo lo planeado pasa por `suavizar`: reparte la aceleración en el tiempo, clava lo apoyado y empalma en posición
y velocidad con lo que hay antes y después del clip. El primer pie despega talón primero y su punta sube antes de avanzar.

Nombres: `jog-start`, `jog-start-turn-<lado>-<grados>`; con `-r`, el otro pie. Sin `-r` da el primer paso el pie
del lado al que va (recto: el izquierdo).
"""
import math
import os
import sys

import numpy as np

AQUI = os.path.dirname(os.path.abspath(__file__))
FPS = 60
LADOS = {"L": "Left", "R": "Right"}
OTRO = {"L": "R", "R": "L"}
SIGNO = {"L": 1.0, "R": -1.0}                    # hacia dónde queda cada pie (x), y el signo del giro hacia ese lado
PIERNA = ("UpperLeg", "LowerLeg", "Foot", "Toes")

# Arranques. Cuadros: total (ahí pisa el segundo pie, que es un cuadro del trote), cuando pisa el primero y cuando sale el segundo. El primero
# vuelve a salir solo, cuando el cuerpo lo dejó `DEJA` metros atrás. `espera`: cuadros antes de que `Root` se mueva. `raiz`: en qué cuadro
# termina de girar. `pivota`: parte del giro que da el pie de atrás antes de soltarse.
# `lento`: cuánto se contiene la velocidad al principio, para girar antes de alejarse del pie que empuja.
# `hunde` y `lanza`: cuánto de `HONDO` baja la cadera y de `LANZADA` se adelanta: recto no hay que girar, el peso va derecho sobre el pie que empuja.
# `libre`: lo mínimo que la primera pisada queda por fuera del pie de atrás, visto hacia donde va.
ARRANQUE = {
    0: dict(total=28, sale=1, pisa=11, sigue=12, espera=0, raiz=1, pivota=0.0, lento=0.0, hunde=0.0, lanza=1.45, libre=0.06),
    45: dict(total=29, sale=1, pisa=10, sigue=12, espera=0, raiz=12, pivota=0.8, lento=0.4, hunde=0.8, lanza=1.15, libre=0.06),
    90: dict(total=31, sale=1, pisa=13, sigue=14, espera=0, raiz=16, pivota=0.8, lento=0.4, hunde=1.0, lanza=1.0, libre=0.06),
    135: dict(total=34, sale=1, pisa=14, sigue=15, espera=0, raiz=15, pivota=0.8, lento=0.55, hunde=1.0, lanza=1.0, libre=0.11),
    180: dict(total=38, sale=1, pisa=15, sigue=17, espera=0, raiz=18, pivota=0.75, lento=0.55, hunde=1.0, lanza=1.0, libre=0.11),
}
OTRO_PIE = [0, 45, 90]                           # más allá, salir con el otro pie cruza las piernas
EMPUJE = 1.7                                     # la velocidad sube como 1 - (1 - t)^EMPUJE: arranca de inmediato y llega sin tirón
ABRE = 0.08                                      # metros de cada pie al camino en las pisadas del arranque: entre el reposo y el trote
ADELANTE = 0.17                                  # el primer pie pisa estos metros delante de `Root`
DEJA = 0.26                                      # al quedar el primer pie estos metros detrás de `Root`, se suelta
SEPARA = 0.19                                    # al pasar un pie junto al otro, lo mínimo de costado (paso cruzado)
JUNTOS = 0.15                                    # lo mismo en el resto de los arranques: con más, se abren las rodillas
PELA = 30                                        # grados de talón arriba con que sale el primer pie: talón primero, la punta después
LLEGA = 0.9                                      # parte de ese vuelo en que la punta ya está sobre donde pisa: lo que queda es bajar
DESPEGA = 0.2                                   # parte del primer vuelo en que sólo sube el talón, con la punta todavía en el suelo
TALON = 72                                       # grados de talón arriba con que el pie que empuja puede quedarse: antes que hundir la cadera
ESTIRA = 0.975                                   # parte de la pierna que se estira como mucho: lo que llega el trote
# La salida: el estilo de los giros corregidos a mano, en curvas (cuadro, valor). Un cuadro negativo se cuenta desde el final.
INCLINA = [(0, 1), (6, 10), (12, 17), (-12, 17), (-6, 14), (-1, 11)]     # grados del tronco (cadera a cuello) hacia donde va: con más, da un latigazo
HUNDE = [(0, 0), (3, 0.2), (9, 1), (-13, 0.8), (-4, 0), (-1, 0)]        # cuánto de `HONDO` baja la cadera: es el empuje, no una sentadilla
HONDO = 0.048                                   # metros
LANZA = [(0, 0), (6, 0.5), (11, 1), (-14, 0.8), (-2, 0), (-1, 0)]        # cuánto de `LANZADA` se adelanta la cadera a los pies
LANZADA = 0.110                                 # metros
BRACEO = [(0, 0), (4, 0.55), (8, 1.25), (13, 1.2), (-8, 1), (-1, 1)]     # cuánto del braceo del trote: más de 1, con más recorrido que él
TALONEA = [(0, 0), (2, 0.25), (5, 0.65)]        # cuánto del talón arriba lleva el pie que empuja; llega a entero en `sigue`


def sstep(t):
    t = min(1.0, max(0.0, t))
    return t * t * (3 - 2 * t)


def tramo(t, a, b):
    """De 0 a 1 mientras `t` va de `a` a `b`, sin tirón en las puntas."""
    return sstep((t - a) / max(b - a, 1e-6))


def campana(t, sube, baja):
    """Entra entre los cuadros `sube` y sale entre los `baja`."""
    return tramo(t, *sube) * (1 - tramo(t, *baja))


def eje(i, a):
    c, s = math.cos(a), math.sin(a)
    j, k = (i + 1) % 3, (i + 2) % 3
    m = np.eye(3)
    m[j, j] = m[k, k] = c
    m[k, j], m[j, k] = s, -s
    return m


def rx(a):
    return eje(0, a)


def ry(a):
    return eje(1, a)


def rz(a):
    return eje(2, a)


def cuaternion(m):
    m = m / np.linalg.norm(m, axis=0)
    w = math.sqrt(max(0.0, 1 + m[0, 0] + m[1, 1] + m[2, 2])) / 2
    x = math.copysign(math.sqrt(max(0.0, 1 + m[0, 0] - m[1, 1] - m[2, 2])) / 2, m[2, 1] - m[1, 2])
    y = math.copysign(math.sqrt(max(0.0, 1 - m[0, 0] + m[1, 1] - m[2, 2])) / 2, m[0, 2] - m[2, 0])
    z = math.copysign(math.sqrt(max(0.0, 1 - m[0, 0] - m[1, 1] + m[2, 2])) / 2, m[1, 0] - m[0, 1])
    q = np.array([w, x, y, z])
    return q / np.linalg.norm(q)


def matriz(q):
    w, x, y, z = q / np.linalg.norm(q)
    return np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
                     [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                     [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])


def entre(a, b, w):
    """De la orientación `a` a la `b` (matrices); con `w` > 1 se pasa de largo."""
    if w == 0:
        return a
    d = cuaternion(a.T @ b)
    if d[0] < 0:
        d = -d
    s = np.linalg.norm(d[1:])
    if s < 1e-9:
        return a
    ang = 2 * math.atan2(s, d[0]) * w
    return a @ matriz(np.array([math.cos(ang / 2), *(d[1:] / s * math.sin(ang / 2))]))


def mezcla(a, b, w):
    """Mezcla dos fichas iguales: orientaciones (3x3), matrices locales (4x4), puntos y ángulos."""
    if isinstance(a, dict):
        return {k: mezcla(a[k], b[k], w) for k in a}
    if isinstance(a, np.ndarray) and a.shape == (3, 3):
        return entre(a, b, w)
    if isinstance(a, np.ndarray) and a.shape == (4, 4):
        m = np.eye(4)
        m[:3, :3], m[:3, 3] = entre(a[:3, :3], b[:3, :3], w), a[:3, 3] * (1 - w) + b[:3, 3] * w
        return m
    return a * (1 - w) + b * w


def base_de(largo, bisagra):
    x = largo / np.linalg.norm(largo)
    y = bisagra - x * (bisagra @ x)
    y /= np.linalg.norm(y)
    return np.column_stack([x, y, np.cross(x, y)])


class Cuerpo:
    """El goblin medido, el reposo y el trote, descompuestos en lo que aquí se mezcla."""

    def __init__(self, marcha, reposo_pose):
        self.rest = marcha.reposo
        self.padres = marcha.padres
        self.huesos = sorted(marcha.G, key=self._hondo)
        self.tronco = [h for h in self.huesos if not h.endswith(PIERNA)]
        self.n, self.v = marcha.n, marcha.v * FPS               # cuadros del ciclo y metros por segundo
        cabeza = {h: m[:3, 3] for h, m in self.rest.items()}
        self.l1 = np.linalg.norm(cabeza["LeftLowerLeg"] - cabeza["LeftUpperLeg"])
        self.l2 = np.linalg.norm(cabeza["LeftFoot"] - cabeza["LeftLowerLeg"])
        self.alto = cabeza["LeftToes"][2]                        # altura de la articulación de los dedos con el pie plano
        self.pie = {}
        for l, S in LADOS.items():
            d = cabeza[S + "Toes"] - cabeza[S + "Foot"]
            r0 = math.atan2(d[0], -d[1])
            linea = cabeza[S + "Foot"] - cabeza[S + "UpperLeg"]
            saca = cabeza[S + "LowerLeg"] - cabeza[S + "UpperLeg"]
            saca = saca - linea * (saca @ linea) / (linea @ linea)
            bisagra = rz(math.atan2(saca[0], -saca[1])) @ np.array([1.0, 0, 0])
            self.pie[l] = dict(r0=r0, base=rz(-r0) @ d, talon=np.array([0, 0.060, -cabeza[S + "Foot"][2]]), toes=d,
                               muslo=base_de(cabeza[S + "LowerLeg"] - cabeza[S + "UpperLeg"], bisagra),
                               canilla=base_de(cabeza[S + "Foot"] - cabeza[S + "LowerLeg"], bisagra),
                               cadera=cabeza[S + "UpperLeg"] - cabeza["Hips"])
        self.reposo = self.leer(reposo_pose)
        self.trote = [self.leer({h: marcha.G[h][k] for h in marcha.G}) for k in range(self.n)]

    def _hondo(self, h):
        d = 0
        while h in self.padres:
            h, d = self.padres[h], d + 1
        return d

    def D(self, P, h):
        return P[h][:3, :3] @ self.rest[h][:3, :3].T

    def leer(self, P):
        """Una pose vista desde `Root`: el tronco en locales, los pies (rumbo, cabeceo, resto) y las rodillas."""
        tronco = {h: (np.linalg.inv(P[self.padres[h]]) @ P[h]) if h != "Hips" else P[h].copy() for h in self.tronco}
        pies, piernas = {}, {}
        for l, S in LADOS.items():
            r = self.pie[l]
            M = self.D(P, S + "Foot") @ rz(r["r0"])
            T = self.D(P, S + "Toes") @ rz(r["r0"])
            rumbo, cab = math.atan2(M[1, 0], M[0, 0]), math.atan2(M[2, 1], M[2, 2])
            dedos = math.atan2(T[2, 1], T[2, 2]) - cab
            pies[l] = dict(tobillo=P[S + "Foot"][:3, 3].copy(), rumbo=rumbo, cab=cab, dedos=dedos,
                           Q=(rz(rumbo) @ rx(cab)).T @ M, Qd=(rz(rumbo) @ rx(cab + dedos)).T @ T)
            a, b, c = (P[S + h][:3, 3] for h in ("UpperLeg", "LowerLeg", "Foot"))
            n = (c - a) / np.linalg.norm(c - a)
            saca = (b - a) - n * ((b - a) @ n)
            saca /= np.linalg.norm(saca)
            muslo, canilla = self._ik(l, a, c, saca)[:2]
            piernas[l] = dict(saca=rz(-rumbo) @ saca, muslo=muslo.T @ self.D(P, S + "UpperLeg"), canilla=canilla.T @ self.D(P, S + "LowerLeg"))
        return dict(tronco=tronco, pies=pies, piernas=piernas, cadera=P["Hips"][:3, 3].copy())

    def fase(self, x):
        """El trote en el cuadro `x`, entre dos si hace falta."""
        i = math.floor(x)
        a = self.trote[i % self.n]
        return mezcla(a, self.trote[(i + 1) % self.n], x - i) if x - i > 1e-6 else a

    def _ik(self, l, a, c, saca):
        """Muslo y canilla (giro respecto del reposo), rodilla y tobillo, con la cadera en `a` y el tobillo pedido en `c`."""
        r, l1, l2 = self.pie[l], self.l1, self.l2
        v = c - a
        d = min(np.linalg.norm(v), 0.9945 * (l1 + l2))
        n = v / np.linalg.norm(v)
        frente = saca - n * (saca @ n)
        frente /= np.linalg.norm(frente)
        x = (l1 * l1 - l2 * l2 + d * d) / (2 * d)
        rodilla, tobillo = a + n * x + frente * math.sqrt(max(l1 * l1 - x * x, 0.0)), a + n * d
        bisagra = np.cross(frente, n)
        return base_de(rodilla - a, bisagra) @ r["muslo"].T, base_de(tobillo - rodilla, bisagra) @ r["canilla"].T, rodilla, tobillo

    # --- el pie ---

    def giro_pie(self, p):
        return rz(p["rumbo"]) @ rx(p["cab"]) @ p["Q"]

    def bola(self, l, p):
        return p["tobillo"] + self.giro_pie(p) @ self.pie[l]["base"]

    def bajo(self, l, p):
        """A qué altura está lo más bajo de la planta: el talón o la base de los dedos."""
        G = self.giro_pie(p)
        return min((p["tobillo"] + G @ self.pie[l]["talon"])[2], (p["tobillo"] + G @ self.pie[l]["base"])[2] - self.alto)

    def tobillo(self, l, bola, rumbo, cab, Q):
        """El tobillo de un pie apoyado en `bola`: rueda sobre los dedos (cabeceo +) o sobre el talón (-)."""
        r = self.pie[l]
        G = rz(rumbo) @ rx(cab) @ Q
        if cab >= 0:
            return bola - G @ r["base"]
        return bola + rz(rumbo) @ Q @ (r["talon"] - r["base"]) - G @ r["talon"]


def plantado(c, l, bola, rumbo, cab, Q):
    return dict(tobillo=c.tobillo(l, bola, rumbo, cab, Q), rumbo=rumbo, cab=cab, dedos=-max(0.0, cab), Q=Q, Qd=Q, suelo=True)


def bola_de(c, l, p):
    """La bola sobre la que está apoyado un pie que ya viene dado (con el talón o la punta)."""
    return p["tobillo"] - c.tobillo(l, np.zeros(3), p["rumbo"], p["cab"], p["Q"])


def pelado(u):
    """Cuánto talón lleva de más el primer pie en la parte `u` de su vuelo."""
    return math.radians(PELA) * math.sin(math.pi * min(1.0, u / 0.65)) ** 2


def vuelo(c, l, a, b, u, alto, otro=None, rumbo=0.0, arco=None, pronto=0.75, separa=SEPARA, pela=None):
    """El pie en el aire, de `a` a `b` (u de 0 a 1): sale y llega quieto, recoge el talón al salir y muestra la punta antes de pisar. Si pasa
    junto al pie `otro`, lo rodea por su lado visto desde `rumbo`. `arco` = (sentido, cuánto, holgura): en los giros grandes va alrededor del pie
    `otro`, en el sentido en que gira el cuerpo, en vez de ir derecho, y se abre `holgura` metros más a mitad de camino.
    `pela`: lo que viaja es la punta, que despega en esa parte del vuelo y sube antes de avanzar; el tobillo cuelga de ella."""
    v = u if pela is None else min(1.0, max(0.0, (u - pela) / (1 - pela)))
    w = min(1.0, v / LLEGA)
    e = w ** 3 * (w * (6 * w - 15) + 10) if pela else sstep(u)              # del reposo sale de a poco; con el talón ya arriba, parejo
    p = mezcla({k: a[k] for k in ("Q", "Qd")}, {k: b[k] for k in ("Q", "Qd")}, e)
    p["rumbo"] = a["rumbo"] + (b["rumbo"] - a["rumbo"]) * sstep((u - 0.05) / 0.85)
    p["cab"] = a["cab"] * (1 - sstep(u / 0.55)) + b["cab"] * sstep((u - 0.55) / 0.45)
    p["cab"] += math.radians(20) * math.sin(math.pi * min(1.0, u / 0.65)) ** 2 if pela is None else pelado(u)
    p["dedos"] = a["dedos"] * (1 - sstep(u / 0.4)) + b["dedos"] * sstep((u - 0.6) / 0.4)
    if pela is None:
        t = a["tobillo"] + (b["tobillo"] - a["tobillo"]) * e
    else:
        t = c.bola(l, a) * (1 - e) + c.bola(l, b) * e - c.giro_pie(p) @ c.pie[l]["base"]
    if arco is not None:
        da, db = a["tobillo"] - otro["tobillo"], b["tobillo"] - otro["tobillo"]
        fa, fb = math.atan2(da[1], da[0]), math.atan2(db[1], db[0])
        barre = (fb - fa) % (2 * math.pi) if arco[0] > 0 else -((fa - fb) % (2 * math.pi))
        if abs(barre) < 1.6 * math.pi:
            radio = math.hypot(*da[:2]) * (1 - e) + math.hypot(*db[:2]) * e
            radio = max(radio, separa * math.sin(math.pi * e)) + arco[2] * math.sin(math.pi * e)
            ang = fa + barre * e
            redondo = otro["tobillo"][:2] + radio * np.array([math.cos(ang), math.sin(ang)])
            derecho = a["tobillo"][:2] * (1 - e) + b["tobillo"][:2] * e
            t[:2] += (redondo - derecho) * arco[1]
    t[2] += alto * math.sin(math.pi * v ** pronto) ** 2
    if otro is not None:
        izq = rz(rumbo) @ np.array([1.0, 0, 0])
        frente = rz(rumbo) @ np.array([0, -1.0, 0])
        d = t - otro["tobillo"]
        falta = separa - SIGNO[l] * (d @ izq)
        cerca = max(0.0, 1 - ((d @ frente) / 0.45) ** 2)
        if falta > 0:
            t += izq * SIGNO[l] * falta * sstep(cerca) * math.sin(math.pi * v) ** 2 * (1 if pela is None else tramo(v, 0.06, 0.4))
    p["tobillo"] = t
    p["tobillo"][2] += max(0.0, -c.bajo(l, p)) * tramo(min(u, 1 - u), 0, 0.12)
    p["suelo"] = False
    return p


def aparte(c, l, p, otro, rumbo, w, minimo=0.15):
    """El último empujón de costado, también contra el pie que viene del trote o va hacia él."""
    izq, frente = rz(rumbo) @ np.array([1.0, 0, 0]), rz(rumbo) @ np.array([0, -1.0, 0])
    d = p["tobillo"] - otro["tobillo"]
    falta = minimo - SIGNO[l] * (d @ izq)
    if falta > 0 and not p["suelo"]:
        w *= tramo(c.bola(l, p)[2] - c.alto, 0.012, 0.08)                        # con la punta todavía en el suelo no se corre de costado
        p["tobillo"] = p["tobillo"] + izq * SIGNO[l] * falta * sstep(1 - ((d @ frente) / 0.4) ** 2) * w


def al_mundo(C, rumbo_raiz, p):
    """Un pie visto desde `Root`, puesto en el suelo."""
    return {**p, "tobillo": C[:3, :3] @ p["tobillo"] + C[:3, 3], "rumbo": p["rumbo"] + rumbo_raiz, "suelo": False}


def curva(t, nodos, total):
    """El valor en `t` de los nodos (cuadro, valor), con cúbicas que no se pasan de ellos; sale y llega quieta."""
    x = [total + 1 + c if c < 0 else c for c, _ in nodos]
    y = [v for _, v in nodos]
    d = [(y[i + 1] - y[i]) / max(x[i + 1] - x[i], 1e-6) for i in range(len(x) - 1)]
    m = [0.0] + [0.0 if d[i - 1] * d[i] <= 0 else 2 / (1 / d[i - 1] + 1 / d[i]) for i in range(1, len(d))] + [0.0]
    if t >= x[-1]:
        return y[-1]
    i = max(k for k in range(len(x) - 1) if x[k] <= t)
    h = x[i + 1] - x[i]
    u = (t - x[i]) / h
    return (y[i] * (2 * u ** 3 - 3 * u * u + 1) + m[i] * h * (u ** 3 - 2 * u * u + u)
            + y[i + 1] * (3 * u * u - 2 * u ** 3) + m[i + 1] * h * (u ** 3 - u * u))


def raices(v, rumbo_camino, velocidad, rumbo, total):
    """`Root` por cuadro: avanza hacia `rumbo_camino` con `velocidad(t)` (de 0 a 1) y mira hacia `rumbo(t)`."""
    d = rz(rumbo_camino) @ np.array([0, -1.0, 0])
    lugar, fuera = np.zeros(3), []
    for i in range(total + 1):
        if i:
            lugar = lugar + d * v / FPS * sum(velocidad(i - 1 + (j + 0.5) / 8) for j in range(8)) / 8
        m = np.eye(4)
        m[:3, :3], m[:3, 3] = rz(rumbo(i)), lugar
        fuera.append(m)
    return fuera


def girar(c, P, hueso, R):
    """Gira `hueso` y todo lo que cuelga de él alrededor de su articulación."""
    q = P[hueso][:3, 3].copy()
    T = np.eye(4)
    T[:3, :3], T[:3, 3] = R, q - R @ q
    for h in c.tronco:
        x = h
        while x and x != hueso:
            x = c.padres.get(x)
        if x:
            P[h] = T @ P[h]


def tronco(c, A, B, pesos, cadera, extras):
    """El tronco: locales del reposo `A` al trote `B` con `pesos(hueso)`, la cadera en `cadera` y los giros de `extras` encima."""
    P = {}
    for h in c.tronco:
        L = mezcla(A["tronco"][h], B["tronco"][h], pesos(h))
        if h == "Hips":
            L[:3, 3] = cadera
            P[h] = L
        else:
            P[h] = P[c.padres[h]] @ L
    for hueso, R in extras:
        girar(c, P, hueso, R)
    return P


def liso(x, fijo, peso):
    """`x` (cuadros, canales) llevado a lo que menos cambia de aceleración sin alejarse de él: `peso` es cuánto se respeta cada cuadro y los de
    `fijo` no se mueven."""
    n = len(x)
    D = np.zeros((n - 3, n))
    for i in range(n - 3):
        D[i, i:i + 4] = (-1.0, 3.0, -3.0, 1.0)
    A, libre = D.T @ D, ~fijo
    W = np.broadcast_to(peso, n)[libre]
    y = x.copy()
    y[libre] = np.linalg.solve(A[np.ix_(libre, libre)] + np.diag(W), W[:, None] * x[libre] - A[np.ix_(libre, fijo)] @ x[fijo])
    return y


def _giros(ms, fijo, peso):
    """`liso` para orientaciones 3x3."""
    q = [cuaternion(m) for m in ms]
    for i in range(1, len(q)):
        if q[i] @ q[i - 1] < 0:
            q[i] = -q[i]
    return [matriz(v) for v in liso(np.array(q), fijo, peso)]


RAS = 0.018                                      # metros del suelo: más abajo, lo que vuela no avanza (del todo, a ras)
BRAZO = 0.15                                     # cuánto de lo planeado respetan los brazos, comparado con el resto del cuerpo
RAS_CUADROS = 6                                  # a cuántos cuadros de un apoyo vale lo anterior


def suavizar(c, cuadros, antes, despues, cuerpo=0.04, vuela=0.25, ras=True):
    """Reparte en el tiempo todo lo planeado, para que ningún hueso tenga tirones. `antes` y `despues` son los dos cuadros vecinos (del reposo o
    del trote): con ellos y las puntas clavadas, el clip empalma en posición y velocidad. Un pie apoyado sigue apoyado en el mismo punto."""
    todo = [*antes, *cuadros, *despues]
    n = len(todo)
    puntas = np.zeros(n, bool)
    puntas[:3], puntas[-3:] = True, True
    # al salir de una punta se respeta menos lo planeado: la aceleración entra de a poco, sobre todo saliendo del reposo
    cuerpo = cuerpo * np.array([0.05 + 0.95 * tramo(min(i - 2, n - 3 - i), 0, 12) for i in range(n)])
    numeros = lambda v, fijo=puntas, peso=cuerpo: liso(np.array(v, float).reshape(n, -1), fijo, peso)
    tronco_ = [{} for _ in range(n)]
    for h in c.tronco:
        if h == "Hips":
            locales = [q["tronco"][h] for q in todo]
        else:
            locales = [np.linalg.inv(q["tronco"][c.padres[h]]) @ q["tronco"][h] for q in todo]
        brazo = any(x in h for x in ("Arm", "Hand", "Shoulder"))                   # van lejos del eje: con más reparto, o dan latigazos
        R = _giros([m[:3, :3] for m in locales], puntas, cuerpo * (BRAZO if brazo else 1.0))
        T = numeros([m[:3, 3] for m in locales])
        for i in range(n):
            m = np.eye(4)
            m[:3, :3], m[:3, 3] = R[i], T[i]
            tronco_[i][h] = m if h == "Hips" else tronco_[i][c.padres[h]] @ m
    pies = [{} for _ in range(n)]
    rodillas = [{} for _ in range(n)]
    for l in "LR":
        p = [q["pies"][l] for q in todo]
        suelo = np.array([bool(x["suelo"]) for x in p])
        peso = np.where(suelo, 4.0, vuela)
        rumbo, cab, dedos = (numeros(np.unwrap([x[k] for x in p]), puntas, peso)[:, 0] for k in ("rumbo", "cab", "dedos"))
        Q, Qd = (_giros([x[k] for x in p], puntas, peso) for k in ("Q", "Qd"))
        hechos = []
        for i, x in enumerate(p):
            f = {**x, "rumbo": rumbo[i], "cab": cab[i], "dedos": dedos[i], "Q": Q[i], "Qd": Qd[i]}
            if puntas[i]:
                f = x
            elif suelo[i]:
                if abs(x["dedos"] + max(0.0, x["cab"])) < 1e-6:
                    f["dedos"] = -max(0.0, cab[i])
                f["tobillo"] = c.tobillo(l, bola_de(c, l, x), rumbo[i], cab[i], Q[i])
            hechos.append(f)
        # se suaviza el camino de la punta, no el del tobillo: así la del pie apoyado queda quieta y al despegar sube antes de irse
        punta = np.array([c.bola(l, f if suelo[i] else p[i]) for i, f in enumerate(hechos)])
        # la altura se respeta más que el avance: lo que despega sube de verdad
        punta = np.column_stack([liso(punta[:, :2], suelo | puntas, vuela), liso(punta[:, 2:], suelo | puntas, 6 * vuela)])
        hechos = [f if suelo[i] or puntas[i] else {**f, "tobillo": punta[i] - c.giro_pie(f) @ c.pie[l]["base"]} for i, f in enumerate(hechos)]
        # lo que vuela rozando el suelo (talón o punta) no avanza: a ras, `plantar.py` lo toma por apoyo y corrige todo el vuelo
        for i in np.flatnonzero(~(suelo | puntas)) if ras else ():
            cerca = [k for k in range(max(0, i - RAS_CUADROS), min(n, i + RAS_CUADROS + 1)) if suelo[k]]
            if cerca:
                k, f = min(cerca, key=lambda k: abs(k - i)), hechos[i]
                talon, bola = f["tobillo"] + c.giro_pie(f) @ c.pie[l]["talon"], c.bola(l, f)
                que = "talon" if talon[2] < bola[2] - c.alto else "base"
                lugar = lambda x: x["tobillo"] + c.giro_pie(x) @ c.pie[l][que]
                corre = (lugar(hechos[k]) - lugar(f)) * (1 - sstep(c.bajo(l, f) / RAS)) * (1, 1, 0)
                hechos[i] = {**f, "tobillo": f["tobillo"] + corre}
        hunde = np.array([0.0 if suelo[i] or puntas[i] else max(0.0, -c.bajo(l, f)) for i, f in enumerate(hechos)])
        sube = np.maximum(liso(hunde[:, None], suelo | puntas, 1.0)[:, 0], hunde)          # lo que el suavizado hundió, sin tirón
        for i, f in enumerate(hechos):
            pies[i][l] = {**f, "tobillo": f["tobillo"] + np.array([0, 0, sube[i]])}
        r = [q["rodillas"][l] for q in todo]
        saca = numeros([x["saca"] for x in r])
        giro = numeros(np.unwrap([x["rumbo"] for x in r]))[:, 0]
        muslo, canilla = (_giros([x[k] for x in r], puntas, cuerpo) for k in ("muslo", "canilla"))
        for i in range(n):
            rodillas[i][l] = dict(saca=saca[i] / np.linalg.norm(saca[i]), rumbo=giro[i], muslo=muslo[i], canilla=canilla[i])
    return [dict(tronco=tronco_[i], pies=pies[i], rodillas=rodillas[i]) for i in range(2, n - 2)]


def resolver(c, cuadros, raiz, talon=55, estira=None):
    """De lo planeado (tronco, pies en el suelo, rodillas) a las matrices: levanta talones, baja la cadera lo que falte y pone las piernas."""
    total = len(cuadros) - 1
    alcance = (estira or 0.993) * (c.l1 + c.l2)
    locales, talones = [], {l: np.zeros(total + 1) for l in "LR"}
    for i, q in enumerate(cuadros):
        C, P = raiz[i], q["tronco"]
        atras = np.linalg.inv(C)
        rr = math.atan2(C[1, 0], C[0, 0])
        pies, caderas = {}, {}
        for l, S in LADOS.items():
            p = q["pies"][l]
            caderas[l] = P["Hips"][:3, 3] + c.D(P, "Hips") @ c.pie[l]["cadera"]
            f = {**p, "tobillo": atras[:3, :3] @ p["tobillo"] + atras[:3, 3], "rumbo": p["rumbo"] - rr}
            if p["suelo"] and np.linalg.norm(f["tobillo"] - caderas[l]) > alcance and f["cab"] >= 0:
                bola = c.bola(l, f)
                lejos = lambda g: np.linalg.norm(c.tobillo(l, bola, f["rumbo"], g, f["Q"]) - caderas[l]) > alcance
                if (bola - caderas[l]) @ (rz(f["rumbo"]) @ np.array([0, -1.0, 0])) < 0.08:
                    poco, mucho = f["cab"], max(f["cab"], math.radians(talon))
                    for _ in range(14):
                        m = (poco + mucho) / 2
                        poco, mucho = (m, mucho) if lejos(m) else (poco, m)
                    talones[l][i] = mucho - f["cab"]
            pies[l] = f
        locales.append((pies, caderas))
    # el talón que se levanta por no alcanzar entra y sale sin tirón, y el pie sigue así al despegar
    puntas = np.zeros(total + 5, bool)
    puntas[:3], puntas[-3:] = True, True
    for l in "LR":
        suelo = np.array([False] * 2 + [bool(pies[l]["suelo"]) for pies, _ in locales] + [False] * 2)
        pide = np.concatenate([[0, 0], talones[l], [0, 0]])
        liso_ = liso(pide[:, None], puntas, np.where(suelo, 0.5, 0.01))[:, 0]
        talones[l] = np.where(suelo, np.maximum(liso_, pide), np.maximum(liso_, 0.0))[2:-2]
    falta = [0.0] * (total + 1)
    for i, (pies, caderas) in enumerate(locales):
        for l in "LR":
            f, mas = pies[l], talones[l][i] if 0 < i < total else 0.0
            if mas > 1e-4:
                bola = c.bola(l, f)
                f = pies[l] = {**f, "cab": f["cab"] + mas, "dedos": f["dedos"] - mas if f["suelo"] else f["dedos"],
                               "tobillo": bola - c.giro_pie({**f, "cab": f["cab"] + mas}) @ c.pie[l]["base"]}
            if f["suelo"]:
                v = caderas[l] - f["tobillo"]
                alto = math.sqrt(max(alcance ** 2 - v[0] ** 2 - v[1] ** 2, 0.01))
                falta[i] = max(falta[i], v[2] - alto)
    r = 4
    ancho = [max(falta[max(0, i - r):i + r + 1]) for i in range(total + 1)]
    baja = [sum(ancho[max(0, i - r):i + r + 1]) / len(ancho[max(0, i - r):i + r + 1]) for i in range(total + 1)]
    baja = [0.0] * 3 + [max(f, b) for f, b in zip(falta, baja)][1:-1] + [0.0] * 3    # las puntas no bajan y se llega sin tirón
    puntas = np.zeros(len(baja), bool)
    puntas[:3], puntas[-3:] = True, True
    baja = np.maximum(liso(np.array(baja)[:, None], puntas, 0.3)[2:-2, 0], 0.0)
    vista = {h: [] for h in c.huesos}
    for i, q in enumerate(cuadros):
        P, (pies, caderas) = q["tronco"], locales[i]
        for h in c.tronco:
            P[h][2, 3] -= baja[i]
        for l, S in LADOS.items():
            a, p, r_ = caderas[l] - (0, 0, baja[i]), pies[l], c.pie[l]
            rodilla_d, canilla_d = q["rodillas"][l]["muslo"], q["rodillas"][l]["canilla"]
            saca = rz(q["rodillas"][l]["rumbo"] - math.atan2(raiz[i][1, 0], raiz[i][0, 0])) @ q["rodillas"][l]["saca"]
            meta = p["tobillo"]
            if estira and not p["suelo"]:                                   # en el aire tampoco se estira del todo: recoge el pie
                meta = a + (meta - a) * min(1.0, alcance / np.linalg.norm(meta - a))
            muslo, canilla, rodilla, tobillo = c._ik(l, a, meta, saca)
            G = c.giro_pie(p) @ rz(-r_["r0"])
            Gd = rz(p["rumbo"]) @ rx(p["cab"] + p["dedos"]) @ p["Qd"] @ rz(-r_["r0"])
            for h, D, lugar in (("UpperLeg", muslo @ rodilla_d, a), ("LowerLeg", canilla @ canilla_d, rodilla), ("Foot", G, tobillo),
                                ("Toes", Gd, tobillo + G @ r_["toes"])):
                m = np.eye(4)
                m[:3, :3], m[:3, 3] = D @ c.rest[S + h][:3, :3], lugar
                P[S + h] = m
        for h in c.huesos:
            vista[h].append(P[h])
    return vista, raiz


def rodilla(c, l, t, total, fase, rumbo_pie, rumbo_cadera, entra=8, sale=10):
    """Hacia dónde apunta la rodilla: sale del reposo, va hacia donde apunta el pie (y algo como la cadera) y termina como en el trote."""
    A, B = c.reposo["piernas"][l], fase["piernas"][l]
    con_pie = np.array([-0.05 * SIGNO[l], -1.0, -0.05])                 # apenas adentro, como en el trote: hacia afuera, en rana
    con_pie /= np.linalg.norm(con_pie)
    a, b = tramo(t, 0, entra), tramo(t, total - sale, total)
    saca = A["saca"] * (1 - a) + con_pie * a
    saca = saca * (1 - b) + B["saca"] * b
    w = tramo(t, 0, total)
    medio = campana(t, (0, entra), (total - sale, total))
    return dict(saca=saca / np.linalg.norm(saca), rumbo=rumbo_pie + 0.2 * medio * (rumbo_cadera - rumbo_pie),
                muslo=entre(A["muslo"], B["muslo"], w), canilla=entre(A["canilla"], B["canilla"], w))


def arranque(c, grados, lado, primero):
    """Del reposo al trote `grados` hacia `lado` ("L" o "R"), dando el primer paso con el pie `primero`."""
    k = ARRANQUE[grados]
    total, sale, pisa, sigue = (k[x] for x in ("total", "sale", "pisa", "sigue"))
    A_, B_ = primero, OTRO[primero]
    signo = SIGNO[lado] if grados else 0.0
    th = math.radians(grados) * signo
    fin = 16.0 if A_ == "L" else 0.0                                    # el cuadro del trote en que pisa el segundo pie
    fin = fin + (c.n if fin < total else 0) * math.ceil(total / c.n)
    def velocidad(t):
        x = min(1.0, max(0.0, (t - k["espera"]) / (total - 1 - k["espera"])))
        return (1 - (1 - x) ** EMPUJE) * (1 - k["lento"] * (1 - sstep(x / 0.7)))

    rumbo = lambda t: th * tramo(t, 1, k["raiz"])
    raiz = raices(c.v, th, velocidad, rumbo, total)
    camino = [m[:3, 3] for m in raiz]
    frente, izq = rz(th) @ np.array([0, -1.0, 0]), rz(th) @ np.array([1.0, 0, 0])
    fase = lambda t: c.fase(fin - total + t)
    trote = lambda l, t: al_mundo(raiz[int(t)], rumbo(int(t)), fase(t)["pies"][l])
    quieto = {l: {**c.reposo["pies"][l], "suelo": True} for l in "LR"}
    bola0 = {l: bola_de(c, l, quieto[l]) for l in "LR"}
    plano = np.eye(3)

    # el primer pie: sale del reposo, pisa adelante y abierto, y vuelve a salir hacia donde lo tiene el trote al final
    # tras media vuelta el pie de atrás queda del lado contrario: el que pisa va por fuera de él, o las piernas se cruzan
    costado = max(ABRE, SIGNO[A_] * ((bola0[B_] - camino[pisa]) @ izq) + k["libre"])
    lugar = camino[pisa] + frente * ADELANTE + izq * SIGNO[A_] * costado
    lugar[2] = c.alto
    abierto = A_ == lado or not grados
    rumbo1 = th * (0.95 if abierto else 0.85) + SIGNO[A_] * math.radians(5)
    vuelve = next((t for t in range(pisa + 5, total - 7) if (camino[t] - lugar) @ frente > DEJA), total - 7)

    def primer(t):
        antes = plantado(c, A_, bola0[A_], quieto[A_]["rumbo"], quieto[A_]["cab"], quieto[A_]["Q"])
        if t <= sale:
            return antes
        u = (t - sale) / (pisa - sale)
        if u <= DESPEGA:                                                        # talón arriba con la punta quieta
            return plantado(c, A_, bola0[A_], quieto[A_]["rumbo"], quieto[A_]["cab"] + pelado(u), quieto[A_]["Q"])
        if t <= pisa:
            meta = plantado(c, A_, lugar, rumbo1, math.radians(-8), plano)
            eje_ = {"tobillo": c.tobillo(B_, bola0[B_], 0, 0, plano)}
            curva = (signo, tramo(grados, 45, 120), 0.02 if abierto else 0.10) if grados > 45 else None
            juntos = JUNTOS if abierto else SEPARA                                       # cruzando, más holgura
            return vuelo(c, A_, antes, meta, u, 0.07 + 0.04 * grados / 180, eje_, th * 0.6, curva, pronto=0.5, separa=juntos, pela=DESPEGA)
        cab = math.radians(-8) * (1 - tramo(t, pisa, pisa + 3)) + math.radians(38) * tramo(t, pisa + 4, vuelve)
        queda = plantado(c, A_, lugar, rumbo1 + (th - rumbo1) * tramo(t, pisa + 6, vuelve), cab, plano)      # gira ya con el talón arriba
        if t <= vuelve:
            return queda
        base = plantado(c, A_, lugar, th, math.radians(38), plano)
        meta = al_mundo(raiz[total], rumbo(total), fase(total)["pies"][A_])
        u = (t - vuelve) / (total - vuelve)
        p = vuelo(c, A_, base, meta, u, 0.06, pronto=1.0, separa=JUNTOS, pela=0.0)
        return {**mezcla(p, trote(A_, t), u ** 3 * (u * (6 * u - 15) + 10)), "suelo": False}

    # el segundo pie: gira sobre los dedos, empuja y da la zancada que ya es del trote
    pivote = math.radians(min(130.0, grados * k["pivota"])) * signo

    def segundo(t):
        cab = math.radians(42) * curva(min(t, sigue), TALONEA + [(sigue, 1)], sigue) + math.radians(16) * math.sin(math.pi * tramo(t, 1, sigue)) * (grados > 0)
        r = quieto[B_]["rumbo"] + pivote * tramo(t, 1, sigue - 1)
        Q = entre(quieto[B_]["Q"], plano, tramo(t, 0, 6))
        if t <= sigue:
            return plantado(c, B_, bola0[B_], r, cab, Q)
        antes = plantado(c, B_, bola0[B_], quieto[B_]["rumbo"] + pivote, math.radians(42), plano)
        meta = al_mundo(raiz[total], rumbo(total), fase(total)["pies"][B_])
        u = (t - sigue) / (total - sigue)
        p = vuelo(c, B_, antes, meta, u, 0.14, primer(t), th, pronto=0.75, separa=JUNTOS, pela=0.0)
        return {**mezcla(p, trote(B_, t), sstep((t - (total - 9)) / 9)), "suelo": False}

    pie = {A_: primer, B_: segundo}
    rodillas_de = lambda F, pies, t, cad: {l: rodilla(c, l, t, total, F, pies[l]["rumbo"], cad) for l in "LR"}
    # los vecinos: el reposo quieto antes y el trote que sigue después
    P = tronco(c, c.reposo, c.reposo, lambda h: 0, c.reposo["cadera"], [])
    antes = [dict(tronco=P, pies={l: {**quieto[l]} for l in "LR"}, rodillas=rodillas_de(fase(0), quieto, 0, 0.0))] * 2
    paso = raiz[total][:3, 3] - raiz[total - 1][:3, 3]
    despues = []
    for i in (1, 2):
        F, C = fase(total + i), raiz[total].copy()
        C[:3, 3] = C[:3, 3] + paso * i
        pies = {l: {**al_mundo(C, th, F["pies"][l]), "suelo": l == B_} for l in "LR"}
        P = tronco(c, c.reposo, F, lambda h: 1, F["cadera"], [])
        despues.append(dict(tronco=P, pies=pies, rodillas=rodillas_de(F, pies, total, th)))
    cuadros = []
    lateral = np.array([SIGNO[B_], 0.0, 0.0])                            # hacia el pie que empuja
    for t in range(total + 1):
        F = fase(t)
        w = tramo(t, 0, min(16, total - 8))
        fuerza = campana(t, (0, 8), (total - 15, total - 1))
        rr = rumbo(t)
        # la mirada va primero, después el pecho, la cadera y por último `Root`
        cad = th * tramo(t, 0, k["raiz"] * 0.85)
        pecho = th * tramo(t, 0, k["raiz"] * 0.66)
        cara = th * tramo(t, 0, k["raiz"] * 0.45)
        pecho = cad + max(-0.75, min(0.75, pecho - cad))
        cara = pecho + max(-0.6, min(0.6, cara - pecho))
        hacia = rz(rr).T @ frente                                            # a dónde va, visto desde `Root`
        cadera = c.reposo["cadera"] * (1 - w) + F["cadera"] * w
        cadera = cadera + hacia * LANZADA * k["lanza"] * curva(t, LANZA, total)     # el peso se va antes que los pies
        cadera = cadera + lateral * 0.030 * campana(t, (0, 4), (5, sale + 10))
        # la altura baja pareja hasta la del trote al pisar, más el hundimiento del empuje; el rebote del trote entra recién con la primera pisada
        z0, zp = c.reposo["cadera"][2], c.fase(fin)["cadera"][2]
        rebota = tramo(t, total - 16, total - 8) * (0.6 + 0.4 * tramo(t, total - 8, total - 3))
        cadera[2] = z0 + (zp - z0) * tramo(t, 0, pisa) + (F["cadera"][2] - zp) * rebota - HONDO * k["hunde"] * curva(t, HUNDE, total)
        acostado = min(1.0, grados / 90) * signo * campana(t, (1, 10), (k["raiz"], total - 1))

        def inclina(yaw, adelante, lado_=0.0):
            y = yaw - rr
            return rz(y) @ ry(math.radians(lado_)) @ rx(math.radians(adelante)) @ rz(-y)

        extras = [("Hips", rz(cad - rr)), ("Hips", inclina(cad, 0, 4 * acostado)),
                  ("Spine", inclina(pecho, 0, 3 * acostado) @ rz((pecho - cad) * 0.5)),
                  ("Chest", inclina(pecho, 0, 5 * acostado) @ rz((pecho - cad) * 0.5)),
                  ("Neck", rz((cara - pecho) * 0.5) @ inclina(cara, -1 * fuerza, -4 * acostado)),
                  ("Head", rz((cara - pecho) * 0.5) @ inclina(cara, -3 * fuerza, -5 * acostado))]
        for l, S in LADOS.items():
            abre = 10 * campana(t, (1, 7), (total - 14, total - 1))
            extras.append((S + "UpperArm", rz(pecho - rr) @ ry(math.radians(-SIGNO[l] * abre)) @ rz(rr - pecho)))
        # los brazos salen ya con la pose del trote de la primera pisada, y de ahí siguen el ciclo
        brazos = fase(max(t, pisa) + max(0.0, 5 - abs(t - pisa)) ** 2 / 20)
        es_brazo = lambda h: "Arm" in h or "Hand" in h or "Shoulder" in h
        mezclado = {"tronco": {h: (brazos if es_brazo(h) else F)["tronco"][h] for h in c.tronco}}
        vivo = curva(t, BRACEO, total)
        P = tronco(c, c.reposo, mezclado, lambda h: vivo if es_brazo(h) else w, cadera, extras)
        # lo que le falte o sobre de inclinación, repartido en el tronco; la cabeza lo compensa a medias para seguir mirando al frente
        for _ in range(2):
            v = P["Neck"][:3, 3] - P["Hips"][:3, 3]
            falta = curva(t, INCLINA, total) - math.degrees(math.atan2(v @ hacia, v[2]))
            falta *= tramo(t, 0, 6) * (1 - tramo(t, total - 7, total))
            for hueso, parte in (("Hips", 0.45), ("Spine", 0.4), ("Chest", 0.2), ("Neck", -0.25), ("Head", -0.3)):
                girar(c, P, hueso, inclina(th, falta * parte))
        pies = {l: pie[l](t) for l in "LR"}
        for l in "LR":
            aparte(c, l, pies[l], pies[OTRO[l]], th, campana(t, (pisa, sigue + 3), (total - 7, total - 1)), 0.13)
        cuadros.append(dict(tronco=P, pies=pies, rodillas=rodillas_de(F, pies, t, cad)))
    return resolver(c, suavizar(c, cuadros, antes, despues), raiz, TALON, ESTIRA)


def casos():
    """{nombre: cómo se hace con un cuerpo}."""
    fuera = {}
    for grados in ARRANQUE:
        for lado in ("L", "R") if grados else (None,):
            for otro in (False, True)[:1 + (grados in OTRO_PIE)]:
                primero = (lado or "L") if not otro else OTRO[lado or "L"]
                nombre = "jog-start" + ("-turn-%s-%d" % (LADOS[lado].lower(), grados) if grados else "") + ("-r" if otro else "")
                fuera[nombre] = lambda c, g=grados, l=lado or "L", p=primero: arranque(c, g, l, p)
    return fuera


def reposo_del_goblin(ob):
    """El primer cuadro de `idle-loop`, leído del `.blend` del goblin sin tocarlo."""
    import bpy
    from corregir_animaciones.motor import manijas as M
    from corregir_animaciones.motor import poses
    blends = os.path.join(AQUI, "..", "personajes", "goblin")
    blend = max((f for f in os.listdir(blends) if f.startswith("goblin_v") and f.endswith(".blend")), key=lambda f: int(f[8:-6]))
    with bpy.data.libraries.load(os.path.join(blends, blend)) as (_, pide):
        pide.actions = ["idle-loop"]
    accion = pide.actions[0]
    poses.mostrar(ob, accion)
    G = poses.muestrear(ob, list(M.del_juego(ob)), [0])
    ob.animation_data.action = None
    bpy.data.actions.remove(accion)
    return {h: np.array(v[0]) for h, v in G.items()}


def hacer(ob):
    """{nombre: (vista, raiz)}, como `doblar.arco`: matrices de cada hueso vistas desde `Root`, y las de `Root`."""
    import bpy
    import trote as T
    if not hasattr(bpy.types.Action, "golpe_poses"):
        T.corregir_animaciones.register()
    T.M.usar(ob)
    cuerpo = Cuerpo(T.marcha(ob, T.correccion("jog-loop")[0]), reposo_del_goblin(ob))
    return {nombre: hace(cuerpo) for nombre, hace in casos().items()}


def exportar(carpeta):
    """El `.glb` de prueba con estos clips, el trote y nada más. No guarda el `.blend`."""
    import bpy
    import trote as T
    ob = bpy.data.objects["GoblinRig"]
    clips = hacer(ob)
    T.del_trote = lambda: {n: (lambda _, r=r: r) for n, r in clips.items()}
    for nombre in [n for n in clips if n in bpy.data.actions]:
        bpy.data.actions.remove(bpy.data.actions[nombre])
    T.completar(ob)
    trote, espejo = T.correccion("jog-loop")
    hecha, a = T.convertir.al_juego(ob, trote, espejo), bpy.data.actions["jog-loop"]
    for fc in [fc for fc in T.curvas.curvas(a) if fc.data_path.split('"')[1] in hecha]:
        T.curvas.curvas(a).remove(fc)
    T.curvas.densa(a, hecha)
    T.M.activar(ob, False)
    for pb in ob.pose.bones:
        pb.matrix_basis.identity()
    datos = ob.animation_data
    datos.action = None
    for pista in list(datos.nla_tracks):
        datos.nla_tracks.remove(pista)
    for nombre in [*clips, "jog-loop"]:
        a = bpy.data.actions[nombre]
        pista = datos.nla_tracks.new()
        pista.name = nombre
        pista.strips.new(nombre, 0, a).action_slot = a.slots[0]
    ob.data.bones["Root"].use_deform = True
    bpy.context.view_layer.objects.active = ob
    ob.hide_set(False)
    bpy.data.objects["Goblin"].hide_select = False
    for o in bpy.context.view_layer.objects:
        o.select_set(o is ob or o.name == "Goblin")
    os.makedirs(carpeta, exist_ok=True)
    bpy.ops.export_scene.gltf(filepath=os.path.join(carpeta, "arranques.glb"), export_format="GLB", use_selection=True, export_animations=True,
                              export_animation_mode="NLA_TRACKS", export_force_sampling=True, export_optimize_animation_size=False,
                              export_skins=True, export_yup=True, export_def_bones=True)


if __name__ == "__main__" and "--" in sys.argv:
    sys.path.insert(0, AQUI)                                          # Blender no agrega la carpeta del script
    exportar(os.path.abspath(sys.argv[sys.argv.index("--") + 1]))
