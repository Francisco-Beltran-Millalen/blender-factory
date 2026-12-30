"""Construye el rig de control (Rigify) de un personaje y hace que el esqueleto del juego lo siga.

    blender -b personajes/goblin/goblin_v11.blend --python rig/construir_rig_control.py -- personajes/goblin/goblin_v12.blend

Parte del .blend del personaje (esqueleto con los nombres de hueso de Godot) y guarda una versión
nueva; el archivo de origen no se modifica.

Qué deja en el archivo
- `<Personaje>Metarig`: el esqueleto guía de Rigify, calcado del esqueleto del juego. Queda oculto.
  Si se cambian proporciones, se ajusta éste y se vuelve a generar.
- `<Personaje>Control`: el rig de control que genera Rigify. Es el que se anima: pies y manos con
  cinemática inversa, torso, cadera, cabeza.
- El esqueleto del juego no cambia (mismos huesos, mismos pesos). Cada hueso lleva una restricción
  que lo hace seguir al rig de control. La propiedad `seguir_rig_de_control` del esqueleto del
  juego (0 o 1) las apaga o enciende todas: en 0 se ven las animaciones antiguas, horneadas hueso
  por hueso; en 1 manda el rig de control.

Por qué así: es el arreglo habitual para juegos. El motor recibe un esqueleto simple y estable, y
el animador trabaja con controles cómodos que no se exportan.
"""
import json
import os
import sys

import bpy
from mathutils import Vector

FOLLOW_PROPERTY = "seguir_rig_de_control"
HELPER_PREFIX = "JUEGO-"

# hueso del juego -> hueso del metarig de Rigify (los de un lado; el otro se deduce)
CENTER = [("Hips", "spine"), ("Spine", "spine.001"), ("Chest", "spine.002"), ("Neck", "spine.003"), ("Head", "spine.004")]
SIDE = [("Shoulder", "shoulder"), ("UpperArm", "upper_arm"), ("LowerArm", "forearm"), ("Hand", "hand"),
        ("UpperLeg", "thigh"), ("LowerLeg", "shin"), ("Foot", "foot"), ("Toes", "toe")]
PARENTS = {"shoulder": "spine.002", "upper_arm": "shoulder", "forearm": "upper_arm", "hand": "forearm",
           "thigh": "spine", "shin": "thigh", "foot": "shin", "toe": "foot"}
CONNECTED = {"forearm", "hand", "shin", "foot", "toe"}


def main():
    out = sys.argv[sys.argv.index("--") + 1]
    folder = os.path.dirname(bpy.data.filepath)
    with open(os.path.join(folder, "personaje.json"), encoding="utf-8") as fh:
        character = json.load(fh)
    game = bpy.data.objects[character["rig"]]
    base = character["rig"].removesuffix("Rig")
    bpy.ops.preferences.addon_enable(module="rigify")

    rest = {b.name: (b.head_local.copy(), b.tail_local.copy(), b.matrix_local.copy(), b.parent.name if b.parent else None)
            for b in game.data.bones}
    chains = [tuple(chain) for chain in (character.get("springs") or {}).get("chains", [])]

    # nombre en el metarig de cada hueso del juego
    names = dict(CENTER)
    for side, suffix in (("Left", ".L"), ("Right", ".R")):
        for game_name, meta_name in SIDE:
            names[side + game_name] = meta_name + suffix
    for n, chain in enumerate(chains):                       # orejas, cola...: una cadena simple por cada una
        stem = "extra%d" % n
        for k, bone in enumerate(chain):
            names[bone] = stem if k == 0 else "%s.%03d" % (stem, k)

    # --- metarig calcado del esqueleto del juego
    data = bpy.data.armatures.new(base + "Metarig")
    meta = bpy.data.objects.new(base + "Metarig", data)
    game.users_collection[0].objects.link(meta)
    meta.matrix_world = game.matrix_world
    view = bpy.context.view_layer
    for o in view.objects:
        o.select_set(False)
    view.objects.active = meta
    meta.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    for game_name, meta_name in names.items():
        head, tail, matrix, _ = rest[game_name]
        eb = data.edit_bones.new(meta_name)
        eb.head, eb.tail = head, tail
        eb.matrix = matrix                                   # misma orientación (incluido el giro sobre su eje)
        eb.length = (tail - head).length
    for game_name, meta_name in names.items():
        parent = rest[game_name][3]
        eb = data.edit_bones[meta_name]
        if parent in names:      # `Root` lleva el desplazamiento y no tiene control: `Hips` queda sin padre en el metarig
            eb.parent = data.edit_bones[names[parent]]
            # El cuello empieza donde termina el pecho pero no va "conectado": así Rigify lo toma como
            # el inicio de otra pieza (cuello y cabeza) y no como un hueso más de la columna.
            eb.use_connect = (eb.head - eb.parent.tail).length < 1e-4 and meta_name != "spine.003"
    # Rigify exige que cada cadena se toque. Un esqueleto mudado a otro cuerpo (`montar_raza.py`) puede dejar milímetros entre
    # un hueso y el siguiente: se juntan sólo aquí, en el metarig; el esqueleto del juego no cambia.
    for eb in data.edit_bones:
        padre = eb.parent
        if padre and (eb.name in ("spine.001", "spine.002", "spine.003", "spine.004") or eb.name.split(".")[0] in CONNECTED):
            if 1e-4 < (eb.head - padre.tail).length < 0.08:
                padre.tail = eb.head
                eb.use_connect = eb.name != "spine.003"      # el cuello se toca con el pecho, pero es otra pieza
    for suffix, sign in ((".L", 1.0), (".R", -1.0)):         # el talón: Rigify lo usa para rodar el pie
        foot = data.edit_bones["foot" + suffix]
        heel_back = character["foot"]["heel_back"]
        eb = data.edit_bones.new("heel.02" + suffix)
        eb.head = Vector((foot.head.x - sign * 0.03, foot.head.y + heel_back, 0.0))
        eb.tail = Vector((foot.head.x + sign * 0.03, foot.head.y + heel_back, 0.0))
        eb.parent = foot
    bpy.ops.object.mode_set(mode="POSE")
    pose = meta.pose.bones
    pose["spine"].rigify_type = "spines.basic_spine"
    pose["spine"].rigify_parameters.pivot_pos = 1
    pose["spine.003"].rigify_type = "spines.super_head"
    pose["spine.003"].rigify_parameters.connect_chain = True
    for suffix in (".L", ".R"):
        pose["shoulder" + suffix].rigify_type = "basic.super_copy"
        pose["shoulder" + suffix].rigify_parameters.make_widget = True
        pose["shoulder" + suffix].rigify_parameters.super_copy_widget_type = "shoulder"
        pose["upper_arm" + suffix].rigify_type = "limbs.arm"
        pose["thigh" + suffix].rigify_type = "limbs.leg"
        for limb in ("upper_arm", "thigh"):
            pose[limb + suffix].rigify_parameters.segments = 1          # un hueso por tramo, como el esqueleto del juego
            pose[limb + suffix].rigify_parameters.ik_local_location = False
    for n in range(len(chains)):
        pose["extra%d" % n].rigify_type = "basic.copy_chain"

    # Colecciones de huesos: son los botones del panel de Rigify para mostrar u ocultar cada grupo de
    # controles. Misma distribución que el metarig humano que trae Blender.
    collections = {}

    def collection(name, row, title="", color=0):
        collections[name] = data.collections.new(name)
        collections[name].rigify_ui_row = row
        collections[name].rigify_ui_title = title
        collections[name].rigify_color_set_id = color

    def refs(bone, attribute, name):
        ref_list = getattr(pose[bone].rigify_parameters, attribute + "_coll_refs", None)
        if ref_list is not None:
            ref_list.add().set_collection(collections[name])

    collection("Torso", 1, color=3)
    collection("Torso (Tweak)", 2, "(Tweak)", 4)
    collection("Extras", 3, color=6)
    for row, part in ((5, "Arm"), (9, "Leg")):
        for suffix in (".L", ".R"):
            collection("%s%s (IK)" % (part, suffix), row, color=2)
            collection("%s%s (FK)" % (part, suffix), row + 1, "(FK)", 5)
            collection("%s%s (Tweak)" % (part, suffix), row + 2, "(Tweak)", 4)
    collection("Root", 13, color=1)
    for bone in pose:
        stem, _, suffix = bone.name.partition(".")
        suffix = "." + suffix if suffix in ("L", "R") else bone.name[-2:] if bone.name[-2:] in (".L", ".R") else ""
        if stem in ("upper_arm", "forearm", "hand"):
            collections["Arm%s (IK)" % suffix].assign(bone)
        elif stem in ("thigh", "shin", "foot", "toe", "heel"):
            collections["Leg%s (IK)" % suffix].assign(bone)
        elif stem.startswith("extra"):
            collections["Extras"].assign(bone)
        else:
            collections["Torso"].assign(bone)
    for bone in ("spine", "spine.003"):
        refs(bone, "tweak", "Torso (Tweak)")
    refs("spine", "fk", "Torso (Tweak)")
    for suffix in (".L", ".R"):
        for bone, part in (("upper_arm", "Arm"), ("thigh", "Leg")):
            refs(bone + suffix, "fk", "%s%s (FK)" % (part, suffix))
            refs(bone + suffix, "tweak", "%s%s (Tweak)" % (part, suffix))
    bpy.ops.object.mode_set(mode="OBJECT")
    data.rigify_rig_basename = base + "Control"

    # --- generar el rig de control
    bpy.ops.pose.rigify_generate()
    control = data.rigify_target_rig
    control.name = base + "Control"
    control.data.name = base + "Control"
    deform = {b.name for b in control.data.bones if b.name.startswith("DEF-")}

    # --- huesos de enlace: con la misma pose de reposo que los del juego, colgados del hueso que deforma
    for o in view.objects:
        o.select_set(False)
    view.objects.active = control
    control.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    missing = []
    for game_name, meta_name in names.items():
        parent = "DEF-" + meta_name
        if parent not in deform:
            missing.append(parent)
            continue
        head, tail, matrix, _ = rest[game_name]
        eb = control.data.edit_bones.new(HELPER_PREFIX + game_name)
        eb.head, eb.tail = head, tail
        eb.matrix = matrix
        eb.length = (tail - head).length
        eb.parent = control.data.edit_bones[parent]
        eb.use_deform = False
    bpy.ops.object.mode_set(mode="OBJECT")
    if missing:
        raise RuntimeError("Rigify no generó estos huesos: %s. Hay: %s" % (missing, sorted(deform)))
    hidden = control.data.collections.new("Enlace con el juego")
    hidden.is_visible = False
    for bone in control.data.bones:
        if bone.name.startswith(HELPER_PREFIX):
            for collection in list(bone.collections):
                collection.unassign(bone)
            hidden.assign(bone)

    # --- el esqueleto del juego sigue al rig de control, con un interruptor
    game[FOLLOW_PROPERTY] = 0
    game.id_properties_ui(FOLLOW_PROPERTY).update(min=0, max=1, description="1: el esqueleto sigue al rig de control. 0: animaciones horneadas hueso por hueso")
    for game_name in names:
        pb = game.pose.bones[game_name]
        for old in [c for c in pb.constraints if c.name == "Rig de control"]:
            pb.constraints.remove(old)
        con = pb.constraints.new("COPY_TRANSFORMS")
        con.name = "Rig de control"
        con.target = control
        con.subtarget = HELPER_PREFIX + game_name
        driver = con.driver_add("influence").driver
        driver.type = "AVERAGE"
        var = driver.variables.new()
        var.targets[0].id = game
        var.targets[0].data_path = '["%s"]' % FOLLOW_PROPERTY
    meta.hide_set(True)
    meta.hide_render = True

    bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(out), copy=True)
    print("RIG construido ->", out)
    print("RIG controles:", sorted(b.name for b in control.data.bones if not b.name.startswith(("DEF-", "MCH-", "ORG-", HELPER_PREFIX))))


main()
