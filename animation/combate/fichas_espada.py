"""Los golpes de la espada: de dónde sale cada tronco y cómo caminan los pies. Unidades y ejes: los de `caminar`.

`mapa` = (cuadro nuevo, cuadro del clip fuente). `entra` = cuadros para pasar de la pose de arranque a la fuente;
`sale` = tramo en que se vuelve a la guardia. `raiz` = avance (en z); `cadera` = corrimiento respecto de la guardia;
`hrot` y `espina` = (guiñada, inclinación, ladeo) sumados a la fuente. `talon` = talón levantado de un pie apoyado.
"""
from caminar import paso, pivote
from libre import K

C = (0, 0, 0)


def z(*claves):
    return [(f, (0, 0, v)) for f, v in claves]


CORTE_DERECHO = dict(
    fuente="2h-swing-right", dur=58, marks=dict(windup=0, release=16, recover=23),
    mapa=[(0, 0), (16, 16), (23, 23), (38, 40), (57, 56)], entra=7, sale=(34, 56),
    raiz=z((0, 0), (8, .02), (15, .15), (20, .35), (24, .41), (37, .43), (51, .55), (58, .55)),
    cadera=[(0, C), (8, (.07, -.09, -.05)), (14, (.05, -.13, -.02)), (20, (-.02, -.19, .02)), (23, (-.03, -.24, .02)),
            (30, (-.02, -.20, 0)), (40, (.02, -.14, 0)), (47, (-.04, -.12, 0)), (58, C)],
    hrot=[(0, C), (14, C), (20, (0, 4, 0)), (24, (0, 7, 0)), (34, (0, 2, 0)), (58, C)],
    espina=[(0, C), (9, (0, -5, 0)), (16, (0, -3, 0)), (22, (0, 9, 0)), (27, (0, 12, 0)), (39, (0, 4, 0)), (58, C)],
    talon={"Left": [(0, 0), (13, 0), (21, 24), (30, 16), (37, 0)]},
    pasos=[paso("Right", 9, 20, 0, .55, alto=.10), paso("Left", 39, 52, 0, .55, alto=.07)])

CORTE_IZQUIERDO = dict(
    fuente="2h-swing-left", sigue="2h-cut-right", dur=58, marks=dict(windup=0, release=16, recover=23),
    mapa=[(0, 6), (10, 14), (16, 16), (23, 23), (38, 40), (57, 55)], entra=11, sale=(34, 56),
    raiz=z((0, 0), (6, .02), (14, .18), (20, .35), (24, .41), (37, .43), (51, .55), (58, .55)),
    cadera=[(0, (-.03, -.23, 0)), (7, (-.08, -.15, -.02)), (14, (-.04, -.12, 0)), (20, (.03, -.19, .02)),
            (23, (.03, -.24, .02)), (30, (.02, -.20, 0)), (40, (-.02, -.14, 0)), (47, (.04, -.12, 0)), (58, C)],
    hrot=[(0, (0, 5, 0)), (14, C), (20, (0, 4, 0)), (24, (0, 7, 0)), (34, (0, 2, 0)), (58, C)],
    espina=[(0, (0, 10, 0)), (10, (0, -3, 0)), (16, (0, -2, 0)), (22, (0, 9, 0)), (27, (0, 12, 0)), (39, (0, 4, 0)), (58, C)],
    talon={"Right": [(0, 0), (13, 0), (21, 24), (30, 16), (37, 0)]},
    pasos=[paso("Left", 6, 20, 0, .55, alto=.12), paso("Right", 39, 52, 0, .55, alto=.07)])

ESTOCADA_TRONCO = dict(libre=True, relaja=1, dur=84, marks=None, steps=[], parts=[dict(keys=[
    K(0, guard=True),
    K(10, hrot=(-18, 0, 0), spine=(-6, -2, 0), chest=(-14, -3, 0), head=(32, 4, 0),
      sword=((-.42, -.56, .34), (.16, .10, .98), (0, -1, 0))),
    K(17, hrot=(-24, -2, 0), spine=(-9, -3, 0), chest=(-18, -4, 0), head=(44, 6, 0),
      sword=((-.50, -.52, .12), (.30, .08, .95), (0, -1, 0))),
    K(22, hrot=(-4, 2, 0), spine=(0, 3, 0), chest=(-2, 4, 0), head=(8, -4, 0),
      sword=((-.30, -.36, .72), (.08, .03, 1), (0, -1, 0))),
    K(27, hrot=(10, 6, 0), spine=(4, 9, 0), chest=(9, 10, 0), head=(-18, -14, 0),
      sword=((-.10, -.20, 1.08), (-.05, .02, 1), (0, -1, 0))),
    K(33, hrot=(11, 7, 0), spine=(5, 10, 0), chest=(10, 12, 0), head=(-20, -16, 0),
      sword=((-.09, -.21, 1.09), (-.05, -.01, 1), (0, -1, 0))),
    K(50, hrot=(8, 5, 0), spine=(3, 8, 0), chest=(7, 9, 0), head=(-16, -12, 0),
      sword=((-.14, -.34, .92), (-.04, .08, 1), (0, -1, 0))),
    K(68, hrot=(1, 2, 0), spine=(0, 2, 0), chest=(1, 2, 0), head=(-2, -2, 0),
      sword=((-.16, -.56, .62), (0, .62, .78), (0, .78, -.62))),
    K(84, guard=True),
])])

ESTOCADA = dict(
    fuente="estocada", sigue="2h-cut-right", dur=84, marks=dict(windup=0, release=17, recover=29),
    mapa=[(0, 0), (84, 84)], entra=9, sale=(70, 84),
    raiz=z((0, 0), (8, 0), (17, .03), (22, .20), (27, .37), (33, .43), (48, .52), (67, .95), (84, .95)),
    cadera=[(0, (-.03, -.23, 0)), (9, (.05, -.13, -.05)), (17, (.06, -.18, -.09)), (22, (.02, -.18, 0)),
            (27, (-.02, -.27, .03)), (31, (-.02, -.31, .04)), (46, (-.02, -.25, .02)), (58, (.04, -.16, 0)),
            (70, (0, -.10, 0)), (84, C)],
    hrot=[(0, (0, 5, 0)), (17, C), (27, (0, 5, 0)), (48, (0, 3, 0)), (84, C)],
    espina=[(0, (0, 8, 0)), (10, (0, -1, 0)), (17, (0, -3, 0)), (27, (0, 7, 0)), (31, (0, 11, 0)), (48, (0, 5, 0)), (70, C), (84, C)],
    talon={"Left": [(0, 0), (19, 0), (27, 38), (40, 34), (49, 16)], "Right": [(0, 0), (9, 0), (15, 14), (17, 14)]},
    pasos=[paso("Left", 3, 14, 0, -.08, alto=.06), paso("Right", 17, 27, 0, .95, alto=.11),
           paso("Left", 50, 67, 0, .95, alto=.11)])

REMATE = dict(
    fuente="2h-light-finish", sigue="2h-cut-left", dur=92, marks=dict(windup=0, release=26, recover=37),
    mapa=[(0, 0), (92, 92)], entra=10, sale=(78, 92),
    raiz=z((0, 0), (16, .06), (24, .30), (31, .62), (36, .69), (56, .73), (75, .95), (92, .95)),
    cadera=[(0, (.02, -.23, 0)), (10, (.07, -.14, -.02)), (19, (.09, -.11, 0)), (26, (.02, -.13, 0)), (31, (-.03, -.23, .02)),
            (35, (-.04, -.31, .03)), (48, (-.03, -.27, .02)), (62, (.02, -.18, 0)), (68, (-.06, -.15, 0)), (92, C)],
    espina=[(0, (0, 9, 0)), (12, (0, -4, 0)), (26, (0, -3, 0)), (31, (0, 6, 0)), (36, (0, 9, 0)), (56, (0, 4, 0)), (92, C)],
    talon={"Left": [(0, 0), (23, 0), (32, 26), (48, 18), (57, 0)]},
    pasos=[paso("Right", 17, 31, -.02, .95, alto=.16), paso("Left", 59, 76, 0, .95, alto=.09)])

VERTICAL = dict(
    fuente="2h-heavy-up", dur=96, marks=dict(windup=0, release=23, recover=36),
    mapa=[(0, 0), (96, 96)], entra=4, sale=(82, 96),
    raiz=z((0, 0), (23, 0), (28, .15), (33, .38), (38, .44), (60, .46), (79, .62), (96, .62)),
    cadera=[(0, C), (8, (-.04, -.07, -.04)), (18, (-.08, -.11, -.08)), (23, (-.08, -.12, -.09)), (28, (-.02, -.14, -.02)),
            (33, (.02, -.24, .02)), (37, (.03, -.34, .03)), (46, (.02, -.30, .02)), (62, (.02, -.21, 0)),
            (71, (.06, -.15, 0)), (84, (0, -.07, 0)), (96, C)],
    talon={"Left": [(0, 0), (10, 0), (19, 12), (23, 12)], "Right": [(0, 0), (27, 0), (35, 30), (54, 20), (62, 0)]},
    pasos=[pivote("Right", 4, 16, -30), paso("Left", 23, 33, 0, .62, alto=.13), paso("Right", 63, 79, 0, .62, alto=.08)])

ASCENDENTE = dict(
    fuente="2h-heavy-rise", sigue="2h-heavy-up", dur=102, marks=dict(windup=0, release=24, recover=36),
    mapa=[(0, 0), (102, 102)], entra=8, sale=(88, 102),
    raiz=z((0, 0), (18, .03), (24, .03), (29, .19), (34, .39), (40, .45), (65, .47), (83, .62), (102, .62)),
    cadera=[(0, (.02, -.32, .02)), (11, (.08, -.28, 0)), (19, (.04, -.31, -.02)), (24, (.05, -.32, -.03)),
            (29, (0, -.22, 0)), (34, (-.03, -.12, .02)), (38, (-.03, -.07, .02)), (48, (-.02, -.12, 0)),
            (66, (-.02, -.15, 0)), (74, (-.06, -.12, 0)), (90, (0, -.06, 0)), (102, C)],
    talon={"Left": [(0, 0), (26, 0), (34, 28), (48, 20), (62, 0)], "Right": [(0, 0), (18, 0), (22, 10), (24, 10)]},
    pasos=[paso("Right", 4, 17, .02, -.04, alto=.07), paso("Right", 24, 33, 0, .62, alto=.11),
           paso("Left", 67, 83, 0, .62, alto=.08)])

GIRO = dict(
    fuente="2h-heavy-spin", sigue="2h-cut-left", dur=110, marks=dict(windup=0, release=28, recover=46),
    mapa=[(0, 0), (110, 110)], entra=10, sale=(94, 110),
    raiz=z((0, 0), (20, .02), (28, .04), (33, .18), (37, .32), (43, .40), (50, .56), (58, .60), (110, .60)),
    cadera=[(0, (.02, -.23, 0)), (12, (-.05, -.18, -.04)), (28, (-.05, -.22, -.03)), (33, (0, -.17, 0)),
            (38, (0, -.23, .02)), (45, (0, -.17, 0)), (51, (0, -.25, 0)), (62, (0, -.22, 0)), (86, (0, -.10, 0)), (110, C)],
    pasos=[paso("Right", 5, 15, .02, -.20, -45, alto=.06), paso("Left", 17, 26, -.09, .20, 8, alto=.04),
           pivote("Left", 28, 38, 150), paso("Right", 28, 37, .12, .62, 170, alto=.10, arco=-.20),
           pivote("Right", 39, 50, 340), paso("Left", 39, 50, 0, .60, 360, alto=.08, arco=-.24),
           paso("Right", 62, 76, 0, .60, 360, alto=.06)])


def espera(clip):
    return dict(hold_of=clip)


CLIPS = {
    "2h-cut-right": CORTE_DERECHO,
    "2h-cut-left": CORTE_IZQUIERDO,
    "2h-lunge": ESTOCADA,
    "2h-lunge-hold-loop": espera("2h-lunge"),
    "2h-light-finish": REMATE,
    "2h-heavy-up": VERTICAL,
    "2h-heavy-up-hold-loop": espera("2h-heavy-up"),
    "2h-heavy-rise": ASCENDENTE,
    "2h-heavy-rise-hold-loop": espera("2h-heavy-rise"),
    "2h-heavy-spin": GIRO,
    "2h-heavy-spin-hold-loop": espera("2h-heavy-spin"),
}
GOBLIN = ("2h-cut-right", "2h-cut-left", "2h-lunge", "2h-lunge-hold-loop", "2h-heavy-up", "2h-heavy-up-hold-loop")
