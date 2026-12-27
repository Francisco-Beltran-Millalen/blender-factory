"""Los clips del hacha a dos manos (bárbaro). Más lento que la espada: el arma manda y el cuerpo la persigue.

Los ligeros y pesados empiezan en `axe-guard-loop`. Los giros del arma van en azimut (+ a la izquierda) y altura;
los tajos verticales en grados desde arriba hacia adelante. El hacha tiene un solo filo: apunta hacia donde viaja.
"""
import math

from libre import K


def lado(pos, az, alto, sentido=1):
    """Barrido horizontal; `sentido` +1 de derecha a izquierda, -1 el revés."""
    a, h = math.radians(az), math.radians(alto)
    d = (math.cos(h) * math.sin(a), math.sin(h), math.cos(h) * math.cos(a))
    return (pos, d, (sentido * math.cos(a), 0, -sentido * math.sin(a)))


def caida(pos, grados):
    a = math.radians(grados)
    return (pos, (0, math.cos(a), math.sin(a)), (0, -math.sin(a), math.cos(a)))


def arma(pos, direccion, filo):
    return (pos, direccion, filo)


GUARDIA = dict(hips=(0, -.07, 0), hrot=(-10, 3, 0), spine=(-2, 2, 0), chest=(-4, 3, 0), head=(8, -2, 0),
               sword=arma((-.12, -.62, .53), (-.5, .72, .48), (.35, -.3, .9)))
PLANTA = {"Left": (.03, .17, 4), "Right": (-.05, -.22, -28)}
APOYO = [(l, -1, -1, x, z, g, 0) for l, (x, z, g) in PLANTA.items()]


def volver(lado_, desde, hasta, alto=.08):
    x, z, g = PLANTA[lado_]
    return (lado_, desde, hasta, x, z, g, alto)


def estirar(f, a, b, b2):
    """Reparte el tramo [a, b] en [a, b2] y corre lo que sigue: para frenar el barrido sin volver a escribir las claves."""
    def t(x):
        if x <= a:
            return x
        return round(a + (x - a) * (b2 - a) / (b - a)) if x <= b else x + b2 - b

    nueva = dict(f, dur=t(f["dur"]), marks={n: t(x) for n, x in f["marks"].items()},
                 parts=[dict(p, keys=[dict(k, f=t(k["f"])) for k in p["keys"]]) for p in f["parts"]],
                 steps=[(l, t(t0), t(t1), *r) for l, t0, t1, *r in f["steps"]])
    if "giros" in f:
        nueva["giros"] = [(l, t(t0), t(t1), *r) for l, t0, t1, *r in f["giros"]]
    return nueva


def ficha(dur, keys=None, parts=None, steps=(), **k):
    return dict(libre=True, gira_izq=True, dur=dur, guard=GUARDIA, parts=parts or [dict(keys=keys)], steps=APOYO + list(steps),
                planta=PLANTA, **k)


DERECHA = ficha(62, marks=dict(windup=0, release=24, recover=33), keys=[
    K(0, guard=True),
    K(6, hips=(-.04, -.09, -.03), hrot=(-18, 3, 0)),
    K(8, sword=lado((-.34, -.52, .48), -55, 48)),
    K(16, sword=lado((-.5, -.38, .3), -80, 34)),
    K(17, hips=(-.11, -.11, -.06), hrot=(-34, 2, -3)),
    K(19, spine=(-12, 1, -2), chest=(-20, 0, -2), head=(34, 0, 0)),
    K(21, hips=(-.11, -.11, -.06), hrot=(-34, 2, -3), rfp=0),
    K(23, spine=(-12, 1, -2), chest=(-20, 0, -2), head=(34, 0, 0)),
    K(26, sword=lado((-.52, -.34, .28), -88, 24)),
    K(27, hips=(.01, -.15, .06), hrot=(0, 6, 0)),
    K(29, sword=lado((-.3, -.36, .72), -56, 8)),
    K(30, hips=(.09, -.15, .09), hrot=(28, 7, 2), head=(8, -2, 0)),
    K(31, rfp=24, sword=lado((.0, -.36, .86), -6, -1)),
    K(33, spine=(10, 5, 2), chest=(20, 7, 3), sword=lado((.34, -.44, .68), 56, -7), head=(-20, -4, 0)),
    K(40, hips=(.11, -.17, .08), hrot=(36, 9, 3), spine=(14, 7, 2), chest=(27, 10, 4), sword=lado((.46, -.56, .42), 98, -18),
      head=(-34, -6, 0)),
    K(47, hips=(.07, -.18, .04), sword=lado((.36, -.66, .44), 90, -30), rfp=8),
    K(54, hrot=(8, 7, 1), spine=(3, 4, 0), chest=(6, 5, 1), sword=lado((.02, -.66, .56), 30, 20), rfp=0),
    K(62, guard=True),
], steps=[("Right", 25, 33, -.05, -.22, -4, .025), volver("Right", 46, 58, .03)])

IZQUIERDA = ficha(64, marks=dict(windup=0, release=26, recover=35), keys=[
    K(0, guard=True),
    K(5, sword=arma((-.06, -.56, .6), (-.16, .72, .67), (.6, -.2, .77))),
    K(10, hrot=(6, 4, 0), sword=arma((.06, -.5, .62), (.26, .53, .81), (.05, -.4, .92))),
    K(14, sword=lado((.3, -.52, .5), 66, 10, -1)),
    K(19, hips=(.09, -.17, -.05), hrot=(24, 7, 3), sword=lado((.4, -.55, .38), 86, -14, -1)),
    K(21, spine=(10, 6, 3), chest=(18, 9, 5), head=(-30, -6, 0)),
    K(23, hips=(.09, -.17, -.05), hrot=(24, 7, 3)),
    K(25, spine=(10, 6, 3), chest=(18, 9, 5), head=(-30, -6, 0)),
    K(26, lfp=0),
    K(27, sword=lado((.42, -.56, .36), 92, -19, -1)),
    K(29, hips=(-.01, -.15, .12), hrot=(2, 6, 0)),
    K(30, sword=lado((.26, -.46, .74), 52, -9, -1)),
    K(32, hips=(-.08, -.11, .18), hrot=(-24, 3, -2), head=(0, 0, 0)),
    K(32, sword=lado((-.02, -.36, .86), 6, 6, -1), lfp=20),
    K(35, spine=(-10, 0, -3), chest=(-20, -3, -4), sword=lado((-.36, -.16, .68), -54, 24, -1), head=(20, 2, 0)),
    K(42, hips=(-.1, -.1, .16), hrot=(-34, 3, -2), spine=(-13, 0, -3), chest=(-27, -2, -5), sword=lado((-.48, -.1, .42), -90, 32, -1),
      head=(36, 2, 0)),
    K(50, sword=lado((-.38, -.38, .52), -72, 48, -1), lfp=0),
    K(64, guard=True),
], steps=[("Right", 25, 35, -.12, .3, -16, .1), volver("Right", 46, 61)])

ARRIBA = ficha(112, marks=dict(windup=0, release=32, recover=45), ancla=(45, 68, 7), keys=[
    K(0, guard=True),
    K(6, hips=(0, -.12, -.02), sword=caida((-.14, -.48, .62), 28)),
    K(13, sword=caida((-.18, -.02, .68), 6), hrot=(-12, 0, 0)),
    K(19, sword=caida((-.2, .46, .36), -42)),
    K(23, hips=(-.07, -.07, -.11), hrot=(-16, -8, 0)),
    K(26, spine=(-6, -10, 0), chest=(-9, -17, 0), head=(12, 12, 0), sword=caida((-.18, .68, .14), -104)),
    K(30, hips=(-.07, -.07, -.11), hrot=(-16, -8, 0)),
    K(32, sword=caida((-.18, .68, .12), -113), lfp=0),
    K(31, spine=(-6, -10, 0), chest=(-9, -17, 0), head=(12, 12, 0)),
    K(34, sword=caida((-.18, .68, .12), -111)),
    K(36, hips=(0, -.14, .15), hrot=(-2, 9, 0)),
    K(37, sword=caida((-.16, .7, .28), -55)),
    K(38, spine=(0, 5, 0), chest=(0, 4, 0)),
    K(40, sword=caida((-.12, .52, .7), 6)),
    K(42, sword=caida((-.08, .14, .9), 52), rfp=30),
    K(42, hips=(.02, -.33, .33), hrot=(6, 29, 0)),
    K(43, spine=(2, 20, 0), chest=(2, 25, 0), head=(0, -18, 0)),
    K(45, sword=caida((-.06, -.7, .56), 122)),
    K(49, hips=(.02, -.41, .37), hrot=(7, 34, 0), spine=(2, 22, 0), chest=(2, 29, 0), head=(0, -12, 0)),
    K(54, hips=(.02, -.38, .33), hrot=(5, 31, 0), spine=(2, 20, 0), chest=(2, 25, 0), head=(0, -20, 0), rfp=38),
    K(59, hips=(.01, -.34, .27), hrot=(2, 27, 0), spine=(0, 15, 0), chest=(0, 18, 0), head=(0, -6, 0)),
    K(64, hips=(.02, -.38, .31), hrot=(3, 30, 0), spine=(0, 19, 0), chest=(0, 23, 0), head=(0, -14, 0)),
    K(68, sword=caida((-.06, -.7, .56), 122)),
    K(72, hips=(-.01, -.2, .07), hrot=(-6, 8, 0), spine=(-2, -2, 0), chest=(-5, -7, 0), head=(4, 6, 0), rfp=10),
    K(76, sword=caida((-.14, -.36, .56), 92)),
    K(84, hips=(-.05, -.12, -.05), hrot=(-14, 0, 0), spine=(-3, 0, 0), chest=(-6, -4, 0), sword=caida((-.22, -.34, .46), 48), rfp=0),
    K(96, hips=(-.01, -.1, 0), sword=arma((-.14, -.56, .54), (-.3, .75, .59), (.2, -.55, .8))),
    K(112, guard=True),
], steps=[("Left", 33, 42, .05, .52, 4, .13), volver("Left", 82, 97, .09)])

SPIN_PIES = [
    ("Left", 27, 34, 75, .03), ("Right", 30, 39, 175, .13), ("Left", 37, 45, 260, .06), ("Right", 42, 51, 345, .12),
    ("Left", 49, 57, 360, .03), ("Right", 56, 67, 360, .05),
]

GIRO = ficha(112, marks=dict(windup=0, release=30, recover=52), giros=SPIN_PIES, keys=[
    K(0, guard=True),
    K(8, hips=(-.04, -.11, -.02), hrot=(-20, 4, 0), sword=lado((-.34, -.52, .48), -62, 40)),
    K(18, sword=lado((-.5, -.36, .34), -76, 18), hf=.2),
    K(22, hips=(-.09, -.16, -.04), hrot=(-44, 6, -4)),
    K(25, spine=(-16, 3, -2), chest=(-24, 3, -3), head=(58, 0, 0), hf=1),
    K(27, hips=(-.09, -.16, -.04), hrot=(-44, 6, -4), sword=lado((-.5, -.32, .34), -84, 8)),
    K(31, spine=(-16, 3, -2), chest=(-24, 3, -3), head=(56, 0, 0)),
    K(34, hips=(-.02, -.16, 0), hrot=(14, 6, 0), sword=lado((-.5, -.32, .36), -82, 3)),
    K(39, hips=(0, -.13, 0), hrot=(138, 6, 0), spine=(-15, 3, 0), chest=(-20, 4, 0), head=(36, 0, 0)),
    K(41, sword=lado((-.44, -.34, .58), -76, 0)),
    K(42, spine=(-7, 3, 0), chest=(-11, 4, 0)),
    K(44, hrot=(234, 6, 0), sword=lado((-.24, -.34, .76), -50, -1), head=(20, 0, 0)),
    K(46, spine=(8, 4, 1), chest=(12, 5, 2)),
    K(48, hips=(0, -.15, 0), hrot=(296, 7, 0), sword=lado((-.04, -.36, .86), -26, -2), head=(-4, 0, 0)),
    K(48, spine=(13, 5, 2), chest=(20, 6, 3)),
    K(52, hips=(.02, -.16, 0), hrot=(342, 8, 2), sword=lado((.3, -.4, .7), 44, -5), head=(-20, 0, 0)),
    K(58, hips=(.07, -.19, .02), hrot=(374, 10, 3), sword=lado((.44, -.52, .48), 84, -15), head=(-30, -4, 0)),
    K(64, spine=(14, 7, 2), chest=(20, 9, 3), hf=1, head=(-28, -6, 0)),
    K(68, hips=(.09, -.22, .04), hrot=(382, 11, 3), sword=lado((.36, -.66, .42), 88, -32)),
    K(78, spine=(4, 5, 0), chest=(6, 6, 1)),
    K(82, hf=.15, head=(4, -2, 0)),
    K(84, hips=(.02, -.14, .02), hrot=(356, 7, 0), sword=lado((.02, -.68, .55), 30, 16)),
    K(97, hips=(-.01, -.08, 0), hrot=(348, 3, 0)),
    K(112, guard=True, hrot=(350, 3, 0)),
])

AIRE_ARRIBA = dict(lf=(.02, .08, -.12), rf=(-.02, .2, -.3), lfp=30, rfp=45)
ENCOGIDO = dict(lf=(.03, .22, .12), rf=(-.03, .2, -.18), lfp=15, rfp=40)

AIRE_LIGERO = ficha(44, marks=dict(windup=0, release=15, recover=26), parts=[dict(base="aire", feet="keys", keys=[
    K(0, guard=True),
    K(6, sword=lado((-.36, -.2, .45), -70, 45)),
    K(11, hrot=(-22, -4, -4), spine=(-14, -4, 0), chest=(-24, -6, -4), head=(36, 4, 0), hips=(0, .02, 0),
      sword=lado((-.48, .12, .28), -84, 36), **ENCOGIDO),
    K(15, hrot=(-24, -5, -4), chest=(-28, -8, -4), sword=lado((-.5, .14, .26), -88, 32)),
    K(19, hrot=(0, 8, 0), spine=(0, 6, 0), chest=(2, 10, 0), head=(6, 6, 0), sword=lado((-.2, -.2, .76), -40, -5)),
    K(22, sword=lado((.08, -.34, .9), 10, -22)),
    K(26, hrot=(16, 14, 6), spine=(10, 8, 2), chest=(18, 12, 6), head=(-22, 6, 0), sword=lado((.24, -.46, .72), 42, -34),
      lf=(.04, .14, .14), rf=(-.04, .24, -.24)),
    K(33, chest=(22, 12, 6), sword=lado((.36, -.52, .6), 64, -40)),
    K(44, guard=True),
])])

AIRE_PESADO = ficha(84, marks=dict(windup=0, release=22, recover=34), cortes=[34], parts=[
    dict(base="aire", feet="keys", keys=[
        K(0, guard=True),
        K(8, hrot=(-6, -2, 0), chest=(0, -4, 0), sword=caida((-.16, -.05, .74), 22), **ENCOGIDO),
        K(14, hrot=(0, -7, 0), chest=(0, -11, 0), sword=caida((-.2, .48, .46), -30)),
        K(19, hips=(0, .03, .02), hrot=(0, -12, 0), spine=(0, -12, 0), chest=(0, -18, 0), head=(0, 2, 0), hf=.05,
          sword=caida((-.18, .68, .16), -102), **AIRE_ARRIBA),
        K(23, hrot=(0, -14, 0), chest=(0, -21, 0), sword=caida((-.18, .68, .14), -116)),
        K(24, hrot=(0, -12, 0)),
        K(26, hrot=(0, 2, 0), sword=caida((-.16, .7, .32), -42)),
        K(29, hips=(0, 0, 0), hrot=(0, 9, 0), spine=(0, 6, 0), chest=(0, 8, 0), head=(0, 4, 0),
          sword=caida((-.1, .42, .92), 40), lf=(.03, .2, .08), rf=(-.03, .2, -.18), lfp=15, rfp=35),
        K(31, sword=caida((-.07, .08, 1.0), 82)),
        K(33, hips=(0, -.04, .05), hrot=(0, 21, 0), spine=(0, 13, 0), chest=(0, 16, 0), head=(0, -6, 0),
          sword=caida((-.06, -.28, .86), 116), lf=(.04, .28, .26), rf=(-.04, .22, -.08)),
    ]),
    dict(base="guardia", feet="steps", keys=[
        K(34, hips=(0, -.36, .1), hrot=(0, 27, 0), spine=(0, 15, 0), chest=(0, 16, 0), head=(0, -14, 0), rfp=38,
          kr=(-.3, -.4, 1), kw=.5, sword=caida((-.06, -.54, .76), 120)),
        K(39, hips=(0, -.43, .15), hrot=(0, 34, 0), spine=(0, 17, 0), chest=(0, 21, 0), head=(0, -4, 0),
          sword=caida((-.06, -.66, .72), 120)),
        K(47, hips=(0, -.4, .13), hrot=(0, 29, 0), chest=(0, 16, 0), head=(0, -16, 0), sword=caida((-.06, -.66, .72), 120)),
        K(62, hips=(0, -.18, .04), hrot=(-4, 14, 0), spine=(0, 6, 0), chest=(0, 4, 0), head=(0, -4, 0), rfp=8, kw=0,
          sword=caida((-.1, -.5, .68), 104)),
        K(72, sword=caida((-.18, -.46, .56), 56)),
        K(84, guard=True),
    ]),
])
AIRE_PESADO["steps"] = APOYO + [("Left", 34, 34, .04, .36, 8, 0), ("Right", 34, 34, -.06, -.42, -22, 0),
                                volver("Right", 54, 67, .09), volver("Left", 66, 79)]

BLOQUEO = dict(hips=(0, -.15, -.08), hrot=(-6, 6, 0), spine=(0, 2, 0), chest=(0, 3, 0), head=(6, 6, 0),
               sword=arma((.02, -.14, .76), (-.97, .2, .08), (0, .8, .6)))

SUBIR = ficha(20, marks=dict(windup=0, recover=8), keys=[
    K(0, guard=True),
    K(7, hips=(0, -.17, -.1), hrot=(-6, 7, 0), spine=(0, 1, 0), chest=(0, 1, 0), head=(6, 7, 0),
      sword=arma((.02, -.08, .8), (-.97, .23, .08), (0, .75, .66))),
    K(12, fijo=True, **BLOQUEO),
    K(20, fijo=True, **BLOQUEO),
])

AGUANTA = ficha(18, marks=dict(windup=0, recover=6), keys=[
    K(0, guard=True, **BLOQUEO),
    K(3, hips=(0, -.2, -.18), hrot=(-7, 4, 0), spine=(0, -5, 0), chest=(0, -8, 0), head=(6, 2, 0),
      sword=arma((.03, -.2, .58), (-.95, .3, -.02), (0, .65, .76))),
    K(9, hips=(0, -.19, -.13), hrot=(-6, 8, 0), spine=(0, 2, 0), chest=(0, 3, 0), head=(6, 6, 0),
      sword=arma((.02, -.15, .72), (-.97, .2, .08), (0, .8, .6))),
    K(18, fijo=True, **BLOQUEO),
])

PARADA = ficha(32, marks=dict(windup=0, release=7, recover=15), keys=[
    K(0, guard=True),
    K(7, hips=(-.05, -.12, -.03), hrot=(-18, 4, 0), chest=(-14, 2, 0), head=(22, 0, 0),
      sword=arma((-.3, -.48, .5), (-.8, .5, .3), (.3, -.2, .93))),
    K(11, hips=(.02, -.09, .07), hrot=(2, 3, 0), sword=arma((-.04, -.2, .82), (-.45, .8, .4), (.5, 0, .87))),
    K(15, hips=(.06, -.07, .1), hrot=(12, 2, 0), spine=(6, -2, 0), chest=(14, -4, 0), head=(-10, 0, 0),
      sword=arma((.18, -.06, .74), (.2, .9, .38), (.9, -.3, .25))),
    K(20, chest=(17, -4, 0), sword=arma((.24, -.08, .68), (.36, .86, .36), (.9, -.4, .1))),
    K(32, guard=True),
])

QUIETO = ficha(80, keys=[K(0, guard=True), K(80, guard=True)])

BASES = {"_guardia": QUIETO}

DERECHA = estirar(DERECHA, 24, 33, 36)
IZQUIERDA = estirar(IZQUIERDA, 26, 35, 37)
GIRO = estirar(GIRO, 30, 52, 56)

IZQUIERDA, ARRIBA, GIRO = (dict(f, relaja=1) for f in (IZQUIERDA, ARRIBA, GIRO))

CLIPS = {
    "axe-guard-loop": dict(libre=True, hold_of="_guardia", at=0, dur=80, temblor=0),
    "axe-block": SUBIR,
    "axe-block-hold-loop": dict(libre=True, hold_of="axe-block", at=20, dur=80, temblor=.5),
    "axe-block-hit": AGUANTA,
    "axe-parry": PARADA,
    "axe-light-right": DERECHA,
    "axe-light-left": IZQUIERDA,
    "axe-heavy-up": ARRIBA,
    "axe-heavy-up-hold-loop": dict(libre=True, hold_of="axe-heavy-up", at=32, dur=80),
    "axe-heavy-spin": GIRO,
    "axe-heavy-spin-hold-loop": dict(libre=True, hold_of="axe-heavy-spin", at=30, dur=80),
    "axe-air-light": AIRE_LIGERO,
    "axe-air-heavy": AIRE_PESADO,
}
ATAQUES = ["axe-light-right", "axe-light-left", "axe-heavy-up", "axe-heavy-spin"]
