"""Tiras de poses para mirar los clips: arriba de costado (el frente a la derecha), abajo de frente.

    blender -b --factory-startup --gpu-backend opengl --python tiras.py -- barbarian [clip[:f,f,f] ...]

Lee el `.glb` base y el `_extra.glb` del juego; escribe `work/anim/<cuerpo>_<clip>.png`.
"""
import math
import os
import sys

import bpy
from mathutils import Matrix, Vector

sys.dont_write_bytecode = True
AQUI = os.path.dirname(os.path.abspath(__file__))
JUEGO = os.environ.get("JUEGO", os.path.normpath(os.path.join(AQUI, "..", "..", "..", "combat-godot")))
CUADROS = {
    "step": [0, 4, 7, 10, 13, 16, 21], "hit": [0, 3, 6, 9, 13, 17, 21], "2h-air-light": [0, 9, 12, 15, 19, 23, 34],
    "2h-air-heavy": [0, 8, 17, 21, 26, 31, 32, 37, 50, 63, 77], "2h-parry": [0, 5, 8, 10, 14, 20, 26], "2h-block-hit": [0, 2, 3, 5, 7, 11, 15],
    "stagger-back": [0, 3, 9, 14, 20, 27, 37, 48], "getup": [0, 8, 14, 20, 26, 32, 38, 44, 51, 58, 70],
}

args = sys.argv[sys.argv.index("--") + 1:]
cuerpo, pedidos = args[0], args[1:]
carpeta = os.path.join(JUEGO, "assets", "characters", cuerpo)
bpy.ops.wm.read_factory_settings(use_empty=True)
escena = bpy.context.scene
escena.render.fps = 60


def importar(ruta):
    antes = set(bpy.data.objects), set(bpy.data.actions)
    bpy.ops.import_scene.gltf(filepath=ruta)
    return [o for o in bpy.data.objects if o not in antes[0]], [a for a in bpy.data.actions if a not in antes[1]]


objetos, _ = importar(os.path.join(carpeta, cuerpo + ".glb"))
rig = next(o for o in objetos if o.type == "ARMATURE")
mallas = [o for o in objetos if o.type == "MESH" and o.name not in ("Arco", "Escudo", "Espada1H", "Icosphere")]
_, acciones = importar(os.path.join(carpeta, cuerpo + "_extra.glb"))
for o in bpy.data.objects:
    if o not in mallas:
        o.hide_render = True
clips = {a.name.split(".")[0].replace("_" + rig.name, ""): a for a in acciones}
rig.animation_data_create()
rig.animation_data.use_nla = False
if not pedidos:
    pedidos = list(clips) if clips else []

escena.render.engine = "BLENDER_WORKBENCH"
sombreado = escena.display.shading
sombreado.light = "STUDIO"
sombreado.color_type = "MATERIAL"
sombreado.show_cavity = True
sombreado.show_object_outline = True
sombreado.background_type = "VIEWPORT"
sombreado.background_color = (.55, .57, .6)
escena.view_settings.view_transform = "Standard"
camara = bpy.data.objects.new("camara", bpy.data.cameras.new("camara"))
escena.collection.objects.link(camara)
escena.camera = camara
camara.data.type = "ORTHO"


def liso(nombre, color):
    m = bpy.data.materials.new(nombre)
    m.diffuse_color = color
    return m


suelo_mat, texto_mat = liso("suelo", (.25, .2, .15, 1)), liso("texto", (0, 0, 0, 1))
acero, izq = liso("acero", (.15, .3, .8, 1)), liso("izquierda", (.8, .25, .2, 1))
for o in mallas:
    if "sword" in o.name or "Espada" in o.name:
        o.data.materials.clear()
        o.data.materials.append(acero)

for o in mallas:
    o.hide_render = True
for pedido in pedidos:
    nombre, _, lista = pedido.partition(":")
    accion = clips[nombre]
    rig.animation_data.action = accion
    rig.animation_data.action_slot = accion.slots[0]
    cuadros = [int(x) for x in lista.split(",")] if lista else CUADROS.get(nombre) or CUADROS[nombre.split("-")[0]]
    ancho = 2.3 if nombre.startswith(("getup", "2h-air")) else 1.6
    alto = 2.3
    copias = []
    for k, f in enumerate(cuadros):
        escena.frame_set(f)
        dg = bpy.context.evaluated_depsgraph_get()
        raiz = rig.matrix_world @ rig.pose.bones["Root"].head
        for o in mallas:
            ev = o.evaluated_get(dg)
            malla = bpy.data.meshes.new_from_object(ev, depsgraph=dg)
            base = Matrix.Translation((-raiz.x, -raiz.y, 0)) @ ev.matrix_world
            for fila, giro in ((1, math.pi / 2), (0, 0.0)):
                c = bpy.data.objects.new("c", malla)
                c.matrix_world = Matrix.Translation((k * ancho, 0, fila * alto)) @ Matrix.Rotation(giro, 4, "Z") @ base
                escena.collection.objects.link(c)
                copias.append(c)
        curva = bpy.data.curves.new("t", "FONT")
        curva.body, curva.size = str(f), .16
        t = bpy.data.objects.new("t", curva)
        t.location = (k * ancho - ancho * .4, -2.0, alto * 2 - .35)
        t.rotation_euler = (math.pi / 2, 0, 0)
        curva.materials.append(texto_mat)
        escena.collection.objects.link(t)
        copias.append(t)
    largo = len(cuadros) * ancho
    for fila in (0, 1):
        m = bpy.data.meshes.new("s")
        x0, x1, z = -ancho / 2, largo - ancho / 2, fila * alto
        m.from_pydata([(x0, -.02, z), (x1, -.02, z), (x1, -.02, z - .03), (x0, -.02, z - .03)], [], [(0, 1, 2, 3)])
        m.materials.append(suelo_mat)
        s = bpy.data.objects.new("s", m)
        s.location.y = -1.5
        escena.collection.objects.link(s)
        copias.append(s)
    total = alto * 2
    pix = min(230, int(1900 / largo * ancho))
    escena.render.resolution_x = int(pix * len(cuadros))
    escena.render.resolution_y = int(pix * total / ancho)
    camara.data.ortho_scale = max(largo, total)
    camara.location = ((largo - ancho) / 2, -12, total / 2 - .2)
    camara.rotation_euler = (math.pi / 2, 0, 0)
    escena.render.filepath = os.path.join(JUEGO, "work", "anim", f"{cuerpo}_{nombre}.png")
    bpy.ops.render.render(write_still=True)
    for c in copias:
        bpy.data.objects.remove(c)
