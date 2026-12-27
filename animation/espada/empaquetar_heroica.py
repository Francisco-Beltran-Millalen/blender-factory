"""Lleva los clips de `heroica.py` a la biblioteca `heroic` del bárbaro (o los de `sora.py` a la `sora` del goblin) de combat-godot, con las fases en `_markers.json`.

    python3 espada/empaquetar_heroica.py [sora | hacha_doble | hacha_una_mano | arco]        (antes: espada/serie_heroica.py)
"""
import glob
import json
import os
import subprocess
import sys
from concurrent.futures import ProcessPoolExecutor

import numpy as np

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)
import clips_nuevos as nuevos  # noqa: E402
import empaquetar as E  # noqa: E402

JUEGOS = {"heroica": ("barbarian", "heroic"), "sora": ("goblin", "sora"), "hacha_doble": ("barbarian", "greataxe"), "hacha_una_mano": ("barbarian", "axe"), "arco": ("barbarian", "bow")}      # módulo de fichas: (cuerpo, biblioteca)
MODULO = sys.argv[1] if len(sys.argv) > 1 else "heroica"
CUERPO, BIBLIOTECA = JUEGOS[MODULO]
RESUELTOS = os.path.join(AQUI, "work", MODULO)
CARPETA = os.path.join(os.path.dirname(E.CARPETA), CUERPO)


def fichas():
    """Los tiempos de cada ficha. `heroica.py` importa Blender, así que se leen dentro de él."""
    codigo = ("import sys, json; sys.path.insert(0, %r)\nfrom %s import FICHAS\n"
              "print('FICHAS' + json.dumps({n: dict(corte=f.get('corte'), aire='aire' in f, golpes=f.get('golpes', [])) for n, f in FICHAS.items()}))") % (AQUI, MODULO)
    fuera = subprocess.run(["blender", "-b", "--python-exit-code", "1", "--python-expr", codigo], check=True, capture_output=True, text=True).stdout
    return json.loads(next(l for l in fuera.splitlines() if l.startswith("FICHAS"))[6:])


def main():
    datos, clips, marcas = fichas(), {}, {}
    for ruta in sorted(glob.glob(os.path.join(RESUELTOS, "*.glb")), key=os.path.getmtime):
        g = E.Archivo(ruta)
        for n in set(g.clips()) & set(datos):
            p = g.leer(n)
            largo = max(len(v) for v in p.values())
            clips[n] = {k: np.repeat(v[:1], largo, 0) if len(v) < largo else v.copy() for k, v in p.items()}
    faltan = set(datos) - set(clips)
    if faltan:
        sys.exit("sin resolver (espada/serie_heroica.py): " + ", ".join(sorted(faltan)))
    ref = E.Archivo(os.path.join(AQUI, "slashes", "longsword_slashes.glb") if CUERPO == "barbarian" else max(glob.glob(os.path.join(RESUELTOS, "*.glb")), key=os.path.getmtime))
    base = E.base_con_arma(ref, CUERPO)
    for n, f in datos.items():
        p, ficha = clips[n], n.removesuffix("-loop")
        marcas[ficha] = {"foot-l": [], "foot-r": []} if f["aire"] else E.pisadas(ref, p)
        if f["corte"] and n not in ("parry", "bounce"):
            marcas[ficha].update(windup=0, release=E.cuadro(f["corte"][0]), recover=E.cuadro(f["corte"][1]))
        E.recorrido(p)
    if "block" in clips:
        clips["block-hold-loop"] = nuevos.quieto(clips["block"], E.guardia, 2.0)
        marcas["block-hold"] = {"foot-l": [[0.0, 2.0]], "foot-r": [[0.0, 2.0]]}
    otra = {"spin-finisher": [.44], "air-spin": [.36]} if MODULO == "heroica" else {n: f["golpes"] for n, f in datos.items()}
    for n, veces in otra.items():                           # cada pasada de la hoja que vuelve a herir
        marcas[n.removesuffix("-loop")].update({"swing%d" % (i + 2): E.cuadro(t) for i, t in enumerate(veces)})
    nodo = {n.get("name"): i for i, n in enumerate(base.j["nodes"])}
    anims = {}
    with ProcessPoolExecutor(6, initializer=E.H.preparar, initargs=(CUERPO,)) as reparto:
        for (n, p), extra in zip(clips.items(), reparto.map(E.H.trabajo, clips.values())):
            p.update(extra)
            largo = len(p["Hips|translation"])
            anims[n] = {}
            for h in sorted({k.split("|")[0] for k in p} & set(nodo), key=nodo.get):
                quieto = np.repeat([base.j["nodes"][nodo[h]].get("translation", [0, 0, 0])], largo, 0)
                anims[n][nodo[h]] = (p.get(h + "|translation", quieto), p[h + "|rotation"], p.get(h + "|scale", np.ones((largo, 3), np.float32)))
    E.escribir(os.path.join(CARPETA, "%s_%s.glb" % (CUERPO, BIBLIOTECA)), base, anims, compacto=True)
    with open(os.path.join(CARPETA, "%s_%s_markers.json" % (CUERPO, BIBLIOTECA)), "w", encoding="utf-8") as fh:
        json.dump({"fps": E.FPS, "clips": marcas}, fh, separators=(",", ":"))
    for n, p in clips.items():
        print("%-16s %.2f s, avanza %+.2f m, hoja x%.2f" % (n, len(p["Hips|translation"]) / E.FPS, p["Root|translation"][-1, 2], p["Weapon|scale"].max()),
              {k: v for k, v in marcas.get(n, {}).items() if k in ("release", "recover")})


if __name__ == "__main__":
    main()
