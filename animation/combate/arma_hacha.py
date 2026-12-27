"""Modela el hacha a dos manos (low poly) y la exporta.

    blender -b --factory-startup --python arma_hacha.py
"""
import math
import os
import sys

import bpy

sys.dont_write_bytecode = True
AQUI = os.path.dirname(os.path.abspath(__file__))
JUEGO = os.environ.get("JUEGO", os.path.normpath(os.path.join(AQUI, "..", "..", "..", "combat-godot")))

bpy.ops.wm.read_factory_settings(use_empty=True)


def material(nombre, color, metal, rugoso):
    m = bpy.data.materials.new(nombre)
    m.use_nodes = True
    b = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    b.inputs["Base Color"].default_value = color
    b.inputs["Metallic"].default_value = metal
    b.inputs["Roughness"].default_value = rugoso
    m.diffuse_color = color
    return m


ACERO = material("axe-blade", (.32, .34, .37, 1), .6, .55)
MADERA = material("axe-handle", (.14, .07, .03, 1), 0, .85)
CUERO = material("axe-wrap", (.22, .09, .04, 1), 0, .9)


def v(x, y, z):
    """De los ejes de la malla en el juego (Y mango, Z filo) a los de Blender."""
    return (x, -z, y)


def malla(nombre, mat, puntos, caras):
    m = bpy.data.meshes.new(nombre)
    m.from_pydata([v(*p) for p in puntos], [], caras)
    m.materials.append(mat)
    o = bpy.data.objects.new(nombre, m)
    bpy.context.scene.collection.objects.link(o)
    return o


def tubo(nombre, mat, anillos, lados=8, giro=0.0):
    """`anillos` = [(y, radio_x, radio_z, corrimiento_z)]."""
    puntos, caras = [], []
    for y, rx, rz, cz in anillos:
        for k in range(lados):
            a = 2 * math.pi * k / lados + giro
            puntos.append((rx * math.cos(a), y, cz + rz * math.sin(a)))
    for i in range(len(anillos) - 1):
        for k in range(lados):
            a, b = i * lados + k, i * lados + (k + 1) % lados
            caras.append((a, b, b + lados, a + lados))
    caras.append(tuple(reversed(range(lados))))
    caras.append(tuple(range((len(anillos) - 1) * lados, len(anillos) * lados)))
    return malla(nombre, mat, puntos, caras)


def prisma(nombre, mat, contorno, gruesos):
    """Placa en el plano (z, y) con un grosor por vértice: `contorno` = [(z, y)], `gruesos` = medio grosor."""
    n = len(contorno)
    puntos = [(g, y, z) for (z, y), g in zip(contorno, gruesos)] + [(-g, y, z) for (z, y), g in zip(contorno, gruesos)]
    caras = [tuple(range(n)), tuple(reversed(range(n, 2 * n)))]
    for k in range(n):
        a, b = k, (k + 1) % n
        caras.append((a, a + n, b + n, b))
    return malla(nombre, mat, puntos, caras)


tubo("mango", MADERA, [(-.32, .026, .030, 0), (-.28, .022, .027, 0), (-.02, .020, .026, .004), (.34, .021, .027, .006),
                       (.60, .022, .028, .002), (.91, .022, .027, 0)])
tubo("pomo", ACERO, [(-.365, .012, .014, 0), (-.345, .034, .038, 0), (-.315, .030, .034, 0)])
tubo("virola", ACERO, [(.57, .031, .038, 0), (.60, .036, .044, 0), (.87, .036, .044, 0), (.90, .028, .034, 0)])
tubo("remate", ACERO, [(.90, .020, .024, 0), (.97, .002, .002, 0)], lados=6)

prisma("hoja", ACERO,
       [(.02, .84), (.10, .86), (.20, .97), (.265, .90), (.29, .78), (.28, .67), (.235, .54), (.16, .48), (.15, .59), (.08, .66), (.02, .66)],
       [.026, .022, .006, .002, .002, .002, .006, .008, .016, .022, .026])
prisma("contrapunta", ACERO, [(-.02, .82), (-.09, .78), (-.19, .74), (-.09, .71), (-.02, .66)], [.022, .014, .001, .014, .022])


def tiras(nombre, desde, hasta, paso, radio):
    y, i = desde, 0
    while y < hasta:
        tubo(f"{nombre}{i}", CUERO, [(y, radio * .92, radio * 1.12, .003), (y + paso * .35, radio, radio * 1.2, .003),
                                     (y + paso * .72, radio * .92, radio * 1.12, .003)], giro=.4 * i)
        y, i = y + paso, i + 1


tiras("agarre_der", -.065, .065, .035, .0275)
tiras("agarre_izq", -.30, -.175, .035, .0275)
tiras("cuello", .48, .57, .03, .029)

objetos = list(bpy.context.scene.collection.objects)
for o in objetos:
    o.select_set(True)
bpy.context.view_layer.objects.active = objetos[0]
bpy.ops.object.join()
unido = bpy.context.view_layer.objects.active
unido.name = unido.data.name = "greataxe"
for p in unido.data.polygons:
    p.use_smooth = False
bpy.ops.object.mode_set(mode="EDIT")
bpy.ops.mesh.select_all(action="SELECT")
bpy.ops.mesh.normals_make_consistent(inside=False)
bpy.ops.object.mode_set(mode="OBJECT")
os.makedirs(os.path.join(JUEGO, "assets", "weapons"), exist_ok=True)
bpy.ops.export_scene.gltf(filepath=os.path.join(JUEGO, "assets", "weapons", "greataxe.glb"), export_format="GLB",
                          export_yup=True, export_apply=True)
print("triangulos", sum(len(p.vertices) - 2 for p in unido.data.polygons))
