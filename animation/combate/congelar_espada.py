"""Guarda los troncos de donde parten los golpes de la espada, para que regenerarlos no dependa de sus fichas viejas.

    python3 congelar_espada.py <carpeta con barbarian_extra.glb y goblin_extra.glb originales>
"""
import os
import sys

sys.dont_write_bytecode = True
AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)
from glb import Glb, escribir  # noqa: E402

CLIPS = {"barbarian": ("2h-heavy-up", "2h-light-finish", "2h-heavy-rise", "2h-heavy-spin"), "goblin": ("2h-heavy-up",)}


def pistas(glb, nombre, indice):
    """Las pistas de un clip, con los índices de nodo del cuerpo `indice` = {nombre de hueso: nodo}."""
    out = {}
    for (nodo, ruta), (_, val) in glb.animacion(nombre).items():
        out.setdefault(indice[glb.j["nodes"][nodo]["name"]], {})[ruta] = val
    return {i: (v["translation"], v["rotation"], v["scale"]) for i, v in out.items()}


def main():
    juego = os.path.normpath(os.path.join(AQUI, "..", "..", "..", "combat-godot"))
    for cuerpo, clips in CLIPS.items():
        base = Glb(os.path.join(juego, "assets", "characters", cuerpo, cuerpo + ".glb"))
        indice = {n.get("name"): i for i, n in enumerate(base.j["nodes"])}
        viejo = Glb(os.path.join(sys.argv[1], cuerpo + "_extra.glb"))
        escribir(os.path.join(AQUI, f"fuente_espada_{cuerpo}.glb"), base, {n: pistas(viejo, n, indice) for n in clips})


if __name__ == "__main__":
    main()
