"""Pesado vertical de la espada con todo el cuerpo, y su espera cargada.

Orden del golpe: paso y cadera, pecho, brazos, hoja; cada uno 2 a 4 cuadros después del anterior.
"""
from libre import K
from motor import giro


def vertical(y, z):
    """Dirección en el plano de avance y su filo."""
    return (0, y, z), (0, z, -y)


def arma(pos, x, y, z, desvio=0):
    """`desvio` gira todo en planta (grados, + a la izquierda) para deshacer el giro del pecho."""
    R = giro((desvio, 0, 0))
    return (tuple(R @ pos), tuple(R @ (x, y, z)), tuple(R @ (0, z, -y)))


ALTO = arma((-.42, .42, .02), -.06, .25, -.97)
CARGADO = dict(hips=(-.11, -.1, -.1), hrot=(-32, -5, -3), spine=(-12, -5, -2), chest=(-18, -9, -2), head=(10, 6, 0),
               rfp=0, sword=ALTO)

PESADO = dict(libre=True, dur=96, marks=dict(windup=0, release=23, recover=36), parts=[dict(keys=[
    K(0, guard=True),
    K(3, hips=(-.02, -.05, 0), hrot=(-4, 2, 0)),
    K(5, sword=arma((-.2, -.56, .56), 0, .98, .2)),
    K(10, hips=(-.09, -.08, -.08), hrot=(-24, -2, -2)),
    K(12, spine=(-8, -2, -1), chest=(-12, -4, -1), sword=arma((-.42, -.1, .5), -.2, .97, -.12)),
    K(17, sword=arma((-.46, .3, .24), -.12, .72, -.68), head=(9, 4, 0)),
    K(17, hips=(-.11, -.1, -.1), hrot=(-32, -5, -3)),
    K(19, spine=(-12, -5, -2), chest=(-18, -9, -2)),
    K(23, **CARGADO),
    K(23, lfp=0),
    K(28, hips=(.02, -.13, .12), hrot=(8, 8, 3)),
    K(25, spine=(-12, -5, -2), chest=(-18, -9, -2), head=(10, 6, 0)),
    K(27, sword=arma((-.42, .46, .06), -.06, .42, -.9)),
    K(29, rfp=20),
    K(30, spine=(1, 9, 1), chest=(3, 11, 1), sword=arma((-.3, .46, .5), -.02, .99, -.05)),
    K(33, hips=(.04, -.25, .3), hrot=(10, 19, 3), sword=arma((-.14, .06, .92), 0, .55, .83, -14)),
    K(34, spine=(3, 21, 2), chest=(5, 25, 2), head=(-4, -14, 0)),
    K(36, sword=arma((-.08, -.42, .84), 0, -.34, .94, -20), rfp=30),
    K(40, hips=(.05, -.33, .38), hrot=(11, 25, 3), spine=(4, 24, 2), chest=(6, 30, 2), head=(-4, -24, 0),
      sword=arma((-.08, -.64, .72), 0, -.5, .87, -20)),
    K(44, sword=arma((-.08, -.62, .74), 0, -.48, .88, -20)),
    K(52, hips=(.04, -.3, .34), hrot=(8, 22, 2), spine=(3, 19, 1), chest=(4, 24, 1), head=(-4, -20, 0),
      sword=arma((-.09, -.66, .68), 0, -.45, .89, -16), rfp=22),
    K(66, hips=(.02, -.18, .2), hrot=(4, 12, 1), spine=(1, 9, 0), chest=(1, 10, 0), head=(0, -8, 0),
      sword=arma((-.12, -.7, .6), 0, -.2, .98, -8), rfp=6),
    K(80, hips=(0, -.08, .06), hrot=(-2, 5, 0), spine=(0, 3, 0), chest=(0, 3, 0), head=(0, -2, 0),
      sword=arma((-.14, -.64, .57), 0, .55, .83), rfp=0),
    K(96, guard=True),
])], steps=[
    ("Right", 3, 14, -.05, -.22, -34, .08),
    ("Left", 23, 31, .05, .5, 4, .11),
    ("Right", 33, 41, -.07, -.16, -20, .02),
    ("Left", 62, 76, 0, 0, 0, .09),
    ("Right", 77, 90, 0, 0, 0, .07),
])

CLIPS = {
    "2h-heavy-up": PESADO,
    "2h-heavy-up-hold-loop": dict(libre=True, hold_of="2h-heavy-up", at=23, dur=80),
}
