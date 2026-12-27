"""Como `tiras2.py`, más una vista desde atrás a la altura de la cámara del juego (fila de abajo).

    blender -b --factory-startup --gpu-backend opengl --python tiras3.py -- barbarian extra|axe clip:f,f,f ...

Escribe `work/anim3/<clip>.png`.
"""
import math
import os
import sys

import bpy
import numpy as np
from mathutils import Matrix

sys.dont_write_bytecode = True
AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)
from glb import Glb  # noqa: E402
from motor import Cuerpo, mat  # noqa: E402

JUEGO = os.environ.get("JUEGO", os.path.normpath(os.path.join(AQUI, "..", "..", "..", "combat-godot")))
args = sys.argv[sys.argv.index("--") + 1:]
cuerpo, biblioteca, pedidos = args[0], args[1], args[2:]
filas = 3
carpeta = os.path.join(JUEGO, "assets", "characters", cuerpo)
ruta_anim = os.path.join(carpeta, f"{cuerpo}_{biblioteca}.glb")
bpy.ops.wm.read_factory_settings(use_empty=True)
escena = bpy.context.scene
escena.render.fps = 60


def importar(ruta):
    antes = set(bpy.data.objects), set(bpy.data.actions)
    bpy.ops.import_scene.gltf(filepath=ruta)
    return [o for o in bpy.data.objects if o not in antes[0]], [a for a in bpy.data.actions if a not in antes[1]]


objetos, _ = importar(os.path.join(carpeta, cuerpo + ".glb"))
rig = next(o for o in objetos if o.type == "ARMATURE")
con_hacha = biblioteca == "axe"
fuera = ("Arco", "Escudo", "Espada1H", "Icosphere") + (("sword-2h",) if con_hacha else ())
mallas = [o for o in objetos if o.type == "MESH" and o.name not in fuera]
_, acciones = importar(ruta_anim)
for o in bpy.data.objects:
    o.hide_render = True
clips = {a.name.split(".")[0].replace("_" + rig.name, ""): a for a in acciones}
rig.animation_data_create()
rig.animation_data.use_nla = False


def liso(nombre, color):
    m = bpy.data.materials.new(nombre)
    m.diffuse_color = color
    return m


hacha = []
if con_hacha:
    nuevos, _ = importar(os.path.join(JUEGO, "assets", "weapons", "greataxe.glb"))
    hacha = [o for o in nuevos if o.type == "MESH"]
    colores = {"axe-blade": (.2, .35, .75, 1), "axe-handle": (.28, .15, .06, 1), "axe-wrap": (.75, .5, .2, 1)}
    for o in hacha:
        o.hide_render = True
        for m in o.data.materials:
            m.diffuse_color = colores[m.name.split(".")[0]]
    cu = Cuerpo(os.path.join(carpeta, cuerpo + ".glb"))
    anim = Glb(ruta_anim)
    import hacha as H  # noqa: E402

    H.armar(cu)
    nombres = [n.get("name") for n in anim.j["nodes"]]


def pose_hacha(clip, f):
    T, R, S = (x.copy() for x in cu.reposo)
    for (nodo, ruta), (_, val) in anim.animacion(clip).items():
        i = cu.n[nombres[nodo]]
        v = val[min(f, len(val) - 1)].astype(float)
        if ruta == "translation":
            T[i] = v
        elif ruta == "rotation":
            R[i] = mat(v)
        else:
            S[i] = v
    P, G = cu.fk((T, R, S))
    origen, base = H.mundo(cu, P, G)
    C = np.array([[1, 0, 0], [0, 0, -1], [0, 1, 0]], float)
    M = np.eye(4)
    M[:3, :3], M[:3, 3] = C @ base @ C.T, C @ origen
    raiz = C @ P[cu.n["Root"]]
    return Matrix(M.tolist()), raiz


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
suelo_mat, texto_mat = liso("suelo", (.25, .2, .15, 1)), liso("texto", (0, 0, 0, 1))
acero = liso("acero", (.15, .3, .8, 1))
for o in mallas:
    if "sword" in o.name or "Espada" in o.name:
        o.data.materials.clear()
        o.data.materials.append(acero)

for pedido in pedidos:
    nombre, _, lista = pedido.partition(":")
    accion = clips[nombre]
    rig.animation_data.action = accion
    rig.animation_data.action_slot = accion.slots[0]
    cuadros = [int(x) for x in lista.split(",")]
    ancho, alto = 2.9, 2.7
    copias = []

    def poner(malla, matriz):
        o = bpy.data.objects.new("c", malla)
        o.matrix_world = matriz
        escena.collection.objects.link(o)
        copias.append(o)

    for k, f in enumerate(cuadros):
        escena.frame_set(f)
        dg = bpy.context.evaluated_depsgraph_get()
        piezas = []
        raiz = rig.matrix_world @ rig.pose.bones["Root"].head
        for o in mallas:
            ev = o.evaluated_get(dg)
            piezas.append((bpy.data.meshes.new_from_object(ev, depsgraph=dg), ev.matrix_world.copy()))
        if con_hacha:
            M, _ = pose_hacha(nombre, f)
            piezas += [(o.data, M @ o.matrix_world) for o in hacha]
        for malla, mundo in piezas:
            base = Matrix.Translation((-raiz.x, -raiz.y, 0)) @ mundo
            poner(malla, Matrix.Translation((k * ancho, 0, 2 * alto)) @ Matrix.Rotation(math.pi / 2, 4, "Z") @ base)
            poner(malla, Matrix.Translation((k * ancho, 0, alto)) @ base)
            poner(malla, Matrix.Translation((k * ancho, 0, -.1)) @ Matrix.Rotation(math.pi / 2, 4, "X")
                  @ Matrix.Rotation(math.pi, 4, "Z") @ base)
            poner(malla, Matrix.Translation((k * ancho, 0, -alto - .5)) @ Matrix.Rotation(math.radians(24), 4, "X")
                  @ Matrix.Rotation(math.radians(-14), 4, "Z") @ Matrix.Rotation(math.pi, 4, "Z") @ base)
        disco = bpy.data.meshes.new("d")
        vertices = [(.75 * math.cos(a / 24 * math.tau), .75 * math.sin(a / 24 * math.tau), -.02) for a in range(24)]
        disco.from_pydata(vertices, [], [tuple(range(24))])
        disco.materials.append(liso("arena", (.62, .55, .42, 1)))
        poner(disco, Matrix.Translation((k * ancho, 0, -alto - .5)) @ Matrix.Rotation(math.radians(24), 4, "X"))
        curva = bpy.data.curves.new("t", "FONT")
        curva.body, curva.size = str(f), .22
        t = bpy.data.objects.new("t", curva)
        t.location = (k * ancho - ancho * .42, -3.0, alto * 2 + 2.3)
        t.rotation_euler = (math.pi / 2, 0, 0)
        curva.materials.append(texto_mat)
        escena.collection.objects.link(t)
        copias.append(t)
    largo = len(cuadros) * ancho
    for z in (alto, 2 * alto):
        m = bpy.data.meshes.new("s")
        x0, x1 = -ancho / 2, largo - ancho / 2
        m.from_pydata([(x0, 0, z), (x1, 0, z), (x1, 0, z - .025), (x0, 0, z - .025)], [], [(0, 1, 2, 3)])
        m.materials.append(suelo_mat)
        s = bpy.data.objects.new("s", m)
        s.location.y = 1.9
        escena.collection.objects.link(s)
        copias.append(s)
    total = alto * 4 + 2.1
    pix = 2000 / len(cuadros)
    escena.render.resolution_x = 2000
    escena.render.resolution_y = int(2000 * total / largo)
    camara.data.ortho_scale = max(largo, total)
    camara.location = ((largo - ancho) / 2, -14, total / 2 - alto - 2.2)
    camara.rotation_euler = (math.pi / 2, 0, 0)
    escena.render.filepath = os.path.join(JUEGO, "work", "anim3", f"{nombre}.png")
    bpy.ops.render.render(write_still=True)
    for c in copias:
        bpy.data.objects.remove(c)
