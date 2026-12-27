"""Cómo se agarra el hacha: el puño cerrado se mide en la guardia de la espada y el mango pasa por su centro.

El hacha cuelga de LeftHand (fija junto al pomo); la derecha resbala por el mango. Marco del arma: columnas
[plano, filo, mango]; origen en el centro del puño izquierdo.
"""
import numpy as np

from motor import LADOS, eje, norm

EJE_PUNO = np.array([0.0, -0.107, 0.0])
CENTRO = {"Right": 0.059, "Left": -0.050}
VUELTA = 90.0
IZQ_EN_MALLA = -0.26
CULATA, PUNTA = -0.365, 0.97
CABEZA = 0.74
FILO = (0.50, 0.96, 0.26)
MARTILLO = -0.17


def orto(M):
    u, _, vt = np.linalg.svd(M)
    return u @ vt


class Agarre:
    def __init__(self, c, vuelta=VUELTA):
        P, G = c.fk(c.guardia)
        self.puno, self.mano, self.eje_mano = {}, {}, {}
        for l in LADOS:
            H = orto(G[c.n[l + "Hand"]])
            muneca = P[c.n[l + "Hand"]]
            centro = c.empunadura + c.Rs @ (EJE_PUNO + [0, 0, CENTRO[l]])
            self.puno[l] = H.T @ (centro - muneca)
            self.mano[l] = eje((0, 0, 1), vuelta) @ c.Rs.T @ H
            self.eje_mano[l] = norm(H.T @ (P[c.n[l + "MiddleProximal"]] - muneca))

    def marco(self, d, e):
        d = norm(d)
        e = norm(e - (e @ d) * d)
        return np.column_stack([np.cross(e, d), e, d])

    def manos(self, gl, W, s, vuelta_derecha):
        """{lado: (muñeca, rotación de la mano)} con el mango por el centro de los dos puños."""
        out = {}
        d = W[:, 2]
        for l, punto, giro_ in (("Left", gl, 0.0), ("Right", gl + d * s, vuelta_derecha)):
            H = eje(d, giro_) @ W @ self.mano[l]
            out[l] = (punto - H @ self.puno[l], H)
        return out


def malla(gl, W, p):
    """Punto de la malla del hacha (x plano, y mango, z filo) en el mundo."""
    return gl - W[:, 0] * p[0] + W[:, 2] * (p[1] - IZQ_EN_MALLA) + W[:, 1] * p[2]


def montaje(c, loc, gl, W):
    """Transformación de la malla respecto de LeftHand: (origen, base por columnas)."""
    i = c.n["LeftHand"]
    P, G = c.fk(loc)
    H = orto(G[i])
    base = np.column_stack([-W[:, 0], W[:, 2], W[:, 1]])
    return H.T @ (malla(gl, W, (0, 0, 0)) - P[i]), H.T @ base
