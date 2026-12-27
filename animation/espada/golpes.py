"""Golpes de los tres videos del 24-dic: Oberhau, vertical, estocadas al Langort, y los dos juegos de distancia (Nachreisen, Versetzen).

La preparación pasa por la guardia de donde sale el golpe en la referencia, y la pierna que pasa llega con el impacto.
"""
from combo import C, E
from estocadas import ESTOCADAS
from juego import RUEDA, desde, volver
from vaiven import vaiven

LISTO = (-28, 4, 0), (-32, 6, 0)
PIES = {"Left": ((.13, .28), -5), "Right": ((-.15, -.30), -50)}
GUARDIA = (-16, -36, .50), (0, 46)


CLAVES = {}
# hacia qué lado sale cada golpe; los que no están van derecho al rival
LADOS = {"slash-high-right": -.24, "slash-high-left": .24, "rise-right-to-slash": .28, "rise-left-to-slash": -.28}


def golpe(nombre, claves, pasos, impacto, corta, y, delante, lado, corte=None, base=0, inicio=None, **mas):
    """`claves`: (t, cadera, gira_cadera, gira_pecho, puño, hoja, firme, abre)."""
    f = dict(nombre=nombre, suelta=.2, cortes=[corte] if corte else [], marcas={"golpe": impacto}, pies=PIES, pasos=pasos,
             cuerpo=[C(0, (0, 0, .80), *LISTO)] + [C(k[0], k[1], k[2], k[3]) for k in claves],
             espada=[E(0, *GUARDIA, abre=(42, 42))] + [E(k[0], k[4], k[5], firme=k[6], abre=k[7]) for k in claves], **mas)
    if inicio:
        f.update(cuerpo=[inicio["cuerpo"]] + f["cuerpo"][1:], espada=[inicio["espada"]] + f["espada"][1:], pies=inicio["pies"])
    if nombre in LADOS:
        f = vaiven(f, [(impacto - .27, impacto, LADOS[nombre], delante)])
    f = volver(f, corta, y, delante, base=base, lado=lado)
    CLAVES[nombre] = dict(claves=claves, impacto=impacto, corta=corta, y=y, lado=lado, corte=corte, mas=mas)
    return dict(f, impacto=impacto, corta=corta, delante=delante)


def enlace(nombre, de, inicio, desde_t, corre, estira, pasos, delante, espejo=False):
    """El golpe `de` saliendo del final de otro: sus claves desde `desde_t`, corridas `corre` segundos, con el avance multiplicado por `estira`.
    `espejo`: el mismo golpe con el cuerpo al revés, para uno vertical que llega con el otro pie."""
    o, s = CLAVES[de], -1 if espejo else 1
    vuelta = lambda g: (s * g[0], g[1], s * g[2])
    claves = [(t + corre, (s * c[0], c[1] * estira, c[2]), vuelta(gc), vuelta(gp), *r) for t, c, gc, gp, *r in o["claves"] if t >= desde_t - 1e-6]
    corte = o["corte"] and tuple(x + corre for x in o["corte"])
    return golpe(nombre, claves, pasos, o["impacto"] + corre, o["corta"] + corre, o["y"] * estira, delante, o["lado"], corte=corte, inicio=inicio, **o["mas"])


PASE = [("Right", .24, .49, (-.17, 1.24), 8, .16), ("Left", .34, .58, (.19, .28), 50, .0)]


def oberhau(t=0, y=0):
    """Del techo en el hombro derecho, en diagonal, hasta la cadera izquierda."""
    return [
        (.20 + t, (-.04, -.12 + y, .79), (-50, 0, -3), (-80, -4, -6), (-62, 10, .40), (-160, 55), 2, (70, 62)),
        (.32 + t, (-.02, .08 + y, .80), (-42, 4, -2), (-78, -2, -5), (-58, 20, .42), (-178, 28), 2, (84, 72)),
        (.42 + t, (0, .50 + y, .72), (4, 10, 0), (-32, 12, -1), (-30, 28, .56), (-120, 72), 4, (96, 84)),
        (.47 + t, (0, .68 + y, .67), (26, 12, 2), (2, 22, 2), (-4, 10, .66), (-14, 42), 4, (86, 90)),
        (.51 + t, (0, .78 + y, .62), (38, 13, 3), (28, 30, 4), (14, -14, .68), (12, -2), 4, (70, 80)),
        (.56 + t, (0, .82 + y, .59), (48, 12, 3), (52, 32, 6), (36, -36, .60), (38, -30), 4, (56, 64)),
        (.66 + t, (0, .84 + y, .57), (53, 11, 3), (70, 26, 7), (58, -44, .52), (64, -34), 2, (50, 56)),
        (.80 + t, (0, .85 + y, .58), (53, 9, 3), (72, 20, 6), (62, -42, .50), (70, -30), 2, (50, 54)),
    ]


FICHAS = {f["nombre"]: f for f in (
    golpe("slash-high-right", oberhau(), PASE, .51, .80, .85, "Right", 1, corte=(.43, .52)),
    golpe("slash-high-left", [
        (.20, (.03, -.08, .78), (-6, 0, 3), (34, -4, 6), (58, 12, .42), (160, 50), 2, (62, 70)),
        (.32, (.02, .04, .79), (4, 3, 2), (46, -2, 5), (56, 22, .44), (174, 26), 2, (72, 84)),
        (.42, (0, .34, .72), (-14, 10, 0), (8, 12, 1), (28, 28, .58), (110, 72), 4, (84, 96)),
        (.47, (0, .50, .66), (-30, 12, -2), (-14, 22, -2), (2, 10, .68), (12, 42), 4, (82, 92)),
        (.51, (0, .58, .61), (-40, 13, -3), (-38, 30, -4), (-14, -14, .68), (-12, -2), 4, (72, 78)),
        (.56, (0, .62, .58), (-48, 12, -3), (-60, 32, -6), (-38, -34, .60), (-40, -30), 4, (60, 62)),
        (.66, (0, .64, .56), (-52, 11, -3), (-78, 26, -7), (-58, -42, .52), (-66, -34), 2, (56, 52)),
        (.80, (0, .65, .57), (-52, 9, -3), (-80, 20, -6), (-62, -40, .50), (-72, -30), 2, (54, 52)),
    ], [("Left", .24, .49, (.17, 1.14), -5, .15), ("Right", .36, .60, (-.19, .10), -58, .05)], .51, .80, .65, "Left", -1, corte=(.43, .52)),
    # del techo, vertical: el cuerpo entero cae con la hoja
    golpe("slash-down", [
        (.13, (0, -.05, .81), (-32, 1, 0), (-38, -2, 0), (-10, 26, .46), (-10, 86), 2, (92, 92)),
        (.24, (0, -.08, .83), (-32, -2, 0), (-40, -10, 0), (-2, 62, .52), (178, 22), 3, (124, 124)),
        (.36, (0, .12, .84), (-24, 0, 0), (-32, -14, 0), (0, 64, .54), (180, -2), 5, (126, 126)),
        (.45, (0, .52, .76), (4, 8, 0), (-8, 6, 0), (0, 44, .58), (180, 74), 4, (118, 118)),
        (.49, (0, .68, .69), (16, 12, 0), (2, 20, 0), (0, 18, .68), (0, 56), 4, (100, 102)),
        (.53, (0, .78, .63), (24, 14, 0), (8, 34, 0), (0, -6, .70), (0, 4), 4, (80, 86)),
        (.58, (0, .83, .57), (28, 14, 0), (12, 44, 0), (0, -26, .64), (0, -24), 4, (62, 68)),
        (.68, (0, .86, .53), (30, 13, 0), (14, 46, 0), (2, -36, .58), (2, -30), 3, (52, 58)),
        (.86, (0, .86, .55), (30, 11, 0), (14, 38, 0), (2, -38, .56), (2, -28), 3, (50, 54)),
    ], [("Right", .26, .51, (-.17, 1.28), 6, .18), ("Left", .36, .60, (.19, .28), 46, .0)], .53, .86, .86, "Right", 0, corte=(.46, .54)),
    golpe("thrust-low", [
        (.24, (-.02, -.13, .70), (-50, 2, -2), (-88, -2, -4), (-76, -22, .42), (16, 10), 8, (62, 58)),
        (.36, (-.02, .02, .70), (-42, 3, -2), (-80, 0, -4), (-74, -20, .42), (15, 9), 8, (64, 60)),
        (.43, (0, .46, .66), (-2, 10, 0), (-26, 14, 0), (-30, -4, .56), (7, 8), 8, (70, 76)),
        (.48, (0, .74, .62), (22, 14, 0), (10, 24, 2), (0, 6, .70), (0, 8), 14, (76, 94)),
        (.64, (0, .80, .59), (27, 13, 0), (17, 24, 3), (0, 6, .70), (0, 7), 14, (76, 95)),
    ], [("Right", .24, .47, (-.16, 1.30), 6, .13), ("Left", .32, .54, (.18, .28), 50, .0)], .48, .64, .80, "Right", 0, rodar=1.0),
    golpe("thrust-high", [
        (.22, (-.03, -.11, .76), (-48, 1, -2), (-76, -5, -5), (-66, 6, .42), (17, -2), 6, (80, 72)),
        (.35, (-.02, .04, .76), (-42, 2, -2), (-72, -4, -4), (-66, 6, .42), (17, -2), 6, (80, 72)),
        (.43, (0, .48, .70), (-2, 9, 0), (-24, 10, 0), (-28, 8, .56), (8, -3), 8, (80, 80)),
        (.48, (0, .74, .64), (22, 13, 0), (12, 20, 2), (0, 12, .70), (0, -5), 14, (84, 98)),
        (.64, (0, .80, .61), (27, 12, 0), (18, 21, 3), (0, 12, .70), (0, -5), 14, (84, 98)),
    ], [("Right", .24, .47, (-.16, 1.30), 6, .15), ("Left", .32, .54, (.18, .28), 50, .0)], .48, .64, .80, "Right", 0, rodar=1.0),
    # reunión y a fondo (Skallagrim, 6:30): junta el pie de atrás escondido y lanza el de delante
    golpe("thrust-lunge", [
        (.20, (-.01, .10, .69), (-44, 4, -2), (-72, 2, -4), (-74, -16, .42), (16, 7), 8, (66, 60)),
        (.33, (-.01, .24, .66), (-48, 4, -2), (-86, 0, -4), (-78, -12, .43), (18, 6), 8, (70, 64)),
        (.42, (0, .64, .61), (-32, 12, 0), (-30, 18, 0), (-30, 0, .56), (8, 6), 8, (72, 78)),
        (.48, (0, .90, .53), (-18, 17, 0), (12, 28, 3), (0, 8, .70), (0, 5), 14, (76, 94)),
        (.66, (0, .95, .50), (-14, 17, 0), (18, 29, 3), (0, 8, .70), (0, 4), 14, (76, 95)),
    ], [("Right", .05, .26, (-.15, .12), -52, .06), ("Left", .27, .47, (.15, 1.46), -3, .13)], .48, .66, .95, "Left", 0, rodar=1.0),
    # Nachreisen (Distanz, 5:40): deja pasar el golpe con una retirada y entra detrás de él
    golpe("counter-slash", [
        (.12, (0, -.22, .76), (-32, 0, 0), (-40, -4, 0), (-28, -10, .42), (-34, 66), 2, (56, 52)),
        (.26, (-.02, -.60, .74), (-44, -2, -2), (-66, -8, -4), (-52, 6, .38), (-150, 62), 2, (66, 60))]
        + [(a, (x, y, z), *r) for a, (x, y, z), *r in oberhau(.22, -.62)[1:]],
        [("Right", .02, .20, (-.16, -.92), -52, .08), ("Left", .10, .30, (.14, -.34), -5, .06),
         ("Right", .45, .71, (-.17, .62), 8, .17), ("Left", .56, .80, (.19, -.34), 50, .0)], .73, 1.02, .23, "Right", 1, corte=(.65, .74)),
    # Versetzen (6:00): sale de la línea, aparta la hoja contraria y la suya queda apuntando
    golpe("counter-thrust", [
        (.10, (.02, .02, .76), (-34, 4, 0), (-50, 4, -2), (-44, -30, .44), (-24, 40), 3, (46, 46)),
        (.21, (.10, .14, .72), (-14, 6, 2), (6, 8, 3), (22, -6, .56), (24, 50), 4, (62, 66)),
        (.32, (.14, .22, .71), (-6, 6, 2), (30, 6, 4), (44, -6, .46), (-10, 16), 5, (74, 62)),
        (.42, (.13, .56, .67), (4, 10, 0), (20, 16, 2), (24, 2, .56), (-6, 8), 8, (76, 80)),
        (.48, (.10, .84, .62), (20, 14, 0), (8, 24, 0), (0, 8, .70), (-4, 6), 14, (78, 94)),
        (.64, (.09, .90, .59), (24, 13, 0), (12, 25, 1), (0, 8, .70), (-4, 5), 14, (78, 95)),
    ], [("Left", .06, .24, (.36, .50), -12, .07), ("Right", .27, .48, (-.05, 1.44), 2, .13), ("Left", .36, .56, (.32, .44), 46, .0)],
        .48, .64, .90, "Right", 0, rodar=1.0),
)}

# los enlaces: dónde quedaron los pies del golpe anterior, respecto de su cadera
FICHAS.update({f["nombre"]: f for f in (
    enlace("rise-right-to-slash", "slash-high-left", desde(RUEDA, .83, {"Right": ((-.18, .26), 8), "Left": ((.19, -.48), 52)}), .32, -.13, 1.22,
           [("Left", .10, .36, (.17, 1.30), -5, .16), ("Right", .22, .47, (-.19, .26), -58, .0)], "Left"),
    enlace("rise-left-to-slash", "slash-high-right", desde(RUEDA, 1.61, {"Left": ((.19, .36), -8), "Right": ((-.19, -.46), -52)}), .32, -.13, 1.08,
           [("Right", .10, .36, (-.17, 1.32), 8, .16), ("Left", .21, .45, (.19, .36), 50, .0)], "Right"),
    enlace("rise-right-back-to-slash", "slash-down", desde(RUEDA, 2.39, {"Right": ((-.18, .42), 8), "Left": ((.19, -.30), 52)}), .24, -.06, 1.14,
           [("Left", .16, .45, (.17, 1.42), -6, .18), ("Right", .30, .54, (-.19, .42), -46, .0)], "Left", espejo=True),
    enlace("thrust-right-to-lunge", "thrust-lunge", desde(ESTOCADAS, .74, {"Left": ((.15, .41), -4), "Right": ((-.17, -.59), -55)}), .20, .04, 1.08,
           [("Right", .07, .30, (-.15, .20), -52, .06), ("Left", .31, .51, (.15, 1.56), -3, .13)], "Left"),
)})


def entrando(nombre, de, corre, avances, pasos, delante):
    """El golpe `de` con un paso antes, para volver a entrar después de retroceder. `avances`: dónde va la cadera en cada clave del original."""
    o = CLAVES[de]
    claves = [(t + corre, (x, y, z), *r) for (t, (x, _, z), *r), y in zip(o["claves"], avances, strict=True)]
    corte = o["corte"] and tuple(x + corre for x in o["corte"])
    return golpe(nombre, claves, pasos, o["impacto"] + corre, o["corta"] + corre, avances[-1], delante, o["lado"], corte=corte, **o["mas"])


FICHAS.update({f["nombre"]: f for f in (
    entrando("thrust-lunge-pass", "thrust-lunge", .10, (.52, .86, 1.30, 1.58, 1.65),
             [("Right", .05, .28, (-.16, .82), -40, .09), ("Left", .33, .57, (.15, 2.16), -3, .14)], "Left"),
    entrando("slash-down-pass", "slash-down", .12, (.22, .50, .82, 1.18, 1.34, 1.44, 1.49, 1.53, 1.53),
             [("Left", .04, .26, (.17, .95), -5, .09), ("Right", .34, .63, (-.17, 1.95), 6, .18), ("Left", .50, .72, (.19, .95), 46, .0)], "Right"),
)})
