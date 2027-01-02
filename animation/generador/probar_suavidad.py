"""Prueba `suavidad.py` con curvas armadas a mano, de las que se sabe qué golpe tienen.

    python3 generador/probar_suavidad.py
"""
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from suavidad import medir_canal, normal  # noqa: E402

CANAL, TAU = "rodilla flexion", 0.245
IGUAL, SOLO = (lambda x: x), 60


def medir(angulos, vuelta=None):
    return {k: v for k, (v, _) in medir_canal(CANAL, np.asarray(angulos, float)[:, None], vuelta).items()}


def acusa(medidas, medida):
    return medidas[medida] > normal(CANAL, medida, TAU)


t = np.arange(SOLO + 1) / SOLO
suave = 70.0 + 30.0 * np.sin(2 * np.pi * t)

m = medir(suave, IGUAL)
assert not any(acusa(m, k) for k in ("pico", "temblor", "frenazo", "tope")), m

salto = suave.copy()
salto[20] += 8.0
assert acusa(medir(salto, IGUAL), "pico"), "no vio el cuadro que se sale solo"

temblor = suave.copy()
temblor[20:30] += 2.0 * (-1.0) ** np.arange(10)
assert acusa(medir(temblor, IGUAL), "temblor"), "no vio el temblor"

para_en_seco = np.concatenate([np.linspace(0, 150, 4), np.full(10, 150.0)])
assert acusa(medir(para_en_seco), "frenazo"), "no vio la frenada en seco"

traba = np.concatenate([np.linspace(135, 0, 4), np.zeros(10)])
assert acusa(medir(traba), "tope"), "no vio la rodilla que llega recta de golpe"
assert not acusa(medir(np.linspace(40, 0, 61)), "tope"), "llegar despacio no es un golpe"

no_cierra = suave.copy()
no_cierra[-1] += 6.0
assert medir(suave, IGUAL)["pico"] == medir(no_cierra, IGUAL)["pico"], "el último cuadro de un ciclo es el primero"

print("bien")
