"""Arranques y frenadas del trote, por pisadas planificadas.

Del reposo (primer cuadro de `idle-loop`) al trote hacia 0, 45, 90, 135 y 180 grados a cada lado, saliendo con cada pie, y del trote al reposo
desde cada pisada. Son un borrador para corregir a mano.

    blender -b <copia de goblin_trote.blend> --python generador/arranques.py -- <carpeta>      # escribe <carpeta>/arranques.glb, no guarda

Todo sale de tres datos: la pose de reposo, el trote elegido y las tablas de abajo (cuándo pisa y suelta cada pie). `Root` lleva el camino,
el tronco mezcla el reposo con el trote y adelanta la mirada, los pies se planifican en el suelo y las piernas se resuelven al final. La
izquierda y la derecha son la misma cuenta con el signo cambiado.

Nombres: `jog-start`, `jog-start-turn-<lado>-<grados>`, `jog-stop`; con `-r`, el otro pie. En los arranques, sin `-r` da el primer paso el pie
del lado al que va (recto: el izquierdo). En las frenadas, sin `-r` frena el izquierdo (cuadro 0 del trote) y con `-r` el derecho (cuadro 16).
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
# termina de girar. `baja`: metros que se agacha de más. `pivota`: parte del giro que da el pie de atrás antes de soltarse. `lento`: cuánto
# se contiene la velocidad al principio, para girar antes de alejarse del pie que empuja.
ARRANQUE = {
    0: dict(total=29, sale=2, pisa=12, sigue=13, espera=0, raiz=1, baja=0.050, pivota=0.0, lento=0.0),
    45: dict(total=30, sale=2, pisa=12, sigue=14, espera=0, raiz=16, baja=0.060, pivota=0.7, lento=0.0),
    90: dict(total=33, sale=2, pisa=14, sigue=16, espera=1, raiz=21, baja=0.080, pivota=0.65, lento=0.2),
    135: dict(total=37, sale=2, pisa=17, sigue=19, espera=2, raiz=26, baja=0.095, pivota=0.6, lento=0.45),
    180: dict(total=41, sale=2, pisa=20, sigue=22, espera=2, raiz=30, baja=0.105, pivota=0.5, lento=0.65),
}
OTRO_PIE = [0, 45, 90]                           # más allá, salir con el otro pie cruza las piernas
EMPUJE = 1.7                                     # la velocidad sube como 1 - (1 - t)^EMPUJE: arranca de inmediato y llega sin tirón
ABRE = 0.135                                     # metros de cada pie al camino en las pisadas del arranque: base ancha
ADELANTE = 0.17                                  # el primer pie pisa estos metros delante de `Root`
DEJA = 0.26                                      # al quedar el primer pie estos metros detrás de `Root`, se suelta
SEPARA = 0.19                                    # al pasar un pie junto al otro, lo mínimo de costado
# Frenadas. `raiz`: cuadros que tarda `Root` en detenerse. El pie que acaba de pisar se clava; el otro pasa (pisa en `pisa`) y el primero se
# junta después (sale en `junta`, pisa en `llega`).
FRENADA = dict(total=42, raiz=21, pisa=11, junta=17, llega=29, baja=0.125, atras=0.11, asienta=0.018)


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


def vuelo(c, l, a, b, u, alto, otro=None, rumbo=0.0, arco=None, pronto=0.75):
    """El pie en el aire, de `a` a `b` (u de 0 a 1): sale y llega quieto, recoge el talón al salir y muestra la punta antes de pisar. Si pasa
    junto al pie `otro`, lo rodea por su lado visto desde `rumbo`. `arco` = (sentido, cuánto, holgura): en los giros grandes va alrededor del pie
    `otro`, en el sentido en que gira el cuerpo, en vez de ir derecho, y se abre `holgura` metros más a mitad de camino."""
    e = sstep(u)
    p = mezcla({k: a[k] for k in ("Q", "Qd")}, {k: b[k] for k in ("Q", "Qd")}, e)
    p["rumbo"] = a["rumbo"] + (b["rumbo"] - a["rumbo"]) * sstep((u - 0.05) / 0.85)
    p["cab"] = a["cab"] * (1 - sstep(u / 0.55)) + b["cab"] * sstep((u - 0.55) / 0.45) + math.radians(20) * math.sin(math.pi * min(1.0, u / 0.65)) ** 2
    p["dedos"] = a["dedos"] * (1 - sstep(u / 0.4)) + b["dedos"] * sstep((u - 0.6) / 0.4)
    t = a["tobillo"] + (b["tobillo"] - a["tobillo"]) * e
    if arco is not None:
        da, db = a["tobillo"] - otro["tobillo"], b["tobillo"] - otro["tobillo"]
        fa, fb = math.atan2(da[1], da[0]), math.atan2(db[1], db[0])
        barre = (fb - fa) % (2 * math.pi) if arco[0] > 0 else -((fa - fb) % (2 * math.pi))
        if abs(barre) < 1.6 * math.pi:
            radio = math.hypot(*da[:2]) * (1 - e) + math.hypot(*db[:2]) * e
            radio = max(radio, SEPARA * math.sin(math.pi * e)) + arco[2] * math.sin(math.pi * e)
            ang = fa + barre * e
            redondo = otro["tobillo"][:2] + radio * np.array([math.cos(ang), math.sin(ang)])
            t[:2] = t[:2] * (1 - arco[1]) + redondo * arco[1]
    t[2] += alto * math.sin(math.pi * u ** pronto) ** 1.3
    if otro is not None:
        izq = rz(rumbo) @ np.array([1.0, 0, 0])
        frente = rz(rumbo) @ np.array([0, -1.0, 0])
        d = t - otro["tobillo"]
        falta = SEPARA - SIGNO[l] * (d @ izq)
        cerca = max(0.0, 1 - ((d @ frente) / 0.45) ** 2)
        if falta > 0:
            t += izq * SIGNO[l] * falta * sstep(cerca) * math.sin(math.pi * u) ** 2
    p["tobillo"] = t
    p["tobillo"][2] += max(0.0, -c.bajo(l, p)) * tramo(min(u, 1 - u), 0, 0.12)
    p["suelo"] = False
    return p


def aparte(c, l, p, otro, rumbo, w):
    """El último empujón de costado, también contra el pie que viene del trote o va hacia él."""
    izq, frente = rz(rumbo) @ np.array([1.0, 0, 0]), rz(rumbo) @ np.array([0, -1.0, 0])
    d = p["tobillo"] - otro["tobillo"]
    falta = 0.15 - SIGNO[l] * (d @ izq)
    if falta > 0 and not p["suelo"]:
        p["tobillo"] = p["tobillo"] + izq * SIGNO[l] * falta * sstep(1 - ((d @ frente) / 0.4) ** 2) * w


def al_mundo(C, rumbo_raiz, p):
    """Un pie visto desde `Root`, puesto en el suelo."""
    return {**p, "tobillo": C[:3, :3] @ p["tobillo"] + C[:3, 3], "rumbo": p["rumbo"] + rumbo_raiz, "suelo": False}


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


def resolver(c, cuadros, raiz):
    """De lo planeado (tronco, pies en el suelo, rodillas) a las matrices: levanta talones, baja la cadera lo que falte y pone las piernas."""
    total = len(cuadros) - 1
    alcance = 0.993 * (c.l1 + c.l2)
    falta = [0.0] * (total + 1)
    locales = []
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
                    poco, mucho = f["cab"], max(f["cab"], math.radians(55))
                    for _ in range(14):
                        m = (poco + mucho) / 2
                        poco, mucho = (m, mucho) if lejos(m) else (poco, m)
                    f = {**f, **plantado(c, l, bola, f["rumbo"], mucho, f["Q"])}
            if p["suelo"]:
                v = caderas[l] - f["tobillo"]
                alto = math.sqrt(max(alcance ** 2 - v[0] ** 2 - v[1] ** 2, 0.01))
                falta[i] = max(falta[i], v[2] - alto)
            pies[l] = f
        locales.append((pies, caderas))
    r = 4
    ancho = [max(falta[max(0, i - r):i + r + 1]) for i in range(total + 1)]
    baja = [sum(ancho[max(0, i - r):i + r + 1]) / len(ancho[max(0, i - r):i + r + 1]) for i in range(total + 1)]
    baja = [max(f, b) * min(1.0, min(i, total - i) / 3) for i, (f, b) in enumerate(zip(falta, baja))]
    vista = {h: [] for h in c.huesos}
    for i, q in enumerate(cuadros):
        P, (pies, caderas) = q["tronco"], locales[i]
        for h in c.tronco:
            P[h][2, 3] -= baja[i]
        for l, S in LADOS.items():
            a, p, r_ = caderas[l] - (0, 0, baja[i]), pies[l], c.pie[l]
            rodilla_d, canilla_d = q["rodillas"][l]["muslo"], q["rodillas"][l]["canilla"]
            saca = rz(q["rodillas"][l]["rumbo"] - math.atan2(raiz[i][1, 0], raiz[i][0, 0])) @ q["rodillas"][l]["saca"]
            muslo, canilla, rodilla, tobillo = c._ik(l, a, p["tobillo"], saca)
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
    """Hacia dónde apunta la rodilla: sale del reposo, va adelante y afuera como el pie (y algo como la cadera) y termina como en el trote."""
    A, B = c.reposo["piernas"][l], fase["piernas"][l]
    afuera = np.array([0.32 * SIGNO[l], -1.0, -0.05])
    afuera /= np.linalg.norm(afuera)
    a, b = tramo(t, 0, entra), tramo(t, total - sale, total)
    saca = A["saca"] * (1 - a) + afuera * a
    saca = saca * (1 - b) + B["saca"] * b
    w = tramo(t, 0, total)
    medio = campana(t, (0, entra), (total - sale, total))
    return dict(saca=saca / np.linalg.norm(saca), rumbo=rumbo_pie + 0.45 * medio * (rumbo_cadera - rumbo_pie),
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
    lugar = camino[pisa] + frente * ADELANTE + izq * SIGNO[A_] * ABRE
    lugar[2] = c.alto
    abierto = A_ == lado or not grados
    rumbo1 = th * (0.95 if abierto else 0.85) + SIGNO[A_] * math.radians(5)
    vuelve = next((t for t in range(pisa + 5, total - 7) if (camino[t] - lugar) @ frente > DEJA), total - 7)

    def primer(t):
        antes = plantado(c, A_, bola0[A_], quieto[A_]["rumbo"], quieto[A_]["cab"], quieto[A_]["Q"])
        if t <= sale:
            return antes
        if t <= pisa:
            meta = plantado(c, A_, lugar, rumbo1, math.radians(-8), plano)
            eje_ = {"tobillo": c.tobillo(B_, bola0[B_], 0, 0, plano)}
            curva = (signo, tramo(grados, 45, 120), 0.02 if abierto else 0.10) if grados > 45 else None
            return vuelo(c, A_, antes, meta, (t - sale) / (pisa - sale), 0.07 + 0.04 * grados / 180, eje_, th * 0.6, curva)
        cab = math.radians(-8) * (1 - tramo(t, pisa, pisa + 3)) + math.radians(38) * tramo(t, pisa + 4, vuelve)
        queda = plantado(c, A_, lugar, rumbo1 + (th - rumbo1) * tramo(t, pisa + 6, vuelve), cab, plano)      # gira ya con el talón arriba
        if t <= vuelve:
            return queda
        base = plantado(c, A_, lugar, th, math.radians(38), plano)
        meta = al_mundo(raiz[total], rumbo(total), fase(total)["pies"][A_])
        u = (t - vuelve) / (total - vuelve)
        p = vuelo(c, A_, base, meta, u, 0.06)
        return {**mezcla(p, trote(A_, t), sstep(u)), "suelo": False}

    # el segundo pie: gira sobre los dedos, empuja y da la zancada que ya es del trote
    pivote = math.radians(min(95.0, grados * k["pivota"])) * signo

    def segundo(t):
        cab = math.radians(42) * tramo(t, 3, sigue) + math.radians(16) * math.sin(math.pi * tramo(t, 1, sigue)) * (grados > 0)
        r = quieto[B_]["rumbo"] + pivote * tramo(t, 1, sigue - 1)
        Q = entre(quieto[B_]["Q"], plano, tramo(t, 0, 6))
        if t <= sigue:
            return plantado(c, B_, bola0[B_], r, cab, Q)
        antes = plantado(c, B_, bola0[B_], quieto[B_]["rumbo"] + pivote, math.radians(42), plano)
        meta = al_mundo(raiz[total], rumbo(total), fase(total)["pies"][B_])
        u = (t - sigue) / (total - sigue)
        p = vuelo(c, B_, antes, meta, u, 0.14, primer(t), th, pronto=0.6)
        return {**mezcla(p, trote(B_, t), sstep((t - (total - 9)) / 9)), "suelo": False}

    pie = {A_: primer, B_: segundo}
    cuadros = []
    lateral = np.array([SIGNO[B_], 0.0, 0.0])                            # hacia el pie que empuja
    for t in range(total + 1):
        F = fase(t)
        w = tramo(t, 0, min(16, total - 8))
        vivo = 1 + 0.35 * campana(t, (2, 9), (total - 14, total - 1))
        fuerza = campana(t, (0, 9), (total - 15, total - 1))
        rr = rumbo(t)
        # la mirada va primero, después el pecho, la cadera y por último `Root`
        cad = th * tramo(t, 0, k["raiz"] * 0.85)
        pecho = th * tramo(t, 0, k["raiz"] * 0.66)
        cara = th * tramo(t, 0, k["raiz"] * 0.45)
        pecho = cad + max(-0.75, min(0.75, pecho - cad))
        cara = pecho + max(-0.6, min(0.6, cara - pecho))
        cadera = c.reposo["cadera"] * (1 - w) + F["cadera"] * w
        cadera = cadera + rz(rr).T @ frente * 0.055 * campana(t, (0, 7), (total - 14, total - 1))     # el peso se va antes que los pies
        cadera = cadera + lateral * 0.030 * campana(t, (0, 4), (5, sale + 10))
        cadera[2] -= k["baja"] * campana(t, (0, 8), (total - 15, total - 1))
        acostado = min(1.0, grados / 90) * signo * campana(t, (1, 10), (k["raiz"], total - 1))

        def inclina(yaw, adelante, lado_=0.0):
            y = yaw - rr
            return rz(y) @ ry(math.radians(lado_)) @ rx(math.radians(adelante)) @ rz(-y)

        extras = [("Hips", rz(cad - rr)), ("Hips", inclina(cad, 7 * fuerza, 4 * acostado)),
                  ("Spine", inclina(pecho, 5 * fuerza, 3 * acostado) @ rz((pecho - cad) * 0.5)),
                  ("Chest", inclina(pecho, 9 * fuerza, 5 * acostado) @ rz((pecho - cad) * 0.5)),
                  ("Neck", rz((cara - pecho) * 0.5) @ inclina(cara, -6 * fuerza, -4 * acostado)),
                  ("Head", rz((cara - pecho) * 0.5) @ inclina(cara, -10 * fuerza, -5 * acostado))]
        for l, S in LADOS.items():
            abre = 14 * campana(t, (1, 9), (total - 14, total - 1))
            extras.append((S + "UpperArm", rz(pecho - rr) @ ry(math.radians(-SIGNO[l] * abre)) @ rz(rr - pecho)))
        pesos = lambda h: w * vivo if ("Arm" in h or "Hand" in h or "Shoulder" in h) else w
        P = tronco(c, c.reposo, F, pesos, cadera, extras)
        pies = {l: pie[l](t) for l in "LR"}
        for l in "LR":
            aparte(c, l, pies[l], pies[OTRO[l]], th, campana(t, (pisa, sigue + 3), (total - 7, total - 1)))
        rod = {l: rodilla(c, l, t, total, F, pies[l]["rumbo"], cad) for l in "LR"}
        cuadros.append(dict(tronco=P, pies=pies, rodillas=rod))
    return resolver(c, cuadros, raiz)


def frenada(c, frena):
    """Del trote, cuando pisa el pie `frena`, al reposo."""
    k = FRENADA
    total, pisa, junta, llega = (k[x] for x in ("total", "pisa", "junta", "llega"))
    A_, B_ = frena, OTRO[frena]
    ini = 0.0 if A_ == "L" else 16.0
    velocidad = lambda t: 1 - tramo(t, 0, k["raiz"])
    raiz = raices(c.v, 0.0, velocidad, lambda t: 0.0, total)
    camino = [m[:3, 3] for m in raiz]
    avance = [0.0]
    for t in range(total):
        avance.append(avance[-1] + (velocidad(t) + velocidad(t + 1)) / 2)     # el trote corre mientras el cuerpo avanza
    fase = lambda t: c.fase(ini + avance[t])
    quieto = {l: {**c.reposo["pies"][l], "tobillo": c.reposo["pies"][l]["tobillo"] + camino[total], "suelo": True} for l in "LR"}
    bola1 = {l: bola_de(c, l, quieto[l]) for l in "LR"}
    plano = np.eye(3)
    a0, b0 = fase(0)["pies"][A_], fase(0)["pies"][B_]
    bolaA = bola_de(c, A_, a0)
    final = {l: plantado(c, l, bola1[l], quieto[l]["rumbo"], quieto[l]["cab"], quieto[l]["Q"]) for l in "LR"}

    def clavo(t):
        rueda = tramo(t, 0, 4)
        cab = a0["cab"] * (1 - rueda) + math.radians(30) * tramo(t, pisa + 1, junta)
        bola = bolaA.copy()
        bola[2] = bolaA[2] + (c.alto - bolaA[2]) * rueda
        queda = plantado(c, A_, bola, a0["rumbo"] * (1 - rueda), cab, entre(a0["Q"], plano, rueda))
        if t <= junta:
            queda["dedos"] = a0["dedos"] * (1 - rueda) + queda["dedos"] * rueda
            return queda
        if t >= llega:
            return final[A_]
        antes = plantado(c, A_, bolaA * (1, 1, 0) + (0, 0, c.alto), 0.0, math.radians(30), plano)
        return vuelo(c, A_, antes, final[A_], (t - junta) / (llega - junta), 0.085, final[B_])

    def pasa(t):
        if t >= pisa:
            return final[B_]
        p = vuelo(c, B_, {**b0, "suelo": False}, final[B_], t / pisa, 0.04, clavo(t))
        sigue = al_mundo(raiz[t], 0.0, fase(t)["pies"][B_])                    # al principio, el vuelo que ya traía
        return {**mezcla(p, sigue, 1 - sstep(t / (pisa - 2))), "suelo": False}

    pie = {A_: clavo, B_: pasa}
    cuadros = []
    for t in range(total + 1):
        F = fase(t)
        w = 1 - tramo(t, 3, total - 9)
        fuerza = campana(t, (0, 10), (15, 32))
        rebote = campana(t, (22, 30), (30, total))
        cadera = c.reposo["cadera"] * (1 - w) + F["cadera"] * w
        cadera = cadera + np.array([0, k["atras"], 0]) * campana(t, (0, 9), (16, 31))             # el peso atrás de la pierna que frena
        cadera = cadera + np.array([SIGNO[A_] * 0.028, 0, 0]) * campana(t, (2, 9), (12, 18))
        cadera = cadera + np.array([SIGNO[B_] * 0.035, 0, 0]) * campana(t, (14, 21), (24, 34))
        cadera[2] -= k["baja"] * campana(t, (1, 13), (19, total - 4)) + k["asienta"] * rebote
        torcido = math.radians(14 * SIGNO[A_] * fuerza)                  # el hombro del pie que frena se queda atrás
        extras = [("Hips", rz(torcido * 0.6) @ rx(math.radians(-8 * fuerza))), ("Spine", rx(math.radians(-8 * fuerza + 2 * rebote))),
                  ("Chest", rz(torcido * 0.4) @ rx(math.radians(-13 * fuerza + 3 * rebote))), ("Neck", rz(-torcido * 0.5) @ rx(math.radians(10 * fuerza))),
                  ("Head", rz(-torcido * 0.5) @ rx(math.radians(15 * fuerza - 2 * rebote)))]
        for l, S in LADOS.items():
            abre, sube = 36 * campana(t, (1, 11), (17, 36)), (34 if l == A_ else -10) * campana(t, (1, 12), (15, 34))      # un brazo adelante y otro atrás
            extras.append((S + "UpperArm", ry(math.radians(-SIGNO[l] * abre)) @ rx(math.radians(-sube))))
        P = tronco(c, c.reposo, F, lambda h: w, cadera, extras)
        pies = {l: pie[l](t) for l in "LR"}
        for l in "LR":
            aparte(c, l, pies[l], pies[OTRO[l]], 0.0, campana(t, (1, 4), (8, 11)))
        rod = {}
        for l in "LR":
            A, B = c.reposo["piernas"][l], F["piernas"][l]
            afuera = np.array([0.35 * SIGNO[l], -1.0, -0.05]) / math.hypot(0.35, 1.0)
            a, b = 1 - tramo(t, 0, 8), tramo(t, total - 12, total)
            saca = afuera * (1 - a) + B["saca"] * a
            saca = saca * (1 - b) + A["saca"] * b
            s = tramo(t, 0, total)
            rod[l] = dict(saca=saca / np.linalg.norm(saca), rumbo=pies[l]["rumbo"], muslo=entre(B["muslo"], A["muslo"], s),
                          canilla=entre(B["canilla"], A["canilla"], s))
        cuadros.append(dict(tronco=P, pies=pies, rodillas=rod))
    return resolver(c, cuadros, raiz)


def casos():
    """{nombre: cómo se hace con un cuerpo}."""
    fuera = {}
    for grados in ARRANQUE:
        for lado in ("L", "R") if grados else (None,):
            for otro in (False, True)[:1 + (grados in OTRO_PIE)]:
                primero = (lado or "L") if not otro else OTRO[lado or "L"]
                nombre = "jog-start" + ("-turn-%s-%d" % (LADOS[lado].lower(), grados) if grados else "") + ("-r" if otro else "")
                fuera[nombre] = lambda c, g=grados, l=lado or "L", p=primero: arranque(c, g, l, p)
    fuera["jog-stop"] = lambda c: frenada(c, "L")
    fuera["jog-stop-r"] = lambda c: frenada(c, "R")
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
    exportar(os.path.abspath(sys.argv[sys.argv.index("--") + 1]))
