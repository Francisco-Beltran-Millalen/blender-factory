"""Monta un modelo esculpido sobre un esqueleto ya hecho y escribe un .glb con sólo el cuerpo: malla, piel y huesos, sin clips.

    blender -b --factory-startup --python rig/vestir.py -- <ficha.json> <salida.glb o .blend>

La ficha: `modelo` y `esqueleto` (.blend, desde la raíz del taller), `rig` (objeto), `mallas` (lista) y, si lleva algo en la mano, `puno`.

Las mallas traen sus pesos en grupos con el nombre de cada hueso. Se aplican sus espejos y se juntan en una, con el nombre de la
primera. Con `puno`, la mano se corre a su hueso y se cierra sobre el mango (`puno.py`). Los grupos que no son huesos (`Mask`) se van. No toca los .blend de origen. Falla si un vértice queda sin hueso.
"""
import json
import os
import sys

import bpy
import numpy as np

AQUI = os.path.dirname(os.path.abspath(__file__))
TALLER = os.path.normpath(os.path.join(AQUI, "..", ".."))
sys.dont_write_bytecode = True
sys.path.insert(0, AQUI)
import puno  # noqa: E402

ruta_ficha, salida = sys.argv[sys.argv.index("--") + 1:]
with open(ruta_ficha, encoding="utf-8") as fh:
    ficha = json.load(fh)
nombres = ficha["mallas"]


def cerrar_mano(malla_obj, rig, datos):
    """La mano izquierda de la media malla; la derecha la hace el espejo."""
    hueso, codo = rig.data.bones["LeftHand"], rig.data.bones["LeftLowerArm"].head_local
    a_mano = np.linalg.inv(np.array(malla_obj.matrix_world.inverted() @ rig.matrix_world @ hueso.matrix_local))
    malla = malla_obj.data
    P = np.array([v.co for v in malla.vertices]) @ a_mano[:3, :3].T + a_mano[:3, 3]
    grupos = {g.index: g.name for g in malla_obj.vertex_groups}
    peso = {n: np.array([sum(e.weight for e in v.groups if grupos[e.group] == n) for v in malla.vertices]) for n in ("LeftHand", "LeftLowerArm")}
    mano = [int(i) for i in np.flatnonzero(peso["LeftHand"] >= .5)]
    vecinos = {v.index: set() for v in malla.vertices}
    for e in malla.edges:
        a, b = e.vertices
        vecinos[a].add(b)
        vecinos[b].add(a)
    dentro = set(mano)
    caras = [(p.vertices[0], p.vertices[k], p.vertices[k + 1]) for p in malla.polygons if dentro.issuperset(p.vertices)
             for k in range(1, len(p.vertices) - 1)]
    antes = P.copy()
    paso, angulos, gordo = puno.cerrar(P, mano, vecinos, caras, np.array(datos["punto"]), datos["grosor"], datos["pulgar"], datos["corre"])
    # el antebrazo se acorta parejo entre el codo y la muñeca, para que la mano no quede cortada
    largo_codo = float((a_mano @ np.array([*codo, 1.]))[1])
    muneca = min(antes[i][1] for i in mano)
    for i in np.flatnonzero(peso["LeftLowerArm"] > 0):
        if int(i) not in dentro:
            t = np.clip((antes[i][1] - largo_codo) / (muneca - largo_codo), 0, 1)
            P[i] = antes[i] + paso * t * min(1, peso["LeftLowerArm"][i] + peso["LeftHand"][i])
    vuelta = np.linalg.inv(a_mano)
    for v, p in zip(malla.vertices, P @ vuelta[:3, :3].T + vuelta[:3, 3]):
        v.co = p
    print("PUÑO corre", np.round(paso, 4).tolist(), "dedos", angulos, "pulgar", gordo)


bpy.ops.wm.open_mainfile(filepath=os.path.join(TALLER, ficha["modelo"]), load_ui=False)
with bpy.data.libraries.load(os.path.join(TALLER, ficha["esqueleto"])) as (hay, trae):
    trae.objects = [ficha["rig"]]
rig = trae.objects[0]
escena = bpy.context.scene
escena.collection.objects.link(rig)
rig.animation_data_clear()
rig.data.pose_position = "REST"
deforman = {b.name for b in rig.data.bones if b.use_deform}

if "puno" in ficha:
    cerrar_mano(bpy.data.objects[nombres[0]], rig, ficha["puno"])
partes = []
for n in nombres:
    o = bpy.data.objects[n]
    for g in [g.name for g in o.vertex_groups]:      # el espejo sólo pasa los pesos al otro lado si el grupo existe
        if g.startswith("Left") and "Right" + g[4:] not in o.vertex_groups:
            o.vertex_groups.new(name="Right" + g[4:])
for n in nombres:
    o = bpy.data.objects[n]
    malla = bpy.data.meshes.new_from_object(o.evaluated_get(bpy.context.evaluated_depsgraph_get()), preserve_all_data_layers=True,
                                            depsgraph=bpy.context.evaluated_depsgraph_get())
    malla.transform(o.matrix_world)
    nueva = bpy.data.objects.new(n + "_puesta", malla)
    escena.collection.objects.link(nueva)
    if not nueva.vertex_groups:
        for g in o.vertex_groups:
            nueva.vertex_groups.new(name=g.name)
    partes.append(nueva)
for o in list(bpy.data.objects):
    if o not in partes and o is not rig:
        bpy.data.objects.remove(o)
with bpy.context.temp_override(active_object=partes[0], selected_objects=partes, selected_editable_objects=partes):
    bpy.ops.object.join()
cuerpo = partes[0]
cuerpo.name = cuerpo.data.name = nombres[0]
for c in list(cuerpo.data.color_attributes):
    cuerpo.data.color_attributes.remove(c)
for g in list(cuerpo.vertex_groups):
    if g.name not in deforman:
        cuerpo.vertex_groups.remove(g)
sueltos = 0
for v in cuerpo.data.vertices:
    total = sum(e.weight for e in v.groups)
    if total < .5:
        sueltos += 1
        continue
    for e in v.groups:
        e.weight /= total
if sueltos:
    raise SystemExit("%d vértices sin hueso" % sueltos)
cuerpo.parent = rig
cuerpo.modifiers.new("Armature", "ARMATURE").object = rig
rig.hide_set(False)
for o in bpy.context.view_layer.objects:
    o.select_set(o in (cuerpo, rig))
bpy.context.view_layer.objects.active = rig
if salida.endswith(".blend"):       # para animar encima, con el mismo cuerpo que recibe el juego
    bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(salida), copy=True)
else:
    bpy.ops.export_scene.gltf(filepath=os.path.abspath(salida), export_format="GLB", use_selection=True, export_animations=False,
                              export_skins=True, export_yup=True, export_def_bones=True, export_all_influences=True)
print("VESTIDO", cuerpo.name, len(cuerpo.data.vertices), "vértices,", sum(len(p.vertices) - 2 for p in cuerpo.data.polygons),
      "triángulos, hasta", max(sum(e.weight > 1e-4 for e in v.groups) for v in cuerpo.data.vertices), "huesos por vértice")
