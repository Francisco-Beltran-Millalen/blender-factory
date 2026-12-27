"""Hacha de una mano. Referencia: Myths of Gallantium (combat-godot/work/referencias/gallantium-paladin-mazmorra).

Copiado cuadro a cuadro del video:
- Ligero 1 (2:40): se agacha de costado con el hacha escondida detrás de la espalda y barre a la izquierda a la altura del hombro; se endereza al pegar.
- Ligero 2 (2:41): el hacha da la vuelta por detrás de la nuca y baja en diagonal a la derecha, en zancada honda.
- Ligero 3 (0:59): desde abajo a la derecha, un gancho corto que sube hacia la izquierda con el cuerpo.
- Pesado (3:30): gira entero sobre sí mismo con el hacha cruzada en el pecho y suelta el revés por encima, hasta abajo a la derecha.
- Clavada (2:44): carga abajo y atrás, el hacha sube como un molinete y el cuerpo entero se dobla detrás de ella hasta el suelo.
- Remolino (1:23): vueltas con el brazo estirado a la altura de la cintura.
El brazo libre siempre va al lado contrario del hacha. Rumbo positivo = izquierda.
"""
import math

from una_mano import K

ARMA, HOJA = "axe", .70
PIES = {"Left": ((.22, .28), 4), "Right": ((-.24, -.28), -56)}
FICHAS = {}


def fin(k, t, **cambia):
    return dict(k, t=t, **cambia)


def guardia(t, y=0, vuelta=0, baja=0.0):
    return K(t, (0, y, .76 - baja), (-28 + vuelta, 5, 0), (-34 + vuelta, 10, -2), (-52, -44, .50), (-36, 38), (44, -16, .66))


def ficha(nombre, dura, claves, **mas):
    FICHAS[nombre] = dict(dict(nombre=nombre, dura=dura, cortes=[], claves=claves, pies=PIES, pasos=[], y=0, estira=.12, alisa_giro=4), **mas)


def golpe(nombre, claves, pasos, corte, y, vuelve, dura, vuelta=0, inicio=None, pies=PIES, salto=.06, **mas):
    """`vuelve`: cuándo deja la pose final; los pies vuelven a la guardia uno después del otro."""
    donde = dict(pies)
    for l, _, _, q, yaw, *_ in pasos:
        donde[l] = (q, yaw)
    casa = {l: ((PIES[l][0][0], y + PIES[l][0][1]), PIES[l][1] + vuelta) for l in PIES}
    lejos = sorted(PIES, key=lambda l: -((donde[l][0][0] - casa[l][0][0]) ** 2 + (donde[l][0][1] - casa[l][0][1]) ** 2))
    medio = (dura - vuelve) * .42
    vuelta_pies = [(l, vuelve + i * medio, vuelve + (i + 1) * medio, *casa[l], salto) for i, l in enumerate(lejos)]
    ficha(nombre, dura, [inicio or guardia(0)] + claves + [guardia(vuelve + (dura - vuelve) * .64, y, vuelta, .03), guardia(dura, y, vuelta)],
          cortes=[corte], corte=corte, pies=pies, pasos=pasos + vuelta_pies, y=y, vuelve=vuelve, **mas)


def respecto(k, y, vuelta=0):
    c, gc, gp = k["cadera"], k["gira_cadera"], k["gira_pecho"]
    return dict(k, t=0, cadera=(c[0], c[1] - y, c[2]), gira_cadera=(gc[0] - vuelta, *gc[1:]), gira_pecho=(gp[0] - vuelta, *gp[1:]))


# 1. Barrido a la izquierda desde detrás de la espalda
IZQ = K(.47, (.02, .60, .70), (32, 4, 2), (50, 6, 5), (32, 8, .66), (62, 0), (146, -40, .88))
golpe("swing-left", [
    K(.11, (-.03, -.05, .60), (-62, 10, 0), (-98, 16, -6), (-112, -34, .50), (-160, 52), (34, -14, .72)),
    K(.22, (-.03, -.06, .56), (-68, 11, 0), (-112, 18, -8), (-118, -30, .52), (-168, 44), (28, -14, .74)),
    K(.27, (-.03, .08, .57), (-50, 12, 0), (-92, 18, -6), (-104, -22, .54), (-150, 26), (44, -8, .80)),
    K(.32, (-.02, .24, .59), (-18, 12, 0), (-44, 16, -2), (-80, -4, .66), (-106, 8), (72, -4, .90)),
    K(.37, (0, .40, .63), (8, 9, 0), (0, 12, 2), (-44, 6, .70), (-46, 6), (100, -14, .94)),
    K(.42, (.01, .52, .67), (22, 6, 1), (30, 8, 4), (-4, 8, .70), (12, 3), (126, -30, .92)),
    IZQ, fin(IZQ, .66, cadera=(.02, .64, .72), gira_pecho=(58, 4, 6), mano=(32, 20, .60), hoja=(98, 18)),
], [("Left", .20, .41, (.22, .84), 0, .10), ("Right", .31, .47, (-.26, .12), -56, .03)], (.30, .45), .66, .66, 1.06)

# 2. La vuelta por la nuca y el revés en diagonal, hasta abajo a la derecha
PIES_1 = {"Left": ((.22, .20), 0), "Right": ((-.26, -.54), -56)}
DER = K(.40, (-.05, .72, .50), (-34, 14, -3), (-60, 26, -8), (-52, -28, .71), (-60, -20), (96, 6, .96))
golpe("swing-right", [
    K(.09, (.02, .02, .74), (40, 4, 2), (62, 6, 5), (36, 28, .50), (150, 24), (148, -40, .84)),
    K(.19, (.03, .05, .71), (44, 4, 3), (70, 6, 6), (40, 28, .47), (206, 10), (146, -38, .82)),
    K(.24, (.02, .20, .68), (34, 6, 2), (56, 10, 4), (32, 26, .54), (160, 22), (134, -30, .86)),
    K(.285, (0, .42, .62), (10, 10, 0), (18, 16, 0), (8, 12, .67), (70, 20), (116, -14, .92)),
    K(.33, (-.02, .60, .56), (-14, 13, -2), (-24, 22, -4), (-26, -8, .71), (-10, 0), (102, -2, .95)),
    DER, fin(DER, .60, cadera=(-.05, .76, .48), gira_pecho=(-70, 27, -9), hoja=(-86, -24), mano=(-58, -32, .68)),
], [("Right", .12, .37, (-.30, 1.02), -14, .12), ("Left", .32, .46, (.26, .16), 52, .02)], (.26, .38), .76, .60, 1.04, inicio=respecto(IZQ, .66), pies=PIES_1)

# 3. Gancho: junta el hacha abajo y sube con las piernas
PIES_2 = {"Right": ((-.30, .28), -14), "Left": ((.26, -.60), 52)}
ALTO = K(.40, (.02, .62, .86), (30, -4, 2), (48, -12, 6), (24, 38, .66), (54, 40), (142, -44, .90))
golpe("rise", [
    K(.10, (-.04, .03, .50), (-42, 14, 0), (-74, 30, -8), (-70, -46, .58), (-108, -26), (66, -4, .80)),
    K(.20, (-.04, .06, .48), (-48, 15, 0), (-86, 32, -10), (-80, -48, .56), (-132, -28), (56, -4, .78)),
    K(.25, (-.03, .22, .52), (-30, 14, 0), (-58, 26, -6), (-64, -42, .64), (-98, -34), (74, -8, .86)),
    K(.295, (-.01, .40, .62), (-4, 8, 0), (-18, 12, -1), (-38, -20, .70), (-46, -20), (100, -18, .92)),
    K(.34, (.01, .54, .76), (18, 0, 1), (22, -2, 3), (-6, 12, .70), (6, 12), (124, -34, .92)),
    ALTO, fin(ALTO, .64, gira_pecho=(56, -14, 8), hoja=(82, 50), mano=(26, 44, .62)),
], [("Left", .16, .34, (.22, .96), 2, .12), ("Right", .34, .48, (-.26, .10), -58, .02)], (.25, .38), .70, .64, 1.10, inicio=respecto(DER, .76), pies=PIES_2)


# Pesado: la vuelta completa hacia la derecha, con el hacha guardada contra el pecho, y el revés
def reves(nombre, entra, antes, t0, inicio, pies):
    """`entra`: segundos hasta que el cuerpo ya está de espaldas al rival."""
    k = lambda t, *r: K(round(t0 + t, 3), *r)
    abajo = k(.45, (-.05, 1.18, .50), (-394, 16, -3), (-422, 30, -8), (-48, -28, .71), (-56, -22), (98, 14, .96))
    golpe(nombre, antes + [
        k(0, (0, .14, .70), (-140, 6, 0), (-168, 8, -3), (-34, 0, .46), (74, 4), (84, 0, .92)),
        k(.12, (0, .46, .78), (-226, 2, 0), (-248, 2, -2), (-4, 6, .46), (100, 8), (84, 2, .90)),
        k(.24, (0, .82, .86), (-306, -2, 0), (-316, -6, 0), (22, 24, .50), (146, 20), (90, 2, .84)),
        k(.31, (0, .96, .80), (-342, 2, 0), (-344, 0, 0), (12, 34, .60), (100, 44), (98, 4, .88)),
        k(.36, (-.02, 1.06, .68), (-364, 8, 0), (-376, 14, -3), (-12, 14, .70), (24, 28), (100, 8, .92)),
        k(.405, (-.04, 1.14, .57), (-382, 13, -2), (-404, 24, -6), (-34, -10, .72), (-26, 2), (98, 12, .95)),
        abajo, fin(abajo, t0 + .78, cadera=(-.05, 1.22, .49), gira_pecho=(-430, 30, -9), hoja=(-78, -26)),
    ], [("Left", entra, t0 + .06, (-.16, .50), -180, .12), ("Right", t0 - .02, t0 + .33, (-.30, 1.52), -374, .20), ("Left", t0 + .30, t0 + .47, (.28, .62), -308, .05)],
        (t0 + .33, t0 + .45), 1.20, t0 + .78, t0 + 1.26, vuelta=-360, inicio=inicio, pies=pies)
    return abajo


ABAJO = reves("spin", .10, [
    K(.10, (-.02, -.04, .66), (-20, 8, 0), (-24, 12, 0), (-46, -10, .48), (-30, 62), (50, -4, .72)),
    K(.18, (-.01, .02, .66), (-62, 8, 0), (-92, 10, -3), (-46, 0, .46), (10, 40), (70, 0, .84))], .28, None, PIES)
reves("spin-chain", .04, [K(.09, (.02, .06, .70), (-28, 6, 0), (-40, 8, 0), (0, 6, .46), (90, 10), (110, -14, .86))], .20, respecto(IZQ, .66), PIES_1)

# Clavada: molinete de abajo hacia arriba y todo el cuerpo detrás del hacha
PIES_3 = {"Right": ((-.30, .32), -14), "Left": ((.28, -.58), 52)}
CLAVA = K(.58, (0, 1.16, .46), (2, 26, 0), (4, 66, 0), (-4, -34, .71), (0, -22), (132, 34, .95))
golpe("slam", [
    K(.12, (-.03, .02, .52), (-44, 14, 0), (-80, 24, -8), (-96, -44, .58), (-150, -26), (30, -6, .78)),
    K(.24, (-.03, .04, .50), (-50, 15, 0), (-92, 26, -10), (-104, -40, .60), (-168, -16), (24, -4, .80)),
    K(.32, (-.02, .30, .70), (-30, 4, 0), (-56, 4, -5), (-96, -4, .66), (-176, 26), (40, 20, .88)),
    K(.40, (0, .62, 1.02), (-12, -10, 0), (-18, -20, -2), (-34, 62, .68), (-178, 70), (34, 46, .94)),
    K(.46, (0, .86, 1.04), (-4, -8, 0), (-6, -16, 0), (-10, 74, .70), (0, 78), (60, 44, .92)),
    K(.52, (0, 1.04, .74), (0, 12, 0), (0, 28, 0), (-4, 22, .73), (0, 34), (104, 38, .93)),
    CLAVA, fin(CLAVA, .92, cadera=(0, 1.18, .48), gira_pecho=(6, 62, 0)),
], [("Left", .22, .40, (.20, .62), 2, .14), ("Right", .30, .54, (-.30, 1.62), -6, .3, [(.38, (-.24, .86), 0, .30, 40), (.47, (-.28, 1.40), -4, .34, 4)]),
    ("Left", .44, .62, (.28, .66), 34, .10)], (.45, .58), 1.18, .92, 1.46, inicio=respecto(DER, .76), pies=PIES_2)

# Remolino: tres vueltas hacia la izquierda, con el brazo estirado
VUELTA, GIROS, ENTRA = .38, 3, .32


def remolino():
    claves = [K(.12, (-.03, .02, .58), (-48, 10, 0), (-84, 16, -6), (-86, -24, .60), (-112, -6), (50, -4, .80)),
              K(.24, (-.03, .05, .56), (-56, 10, 0), (-100, 16, -8), (-90, -20, .62), (-120, -2), (46, -4, .80))]
    pasos, anda = [("Left", .10, .28, (.24, -.06), 20, .06)], .30
    for i in range(GIROS * 4 + 1):
        g = 90 * i
        claves.append(K(ENTRA + VUELTA * i / 4, (0, .20 + anda * i / 4, .74), (g - 40, 6, 0), (g - 54, 8, -6), (-76, -12, .72), (-88, -4), (86, 2, .96)))
    for i in range(GIROS * 4):
        for l, lado, k in (("Left", 1, 0), ("Right", -1, .5)):
            t, a = ENTRA + VUELTA * (i + k) / 4, 90 * (i + k + 1.1) - 40
            r, y = math.radians(a), .20 + anda * (i + k + 1) / 4
            pasos.append((l, t, t + VUELTA / 8 - .002, (lado * .21 * math.cos(r), y - lado * .21 * math.sin(r)), a + lado * 12, .045))
    t, y, g = ENTRA + VUELTA * GIROS, .20 + anda * GIROS, 360 * GIROS
    queda = K(t + .13, (.02, y + .12, .62), (g + 30, 8, 2), (g + 46, 10, 6), (26, 2, .68), (60, -4), (142, -24, .92))
    claves += [K(t + .06, (0, y + .06, .68), (g + 6, 8, 0), (g + 4, 10, 0), (-34, -6, .71), (-34, -4), (110, -10, .95)), queda,
               fin(queda, t + .38, gira_pecho=(g + 56, 9, 8), hoja=(86, 4))]
    pasos += [("Left", t, t + .12, (.26, y + .40), g + 4, .06), ("Right", t + .06, t + .18, (-.26, y - .26), g - 56, .05)]
    golpe("whirl", claves, pasos, (ENTRA - .03, t + .09), y + .10, t + .38, t + .86, vuelta=g, inicio=respecto(DER, .76), pies=PIES_2,
          golpes=[round(ENTRA + VUELTA * v, 3) for v in range(1, GIROS)])


remolino()


# ---- En el aire
def aire(nombre, claves, izquierda, derecha, corte, dura, **mas):
    ficha(nombre, dura, claves, cortes=[corte], corte=corte, aire={"Left": izquierda, "Right": derecha}, **mas)


CAE = K(0, (0, 0, .92), (-20, 4, 0), (-28, 8, 0), (-64, -20, .54), (-60, 40), (84, 14, .88))
IZQ_AIRE, DER_AIRE = (0, (.14, .16, -.62), -4, 30), (0, (-.16, -.20, -.66), -24, 56)
CRUZA = K(.33, (0, 0, .90), (28, 8, 2), (56, 14, 6), (28, 2, .68), (60, -2), (140, -14, .94))
aire("air-swing", [
    CAE, K(.10, (0, 0, .96), (-44, 6, 0), (-90, 10, -6), (-108, -16, .54), (-160, 36), (40, 0, .78)),
    K(.17, (0, 0, .97), (-50, 6, 0), (-104, 10, -8), (-112, -14, .55), (-166, 30), (34, 0, .78)),
    K(.22, (0, 0, .95), (-20, 10, 0), (-50, 14, -2), (-82, -4, .66), (-108, 8), (70, 4, .90)),
    K(.275, (0, 0, .92), (8, 10, 0), (8, 16, 3), (-30, 2, .71), (-26, 2), (108, 0, .95)), CRUZA, fin(CRUZA, .50, gira_pecho=(66, 12, 8), hoja=(86, 4)), dict(CAE, t=.74)],
    [IZQ_AIRE, (.17, (.18, -.10, -.50), 0, 50), (.33, (.40, .20, -.44), 40, 24), (.50, (.40, .22, -.46), 40, 24), (.74, *IZQ_AIRE[1:])],
    [DER_AIRE, (.17, (-.16, .10, -.56), 0, 30), (.33, (-.36, -.24, -.52), -40, 50), (.50, (-.36, -.24, -.54), -40, 50), (.74, *DER_AIRE[1:])], (.20, .33), .74)

CAIDA = K(.42, (0, 0, .84), (0, 22, 0), (2, 54, 0), (-4, -30, .71), (0, -14), (124, 38, .95))
aire("air-slam", [
    CAE, K(.12, (0, 0, 1.0), (-16, -10, 0), (-26, -22, 0), (-24, 66, .62), (178, 20), (34, 46, .92)),
    K(.24, (0, 0, 1.04), (-6, -18, 0), (-8, -38, 0), (-12, 76, .64), (181, -20), (30, 56, .96)),
    K(.31, (0, 0, .98), (0, -4, 0), (0, -8, 0), (-6, 60, .70), (180, 64), (62, 46, .93)), K(.37, (0, 0, .90), (0, 12, 0), (1, 30, 0), (-4, 12, .73), (0, 24), (98, 40, .93)),
    CAIDA, fin(CAIDA, .56), K(.64, (0, 0, .46), (2, 24, 0), (4, 60, 0), (-4, -34, .71), (0, -16), (130, 36, .95)), K(.92, (0, 0, .48), (2, 22, 0), (4, 56, 0), (-4, -34, .70), (0, -15), (132, 36, .95)),
    guardia(1.30)],
    [IZQ_AIRE, (.24, (.18, -.24, -.46), 0, 66), (.42, (.36, .16, -.40), 30, 24), (.56, (.38, .14, -.56), 30, 10), (.64, (.42, .16, -.32), 30, -10), (.92, (.42, .16, -.34), 30, -10),
     (1.30, (.22, .26, -.66), 6, -6)],
    [DER_AIRE, (.24, (-.18, -.30, -.44), 0, 68), (.42, (-.36, .10, -.42), -30, 24), (.56, (-.38, .06, -.58), -30, 10), (.64, (-.42, .10, -.34), -30, -6), (.92, (-.42, .10, -.36), -30, -6),
     (1.30, (-.24, -.22, -.64), -44, -6)],
    (.30, .56), 1.30)

# ---- Guardia y defensa
CICLO = 1.04


def respira(t, u):
    k = guardia(t, baja=.03 * u)
    return dict(k, gira_pecho=(-34 - 3 * u, 10 + 4 * u, -2), mano=(-52, -44 + 3 * u, .50), hoja=(-36 - 3 * u, 38 - 5 * u), libre=(44, -16 - 5 * u, .66 - .03 * u))


ficha("guard-loop", 3 * CICLO, [respira(CICLO * i / 2, i % 2) for i in range(7)], ciclo=(CICLO, 2 * CICLO))
CUBRE = K(.11, (0, -.04, .64), (-28, 7, 0), (-24, 6, 0), (16, 8, .50), (100, 22), (50, 10, .70))
ficha("block", .22, [guardia(0), K(.05, (0, -.02, .69), (-30, 7, 0), (-32, 8, -1), (-20, -20, .52), (30, 40), (48, 0, .70)), CUBRE, fin(CUBRE, .22)])
CEDE = K(.06, (0, -.13, .57), (-34, -2, 0), (-40, -12, -4), (16, 24, .42), (108, 38), (54, 22, .60))
ficha("block-hit", .38, [fin(CUBRE, 0), CEDE, fin(CUBRE, .28), fin(CUBRE, .38)])
APARTA = K(.12, (0, .20, .64), (10, 8, 0), (34, 6, 6), (22, 22, .68), (52, 48), (140, -8, .94))
golpe("parry", [K(.04, (0, .02, .68), (-34, 8, 0), (-46, 12, -4), (-46, -26, .52), (-24, 36), (50, 0, .74)), APARTA, fin(APARTA, .30, gira_pecho=(42, 4, 8))],
      [("Left", .02, .11, (.22, .50), 2, .05)], (.04, .13), .20, .30, .70)
REBOTA = K(.10, (0, -.28, .76), (-44, -10, -4), (-70, -26, -9), (-66, 52, .66), (-104, 66), (70, 36, .94))
golpe("bounce", [REBOTA, fin(REBOTA, .29, cadera=(0, -.38, .70), gira_pecho=(-76, -22, -11))],
      [("Right", .02, .16, (-.25, -.80), -60, .08), ("Left", .10, .27, (.20, -.10), 0, .06)], (0, .01), -.40, .30, .76,
      inicio=K(0, (0, .10, .64), (0, 12, 0), (6, 20, 0), (0, 8, .68), (0, 20), (100, 10, .90)))
