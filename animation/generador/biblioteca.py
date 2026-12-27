"""Biblioteca de animaciones del goblin sin el modelo, para compartir y hacer retarget: una categoría por corrida.

    generador/biblioteca.sh                                                       todo: exportar, vistas, catálogo y revisión
    blender -b --factory-startup --python generador/biblioteca.py -- magic        sólo una categoría

Lee los glb ya exportados (`categorias.py` dice cuál), deja sólo los huesos del perfil humanoide de Godot
(`SkeletonProfileHumanoid`, que usa los mismos nombres que el Humanoid de Unity) y escribe en `BIBLIOTECA/<categoría>/`:
`<categoría>.glb` con todos los clips juntos, y `glb/`, `fbx/` y `bvh/` con un archivo por clip. Lo que midió de cada clip
queda en `clips.json`, de donde `catalogo.py` arma el manifiesto y lo borra.
"""
import json
import math
import os
import sys

import bpy
from bpy_extras import anim_utils

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)
from categorias import EXPORTA, reparto  # noqa: E402

SALIDA = os.environ["BIBLIOTECA"]
FPS = 60
QUIETO_M = 0.001
HUMANOIDE = {
    "Root", "Hips", "Spine", "Chest", "UpperChest", "Neck", "Head", "LeftEye", "RightEye", "Jaw",
    "LeftShoulder", "LeftUpperArm", "LeftLowerArm", "LeftHand", "RightShoulder", "RightUpperArm", "RightLowerArm",
    "RightHand", "LeftUpperLeg", "LeftLowerLeg", "LeftFoot", "LeftToes", "RightUpperLeg", "RightLowerLeg",
    "RightFoot", "RightToes",
    *(lado + dedo + hueso for lado in ("Left", "Right") for dedo in ("Index", "Middle", "Ring", "Little")
      for hueso in ("Proximal", "Intermediate", "Distal")),
    *(lado + "Thumb" + hueso for lado in ("Left", "Right") for hueso in ("Metacarpal", "Proximal", "Distal")),
    "Weapon",     # sólo en los clips cuya espada se mueve aparte de la mano: se alarga, gira o sale volando
}
FORMATOS = ("glb", "fbx", "bvh")


def cargar(fuente):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    escena = bpy.context.scene
    escena.render.fps, escena.render.fps_base = FPS, 1.0
    bpy.ops.import_scene.gltf(filepath=os.path.join(EXPORTA, fuente + ".glb"))
    rig = next(o for o in bpy.data.objects if o.type == "ARMATURE")
    for objeto in [o for o in bpy.data.objects if o is not rig]:
        bpy.data.objects.remove(objeto)
    rig.animation_data.action = None
    for pista in list(rig.animation_data.nla_tracks):
        rig.animation_data.nla_tracks.remove(pista)
    return rig


def dejar_humanoide(rig):
    sobran = [b.name for b in rig.data.bones if b.name not in HUMANOIDE]
    bpy.context.view_layer.objects.active = rig
    rig.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    for nombre in sobran:
        rig.data.edit_bones.remove(rig.data.edit_bones[nombre])
    bpy.ops.object.mode_set(mode="OBJECT")
    caminos = tuple('pose.bones["%s"]' % nombre for nombre in sobran)
    for accion in bpy.data.actions:
        bolsa = anim_utils.action_get_channelbag_for_slot(accion, accion.slots[0])
        for curva in [c for c in bolsa.fcurves if c.data_path.startswith(caminos)]:
            bolsa.fcurves.remove(curva)
    return sobran


def activar(rig, accion):
    rig.animation_data.action = accion
    rig.animation_data.action_slot = accion.slots[0]
    inicio, fin = (round(f) for f in accion.frame_range)
    escena = bpy.context.scene
    escena.frame_start, escena.frame_end = inicio, fin
    return inicio, fin


def ruta_de(carpeta, accion, formato):
    return os.path.join(carpeta, formato, accion.name + "." + formato)


def exportar_glb(rig, acciones, ruta):
    """Por pistas, que es como el clip conserva su nombre: con la acción activa salía `Animation`, y Godot perdía el ciclo."""
    rig.animation_data.action = None
    pistas = []
    for accion in acciones:
        pista = rig.animation_data.nla_tracks.new()
        pista.name = accion.name
        inicio, fin = (round(f) for f in accion.frame_range)
        tira = pista.strips.new(accion.name, inicio, accion)
        tira.action_slot = accion.slots[0]
        tira.action_frame_start, tira.action_frame_end = inicio, fin     # 125,9999 perdía el último cuadro
        tira.frame_start, tira.frame_end = inicio, fin
        pistas.append(pista)
    bpy.ops.export_scene.gltf(filepath=ruta, export_format="GLB", use_selection=True, export_animations=True,
                              export_animation_mode="NLA_TRACKS", export_force_sampling=True,
                              export_optimize_animation_size=False, export_yup=True)
    for pista in pistas:
        rig.animation_data.nla_tracks.remove(pista)


def exportar(rig, accion, carpeta):
    inicio, fin = activar(rig, accion)
    ruta = {formato: ruta_de(carpeta, accion, formato) for formato in FORMATOS}
    exportar_glb(rig, [accion], ruta["glb"])
    activar(rig, accion)
    bpy.context.scene.name = accion.name     # el clip del FBX se llama como la escena
    bpy.ops.export_scene.fbx(
        filepath=ruta["fbx"], use_selection=True, object_types={"ARMATURE"}, add_leaf_bones=False,
        bake_anim=True, bake_anim_use_all_actions=False, bake_anim_use_nla_strips=False,
        bake_anim_force_startend_keying=True, bake_anim_simplify_factor=0.0,
    )
    return inicio, fin, ruta


def exportar_bvh(rig, acciones):
    rig.rotation_mode = "XYZ"
    rig.rotation_euler = (-math.pi / 2.0, 0.0, 0.0)
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=False)
    for accion, carpeta in acciones:
        inicio, fin = activar(rig, accion)
        bpy.ops.export_anim.bvh(filepath=ruta_de(carpeta, accion, "bvh"), frame_start=inicio, frame_end=fin,
                                rotate_mode="ZXY")


def avance(rig, inicio, fin):
    """Lo que `Root` avanza y gira, en ejes de glTF (Y arriba, el frente es +Z), y si se mueve."""
    lugares, frentes = [], []
    for f in range(inicio, fin + 1):
        bpy.context.scene.frame_set(f)
        m = rig.matrix_world @ rig.pose.bones["Root"].matrix
        lugares.append(m.translation.copy())
        frentes.append(m.to_3x3())
    d = lugares[-1] - lugares[0]
    giro = (frentes[-1] @ frentes[0].inverted()).to_euler().z
    mueve = any((p - lugares[0]).length > QUIETO_M for p in lugares)
    return mueve, [round(d.x, 4), round(d.z, 4), round(-d.y, 4)], round(math.degrees(giro), 1)


def categoria(nombre):
    fuente, clips = reparto()[nombre]
    rig = cargar(fuente)
    dejar_humanoide(rig)
    carpeta = os.path.join(SALIDA, nombre)
    for formato in FORMATOS:
        os.makedirs(os.path.join(carpeta, formato))
    acciones, fichas = [bpy.data.actions[c] for c in sorted(clips)], []
    bpy.context.view_layer.objects.active = rig
    rig.select_set(True)
    for accion in acciones:
        inicio, fin, ruta = exportar(rig, accion, carpeta)
        mueve, camino, giro = avance(rig, inicio, fin)
        fichas.append(dict(name=accion.name, source=fuente, frames=fin - inicio + 1, seconds=round((fin - inicio) / FPS, 4),
                           root_motion=mueve, travel_m=camino, turn_degrees=giro,
                           files={f: os.path.relpath(r, SALIDA) for f, r in ruta.items()}))
    exportar_glb(rig, acciones, os.path.join(carpeta, nombre + ".glb"))
    exportar_bvh(rig, [(a, carpeta) for a in acciones])
    with open(os.path.join(carpeta, "clips.json"), "w", encoding="utf-8") as fh:
        json.dump(dict(bones=sorted(b.name for b in rig.data.bones), clips=fichas), fh)
    print("BIBLIOTECA", nombre, len(fichas), "clips")


for pedida in sys.argv[sys.argv.index("--") + 1:]:
    categoria(pedida)
