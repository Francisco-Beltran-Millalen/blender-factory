"""Una vista animada de cada clip para el índice de la biblioteca: el goblin en tres cuartos, con sus armas y sus obstáculos.

    BIBLIOTECA=carpeta blender --gpu-backend opengl -b --factory-startup --python generador/vistas.py -- magic [de] [cada]

Escribe `<categoría>/preview/<clip>.webp`, a `VISTA_FPS` y a velocidad real. Los espejos no se dibujan: el índice da vuelta la
del original. `de` y `cada` reparten una categoría larga entre varios Blender.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile

import bpy
from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from categorias import CUERPO, EXPORTA, espejo, reparto  # noqa: E402

FPS, VISTA_FPS, LADO = 60, 15, 200
ARMAS = {"sword-2h": ("Espada2H",), "sword-shield": ("Espada1H", "Escudo"), "bow": ("Arco",)}
JUEGO = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "combat-godot", "assets")
VESTIDO = {"goblin": "characters/goblin/goblin.glb", "humano": "characters/barbarian/barbarian.glb"}.get(CUERPO)     # la orca ya trae el suyo
CON_HUESO_DE_ARMA = ("sword-heroic", "longsword")
MONTURA = {     # cómo cuelga la espada del hueso `Weapon`: ejes x, y, z y origen, como en `data/weapons/` del juego
    "goblin": ((0.191353, -0.776778, 0.0), (0.0, 0.0, 0.8), (-0.776778, -0.191353, 0.0), (-0.0038, 0.0518, 0.0)),
    "humano": ((-0.163765, 0.924738, -0.34357), (-0.902697, 0.0, 0.430277), (0.397893, 0.380604, 0.834758), (-0.027533, 0.10754, -0.034012)),
}.get(CUERPO)
CAMARA = Vector((-2.6, -3.0, 0.9)) * (1.45 if CUERPO == "orca" else 1.0)     # mide 1,95 m
categoria, *resto = sys.argv[sys.argv.index("--") + 1:]
de, cada = (int(x) for x in resto) if resto else (0, 1)
fuente, clips = reparto()[categoria]
destino = os.path.join(os.environ["BIBLIOTECA"], categoria, "preview")
os.makedirs(destino, exist_ok=True)
obstaculos, altos, marcas = {}, {}, {}
if os.path.exists(os.path.join(EXPORTA, fuente + ".json")):
    with open(os.path.join(EXPORTA, fuente + ".json"), encoding="utf-8") as fh:
        tabla = json.load(fh)["clips"]
    obstaculos = {k: v.get("obstacles", []) for k, v in tabla.items()}
    altos = {k: v["jump_height_m"] for k, v in tabla.items() if "jump_height_m" in v}
if altos:
    with open(os.path.join(EXPORTA, fuente + "_markers.json"), encoding="utf-8") as fh:
        marcas = json.load(fh)["clips"]



def traer(ruta):
    antes = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=os.path.join(JUEGO, ruta))
    return [o for o in bpy.data.objects if o not in antes]


def vestir(rig):
    """Los glb del combate vienen sin cuerpo: se les pone el del juego y, si hay hueso de arma, la espada pesada a él."""
    for o in [o for o in bpy.data.objects if o is not rig]:
        bpy.data.objects.remove(o)
    traidos = traer(VESTIDO)
    piel = [o for o in traidos if o.type == "MESH" and any(m.type == "ARMATURE" for m in o.modifiers)]
    for o in piel:
        o.parent = rig
        next(m for m in o.modifiers if m.type == "ARMATURE").object = rig
    for o in [o for o in traidos if o not in piel]:
        bpy.data.objects.remove(o)
    if categoria in CON_HUESO_DE_ARMA:
        x, y, z, origen = (Vector(v) for v in MONTURA)
        espada = next(o for o in traer("weapons/longsword.glb") if o.type == "MESH")
        espada.name = "Espada"
        for v in espada.data.vertices:
            a = Vector((v.co.x, v.co.z, -v.co.y))     # el importador la giró a Z arriba; la montura está en ejes de glTF
            v.co = rig.data.bones["Weapon"].matrix_local @ (x * a.x + y * a.y + z * a.z + origen)
        espada.parent = rig
        espada.vertex_groups.new(name="Weapon").add(range(len(espada.data.vertices)), 1.0, "REPLACE")
        espada.modifiers.new("Armature", "ARMATURE").object = rig


bpy.ops.wm.read_factory_settings(use_empty=True)
escena = bpy.context.scene
escena.render.fps = FPS
bpy.ops.import_scene.gltf(filepath=os.path.join(EXPORTA, fuente + ".glb"))
rig = next(o for o in escena.objects if o.type == "ARMATURE")
for pista in list(rig.animation_data.nla_tracks):
    rig.animation_data.nla_tracks.remove(pista)
if fuente.endswith(("_heroic", "_longsword", "_extra")):
    vestir(rig)
for o in escena.objects:
    if o.type == "MESH" and not any(m.type == "ARMATURE" for m in o.modifiers):
        o.hide_render = not any(o.name.startswith(a) for a in ARMAS.get(categoria, ()))
escena.render.engine = "BLENDER_WORKBENCH"
escena.view_settings.view_transform = "Standard"
escena.display.shading.light = "STUDIO"
escena.display.shading.color_type = "MATERIAL" if CUERPO == "orca" else "OBJECT"
escena.display.shading.show_cavity = True
escena.display.shading.show_shadows = True
escena.render.resolution_x = escena.render.resolution_y = LADO
escena.render.image_settings.file_format = "PNG"
escena.world = bpy.data.worlds.new("fondo")
escena.world.color = (0.10, 0.11, 0.13)
for o in escena.objects:
    cuerpo = o.name != "Espada" and any(m.type == "ARMATURE" for m in o.modifiers)
    o.color = (0.48, 0.66, 0.36, 1.0) if cuerpo else (0.62, 0.63, 0.68, 1.0)
bpy.ops.mesh.primitive_grid_add(size=60, x_subdivisions=60, y_subdivisions=60)
piso = bpy.context.object     # cuadros de un metro: sin ellos no se ve que avanza
piso.data.materials.append(bpy.data.materials.new("a"))
piso.color = piso.data.materials[0].diffuse_color = (0.30, 0.32, 0.36, 1.0)
lineas = piso.copy()
lineas.data = piso.data.copy()
escena.collection.objects.link(lineas)
lineas.modifiers.new("lineas", "WIREFRAME").thickness = 0.02
lineas.data.materials[0] = bpy.data.materials.new("b")
lineas.color = lineas.data.materials[0].diffuse_color = (0.20, 0.21, 0.24, 1.0)
camara = bpy.data.objects.new("camara", bpy.data.cameras.new("camara"))
escena.collection.objects.link(camara)
escena.camera, camara.data.lens = camara, 62
hueso = rig.pose.bones["Hips"]

for clip in sorted(c for c in clips if not espejo(c))[de::cada]:
    vista = os.path.join(destino, clip + ".webp")
    if os.path.exists(vista):     # de una corrida que se cortó, o de la biblioteca anterior
        continue
    accion = bpy.data.actions[clip]
    rig.animation_data.action, rig.animation_data.action_slot = accion, accion.slots[0]
    cajas, lado, frente = [], 1, 1
    for c in obstaculos.get(clip.removesuffix("-loop"), []):
        a, b = (Vector((p[0], -p[2], p[1])) for p in (c["from"], c["to"]))
        bpy.ops.mesh.primitive_cube_add(size=1, location=(a + b) / 2)
        cajas.append(bpy.context.object)
        cajas[-1].scale = [abs(v) for v in b - a]
        cajas[-1].color = (0.55, 0.45, 0.36, 1.0)
        lado = -1 if max(a.x, b.x) < 0.0 else lado     # una pared a la derecha taparía al goblin
        if min(a.y, b.y) < -1.0 and max(a.z, b.z) > 1.3 and min(a.z, b.z) < 0.5 and max(a.y, b.y) < 0:
            frente = -1     # y una alta adelante también: se mira desde atrás
    inicio, fin = (round(f) for f in accion.frame_range)
    alto, temporal = None, tempfile.mkdtemp()
    for k, f in enumerate(range(inicio, fin + (0 if clip.endswith("-loop") else 1), FPS // VISTA_FPS)):
        rig.location.z = 0.0
        if clip in altos:     # lo que el juego sube al cuerpo en el salto
            s = min(1.0, max(0.0, (f - marcas[clip]["takeoff"]) / (marcas[clip]["land"] - marcas[clip]["takeoff"])))
            rig.location.z = 4 * altos[clip] * s * (1 - s)
        escena.frame_set(f)
        p = (rig.matrix_world @ hueso.matrix).translation
        z = max(0.72, p.z)
        alto = z if alto is None else alto + 0.25 * (z - alto)     # la cámara no repite cada rebote
        punto = Vector((p.x, p.y, alto))
        corrida = Vector((CAMARA.x * lado, CAMARA.y * frente, CAMARA.z))
        camara.location = punto + corrida
        camara.rotation_euler = (-corrida).to_track_quat("-Z", "Y").to_euler()
        escena.render.filepath = os.path.join(temporal, "%04d.png" % k)
        bpy.ops.render.render(write_still=True)
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-framerate", str(VISTA_FPS), "-i", os.path.join(temporal, "%04d.png"),
                    "-c:v", "libwebp_anim", "-quality", "62", "-loop", "0", os.path.join(temporal, "vista.webp")], check=True)
    shutil.move(os.path.join(temporal, "vista.webp"), vista)
    shutil.rmtree(temporal)
    for o in cajas:
        bpy.data.objects.remove(o)
print("VISTAS", categoria)
