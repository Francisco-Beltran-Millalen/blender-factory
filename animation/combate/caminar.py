"""Camina un golpe: toma tronco y brazos de un clip fuente y rehace raíz, cadera, piernas y pies.

Distancias en metros del bárbaro (se escalan por el largo de pierna); ejes (izquierda, arriba, adelante); ángulos en
grados. Un pie es (x, z, guiñada) de su punta respecto de la guardia: apoyado, esa punta no se mueve del mundo.
"""
import numpy as np

from libre import curva
from motor import LADOS, SIGNO, dos_huesos, eje, entre, giro, marco, mat, norm, quat, slerp

PIERNA_REF = .808
TALON_DESPEGA, TALON_ATERRIZA, RODAR = 30.0, -14.0, 3


def suave(u):
    u = float(np.clip(u, 0, 1))
    return u * u * (3 - 2 * u)


def mezcla(a, b, u):
    return mat(slerp(quat(a), quat(b), u))


def orto(M):
    u, _, vt = np.linalg.svd(M)
    return u @ vt


def paso(lado, t0, t1, x, z, guinada=0.0, alto=.09, arco=0.0):
    return dict(tipo="paso", lado=lado, t0=t0, t1=t1, x=x, z=z, guinada=guinada, alto=alto, arco=arco)


def pivote(lado, t0, t1, guinada, talon=18.0):
    return dict(tipo="pivote", lado=lado, t0=t0, t1=t1, guinada=guinada, talon=talon)


class Caminante:
    def __init__(self, cuerpo):
        c = self.c = cuerpo
        self.s = c.pierna / PIERNA_REF
        espina = c.n["Spine"]
        self.tronco = []
        for i in c.piel:
            k = i
            while k is not None and k != espina:
                k = c.padre.get(k)
            if k == espina:
                self.tronco.append(i)
        self.cadera0 = c.pos(c.guardia, "Hips") - c.pos(c.guardia, "Root")
        self.raiz0 = c.pos(c.guardia, "Root")
        self.agarre0 = self.agarre(c.guardia)
        r, i = c.n["RightHand"], c.n["LeftHand"]
        Rs = orto(c.Gg[r]) @ c.mano_rel["Right"].T
        origen = c.Pg[r] - Rs @ c.muneca["Right"]
        eje_z = c.muneca["Left"][2]
        self.puno = orto(c.Gg[i]).T @ (origen + Rs[:, 2] * eje_z - c.Pg[i])
        self.puno_z = eje_z
        self.caidas = {}

    def inicio(self):
        loc = tuple(x.copy() for x in self.c.guardia)
        return dict(loc=loc, pies={l: (0.0, 0.0, 0.0, 0.0) for l in LADOS})

    def agarre(self, loc):
        """Mano izquierda vista desde la derecha: (posición, giro)."""
        c = self.c
        pr, Gr = c.global_de(loc, c.n["RightHand"])
        pl, Gl = c.global_de(loc, c.n["LeftHand"])
        Gr = orto(Gr)
        return Gr.T @ (pl - pr), Gr.T @ orto(Gl)

    def pie(self, ficha, inicial, lado, t):
        x, z, g, talon0 = inicial
        y, p, aire = 0.0, 0.0, False
        antes = max(0.0, talon0 * (1 - t / 8))
        for e in sorted((e for e in ficha["pasos"] if e["lado"] == lado), key=lambda e: e["t0"]):
            t0, t1 = e["t0"], e["t1"]
            if e["tipo"] == "pivote":
                if t <= t0:
                    break
                u = min(1.0, (t - t0) / (t1 - t0))
                g = g + (e["guinada"] - g) * suave(u)
                p = max(p, e["talon"] * np.sin(np.pi * u))
                continue
            if t <= t0 - 6:
                break
            if t <= t0:
                p = max(p, TALON_DESPEGA * suave((t - t0 + 6) / 6))
                break
            if t < t1:
                u = (t - t0) / (t1 - t0)
                k = suave(u) * .75 + u * .25
                x, z, g = x + (e["x"] - x) * k, z + (e["z"] - z) * k, g + (e["guinada"] - g) * suave(u)
                x += e["arco"] * np.sin(np.pi * u)
                y = e["alto"] * np.sin(np.pi * u) ** .9
                p = float(np.interp(u, [0, .45, .85, 1], [TALON_DESPEGA, 4, TALON_ATERRIZA, TALON_ATERRIZA]))
                aire = True
                break
            x, z, g = e["x"], e["z"], e["guinada"]
            if t < t1 + RODAR:
                p = TALON_ATERRIZA * (1 - (t - t1) / RODAR)
                break
        if not aire and p >= 0:
            extra = ficha.get("talon", {}).get(lado)
            if extra:
                p = max(p, float(curva([(a, np.array([b]), None) for a, b in extra], t, "pchip")[0]))
            p = max(p, antes)
        return dict(x=x, z=z, y=y, guinada=g, p=p, aire=aire)

    def tobillo(self, est, lado):
        c, s = self.c, self.s
        i, d = c.n[lado + "Foot"], c.n[lado + "Toes"]
        Y = giro((est["guinada"], 0, 0))
        bola = c.Pg[d] + np.array([est["x"], est["y"] + .0006 * max(est["p"], 0), est["z"]]) * s
        tobillo = bola + Y @ (c.Pg[i] - c.Pg[d])
        Rp = eje(Y @ np.array([1.0, 0, 0]), est["p"])
        if est["p"] >= 0:
            centro = bola
        else:
            centro = np.array([tobillo[0], est["y"] * s, tobillo[2]]) - Y @ np.array([0, 0, .045 * s])
        tobillo = centro + Rp @ (tobillo - centro)
        arriba = 1.0 if est["aire"] or est["p"] < 0 else float(np.clip(est["y"] / .05, 0, 1))
        return tobillo, Rp @ Y @ orto(c.Gg[i]), mezcla(Y, Rp @ Y, arriba) @ orto(c.Gg[d])

    def brazo_izquierdo(self, loc, rel):
        """Dos huesos desde el hombro que ya tiene, para que la izquierda quede en el agarre."""
        c = self.c
        pr, Gr = c.global_de(loc, c.n["RightHand"])
        Gr = orto(Gr)
        meta, H = pr + Gr @ rel[0], Gr @ rel[1]
        S, E, W = (c.pos(loc, "Left" + k) for k in ("UpperArm", "LowerArm", "Hand"))
        a, b = c.largo["Leftbrazo"]
        u = norm(W - S)
        codo, mano = dos_huesos(S, meta, a, b, (E - S) - ((E - S) @ u) * u)
        G1, G2 = c.rot(loc, "LeftUpperArm"), c.rot(loc, "LeftLowerArm")
        R1 = entre(E - S, codo - S)
        R2 = entre(R1 @ (W - E), mano - codo)
        c.poner_rot(loc, "LeftUpperArm", R1 @ G1)
        c.poner_rot(loc, "LeftLowerArm", R2 @ R1 @ G2)
        c.poner_rot(loc, "LeftHand", H)

    def tronco_en(self, ficha, origen, fuente, t, extra):
        c = self.c
        cv = lambda canal: curva([(a, np.array(b, float), None) for a, b in ficha.get(canal, [(0, (0, 0, 0))])], t, "pchip")
        mapa = ficha["mapa"]
        f = float(curva([(a, np.array([b], float), None) for a, b in mapa], t, "pchip")[0])
        src = fuente(f)
        w_in = suave(t / ficha.get("entra", 8))
        s0, s1 = ficha["sale"]
        w_out = suave((t - s0) / (s1 - s0))
        orig, g = origen["loc"], c.guardia
        loc = tuple(x.copy() for x in g)
        for i in self.tronco:
            for k in (0, 2):
                loc[k][i] = (orig[k][i] * (1 - w_in) + src[k][i] * w_in) * (1 - w_out) + g[k][i] * w_out
            loc[1][i] = mezcla(mezcla(orig[1][i], src[1][i], w_in), g[1][i], w_out)
        raiz = np.array([0, 0, float(cv("raiz")[2])]) * self.s
        c.poner_pos(loc, "Root", self.raiz0 + raiz)
        R = mezcla(mezcla(c.rot(orig, "Hips"), c.rot(src, "Hips"), w_in), c.rot(g, "Hips"), w_out)
        c.poner_rot(loc, "Hips", giro(cv("hrot") + extra.get("hrot", 0)) @ R)
        meta = self.cadera0 + (cv("cadera") + extra.get("cadera", 0)) * self.s
        de_antes = c.pos(orig, "Hips") - c.pos(orig, "Root")
        c.poner_pos(loc, "Hips", self.raiz0 + raiz + de_antes * (1 - w_in) + meta * w_in)
        c.poner_rot(loc, "Spine", giro(cv("espina") + extra.get("espina", 0)) @ c.rot(loc, "Spine"))
        rel_o, rel_s = self.agarre(orig), self.agarre(src)
        p = (rel_o[0] * (1 - w_in) + rel_s[0] * w_in) * (1 - w_out) + self.agarre0[0] * w_out
        H = mezcla(mezcla(rel_o[1], rel_s[1], w_in), self.agarre0[1], w_out)
        self.brazo_izquierdo(loc, (p, H))
        return loc

    def caida(self, loc, pies):
        c, d = self.c, 0.0
        for l in LADOS:
            a, b = c.largo[l + "pierna"]
            L = (a + b) * .99
            r = c.pos(loc, l + "UpperLeg") - pies[l][0]
            if np.linalg.norm(r) > L:
                h = np.hypot(r[0], r[2])
                d = max(d, r[1] - np.sqrt(max(L * L - h * h, (.5 * L) ** 2)))
        return d

    def piernas(self, loc, pies, estados):
        c = self.c
        fw = c.rot(loc, "Hips") @ orto(c.Gg[c.n["Hips"]]).T @ np.array([0, 0, 1.0])
        cadera = np.degrees(np.arctan2(fw[0], fw[2]))
        for l in LADOS:
            a, b = c.largo[l + "pierna"]
            H = c.pos(loc, l + "UpperLeg")
            Hb, Kb, Ab = (c.Pg[c.n[l + k]] for k in ("UpperLeg", "LowerLeg", "Foot"))
            tobillo, Gp, Gd = pies[l]
            dif = (cadera - estados[l]["guinada"] + 180) % 360 - 180
            medio = estados[l]["guinada"] + dif * .4
            polo = giro((medio, 0, 0)) @ norm(np.array([.14 * SIGNO[l], 0, 1.0]))
            rodilla, tob = dos_huesos(H, tobillo, a, b, polo)

            def guia(H_, K_, A_):
                u = norm(A_ - H_)
                q = (K_ - H_) - ((K_ - H_) @ u) * u
                return norm(np.cross(q, u))

            u = norm(Ab - Hb)
            fuera = (Kb - Hb) - ((Kb - Hb) @ u) * u
            recta = float(np.clip(1 - np.linalg.norm(fuera) / .015, 0, 1))
            ref = Hb + (Kb - Hb) + np.array([0, 0, .03 * recta])
            ng, n = guia(Hb, ref, Ab), guia(H, rodilla, tob)
            for hueso, nuevo, viejo in (("UpperLeg", rodilla - H, Kb - Hb), ("LowerLeg", tob - rodilla, Ab - Kb)):
                c.poner_rot(loc, l + hueso, marco(nuevo, n) @ marco(viejo, ng).T @ orto(c.Gg[c.n[l + hueso]]))
            c.poner_rot(loc, l + "Foot", Gp)
            c.poner_rot(loc, l + "Toes", Gd)

    def clip(self, ficha, origen, fuente):
        c, T = self.c, ficha["dur"]
        previos = []
        for t in range(T + 1):
            loc = self.tronco_en(ficha, origen, fuente, t, {})
            estados = {l: self.pie(ficha, origen["pies"][l], l, t) for l in LADOS}
            pies = {l: self.tobillo(estados[l], l) for l in LADOS}
            previos.append((loc, pies, estados, self.caida(loc, pies)))
        baja = np.array([p[3] for p in previos])
        ancho = np.array([baja[max(0, i - 4):i + 5].max() for i in range(len(baja))])
        nucleo = np.array([1, 2, 3, 4, 3, 2, 1]) / 16
        liso = np.maximum(np.convolve(np.pad(ancho, 3, mode="edge"), nucleo, "valid"), baja)
        liso[0], liso[-1] = baja[0], baja[-1]
        cuadros, estados_t = [], []
        for t, (loc, pies, estados, _) in enumerate(previos):
            c.poner_pos(loc, "Hips", c.pos(loc, "Hips") - [0, liso[t], 0])
            self.piernas(loc, pies, estados)
            c.aplicar_ayudas(loc)
            cuadros.append(loc)
            estados_t.append(estados)
        self.caidas[ficha["fuente"], ficha["dur"]] = liso
        return cuadros, estados_t

    def sostener(self, ficha, origen, fuente, cuadros, estados, largo=80):
        """Espera cargada: la pose del último cuadro del `windup` respirando, con los pies quietos."""
        c, at = self.c, ficha["marks"]["release"]
        liso = self.caidas[ficha["fuente"], ficha["dur"]]
        base_estados = estados[at]
        out = []
        for k in range(largo + 1):
            u = 2 * np.pi * k / largo
            aire = .5 - .5 * np.cos(u)
            extra = dict(cadera=np.array([.004 * np.sin(u), -.012 * aire, 0]),
                         espina=np.array([.7 * np.sin(7 * u), -1.6 * aire, .4 * np.sin(5 * u)]))
            loc = self.tronco_en(ficha, origen, fuente, at, extra)
            c.poner_pos(loc, "Hips", c.pos(loc, "Hips") - [0, liso[at], 0])
            pies = {l: self.tobillo(base_estados[l], l) for l in LADOS}
            self.piernas(loc, pies, base_estados)
            c.aplicar_ayudas(loc)
            out.append(loc)
        return out, [base_estados] * (largo + 1)

    def final(self, ficha, cuadros, estados):
        """Pose y pies del fin del `release`, con la raíz devuelta al origen: de ahí arranca el golpe siguiente."""
        t = ficha["marks"]["recover"]
        loc = tuple(x.copy() for x in cuadros[t])
        dz = (self.c.pos(loc, "Root") - self.raiz0)[2] / self.s
        self.c.poner_pos(loc, "Root", self.raiz0)
        pies = {l: (e["x"], e["z"] - dz, e["guinada"], e["p"]) for l, e in estados[t].items()}
        return dict(loc=loc, pies=pies)
