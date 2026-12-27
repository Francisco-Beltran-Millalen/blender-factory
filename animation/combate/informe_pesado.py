"""Medidas del pesado vertical de la espada para los dos cuerpos: `python3 informe_pesado.py`."""
import json
import os
import sys

sys.dont_write_bytecode = True
AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)
import numpy as np  # noqa: E402

import medir2  # noqa: E402
from fichas_pesado import CLIPS, PESADO  # noqa: E402
from libre import crear  # noqa: E402
from motor import Cuerpo  # noqa: E402

JUEGO = os.environ.get("JUEGO", os.path.normpath(os.path.join(AQUI, "..", "..", "..", "combat-godot")))
salida = {}
for nombre in ("barbarian", "goblin"):
    c = Cuerpo(os.path.join(JUEGO, "assets", "characters", nombre, nombre + ".glb"))
    largo = c.espada_local[:, 2]
    arma = dict(largo=(float(largo.min()), float(largo.max())), cabeza=float(largo.max()) * .85,
                filo=(float(largo.max()) * .2, float(largo.max()), 0.0))
    a = crear(c, PESADO, CLIPS)
    cuadros, extra = a.cuadros()
    m = dict(a.medir(cuadros, extra), **medir2.medir(c, cuadros, PESADO, arma))
    m["mano_cm"] = medir2.mano_izquierda(c, cuadros)
    m["guardia_cm"] = [medir2.guardia_exacta(c, cuadros[k], c.guardia) for k in (0, -1)]
    h = crear(c, CLIPS["2h-heavy-up-hold-loop"], CLIPS).cuadros()[0]
    m["espera_vs_windup_cm"] = medir2.guardia_exacta(c, h[0], cuadros[23])
    P = [c.fk(x)[0] for x in cuadros]
    m["giro_cadera_pecho"] = []
    for k in (0, 23, 30, 36, 44):
        G = c.fk(cuadros[k])[1]
        g = [medir2.orto(G[c.n[h_]]) @ medir2.orto(c.Gg[c.n[h_]]).T for h_ in ("Hips", "Chest")]
        m["giro_cadera_pecho"].append((k, [round(float(np.degrees(np.arctan2(*(R @ [0, 0, 1.0])[[0, 2]])))) for R in g],
                                       round(float(P[k][c.n["Hips"]][2]), 2), round(float(P[k][c.n["Hips"]][1]), 2)))
    salida[nombre] = m
    print(nombre, json.dumps({k: v for k, v in m.items() if k not in ("salto", "giro")}))
with open(os.path.join(JUEGO, "work", "anim2", "pesado_medidas.json"), "w", encoding="utf-8") as fh:
    json.dump(salida, fh, indent=1)
