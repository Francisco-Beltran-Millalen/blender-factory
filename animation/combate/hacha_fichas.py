"""Los clips del hacha a dos manos. La cabeza pesa: el cuerpo la lanza, la sigue y sólo el suelo o el enemigo la paran.

Claves en metros, en el mundo del clip y relativas a `root` (que avanza hacia +Z): `gl` puño izquierdo (junto al pomo),
`d` del pomo a la cabeza, `e` hacia donde mira el filo (el martillo mira al revés), `s` distancia entre puños.
Los pies sitúan la bola de cada pie, en coordenadas del mundo, y sólo se mueven dentro de un paso.
Cada golpe de una cadena arranca (`previo`) en la pose con que el anterior termina su corte.
"""
import math

from hacha_anim import K

PIES = {"Left": (.20, .33, -8), "Right": (-.25, -.19, -52)}
GUARDIA = dict(hips=(0, -.11, 0), hrot=(-28, 4, 0), spine=(-5, 3, 0), chest=(-8, 4, 0), mira=(0, 6),
               gl=(.02, 1.00, .23), d=(-.46, .74, -.49), e=(.12, .6, .79), s=.50, lfp=0, rfp=0)


def guardia(f, root=0.0, vueltas=0, **k):
    datos = dict(GUARDIA, root=(0, 0, root))
    datos["hrot"] = (datos["hrot"][0] + 360 * vueltas, *datos["hrot"][1:])
    datos.update(k)
    return K(f, **datos)


def A(gl, d, e, s=None):
    out = dict(gl=gl, d=d, e=e)
    if s is not None:
        out["s"] = s
    return out


def polar(az, alto):
    a, h = math.radians(az), math.radians(alto)
    return (math.cos(h) * math.sin(a), math.sin(h), math.cos(h) * math.cos(a))


def martillo(az):
    """Filo para un barrido de izquierda a derecha con el martillo por delante."""
    a = math.radians(az)
    return (math.cos(a), 0, -math.sin(a))


def Z(z):
    return (0, 0, z)


def pie(lado, desde, hasta, x, z, giro, alto=.12):
    return (lado, desde, hasta, x, z, giro, alto)


def base(lado, d):
    """Donde queda cada pie en guardia después de avanzar `d`."""
    x, z, giro = PIES[lado]
    return x, z + d, giro


QUIETA = dict(dur=90, ciclo=True, pies=PIES, keys=[
    guardia(0), guardia(45, hips=(0, -.122, .006), chest=(-8, 2.5, 0), gl=(.02, .985, .235)), guardia(90)])

# L: hachazo corto desde el hombro
D_L = .52
CHOP = dict(dur=72, marks=dict(windup=0, release=22, recover=33), pies=PIES, keys=[
    guardia(0),
    K(8, root=Z(.02), hips=(-.02, -.1, -.04), hrot=(-34, 3, 0)),
    K(12, **A((-.02, 1.12, .2), (-.4, .72, -.57), (.1, .55, .83))),
    K(16, spine=(-8, 0, 0), chest=(-13, -2, 0)),
    K(20, hips=(-.04, -.1, -.06), hrot=(-37, 1, 0), lfp=8),
    K(22, root=Z(.08), spine=(-9, -2, 0), chest=(-15, -5, 0), **A((-.06, 1.22, .14), (-.3, .66, -.69), (.1, .72, .69), .5)),
    K(26, **A((-.04, 1.25, .34), (-.18, .98, .08), (0, -.1, 1))),
    K(28, hips=(0, -.15, .08), hrot=(-8, 7, 0), root=Z(.32)),
    K(29, **A((0, 1.1, .5), (-.08, .6, .8), (0, -.8, .6), .32)),
    K(31, spine=(2, 13, 0), chest=(5, 16, 0), rfp=22),
    K(33, root=Z(.45), hips=(.03, -.2, .14), hrot=(6, 12, 0), **A((.04, .84, .5), (.02, -.3, .95), (0, -.95, -.3), .17)),
    K(36, spine=(6, 17, 0), chest=(11, 21, 0), mira=(0, 8)),
    K(42, root=Z(.5), hips=(.04, -.23, .15), hrot=(8, 13, 0), **A((.06, .76, .46), (.04, -.46, .89), (0, -.89, -.46), .18)),
    K(50, root=Z(.52), rfp=18, spine=(5, 14, 0), chest=(8, 17, 0), **A((.05, .8, .44), (-.05, -.3, .95), (0, -.95, -.3), .22)),
    K(61, hips=(0, -.13, .03), hrot=(-20, 6, 0), rfp=0, spine=(-3, 5, 0), chest=(-5, 6, 0),
      **A((.03, .96, .3), (-.42, .42, .8), (.1, -.3, .95), .42)),
    guardia(72, D_L),
], steps=[pie("Left", 16, 28, *base("Left", D_L)), pie("Right", 46, 62, *base("Right", D_L), .09)])

# LL: la cabeza sigue, rodea por la izquierda y vuelve de martillo
D_LL = .6
REVES = dict(dur=78, marks=dict(windup=0, release=25, recover=36), previo="axe-chop", keys=[
    K(0),
    K(7, root=Z(0), hips=(.06, -.2, .08), hrot=(20, 11, 0), **A((.08, .74, .36), (.55, -.5, .67), (.45, -.55, -.7), .26)),
    K(10, spine=(10, 10, 0), chest=(17, 12, 0)),
    K(13, **A((.1, .86, .22), (.93, -.18, -.3), (0, -1, 0), .32)),
    K(16, hips=(.08, -.16, 0), hrot=(34, 6, 0), root=Z(.04), lfp=0),
    K(20, spine=(13, 3, 0), chest=(22, 2, 0), **A((.08, 1.02, .2), polar(132, 8), martillo(132), .36)),
    K(25, root=Z(.08), hips=(.08, -.15, -.01), hrot=(38, 4, 0), spine=(14, 2, 0), chest=(24, 0, 0),
      **A((.09, 1.05, .2), polar(146, 10), martillo(146), .34)),
    K(29, hips=(.02, -.18, .06), hrot=(2, 8, 0), **A((.08, 1.04, .34), polar(95, 4), martillo(95), .26)),
    K(30, root=Z(.36)),
    K(31, spine=(0, 8, 0), chest=(0, 9, 0), **A((.02, 1.02, .46), polar(38, 0), martillo(38), .2)),
    K(33, hips=(-.04, -.2, .1), hrot=(-34, 9, 0), **A((-.08, 1.0, .46), polar(-25, -2), martillo(-25), .18)),
    K(36, root=Z(.52), spine=(-9, 7, 0), chest=(-16, 8, 0), **A((-.14, 1.0, .36), polar(-80, 0), martillo(-80), .2)),
    K(43, root=Z(.58), hips=(-.05, -.2, .08), hrot=(-46, 8, 0), spine=(-12, 6, 0), chest=(-21, 6, 0),
      **A((-.14, .98, .26), polar(-112, 2), martillo(-112), .24)),
    K(56, root=Z(.6), hips=(-.02, -.15, .02), hrot=(-38, 6, 0), spine=(-8, 4, 0), chest=(-12, 5, 0),
      **A((-.04, .98, .3), polar(-95, 40), (0, .1, 1), .4)),
    guardia(78, D_LL),
], steps=[pie("Right", 23, 34, -.2, .72, -22, .13), pie("Left", 44, 58, *base("Left", D_LL), .1),
          pie("Right", 59, 71, *base("Right", D_LL), .07)])

# LLL: molinete sobre la cabeza y hachazo con caída de rodilla
D_LLL = .7
MOLINETE = dict(dur=104, marks=dict(windup=0, release=38, recover=48), previo="axe-backhand", keys=[
    K(0),
    K(8, root=Z(0), hips=(-.04, -.13, .02), hrot=(-30, 2, 0), spine=(-6, -2, 0), chest=(-10, -4, 0),
      **A((-.04, 1.34, .24), polar(-145, 22), (0, .3, 1), .42)),
    K(15, hips=(0, -.1, 0), **A((.0, 1.58, .14), polar(-220, 26), (-1, .2, 0), .34)),
    K(20, hrot=(6, -2, 0), spine=(4, -5, 0), chest=(8, -8, 0), **A((.03, 1.62, .2), polar(-290, 26), (0, .2, -1), .34)),
    K(25, **A((.0, 1.66, .24), polar(-348, 34), (.9, .1, .2), .34)),
    K(30, root=Z(.06), hips=(0, -.07, -.05), hrot=(-10, -5, 0), **A((-.02, 1.64, .12), (-.12, .92, -.37), (0, .4, .92), .4)),
    K(36, spine=(-5, -10, 0), chest=(-8, -16, 0), mira=(0, 0)),
    K(38, root=Z(.14), hips=(0, -.08, -.04), hrot=(-12, -6, 0), **A((-.04, 1.62, .08), (-.16, .52, -.84), (0, .84, .52), .46)),
    K(41, root=Z(.4), **A((-.02, 1.6, .34), (-.08, .99, .05), (0, -.05, 1), .36)),
    K(43, hips=(.02, -.2, .06), hrot=(-2, 10, 0), **A((0, 1.3, .56), (-.03, .6, .8), (0, -.8, .6), .26)),
    K(45, spine=(0, 18, 0), chest=(0, 22, 0)),
    K(48, root=Z(.62), hips=(.02, -.42, .08), hrot=(4, 18, 0), mira=(0, 14), rfp=62,
      **A((.02, .6, .54), (.0, -.3, .954), (0, -.954, -.3), .16)),
    K(52, hips=(.02, -.47, .08), spine=(0, 22, 0), chest=(0, 28, 0), **A((.02, .52, .5), (.0, -.34, .94), (0, -.94, -.34), .15)),
    K(66, root=Z(.7), hips=(.02, -.46, .08), hrot=(2, 17, 0), rfp=62, **A((.02, .54, .48), (.0, -.34, .94), (0, -.94, -.34), .15)),
    K(82, hips=(0, -.2, .02), hrot=(-20, 9, 0), spine=(-3, 8, 0), chest=(-4, 10, 0), mira=(0, 8), rfp=10,
      **A((.04, .9, .34), (-.3, .25, .92), (.1, -.5, .86), .36)),
    guardia(104, D_LLL),
], steps=[pie("Left", 33, 45, *base("Left", D_LLL + .08), .15), pie("Right", 72, 88, *base("Right", D_LLL), .09),
          pie("Left", 89, 99, *base("Left", D_LLL), .05)])

# H: leñador, parte el suelo y queda clavada
D_H = .62
LENADOR = dict(dur=112, marks=dict(windup=0, release=34, recover=46), pies=PIES, keys=[
    guardia(0),
    K(10, root=Z(.02), hips=(-.01, -.15, -.02), hrot=(-22, 7, 0), spine=(-3, 4, 0), chest=(-5, 6, 0),
      **A((.02, 1.02, .34), (-.3, .9, .3), (0, -.3, .95), .5)),
    K(20, hips=(0, -.06, -.02), hrot=(-8, -3, 0), spine=(0, -6, 0), chest=(0, -10, 0), **A((0, 1.42, .34), (-.04, .99, .1), (0, -.1, 1), .5)),
    K(28, mira=(0, 0), lfp=10),
    K(30, hips=(.0, -.03, -.08), hrot=(-6, -8, 0), spine=(0, -10, 0), chest=(0, -18, 0),
      **A((.0, 1.66, .08), (.0, .42, -.91), (0, .91, .42), .52)),
    K(34, root=Z(.1), hips=(.0, -.03, -.08), hrot=(-6, -9, 0), spine=(0, -11, 0), chest=(0, -19, 0),
      **A((.0, 1.67, .06), (.0, .3, -.954), (0, .954, .3), .52)),
    K(38, root=Z(.34), **A((0, 1.66, .34), (0, .99, .12), (0, -.12, .99), .4)),
    K(40, hips=(.02, -.16, .06), hrot=(-4, 12, 0), root=Z(.46), **A((0, 1.34, .6), (0, .62, .78), (0, -.78, .62), .3)),
    K(42, spine=(0, 20, 0), chest=(0, 24, 0), rfp=28),
    K(46, root=Z(.6), hips=(.03, -.36, .1), hrot=(2, 26, 0), mira=(0, 18), **A((.02, .56, .5), (0, -.36, .933), (0, -.933, -.36), .18)),
    K(49, hips=(.03, -.4, .1), spine=(0, 25, 0), chest=(0, 30, 0), **A((.02, .5, .48), (0, -.36, .933), (0, -.933, -.36), .18)),
    K(70, root=Z(.62), hips=(.03, -.37, .08), hrot=(2, 25, 0), **A((.02, .54, .47), (0, -.36, .933), (0, -.933, -.36), .18)),
    K(82, hips=(-.03, -.3, -.04), hrot=(-14, 18, 0), spine=(-4, 14, 0), chest=(-6, 16, 0), **A((-.04, .66, .28), (0, -.3, .954), (0, -.954, -.3), .28)),
    K(94, hips=(-.02, -.16, -.02), hrot=(-28, 8, 0), spine=(-6, 4, 0), chest=(-10, 4, 0), mira=(0, 8), rfp=0,
      **A((.0, .94, .3), (-.34, .34, .88), (.1, -.3, .95), .42)),
    guardia(112, D_H),
], steps=[pie("Left", 22, 38, .2, .33 + D_H + .05, -6, .14), pie("Right", 84, 100, *base("Right", D_H), .08)])

# HH: desclava y arranca hacia arriba girando
D_HH = .45
ARRANQUE = dict(dur=106, marks=dict(windup=0, release=32, recover=44), previo="axe-heavy-up", keys=[
    K(0),
    K(8, root=Z(0), hips=(-.04, -.34, -.06), hrot=(-12, 20, 0), spine=(-4, 16, 0), chest=(-6, 18, 0),
      **A((-.04, .6, .26), (-.05, -.3, .95), (0, -.95, -.3), .34)),
    K(17, hips=(-.1, -.3, -.08), hrot=(-44, 14, 0), spine=(-10, 10, 0), chest=(-16, 12, 0), mira=(0, 6),
      **A((-.14, .72, .2), polar(-55, -30), (.6, -.3, .74), .44)),
    K(27, **A((-.12, .8, .12), polar(-122, -24), (-.1, .2, .97), .46)),
    K(32, root=Z(.02), hips=(-.12, -.33, -.08), hrot=(-58, 14, 0), spine=(-13, 11, 0), chest=(-22, 13, 0), rfp=0,
      **A((-.1, .82, .1), polar(-138, -20), (-.3, .2, .93), .46)),
    K(35, root=Z(.16), **A((-.16, .74, .28), polar(-75, -28), (.35, .2, .92), .4)),
    K(37, hips=(-.02, -.2, .02), hrot=(-12, 8, 0), **A((-.08, .82, .46), polar(-14, -14), (.1, .8, .6), .3)),
    K(39, spine=(2, 2, 0), chest=(3, 2, 0), **A((.02, 1.16, .5), polar(12, 34), (.0, .83, -.56), .24)),
    K(41, root=Z(.34), hips=(.04, -.08, .06), hrot=(26, 0, 0), **A((.08, 1.46, .36), polar(48, 72), (.3, 0, -.95), .2)),
    K(44, root=Z(.42), hips=(.06, -.04, .06), hrot=(48, -5, 0), spine=(12, -8, 0), chest=(20, -12, 0), rfp=26,
      **A((.12, 1.54, .24), polar(135, 58), (.5, -.5, -.7), .2)),
    K(52, root=Z(.45), hrot=(58, -6, 0), spine=(15, -9, 0), chest=(24, -14, 0), **A((.14, 1.5, .2), polar(150, 40), (.4, -.8, -.4), .2)),
    K(68, hips=(.03, -.12, .03), hrot=(28, 2, 0), spine=(8, 0, 0), chest=(12, -2, 0), rfp=0,
      **A((.1, 1.34, .3), polar(70, 74), (.2, -.2, -.96), .3)),
    K(86, hips=(0, -.13, .01), hrot=(-18, 5, 0), spine=(-3, 3, 0), chest=(-4, 4, 0),
      **A((.0, 1.1, .32), (-.34, .93, .1), (.1, -.1, .99), .45)),
    guardia(106, D_HH),
], steps=[pie("Right", 34, 46, -.36, .12, -10, .09), pie("Right", 70, 84, *base("Right", D_HH), .08),
          pie("Left", 80, 96, *base("Left", D_HH), .08)])

# LH: gancho con la barba y tirón
D_LH = .55
GANCHO = dict(dur=92, marks=dict(windup=0, release=27, recover=43), previo="axe-chop", keys=[
    K(0),
    K(10, root=Z(.02), hips=(-.04, -.16, -.02), hrot=(-18, 10, 0), spine=(-4, 8, 0), chest=(-8, 8, 0),
      **A((-.1, .98, .24), (-.24, .5, .83), (0, -.86, .5), .34)),
    K(20, hips=(-.08, -.14, -.07), hrot=(-42, 2, 0), spine=(-9, -2, 0), chest=(-16, -4, 0), mira=(0, 4),
      **A((-.16, 1.26, .12), (-.3, .93, -.2), (0, .2, .98), .46)),
    K(27, root=Z(.06), hips=(-.08, -.14, -.07), hrot=(-44, 1, 0), spine=(-10, -3, 0), chest=(-17, -5, 0),
      **A((-.16, 1.29, .1), (-.3, .9, -.32), (0, .34, .94), .46)),
    K(31, root=Z(.42), hips=(.0, -.2, .12), hrot=(2, 10, 0), spine=(2, 14, 0), chest=(4, 16, 0),
      **A((0, 1.26, .62), (-.04, .5, .86), (0, -.86, .5), .26)),
    K(34, root=Z(.62), hips=(.02, -.24, .18), hrot=(8, 13, 0), spine=(4, 17, 0), chest=(7, 20, 0),
      **A((.02, 1.1, .7), (-.02, .16, .987), (0, -.987, .16), .22)),
    K(38, hips=(-.04, -.24, -.02), hrot=(-22, 4, 0), spine=(-6, 2, 0), chest=(-12, 0, 0),
      **A((-.1, .98, .34), (.04, .18, .98), (0, -.98, .18), .34)),
    K(43, root=Z(.55), hips=(-.1, -.25, -.16), hrot=(-52, -2, 0), spine=(-12, -5, 0), chest=(-22, -8, 0), lfp=-6, rfp=0,
      **A((-.2, .9, .02), (.34, .14, .93), (0, -.99, .15), .46)),
    K(52, root=Z(.54), hips=(-.11, -.24, -.18), hrot=(-56, -2, 0), spine=(-13, -6, 0), chest=(-23, -9, 0),
      **A((-.22, .9, 0), (.42, .14, .9), (0, -.99, .15), .46)),
    K(70, hips=(-.03, -.15, -.03), hrot=(-36, 4, 0), spine=(-7, 2, 0), chest=(-12, 2, 0), lfp=0,
      **A((-.02, .98, .24), (-.3, .55, .78), (.1, -.5, .86), .46)),
    guardia(92, D_LH),
], steps=[pie("Left", 24, 34, .18, .88, -6, .11), pie("Right", 29, 41, -.26, .2, -50, .05), pie("Right", 54, 68, *base("Right", D_LH), .08),
          pie("Left", 70, 84, *base("Left", D_LH), .06)])

# LLH: dos vueltas, primero a las piernas y luego alta
D_LLH = .9
CENTRO = (-.02, .07)


def vuelta(lado, desde, hasta, psi, avance, alto):
    """Paso en arco: el pie de la posición abierta girado `psi` grados (negativo = a la derecha) alrededor del cuerpo."""
    x, z, giro = {"Left": (.26, .22, -8), "Right": (-.28, -.12, -52)}[lado]
    a = math.radians(psi)
    dx, dz = x - CENTRO[0], z - CENTRO[1]
    return (lado, desde, hasta, CENTRO[0] + dx * math.cos(a) + dz * math.sin(a),
            CENTRO[1] + avance - dx * math.sin(a) + dz * math.cos(a), giro + psi, alto)


def cuerpo_giro(f, yaw, root, baja, incl, torso, **k):
    return K(f, root=Z(root), hips=(0, baja, 0), hrot=(yaw, incl, 0), spine=(torso[0] * .4, incl * .6, 0),
             chest=(torso[0] * .6, torso[1], 0), mira=(0, 8), **k)


BAJO = dict(gl=(-.1, -.5, .28), d=polar(-52, -30), e=(-1, 0, -.6), s=.34)
ALTO = dict(gl=(-.06, -.12, .36), d=polar(-58, 14), e=(-1, 0, -.6), s=.3)
VUELTAS = dict(dur=130, marks=dict(windup=0, release=32, recover=78), previo="axe-backhand", marco="pecho", keys=[
    K(0),
    cuerpo_giro(12, -16, .0, -.18, 9, (2, 8), gl=(-.18, -.36, .24), d=polar(-70, -12), e=(-1, .2, -.3), s=.4),
    cuerpo_giro(24, 4, .02, -.22, 12, (10, 12), gl=(-.2, -.46, .18), d=polar(-92, -24), e=(-1, 0, 0), s=.38),
    cuerpo_giro(32, 8, .04, -.24, 13, (14, 14), gl=(-.2, -.48, .18), d=polar(-96, -24), e=(-1, 0, 0), s=.38),
    cuerpo_giro(38, -78, .14, -.3, 14, (16, 15), **BAJO),
    cuerpo_giro(44, -196, .28, -.32, 14, (6, 15), **BAJO),
    cuerpo_giro(50, -318, .42, -.3, 13, (-2, 14), **BAJO),
    cuerpo_giro(56, -430, .54, -.2, 8, (-4, 8), gl=(-.08, -.32, .32), d=polar(-55, -8), e=(-1, 0, -.6), s=.3),
    cuerpo_giro(62, -548, .68, -.1, 0, (-4, -2), **ALTO),
    cuerpo_giro(68, -660, .78, -.08, -4, (-4, -8), **ALTO),
    cuerpo_giro(73, -738, .84, -.12, 0, (-8, -4), gl=(.0, -.12, .4), d=polar(-20, 16), e=(-1, 0, -.4), s=.26),
    cuerpo_giro(78, -776, .87, -.2, 9, (-12, 8), gl=(.1, -.3, .38), d=polar(36, 4), e=(-.8, -.4, .5), s=.24),
    cuerpo_giro(90, -786, .9, -.24, 14, (-10, 12), gl=(.12, -.5, .32), d=polar(66, -24), e=(-.5, -.8, .3), s=.26),
    cuerpo_giro(102, -760, .9, -.2, 10, (-4, 8), gl=(.04, -.46, .34), d=polar(20, -6), e=(0, -1, 0), s=.36),
    guardia(130, D_LLH, vueltas=-2, gl=(.02, -.19, .24), d=(-.3, .74, -.6), e=(.3, .6, .74)),
], steps=[
    pie("Right", 4, 18, -.28, -.12, -52, .08), pie("Left", 10, 24, .26, .22, -8, .07),
    vuelta("Right", 34, 41, -120, .15, .1), vuelta("Left", 39, 46, -240, .3, .08),
    vuelta("Right", 44, 51, -360, .42, .1), vuelta("Left", 49, 56, -480, .54, .08),
    vuelta("Right", 54, 61, -600, .66, .12), vuelta("Left", 59, 66, -720, .76, .1),
    vuelta("Right", 64, 72, -720, .84, .1),
    pie("Right", 100, 114, -.25, -.19 + D_LLH, -772, .08), pie("Left", 108, 122, .2, .33 + D_LLH, -728, .07),
])

# defensa
BLOQUEO = dict(hips=(0, -.16, -.05), hrot=(-12, 6, 0), spine=(-2, 2, 0), chest=(-3, 3, 0), mira=(0, 8),
               **A((.21, 1.06, .34), (-.95, .3, .05), (0, .1, 1), .5))


def de_bloqueo(f, **k):
    return guardia(f, **dict(BLOQUEO, **k))


SUBIR = dict(dur=20, marks=dict(windup=0, recover=8), pies=PIES, vuelve=False, keys=[
    guardia(0), de_bloqueo(8, hips=(0, -.19, -.08), **A((.21, 1.14, .4), (-.95, .3, .05), (0, .1, 1), .5)),
    de_bloqueo(14), de_bloqueo(20)])
AGUANTA = dict(dur=18, marks=dict(windup=0, recover=6), previo="axe-block", vuelve=False, keys=[
    K(0),
    de_bloqueo(4, hips=(-.02, -.22, -.14), spine=(-3, -5, 0), chest=(-5, -8, 0), **A((.2, 1.0, .24), (-.95, .3, -.08), (0, .1, 1), .5)),
    de_bloqueo(10, hips=(0, -.18, -.08), **A((.21, 1.07, .34), (-.95, .3, .05), (0, .1, 1), .5)),
    de_bloqueo(18)])
PARADA = dict(dur=34, marks=dict(windup=0, release=7, recover=15), pies=PIES, keys=[
    guardia(0),
    K(7, hips=(-.05, -.18, -.04), hrot=(-42, 6, 0), chest=(-14, 4, 0), **A((.08, .94, .26), (-.95, .0, .3), (0, .4, .9), .48)),
    K(11, hips=(.02, -.11, .07), hrot=(-6, 3, 0), **A((.2, 1.2, .42), (-.82, .55, .14), (0, -.2, 1), .5)),
    K(15, hips=(.06, -.08, .1), hrot=(14, 2, 0), spine=(5, -3, 0), chest=(10, -5, 0), **A((.24, 1.34, .38), (-.55, .83, .05), (.1, 0, 1), .5)),
    K(20, chest=(13, -5, 0), **A((.25, 1.32, .34), (-.5, .86, .0), (.1, 0, 1), .5)),
    guardia(34)])

# aéreos
RECOGIDO = dict(lfa=(0, .24, .1), rfa=(0, .2, -.12), lfp=18, rfp=45)
AIRE_LIGERO = dict(dur=46, marks=dict(windup=0, release=15, recover=26), pies=PIES, aire=True, keys=[
    guardia(0),
    K(8, hrot=(-38, -2, 0), chest=(-14, -6, 0), **RECOGIDO, **A((-.08, 1.18, .16), (-.34, .7, -.63), (.1, .6, .8), .5)),
    K(15, hrot=(-40, -4, 0), chest=(-16, -8, 0), **A((-.1, 1.24, .14), (-.3, .6, -.74), (.1, .72, .69), .5)),
    K(19, **A((-.04, 1.2, .4), (-.25, .9, .35), (0, -.4, .92), .34)),
    K(22, hrot=(-4, 10, 0), **A((.04, .96, .46), (.3, .2, .93), (.3, -.9, .1), .24)),
    K(26, hrot=(18, 16, 0), spine=(6, 12, 0), chest=(12, 16, 0), lfa=(0, .14, .14), rfa=(0, .24, -.24),
      **A((.14, .78, .36), (.72, -.45, .53), (.2, -.8, -.56), .2)),
    K(33, chest=(16, 16, 0), **A((.16, .76, .3), (.85, -.4, .34), (.1, -.8, -.6), .22)),
    guardia(46)])
AIRE_PESADO = dict(dur=88, marks=dict(windup=0, release=24, recover=36), pies=PIES, aire=True, keys=[
    guardia(0),
    K(10, hrot=(-14, -4, 0), chest=(-4, -8, 0), **RECOGIDO, **A((0, 1.36, .34), (-.06, .99, .08), (0, -.1, 1), .52)),
    K(20, hrot=(-6, -12, 0), spine=(0, -12, 0), chest=(0, -20, 0), lfa=(0, .12, -.14), rfa=(0, .22, -.28), lfp=32, rfp=48,
      **A((0, 1.66, .06), (0, .3, -.954), (0, .954, .3), .52)),
    K(24, hrot=(-6, -14, 0), chest=(0, -22, 0), **A((0, 1.67, .04), (0, .2, -.98), (0, .98, .2), .52)),
    K(28, hrot=(-4, 2, 0), spine=(0, 2, 0), chest=(0, 0, 0), **A((0, 1.62, .34), (0, .99, .12), (0, -.12, .99), .4)),
    K(32, hrot=(0, 18, 0), spine=(0, 14, 0), chest=(0, 18, 0), **A((.02, 1.18, .58), (0, .38, .92), (0, -.92, .38), .24)),
    K(35, hrot=(2, 26, 0), lfa=(0, .24, .24), rfa=(0, .2, -.06), **A((.02, .92, .52), (0, -.35, .94), (0, -.94, -.35), .18)),
    K(36, hips=(.03, -.42, .08), hrot=(2, 26, 0), spine=(0, 22, 0), chest=(0, 26, 0), lfa=(0, 0, 0), rfa=(0, 0, 0), lfp=0, rfp=55,
      **A((.02, .52, .5), (0, -.36, .933), (0, -.933, -.36), .16)),
    K(42, hips=(.03, -.47, .1), hrot=(2, 29, 0), mira=(0, 14), **A((.02, .46, .46), (0, -.36, .933), (0, -.933, -.36), .16)),
    K(54, hips=(.03, -.44, .1), mira=(0, 4), **A((.02, .5, .46), (0, -.36, .933), (0, -.933, -.36), .18)),
    K(72, hips=(0, -.18, .02), hrot=(-22, 9, 0), spine=(-4, 8, 0), chest=(-6, 8, 0), rfp=6,
      **A((.02, .94, .32), (-.34, .34, .88), (.1, -.3, .95), .42)),
    guardia(88),
], steps=[pie("Left", 35, 36, .22, .52, -6, 0), pie("Right", 35, 36, -.26, -.34, -52, 0),
          pie("Left", 64, 76, *base("Left", 0), .07), pie("Right", 70, 82, *base("Right", 0), .07)])


def espera(previo, en, **k):
    return dict(espera_de=previo, en=en, ciclo=True, **k)


CLIPS = {
    "axe-guard": QUIETA,
    "axe-block": SUBIR,
    "axe-block-hold": espera("axe-block", 20, temblor=.5),
    "axe-block-hit": AGUANTA,
    "axe-parry": PARADA,
    "axe-chop": CHOP,
    "axe-backhand": REVES,
    "axe-light-finish": MOLINETE,
    "axe-heavy-up": LENADOR,
    "axe-heavy-up-hold": espera("axe-heavy-up", 34),
    "axe-heavy-rise": ARRANQUE,
    "axe-heavy-rise-hold": espera("axe-heavy-rise", 32),
    "axe-hook": GANCHO,
    "axe-hook-hold": espera("axe-hook", 27),
    "axe-heavy-spin": VUELTAS,
    "axe-heavy-spin-hold": espera("axe-heavy-spin", 32),
    "axe-air-light": AIRE_LIGERO,
    "axe-air-heavy": AIRE_PESADO,
}
