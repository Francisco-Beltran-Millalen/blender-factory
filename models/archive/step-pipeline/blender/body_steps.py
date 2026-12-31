import json
import math

import bmesh
import bpy
from mathutils import Matrix, Vector

import kit
from factory.pipeline import steps_for

HALF_ANGLES = [-90, -54, -18, 18, 54, 90]
GUIDE_COLOR = (0.55, 0.7, 0.85, 1.0)


def ring_id(case, label):
    return (case["rings"].index(label) + 1) * kit.RING_SPACING


def part_object(case):
    return bpy.data.objects.get(case["object"])


def final_mesh_path(root, name):
    case = json.loads((root / "cases" / f"{name}.json").read_text())
    last = steps_for(case)[-1]["id"]
    return root / "work" / name / "results" / f"{last}.mesh.json"


def add_mirror(obj, clip):
    mirror = obj.modifiers.new("Mirror", "MIRROR")
    mirror.use_axis = (True, False, False)
    mirror.use_clip = clip
    mirror.use_mirror_merge = True
    return mirror


def place(bm, verts, positions):
    slot = kit.int_layer(bm, kit.SLOT)
    for vert in verts:
        vert.co = Vector(positions[vert[slot]])


def scene(ctx, step):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    for name in ctx["case"].get("requires", []):
        path = final_mesh_path(ctx["root"], name)
        guide = kit.load_mesh_object(f"Guide.{name}", path, GUIDE_COLOR)
        add_mirror(guide, False)


def new_part(ctx, sides):
    case = ctx["case"]
    bpy.ops.mesh.primitive_cylinder_add(vertices=sides, radius=0.1, depth=0.1, end_fill_type="NOTHING", location=(0.0, 0.0, 0.0))
    obj = bpy.context.active_object
    obj.name = case["object"]
    obj.data.name = case["object"]
    return obj


def first_ring_on_top(ctx):
    rings = ctx["body"]["rings"]
    first, second = ctx["case"]["rings"][:2]
    return sum(vert[2] for vert in rings[first]) > sum(vert[2] for vert in rings[second])


def assign_rings(ctx, bm):
    case = ctx["case"]
    ring = kit.int_layer(bm, kit.RING)
    on_top = first_ring_on_top(ctx)
    for vert in bm.verts:
        upper = vert.co.z > 0
        vert[ring] = ring_id(case, case["rings"][0] if upper == on_top else case["rings"][1])


def half_cylinder(ctx, step):
    obj = new_part(ctx, ctx["case"]["sides"])
    bm = kit.open_bmesh(obj)
    turn = math.pi / 2 - min((math.atan2(vert.co.y, vert.co.x) for vert in bm.verts), key=lambda angle: abs(angle - math.pi / 2))
    bmesh.ops.rotate(bm, verts=bm.verts, cent=(0.0, 0.0, 0.0), matrix=Matrix.Rotation(turn, 3, "Z"))
    bmesh.ops.delete(bm, geom=[vert for vert in bm.verts if vert.co.x < -1e-6], context="VERTS")
    slot = kit.int_layer(bm, kit.SLOT)
    for vert in bm.verts:
        angle = math.degrees(math.atan2(vert.co.y, vert.co.x))
        vert[slot] = min(range(len(HALF_ANGLES)), key=lambda index: abs(HALF_ANGLES[index] - angle))
        if abs(vert.co.x) < 1e-6:
            vert.co.x = 0.0
    assign_rings(ctx, bm)
    kit.close_bmesh(bm, obj)
    add_mirror(obj, True)


def full_cylinder(ctx, step):
    sides = ctx["case"]["sides"]
    obj = new_part(ctx, sides)
    bm = kit.open_bmesh(obj)
    slot = kit.int_layer(bm, kit.SLOT)
    for upper in (True, False):
        ring = sorted((vert for vert in bm.verts if (vert.co.z > 0) == upper), key=lambda vert: math.atan2(vert.co.y, vert.co.x) % (2 * math.pi))
        for index, vert in enumerate(ring):
            vert[slot] = index
    assign_rings(ctx, bm)
    kit.close_bmesh(bm, obj)
    add_mirror(obj, False)


def fit_first_rings(ctx, step):
    case = ctx["case"]
    obj = part_object(case)
    bm = kit.open_bmesh(obj)
    for label in case["rings"][:2]:
        place(bm, kit.ring_verts(bm, ring_id(case, label)), ctx["body"]["rings"][label])
    kit.close_bmesh(bm, obj)


def extrude(ctx, step):
    case = ctx["case"]
    obj = part_object(case)
    bm = kit.open_bmesh(obj)
    ring = kit.int_layer(bm, kit.RING)
    slot = kit.int_layer(bm, kit.SLOT)
    labels = case["rings"]
    source_id = ring_id(case, labels[labels.index(step["label"]) - 1])
    source = set(kit.ring_verts(bm, source_id))
    edges = [edge for edge in bm.edges if edge.is_boundary and all(vert in source for vert in edge.verts)]
    result = bmesh.ops.extrude_edge_only(bm, edges=edges)
    new_id = ring_id(case, step["label"])
    new_verts = [elem for elem in result["geom"] if isinstance(elem, bmesh.types.BMVert)]
    for vert in new_verts:
        origin = next(edge.other_vert(vert) for edge in vert.link_edges if edge.other_vert(vert) in source)
        vert[ring] = new_id
        vert[slot] = origin[slot]
    place(bm, new_verts, ctx["body"]["rings"][step["label"]])
    kit.close_bmesh(bm, obj)


def bridge_leg_hole(ctx, step):
    case = ctx["case"]
    obj = part_object(case)
    bm = kit.open_bmesh(obj)
    ring = kit.int_layer(bm, kit.RING)
    slot = kit.int_layer(bm, kit.SLOT)
    rings = ctx["body"]["rings"]
    loop_id = ring_id(case, "leg_loop")
    hole_id = loop_id + kit.RING_SPACING
    loop = kit.by_slot(kit.ring_verts(bm, loop_id), bm)
    for index in (6, 7):
        vert = bm.verts.new(rings["leg_loop"][index])
        vert[ring] = loop_id
        vert[slot] = index
        loop.append(vert)
    hole = []
    for index, position in enumerate(rings["leg_hole"]):
        vert = bm.verts.new(position)
        vert[ring] = hole_id
        vert[slot] = index
        hole.append(vert)
    for index in range(8):
        following = (index + 1) % 8
        bm.faces.new((loop[index], loop[following], hole[following], hole[index]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    kit.close_bmesh(bm, obj)


SHOULDER_LOOPS = ["deltoid_cap", "deltoid", "armpit"]


def shoulder_id(case, label):
    return (len(case["rings"]) + 1 + SHOULDER_LOOPS.index(label)) * kit.RING_SPACING


def extrude_region(bm, region, slot_of, new_id, positions, keep_cap):
    ring = kit.int_layer(bm, kit.RING)
    slot = kit.int_layer(bm, kit.SLOT)
    result = bmesh.ops.extrude_face_region(bm, geom=region)
    new_verts = [elem for elem in result["geom"] if isinstance(elem, bmesh.types.BMVert)]
    new_faces = [elem for elem in result["geom"] if isinstance(elem, bmesh.types.BMFace)]
    fresh = set(new_verts)
    for vert in new_verts:
        origin = next(edge.other_vert(vert) for edge in vert.link_edges if edge.other_vert(vert) not in fresh and slot_of(edge.other_vert(vert)) is not None)
        target = slot_of(origin)
        vert[ring] = new_id
        vert[slot] = target
        vert.co = Vector(positions[target])
    bmesh.ops.delete(bm, geom=region if keep_cap else region + new_faces, context="FACES")
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return new_faces


def open_shoulder(ctx, step):
    case = ctx["case"]
    obj = part_object(case)
    bm = kit.open_bmesh(obj)
    ring = kit.int_layer(bm, kit.RING)
    slot = kit.int_layer(bm, kit.SLOT)
    hole_map = {(ring_id(case, label), index): arm_slot for arm_slot, (label, index) in enumerate(ctx["body"]["arm_hole_slots"])}
    region = [face for face in bm.faces if all((vert[ring], vert[slot]) in hole_map for vert in face.verts)]
    label = step["label"]
    extrude_region(bm, region, lambda vert: hole_map.get((vert[ring], vert[slot])), shoulder_id(case, label), ctx["body"]["rings"][label], True)
    kit.close_bmesh(bm, obj)


def extrude_shoulder(ctx, step):
    case = ctx["case"]
    obj = part_object(case)
    bm = kit.open_bmesh(obj)
    ring = kit.int_layer(bm, kit.RING)
    slot = kit.int_layer(bm, kit.SLOT)
    label = step["label"]
    source = shoulder_id(case, SHOULDER_LOOPS[SHOULDER_LOOPS.index(label) - 1])
    cap = [face for face in bm.faces if all(vert[ring] == source for vert in face.verts)]
    extrude_region(bm, cap, lambda vert: vert[slot] if vert[ring] == source else None, shoulder_id(case, label), ctx["body"]["rings"][label], label != "armpit")
    kit.close_bmesh(bm, obj)


def lateral_key(ctx):
    lateral = Vector(ctx["body"]["arm"]["lateral"])
    return lambda vert: vert.co.dot(lateral)


def joint_loop_cuts(ctx, step):
    case = ctx["case"]
    obj = part_object(case)
    bm = kit.open_bmesh(obj)
    labels = case["rings"]
    joint = ring_id(case, case["joint"])
    above = ring_id(case, labels[labels.index(case["joint"]) - 1])
    below = ring_id(case, labels[labels.index(case["joint"]) + 1])
    fraction = ctx["body_case"]["measured"]["joint_loop_fraction"]["value"]
    half = kit.RING_SPACING // 2
    kit.loop_cut(bm, joint, above, fraction, joint - half)
    kit.loop_cut(bm, joint, below, fraction, joint + half)
    kit.close_bmesh(bm, obj)


def joint_side_merge(ctx, step):
    case = ctx["case"]
    obj = part_object(case)
    bm = kit.open_bmesh(obj)
    joint = ring_id(case, case["joint"])
    half = kit.RING_SPACING // 2
    key = lateral_key(ctx)
    for pick in (max, min):
        column = [pick(kit.ring_verts(bm, ring), key=key) for ring in (joint - half, joint, joint + half)]
        kit.merge_side_column(bm, column, joint)
    kit.close_bmesh(bm, obj)


def final_review(ctx, step):
    return None


ACTIONS = {
    "scene": scene,
    "half_cylinder": half_cylinder,
    "full_cylinder": full_cylinder,
    "fit_first_rings": fit_first_rings,
    "extrude": extrude,
    "bridge_leg_hole": bridge_leg_hole,
    "open_shoulder": open_shoulder,
    "extrude_shoulder": extrude_shoulder,
    "joint_loop_cuts": joint_loop_cuts,
    "joint_side_merge": joint_side_merge,
    "final_review": final_review,
}
