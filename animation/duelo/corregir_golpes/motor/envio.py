"""Lleva una corrección al juego: la pose de cada cuadro queda en `duelo/a_mano/` y `duelo/juntar.py` arma el archivo del juego."""
import json
import os
import subprocess

import bpy
import numpy as np

from . import curvas as K
from . import manijas as M
from . import poses as P

TALLER = os.path.dirname(os.path.dirname(os.path.dirname(os.path.realpath(__file__))))
ORIGEN = os.path.join(TALLER, "origen")


def marcas_del_juego():
    with open(os.path.join(ORIGEN, "barbarian_longsword_markers.json"), encoding="utf-8") as fh:
        return json.load(fh)["clips"]


def guardar(ob, accion):
    """Cuánto se mueve cada hueso desde su reposo, en los ejes de glTF: no depende de cómo Blender orienta los huesos."""
    huesos, n = [*M.del_juego(ob), M.RUMBO], K.largo(accion) + 1
    P.mostrar(ob, accion)
    G = P.muestrear(ob, huesos, range(n))
    a, b = np.array(M.DE_GLTF.inverted()), np.array(M.DE_GLTF)
    fuera = {}
    for h in huesos:
        reposo = np.linalg.inv(np.array(ob.data.bones[h].matrix_local))
        fuera[h] = np.array([a @ np.array(m) @ reposo @ b for m in G[h]], np.float32)
    papel = {p.papel: p.cuadro for p in accion.golpe_poses}
    origen = bpy.data.actions[accion["origen"]].get("clip", accion["origen"])
    datos = dict(clip=accion.name, origen=origen, corte=papel.get("CORTE"), recupera=papel.get("FIN"))
    carpeta = os.path.join(TALLER, "a_mano")
    os.makedirs(carpeta, exist_ok=True)
    np.savez_compressed(os.path.join(carpeta, accion.name + ".npz"), datos=json.dumps(datos), **fuera)


def juntar():
    """Devuelve el error, o una cadena vacía."""
    r = subprocess.run(["python3", os.path.join(TALLER, "juntar.py")], capture_output=True, text=True)
    return "" if r.returncode == 0 else (r.stderr.strip().splitlines() or ["juntar.py falló"])[-1]


def abrir_visor(clip):
    subprocess.Popen(["bash", os.path.join(TALLER, "ver.sh"), clip], start_new_session=True)
