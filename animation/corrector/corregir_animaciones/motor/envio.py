"""Saca una corrección de Blender: borrador, visor del juego y aprobación. Quién es el dueño del clip lo sabe `clips/clips.py`."""
import json
import os
import subprocess

import bpy
import numpy as np

from . import curvas as K
from . import manijas as M
from . import poses as P

CORRECTOR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.realpath(__file__))))
TALLER = os.path.dirname(CORRECTOR)
PERSONAJES = os.environ.get("PERSONAJES", os.path.join(TALLER, "personajes"))
GODOT = os.path.join(os.path.dirname(os.path.dirname(TALLER)), "godot-vfx-sfx")
TRABAJO = os.path.join(CORRECTOR, "work")


def cuerpo():
    """El archivo dice de quién son sus clips: lo anota `traer.py` en la escena."""
    return bpy.context.scene["cuerpo"], bpy.context.scene["fuente"]


def marcas():
    de, fuente = cuerpo()
    ruta = os.path.join(PERSONAJES, de, "export", fuente + "_markers.json")
    if not os.path.exists(ruta):             # un borrador de `generador/` no trae marcas
        return {}
    with open(ruta, encoding="utf-8") as fh:
        return json.load(fh)["clips"]


def marcas_de(original):
    """Las del clip que trae el `.blend`. Si ya hay una corrección aprobada, `export/` tiene las de ésa y no las suyas."""
    clip = original.get("clip", original.name)
    ruta = os.path.join(PERSONAJES, cuerpo()[0], "a_mano", "original", clip + ".npz")
    if os.path.exists(ruta):
        with np.load(ruta) as z:
            if len(z["Hips|translation"]) == K.largo(original) + 1:
                return json.loads(str(z["datos"]))["marcas"] or {}
    return marcas().get(clip.removesuffix("-loop"), {})


def correr(*orden):
    """Devuelve el error, o una cadena vacía."""
    r = subprocess.run(["python3", *orden], capture_output=True, text=True, cwd=TALLER)
    return "" if r.returncode == 0 else (r.stderr.strip() or r.stdout.strip() or orden[0] + " falló")


def ruta_borrador(accion):
    return os.path.join(TRABAJO, "borradores", accion.name + ".npz")


def crudo(ob, accion, como=None, carpeta=None):
    """El borrador en crudo. `como`: el clip del que toma el esqueleto, si éste todavía no existe en la biblioteca. Cuánto se mueve cada hueso desde su reposo, en los ejes de glTF: no depende de cómo Blender orienta los huesos."""
    huesos, n = [*M.del_juego(ob), M.RUMBO], K.largo(accion) + 1
    P.mostrar(ob, accion)
    G = P.muestrear(ob, huesos, range(n))
    a, b = np.array(M.DE_GLTF.inverted()), np.array(M.DE_GLTF)
    fuera = {}
    for h in huesos:
        reposo = np.linalg.inv(np.array(ob.data.bones[h].matrix_local))
        fuera[h] = np.array([a @ np.array(m) @ reposo @ b for m in G[h]], np.float32)
    papel = {p.papel: p.cuadro for p in accion.golpe_poses}
    original = bpy.data.actions.get(accion["origen"])
    origen = original.get("clip", accion["origen"]) if original else accion["origen"]
    datos = dict(clip=accion.name, origen=origen, cuerpo=cuerpo()[0], corte=papel.get("CORTE"), recupera=papel.get("FIN"), como=como)
    ruta = os.path.join(carpeta or os.path.join(TRABAJO, "crudo"), accion.name + ".npz")
    os.makedirs(os.path.dirname(ruta), exist_ok=True)
    np.savez_compressed(ruta, datos=json.dumps(datos), **fuera)
    return ruta


def al_taller(accion):
    """La corrección pasa a ser la que se exporta de ese clip, y el taller de Godot la recibe. Trabaja sobre una copia: el `.blend` no se guarda."""
    escena = bpy.context.scene
    bpy.data.actions[accion["origen"]]["elegida"] = accion.name
    copia = os.path.join(TRABAJO, escena["fuente"] + "_copia.blend")
    os.makedirs(TRABAJO, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=copia, copy=True, compress=True)
    r = subprocess.run([bpy.app.binary_path, "-b", "--factory-startup", "--python-exit-code", "1", copia, "--python",
                        os.path.join(TALLER, "generador", escena["generador"]), "--", "exportar", "--si"], capture_output=True, text=True)
    os.remove(copia)
    if r.returncode:
        return "No se pudo exportar: " + (r.stderr.strip() or r.stdout.strip())[-300:]
    return correr(os.path.join(GODOT, "factory", "characters.py"), "receive", cuerpo()[0])


def borrador(ob, accion):
    return correr(os.path.join(CORRECTOR, "pistas.py"), crudo(ob, accion), ruta_borrador(accion))


def aprobar(accion):
    return correr(os.path.join(TALLER, "clips", "clips.py"), "aprobar", ruta_borrador(accion))


def al_visor():
    return correr(os.path.join(CORRECTOR, "visor_duelo.py"))


def abrir_visor(clip):
    subprocess.Popen(["bash", os.path.join(CORRECTOR, "visor_duelo.sh"), clip.removeprefix("longsword-")], start_new_session=True)
