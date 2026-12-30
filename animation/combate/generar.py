"""Genera los clips de combate para el juego.

    python3 generar.py [barbarian goblin] [--clips a,b]

Escribe `<nombre>_extra.glb` y `<nombre>_extra_markers.json` en el juego y las medidas en `work/anim/`.
"""
import json
import os
import subprocess
import sys

sys.dont_write_bytecode = True
AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)
import numpy as np  # noqa: E402

import fichas_combos  # noqa: E402
import fuente  # noqa: E402
import generar_espada  # noqa: E402
from animar import Animador  # noqa: E402
from fichas import CLIPS  # noqa: E402
import fichas_pesado  # noqa: E402
from libre import crear  # noqa: E402
from glb import escribir  # noqa: E402
from motor import Cuerpo, quat  # noqa: E402

JUEGO = os.environ.get("JUEGO", os.path.normpath(os.path.join(AQUI, "..", "..", "..", "combat-godot")))


def pistas(cuerpo, cuadros):
    out = {}
    for i in cuerpo.piel:
        T = np.array([loc[0][i] for loc in cuadros])
        S = np.array([loc[2][i] for loc in cuadros])
        R = np.array([quat(loc[1][i]) for loc in cuadros])
        for k in range(1, len(R)):
            if R[k] @ R[k - 1] < 0:
                R[k] = -R[k]
        out[i] = (T, R, S)
    return out


def main():
    args = [x for x in sys.argv[1:] if x != "--si"]
    solo = None
    if "--clips" in args:
        k = args.index("--clips")
        solo = args[k + 1].split(",")
        del args[k:k + 2]
    for nombre in args or ["barbarian", "goblin"]:
        carpeta = os.path.join(JUEGO, "assets", "characters", nombre)
        cuerpo = Cuerpo(os.path.join(carpeta, nombre + ".glb"))
        anims, marcas, medidas = {}, {}, {}
        todos = dict(CLIPS, **fichas_pesado.CLIPS)
        previas = {}
        if nombre == "barbarian":
            previas = {"tajo": cuerpo.cuadro("2h-swing-left", 23),
                       "vertical": crear(cuerpo, fichas_pesado.PESADO, todos).cuadros()[0][36]}
            todos.update(fichas_combos.clips_espada({n: fuente.canales(cuerpo, x) for n, x in previas.items()}))
        for clip, ficha in todos.items():
            if solo and clip not in solo:
                continue
            a = crear(cuerpo, ficha, todos) if ficha.get("libre") else Animador(cuerpo, ficha)
            cuadros, extra = a.cuadros()
            if clip in fichas_combos.PREVIOS and previas:
                fuente.fundir(cuerpo, cuadros, previas[fichas_combos.PREVIOS[clip]], 10)
            medidas[clip] = dict(a.medir(cuadros, extra), cuadros=a.T, segundos=round(a.T / 60, 3))
            anims[clip] = pistas(cuerpo, cuadros)
            if "marks" in ficha:
                marcas[clip] = ficha["marks"]
            m = medidas[clip]
            print(f"{nombre:9} {clip:14} {a.T:3}c resb {m['resbalon_cm']:4.1f} mano {m['mano_cm']:4.1f} suela {m['suela_cm']:5.1f}@{m['suela_cuadro']:<2} "
                  f"hoja {m['hoja_min_cm']:5.0f} tirón {m['tiron_cm']:4.1f} salto {m['salto']} giro {m['giro']}", flush=True)
        if solo:
            escribir(os.path.join(JUEGO, "work", "anim", nombre + "_prueba.glb"), cuerpo.glb, anims)
            continue
        escribir(os.path.join(carpeta, nombre + "_extra.glb"), cuerpo.glb, anims)
        with open(os.path.join(carpeta, nombre + "_extra_markers.json"), "w", encoding="utf-8") as fh:
            json.dump({"fps": 60, "clips": marcas}, fh)
        with open(os.path.join(JUEGO, "work", "anim", nombre + "_medidas.json"), "w", encoding="utf-8") as fh:
            json.dump(medidas, fh, indent=1)
        generar_espada.generar(nombre)
        cuerpo_del_taller = {"barbarian": "humano"}.get(nombre, nombre)
        subprocess.run([sys.executable, os.path.join(AQUI, "..", "clips", "clips.py"), "publicar", cuerpo_del_taller, cuerpo_del_taller + "_extra",
                        os.path.join(carpeta, nombre + "_extra.glb"), *(["--si"] if "--si" in sys.argv else [])], check=True)


main()
