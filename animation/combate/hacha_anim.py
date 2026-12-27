"""Animador del hacha: el cuerpo y los pies salen de poses clave; los brazos se resuelven sobre el mango.

Todo en metros, ejes del juego (+X izquierda, +Y arriba, +Z adelante) y en el mundo del clip: `root` avanza, los pies
se plantan en sitios fijos (bola del pie) y sólo se mueven dentro de un paso.
"""
import numpy as np

import hacha_brazos as HB
from animar import CURVAS, Animador
from motor import LADOS, eje, giro, mat, norm, quat, slerp

ESCALARES = ("root", "hips", "hrot", "spine", "chest", "mira", "gl", "s", "lfp", "rfp", "lfa", "rfa", "kl", "kr", "kw")
NEUTRO = dict(root=(0, 0, 0), hips=(0, 0, 0), hrot=(0, 0, 0), spine=(0, 0, 0), chest=(0, 0, 0), mira=(0, 0),
              lfp=(0,), rfp=(0,), lfa=(0, 0, 0), rfa=(0, 0, 0), kl=(0, 0, 1), kr=(0, 0, 1), kw=(0,))


def K(f, **k):
    return dict(f=f, **k)


def curva(claves, t, tipo):
    xs = [k[0] for k in claves]
    if t <= xs[0]:
        return claves[0][1]
    if t >= xs[-1]:
        return claves[-1][1]
    i = 0
    while i < len(xs) - 2 and t >= xs[i + 1]:
        i += 1
    h = xs[i + 1] - xs[i]
    u = (t - xs[i]) / h
    a, b = claves[i][1], claves[i + 1][1]

    def pendiente(k):
        if k == 0 or k == len(xs) - 1:
            return np.zeros_like(a)
        p, q, r = claves[k - 1][1], claves[k][1], claves[k + 1][1]
        h0, h1 = xs[k] - xs[k - 1], xs[k + 1] - xs[k]
        if tipo == "catmull":
            if np.allclose(p, q) or np.allclose(q, r):
                return np.zeros_like(a)
            return (r - p) / (h0 + h1)
        d0, d1 = (q - p) / h0, (r - q) / h1
        sirve = d0 * d1 > 1e-12
        w0, w1 = 2 * h1 + h0, h1 + 2 * h0
        s0, s1 = np.where(sirve, d0, 1), np.where(sirve, d1, 1)
        return np.where(sirve, (w0 + w1) / (w0 / s0 + w1 / s1), 0)

    u2, u3 = u * u, u * u * u
    return ((2 * u3 - 3 * u2 + 1) * a + (u3 - 2 * u2 + u) * h * pendiente(i)
            + (-2 * u3 + 3 * u2) * b + (u3 - u2) * h * pendiente(i + 1))


def rumbo(Q):
    d = Q @ np.array([0, 0, 1.0])
    return giro((np.degrees(np.arctan2(d[0], d[2])), 0, 0))


def envuelto(a):
    return (a + 180) % 360 - 180


def suavizar(x, sigma):
    r = int(3 * sigma) + 1
    n = np.exp(-.5 * (np.arange(-r, r + 1) / sigma) ** 2)
    n /= n.sum()
    return np.array([np.convolve(np.pad(x[:, k], r, mode="edge"), n, "valid") for k in range(x.shape[1])]).T


class Hacha(Animador):
    def __init__(self, cuerpo, brazos, ficha):
        self.c, self.br, self.f = cuerpo, brazos, ficha
        brazos.c_animador = self
        self.T = ficha["dur"]
        self.parte = {"base": self.base("guardia")}
        self.mundo = ficha.get("marco", "mundo") == "mundo"
        inicio = ficha.get("inicio")
        claves = [dict(k) for k in ficha["keys"]]
        if inicio:
            claves[0] = dict(inicio["canales"], f=0)
            if inicio["de_mundo"] != self.mundo:
                m = inicio["mundo"]
                if self.mundo:
                    claves[0].update(gl=m["gl"], d=m["d"], e=m["e"])
                else:
                    claves[0].update(gl=m["F"].T @ (m["gl"] - m["O"]), d=m["F"].T @ m["d"], e=m["F"].T @ m["e"])
        self.pistas = {}
        for n in ESCALARES:
            pista = [(k["f"], np.array(np.atleast_1d(k[n]), float)) for k in claves if n in k]
            if not pista or pista[0][0] > 0:
                if n in NEUTRO:
                    pista.insert(0, (0, np.array(NEUTRO[n], float)))
            self.pistas[n] = pista
        self.armas = [(k["f"], np.array(k["gl"], float), norm(np.array(k["d"], float)), np.array(k["e"], float))
                      for k in claves if "d" in k]
        self.inicio = inicio
        self.pies_inicio = inicio["pies"] if inicio else ficha["pies"]
        self.pasos = ficha.get("steps", [])

    def canales(self, t):
        v = {n: curva(p, t, "pchip") for n, p in self.pistas.items() if p}
        a = self.armas
        v["gl"] = curva([(x[0], x[1]) for x in a], t, "catmull")
        d = norm(curva([(x[0], x[2]) for x in a], t, "catmull"))
        e = curva([(x[0], x[3] / np.linalg.norm(x[3])) for x in a], t, "catmull")
        v["d"], v["e"] = d, norm(e - (e @ d) * d)
        return v

    def pie(self, lado, t):
        x, z, yaw = self.pies_inicio[lado]
        alto, lift, moviendo = 0.0, 0.0, False
        for l, t0, t1, x1, z1, yaw1, sube in self.pasos:
            if l != lado or t <= t0:
                continue
            if t >= t1:
                x, z, yaw = x1, z1, yaw1
                continue
            u = (t - t0) / (t1 - t0)
            k = CURVAS["io"](u)
            x, z, yaw = x + (x1 - x) * k, z + (z1 - z) * k, yaw + (yaw1 - yaw) * k
            alto = sube * np.sin(np.pi * u) ** .8
            moviendo = True
        return np.array([x, z]), float(yaw), alto, moviendo

    def pies(self, v, t):
        c, P, G = self.c, self.parte["base"]["P"], self.parte["base"]["G"]
        out = {}
        for l in LADOS:
            xz, yaw, alto, moviendo = self.pie(l, t)
            cab = float(v[l[0].lower() + "fp"][0])
            Y = giro((yaw, 0, 0))
            bola = np.array([xz[0], P[l + "Toes"][1] + alto, xz[1]]) + v[l[0].lower() + "fa"]
            tobillo = bola - Y @ (P[l + "Toes"] - P[l + "Foot"])
            Rp = eje(Y @ np.array([1.0, 0, 0]), cab)
            tobillo = bola + Rp @ (tobillo - bola)
            u = float(np.clip((alto + v[l[0].lower() + "fa"][1]) / .06, 0, 1))
            dedos = mat(slerp(quat(Y), quat(Rp @ Y), u)) @ G[l + "Toes"]
            out[l] = {"tobillo": tobillo, "G": Rp @ Y @ G[l + "Foot"], "dedos": dedos, "yaw": yaw,
                      "apoyado": not moviendo, "bola": bola}
        return out

    def torso_de(self, v, mira_rel):
        c = self.c
        pecho = v["hrot"][0] + v["spine"][0] + v["chest"][0]
        cabeza = (pecho + mira_rel, v["mira"][1], 0.0)
        root = v["root"]
        w = dict(root=np.array([root[0], root[2]]) / c.pierna, hips=v["hips"] / c.pierna, hrot=v["hrot"],
                 spine=v["spine"], chest=v["chest"], head=np.array(cabeza), hf=np.array([0.0]), kw=v["kw"], kl=v["kl"],
                 kr=v["kr"])
        loc, info = self.torso(self.parte, w)
        return loc, info, w

    def cuerpo_sin_brazos(self, canales, pies):
        """Torso, caída de cadera y piernas de todos los cuadros."""
        c, n = self.c, len(canales)
        miras = np.array([[np.clip(envuelto(v["mira"][0] - v["hrot"][0] - v["spine"][0] - v["chest"][0]), -68, 68)]
                          for v in canales])
        miras = suavizar(miras, 2.0)[:, 0]
        previos, baja = [self.torso_de(v, miras[t]) for t, v in enumerate(canales)], np.zeros(n)
        acerca = np.array([self.acercar(loc, pies[t]) for t, (loc, _, _) in enumerate(previos)])
        suavizado = suavizar(acerca, 1.5)
        acerca = np.where(np.abs(suavizado) > np.abs(acerca), suavizado, acerca)
        for t, (loc, info, w) in enumerate(previos):
            c.poner_pos(loc, "Hips", c.pos(loc, "Hips") + acerca[t])
            baja[t] = self.caida_cadera(loc, pies[t])
        ancho = np.array([baja[max(0, i - 3):i + 4].max() for i in range(n)])
        nucleo = np.array([1, 3, 4, 3, 1]) / 12
        suave = np.maximum(np.convolve(np.pad(ancho, 2, mode="edge"), nucleo, "valid"), baja)
        suave[0], suave[-1] = baja[0], baja[-1]
        locs, torsos = [], []
        for t, (loc, info, w) in enumerate(previos):
            c.poner_pos(loc, "Hips", c.pos(loc, "Hips") - [0, suave[t], 0])
            self.piernas(self.parte, w, loc, info, pies[t])
            F = rumbo(info["Qc"])
            torso = HB.Torso(c, loc, F)
            torso.O = info["hombros"] + acerca[t] - [0, suave[t], 0]
            torso.Qc = info["Qc"]
            torso.root = canales[t]["root"]
            locs.append(loc)
            torsos.append(torso)
        return locs, torsos

    def acercar(self, loc, pies):
        """Cuánto mover la cadera en horizontal para que las dos piernas lleguen a su pie."""
        c, d = self.c, np.zeros(3)
        for _ in range(6):
            for l in LADOS:
                a, b = c.largo[l + "pierna"]
                r = c.pos(loc, l + "UpperLeg") + d - pies[l]["tobillo"]
                h = float(np.hypot(r[0], r[2]))
                if h > (a + b) * .8:
                    d[[0, 2]] -= r[[0, 2]] / h * (h - (a + b) * .8)
        return d

    def arma_en(self, v, t):
        if self.mundo:
            return (t.root + v["gl"], v["d"], v["e"], float(v["s"][0]))
        F = t.F
        return (t.O + F @ v["gl"], F @ v["d"], F @ v["e"], float(v["s"][0]))

    def tope(self, t):
        m = self.f.get("marks") or {}
        if "release" in m and "recover" in m and m["release"] <= t <= m["recover"]:
            return 16
        return 55

    def resolver(self, torsos, armas, inicial, final):
        """Las variables de los brazos de todos los cuadros: en orden, suavizadas y ancladas en las puntas."""
        br, n = self.br, len(torsos)
        x = np.zeros((n, 10))
        x[0] = inicial
        for t in range(1, n):
            x[t] = br.buscar(torsos[t], armas[t], x[t - 1], x[t - 1], self.tope(t), 1)[0]
        y = suavizar(x, 1.8)
        for t in range(n):
            a = 1 - CURVAS["io"](min(1.0, t / 7))
            y[t] = y[t] + (inicial - y[t]) * a
            if final is not None:
                b = CURVAS["io"](float(np.clip((t - (n - 1 - 16)) / 16, 0, 1)))
                y[t] = y[t] + (final - y[t]) * b
        return y

    def vestir(self, locs, torsos, armas, xs):
        c, br, datos = self.c, self.br, []
        for loc, torso, arma, x in zip(locs, torsos, armas, xs):
            _, d = br.nota(torso, arma, x, None, 45, detalle=True)
            for l in LADOS:
                m = d["manos"][l]
                self.brazo_ik(loc, l, m["muneca"], m["H"], m["polo"], torso.Qc, poner=True)
                for nombre, i in c.n.items():
                    if nombre.startswith(l) and nombre.endswith(("Proximal", "Intermediate", "Distal", "Metacarpal")):
                        loc[1][i] = c.guardia[1][i]
            c.aplicar_ayudas(loc)
            datos.append(d)
        return datos

    def cuadros(self, x_final=None):
        canales = [self.canales(t) for t in range(self.T + 1)]
        pies = [self.pies(v, t) for t, v in enumerate(canales)]
        locs, torsos = self.cuerpo_sin_brazos(canales, pies)
        armas = [self.arma_en(v, torsos[t]) for t, v in enumerate(canales)]
        if self.inicio:
            x0 = self.inicio["x"]
        elif x_final is not None:
            x0 = x_final
        else:
            x0 = self.br.de_cero(torsos[0], armas[0])
        xs = self.resolver(torsos, armas, x0, x_final)
        datos = self.vestir(locs, torsos, armas, xs)
        self.hechos = dict(canales=canales, pies=pies, armas=armas, x=xs, torsos=torsos, datos=datos, locs=locs)
        return locs

    def estado(self, t):
        """La pose en el cuadro `t`, relativa a su `root`: con ella arranca el golpe que sigue."""
        h = self.hechos
        v, d = h["canales"][t], h["datos"][t]
        root = v["root"].copy()
        canales = {n: np.array(v[n], float).copy() for n in ESCALARES if n in v}
        canales["root"] = np.zeros(3)
        canales["s"] = np.array([d["s"]])
        gl = d["gl"] - root
        dd, e = d["W"][:, 2], d["W"][:, 1]
        if not self.mundo:
            F, O = h["torsos"][t].F, h["torsos"][t].O - root
            canales["gl"], canales["d"], canales["e"] = F.T @ (gl - O), F.T @ dd, F.T @ e
        else:
            canales["gl"], canales["d"], canales["e"] = gl, dd, e
        mundo = dict(gl=gl, d=dd, e=e, O=h["torsos"][t].O - root, F=h["torsos"][t].F)
        x = np.zeros(10)
        x[1:4] = h["x"][t][1:4]
        pies = {}
        for l in LADOS:
            xz, yaw, _, _ = self.pie(l, t)
            pies[l] = (float(xz[0] - root[0]), float(xz[1] - root[2]), yaw)
        return dict(canales=canales, x=x, pies=pies, mundo=mundo, de_mundo=self.mundo)

    def apoyos(self):
        """Tramos [desde, hasta] en segundos en que cada pie está apoyado."""
        if self.f.get("aire"):
            return {"foot-l": [], "foot-r": []}
        out = {}
        for l, nombre in (("Left", "foot-l"), ("Right", "foot-r")):
            tramos, desde = [], None
            for t in range(self.T + 1):
                quieto = not self.pie(l, t)[3]
                if quieto and desde is None:
                    desde = t
                if not quieto and desde is not None:
                    tramos.append([round(desde / 60, 4), round((t - 1) / 60, 4)])
                    desde = None
            if desde is not None:
                tramos.append([round(desde / 60, 4), round(self.T / 60, 4)])
            out[nombre] = tramos
        return out


class Espera:
    """La carga sostenida: la pose del cuadro `en` del golpe, respirando y temblando apenas."""

    def __init__(self, fuente, en, dur=80, temblor=1.0):
        self.a, self.en, self.T, self.temblor = fuente, en, dur, temblor
        self.f = dict(fuente.f, marks=None)

    def cuadros(self, x_final=None):
        a = self.a
        h = a.hechos
        canales, armas = [], []
        for t in range(self.T + 1):
            v = {n: np.array(x, float).copy() for n, x in h["canales"][self.en].items()}
            u = 2 * np.pi * t / self.T
            aire = .5 - .5 * np.cos(u)
            v["chest"] = v["chest"] + np.array([.5 * np.sin(9 * u), -2.0 * aire, .4 * np.sin(7 * u)]) * [self.temblor, 1, self.temblor]
            v["hips"] = v["hips"] + np.array([.004 * np.sin(u), -.012 * aire, 0])
            canales.append(v)
        pies = [h["pies"][self.en]] * (self.T + 1)
        locs, torsos = a.cuerpo_sin_brazos(canales, pies)
        base = a.arma_en(h["canales"][self.en], h["torsos"][self.en])
        for t in range(self.T + 1):
            u = 2 * np.pi * t / self.T
            aire = .5 - .5 * np.cos(u)
            temblor = np.array([.004 * np.sin(11 * u), .012 * aire + .004 * np.sin(13 * u), 0]) * self.temblor
            armas.append((base[0] + temblor, base[1], base[2], base[3]))
        xs = [h["x"][self.en]] * (self.T + 1)
        datos = a.vestir(locs, torsos, armas, xs)
        self.hechos = dict(canales=canales, pies=pies, armas=armas, x=xs, torsos=torsos, datos=datos, locs=locs)
        return locs

    def apoyos(self):
        return {n: [[0.0, round(self.T / 60, 4)]] for n in ("foot-l", "foot-r")}
