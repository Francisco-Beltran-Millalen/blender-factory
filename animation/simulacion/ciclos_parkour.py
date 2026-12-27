"""Los ciclos de `parkour/ciclos/ciclos.toml`: un cuadro de un movimiento resuelto que respira en el lugar. Se corre después de
`examen_parkour.py` y antes de `montar_parkour.py`."""
import json
import os
import tomllib

import numpy as np

import mover
from humano import AQUI, Humano
from parkour import REPERTORIO, TRABAJO
from revisar_cuerpo import Glb

h = Humano(Glb(mover.GLB), orden=("giro", "ladea", "inclina"))
for c in tomllib.load(open(os.path.join(AQUI, REPERTORIO, "ciclos", "ciclos.toml"), "rb"))["ciclo"]:
    datos = json.load(open(os.path.join(TRABAJO, c["de"] + ".json"), encoding="utf-8"))
    cual = int(round(c["segundo"] * 60))
    q0 = np.load(os.path.join(TRABAJO, c["de"] + ".npy"))[cual]
    n = int(round(c["duracion"] * 60))
    cuadros = []
    for f in range(n + 1):
        q = q0.copy()
        for nombre, (grados, vueltas, fase) in c["mueve"].items():
            onda = lambda x: np.sin(2 * np.pi * (vueltas * x + fase))
            q[h.indice[nombre]] += np.radians(grados) * onda(f / n)
        D, P = h.huesos(np.clip(q, h.minimo, h.maximo))
        cuadros.append(dict(giros={k: v.round(6).tolist() for k, v in D.items()}, cadera=P["Hips"].round(6).tolist()))
    with open(os.path.join(TRABAJO, c["nombre"] + ".json"), "w", encoding="utf-8") as fh:
        json.dump(dict(clip=c["nombre"], ciclo=dict(de=c["de"], cuadro=cual), cuadros=cuadros, cajas=[], marcas={}), fh)
    print(c["nombre"], n / 60, "s")
