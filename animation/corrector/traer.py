"""Arma `personajes/humano/humano_longsword.blend`: el cuerpo, su espada, los clips de espada larga de `export/` y las manijas.

    blender -b --factory-startup --python-exit-code 1 --python corrector/traer.py

Con `-- --pisar` rehace el archivo y se pierden las correcciones que tenga sin aprobar. Hace falta si el generador cambió los clips.
"""
import json
import os
import struct
import sys

import bpy
from mathutils import Matrix

AQUI = os.path.dirname(os.path.abspath(__file__))
PERSONAJE, FUENTE = "humano", "humano_longsword"
CARPETA = os.path.join(os.path.dirname(AQUI), "personajes", PERSONAJE)
SALIDA = os.path.join(CARPETA, FUENTE + ".blend")
CLIPS, CUERPO, ESPADA = (os.path.join(CARPETA, *r) for r in (("export", FUENTE + ".glb"), ("modelo", "barbarian.glb"), ("modelo", "longsword.glb")))
sys.path.insert(0, AQUI)
import corregir_animaciones  # noqa: E402
from corregir_animaciones.motor import armar, curvas  # noqa: E402
from corregir_animaciones.motor import manijas as M  # noqa: E402


def traer(ruta):
    antes = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=ruta)
    return [o for o in bpy.data.objects if o not in antes]


def union_de(ruta, hueso):
    """La pose de reposo de un hueso, en los ejes de glTF."""
    with open(ruta, "rb") as fh:
        crudo = fh.read()
    n = struct.unpack("<I", crudo[12:16])[0]
    j = json.loads(crudo[20:20 + n])
    piel = j["skins"][0]
    i = next(i for i, k in enumerate(piel["joints"]) if j["nodes"][k]["name"] == hueso)
    v = j["bufferViews"][j["accessors"][piel["inverseBindMatrices"]]["bufferView"]]
    m = struct.unpack_from("<16f", crudo, 28 + n + v.get("byteOffset", 0) + 64 * i)
    return Matrix([m[k:k + 4] for k in range(0, 16, 4)]).transposed().inverted()


def main():
    if os.path.exists(SALIDA) and "--pisar" not in sys.argv:
        sys.exit("ya existe el archivo; para rehacerlo: -- --pisar")
    bpy.ops.wm.read_factory_settings(use_empty=True)
    corregir_animaciones.register()
    escena = bpy.context.scene
    escena.render.fps = M.FPS
    escena["cuerpo"], escena["fuente"] = PERSONAJE, FUENTE
    clips = traer(CLIPS)
    ob = next(o for o in clips if o.type == "ARMATURE")
    ob.name = "HumanRig"
    for a in bpy.data.actions:
        a["clip"], a.use_fake_user = a.name, True
    for pista in list(ob.animation_data.nla_tracks):
        ob.animation_data.nla_tracks.remove(pista)
    curvas.asignar(ob, None)
    cuerpo = traer(CUERPO)
    otro = next(o for o in cuerpo if o.type == "ARMATURE")
    for o in cuerpo:
        if o.type != "MESH" or not any(m.type == "ARMATURE" for m in o.modifiers):
            continue
        o.parent = ob
        next(m for m in o.modifiers if m.type == "ARMATURE").object = ob
        clips.append(o)
    for a in [a for a in bpy.data.actions if not a.get("clip")]:
        bpy.data.actions.remove(a)
    espada = traer(ESPADA)[0]
    union = union_de(CLIPS, "Weapon")
    espada.data.transform(M.DE_GLTF @ union @ M.DE_GLTF.inverted())
    espada.vertex_groups.new(name="Weapon").add(range(len(espada.data.vertices)), 1, "REPLACE")
    espada.modifiers.new("Esqueleto", "ARMATURE").object = ob
    espada.parent = ob
    for o in [otro, *[o for o in bpy.data.objects if o.name.startswith(("Icosphere", "dummy"))]]:
        bpy.data.objects.remove(o)
    ob.data.pose_position = "POSE"
    armar.construir(ob, union)
    escena_de_trabajo(ob)
    bpy.data.orphans_purge(do_recursive=True)
    bpy.ops.wm.save_as_mainfile(filepath=SALIDA, compress=True)


def escena_de_trabajo(ob):
    """Las mallas no se pueden elegir: sólo se tocan las manijas."""
    for o in bpy.data.objects:
        if o.type == "MESH":
            o.hide_select = True
    bpy.context.scene.tool_settings.use_keyframe_insert_auto = True


if __name__ == "__main__":
    main()
