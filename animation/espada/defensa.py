"""Defensa con espada larga: cuatro bloqueos con su sacudida, la parada y el rebote. Los bloqueos siguen el formato de las posturas."""
from combo import C, E
from posturas import GUARDIA, LISTO, PIES, subir

T = .22
B = {
    "left": ((.02, -.04, .73), (-18, 2, 2), (10, 2, 3), (34, -10, .50), (2, 72), (60, 62)),
    "right": ((-.02, -.06, .73), (-38, 2, -2), (-58, 2, -4), (-40, -10, .48), (-2, 72), (62, 60)),
    "up": ((0, -.05, .71), (-28, 0, 0), (-20, -4, 0), (24, 44, .47), (-72, 6), (108, 104)),
    "thrust": ((.02, -.08, .73), (-20, 4, 1), (2, 8, 2), (24, -44, .50), (-24, 30), (48, 48)),
}


def sacudida(lado):
    """El golpe llega: brazos y pecho ceden hacia atrás y vuelven a la misma pose."""
    cad, gc, gp, puno, hoja, abre = B[lado]
    s = {"left": 1, "right": -1, "up": 0, "thrust": .4}[lado]
    firme = dict(firme=5, fija=5, abre=abre)
    quieta = E(0, puno, hoja, **firme)
    golpeada = E(.07, (puno[0] - 9 * s, puno[1] - (15 if lado == "up" else 3), puno[2] - .07), (hoja[0] - 13 * s, hoja[1] - (0 if s else 9)), **firme)
    cede = C(.07, (cad[0] - .02 * s, cad[1] - .05, cad[2] - .035), gc, (gp[0] - 11 * s, gp[1] - (9 if s else -7), gp[2] - 4 * s))
    vuelve = lambda t: dict(quieta, t=t)
    return dict(nombre="block-%s-hit" % lado, dura=.4, suelta=.3, cortes=[], marcas={}, pies=PIES, pasos=[],
                cuerpo=[C(0, cad, gc, gp), cede, C(.30, cad, gc, gp), C(.40, cad, gc, gp)], espada=[quieta, golpeada, vuelve(.30), vuelve(.40)])


FICHAS = {"block-" + n: subir("block-" + n, T, *b) for n, b in B.items()}
FICHAS.update({"block-%s-hit" % n: sacudida(n) for n in B})
FICHAS["parry"] = dict(
    nombre="parry", dura=.75, suelta=.2, cortes=[], marcas={"golpe": .13}, pies=PIES,
    pasos=[("Left", .02, .16, (.17, .46), -5, .05), ("Right", .12, .28, (-.16, -.14), -50, .04), ("Left", .42, .60, (.13, .44), -5, .045)],
    cuerpo=[C(0, (0, 0, .80), *LISTO), C(.05, (-.01, .02, .75), (-36, 4, -1), (-52, 4, -3)), C(.13, (.02, .15, .71), (-10, 7, 2), (14, 10, 4)),
            C(.24, (.03, .18, .70), (0, 6, 2), (36, 8, 5)), C(.44, (.01, .17, .74), (-14, 5, 1), (8, 7, 2)), C(.66, (0, .16, .80), *LISTO), C(.75, (0, .16, .80), *LISTO)],
    espada=[E(0, *GUARDIA, abre=(42, 42)), E(.05, (-40, -26, .46), (-26, 42), abre=(48, 48), firme=2), E(.13, (12, -6, .62), (12, 58), abre=(68, 74), firme=4),
            E(.24, (46, 4, .56), (62, 60), abre=(82, 78), firme=3), E(.44, (16, -20, .50), (24, 54), abre=(54, 52)), E(.66, *GUARDIA, abre=(42, 42)),
            E(.75, *GUARDIA, abre=(42, 42))])
FICHAS["bounce"] = dict(
    nombre="bounce", dura=.80, suelta=.2, cortes=[], marcas={}, pies={"Left": ((.13, .28), -5), "Right": ((-.15, -.30), -50)},
    pasos=[("Right", .10, .32, (-.19, -.62), -55, .06), ("Left", .24, .46, (.15, .02), -5, .05)],
    cuerpo=[C(0, (0, .14, .70), (-14, 10, 0), (12, 18, 2)), C(.08, (0, .06, .74), (-26, 2, -1), (-18, -2, -2)), C(.20, (-.02, -.14, .77), (-42, -4, -3), (-58, -12, -6)),
            C(.36, (-.02, -.28, .76), (-40, -1, -2), (-54, -6, -4)), C(.66, (0, -.28, .80), *LISTO), C(.80, (0, -.28, .80), *LISTO)],
    espada=[E(0, (4, 0, .66), (4, 22), abre=(70, 80), firme=3), E(.08, (-14, 22, .58), (-14, 70), abre=(86, 90), firme=3), E(.20, (-44, 38, .46), (-140, 62), abre=(98, 92), firme=2),
            E(.36, (-46, 16, .42), (-110, 70), abre=(72, 66)), E(.66, *GUARDIA, abre=(42, 42)), E(.80, *GUARDIA, abre=(42, 42))])
