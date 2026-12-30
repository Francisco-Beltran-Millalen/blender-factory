"""En qué categoría cae cada clip de la biblioteca (`categorias.toml`) y de qué glb sale. Sin Blender.

Hay una biblioteca por cuerpo: `CUERPO=humano` elige la del humano y `orca` la de la orca; sin nada, la del goblin.
"""
import fnmatch
import json
import os
import struct
import tomllib

AQUI = os.path.dirname(os.path.abspath(__file__))
CUERPO = os.environ.get("CUERPO", "goblin")
EXPORTA = os.path.join(os.path.dirname(AQUI), "personajes", CUERPO, "export")
FUENTES = {
    "goblin": ("goblin", "goblin_parkour", "goblin_magia", "goblin_heroic", "goblin_extra"),
    "humano": ("humano_longsword", "humano_heroic", "humano_extra", "humano_axe", "humano_greataxe", "humano_longbow"),
    "orca": ("orca_marcha",),
}[CUERPO]
with open(os.path.join(AQUI, "categorias.toml"), "rb") as fh:
    CATEGORIAS = [c for c in tomllib.load(fh)["categoria"] if CUERPO in c.get("cuerpos", ["goblin"])]


def base(clip):
    """El nombre sin `-loop` ni `-r`: el espejo se clasifica como el original."""
    return clip.removesuffix("-loop").removesuffix("-r")


def espejo(clip):
    return clip.removesuffix("-loop").endswith("-r")


def clasificar(clip):
    """(categoría, grupo, descripción)"""
    nombre = base(clip)
    for c in CATEGORIAS:
        if any(fnmatch.fnmatchcase(nombre, p) for p in c["patrones"]):
            for patron, grupo, texto in c["grupos"]:
                if fnmatch.fnmatchcase(nombre, patron):
                    return c["nombre"], grupo, texto
            raise LookupError("%s: `%s` no tiene grupo para este clip" % (clip, c["nombre"]))
    raise LookupError("%s: ninguna categoría de categorias.toml lo reconoce" % clip)


def clips_de(fuente):
    with open(os.path.join(EXPORTA, fuente + ".glb"), "rb") as fh:
        largo = struct.unpack("<5I", fh.read(20))[3]
        return [a["name"] for a in json.loads(fh.read(largo))["animations"]]


def reparto():
    """{categoría: (fuente, [clips])}. Una categoría sale de un solo glb, y ningún clip se repite."""
    todo, vistos = {}, set()
    for fuente in FUENTES:
        for clip in clips_de(fuente):
            corto = clip.removesuffix("-loop")     # Godot quita `-loop` al importar
            if corto in vistos:
                raise LookupError("dos clips se llamarían igual: " + clip)
            vistos.add(corto)
            de, clips = todo.setdefault(clasificar(clip)[0], (fuente, []))
            if de != fuente:
                raise LookupError("%s: su categoría ya sale de %s" % (clip, de))
            clips.append(clip)
    return todo


if __name__ == "__main__":
    for nombre in [c["nombre"] for c in CATEGORIAS]:
        fuente, clips = reparto()[nombre]
        print("%-13s %-15s %3d clips" % (nombre, fuente, len(clips)))
