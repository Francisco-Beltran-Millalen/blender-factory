"""Un golpe son tres piezas que se usan por separado: `telegraph` (avisa), `strike` (pega) y `recovery` (vuelve a una postura).

    python3 clips/piezas.py <cuerpo> <clip> <set>        corta un golpe y lo guarda en `clips/oficial/<set>.glb`

Las piezas van sobre un esqueleto neutro: sólo los huesos humanoides y `Weapon`. Las ayudas de cada cuerpo (hombros, falda, orejas) no son
movimiento: las pone cada cuerpo al recibir la pieza (`retarget/pieza.py`). Cada pieza parte con `Root` en el origen, y el último cuadro de
una es el primero de la siguiente.
"""
import json
import os
import re
import sys

import numpy as np

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)
from archivo_glb import FPS, Archivo  # noqa: E402
from clips import Cuerpo, corto, escribir_json, leer_json  # noqa: E402

OFICIAL = os.environ.get("OFICIAL", os.path.join(AQUI, "oficial"))
FASES = ("telegraph", "strike", "recovery")
DEL_CUERPO = re.compile(r"Fix|Half|Skirt|Tabard|Ear|Tail")


def neutro(ruta, salida):
    """El mismo esqueleto sin los huesos de ayuda y sin clips."""
    g = Archivo(ruta)
    j, piel = g.j, g.j["skins"][0]
    fuera = {i for i, n in enumerate(g.nodos) if DEL_CUERPO.search(n.get("name", ""))}
    mal = [g.nodos[h]["name"] for i in fuera for h in g.nodos[i].get("children", []) if h not in fuera]
    assert not mal, f"de un hueso de ayuda cuelga {mal}"
    uniones = g._valores(piel["inverseBindMatrices"])
    quedan = [k for k, n in enumerate(piel["joints"]) if n not in fuera]
    assert g.nodos[piel["joints"][0]]["name"] == "Root" and quedan[0] == 0
    piel["inverseBindMatrices"] = g._agregar(uniones[quedan], "MAT4")
    nuevo = {v: i for i, v in enumerate(i for i in range(len(g.nodos)) if i not in fuera)}
    piel["joints"] = [nuevo[piel["joints"][k]] for k in quedan]
    if "skeleton" in piel:
        piel["skeleton"] = nuevo[piel["skeleton"]]
    for n in g.nodos:
        if "children" in n:
            n["children"] = [nuevo[h] for h in n["children"] if h not in fuera]
    j["nodes"] = [n for i, n in enumerate(g.nodos) if i not in fuera]
    for s in j["scenes"]:
        s["nodes"] = [nuevo[i] for i in s["nodes"]]
    j["animations"] = []
    g.guardar(salida)


def al_origen(p):
    """La pieza parte con `Root` en el origen y mirando al frente; lo que avanza y gira dentro de ella queda."""
    p = {k: v.astype(float).copy() for k, v in p.items()}
    q0 = p["Root|rotation"][0]
    assert abs(q0[3]) > .9999, "el clip gira: hay que llevar también el rumbo al origen"
    p["Root|translation"] -= p["Root|translation"][0]
    return {k: v.astype(np.float32) for k, v in p.items()}


def apoyos(tramos, a, b):
    r = []
    for d, h in tramos:
        d, h = max(d, a / FPS), min(h, b / FPS)
        if h - d > 2 / FPS:
            r.append([round(d - a / FPS, 4), round(h - a / FPS, 4)])
    return r


def cortar(clip, pistas, marcas):
    n = len(pistas["Hips|translation"])
    bordes = [0, marcas["release"], marcas["recover"], n - 1]
    fuera = {}
    for fase, a, b in zip(FASES, bordes, bordes[1:]):
        p = al_origen({k: v[a:b + 1] for k, v in pistas.items() if not DEL_CUERPO.search(k)})
        fuera[f"{corto(clip)}-{fase}"] = p, {k: apoyos(marcas.get(k, []), a, b) for k in ("foot-l", "foot-r")}
    return fuera


def main():
    cuerpo, clip, cual = sys.argv[1:]
    f = Cuerpo(cuerpo).exigir(clip)
    os.makedirs(OFICIAL, exist_ok=True)
    ruta = os.path.join(OFICIAL, cual + ".glb")
    if not os.path.exists(ruta):
        neutro(f.ruta, ruta)
    g = Archivo(ruta)
    tabla = leer_json(ruta[:-4] + "_markers.json", {"fps": FPS, "clips": {}})
    for nombre, (p, m) in cortar(clip, f.glb.leer(clip), f.marcas[corto(clip)]).items():
        g.poner(nombre, p)
        tabla["clips"][nombre] = m
        print(f"{nombre}: {(len(p['Hips|translation']) - 1) / FPS:.2f} s, avanza {p['Root|translation'][-1, 2]:+.2f} m, apoya {m}")
    g.guardar()
    escribir_json(ruta[:-4] + "_markers.json", tabla, separators=(",", ":"))


if __name__ == "__main__":
    main()
