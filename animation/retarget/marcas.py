"""Las marcas de un cuerpo llevado desde el goblin: el retarget conserva los cuadros, así que valen las mismas.

    python3 retarget/marcas.py <cuerpo>        (lo llama `llevar.sh` al exportar)
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "clips"))
from clips import FPS, Cuerpo, corto, escribir_json  # noqa: E402

GRUPOS = ("combate", "movimiento", "magia", "parkour")

de, a = Cuerpo("goblin"), Cuerpo(sys.argv[1])
for f in a.fuentes:
    if f.nombre not in [f"{a.nombre}_{g}" for g in GRUPOS]:
        continue
    marcas = {}
    for clip in f.glb.clips():
        origen = de.donde(clip)
        if origen and corto(clip) in origen.marcas:
            if origen.glb.cuadros(clip) != f.glb.cuadros(clip):
                sys.exit(f"{clip}: no dura lo mismo que en el goblin")
            marcas[corto(clip)] = origen.marcas[corto(clip)]
    escribir_json(f.ruta_marcas, {"fps": FPS, "clips": marcas}, separators=(",", ":"))
    print(f.nombre, len(marcas), "clips con marcas")
