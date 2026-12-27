"""Cuatro tajos hacia arriba en rueda: derecha e izquierda avanzando, derecha e izquierda retrocediendo al punto de partida.

    blender -b personajes/humano/humano.blend --python espada/ascendentes.py -- salida.blend

La regla 1 de Figueyredo («cortes desde abajo»): la hoja sube cruzando, pasa por encima, cae por detrás y vuelve a subir por el
otro lado. El cuerpo empieza agachado y se estira con el golpe. El cuerpo se escribe una vez, para la derecha, y el otro golpe es su espejo; los brazos no.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from combo import C, E, main  # noqa: E402
from vaiven import vaiven  # noqa: E402

RITMO, PRIMERO = .78, .60
# segundos desde el impacto: (parte del camino, altura de la cadera, giro de cadera, giro de pecho, inclinación, ladeo)
CUERPO = [
    (-.27, .04, .64, -56, -108, 20, -8), (-.19, .18, .62, -38, -100, 25, -8), (-.09, .55, .67, 10, -44, 20, -4),
    (-.04, .76, .73, 30, 0, 10, 0), (0, .88, .78, 42, 38, 2, 4), (.05, .96, .82, 52, 78, -7, 6), (.11, 1., .84, 58, 100, -12, 6),
    (.23, 1., .82, 62, 114, -10, 4), (.37, 1., .73, 62, 118, 6, 4),
]
# (puño, hoja, cuánto se resiste, apertura del brazo izquierdo y del derecho). Los dos lados no son espejo: la derecha va siempre junto
# a la guarda y la izquierda en el pomo. Desde la derecha sube primero el pomo, con el codo izquierdo a la altura de la oreja, y la hoja
# cuelga hasta que latiguea; desde la izquierda el brazo derecho llega casi estirado a la altura del hombro.
DERECHA = [
    (-.27, (-98, -38, .50), (-172, -14), 2, (62, 48)), (-.19, (-88, -36, .54), (-172, -34), 2, (72, 46)),
    (-.09, (-46, -20, .60), (-128, -52), 4, (88, 48)), (-.04, (-22, 4, .64), (-62, -40), 3, (112, 72)),
    (0, (-4, 18, .66), (-10, 4), 3, (127, 88)), (.05, (22, 31, .66), (34, 44), 2, (120, 96)),
    (.11, (66, 36, .54), (120, 54), 4, (96, 100)), (.23, (94, 16, .48), (184, 30), 2, (66, 84)),
    (.37, (102, -20, .48), (194, -4), 1, (50, 66)),
]
IZQUIERDA = [
    (-.27, (98, -38, .52), (172, -14), 2, (48, 60)), (-.19, (88, -40, .56), (174, -32), 2, (48, 60)),
    (-.09, (48, -34, .62), (122, -42), 4, (50, 66)), (-.04, (22, -12, .68), (58, -30), 4, (58, 80)),
    (0, (-4, 6, .72), (0, 6), 4, (70, 94)), (.05, (-32, 24, .66), (-48, 44), 3, (84, 102)),
    (.11, (-62, 30, .58), (-122, 56), 4, (88, 98)), (.23, (-94, 14, .50), (-184, 32), 2, (74, 74)),
    (.37, (-100, -18, .50), (-192, -2), 1, (64, 54)),
]


GUARDIA = (-16, -36, .50), (0, 46)


def rueda():
    lugar = [0, .72, 1.40, .50, 0]                      # la cadera al terminar cada golpe
    cuerpo, espada, pasos, marcas, cortes = [C(0, (0, 0, .80), (-28, 4, 0), (-32, 6, 0))], [
        E(0, *GUARDIA, abre=(42, 42)), E(.16, (-74, -26, .46), (-92, 34), abre=(56, 46))], [], {}, []
    # quién da el paso, adónde llega, y dónde queda el otro pie
    pies = [("Right", (-.18, .98), "Left", (.19, .24)), ("Left", (.19, 1.76), "Right", (-.19, .94)),
            ("Left", (.19, .20), "Right", (-.18, .92)), ("Right", (-.15, -.30), "Left", (.13, .28))]
    for i, (da, llega, otro, queda) in enumerate(pies):
        t, s = PRIMERO + RITMO * i, 1 if i % 2 == 0 else -1
        ultimo = i == len(pies) - 1
        atras = i >= 2
        for dt, u, z, gc, gp, inc, lad in CUERPO:
            if ultimo and dt > .3:
                continue
            y = lugar[i] + (lugar[i + 1] - lugar[i]) * u
            cuerpo.append(C(t + dt, (0, y, z), (s * gc, inc * .4 - 4 * atras, s * lad * .4), (s * gp, inc - 5 * atras, s * lad)))
        for dt, p, h, firme, abre in (DERECHA if s > 0 else IZQUIERDA):
            if ultimo and dt > .3:
                continue
            espada.append(E(t + dt, p, h, firme=firme, abre=abre))
        # `s` = 1: queda adelante la derecha
        delante, detras = 8, 52
        giro = {("Right", 1): delante, ("Left", 1): detras, ("Left", -1): -delante, ("Right", -1): -detras}
        pasos += [(da, t - .23, t - .01, llega, giro[da, s], .17), (otro, t - .10, t + .10, queda, giro[otro, s], .0)]
        marcas[("derecha", "izquierda")[i % 2] + ("-atras" if atras else "")] = t
        cortes.append((t - .09, t))
    fin = t + .95
    cuerpo += [C(t + .48, (0, 0, .76), (-46, 4, 0), (-72, 4, -2)), C(t + .78, (0, 0, .80), (-28, 4, 0), (-32, 6, 0)),
               C(fin, (0, 0, .80), (-28, 4, 0), (-32, 6, 0))]
    espada += [E(t + .48, (-66, -14, .46), (-96, 48), abre=(56, 48)), E(t + .78, *GUARDIA, abre=(42, 42)), E(fin, *GUARDIA, abre=(42, 42))]
    pasos += [("Right", t + .45, t + .75, (-.15, -.30), -50, .0), ("Left", t + .45, t + .75, (.13, .28), -5, .0)]
    f = dict(nombre="longsword-uppercuts", suelta=.2, dura=round(fin * 60) / 60, cortes=cortes, marcas=marcas, cuerpo=cuerpo, espada=espada, pasos=pasos,
                pies={"Left": ((.13, .28), -5), "Right": ((-.15, -.30), -50)})
    lados = ((-.24, "Right"), (.24, "Left"), (-.20, "Right"), (.16, "Left"))
    return vaiven(f, [(PRIMERO + RITMO * i - .27, PRIMERO + RITMO * i, *l) for i, l in enumerate(lados)])


if __name__ == "__main__":
    main(rueda())
