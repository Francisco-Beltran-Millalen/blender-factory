"""La orca con su marcha en glb, para el juego y para la biblioteca (`biblioteca.sh orca` lo corre primero).

    blender -b --factory-startup --python-exit-code 1 --python generador/exportar_marcha.py -- orca

Lee `<cuerpo>_marcha.blend` y `marcha.json`, que escribe `ocho_direcciones.py`, y deja en `personajes/<cuerpo>/export/`: el glb con todos
los clips, `_markers.json` (cuadros de despegue y caída) y `.json` (cuánto sube cada salto: no está en los huesos, lo pone el juego).
"""
import json
import os
import sys

import bpy

nombre = sys.argv[sys.argv.index("--") + 1]
carpeta = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "personajes", nombre)
with open(os.path.join(carpeta, "marcha.json"), encoding="utf-8") as fh:
    marcha = json.load(fh)
bpy.ops.wm.open_mainfile(filepath=os.path.join(carpeta, nombre + "_marcha.blend"), load_ui=False)
rig = next(o for o in bpy.data.objects if o.type == "ARMATURE")
rig.animation_data_create().action = None
for pista in list(rig.animation_data.nla_tracks):
    rig.animation_data.nla_tracks.remove(pista)
for clip, m in marcha.items():
    accion = bpy.data.actions[clip]
    pista = rig.animation_data.nla_tracks.new()
    pista.name = clip
    tira = pista.strips.new(clip, 0, accion)
    tira.action_slot = accion.slots[0]
    tira.action_frame_start, tira.action_frame_end = 0, m["cuadros"]
    tira.frame_start, tira.frame_end = 0, m["cuadros"]
rig.data.bones["Root"].use_deform = True
bpy.context.scene.render.fps, bpy.context.scene.render.fps_base = 60, 1.0
for o in bpy.data.objects:
    o.select_set(o is rig or (o.type == "MESH" and o.parent is rig))
bpy.context.view_layer.objects.active = rig
salida = os.path.join(carpeta, "export", nombre + "_marcha")
os.makedirs(os.path.dirname(salida), exist_ok=True)
bpy.ops.export_scene.gltf(filepath=salida + ".glb", export_format="GLB", use_selection=True, export_animations=True,
                          export_animation_mode="NLA_TRACKS", export_force_sampling=True, export_optimize_animation_size=False,
                          export_skins=True, export_all_influences=True, export_yup=True, export_def_bones=True)
saltos = {c.removesuffix("-loop"): m for c, m in marcha.items() if "alto_m" in m}
for final, datos in (
        ("_markers.json", {c: dict(takeoff=round(m["despega_s"] * 60), land=round(m["cae_s"] * 60)) for c, m in saltos.items()}),
        (".json", {c: dict(jump_height_m=m["alto_m"]) for c, m in saltos.items()})):
    with open(salida + final, "w", encoding="utf-8") as fh:
        json.dump(dict(fps=60, clips=datos), fh, separators=(",", ":"))
print("EXPORTADO", len(marcha), "clips", os.path.getsize(salida + ".glb") // 1024, "KB")
