"""Animador con una pista por canal, para escalonar cadera, pecho, brazos y arma cuadro a cuadro.

Una clave es `K(cuadro, canal=valor, ...)`: sólo fija los canales que nombra. `guard=True` fija todos en la guardia.
`sword` = (empuñadura respecto del medio de los hombros, dirección del arma, hacia dónde mira el filo), en largos de
brazo y en los ejes del pecho proyectados al suelo («rumbo»): el giro del pecho arrastra el arma, su inclinación no.
"""
import numpy as np

import relaja
from animar import CODO_EXTRA, CURVAS, NEUTRO, Animador
from motor import LADOS, SIGNO, angulo, eje, giro, norm, quat, slerp, mat

CANALES = [n for n in NEUTRO if n not in ("sword", "el", "er")]


def K(f, c=None, **k):
    return dict(f=f, c=c, **k)


def rumbo(Q):
    d = Q @ np.array([0, 0, 1.0])
    return giro((np.degrees(np.arctan2(d[0], d[2])), 0, 0))


def tramo(xs, t):
    i = 0
    while i < len(xs) - 2 and t >= xs[i + 1]:
        i += 1
    return i


def curva(claves, t, tipo):
    """`claves` = [(cuadro, vector, curva)]. `tipo` pchip (sin pasarse) o catmull (arcos)."""
    xs = [k[0] for k in claves]
    if t <= xs[0]:
        return claves[0][1]
    if t >= xs[-1]:
        return claves[-1][1]
    i = tramo(xs, t)
    h = xs[i + 1] - xs[i]
    u = (t - xs[i]) / h
    a, b = claves[i][1], claves[i + 1][1]
    if claves[i + 1][2]:
        return a + (b - a) * CURVAS[claves[i + 1][2]](u)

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


class Libre(Animador):
    def __init__(self, cuerpo, ficha, fichas=None):
        self.c, self.f = cuerpo, ficha
        self.T = ficha["dur"]
        self.fuente = None
        if "hold_of" in ficha:
            self.fuente = Libre(cuerpo, fichas[ficha["hold_of"]])
            self.f = dict(self.fuente.f, dur=self.T, marks=None)
            self.partes = self.fuente.partes
            return
        self.guardia_ficha = ficha.get("guard", {})
        self.partes = [self.parte(p) for p in ficha["parts"]]
        for p, armas in zip(self.partes, relaja.guardado(self, self.resolver_armas, __file__)):
            p["armas"] = armas

    def resolver_armas(self):
        for p in self.partes:
            self.filos(p)
        return [p["armas"] for p in self.partes]

    def arma_guardia(self):
        g = self.guardia_ficha.get("sword")
        if g:
            return g, False
        c = self.c
        hombros = (c.Pg[c.n["LeftUpperArm"]] + c.Pg[c.n["RightUpperArm"]]) / 2
        return ((c.empunadura - hombros) / c.brazo, c.Rs[:, 2], c.Rs[:, 1]), True

    def neutro(self, nombre):
        return np.array(np.atleast_1d(self.guardia_ficha.get(nombre, NEUTRO[nombre])), float)

    def parte(self, p):
        pistas = {n: [] for n in CANALES}
        armas = []
        for k in p["keys"]:
            f, c = k["f"], k["c"]
            todo = k.get("guard", False)
            for n in CANALES:
                if n in k:
                    pistas[n].append((f, np.array(np.atleast_1d(k[n]), float), c))
                elif todo:
                    base = self.neutro(n)
                    if n == "root":
                        base = pistas[n][-1][1] if pistas[n] else base
                    pistas[n].append((f, base, c))
            fija = todo or k.get("fijo", False)
            if "dada" in k:
                armas.append(dict(k["dada"], f=f, c=c, fija=True, guardia=False, dada=True))
            elif "sword" in k:
                armas.append(dict(f=f, c=c, spec=k["sword"], exacta=False, fija=fija, guardia=False, codos=k.get("codos")))
            elif todo:
                spec, exacta = self.arma_guardia()
                armas.append(dict(f=f, c=c, spec=spec, exacta=exacta, fija=True, guardia=True))
        for n in CANALES:
            cuadros = [x[0] for x in pistas[n]]
            assert cuadros == sorted(set(cuadros)), (n, cuadros)
            if not pistas[n]:
                pistas[n] = [(p["keys"][0]["f"], self.neutro(n), None)]
        base = self.base(p.get("base", "guardia"))
        for nombre, i in self.c.n.items():
            if nombre.endswith(("Proximal", "Intermediate", "Distal", "Metacarpal")):
                base["loc"][1][i] = self.c.guardia[1][i]
        return dict(base=base, feet=p.get("feet", "steps"),
                    desde=p["keys"][0]["f"], hasta=p["keys"][-1]["f"], pistas=pistas, armas=armas)

    def canales(self, parte, t):
        return {n: curva(parte["pistas"][n], t, "pchip") for n in CANALES}

    def polo_guardia(self, lado):
        c = self.c
        s, e, w = (c.Pg[c.n[lado + k]] for k in ("UpperArm", "LowerArm", "Hand"))
        u = norm(w - s)
        return norm((e - s) - ((e - s) @ u) * u)

    def alcanzar(self, loc, g, W, fi):
        """Acerca la empuñadura hasta donde llegan las dos manos; si no hay sitio para ambas, reparte el error."""
        c = self.c
        muneca = {"Right": c.muneca["Right"], "Left": eje((0, 0, 1), fi) @ c.muneca["Left"]}
        hombro = {l: c.pos(loc, l + "UpperArm") for l in LADOS}
        limite = {}
        for l in LADOS:
            a, b = c.largo[l + "brazo"]
            en_guardia = c.dist(l + "UpperArm", l + "Hand")
            limite[l] = (min((a + b) * .36, en_guardia * .98), max((a + b) * .975, en_guardia * 1.01))
        for _ in range(60):
            empujes = []
            for l in LADOS:
                r = g + W @ muneca[l] - hombro[l]
                d = np.linalg.norm(r)
                lim = np.clip(d, *limite[l])
                if abs(d - lim) > 1e-4:
                    empujes.append(norm(r) * (lim - d))
            if not empujes:
                break
            g = g + sum(empujes) / len(empujes)
        return g

    def mejor_brazo(self, loc, info, lado, g, W, base, F, fis, antes=None):
        c = self.c
        S = c.pos(loc, lado + "UpperArm")
        mejor = None
        for fi in fis:
            Z = eje((0, 0, 1), fi)
            muneca, H = g + W @ Z @ c.muneca[lado], W @ Z @ c.mano_rel[lado]
            u = norm(muneca - S)
            for ang in (-50, -25, 0, 25, 50):
                polo = eje(u, ang) @ F @ base
                r = self.brazo_ik(loc, lado, muneca, H, polo, info["Qc"])
                nota = r["vaiven"] ** 2 + .25 * r["torsion"] ** 2 + .5 * np.radians(ang) ** 2 + .35 * np.radians(fi) ** 2
                if antes is not None:
                    nota += .7 * np.radians(fi - antes[1]) ** 2 + .5 * float(np.sum((F.T @ polo - antes[0]) ** 2))
                if mejor is None or nota < mejor[0]:
                    mejor = (nota, F.T @ polo, fi)
        return mejor

    def filos(self, parte):
        c = self.c
        previo, manos = None, None
        izq = (-80, -60, -40, -20, 0, 20, 40, 60, 80) if self.f.get("gira_izq") else (0,)
        for a in parte["armas"]:
            if a.get("dada"):
                previo, manos = np.column_stack([np.cross(a["e"], a["d"]), a["e"], a["d"]]), a
                continue
            p, d, e = (np.array(x, float) for x in a["spec"])
            d = norm(d)
            pista = norm(e - (e @ d) * d)
            v = self.canales(parte, a["f"])
            loc, info = self.torso(parte, v)
            F = rumbo(info["Qc"])
            ref = None if a["fija"] else previo
            bases = {}
            for l in LADOS:
                extra = 0 if a["guardia"] else 1
                bases[l] = norm(self.polo_guardia(l) + CODO_EXTRA * [SIGNO[l], 1, 1] * extra)
            if a["exacta"]:
                a["polo"], a["fi"] = bases, 0.0
                Rs = np.column_stack([np.cross(pista, d), pista, d])
            else:
                mejor = None
                for ang in range(-40, 41, 10) if not a["guardia"] else range(-90, 91, 10):
                    e2 = eje(d, ang) @ pista
                    Rs_ = np.column_stack([np.cross(e2, d), e2, d])
                    W = F @ Rs_
                    g = self.alcanzar(loc, info["hombros"] + F @ (p * c.brazo), W, 0)
                    der = self.mejor_brazo(loc, info, "Right", g, W, bases["Right"], F, (0,),
                                           manos and ref is not None and (manos["polo"]["Right"], 0) or None)
                    nota = der[0] + (.5 if a["guardia"] or not self.f.get("gira_izq") else 3.0) * np.radians(ang) ** 2
                    if ref is not None:
                        nota += .3 * angulo(ref, Rs_) ** 2
                    if mejor is None or nota < mejor[0]:
                        mejor = (nota, Rs_, g, der)
                _, Rs, g, der = mejor
                iz = self.mejor_brazo(loc, info, "Left", g, F @ Rs, bases["Left"], F, izq,
                                      None if ref is None or manos is None else (manos["polo"]["Left"], manos["fi"]))
                a["polo"], a["fi"] = {"Right": der[1], "Left": iz[1]}, float(iz[2])
                if a.get("codos"):
                    a["polo"] = {l: norm(np.array(x, float)) for l, x in zip(("Right", "Left"), a["codos"])}
            previo, manos = Rs, a
            a["p"], a["d"], a["e"] = p, Rs[:, 2].copy(), Rs[:, 1].copy()

    def estado(self, t):
        if self.fuente:
            parte, v, Rs = self.fuente.estado(self.f_at)
            v["_t"] = t
            self.onda(t, v)
            return parte, v, Rs
        parte = [p for p in self.partes if p["desde"] <= t][-1]
        v = self.canales(parte, t)
        armas = parte["armas"]
        v["sp"] = curva([(a["f"], a["p"], a["c"]) for a in armas], t, "pchip")
        d = norm(curva([(a["f"], a["d"], a["c"]) for a in armas], t, "catmull"))
        e = curva([(a["f"], a["e"], a["c"]) for a in armas], t, "catmull")
        e = norm(e - (e @ d) * d)
        Rs = np.column_stack([np.cross(e, d), e, d])
        for l, n in zip(LADOS, ("el", "er")):
            v[n] = norm(curva([(a["f"], a["polo"][l], a["c"]) for a in armas], t, "pchip"))
        v["_fi"] = float(curva([(a["f"], np.array([a["fi"]]), a["c"]) for a in armas], t, "pchip")[0])
        v["_t"] = t
        return parte, v, Rs

    @property
    def f_at(self):
        return self._at

    def onda(self, t, v):
        """Respiración y temblor de esfuerzo; vale cero en el primer y el último cuadro."""
        fuerza = self.temblor
        u = 2 * np.pi * t / self.T
        aire = .5 - .5 * np.cos(u)
        v["chest"] = v["chest"] + np.array([.5 * np.sin(9 * u), -2.2 * aire, .4 * np.sin(7 * u)]) * [fuerza, 1, fuerza]
        v["hips"] = v["hips"] + np.array([.004 * np.sin(u), -.012 * aire, 0])
        v["sp"] = v["sp"] + np.array([.006 * np.sin(11 * u), .02 * aire + .006 * np.sin(13 * u), 0]) * [fuerza, 1, fuerza]

    def cuadros(self):
        if self.fuente:
            if self.f.get("relaja"):
                self.fuente.cuadros()
            self.fuente._ancla = None
        elif self.f.get("relaja"):
            self.suave = relaja.guardado(self, self.buscar_ajustes)
        self._ancla = None
        return super().cuadros()

    def buscar_ajustes(self):
        self.crudo, self.suave, self._ancla = {}, None, None
        super().cuadros()
        return relaja.suavizar(self.crudo, self.T)

    def pie(self, parte, v, lado, t, raiz):
        if self.fuente:
            t = self._at
        giros = self.f.get("giros")
        if not giros or parte["feet"] != "steps":
            return super().pie(parte, v, lado, t, raiz)
        c, P, G = self.c, parte["base"]["P"], parte["base"]["G"]
        x0, z0, y0 = self.f["planta"][lado]
        centro = P["Hips"][[0, 2]] / c.pierna
        base = np.array([P[lado + "Foot"][0] / c.pierna + x0, 0, P[lado + "Foot"][2] / c.pierna + z0])
        psi, alto, moviendo = 0.0, 0.0, False
        for l, t0, t1, meta, sube in giros:
            if l != lado or t < t0:
                continue
            if t >= t1:
                psi = meta
                continue
            u = (t - t0) / (t1 - t0)
            psi = psi + (meta - psi) * CURVAS["io"](u)
            alto = sube * np.sin(np.pi * u) ** .8
            moviendo = True
        eje_ = np.array([centro[0], 0, centro[1]])
        sitio = eje_ + giro((psi, 0, 0)) @ (base - eje_)
        tobillo = np.array([sitio[0] * c.pierna, P[lado + "Foot"][1] + alto * c.pierna, sitio[2] * c.pierna])
        yaw = y0 + psi
        Y = giro((yaw, 0, 0))
        bola = tobillo + Y @ (P[lado + "Toes"] - P[lado + "Foot"])
        Rp = eje(Y @ np.array([1.0, 0, 0]), v[lado[0].lower() + "fp"][0])
        tobillo = bola + Rp @ (tobillo - bola)
        arriba = 0.0 if not moviendo else float(np.clip(alto / .08, 0, 1))
        Gd = mat(slerp(quat(Y), quat(Rp @ Y), arriba)) @ G[lado + "Toes"]
        return {"tobillo": tobillo, "G": Rp @ Y @ G[lado + "Foot"], "dedos": Gd, "yaw": yaw, "apoyado": not moviendo, "bola": bola}

    def brazos(self, parte, v, Rs, loc, info, O):
        c = self.c
        F = rumbo(info["Qc"])
        g = O + F @ (v["sp"] * c.brazo)
        W = F @ Rs
        ancla = self.f.get("ancla")
        if ancla:
            a, b, sale = ancla
            t = v["_t"]
            if t == a:
                self._ancla = (self.alcanzar(loc, g, W, v.get("_fi", 0.0)), W.copy())
            if a < t <= b + sale and self._ancla:
                w = 1.0 if t <= b else 1 - CURVAS["io"]((t - b) / sale)
                g = g + (self._ancla[0] - g) * w
                W = mat(slerp(quat(W), quat(self._ancla[1]), w))
        inicial = g
        fi = v.get("_fi", 0.0)
        g = self.alcanzar(loc, g, W, fi)
        v["_tira"] = float(np.linalg.norm(g - inicial))
        polos = {l: F @ v["el" if l == "Left" else "er"] for l in LADOS}
        if self.f.get("relaja"):
            t = v["_t"]
            if not self.fuente and self.suave is None:
                antes = self.crudo.get(t - 1, np.zeros(5))
                self.crudo[t] = relaja.buscar(self, loc, g, W, fi, polos, info["Qc"], antes)
            else:
                ajuste = self.fuente.suave[self._at] if self.fuente else self.suave[t]
                W, polos = relaja.aplicar(self, loc, g, W, fi, polos, ajuste)
        for l in LADOS:
            Z = eje((0, 0, 1), fi) if l == "Left" else np.eye(3)
            muneca, H = g + W @ Z @ c.muneca[l], W @ Z @ c.mano_rel[l]
            r = self.brazo_ik(loc, l, muneca, H, polos[l], info["Qc"], poner=True)
            v["_vaiven" + l] = r["vaiven"]
        return float(np.linalg.norm(g - inicial))


def sostener(cuerpo, ficha, fichas):
    a = Libre(cuerpo, ficha, fichas)
    a._at = ficha["at"]
    a.temblor = ficha.get("temblor", 1.0)
    return a


def crear(cuerpo, ficha, fichas):
    return sostener(cuerpo, ficha, fichas) if "hold_of" in ficha else Libre(cuerpo, ficha)
