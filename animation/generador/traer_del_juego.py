"""Copia a `export/` los clips de combate que se empaquetan directo en combat-godot, con un nombre que no choque en la biblioteca.

    CUERPO=humano python3 generador/traer_del_juego.py        (lo llama biblioteca.sh)

En el juego la biblioteca hace de apellido (`sora/rise`, `longsword/rise`); en la carpeta compartida lo hace el prefijo (`heroic-rise`).
"""
import json
import os
import struct
import sys

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)
from categorias import CUERPO, EXPORTA  # noqa: E402

PERSONAJES = os.path.join(AQUI, "..", "..", "..", "combat-godot", "assets", "characters")
TRAE = {     # cuerpo: (archivo del juego, nombre en export/, prefijo)
    "goblin": (("goblin/goblin_sora", "goblin_heroic", "heroic-"), ("goblin/goblin_extra", "goblin_extra", "")),
    "humano": (("barbarian/barbarian_longsword", "humano_longsword", "longsword-"), ("barbarian/barbarian_heroic", "humano_heroic", "heroic-"),
               ("barbarian/barbarian_extra", "humano_extra", "")),
    "orca": (),     # la suya se genera aquí (`exportar_marcha.py`)
}[CUERPO]

for del_juego, nombre, prefijo in TRAE:
    with open(os.path.join(PERSONAJES, del_juego + ".glb"), "rb") as fh:
        crudo = fh.read()
    largo = struct.unpack("<I", crudo[12:16])[0]
    j = json.loads(crudo[20:20 + largo])
    for a in j["animations"]:
        a["name"] = prefijo + a["name"]
    texto = json.dumps(j, separators=(",", ":")).encode()
    texto += b" " * (-len(texto) % 4)
    resto = crudo[20 + largo:]
    with open(os.path.join(EXPORTA, nombre + ".glb"), "wb") as fh:
        fh.write(crudo[:8] + struct.pack("<II", 20 + len(texto) + len(resto), len(texto)) + b"JSON" + texto + resto)
    with open(os.path.join(PERSONAJES, del_juego + "_markers.json"), encoding="utf-8") as fh:
        marcas = json.load(fh)
    marcas["clips"] = {prefijo + n: m for n, m in marcas["clips"].items()}
    with open(os.path.join(EXPORTA, nombre + "_markers.json"), "w", encoding="utf-8") as fh:
        json.dump(marcas, fh, separators=(",", ":"))
