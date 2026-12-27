"""Estocada desde la derecha, tajo de enlace y estocada desde la izquierda.

    blender -b personajes/humano/humano.blend --python espada/estocadas.py -- salida.blend

La regla 5 de Figueyredo («tajos y estocadas»). Se carga con la hoja ya apuntando al enemigo y el pomo muy atrás, con el pecho de lado;
la estocada es el pecho que se desenrolla y el pie que se lanza, con la hoja siempre recta. Se sale subiendo el pomo: la hoja da la
vuelta por encima, baja en un tajo con paso y vuelve a apuntar, cargada del otro lado.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from combo import C, E, main  # noqa: E402
from vaiven import vaiven  # noqa: E402

GUARDIA = (-16, -36, .50), (0, 46)
LISTO = (-28, 4, 0), (-32, 6, 0)

ESTOCADAS = vaiven(dict(
    nombre="longsword-thrusts",
    dura=3.2,
    suelta=.2,
    rodar=1.0,
    cortes=[(1.22, 1.30)],
    marcas={"estocada-derecha": .61, "tajo": 1.29, "estocada-izquierda": 2.21},
    pies={"Left": ((.13, .28), -5), "Right": ((-.15, -.30), -50)},
    pasos=[
        ("Left", .43, .60, (.15, .98), -4, .14), ("Right", .47, .66, (-.17, -.02), -55, .0),
        ("Right", 1.06, 1.31, (-.17, 1.70), 5, .15), ("Left", 1.12, 1.34, (.18, .98), 50, .0),
        ("Right", 2.03, 2.20, (-.15, 2.26), 4, .14), ("Left", 2.08, 2.27, (.17, 1.24), 55, .0),
        ("Right", 2.46, 2.90, (-.15, .66), -50, .10), ("Left", 2.62, 2.92, (.13, 1.24), -5, .0),
    ],
    cuerpo=[
        C(0.00, (0, 0, .80), *LISTO),
        C(0.27, (-.03, -.13, .68), (-52, 2, -2), (-84, -2, -4)),
        C(0.42, (-.03, -.17, .63), (-56, 2, -2), (-96, -4, -5)),
        C(0.50, (-.01, -.06, .63), (-50, 4, -1), (-84, 0, -4)),
        C(0.56, (0, .34, .61), (-24, 12, 0), (-20, 16, 0)),
        C(0.61, (0, .54, .59), (-12, 14, 0), (18, 22, 3)),
        C(0.74, (0, .57, .58), (-10, 13, 0), (22, 21, 3)),
        C(0.88, (0, .60, .63), (-14, 8, 0), (4, 8, 0)),
        C(1.05, (0, .68, .75), (-24, 2, -2), (-40, -4, -5)),
        C(1.15, (0, .86, .76), (-16, 4, 0), (-40, -2, -4)),
        C(1.25, (0, 1.14, .67), (16, 12, 0), (6, 18, 2)),
        C(1.29, (0, 1.23, .63), (28, 13, 2), (32, 26, 4)),
        C(1.34, (0, 1.28, .61), (38, 13, 2), (58, 26, 6)),
        C(1.45, (0, 1.30, .62), (48, 10, 3), (82, 16, 6)),
        C(1.65, (0, 1.27, .68), (50, 4, 2), (86, 0, 4)),
        C(1.86, (0, 1.21, .64), (54, 2, 2), (92, -4, 4)),
        C(2.02, (0, 1.17, .61), (57, 2, 2), (99, -6, 5)),
        C(2.11, (0, 1.29, .62), (52, 4, 1), (86, 0, 4)),
        C(2.16, (0, 1.64, .60), (40, 12, 0), (42, 16, 0)),
        C(2.21, (0, 1.80, .58), (32, 14, 0), (18, 22, 0)),
        C(2.36, (0, 1.83, .575), (30, 13, 0), (14, 21, 0)),
        C(2.62, (0, 1.50, .68), (4, 8, 0), (0, 8, 0)),
        C(2.96, (0, .96, .80), *LISTO),
        C(3.20, (0, .96, .80), *LISTO),
    ],
    espada=[
        E(0.00, *GUARDIA, abre=(42, 42)),
        # carga a la derecha y sale recta
        E(0.27, (-76, -10, .42), (19, 5), firme=6, fija=2, abre=(70, 60)),
        E(0.42, (-82, -8, .43), (21, 5), firme=8, fija=3, abre=(76, 66)),
        E(0.50, (-78, -8, .43), (20, 5), firme=8, fija=3, abre=(76, 66)),
        E(0.56, (-28, 0, .55), (9, 6), firme=8, fija=3, abre=(74, 76)),
        E(0.61, (0, 6, .68), (0, 7), firme=14, fija=2, abre=(76, 92)),
        E(0.74, (0, 6, .69), (-1, 6), firme=14, fija=2, abre=(76, 94)),
        # el pomo sube, la hoja cae por la izquierda y da la vuelta por detrás
        E(0.86, (12, 28, .60), (25, -36), firme=3, abre=(100, 88)),
        E(0.96, (52, 46, .56), (92, -34), firme=3, fija=4, abre=(114, 110)),
        E(1.01, (46, 54, .59), (124, 4), firme=5, fija=5, abre=(120, 118)),
        E(1.05, (24, 60, .61), (172, 38), firme=6, fija=5, abre=(122, 120)),
        E(1.13, (-10, 56, .58), (232, 50), firme=3, fija=4, abre=(116, 112)),
        E(1.20, (-18, 34, .55), (290, 58), firme=3, abre=(100, 104)),
        E(1.25, (-8, 14, .65), (346, 36), firme=4, abre=(78, 96)),
        E(1.29, (4, -4, .69), (370, -4), firme=4, abre=(62, 84)),
        E(1.34, (24, -26, .63), (412, -36), firme=4, abre=(48, 66)),
        E(1.43, (60, -36, .52), (486, -38), firme=2, abre=(44, 60)),
        # la vuelta termina apuntando otra vez, con el codo izquierdo alto y atrás
        E(1.53, (82, -28, .44), (532, 0), firme=2, abre=(54, 54)),
        E(1.61, (86, -16, .38), (530, 48), firme=2, abre=(66, 50)),
        E(1.69, (86, -12, .34), (450, 74), firme=2, abre=(76, 48)),
        E(1.77, (88, -12, .36), (360, 26), firme=4, abre=(84, 48)),
        E(1.86, (88, -14, .37), (347, 5), firme=8, fija=2, abre=(86, 50)),
        E(2.02, (94, -14, .38), (346, 5), firme=8, fija=3, abre=(88, 52)),
        E(2.11, (86, -14, .38), (346, 5), firme=8, fija=3, abre=(86, 54)),
        E(2.16, (32, -2, .52), (353, 6), firme=8, fija=3, abre=(78, 72)),
        E(2.21, (0, 9, .68), (360, 7), firme=8, fija=2, abre=(74, 94)),
        E(2.36, (0, 9, .69), (360, 6), firme=8, fija=2, abre=(74, 96)),
        E(2.62, (-6, -20, .56), (360, 26), firme=2, abre=(54, 60)),
        E(2.96, *GUARDIA, abre=(42, 42)),
        E(3.20, *GUARDIA, abre=(42, 42)),
    ],
), [(.42, .61, .14, "Left"), (1.05, 1.29, -.28, "Right"), (2.02, 2.21, -.36, "Right", .16)])

if __name__ == "__main__":
    main(ESTOCADAS)
