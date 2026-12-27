"""Aprende de clips de animador (Universal Animation Library 1 y 2, CC0) cómo se coordinan las articulaciones.

    simulacion/.venv/bin/python simulacion/aprender_poses.py personajes/goblin/export/goblin.glb simulacion/work/poses.npz

Pasa cada clip al cuerpo de `humano.py` y guarda sus ángulos, con el nombre del clip. No guarda movimientos: sirve para
saber qué poses son de una persona, no para copiarlas. Los clips de Kevin Iglesias no entran por su licencia.
"""
import glob
import os
import sys
from multiprocessing import get_context

import numpy as np

from humano import AQUI, Cuerpo, Humano
from revisar_cuerpo import UAL, Glb

CADA = 5   # de 60 por segundo
FUERA = ("A_TPose",)


def uno(ruta_y_clip):
    ruta, clip = ruta_y_clip
    glb = Glb(ruta, UAL)
    pose = glb.pose(clip)
    n = len(pose["Hips"][1])
    r = HUMANO.imitar(pose, Cuerpo(glb), np.arange(0, n, CADA))
    return clip, r


def main():
    global HUMANO
    HUMANO = Humano(Glb(sys.argv[1]))
    tareas = []
    for ruta in sorted(glob.glob(glob.escape(os.path.join(AQUI, "..", "referencias")) + "/Universal*/Unreal-Godot/*_Standard.glb")):
        tareas += [(ruta, c) for c in Glb(ruta, UAL).clips if c not in FUERA]
    with get_context("fork").Pool(12) as grupo:
        hechos = grupo.map(uno, tareas, chunksize=1)
    clips = np.concatenate([[c] * len(r) for c, r in hechos])
    datos = np.concatenate([r for _, r in hechos])
    q, error = datos[:, :-1], datos[:, -1]
    print("%d clips, %d poses; error por hueso: mediana %.1f°, p90 %.1f°" % (
        len(hechos), len(q), np.median(error), np.percentile(error, 90)))
    for c, r in sorted(hechos, key=lambda x: -np.median(x[1][:, -1]))[:14]:
        print("   %-24s %.0f°" % (c, np.median(r[:, -1])))
    np.savez_compressed(sys.argv[2], q=q, error=error, clips=clips, nombres=np.array(HUMANO.nombres))


if __name__ == "__main__":
    main()
