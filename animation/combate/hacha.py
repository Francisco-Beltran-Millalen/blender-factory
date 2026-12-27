"""El hacha a dos manos: medidas, cómo se agarra y dónde queda respecto de la mano derecha.

Ejes de la malla: +Y por el mango hacia la cabeza, +Z hacia el filo, X de plano. Origen en el agarre derecho.
"""
import numpy as np

from medir2 import arma_de, orto
from motor import eje

SEPARACION = .24
CULATA, PUNTA = -.32, .93
CABEZA = .74
FILO = (.54, .96, .27)
MUNECA_GIRO = 75.0
MEDIO = SEPARACION / 2


def armar(c):
    """Cambia el arma del cuerpo: manos más separadas y la silueta del hacha para medir contra el suelo."""
    for lado, z in (("Right", MEDIO), ("Left", -MEDIO)):
        base = c.muneca[lado].copy()
        base[2] = z
        c.muneca[lado] = base
    Z = eje((0, 0, 1), MUNECA_GIRO)
    c.muneca["Right"] = Z @ c.muneca["Right"]
    c.mano_rel["Right"] = Z @ c.mano_rel["Right"]
    puntos = [(0, 0, CULATA), (0, 0, PUNTA), (0, -.14, CABEZA), (0, FILO[2], FILO[0]), (0, FILO[2], FILO[1]), (0, FILO[2] + .01, CABEZA)]
    c.espada_local = np.array([(x, y, z + MEDIO) for x, y, z in puntos], float)


def medidas():
    """Las mismas distancias, pero desde el medio de las manos (el marco del animador)."""
    return dict(largo=(CULATA + MEDIO, PUNTA + MEDIO), cabeza=CABEZA + MEDIO,
                filo=(FILO[0] + MEDIO, FILO[1] + MEDIO, FILO[2]))


def mundo(c, P, G):
    g, Rs = arma_de(c, P, G)
    plano, filo, largo = Rs.T
    return g + largo * MEDIO, np.column_stack([-plano, largo, filo])


def en_la_mano(c, P, G):
    """Transformación de la malla en el espacio del hueso RightHand: (origen, base por columnas, escala del hueso)."""
    r = c.n["RightHand"]
    origen, base = mundo(c, P, G)
    escala = np.linalg.norm(G[r], axis=0)
    H = orto(G[r])
    return H.T @ (origen - P[r]), H.T @ base, escala
