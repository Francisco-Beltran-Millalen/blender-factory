"""Tajo, revés y estocada con espada larga, encadenados.

    blender --gpu-backend opengl -b personajes/humano/humano.blend --python espada/combo.py -- salida.blend

Pies y cadera medidos contra los combos de la UAL (CC0): pies a 1,0-1,26 largos de pierna, cadera al 57-66 % de su altura.
"""
import os
import sys

import bpy

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [AQUI, os.path.join(os.path.dirname(AQUI), "retarget")]
import agarres as A  # noqa: E402
import animador as N  # noqa: E402


def C(t, cadera, gira_cadera, gira_pecho, mira=0):
    return dict(t=t, cadera=cadera, gira_cadera=gira_cadera, gira_pecho=gira_pecho, mira=mira)


def E(t, puno, hoja, **k):
    return dict(t=t, puno=puno, hoja=hoja, **k)


COMBO = dict(
    nombre="longsword-combo",
    dura=2.8,
    cortes=[(.38, .56), (1.0, 1.2)],      # aquí el filo va delante; el resto del tiempo rueda como convenga a las muñecas
    marcas={"tajo": .47, "reves": 1.10, "estocada": 1.80},
    pies={"Left": ((.13, .28), -5), "Right": ((-.15, -.30), -50)},
    pasos=[
        ("Right", .22, .45, (-.17, 1.10), 5, .13), ("Left", .36, .58, (.17, .22), 45, .0),
        ("Left", .82, 1.07, (.19, 1.94), -5, .13), ("Right", .98, 1.20, (-.17, 1.06), -50, .0),
        ("Left", 1.60, 1.80, (.15, 2.50), -3, .11), ("Right", 1.62, 1.86, (-.17, 1.52), -45, .02),
        ("Right", 2.24, 2.52, (-.15, 1.92), -50, .06), ("Left", 2.24, 2.5, (.13, 2.50), -5, .0),
    ],
    cuerpo=[
        C(0.00, (0, 0, .80), (-28, 4, 0), (-32, 6, 0)),
        C(0.20, (-.06, -.13, .68), (-52, 6, -4), (-88, 4, -8)),
        C(0.32, (-.03, .14, .72), (-22, 10, 0), (-66, 10, -4)),
        C(0.42, (0, .52, .69), (14, 12, 0), (-14, 18, 2)),
        C(0.47, (0, .66, .65), (28, 12, 2), (18, 22, 4)),
        C(0.54, (0, .74, .63), (38, 12, 3), (46, 26, 6)),
        C(0.66, (0, .78, .62), (46, 10, 3), (72, 24, 6)),
        C(0.82, (-.02, .88, .61), (52, 8, 4), (94, 12, 6)),
        C(0.94, (0, 1.12, .69), (26, 8, 2), (72, 10, 4)),
        C(1.04, (.02, 1.42, .66), (-8, 10, 0), (20, 14, 0)),
        C(1.10, (.02, 1.55, .63), (-22, 10, -2), (-12, 16, -2)),
        C(1.18, (.02, 1.61, .61), (-34, 10, -3), (-46, 14, -4)),
        C(1.32, (.02, 1.62, .61), (-48, 8, -3), (-76, 10, -5)),
        C(1.54, (-.05, 1.36, .62), (-52, 4, -4), (-64, 4, -8)),
        C(1.68, (-.02, 1.64, .65), (-32, 12, 0), (-46, 14, -4)),
        C(1.80, (.02, 2.04, .55), (-12, 18, 0), (-14, 30, 0)),
        C(1.92, (.02, 2.12, .52), (-8, 20, 0), (-2, 36, 0)),
        C(2.12, (.02, 2.11, .53), (-9, 19, 0), (-5, 33, 0)),
        C(2.40, (0, 2.12, .68), (-20, 10, 0), (-24, 14, 0)),
        C(2.68, (0, 2.22, .80), (-28, 4, 0), (-32, 6, 0)),
        C(2.80, (0, 2.22, .80), (-28, 4, 0), (-32, 6, 0)),
    ],
    espada=[
        E(0.00, (-22, -42, .40), (4, 38)),
        E(0.20, (-105, 8, .34), (-200, 48)),
        E(0.32, (-84, 14, .42), (-176, 28)),
        E(0.41, (-42, 10, .50), (-108, 52)),
        E(0.47, (-4, -16, .55), (-14, 16)),
        E(0.53, (24, -40, .52), (38, -34)),
        E(0.66, (62, -50, .44), (112, -34)),
        E(0.80, (88, -12, .38), (165, 20)),
        E(0.93, (84, 14, .42), (176, 40)),
        E(1.03, (42, 8, .50), (102, 52)),
        E(1.10, (0, -16, .55), (12, 14)),
        E(1.17, (-32, -42, .52), (-46, -36)),
        E(1.32, (-68, -48, .44), (-104, -28)),
        E(1.54, (-68, -52, .36), (0, 6)),
        E(1.68, (-50, -42, .40), (0, 4)),
        E(1.80, (-4, -20, .55), (0, 2), firme=6),
        E(1.92, (0, -17, .57), (0, 1), firme=6),
        E(2.12, (-2, -20, .55), (0, 3), firme=6),
        E(2.40, (-18, -34, .42), (3, 22)),
        E(2.68, (-22, -42, .40), (4, 38)),
        E(2.80, (-22, -42, .40), (4, 38)),
    ],
)


def main(ficha):
    salida = sys.argv[-1]
    rig = bpy.data.objects["HumanRig"]
    rig.animation_data_create()
    for pista in list(rig.animation_data.nla_tracks):
        rig.animation_data.nla_tracks.remove(pista)
    rig.animation_data.action = None
    ruta = os.path.join(os.path.dirname(AQUI), "personajes", "humano", "agarres.json")
    rig.data.pose_position = "REST"
    bpy.context.view_layer.update()
    armas = A.poner_armas(rig, ruta)
    for n, o in list(armas.items()):
        if n != "sword-2h":
            bpy.data.objects.remove(o)
    rig.data.pose_position = "POSE"
    c = N.Humano(rig, ruta)
    N.poner_hueso_del_arma(rig, c, armas["sword-2h"])
    cuadros = N.resolver(c, ficha)
    N.escribir(rig, c, cuadros, ficha["nombre"])
    if "--tabla" in sys.argv:
        N.informe(c, ficha, cuadros)
    N.revisar(c, cuadros, ficha)
    e = bpy.context.scene
    e.render.fps, e.frame_start, e.frame_end = N.FPS, 0, len(cuadros) - 1
    e.timeline_markers.clear()
    for n, t in ficha["marcas"].items():
        e.timeline_markers.new(n, frame=round(t * N.FPS))
    bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(salida), copy=True)


if __name__ == "__main__":
    main(COMBO)
