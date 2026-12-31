"""Puts the new body and the reference sheet in the open tiefling scene. Nothing is deleted: the body before goes to the hidden collection `Anterior`.
Horns, hair and tail are the ones there were, only moved to the new head and hips.
    BODY=<out of tiefling_body.py>; run it with exec() in Blender, or  blender -b tiefling.blend --python this -- body.blend out.blend"""
import os
import sys

import bpy
from math import pi
from mathutils import Vector

U, FLOOR = 1.75 / 868, 930


def reference(folder):
    """The sheet beside her, and its front and side figures over her, see-through, only in the straight orthographic views."""
    group = bpy.data.collections.get("Referencias") or bpy.data.collections.new("Referencias")
    if group.name not in {c.name for c in bpy.context.scene.collection.children_recursive}:
        bpy.context.scene.collection.children.link(group)
    for name, file, left, top, w, h, middle, place, turn in (
            ("RefFrente", "tiefling-front.png", 0, 10, 366, 940, 188, (0, 0.9, 0), 0),
            ("RefLado", "tiefling-side.png", 368, 10, 242, 940, 472, (-0.9, 0, 0), pi / 2),
            ("RefHoja", "tiefling-turnaround.png", 0, 0, 1536, 1024, 0, (0.75, 0.9, 0), 0)):
        ob = bpy.data.objects.get(name) or bpy.data.objects.new(name, None)
        if ob.name not in group.objects:
            group.objects.link(ob)
        ob.empty_display_type = "IMAGE"
        ob.data = bpy.data.images.load(os.path.join(folder, file), check_existing=True)
        ob.empty_display_size = max(w, h) * U
        ob.empty_image_offset = ((left - middle) / w, (top + h - FLOOR) / -h)
        over = name != "RefHoja"
        ob.empty_image_depth, ob.empty_image_side = "FRONT" if over else "BACK", "FRONT"
        ob.use_empty_image_alpha, ob.color[3] = over, 0.35 if over else 1
        ob.show_empty_image_perspective, ob.show_empty_image_only_axis_aligned = not over, over
        ob.location, ob.rotation_euler, ob.hide_select = place, (pi / 2, 0, turn), True


def assemble(path):
    scene = bpy.context.scene
    assert not bpy.data.objects.get("TieflingTorso"), "the new body is already here"
    old = bpy.data.collections.new("Anterior")
    scene.collection.children.link(old)
    extra = bpy.data.collections.new("Extras")
    scene.collection.children.link(extra)
    for o in list(scene.collection.objects):
        to = {"Tiefling": old, "Brows": old, "Mark": old, "Tendrils": old, "TendrilRings": old,
              "Horns": extra, "Hair": extra, "Tail": extra, "TailSpade": extra}.get(o.name)
        if to:
            to.objects.link(o)
            scene.collection.objects.unlink(o)
    for o in extra.objects:                                   # the first ones stay with the body before
        c = o.copy()
        c.data = o.data.copy()
        c.name = o.name + "Anterior"
        old.objects.link(c)
    with bpy.data.libraries.load(path) as (a, b):
        b.collections = ["Body"]
    scene.collection.children.link(b.collections[0])
    move = {"Horns": FIT_HORNS, "Hair": FIT_HAIR, "Tail": FIT_TAIL, "TailSpade": FIT_TAIL}
    for n, f in move.items():
        o = bpy.data.objects[n]
        for v in o.data.vertices:
            v.co = f(v.co)
        o.data.update()
    bpy.data.objects["Tail"].data.materials[0] = bpy.data.materials["TieflingF_skin"]
    old.hide_viewport = old.hide_render = True


def FIT_HORNS(p):
    return Vector((p.x * 1.05 + 0.006, p.y + 0.028, p.z - 0.012))


def FIT_HAIR(p):
    back = min(max((p.y + 0.02) / 0.05, 0), 1)                # the new skull reaches further back, and so do the shoulders
    low = min(max((1.55 - p.z) / 0.15, 0), 1)
    return Vector((p.x, p.y + 0.02 + 0.017 * back + 0.022 * back * low, p.z - 0.004))


def FIT_TAIL(p):
    return Vector((p.x, p.y + 0.02, p.z - 0.03))


if "--" in sys.argv and bpy.app.background:
    body, out = sys.argv[sys.argv.index("--") + 1:][:2]
    reference(os.path.join(os.path.dirname(os.path.abspath(__file__)), "references"))
    assemble(os.path.abspath(body))
    bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(out), copy=True)
