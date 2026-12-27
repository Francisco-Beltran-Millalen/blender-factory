"""Láminas con la cámara fija en el mundo: el avance del clip se ve sobre un suelo cuadriculado.

    blender -b --factory-startup --gpu-backend opengl --python tiras_mundo.py -- <cuerpo> <glb de clips> <carpeta> \
        lado,atras,piernas clip:f,f,f ...

Filas: `lado` (frente a la derecha), `atras`, y `piernas` (primer plano de costado, lámina aparte). El disco verde
marca el pie izquierdo apoyado y el naranja el derecho, según `foot-l` y `foot-r` de los marcadores.
"""
import json
import math
import os
import sys

import bpy
from mathutils import Matrix, Vector

args = sys.argv[sys.argv.index("--") + 1:]
cuerpo, ruta_anim, carpeta_salida, vistas, pedidos = args[0], args[1], args[2], args[3].split(","), args[4:]
JUEGO = os.environ.get("JUEGO", os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                                              "..", "..", "..", "combat-godot")))
carpeta = os.path.join(JUEGO, "assets", "characters", cuerpo)
POR_FILA, ANCHO = 6, 2.7
bpy.ops.wm.read_factory_settings(use_empty=True)
escena = bpy.context.scene
escena.render.fps = 60


def importar(ruta):
    antes = set(bpy.data.objects), set(bpy.data.actions)
    bpy.ops.import_scene.gltf(filepath=ruta)
    return [o for o in bpy.data.objects if o not in antes[0]], [a for a in bpy.data.actions if a not in antes[1]]


objetos, acciones = importar(os.path.join(carpeta, cuerpo + ".glb"))
rig = next(o for o in objetos if o.type == "ARMATURE")
mallas = [o for o in objetos if o.type == "MESH" and o.name not in ("Arco", "Escudo", "Espada1H", "Icosphere")]
if os.path.abspath(ruta_anim) != os.path.join(carpeta, cuerpo + ".glb"):
    _, acciones = importar(ruta_anim)
for o in bpy.data.objects:
    o.hide_render = True
clips = {a.name.split(".")[0].replace("_" + rig.name, ""): a for a in acciones}
rig.animation_data_create()
rig.animation_data.use_nla = False
marcas = {}
ruta_marcas = ruta_anim.replace(".glb", "_markers.json")
if os.path.exists(ruta_marcas):
    with open(ruta_marcas, encoding="utf-8") as fh:
        marcas = json.load(fh)["clips"]


def liso(nombre, color):
    m = bpy.data.materials.new(nombre)
    m.diffuse_color = color
    return m


acero, texto_mat = liso("acero", (.1, .25, .85, 1)), liso("texto", (0, 0, 0, 1))
claro, oscuro = liso("claro", (.66, .58, .44, 1)), liso("oscuro", (.45, .38, .28, 1))
verde, naranja = liso("verde", (.05, .8, .1, 1)), liso("naranja", (1, .4, 0, 1))
for o in mallas:
    if "sword" in o.name or "Espada" in o.name:
        o.data.materials.clear()
        o.data.materials.append(acero)

escena.render.engine = "BLENDER_WORKBENCH"
sombreado = escena.display.shading
sombreado.light = "STUDIO"
sombreado.color_type = "MATERIAL"
sombreado.show_cavity = True
sombreado.show_object_outline = True
sombreado.background_type = "VIEWPORT"
sombreado.background_color = (.62, .65, .7)
escena.view_settings.view_transform = "Standard"
camara = bpy.data.objects.new("camara", bpy.data.cameras.new("camara"))
escena.collection.objects.link(camara)
escena.camera = camara
camara.data.type = "ORTHO"


def plano(nombre, vertices, material):
    m = bpy.data.meshes.new(nombre)
    m.from_pydata(vertices, [], [tuple(range(len(vertices)))])
    m.materials.append(material)
    return m


baldosas = []
for i in range(-3, 3):
    for j in range(-4, 9):
        x0, y0 = i * .25, -j * .25
        v = [(x0, y0, -.004), (x0 + .25, y0, -.004), (x0 + .25, y0 - .25, -.004), (x0, y0 - .25, -.004)]
        baldosas.append(plano("b", v, claro if (i + j) % 2 else oscuro))


def marca(material):
    return plano("p", [(.07 * math.cos(a / 16 * math.tau), .07 * math.sin(a / 16 * math.tau), .004) for a in range(16)], material)


discos = {"foot-l": (marca(verde), "LeftToes"), "foot-r": (marca(naranja), "RightToes")}


def vista(nombre, lista, tipo):
    copias = []

    def poner(malla, matriz):
        o = bpy.data.objects.new("c", malla)
        o.matrix_world = matriz
        escena.collection.objects.link(o)
        copias.append(o)

    atras = tipo == "atras"
    piernas = tipo == "piernas"
    alto = 1.45 if piernas else 2.75
    ancho = 2.3 if piernas else ANCHO
    filas = math.ceil(len(lista) / POR_FILA)
    if atras:
        gira = Matrix.Rotation(math.radians(22), 4, "X") @ Matrix.Rotation(math.pi, 4, "Z")
        corrido = Matrix.Translation((0, .55, 0))
    else:
        gira = Matrix.Rotation(math.radians(13), 4, "X") @ Matrix.Rotation(math.pi / 2, 4, "Z")
        corrido = Matrix.Translation((0, .42, 0))
    accion = clips[nombre]
    rig.animation_data.action = accion
    rig.animation_data.action_slot = accion.slots[0]
    datos = marcas.get(nombre.removesuffix("-loop"), {})
    for k, f in enumerate(lista):
        escena.frame_set(f)
        dg = bpy.context.evaluated_depsgraph_get()
        sitio = Vector(((k % POR_FILA) * ancho, 0, -(k // POR_FILA) * alto))
        base = Matrix.Translation(sitio) @ gira @ corrido
        for o in mallas:
            ev = o.evaluated_get(dg)
            poner(bpy.data.meshes.new_from_object(ev, depsgraph=dg), base @ ev.matrix_world)
        for b in baldosas:
            poner(b, base)
        for canal, (disco, hueso) in discos.items():
            if any(a - .001 <= f / 60 <= b + .001 for a, b in datos.get(canal, [])):
                p = rig.matrix_world @ rig.pose.bones[hueso].head
                poner(disco, base @ Matrix.Translation((p.x, p.y, 0)))
        curva = bpy.data.curves.new("t", "FONT")
        fase = next((n for n in ("recover", "release", "windup") if n in datos and f >= datos[n]), "")
        curva.body, curva.size = f"{f} {fase}", .16
        curva.materials.append(texto_mat)
        t = bpy.data.objects.new("t", curva)
        t.location = sitio + Vector((-ancho * .47, -4, (1.12 if piernas else 2.22)))
        t.rotation_euler = (math.pi / 2, 0, 0)
        escena.collection.objects.link(t)
        copias.append(t)
    columnas = min(len(lista), POR_FILA)
    largo, total = columnas * ancho, filas * alto
    escena.render.resolution_x = int(330 * columnas * (1.0 if not piernas else 1.05))
    escena.render.resolution_y = int(escena.render.resolution_x * total / largo)
    camara.data.ortho_scale = max(largo, total)
    camara.location = ((largo - ancho) / 2, -16, total / 2 - (filas - 1) * alto - (.28 if piernas else .4))
    camara.rotation_euler = (math.pi / 2, 0, 0)
    escena.render.filepath = os.path.join(carpeta_salida, f"{cuerpo}_{nombre}_{tipo}.png")
    bpy.ops.render.render(write_still=True)
    for c in copias:
        bpy.data.objects.remove(c)


for pedido in pedidos:
    nombre, _, lista = pedido.partition(":")
    for tipo in vistas:
        vista(nombre, [int(x) for x in lista.split(",")], tipo)
