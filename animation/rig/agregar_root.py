"""Agrega el hueso `Root` al esqueleto del juego, en el suelo y como padre de `Hips`, para el root motion.

    blender -b personajes/goblin/goblin_v12.blend --python rig/agregar_root.py -- personajes/goblin/goblin_v13.blend

Parte de un .blend que ya tiene rig de control (`construir_rig_control.py`) y guarda una versión nueva;
el archivo de origen no se modifica. Si se vuelve a construir el rig de control desde la v11, hay que
correr este script después.

Qué deja
- `Root` en el esqueleto del juego: cabeza en el origen, apuntando hacia arriba (+Z), sin deformar.
  `Hips` cuelga de él. Las acciones horneadas no cambian: `Root` sin claves está en reposo y la pose de
  cada hueso es relativa a su propio reposo, que no se mueve.
- `JUEGO-Root` en el rig de control, con el reposo exacto de `Root` y colgado del control `root` de
  Rigify (que está acostado: por eso no se apunta `Root` directo a él). `Root` lo copia con la misma
  restricción y el mismo interruptor `seguir_rig_de_control` que los demás huesos.

En Godot, `Root` es la pista de root motion (`root_motion_track`). Su eje local +Y es el +Z del mundo de
Blender y su +Z local es el -Y del mundo: avanzar (−Y en Blender) es una posición local +Z de `Root`.
"""
import json
import os
import sys

import bpy
from mathutils import Vector

ROOT = "Root"
HELPER_PREFIX = "JUEGO-"
FOLLOW_PROPERTY = "seguir_rig_de_control"
CONSTRAINT = "Rig de control"
LENGTH = 0.2


def edit(ob):
    view = bpy.context.view_layer
    for o in view.objects:
        o.select_set(False)
    ob.hide_set(False)
    view.objects.active = ob
    ob.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")


def main():
    out = sys.argv[sys.argv.index("--") + 1]
    folder = os.path.dirname(bpy.data.filepath)
    with open(os.path.join(folder, "personaje.json"), encoding="utf-8") as fh:
        character = json.load(fh)
    game = bpy.data.objects[character["rig"]]
    control = bpy.data.objects[character["rig"].removesuffix("Rig") + "Control"]
    if ROOT in game.data.bones:
        raise RuntimeError("%s ya tiene %s" % (game.name, ROOT))
    was_hidden = game.hide_get()
    tops = [b.name for b in game.data.bones if b.parent is None]
    hips_before = game.data.bones["Hips"].matrix_local.copy()

    edit(game)
    eb = game.data.edit_bones.new(ROOT)
    eb.head = Vector((0.0, 0.0, 0.0))
    eb.tail = Vector((0.0, 0.0, LENGTH))
    eb.roll = 0.0
    eb.use_deform = False
    for name in tops:
        child = game.data.edit_bones[name]
        child.parent = eb
        child.use_connect = False
    bpy.ops.object.mode_set(mode="OBJECT")
    root_rest = game.data.bones[ROOT].matrix_local.copy()

    edit(control)
    helper = control.data.edit_bones.new(HELPER_PREFIX + ROOT)
    helper.head = Vector((0.0, 0.0, 0.0))
    helper.tail = Vector((0.0, 0.0, LENGTH))
    helper.matrix = root_rest
    helper.length = LENGTH
    helper.parent = control.data.edit_bones["root"]
    helper.use_deform = False
    bpy.ops.object.mode_set(mode="OBJECT")
    hidden = control.data.collections.get("Enlace con el juego")
    bone = control.data.bones[HELPER_PREFIX + ROOT]
    for collection in list(bone.collections):
        collection.unassign(bone)
    if hidden:
        hidden.assign(bone)

    pb = game.pose.bones[ROOT]
    con = pb.constraints.new("COPY_TRANSFORMS")
    con.name = CONSTRAINT
    con.target = control
    con.subtarget = HELPER_PREFIX + ROOT
    driver = con.driver_add("influence").driver
    driver.type = "AVERAGE"
    var = driver.variables.new()
    var.targets[0].id = game
    var.targets[0].data_path = '["%s"]' % FOLLOW_PROPERTY
    game.hide_set(was_hidden)

    drift = max(abs(a - b) for row_a, row_b in zip(hips_before, game.data.bones["Hips"].matrix_local) for a, b in zip(row_a, row_b))
    print("ROOT agregado: %d huesos; antes colgaban del vacío %s; el reposo de Hips cambió %.9f" % (len(game.data.bones), tops, drift))
    bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(out), copy=True)
    print("ROOT guardado ->", out)


main()
