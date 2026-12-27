"""Hacha de doble filo a dos manos. Referencia: Myths of Gallantium (combat-godot/work/referencias/gallantium-paladin-mazmorra, 0:58, 2:39 y 3:00).

Lo que se ve en el video y manda aquí:
- Barridos enormes de lado a lado: el hacha sigue de largo y su final es la preparación del siguiente.
- Base muy abierta y cadera baja; el pecho gira mucho más que la cadera y arrastra los brazos.
- El remate vertical salta y clava el hacha en el suelo.
- El molino: erguido, brazos estirados, vuelta tras vuelta.

La mano derecha va arriba en el mango y la izquierda `MANOS` metros más abajo. Rumbo positivo = izquierda.
"""
import math

from una_mano import K as clave

ARMA, MANOS = "greataxe", .30
NADA = (90, 0, .8)
PIES = {"Left": ((.24, .30), 6), "Right": ((-.27, -.30), -58)}
FICHAS = {}


def K(t, cadera, gira_cadera, gira_pecho, mano, hoja, mira=0):
    return clave(t, cadera, gira_cadera, gira_pecho, mano, hoja, NADA, mira)


def fin(k, t, **cambia):
    return dict(k, t=t, **cambia)


def guardia(t, y=0, vuelta=0, baja=0.0):
    return K(t, (0, y, .76 - baja), (-30 + vuelta, 5, 0), (-40 + vuelta, 12, -2), (4, -44, .46), (-62, 24))


def ficha(nombre, dura, claves, **mas):
    FICHAS[nombre] = dict(dict(nombre=nombre, dura=dura, cortes=[], claves=claves, pies=PIES, pasos=[], y=0, manos=MANOS, manos_en=("Left", "Right"), estira=.10, suelta=.3, alisa_giro=5), **mas)


def golpe(nombre, claves, pasos, corte, y, vuelve, dura, vuelta=0, inicio=None, pies=PIES, salto=.06, **mas):
    """`vuelve`: cuándo deja la pose final; los pies vuelven a la guardia uno después del otro."""
    donde = dict(pies)
    for l, _, _, q, yaw, *_ in pasos:
        donde[l] = (q, yaw)
    casa = {l: ((PIES[l][0][0], y + PIES[l][0][1]), PIES[l][1] + vuelta) for l in PIES}
    lejos = sorted(PIES, key=lambda l: -((donde[l][0][0] - casa[l][0][0]) ** 2 + (donde[l][0][1] - casa[l][0][1]) ** 2))
    medio = (dura - vuelve) * .42
    vuelta_pies = [(l, vuelve + i * medio, vuelve + (i + 1) * medio, *casa[l], salto) for i, l in enumerate(lejos)]
    ficha(nombre, dura, [inicio or guardia(0)] + claves + [guardia(vuelve + (dura - vuelve) * .66, y, vuelta, .03), guardia(dura, y, vuelta)],
          cortes=[corte], corte=corte, pies=pies, pasos=pasos + vuelta_pies, y=y, vuelve=vuelve, **mas)


def respecto(k, y, vuelta=0):
    c, gc, gp = k["cadera"], k["gira_cadera"], k["gira_pecho"]
    return dict(k, t=0, cadera=(c[0], c[1] - y, c[2]), gira_cadera=(gc[0] - vuelta, *gc[1:]), gira_pecho=(gp[0] - vuelta, *gp[1:]))


# 1. Barrido de derecha a izquierda, entrando con el pie derecho
IZQ = K(.52, (.02, .74, .60), (44, 10, 3), (78, 14, 8), (34, -10, .52), (104, 4))
golpe("sweep-left", [
    K(.14, (-.02, -.06, .66), (-54, 8, 0), (-86, 12, -6), (-24, -34, .46), (-100, 10)),
    K(.28, (-.03, -.08, .62), (-64, 10, 0), (-112, 14, -9), (-34, -20, .48), (-138, 12)),
    K(.33, (-.02, .14, .60), (-40, 12, 0), (-78, 16, -6), (-34, -16, .52), (-118, 4)),
    K(.38, (0, .40, .58), (-4, 14, 0), (-22, 20, -1), (-20, -14, .58), (-64, -4)),
    K(.43, (.01, .60, .58), (24, 12, 2), (34, 18, 5), (6, -12, .60), (14, -4)),
    IZQ, fin(IZQ, .72, gira_pecho=(88, 12, 10), hoja=(116, 8), cadera=(.02, .78, .59)),
], [("Right", .24, .42, (-.24, .98), 10, .12), ("Left", .40, .54, (.26, .22), 58, .02)], (.33, .50), .80, .72, 1.18)

# 2. El revés: el hacha que quedó a la izquierda vuelve barriendo hacia la derecha
PIES_1 = {"Right": ((-.24, .18), 10), "Left": ((.26, -.58), 58)}
DER = K(.48, (-.02, .78, .58), (-46, 10, -3), (-84, 14, -9), (-36, -8, .54), (-100, 6))
golpe("sweep-right", [
    K(.12, (.03, .02, .60), (54, 10, 3), (104, 14, 10), (34, -14, .48), (128, 12)),
    K(.24, (.03, .04, .58), (58, 11, 4), (114, 14, 11), (34, -14, .47), (138, 14)),
    K(.29, (.02, .24, .57), (36, 13, 2), (76, 18, 7), (34, -14, .50), (112, 4)),
    K(.34, (0, .46, .56), (2, 14, 0), (18, 20, 1), (18, -14, .58), (54, -4)),
    K(.39, (-.01, .64, .56), (-24, 12, -2), (-38, 18, -5), (-8, -10, .60), (-18, -4)),
    DER, fin(DER, .70, gira_pecho=(-94, 12, -10), hoja=(-116, 10), cadera=(-.02, .82, .57)),
], [("Left", .20, .38, (.24, 1.06), -8, .12), ("Right", .36, .50, (-.26, .24), -62, .02)], (.29, .46), .84, .70, 1.16,
    inicio=respecto(IZQ, .80), pies=PIES_1)

# 3. Tajo vertical: carga por encima de la cabeza y parte el suelo
PIES_2 = {"Left": ((.24, .22), -8), "Right": ((-.26, -.60), -62)}
SUELO = K(.52, (0, .98, .44), (6, 22, 0), (8, 58, 0), (0, -36, .60), (0, -12))
golpe("chop", [
    K(.12, (0, .04, .60), (-50, 6, 0), (-78, 6, -6), (-30, 2, .46), (-120, 40)),
    K(.24, (0, .20, .88), (-24, -8, 0), (-30, -22, -3), (-12, 66, .48), (170, 20)),
    K(.33, (0, .30, .92), (-18, -10, 0), (-20, -28, -2), (-8, 72, .50), (178, -8)),
    K(.39, (0, .54, .84), (-6, 2, 0), (-6, -4, 0), (-4, 54, .56), (180, 64)),
    K(.44, (0, .78, .62), (2, 14, 0), (4, 30, 0), (0, 12, .62), (0, 32)),
    K(.48, (0, .92, .49), (5, 20, 0), (7, 50, 0), (0, -22, .62), (0, -2)),
    SUELO, fin(SUELO, .84, cadera=(0, 1.0, .46), gira_pecho=(9, 55, 0)),
], [("Right", .16, .42, (-.28, 1.28), 6, .24), ("Left", .30, .46, (.30, .52), 40, .02)], (.39, .52), .98, .84, 1.40,
    inicio=respecto(DER, .84), pies=PIES_2)

# Molino: tres vueltas erguido, con el hacha a brazo estirado
VUELTA, GIROS, ENTRA = .40, 3, .34


def molino():
    claves = [K(.14, (0, .02, .62), (-54, 8, 0), (-96, 12, -6), (-34, -16, .48), (-112, 8)),
              K(.26, (0, .06, .60), (-64, 8, 0), (-116, 12, -8), (-36, -14, .50), (-132, 6))]
    pasos, anda = [], .30
    for i in range(GIROS * 4 + 1):
        g, t = 90 * i, ENTRA + VUELTA * i / 4
        claves.append(K(t, (0, .20 + anda * i / 4, .80), (g - 50, 6, 0), (g - 84, 8, -6), (-14, -12, .60), (-22 if i else -70, -3)))
    # pasitos en el lugar: cada cuarto de vuelta se acomoda un pie y después el otro, siempre a los lados de la cadera
    pasos.append(("Right", .16, ENTRA - .01, (-.22, .02), -30, .06))
    for i in range(GIROS * 4):
        for l, lado, k in (("Left", 1, 0), ("Right", -1, .5)):
            t, a = ENTRA + VUELTA * (i + k) / 4, 90 * (i + k + 1.1) - 50
            r, y = math.radians(a), .20 + anda * (i + k + 1) / 4
            pasos.append((l, t, t + VUELTA / 8 - .002, (lado * .21 * math.cos(r), y - lado * .21 * math.sin(r)), a + lado * 12, .045))
    fin_t, y = ENTRA + VUELTA * GIROS, .20 + anda * GIROS
    g = 360 * GIROS
    queda = K(fin_t + .14, (0, y + .14, .60), (g + 36, 10, 3), (g + 70, 14, 8), (30, -10, .56), (96, 2))
    claves += [queda, fin(queda, fin_t + .40, gira_pecho=(g + 80, 12, 10), hoja=(108, 6))]
    pasos += [("Left", fin_t, fin_t + .12, (.26, y - .10), g + 50, .06), ("Right", fin_t + .02, fin_t + .16, (-.24, y + .46), g + 10, .08)]
    golpe("whirl", claves, pasos, (ENTRA - .04, fin_t + .08), y + .14, fin_t + .40, fin_t + .92, vuelta=g, inicio=respecto(DER, .84), pies=PIES_2,
          golpes=[round(ENTRA + VUELTA * v, 3) for v in range(1, GIROS)])


molino()

# Pesado: salta con el hacha a la espalda y cae con todo el cuerpo detrás
PARTE = K(.66, (0, 1.62, .42), (0, 22, 0), (2, 58, 0), (0, -38, .60), (0, -14))
golpe("leap-slam", [
    K(.12, (0, -.04, .50), (-34, 18, 0), (-58, 32, -6), (-26, -30, .46), (-124, 6)),
    K(.24, (0, .30, .98), (-14, -10, 0), (-20, -22, 0), (-10, 60, .48), (176, 10)),
    K(.38, (0, .86, 1.34), (-6, -18, 0), (-6, -36, 0), (-6, 74, .50), (180, -18)),
    K(.47, (0, 1.16, 1.36), (-3, -18, 0), (-3, -40, 0), (-6, 76, .50), (180, -26)),
    K(.54, (0, 1.42, 1.06), (0, 2, 0), (0, -6, 0), (-3, 56, .56), (180, 64)),
    K(.60, (0, 1.56, .68), (0, 16, 0), (1, 36, 0), (0, 6, .62), (0, 22)),
    PARTE, fin(PARTE, 1.02, cadera=(0, 1.64, .44), gira_pecho=(4, 54, 0)),
], [("Right", .16, .61, (-.40, 1.86), -24, .3, [(.26, (-.22, .60), 0, .30, 24), (.42, (-.24, 1.40), 0, .84, -4), (.52, (-.32, 1.74), -12, .66, 0)]),
    ("Left", .14, .625, (.40, 1.70), 24, .3, [(.26, (.22, .16), 8, .36, 58), (.42, (.26, .60), 14, .74, 70), (.52, (.34, 1.14), 20, .60, 54)])], (.52, .66), 1.66, 1.02, 1.62)

# Segundo pesado: arranca el hacha del suelo y la sube de abajo a la derecha hasta arriba a la izquierda
PIES_3 = {"Right": ((-.40, .20), -24), "Left": ((.40, .04), 24)}
ALTO = K(.54, (.02, .70, .98), (38, -8, 2), (60, -20, 6), (22, 52, .54), (64, 66))
golpe("rise", [
    K(.14, (0, .02, .50), (-38, 18, 0), (-70, 34, -8), (-32, -44, .48), (-112, -20)),
    K(.29, (-.02, .04, .48), (-52, 18, 0), (-96, 36, -10), (-38, -44, .48), (-142, -18)),
    K(.35, (-.01, .24, .54), (-28, 16, 0), (-60, 32, -6), (-34, -40, .54), (-112, -30)),
    K(.41, (0, .46, .68), (2, 6, 0), (-8, 14, 0), (-16, -26, .60), (-50, -28)),
    K(.47, (.01, .62, .88), (24, -4, 2), (36, -8, 4), (6, 18, .60), (12, 22)),
    ALTO, fin(ALTO, .72, gira_pecho=(68, -22, 8), hoja=(80, 72)),
], [("Right", .24, .46, (-.24, 1.0), 8, .14), ("Left", .42, .58, (.24, .36), 52, .02)], (.35, .52), .80, .72, 1.24, inicio=respecto(PARTE, 1.66), pies=PIES_3)


# ---- En el aire
def aire(nombre, claves, izquierda, derecha, corte, dura, **mas):
    ficha(nombre, dura, claves, cortes=[corte], corte=corte, aire={"Left": izquierda, "Right": derecha}, **mas)


CAE = K(0, (0, 0, .92), (-20, 4, 0), (-28, 8, 0), (0, -30, .46), (-60, 34))
IZQ_AIRE, DER_AIRE = (0, (.14, .16, -.62), -4, 30), (0, (-.16, -.20, -.66), -24, 56)
CRUZA = K(.36, (0, 0, .90), (30, 8, 2), (62, 16, 6), (28, -14, .56), (90, -4))
aire("air-sweep", [
    CAE, K(.12, (0, 0, .96), (-44, 6, 0), (-86, 10, -6), (-32, -8, .48), (-116, 14)),
    K(.19, (0, 0, .97), (-50, 6, 0), (-98, 10, -8), (-34, -8, .50), (-128, 14)),
    K(.25, (0, 0, .95), (-14, 10, 0), (-32, 16, -2), (-22, -10, .58), (-70, 0)),
    K(.31, (0, 0, .92), (14, 10, 0), (28, 18, 3), (6, -12, .60), (10, -4)), CRUZA, fin(CRUZA, .52, gira_pecho=(72, 14, 8)), dict(CAE, t=.76)],
    [IZQ_AIRE, (.18, (.18, -.10, -.50), 0, 50), (.36, (.40, .20, -.44), 40, 24), (.52, (.40, .22, -.46), 40, 24), (.76, *IZQ_AIRE[1:])],
    [DER_AIRE, (.18, (-.16, .10, -.56), 0, 30), (.36, (-.36, -.24, -.52), -40, 50), (.52, (-.36, -.24, -.54), -40, 50), (.76, *DER_AIRE[1:])], (.23, .37), .76)

CLAVA = K(.42, (0, 0, .84), (0, 22, 0), (2, 52, 0), (0, -34, .60), (0, -18))
aire("air-slam", [
    CAE, K(.12, (0, 0, 1.0), (-10, -12, 0), (-16, -26, 0), (-8, 62, .48), (176, 6)),
    K(.24, (0, 0, 1.04), (-4, -18, 0), (-4, -38, 0), (-6, 76, .50), (180, -24)),
    K(.31, (0, 0, .98), (0, -4, 0), (0, -8, 0), (-3, 58, .56), (180, 62)), K(.37, (0, 0, .90), (0, 12, 0), (1, 30, 0), (0, 10, .62), (0, 26)),
    CLAVA, fin(CLAVA, .56), K(.64, (0, 0, .46), (2, 24, 0), (4, 58, 0), (0, -38, .60), (0, -14)), K(.92, (0, 0, .48), (2, 22, 0), (4, 54, 0), (0, -38, .59), (0, -13)),
    guardia(1.30)],
    [IZQ_AIRE, (.24, (.18, -.24, -.46), 0, 66), (.42, (.36, .16, -.40), 30, 24), (.56, (.38, .14, -.56), 30, 10), (.64, (.42, .16, -.32), 30, -10), (.92, (.42, .16, -.34), 30, -10),
     (1.30, (.24, .28, -.66), 8, -6)],
    [DER_AIRE, (.24, (-.18, -.30, -.44), 0, 68), (.42, (-.36, .10, -.42), -30, 24), (.56, (-.38, .06, -.58), -30, 10), (.64, (-.42, .10, -.34), -30, -6), (.92, (-.42, .10, -.36), -30, -6),
     (1.30, (-.26, -.24, -.64), -46, -6)],
    (.30, .56), 1.30)

# ---- Guardia y defensa
CICLO = 1.10


def respira(t, u):
    k = guardia(t, baja=.03 * u)
    return dict(k, gira_pecho=(-40 - 3 * u, 12 + 4 * u, -2), mano=(4, -44 - 3 * u, .46), hoja=(-62 - 3 * u, 24 - 4 * u))


ficha("guard-loop", 3 * CICLO, [respira(CICLO * i / 2, i % 2) for i in range(7)], ciclo=(CICLO, 2 * CICLO))
CUBRE = K(.12, (0, -.04, .66), (-22, 6, 0), (-22, 4, 0), (-20, 6, .48), (76, 24))
ficha("block", .24, [guardia(0), K(.06, (0, -.02, .70), (-26, 6, 0), (-32, 8, -1), (-12, -18, .47), (10, 58)), CUBRE, fin(CUBRE, .24)])
CEDE = K(.06, (0, -.14, .58), (-28, -2, 0), (-34, -12, -4), (-20, 14, .40), (80, 34))
ficha("block-hit", .40, [fin(CUBRE, 0), CEDE, fin(CUBRE, .30), fin(CUBRE, .40)])
APARTA = K(.13, (0, .20, .62), (8, 8, 0), (30, 6, 5), (16, 20, .56), (70, 40))
golpe("parry", [K(.05, (0, .02, .64), (-36, 8, 0), (-54, 12, -4), (-26, -10, .48), (-60, 30)), APARTA, fin(APARTA, .32, gira_pecho=(38, 4, 7))],
      [("Left", .02, .12, (.24, .52), 0, .05)], (.05, .14), .20, .32, .74)
REBOTA = K(.11, (0, -.28, .74), (-40, -10, -4), (-66, -26, -9), (-20, 46, .50), (-120, 60))
golpe("bounce", [REBOTA, fin(REBOTA, .30, cadera=(0, -.38, .68), gira_pecho=(-72, -22, -10))],
      [("Right", .02, .17, (-.27, -.82), -62, .08), ("Left", .11, .28, (.22, -.10), 0, .06)], (0, .01), -.40, .30, .80,
      inicio=K(0, (0, .10, .62), (0, 12, 0), (6, 20, 0), (0, 0, .58), (0, 20)))
