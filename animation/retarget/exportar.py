"""El cuerpo nuevo con sus clips en glb, para el juego y para `generador/revisar_cuerpo.py`.

    blender -b --factory-startup --python retarget/exportar.py -- humano combate sword-2h sword-shield bow

Escribe `personajes/<cuerpo>/export/<cuerpo>_<grupo>.glb`.
"""
import json
import os
import sys
import tomllib

import bpy

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import agarres as A  # noqa: E402

AQUI = os.path.dirname(os.path.abspath(__file__))
ANIMACION = os.path.dirname(AQUI)
nombre, grupo, *categorias = sys.argv[sys.argv.index("--") + 1:]
with open(os.path.join(AQUI, "cuerpos.toml"), "rb") as fh:
    datos = tomllib.load(fh)[nombre]
with open(os.path.join(ANIMACION, "personajes", "goblin", "biblioteca", "manifest.json"), encoding="utf-8") as fh:
    clips = [c for c in json.load(fh)["clips"] if c["category"] in categorias]
carpeta = os.path.join(ANIMACION, "personajes", nombre)
bpy.ops.wm.open_mainfile(filepath=os.path.join(carpeta, nombre + ".blend"), load_ui=False)
rig = bpy.data.objects[datos["esqueleto"]]
rig.animation_data_create().action = None
for c in clips:
    accion = bpy.data.actions[c["name"]]
    pista = rig.animation_data.nla_tracks.new()
    pista.name = c["name"]
    pista.strips.new(c["name"], 0, accion).action_slot = accion.slots[0]
armas = A.poner_armas(rig, os.path.join(carpeta, "agarres.json")) if grupo == "combate" else {}     # todas: el juego muestra la que toca
rig.data.bones["Root"].use_deform = True
bpy.context.scene.render.fps = 60
for o in bpy.data.objects:
    o.select_set(o is rig or o.name in datos["piezas"] or o in armas.values())
bpy.context.view_layer.objects.active = rig
os.makedirs(os.path.join(carpeta, "export"), exist_ok=True)
ruta = os.path.join(carpeta, "export", "%s_%s.glb" % (nombre, grupo))
bpy.ops.export_scene.gltf(filepath=ruta, export_format="GLB", use_selection=True, export_animations=True,
                          export_animation_mode="NLA_TRACKS", export_force_sampling=True, export_optimize_animation_size=False,
                          export_skins=True, export_yup=True, export_def_bones=True)
print("EXPORTADO", len(clips), "clips", os.path.getsize(ruta) // 1024, "KB", ruta)
