"""Qué clip es el espejo de cuál, y cuáles faltan por corregir. Sale de los nombres y de `export/<cuerpo>_states.json`."""
import json
import os

import bpy

CAMBIA = {"left": "right", "right": "left"}
CICLO = "-loop"
TENTATIVA = "tentativa"
PRUEBA = "prueba-"          # clips unidos para verlos y corregirlos seguidos (`generador/unir.py`): no van al juego


def par(clip):
    """El mismo movimiento hacia el otro lado. Sin lado en el nombre, el que parte con el otro pie (`-r`); un ciclo sin lado es su propio par."""
    partes = clip.split("-")
    if any(p in CAMBIA for p in partes):
        return "-".join(CAMBIA.get(p, p) for p in partes)
    if clip.endswith(CICLO):
        return clip
    return clip.removesuffix("-r") if clip.endswith("-r") else clip + "-r"


def elegida(clip):
    """La corrección que el juego recibe de este clip."""
    a = bpy.data.actions.get(clip)
    return bpy.data.actions.get(a.get("elegida", "")) if a else None


def correccion(clip):
    """La corrección que le toca a un clip, y si va en espejo: el que no tiene la suya toma la de su par."""
    otro = par(clip)
    if elegida(clip) or otro == clip:
        return elegida(clip), False
    return elegida(otro), True


def estados():
    """{clip: estado} de los clips de este archivo, como los anota `clips/clips.py`."""
    escena = bpy.context.scene
    ruta = os.path.join(os.path.dirname(bpy.data.filepath), "export", f"{escena.get('cuerpo')}_states.json")
    if not os.path.exists(ruta):
        return {}
    with open(ruta, encoding="utf-8") as fh:
        return json.load(fh).get(f"{escena.get('fuente')}.glb", {})


def por_revisar():
    """Los clips tentativos, uno por par: el que ya tiene corrección o, si empatan, el de la derecha y sin `-r`."""
    def orden(clip):
        return elegida(clip) is None, "left" in clip.split("-"), clip
    vivos = [c for c, e in estados().items() if e == TENTATIVA and c in bpy.data.actions]
    return sorted({min((c, par(c)), key=orden) if par(c) in vivos else c for c in vivos})


def pruebas():
    return sorted(a.name for a in bpy.data.actions if a.name.startswith(PRUEBA))


def tramos(accion):
    """[(cuadro en que empieza, clip)] de una prueba."""
    return json.loads(accion.get("tramos", "[]")) if accion else []
