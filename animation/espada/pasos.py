"""Los pasos de la guardia: moverse sin dejar de amenazar. Brazos y espada son los de la guardia aprobada; aquí se mueven pies, cadera y pecho.

Para moverse en guardia está `guardia.py`. Sueltos (`step-…`): salen de la guardia y vuelven a ella. Los de esquiva siguen el frenado que usa el juego.
"""
import numpy as np

from combo import C

GUARDIA = {"Left": ((.13, .28), -5), "Right": ((-.15, -.30), -50)}
LISTO = dict(cadera=(0, 0, .80), gira_cadera=(-28, 4, 0), gira_pecho=(-32, 6, 0))


def K(t, cadera, gc=None, gp=None):
    return C(t, cadera, gc or LISTO["gira_cadera"], gp or LISTO["gira_pecho"])


def esquiva(nombre, rumbo, lejos=1.7, dura=.60):
    """Un salto rasante sin perder la guardia. El cuerpo sigue el frenado del juego (recorrido 2u - u²) y no lleva desplazamiento propio."""
    r = np.radians(rumbo)
    d = np.array([np.sin(r), np.cos(r)])
    lado = {90: "Left", -90: "Right", 0: "Left", 180: "Right"}[rumbo]
    otro = "Right" if lado == "Left" else "Left"
    llega = lambda l: tuple(np.array(GUARDIA[l][0]) + d * lejos)
    pasos = [(lado, .0, .30, llega(lado), GUARDIA[lado][1], .09, "salta"), (otro, .03, .44, llega(otro), GUARDIA[otro][1], .12, "salta")]
    cuerpo = []
    for u in np.linspace(0, 1, 13):
        x, y = d * lejos * (2 * u - u * u)
        hunde = .115 * np.sin(np.pi * min(1, u * 1.05)) ** .8
        e = np.sin(np.pi * u)
        frente, izq = d[1], d[0]
        cuerpo.append(C(u * dura, (x, y, .80 - hunde), (-28 - 8 * e * izq, 4 + 7 * e * frente, -9 * izq * e * (1 - 2 * u * .8)),
                        (-32 - 10 * e * izq, 6 + 12 * e * frente, -13 * izq * e * (1 - 2 * u * .8))))
    return dict(nombre=nombre, dura=dura, cortes=[], marcas={}, brazos=True, quieto=True, pies=GUARDIA, pasos=pasos, cuerpo=cuerpo, espada=[])


def suelto(nombre, dura, pasos, cuerpo):
    return dict(nombre=nombre, dura=dura, cortes=[], marcas={}, brazos=True, pies=GUARDIA, pasos=pasos, cuerpo=cuerpo, espada=[])


def en(l, x, y):
    return (GUARDIA[l][0][0] + x, GUARDIA[l][0][1] + y)


def avance(nombre, s, lejos):
    """Avance (s=1) o retirada (s=-1): el pie del lado al que se va sale primero y el otro lo sigue. La cabeza no sube."""
    a, b = ("Left", "Right") if s > 0 else ("Right", "Left")
    y = s * lejos
    return suelto(nombre, .84, [(a, .10, .33, en(a, 0, y), GUARDIA[a][1], .055), (b, .32, .56, en(b, 0, y), GUARDIA[b][1], .05)], [
        K(0, (0, 0, .80)), K(.10, (0, -.03 * s, .755), (-29, 4, 0), (-33, 6, 0)), K(.24, (0, y * .42, .735), (-31, 6 * s, 0), (-34, 6 + 4 * s, 0)),
        K(.36, (0, y * .78, .735), (-29, 4 + 2 * s, 0), (-32, 6 + 3 * s, 0)), K(.56, (0, y, .75)), K(.84, (0, y, .80))])


def pase(nombre, s):
    """Dos pases: la cadera lleva la pierna y al llegar está cuadrada con ella. Termina en la guardia de partida."""
    y1, y2 = s * .84, s * 1.68
    if s > 0:
        pasos = [("Right", .10, .44, (-.17, y1 + .30), -8, .10), ("Left", .24, .48, GUARDIA["Left"][0], 42, .0),
                 ("Left", .58, .92, en("Left", 0, y2), -5, .10), ("Right", .74, .98, en("Right", 0, y2), -50, .0)]
        a, b = (14, 6, 0), (-10, 8, 0)
        # el pie que se queda cede hasta donde lo lleva la cadera
        pasos[3] = ("Right", .92, 1.14, en("Right", 0, y2), -50, .05)
    else:
        pasos = [("Left", .10, .44, (.17, y1 - .34), 45, .09), ("Right", .30, .50, GUARDIA["Right"][0], -10, .0),
                 ("Right", .58, .92, en("Right", 0, y2), -50, .09), ("Left", .86, 1.10, en("Left", 0, y2), -5, .05)]
        a, b = (12, 2, 0), (-12, 4, 0)
    return suelto(nombre, 1.36, pasos, [
        K(0, (0, 0, .80)), K(.10, (0, .05 * s, .75), (-26, 5, 0), (-32, 6, 0)), K(.27, (0, y1 * .48, .725), (-8, 6, 0), (-22, 8, 0)),
        K(.44, (0, y1 * .84, .72), a, b), K(.58, (0, y1 * .98, .725), a, b), K(.75, (0, y1 + s * .46, .725), (-8, 6, 0), (-22, 8, 0)),
        K(.92, (0, y2 - s * .16, .72), (-26, 5, 0), (-32, 7, 0)), K(1.12, (0, y2, .75)), K(1.36, (0, y2, .80))])


def reunion(nombre, s):
    """Junta el pie de atrás sin levantar la cabeza y lanza el otro: cubre mucho y se puede arrepentir a mitad."""
    a, b = ("Right", "Left") if s > 0 else ("Left", "Right")
    junto = en("Right", .02, .42) if s > 0 else en("Left", -.02, -.42)
    y = 1.05 * s
    return suelto(nombre, 1.10, [(a, .08, .32, junto, GUARDIA[a][1], .07), (b, .38, .64, en(b, 0, y), GUARDIA[b][1], .10),
                                 (a, .58, .84, en(a, 0, y), GUARDIA[a][1], .06)], [
        K(0, (0, 0, .80)), K(.10, (0, .05 * s, .755)), K(.32, (0, .16 * s, .72), (-32, 7, 0), (-36, 9, 0)), K(.42, (0, .26 * s, .71), (-32, 8, 0), (-36, 10, 0)),
        K(.62, (0, .86 * s, .69), (-22, 7, 0), (-26, 11, 0)), K(.84, (0, y, .73)), K(1.10, (0, y, .80))])


def girado(p, g, centro):
    a = np.radians(g)
    p, o = np.array(p, float), np.array(centro, float)
    # ejes (izquierda, adelante): un giro positivo lleva «adelante» hacia la izquierda
    return tuple(o + np.array([np.cos(a) * p[0] + np.sin(a) * p[1], -np.sin(a) * p[0] + np.cos(a) * p[1]]))


def triangulo(nombre, s, cruza=False):
    """Sale en diagonal hacia `s` (1 izquierda) y pivota para volver a mirar al rival, que está a 1,9 m. Con `cruza` el otro pie pasa primero."""
    g, rival = -(30 if cruza else 22) * s, np.array([0, 1.9])
    # el centro del cuerpo gira alrededor del rival y se acerca un poco
    a = np.radians(g)
    fin = rival + np.array([-np.sin(a), -np.cos(a)]) * 1.75
    pies = {l: (girado(GUARDIA[l][0], g, fin), GUARDIA[l][1] + g) for l in GUARDIA}
    q, o = ("Left", "Right") if s > 0 else ("Right", "Left")
    m = fin * .5
    if cruza:
        paso = girado((-.05 * s, .20 if o == "Left" else .26), g * .4, fin * .75)
        pasos = [(o, .08, .36, paso, GUARDIA[o][1] + g * .3, .11), (q, .32, .62, *pies[q], .11), (o, .62, .90, *pies[o], .07)]
        t1, t2, dura = .36, .68, 1.18
    else:
        pasos = [(q, .08, .36, *pies[q], .10), (o, .32, .64, *pies[o], .09)]
        t1, t2, dura = .32, .62, .94
    gira = lambda k, inc: ((-28 + g * k, 4, -6 * s * inc), (-32 + g * k, 7, -8 * s * inc))
    return suelto(nombre, dura, pasos, [
        K(0, (0, 0, .80)), K(.09, (-.02 * s, 0, .75), *gira(0, .5)), K(t1 * .75, (*(m * .8), .715), *gira(.25, 1)),
        K(t1 + .06, (*(fin * .66), .71), *gira(.6, .7)), K(t2, (*fin, .735), *gira(1, 0)), K(dura, (*fin, .80), *gira(1, 0))])


def giro_en_sitio(nombre, s):
    """Volver la guardia 90° sobre la planta del pie de delante, para el rival que rodea."""
    g = 90 * s
    c = np.array(GUARDIA["Left"][0])
    pies = {l: (girado(np.array(GUARDIA[l][0]) - c, g, c), GUARDIA[l][1] + g) for l in GUARDIA}
    fin = girado(-c, g, c)
    k = lambda u: ((-28 + g * u, 4, 0), (-32 + g * min(1, u * 1.15), 6, 0))
    media = girado(-c, g * .5, c)
    return suelto(nombre, .92, [("Right", .10, .52, *pies["Right"], .08), ("Left", .16, .56, pies["Left"][0], pies["Left"][1], .0)], [
        K(0, (0, 0, .80)), K(.12, (.01, .03, .75), *k(.08)), K(.32, (*media, .73), *k(.5)), K(.54, (*fin, .74), *k(1)), K(.92, (*fin, .80), *k(1))])


def sueltos():
    f = [avance("step-advance", 1, .55), avance("step-retreat", -1, .55), pase("step-pass", 1), pase("step-pass-back", -1), reunion("step-gather", 1),
         reunion("step-gather-back", -1), triangulo("step-triangle-left", 1), triangulo("step-triangle-right", -1), triangulo("step-cross-left", 1, True),
         triangulo("step-cross-right", -1, True), giro_en_sitio("guard-turn-left", 1), giro_en_sitio("guard-turn-right", -1),
         esquiva("step-forward", 0), esquiva("step-back", 180), esquiva("step-left", 90), esquiva("step-right", -90)]
    return {x["nombre"]: x for x in f}


FICHAS = sueltos()
