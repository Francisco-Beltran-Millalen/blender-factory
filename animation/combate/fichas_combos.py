"""Los golpes que continúan una cadena. Cada uno arranca en la pose en que el anterior termina su `release`.

`origen[nombre]` = (canales, arma, pies) de esa pose (ver `fuente.canales`). `golpe` recibe las claves del arma como
(cuadro, empuñadura, dirección) y saca el filo del movimiento. Unidades y ejes: los de `libre`.
"""
import math

import numpy as np

from fichas_hacha import APOYO, GUARDIA, PLANTA, volver
from libre import K
from motor import norm


def polar(az, alto):
    a, h = math.radians(az), math.radians(alto)
    return (math.cos(h) * math.sin(a), math.sin(h), math.cos(h) * math.cos(a))


def filos(claves, inicial, corte=None, unico=False):
    """`claves` = [(cuadro, p, d[, e, extra])] -> claves de arma. El filo se arrastra sin rodar; dentro de `corte`
    (primer y último cuadro) queda en el plano del tajo. Con dos filos vale cualquier signo; con `unico`, el del avance."""
    out, previo = [], np.array(inicial, float)
    tajo = [norm(np.array(c[2], float)) for c in claves if corte and corte[0] <= c[0] <= corte[1]]
    plano = sum((np.cross(a, b) for a, b in zip(tajo, tajo[1:])), np.zeros(3))
    for c in claves:
        f, p, d = c[:3]
        d = norm(np.array(d, float))
        if len(c) > 3 and c[3] is not None:
            e = np.array(c[3], float)
        elif corte and corte[0] <= f <= corte[1]:
            e = norm(np.cross(plano, d))
            if not unico and e @ previo < 0:
                e = -e
        else:
            e = previo
        e = norm(e - (e @ d) * d)
        previo = e
        out.append(K(f, sword=(p, tuple(d), tuple(e)), **(c[4] if len(c) > 4 else {})))
    return out


def inicio(origen):
    v, arma, pies = origen
    claves = dict(root=v["root"], hips=v["hips"], hrot=v["hrot"], spine=v["spine"], chest=v["chest"], head=v["head"],
                  hf=v["hf"], lfp=pies["Left"]["talon"], rfp=pies["Right"]["talon"])
    pasos = [(l, 0, 0, pies[l]["x"], pies[l]["z"], pies[l]["giro"], 0) for l in ("Left", "Right")]
    return K(0, dada=arma, **claves), pasos


def golpe(origen, dur, marks, cuerpo, arma, pasos, base=(), corte=None, unico=False, **k):
    primera, al_inicio = inicio(origen)
    claves = unir([primera] + cuerpo, filos(arma, origen[1]["e"], corte, unico))
    return dict(libre=True, relaja=2, dur=dur, marks=marks, parts=[claves], steps=list(base) + al_inicio + pasos, **k)


def unir(cuerpo, arma):
    """Junta las claves del cuerpo y las del arma: en un mismo cuadro, una sola clave."""
    por = {}
    for k in cuerpo + arma:
        por.setdefault(k["f"], dict(f=k["f"], c=None)).update({n: v for n, v in k.items() if v is not None})
    claves = [por[f] for f in sorted(por)]
    for c in claves:
        if c.get("guard"):
            c.pop("sword", None)
    return dict(keys=claves)


def fin(f):
    return K(f, guard=True)


def remate_espada(o):
    atras = dict(codos=((-.85, -.45, -.25), (.5, -.62, .6)))
    return golpe(
        o, 92, dict(windup=0, release=26, recover=37), corte=(27, 44),
        cuerpo=[
            K(10, hips=(-.07, -.15, .2), hrot=(-30, 0, -2), spine=(-12, -2, -1), chest=(-16, -5, -2), head=(34, 0, 0)),
            K(19, rfp=0),
            K(22, hips=(-.1, -.14, .1), hrot=(-36, -3, -4)),
            K(24, spine=(-15, -6, -2), chest=(-22, -10, -3), head=(48, 4, 0)),
            K(26, lfp=0),
            K(30, hips=(.0, -.25, .34), hrot=(4, 8, 1)),
            K(31, head=(10, -4, 0)),
            K(33, spine=(4, 12, 1), chest=(6, 14, 2), rfp=8),
            K(37, hips=(.09, -.37, .5), hrot=(28, 15, 4), rfp=36),
            K(39, spine=(12, 19, 3), chest=(18, 24, 4), head=(-28, -14, 0)),
            K(46, hips=(.1, -.4, .52), hrot=(32, 17, 4), spine=(13, 20, 3), chest=(20, 26, 4), head=(-32, -16, 0), rfp=42),
            K(56, hips=(.08, -.37, .48), hrot=(26, 15, 3), spine=(10, 17, 2), chest=(16, 22, 3), head=(-26, -12, 0), rfp=36),
            K(70, hips=(.02, -.2, .26), hrot=(6, 9, 1), spine=(2, 7, 0), chest=(2, 6, 0), head=(-4, -4, 0), rfp=0),
            fin(92),
        ],
        arma=[
            (8, (-.36, -.08, .5), (-.25, .92, .3)),
            (16, (-.44, .24, .26), (-.35, .76, -.55), None, atras),
            (23, (-.4, .36, .1), (-.46, .44, -.77), None, atras),
            (27, (-.4, .4, .18), (-.45, .6, -.66), None, atras),
            (30, (-.26, .24, .7), (-.36, .88, .3)),
            (32, (-.08, -.04, .88), (-.08, .45, .9)),
            (34, (.08, -.34, .82), (.3, -.16, .94)),
            (37, (.22, -.58, .58), (.66, -.46, .58)),
            (44, (.24, -.62, .54), (.7, -.52, .48)),
            (56, (.2, -.64, .54), (.6, -.5, .62)),
            (70, (-.02, -.64, .57), (.15, .2, .97)),
            (81, (-.12, -.62, .56), (0, .85, .52)),
        ],
        pasos=[
            ("Right", 3, 18, -.1, -.15, -34, .08),
            ("Left", 27, 36, .1, 1.0, 12, .13),
            ("Left", 58, 74, 0, 0, 0, .1),
            ("Right", 73, 86, 0, 0, 0, .07),
        ])


def ascendente_espada(o):
    return golpe(
        o, 102, dict(windup=0, release=24, recover=36), corte=(24, 37),
        cuerpo=[
            K(8, hips=(-.04, -.33, .24), hrot=(-12, 20, -2), spine=(-6, 18, -1), chest=(-8, 20, -1), head=(14, -14, 0)),
            K(16, hips=(-.12, -.37, .12), hrot=(-36, 15, -5), rfp=6),
            K(19, spine=(-14, 15, -4), chest=(-20, 17, -4), head=(52, -10, 0)),
            K(24, hips=(-.14, -.39, .08), hrot=(-42, 14, -5), spine=(-15, 14, -4), chest=(-21, 16, -4), head=(56, -10, 0)),
            K(25, rfp=0),
            K(29, hips=(-.01, -.22, .28), hrot=(-2, 9, 0)),
            K(31, spine=(-2, 7, 0), chest=(-2, 7, 0), head=(6, -8, 0)),
            K(33, rfp=34),
            K(35, hips=(.08, -.03, .42), hrot=(28, -3, 3)),
            K(37, spine=(10, -6, 3), chest=(16, -11, 4), head=(-24, 2, 0)),
            K(45, hips=(.09, -.02, .43), hrot=(34, -5, 4), spine=(12, -8, 3), chest=(19, -14, 4), head=(-30, 6, 0), rfp=40),
            K(58, hips=(.08, -.06, .4), hrot=(28, -3, 3), spine=(9, -5, 2), chest=(14, -9, 3), head=(-22, 4, 0), rfp=30),
            K(74, hips=(.02, -.18, .24), hrot=(6, 8, 0), spine=(2, 6, 0), chest=(2, 6, 0), head=(-4, -6, 0), rfp=0),
            fin(102),
        ],
        arma=[
            (6, (-.45, -.6, .56), (-.6, -.4, .7)),
            (13, (-.56, -.7, .28), (-.92, -.38, -.05)),
            (20, (-.52, -.64, .08), (-.5, -.3, -.81)),
            (24, (-.5, -.64, .04), (-.4, -.3, -.87)),
            (26, (-.54, -.7, .18), (-.82, -.46, -.34)),
            (29, (-.34, -.66, .62), (-.45, -.56, .7)),
            (31, (-.1, -.4, .8), (-.05, -.08, 1.0)),
            (33, (.04, -.02, .7), (.2, .6, .78)),
            (35, (.14, .3, .46), (.3, .95, .1)),
            (37, (.2, .44, .24), (.38, .74, -.55)),
            (45, (.23, .47, .16), (.42, .56, -.72)),
            (58, (.18, .42, .24), (.36, .72, -.6)),
            (72, (-.02, -.08, .7), (.06, .98, .2)),
            (86, (-.12, -.58, .58), (0, .93, .36)),
        ],
        pasos=[
            ("Right", 4, 15, -.12, -.24, -40, .03),
            ("Right", 62, 76, 0, 0, 0, .09),
            ("Left", 75, 89, 0, 0, 0, .08),
        ])


GIRO_BASE = {"Left": (.07, .4, 8), "Right": (-.14, -.1, -45)}
GIRO_EJE = np.array([0.0, .08])


def orbita(lado_, t0, t1, psi, sube):
    """Paso en arco alrededor del eje del giro; `psi` = cuánto ha girado ya ese pie (grados, + a la izquierda)."""
    x, z, g = GIRO_BASE[lado_]
    return (lado_, t0, t1, x, z, g + psi, sube, psi)


def giro_espada(o):
    return golpe(
        o, 110, dict(windup=0, release=28, recover=46), eje_giro=GIRO_EJE, corte=(28, 52),
        cuerpo=[
            K(10, hips=(-.02, -.2, .2), hrot=(-38, 4, -2), spine=(-13, 4, 0), chest=(-18, 4, -1), head=(56, 0, 0), hf=.7),
            K(20, hips=(-.05, -.2, .09), hrot=(-46, 6, -3), rfp=0, lfp=0),
            K(23, spine=(-14, 5, -1), chest=(-20, 5, -2), head=(70, 0, 0), hf=1),
            K(28, hips=(-.06, -.21, .07), hrot=(-48, 6, -4), spine=(-15, 5, -1), chest=(-21, 5, -2), head=(76, 0, 0)),
            K(32, hips=(-.02, -.19, .08), hrot=(-4, 6, -2), head=(36, 0, 0)),
            K(33, spine=(-17, 4, 0), chest=(-23, 4, 0)),
            K(36, hips=(0, -.17, .09), hrot=(80, 6, 0), spine=(-14, 3, 0), chest=(-20, 4, 0), head=(-46, 0, 0)),
            K(38, head=(-70, 0, 0)),
            K(40, hips=(0, -.16, .09), hrot=(176, 6, 0), spine=(-8, 3, 0), chest=(-12, 4, 0)),
            K(41, head=(68, 0, 0)),
            K(44, hips=(0, -.17, .09), hrot=(256, 6, 0), spine=(0, 4, 0), chest=(0, 4, 0), head=(76, 0, 0)),
            K(48, hips=(.01, -.19, .1), hrot=(306, 8, 2), spine=(6, 5, 1), chest=(8, 6, 2), head=(40, 0, 0)),
            K(55, hips=(.05, -.23, .12), hrot=(326, 11, 3), spine=(9, 7, 2), chest=(13, 9, 3), head=(12, -4, 0)),
            K(66, hips=(.06, -.24, .13), hrot=(330, 12, 3), spine=(9, 8, 2), chest=(13, 10, 3), head=(6, -6, 0), hf=1),
            K(84, hips=(.02, -.15, .08), hrot=(352, 7, 1), spine=(2, 4, 0), chest=(3, 4, 0), head=(2, -2, 0), hf=.15),
            K(110, guard=True, hrot=(360, 0, 0)),
        ],
        arma=[
            (10, (-.45, -.26, .46), polar(-36, 8)),
            (20, (-.54, -.22, .32), polar(-58, 4)),
            (28, (-.55, -.22, .3), polar(-64, 3)),
            (34, (-.55, -.22, .34), polar(-68, 0)),
            (38, (-.48, -.24, .52), polar(-56, -1)),
            (42, (-.34, -.24, .7), polar(-36, -2)),
            (46, (-.24, -.26, .78), polar(-18, -3)),
            (52, (-.16, -.32, .78), polar(-14, -6)),
            (66, (-.18, -.44, .7), polar(-22, -10)),
            (86, (-.14, -.56, .6), polar(-10, 35)),
            (98, (-.12, -.6, .56), (0, .9, .44)),
        ],
        pasos=[
            ("Right", 3, 17, *GIRO_BASE["Right"], .08),
            ("Left", 8, 20, *GIRO_BASE["Left"], .05),
            orbita("Left", 29, 36, 100, .04),
            orbita("Right", 31, 39, 180, .12),
            orbita("Left", 37, 44, 270, .07),
            orbita("Right", 42, 50, 360, .1),
            orbita("Left", 48, 56, 360, .03),
            ("Right", 72, 86, 0, 0, 360, .09),
            ("Left", 85, 98, 0, 0, 360, .07),
        ])


def remate_hacha(o):
    return golpe(
        o, 96, dict(windup=0, release=28, recover=39), corte=(26, 46), unico=True,
        base=APOYO, guard=GUARDIA, planta=PLANTA, gira_izq=True,
        cuerpo=[
            K(10, hips=(-.1, -.12, .08), hrot=(-34, 0, -3), spine=(-13, -2, -2), chest=(-21, -5, -3), head=(36, 2, 0), lfp=0),
            K(22, hips=(-.12, -.11, -.02), hrot=(-38, -2, -4)),
            K(25, spine=(-15, -5, -2), chest=(-23, -10, -3), head=(48, 4, 0)),
            K(28, rfp=0),
            K(32, hips=(-.01, -.22, .24), hrot=(2, 8, 0)),
            K(33, head=(8, -4, 0)),
            K(35, spine=(4, 11, 1), chest=(6, 14, 2)),
            K(38, rfp=30),
            K(39, hips=(.08, -.33, .48), hrot=(26, 15, 3)),
            K(41, spine=(12, 17, 3), chest=(20, 23, 4), head=(-28, -12, 0)),
            K(48, hips=(.09, -.36, .5), hrot=(30, 17, 3), spine=(13, 19, 3), chest=(22, 25, 4), head=(-32, -14, 0)),
            K(60, hips=(.07, -.32, .42), hrot=(22, 14, 2), spine=(9, 15, 2), chest=(14, 19, 3), head=(-22, -10, 0), rfp=18),
            K(76, hips=(0, -.16, .1), hrot=(-4, 7, 0), spine=(0, 5, 0), chest=(-2, 6, 0), head=(4, -2, 0), rfp=0),
            fin(96),
        ],
        arma=[
            (9, (-.42, .02, .5), (-.6, .78, .1)),
            (19, (-.46, .24, .22), (-.48, .62, -.6)),
            (26, (-.46, .3, .1), (-.46, .42, -.78)),
            (29, (-.45, .3, .14), (-.45, .58, -.68)),
            (32, (-.3, .16, .66), (-.42, .82, .4)),
            (34, (-.1, -.08, .82), (-.1, .45, .89)),
            (36, (.06, -.36, .76), (.28, -.1, .95)),
            (39, (.2, -.6, .54), (.6, -.5, .6)),
            (46, (.22, -.64, .5), (.62, -.58, .5)),
            (60, (.14, -.66, .5), (.5, -.55, .66)),
            (76, (-.08, -.64, .56), (-.2, .35, .92)),
        ],
        pasos=[
            ("Right", 6, 18, -.1, .24, -26, .03),
            ("Left", 28, 38, .1, .78, 10, .13),
            volver("Left", 60, 74, .09),
            volver("Right", 72, 86, .08),
        ])


def gancho_hacha(o):
    return golpe(
        o, 112, dict(windup=0, release=32, recover=45), corte=(32, 52), unico=True,
        base=APOYO, guard=GUARDIA, planta=PLANTA, gira_izq=True,
        cuerpo=[
            K(8, hips=(-.02, -.34, .2), hrot=(-4, 24, 0), spine=(0, 17, 0), chest=(0, 21, 0), head=(2, -14, 0)),
            K(18, hips=(-.09, -.36, .09), hrot=(-30, 18, -3), rfp=8),
            K(22, spine=(-10, 15, -2), chest=(-15, 17, -2), head=(36, -14, 0)),
            K(30, hips=(-.11, -.38, .05), hrot=(-38, 17, -4), spine=(-13, 14, -3), chest=(-19, 16, -3), head=(50, -12, 0)),
            K(32, rfp=0),
            K(37, hips=(-.02, -.24, .24), hrot=(-6, 10, 0)),
            K(39, spine=(-2, 6, 0), chest=(-2, 5, 0), head=(6, -6, 0)),
            K(42, rfp=36),
            K(43, hips=(.04, -.06, .4), hrot=(14, -3, 1)),
            K(45, spine=(4, -8, 1), chest=(8, -13, 2), head=(-12, 8, 0)),
            K(53, hips=(.04, -.04, .42), hrot=(17, -5, 1), spine=(5, -10, 1), chest=(10, -16, 2), head=(-14, 12, 0), rfp=42),
            K(64, hips=(.03, -.1, .36), hrot=(10, -1, 0), spine=(3, -5, 0), chest=(6, -9, 1), head=(-8, 6, 0), rfp=26),
            K(82, hips=(0, -.16, .12), hrot=(-6, 7, 0), spine=(-1, 4, 0), chest=(-2, 4, 0), head=(6, -4, 0), rfp=0),
            fin(112),
        ],
        arma=[
            (8, (-.28, -.56, .34), (-.08, -.56, .82), (0, -.8, -.55)),
            (17, (-.46, -.64, .24), (-.6, -.55, .5)),
            (25, (-.52, -.64, .1), (-.55, -.42, -.72)),
            (32, (-.5, -.66, .05), (-.36, -.4, -.84)),
            (35, (-.54, -.68, .22), (-.6, -.7, -.38)),
            (38, (-.36, -.62, .64), (-.3, -.72, .62)),
            (41, (-.18, -.32, .8), (-.06, -.02, 1.0)),
            (43, (-.1, .06, .74), (0, .68, .73)),
            (45, (-.08, .38, .52), (0, .98, .2)),
            (52, (-.08, .47, .36), (0, .92, -.4)),
            (64, (-.1, .4, .42), (-.04, .97, -.22)),
            (80, (-.12, -.08, .68), (-.18, .95, .25)),
            (96, (-.12, -.56, .55), (-.48, .72, .5)),
        ],
        pasos=[
            ("Right", 6, 18, -.1, -.24, -40, .03),
            volver("Left", 72, 88, .09),
            volver("Right", 87, 99, .03),
        ])


def pomo_hacha(o):
    abajo = (0, -1, 0)
    return golpe(
        o, 84, dict(windup=0, release=24, recover=31),
        base=APOYO, guard=GUARDIA, planta=PLANTA, gira_izq=True,
        cuerpo=[
            K(8, hips=(.02, -.15, .02), hrot=(4, 6, 0), spine=(0, 3, 0), chest=(0, 3, 0), head=(0, -2, 0), rfp=4),
            K(17, hips=(-.09, -.17, -.09), hrot=(-30, 4, -2)),
            K(19, spine=(-11, 0, -2), chest=(-18, -3, -2), head=(42, 0, 0), rfp=0),
            K(24, hips=(-.1, -.18, -.11), hrot=(-32, 3, -2), spine=(-12, -1, -2), chest=(-19, -4, -2), head=(46, 0, 0)),
            K(27, hips=(.02, -.22, .22), hrot=(2, 11, 0)),
            K(29, spine=(4, 11, 0), chest=(8, 13, 0), head=(-10, -8, 0), rfp=28),
            K(31, hips=(.07, -.27, .46), hrot=(20, 15, 0), spine=(9, 15, 0), chest=(16, 17, 0), head=(-24, -14, 0), lfp=0),
            K(37, hips=(.08, -.29, .5), hrot=(23, 17, 0), spine=(10, 17, 0), chest=(17, 19, 0), head=(-27, -16, 0), rfp=34),
            K(46, hips=(.06, -.26, .42), hrot=(17, 13, 0), spine=(7, 12, 0), chest=(12, 13, 0), head=(-20, -10, 0), rfp=20),
            K(62, hips=(-.02, -.14, .08), hrot=(-12, 5, 0), spine=(-3, 3, 0), chest=(-6, 3, 0), head=(12, -2, 0), rfp=0),
            fin(84),
        ],
        arma=[
            (6, (.02, -.12, .5), (.72, .62, .3)),
            (12, (-.22, -.02, .48), (.02, .86, -.5)),
            (18, (-.44, -.14, .3), (-.34, .34, -.88), abajo),
            (24, (-.48, -.18, .2), (-.24, .14, -.96), abajo),
            (27, (-.36, -.18, .6), (-.16, .08, -.98), abajo),
            (31, (-.2, -.2, .98), (-.1, .04, -.99), abajo),
            (37, (-.19, -.22, .98), (-.1, .03, -.99), abajo),
            (48, (-.3, -.22, .6), (-.22, .16, -.96), abajo),
            (58, (-.36, -.06, .42), (-.4, .76, -.5)),
            (68, (-.22, -.32, .5), (-.45, .86, .24)),
        ],
        pasos=[
            ("Right", 6, 18, -.09, -.24, -36, .03),
            ("Left", 23, 30, .06, .74, 6, .1),
            volver("Left", 50, 66, .09),
            volver("Right", 66, 78, .03),
        ])


def espera(clip, at):
    return dict(libre=True, hold_of=clip, at=at, dur=80)


def clips_espada(origen):
    """`origen` = {"tajo": fin de 2h-swing-left, "vertical": fin de 2h-heavy-up}."""
    return {
        "2h-light-finish": remate_espada(origen["tajo"]),
        "2h-heavy-rise": ascendente_espada(origen["vertical"]),
        "2h-heavy-rise-hold-loop": espera("2h-heavy-rise", 24),
        "2h-heavy-spin": giro_espada(origen["tajo"]),
        "2h-heavy-spin-hold-loop": espera("2h-heavy-spin", 28),
    }


def clips_hacha(origen):
    """`origen` = {"izquierda", "vertical", "derecha"}: fin de los golpes del hacha que les preceden."""
    return {
        "axe-light-finish": remate_hacha(origen["izquierda"]),
        "axe-heavy-rise": gancho_hacha(origen["vertical"]),
        "axe-heavy-rise-hold-loop": espera("axe-heavy-rise", 32),
        "axe-pommel": pomo_hacha(origen["derecha"]),
        "axe-pommel-hold-loop": espera("axe-pommel", 24),
    }


PREVIOS = {"2h-light-finish": "tajo", "2h-heavy-rise": "vertical", "2h-heavy-spin": "tajo",
           "axe-light-finish": "izquierda", "axe-heavy-rise": "vertical", "axe-pommel": "derecha"}
