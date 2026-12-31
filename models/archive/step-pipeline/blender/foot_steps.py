import bmesh
import bpy

import kit
from body_steps import add_mirror, part_object, ring_id

BACK_HALF = [4, 5, 6, 7, 0]
FRONT_HALF = [0, 1, 2, 3, 4]
SOLE_MID = 6


def lookup(bm):
    ring = kit.int_layer(bm, kit.RING)
    slot = kit.int_layer(bm, kit.SLOT)
    return {(vert[ring], vert[slot]): vert for vert in bm.verts}


def new_vert(bm, position, ring, slot):
    vert = bm.verts.new(position)
    vert[kit.int_layer(bm, kit.RING)] = ring
    vert[kit.int_layer(bm, kit.SLOT)] = slot
    return vert


def finish(bm, obj):
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    kit.close_bmesh(bm, obj)


def drop_heel(ctx, step):
    case = ctx["case"]
    rings = ctx["body"]["rings"]
    obj = bpy.data.objects.new(case["object"], bpy.data.meshes.new(case["object"]))
    bpy.context.scene.collection.objects.link(obj)
    bm = kit.open_bmesh(obj)
    for name in (kit.RING, kit.SLOT):
        kit.int_layer(bm, name)
    ankle = [new_vert(bm, position, ring_id(case, "ankle"), slot) for slot, position in enumerate(rings["ankle"])]
    for index, vert in enumerate(ankle):
        bm.edges.new((vert, ankle[(index + 1) % 8]))
    heel = {slot: new_vert(bm, rings["heel"][slot], ring_id(case, "heel"), slot) for slot in BACK_HALF}
    for a, b in zip(BACK_HALF, BACK_HALF[1:]):
        bm.faces.new((ankle[a], ankle[b], heel[b], heel[a]))
    finish(bm, obj)
    add_mirror(obj, False)


def bridge(bm, source, target):
    for index in range(8):
        following = (index + 1) % 8
        bm.faces.new((source[index], source[following], target[following], target[index]))


def advance(ctx, step, bm, source):
    case = ctx["case"]
    label = step["label"]
    target = [new_vert(bm, position, ring_id(case, label), slot) for slot, position in enumerate(ctx["body"]["rings"][label])]
    bridge(bm, source, target)


def turn_forward(ctx, step):
    case = ctx["case"]
    obj = part_object(case)
    bm = kit.open_bmesh(obj)
    verts = lookup(bm)
    ankle, heel = ring_id(case, "ankle"), ring_id(case, "heel")
    middle = new_vert(bm, ctx["body"]["rings"]["heel_mid"], heel, 8)
    opening = [verts[ankle, slot] for slot in FRONT_HALF] + [verts[heel, 4], middle, verts[heel, 0]]
    advance(ctx, step, bm, opening)
    finish(bm, obj)


def extrude_foot(ctx, step):
    case = ctx["case"]
    obj = part_object(case)
    bm = kit.open_bmesh(obj)
    verts = lookup(bm)
    previous = ring_id(case, case["rings"][case["rings"].index(step["label"]) - 1])
    advance(ctx, step, bm, [verts[previous, slot] for slot in range(8)])
    finish(bm, obj)


def close_foot(ctx, step):
    case = ctx["case"]
    obj = part_object(case)
    bm = kit.open_bmesh(obj)
    verts = lookup(bm)
    toes, heel, tip_id = (ring_id(case, label) for label in ("toes", "heel", "toe_tip"))
    tip = {slot: new_vert(bm, ctx["body"]["rings"]["toe_tip"][slot], tip_id, slot) for slot in (1, 2, 3)}
    tip[0], tip[4] = verts[toes, 7], verts[toes, 5]
    for slot in range(4):
        bm.faces.new((verts[toes, slot], verts[toes, slot + 1], tip[slot + 1], tip[slot]))
    bm.faces.new((verts[toes, SOLE_MID], tip[0], tip[1], tip[2]))
    bm.faces.new((verts[toes, SOLE_MID], tip[2], tip[3], tip[4]))
    bm.faces.new((verts[heel, 8], verts[heel, 0], verts[heel, 7], verts[heel, 6]))
    bm.faces.new((verts[heel, 8], verts[heel, 6], verts[heel, 5], verts[heel, 4]))
    finish(bm, obj)


ACTIONS = {"drop_heel": drop_heel, "turn_forward": turn_forward, "extrude_foot": extrude_foot, "close_foot": close_foot}
