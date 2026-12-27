"""Los dos brazos sobre el mango: cuadro a cuadro elige hacia dónde sacar los codos, cuánto rodar el arma, cómo gira
la mano derecha y, si hace falta, corre un poco el arma, para que las muñecas queden rectas y nada atraviese el cuerpo.

Variables: [rodar, codo izq, codo der, vuelta der, dx, dy, dz (cm), ladeo a, ladeo b, resbalón (cm)].
"""
import numpy as np

from motor import LADOS, angulo, dos_huesos, eje, entre, marco, mat, norm, quat, slerp

CERO = np.zeros(10)
PASOS = np.array([12, 24, 24, 24, 4, 4, 4, 8, 8, 5.0])
TOPE_BAJO = np.array([-90, -105, -105, -150, -16, -16, -16, -28, -28, -10.0])
TOPE_ALTO = np.array([90, 105, 105, 150, 16, 16, 16, 28, 28, 14.0])
BLANDO = np.array([45, 90, 90, 120, 6, 6, 6, 12, 12, 8.0])
SIGUE = np.array([14, 18, 18, 22, 3, 3, 3, 6, 6, 4.0])
CODOS = {"Left": np.array([.75, -.65, -.1]), "Right": np.array([-.75, -.65, -.1])}


def segmento(p, a, b):
    ab = b - a
    u = np.clip((p - a) @ ab / (ab @ ab), 0, 1)
    return float(np.linalg.norm(p - a - ab * u))


class Torso:
    """Lo que no cambia mientras se prueban brazos: hombros, tronco, cabeza y piernas de un cuadro."""

    def __init__(self, c, loc, F):
        self.c, self.F = c, F
        pos = lambda n: c.pos(loc, n)
        self.pecho = c.rot(loc, "Chest")
        self.hombro = {}
        for l in LADOS:
            clav = c.n[l + "Shoulder"]
            dg = c.Gg[c.n["Chest"]].T @ (c.Pg[c.n[l + "Hand"]] - c.Pg[clav])
            self.hombro[l] = (pos(l + "Shoulder"), dg, loc[0][c.n[l + "UpperArm"]])
        cadera, cuello, cabeza = pos("Hips"), pos("Neck"), pos("Head")
        sube = self.pecho @ c.Gg[c.n["Chest"]].T @ np.array([0, 1.0, 0])
        self.capsulas = [(cadera + (cuello - cadera) * .05, cuello - (cuello - cadera) * .12, .135),
                         (cabeza + sube * .06, cabeza + sube * .13, .105)]
        for l in LADOS:
            self.capsulas.append((pos(l + "UpperLeg"), pos(l + "LowerLeg"), .075))
            self.capsulas.append((pos(l + "LowerLeg"), pos(l + "Foot"), .06))

    def desde(self, lado, muneca):
        """El hombro con la parte de clavícula que le pone `Animador.brazo_ik`."""
        c = self.c
        P, dg, T = self.hombro[lado]
        R = entre(dg, self.pecho.T @ (muneca - P))
        parcial = mat(slerp(np.array([0, 0, 0, 1.0]), quat(R), min(.28, np.radians(22) / max(angulo(np.eye(3), R), 1e-3))))
        return P + self.pecho @ parcial @ c.Gg[c.n["Chest"]].T @ c.Gg[c.n[lado + "Shoulder"]] @ T

    def largo(self, lado):
        a, b = self.c.largo[lado + "brazo"]
        return (a + b) * .50, (a + b) * .975


class Brazos:
    def __init__(self, c, agarre):
        self.c, self.a = c, agarre
        self.guia = {}
        for l in LADOS:
            S, E, W = (c.Pg[c.n[l + k]] for k in ("UpperArm", "LowerArm", "Hand"))
            u = norm(W - S)
            ng = norm(np.cross((E - S) - ((E - S) @ u) * u, u))
            self.guia[l] = marco(W - E, ng).T @ c.Gg[c.n[l + "Hand"]]

    def arma(self, t, arma, x):
        gl, d, e, s = arma
        W = self.a.marco(d, e)
        W = W @ eje((0, 0, 1), x[0]) @ eje((0, 1, 0), x[7]) @ eje((1, 0, 0), x[8])
        gl = gl + t.F @ (x[4:7] / 100)
        s = float(np.clip(s + x[9] / 100, .1, .56))
        manos = self.a.manos(gl, W, s, x[3])
        for _ in range(40):
            empuje = []
            for l in LADOS:
                r = manos[l][0] - t.desde(l, manos[l][0])
                d_ = np.linalg.norm(r)
                lim = np.clip(d_, *t.largo(l))
                if abs(d_ - lim) > 2e-4:
                    empuje.append(r / d_ * (lim - d_))
            if not empuje:
                break
            corre = sum(empuje) / len(empuje)
            gl = gl + corre
            manos = {l: (m + corre, H) for l, (m, H) in manos.items()}
        return gl, W, s, manos

    def polo(self, t, lado, muneca, S, giro_):
        u = norm(muneca - S)
        base = t.F @ CODOS[lado]
        base = base - (base @ u) * u
        return eje(u, giro_) @ norm(base)

    def muneca(self, lado, S, muneca, H, polo):
        """(doblez, torsión respecto de la guardia, codo)."""
        codo, mano = dos_huesos(S, muneca, *self.c.largo[lado + "brazo"], polo)
        u = norm(mano - S)
        p = (codo - S) - ((codo - S) @ u) * u
        d = norm(mano - codo)
        H0 = marco(mano - codo, norm(np.cross(p, u))) @ self.guia[lado]
        q = quat(H @ H0.T)
        if q[3] < 0:
            q = -q
        torsion = np.degrees(2 * np.arctan2(q[:3] @ d, q[3]))
        doblez = np.degrees(np.arccos(np.clip(d @ H @ self.a.eje_mano[lado], -1, 1)))
        return doblez, torsion, codo

    def nota(self, t, arma, x, antes, tope_rodar, detalle=False):
        gl, W, s, manos = self.arma(t, arma, x)
        total = float(np.sum((x / BLANDO)[[1, 2, 3, 4, 5, 6, 7, 8, 9]] ** 2)) + (x[0] / tope_rodar) ** 2
        if antes is not None:
            total += float(np.sum(((x - antes) / SIGUE) ** 2))
        datos = {}
        for k, l in enumerate(LADOS):
            muneca, H = manos[l]
            S = t.desde(l, muneca)
            polo = self.polo(t, l, muneca, S, x[1 + k])
            doblez, torsion, codo = self.muneca(l, S, muneca, H, polo)
            total += (max(0, doblez - 42) / 9) ** 2 + (doblez / 60) ** 2 + (max(0, abs(torsion) - 80) / 18) ** 2
            total += (torsion / 100) ** 2
            total += (max(0, .175 - segmento(codo, *t.capsulas[0][:2])) / .03) ** 2
            for u in (.0, .35, .7):
                p = muneca + (codo - muneca) * u
                for a, b, r in t.capsulas[:2]:
                    total += (max(0, r - segmento(p, a, b)) / .04) ** 2
            datos[l] = dict(muneca=muneca, H=H, polo=polo, doblez=doblez, torsion=torsion)
        d = W[:, 2]
        puntos = gl + np.outer(PUNTOS, d)
        puntos[-2:] += np.outer((-.15, .24), W[:, 1])
        for a, b, r in t.capsulas:
            ab = b - a
            u = np.clip((puntos - a) @ ab / (ab @ ab), 0, 1)
            cerca = float(np.linalg.norm(puntos - a - np.outer(u, ab), axis=1).min())
            total += (max(0, r + .02 - cerca) / .03) ** 2
        if detalle:
            return total, dict(gl=gl, W=W, s=s, manos=datos)
        return total

    def buscar(self, t, arma, antes, inicio, tope_rodar, vueltas=2):
        x = np.clip(inicio.copy(), TOPE_BAJO, TOPE_ALTO)
        mejor = self.nota(t, arma, x, antes, tope_rodar)
        paso = PASOS.copy()
        for _ in range(vueltas):
            for k in range(len(x)):
                for signo in (1, -1):
                    otro = x.copy()
                    otro[k] = np.clip(otro[k] + signo * paso[k], TOPE_BAJO[k], TOPE_ALTO[k])
                    nota = self.nota(t, arma, otro, antes, tope_rodar)
                    if nota < mejor:
                        mejor, x = nota, otro
                        break
            paso = paso * .6
        return x, mejor

    def de_cero(self, t, arma, tope_rodar=45):
        """Sin cuadro anterior: prueba varios codos y vueltas antes de afinar."""
        inicios = []
        for codo_i in (-50, 0, 50):
            for codo_d in (-50, 0, 50):
                for vuelta in (-90, -30, 30, 90):
                    x = CERO.copy()
                    x[1:4] = codo_i, codo_d, vuelta
                    inicios.append((self.nota(t, arma, x, None, tope_rodar), len(inicios), x))
        mejores = [self.buscar(t, arma, None, x, tope_rodar, 4) for _, _, x in sorted(inicios)[:4]]
        return min(mejores, key=lambda m: m[1])[0]

    def poner(self, loc, datos, Qc):
        for l in LADOS:
            m = datos["manos"][l]
            self.c_animador.brazo_ik(loc, l, m["muneca"], m["H"], m["polo"], Qc, poner=True)


PUNTOS = np.array([-.08, .12, .36, .6, .84, 1.05, 1.0, 1.0])
