"""Las fichas de los clips, las mismas para los dos cuerpos.

Unidades: cuerpo y pies en largos de pierna; espada y manos en largos de brazo. Ejes (izquierda, arriba, adelante).
Giros (guiñada a la izquierda, inclinación adelante, ladeo a la izquierda) en grados. `c` es la curva con que se llega.
`sword` = (empuñadura respecto del medio de los hombros, dirección de la hoja, hacia dónde va el filo).
"""
F = lambda f, c="io", **k: dict(f=f, c=c, **k)
G = lambda f, c="io", **k: dict(f=f, c=c, guard=True, **k)

PASO = 1.36      # 1,1 m para el humano
ATRAS = 1.11     # 0,9 m


def paso(dx, dz, guia, cola):
    ix, iz = dx / PASO, dz / PASO
    r = lambda k: (dx * k, dz * k)
    ladeo = 9 * ix
    cabeceo = 8 * iz
    claves = [
        G(0),
        F(4, "in", root=r(.14), hips=(0, -.11, 0), hrot=(0, 3 + .6 * cabeceo, .6 * ladeo), chest=(0, 3, 0),
          sword=((-.12, -.55, .52), (0, .95, .3), (0, .3, -.95))),
        F(9, "lin", root=r(.66), hips=(0, -.09, 0), hrot=(0, 3 + cabeceo, ladeo)),
        F(14, "out", root=r(.95), hips=(0, -.16, 0), hrot=(0, 5 - .4 * cabeceo, -.4 * ladeo), chest=(0, 6, 0),
          sword=((-.13, -.62, .55), (0, .93, .37), (0, .37, -.93))),
        G(21, "io", root=r(1.0)),
    ]
    lado_g, lado_c = guia[0].lower(), cola[0].lower()
    claves[1][lado_c + "fp"] = 24
    claves[2][lado_c + "fp"] = 10
    claves[2][lado_g + "fp"] = -6
    claves[3][lado_c + "fp"] = 0
    claves[3][lado_g + "fp"] = 0
    return dict(dur=21, lead=False, parts=[dict(keys=claves)],
                steps=[(guia, 1, 11, dx, dz, 0, .11), (cola, 6, 18, dx, dz, 0, .08)])


def sacudida(impacto, asienta, vuelta):
    return dict(dur=21, lead=False, parts=[dict(keys=[
        G(0), F(3, "out", **impacto), F(8, "io", **asienta), F(13, "io", **vuelta), G(21, "io")])])


def golpe_de_lado(s):
    """s = +1: llega desde la izquierda del personaje y lo empuja a la derecha."""
    return sacudida(
        dict(hips=(-.11 * s, -.05, 0), hrot=(-9 * s, 0, -6 * s), spine=(-6 * s, 0, -9 * s), chest=(-9 * s, -3, -12 * s),
             head=(8 * s, -4, -22 * s), hf=.35, sword=((-.13 - .2 * s, -.62, .48), (-.3 * s, .9, .3), (0, .3, -.95))),
        dict(hips=(-.13 * s, -.1, 0), hrot=(-6 * s, 4, -3 * s), spine=(-3 * s, 3, -4 * s), chest=(-4 * s, 3, -5 * s),
             head=(2 * s, 4, -4 * s), sword=((-.13 - .13 * s, -.66, .52), (-.15 * s, .93, .33), (0, .33, -.94))),
        dict(hips=(-.04 * s, -.05, 0), hrot=(1 * s, 2, 1 * s), spine=(0, 0, 2 * s), chest=(2 * s, 0, 3 * s), head=(0, 0, 2 * s),
             sword=((-.11, -.6, .56), (0, .93, .36), (0, .36, -.93))))


ARRIBA_AIRE = dict(lf=(.02, .08, -.12), rf=(-.02, .2, -.3), lfp=30, rfp=45)
ENCOGIDO = dict(lf=(.03, .22, .12), rf=(-.03, .2, -.18), lfp=15, rfp=40)

LIGERO_AIRE = dict(dur=34, marks=dict(windup=0, release=12, recover=20), parts=[dict(base="aire", feet="keys", keys=[
    G(0),
    F(9, "out", hrot=(-18, -4, -4), spine=(-14, -4, 0), chest=(-24, -6, -4), head=(8, 4, 0), hips=(0, .02, 0),
      sword=((-.5, .12, .28), (-.55, .65, -.52), (.75, -.6, 0)), el=(.8, -.5, -.1), er=(.9, -.2, -.3), **ENCOGIDO),
    F(12, "io", hrot=(-20, -5, -4), chest=(-28, -8, -4), sword=((-.52, .16, .24), (-.62, .55, -.55), (.75, -.6, 0))),
    F(15, "in", hrot=(2, 8, 0), spine=(2, 6, 0), chest=(4, 10, 0), head=(0, 6, 0),
      sword=((-.12, -.2, .75), (-.12, .3, .95), (.7, -.7, 0)), el=(.7, -.7, 0), er=(.7, -.7, 0)),
    F(19, "out", hrot=(12, 14, 6), spine=(8, 8, 2), chest=(14, 12, 6), head=(-6, 6, 0),
      sword=((.22, -.45, .76), (.6, -.04, .8), (.55, -.75, -.4)), lf=(.04, .14, .14), rf=(-.04, .24, -.24)),
    F(23, "out", hrot=(13, 14, 6), chest=(17, 12, 6), sword=((.28, -.5, .72), (.7, -.12, .7), (.55, -.75, -.4))),
    G(34, "io"),
])])

PESADO_AIRE = dict(dur=77, marks=dict(windup=0, release=20, recover=32), cortes=[32], parts=[
    dict(base="aire", feet="keys", keys=[
        G(0),
        F(7, "io", hrot=(0, -2, 0), spine=(0, -3, 0), chest=(0, -4, 0), sword=((-.18, -.02, .85), (-.08, .85, .52), (0, .52, -.85)),
          el=(.9, -.4, .2), er=(.9, -.4, .2), **ENCOGIDO),
        F(12, "lin", hrot=(0, -7, 0), chest=(0, -11, 0), sword=((-.4, .5, .65), (-.16, .97, -.08), (0, .12, .98))),
        F(17, "out", hips=(0, .03, .02), hrot=(0, -12, 0), spine=(0, -12, 0), chest=(0, -18, 0), head=(0, 0, 0), hf=.05,
          sword=((-.4, .6, .12), (-.22, .25, -.94), (0, .97, .25)), el=(.8, .1, .5), er=(.8, .1, .5), **ARRIBA_AIRE),
        F(21, "io", hrot=(0, -14, 0), chest=(0, -21, 0), sword=((-.4, .59, .06), (-.22, .05, -.97), (0, 1, 0))),
        F(24, "in", hrot=(0, -4, 0), chest=(0, -6, 0), sword=((-.36, .68, .58), (-.1, .99, .1), (0, -.1, .99))),
        F(27, "lin", hips=(0, 0, 0), hrot=(0, 6, 0), spine=(0, 6, 0), chest=(0, 8, 0), head=(0, 4, 0),
          sword=((-.05, .34, .78), (0, .52, .85), (0, -.85, .52)), el=(.8, -.4, 0), er=(.8, -.4, 0),
          lf=(.03, .2, .08), rf=(-.03, .2, -.18), lfp=15, rfp=35),
        F(31, "out", hips=(0, -.04, .05), hrot=(0, 20, 0), spine=(0, 12, 0), chest=(0, 14, 0), head=(0, -6, 0),
          sword=((-.07, .12, .88), (0, .2, .98), (0, -.98, .2)), lf=(.04, .28, .26), rf=(-.04, .22, -.08)),
    ]),
    dict(base="guardia", feet="steps", keys=[
        F(32, hips=(0, -.36, .1), hrot=(0, 26, 0), spine=(0, 14, 0), chest=(0, 12, 0), head=(0, -14, 0), rfp=38,
          kr=(-.3, -.4, 1), kw=.5, sword=((-.08, .24, .9), (0, .3, .95), (0, -.95, .3)), el=(.8, -.5, 0), er=(.8, -.5, 0)),
        F(37, "out", hips=(0, -.41, .14), hrot=(0, 32, 0), chest=(0, 17, 0), head=(0, -4, 0),
          sword=((-.08, .18, .88), (0, .27, .96), (0, -.96, .27))),
        F(45, "io", hips=(0, -.39, .12), hrot=(0, 27, 0), chest=(0, 12, 0), head=(0, -16, 0),
          sword=((-.08, .22, .89), (0, .29, .96), (0, -.96, .29))),
        F(60, "io", hips=(0, -.14, .03), hrot=(0, 12, 0), spine=(0, 5, 0), chest=(0, 4, 0), head=(0, -4, 0), rfp=8, kw=0,
          sword=((-.12, -.45, .75), (0, .35, .94), (0, -.94, .35))),
        G(77, "io"),
    ])],
    steps=[("Left", 32, 32, .04, .36, 8, 0), ("Right", 32, 32, -.06, -.42, -22, 0),
           ("Right", 50, 63, 0, 0, 0, .09), ("Left", 61, 73, 0, 0, 0, .08)])

PARADA = dict(dur=26, marks=dict(windup=0, release=5, recover=10), lead=True, parts=[dict(keys=[
    G(0),
    F(5, "out", hips=(-.03, -.08, -.02), hrot=(-7, 2, 0), chest=(-12, 0, 0), head=(3, 0, 0),
      sword=((-.36, -.58, .46), (-.42, .85, .3), (.9, .4, 0))),
    F(10, "snap", hips=(.05, -.06, .08), hrot=(10, 5, 0), spine=(7, 2, 0), chest=(15, 4, 0), head=(-6, 0, 0),
      sword=((.14, -.28, .72), (.48, .72, .5), (.85, -.5, 0))),
    F(14, "out", chest=(18, 4, 0), sword=((.2, -.26, .68), (.62, .68, .4), (.75, -.65, 0))),
    G(26, "io"),
])])

BLOQUEO = dict(dur=15, marks=dict(windup=0, recover=5), lead=False, parts=[dict(keys=[
    G(0),
    F(3, "out", hips=(0, -.11, -.11), hrot=(0, 3, 0), spine=(0, -5, 0), chest=(0, -8, 0), head=(0, -2, 0),
      sword=((-.12, -.56, .56), (0, .98, .2), (0, .2, -.98))),
    F(7, "io", hips=(0, -.13, -.08), hrot=(0, 6, 0), chest=(0, -3, 0), head=(0, -2, 0),
      sword=((-.12, -.59, .56), (0, .95, .31), (0, .31, -.95))),
    G(15, "io"),
])])

FRENTE = sacudida(
    dict(hips=(0, -.05, -.13), hrot=(3, -8, 0), spine=(2, -11, 0), chest=(5, -17, 3), head=(-3, -22, 0), hf=.35,
         sword=((-.2, -.66, .36), (-.15, .99, .02), (0, 0, -1))),
    dict(hips=(0, -.12, -.12), hrot=(2, 0, 0), spine=(0, -2, 0), chest=(2, -3, 1), head=(0, 8, 0),
         sword=((-.17, -.7, .46), (-.07, .96, .24), (0, .24, -.97))),
    dict(hips=(0, -.05, -.03), hrot=(0, 4, 0), spine=(0, 2, 0), chest=(0, 4, 0), head=(0, -2, 0),
         sword=((-.12, -.6, .57), (0, .92, .4), (0, .4, -.92))))

ESPALDA = sacudida(
    dict(hips=(0, -.05, .13), hrot=(-3, 2, 0), spine=(0, -9, 0), chest=(-4, -13, -3), head=(0, -18, 0), hf=.4,
         sword=((-.13, -.55, .66), (0, .85, .52), (0, .52, -.85))),
    dict(hips=(0, -.12, .13), hrot=(-2, 10, 0), spine=(0, 8, 0), chest=(-2, 10, -1), head=(0, 12, 0),
         sword=((-.13, -.68, .64), (0, .8, .6), (0, .6, -.8))),
    dict(hips=(0, -.06, .04), hrot=(0, 3, 0), spine=(0, 1, 0), chest=(0, 1, 0), head=(0, -2, 0),
         sword=((-.13, -.6, .55), (0, .94, .34), (0, .34, -.94))))

RETROCESO = dict(dur=48, lead=False, parts=[dict(keys=[
    G(0),
    F(3, "out", root=(0, -ATRAS * .1), hips=(0, -.04, -.1), hrot=(6, -9, 0), spine=(3, -12, 0), chest=(6, -19, 4),
      head=(-4, -20, 0), hf=.35, sword=((-.24, -.5, .44), (-.3, .92, -.2), (0, .2, 1))),
    F(14, "lin", root=(0, -ATRAS * .62), hips=(0, -.13, -.08), hrot=(8, -4, 0), spine=(3, -5, 0), chest=(4, -6, 3),
      head=(-2, 0, 0), sword=((-.3, -.62, .44), (-.35, .9, .2), (0, .2, -.98))),
    F(27, "out", root=(0, -ATRAS * .95), hips=(0, -.2, 0), hrot=(3, 10, 0), spine=(0, 8, 0), chest=(0, 10, 0),
      head=(0, 2, 0), sword=((-.17, -.72, .58), (-.08, .83, .55), (0, .55, -.83))),
    F(37, "io", root=(0, -ATRAS), hips=(0, -.09, 0), hrot=(0, 4, 0), spine=(0, 2, 0), chest=(0, 2, 0), head=(0, 0, 0),
      sword=((-.13, -.6, .56), (0, .94, .34), (0, .34, -.94))),
    G(48, "io", root=(0, -ATRAS)),
])],
    steps=[("Right", 2, 14, -.03, -ATRAS - .34, -12, .1), ("Left", 13, 27, 0, -ATRAS, 0, .09),
           ("Right", 30, 42, 0, -ATRAS, 0, .06)])

RODILLA = dict(hips=(0, -.4, .02), hrot=(0, 18, 0), spine=(0, 6, 0), chest=(0, 4, 0), head=(0, -14, 0), hf=.3,
               lf=(.04, 0, .42), rf=(-.04, .02, -.55), lfp=0, rfp=62, kr=(-.1, -1, .5), kl=(.2, .3, 1), kw=.8,
               sword=((-.72, 1.55, .72), (0, .96, .28), (0, .28, -.96)), er=(.8, -.5, -.3), el=(.8, -.6, -.2),
               lh=(.5, 1.45, .75), lhw=1, lhf=(0, -.5, 1), lhn=(0, -1, -.4), ground=0)


def levantarse(acostado):
    sube = [
        F(44, **RODILLA),
        F(58, "io", hips=(0, -.17, .02), hrot=(0, 14, 0), spine=(0, 5, 0), chest=(0, 2, 0), head=(0, -6, 0), hf=.15,
          rfp=18, lhw=0, kw=.15, sword=((-.2, 1.9, .66), (0, .93, .36), (0, .36, -.93))),
        dict(f=70, c="io", guard=True),
    ]
    return dict(dur=70, lead=False,
                parts=[dict(sword="mundo", feet="keys", keys=acostado + [F(44, "io", **RODILLA)]),
                       dict(sword="mundo", feet="steps", keys=sube)],
                steps=[("Left", 44, 44, .04, .42, 0, 0), ("Right", 44, 44, -.04, -.55, 0, 0),
                       ("Right", 49, 61, 0, 0, 0, .1), ("Left", 57, 68, 0, 0, 0, .08)])


BOCA_ABAJO = [
    F(0, hips=(0, -.82, 0), hrot=(0, 89, 0), spine=(0, -3, 0), chest=(0, -3, 0), head=(14, -34, 0), hf=1, ground=1,
      lf=(.05, -.02, -.99), rf=(-.07, -.02, -.98), lfp=95, rfp=100, kl=(.2, -1, 0), kr=(-.2, -1, 0), kw=1,
      sword=((-1.05, .14, .55), (-.12, .02, 1), (1, 0, .1)), er=(1, .2, -.2), el=(1, .2, -.4),
      lh=(.8, .14, .95), lhw=1, lhf=(-.3, 0, 1), lhn=(0, -1, 0)),
    F(7, "io", head=(0, -38, 0), sword=((-.9, .14, .65), (-.1, .03, 1), (1, 0, .1)), lh=(.62, .13, .85), el=(1, .5, -.6)),
    F(20, "io", hips=(0, -.72, -.03), hrot=(0, 70, 0), spine=(0, -16, 0), chest=(0, -16, 0), head=(0, -20, 0), hf=.7,
      sword=((-.8, .2, .75), (-.1, .05, 1), (1, 0, .1)), lh=(.55, .12, .8), er=(.8, .1, -.8), el=(.8, .1, -.8)),
    F(32, "io", hips=(0, -.5, -.08), hrot=(0, 52, 0), spine=(0, -4, 0), chest=(0, -4, 0), head=(0, -26, 0), hf=.5,
      lf=(.08, .08, -.05), lfp=10, rf=(-.05, .02, -.6), rfp=80, kl=(.6, .1, 1), kr=(-.1, -1, .3), kw=1, ground=0,
      sword=((-.85, .9, 1.0), (0, .8, .6), (0, .6, -.8)), lh=(.55, .2, .9)),
]

BOCA_ARRIBA = [
    F(0, hips=(0, -.82, 0), hrot=(0, -89, 0), spine=(0, 3, 0), chest=(0, 3, 0), head=(-10, 24, 0), hf=1, ground=1,
      lf=(.1, .0, .93), rf=(-.12, .02, .86), lfp=-70, rfp=-66, kl=(.2, 1, 0), kr=(-.2, 1, 0), kw=1,
      sword=((-1.0, .14, -.2), (-.14, .02, 1), (1, 0, .14)), er=(1, .3, -.2), el=(1, .3, -.2),
      lh=(.92, .1, -.15), lhw=1, lhf=(.2, 0, 1), lhn=(0, -1, 0)),
    F(8, "io", head=(0, 36, 0), lf=(.1, .0, .8), lfp=-40),
    F(20, "io", hips=(0, -.76, 0), hrot=(0, -32, 0), spine=(0, 20, 0), chest=(0, 20, 0), head=(0, 14, 0), hf=.8,
      lf=(.08, .0, .55), lfp=0, rf=(-.16, .0, .5), rfp=0, kl=(.3, 1, .3), kr=(-.5, 1, .3),
      sword=((-1.0, .25, .15), (-.1, .06, 1), (1, 0, .1)), lh=(.72, .1, -.75), lhf=(.3, 0, -1), el=(.3, .2, -1)),
    F(32, "io", hips=(0, -.62, .06), hrot=(0, 24, 8), spine=(0, 16, 0), chest=(0, 14, 0), head=(0, -10, 0), hf=.5,
      lf=(.06, .02, .42), rf=(-.3, .08, -.15), rfp=45, kl=(.3, .5, 1), kr=(-1, -.5, .6), ground=0,
      sword=((-.95, .7, .7), (0, .7, .7), (0, .7, -.7)), lh=(.75, .4, .5), lhf=(.2, -.4, 1), el=(1, -.2, -.5)),
]

CLIPS = {
    "step-forward": paso(0, PASO, "Left", "Right"),
    "step-back": paso(0, -PASO, "Right", "Left"),
    "step-left": paso(PASO, 0, "Left", "Right"),
    "step-right": paso(-PASO, 0, "Right", "Left"),
    "2h-air-light": LIGERO_AIRE,
    "2h-air-heavy": PESADO_AIRE,
    "2h-parry": PARADA,
    "2h-block-hit": BLOQUEO,
    "hit-front": FRENTE,
    "hit-back": ESPALDA,
    "hit-left": golpe_de_lado(1),
    "hit-right": golpe_de_lado(-1),
    "stagger-back": RETROCESO,
    "getup-front": levantarse(BOCA_ABAJO),
    "getup-back": levantarse(BOCA_ARRIBA),
}
