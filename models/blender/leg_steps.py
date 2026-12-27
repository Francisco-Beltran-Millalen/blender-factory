import math

import bmesh
import bpy

import leg_mesh


def reference_empty(name, image, crop, ref, rotation, location_axis, depth):
    mpp = ref["meters_per_px"]
    empty = bpy.data.objects.new(name, None)
    empty.empty_display_type = "IMAGE"
    empty.data = image
    empty.empty_display_size = max(crop["width"], crop["height"]) * mpp
    empty.empty_image_offset = (-0.5, -0.5)
    empty.empty_image_depth = "BACK"
    empty.show_empty_image_only_axis_aligned = True
    empty.rotation_euler = rotation
    center_px = ref["front_center_px"] if name == "RefFront" else ref["side_center_px"]
    horizontal = (crop["x0"] + crop["width"] / 2 - center_px) * mpp
    vertical = (ref["ankle_row"] - crop["height"] / 2) * mpp
    location = [0.0, 0.0, vertical]
    location[location_axis] = horizontal
    location[1 - location_axis] = depth
    empty.location = location
    bpy.context.scene.collection.objects.link(empty)
    return empty


def scene(ctx, step):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    ref = ctx["ref"]
    work = ctx["work"]
    front = bpy.data.images.load(str(work / ref["front_crop"]["file"]))
    side = bpy.data.images.load(str(work / ref["side_crop"]["file"]))
    reference_empty("RefFront", front, ref["front_crop"], ref, (math.pi / 2, 0.0, 0.0), 0, 0.6)
    reference_empty("RefSide", side, ref["side_crop"], ref, (math.pi / 2, 0.0, math.pi / 2), 1, -0.6)


def cylinder(ctx, step):
    bpy.ops.mesh.primitive_cylinder_add(vertices=8, radius=0.05, depth=0.1, end_fill_type="NOTHING", location=(0.0, 0.0, 0.0))
    obj = bpy.context.active_object
    obj.name = leg_mesh.LEG
    obj.data.name = leg_mesh.LEG
    labels = ctx["case"]["rings_bottom_to_top"]
    bottom = leg_mesh.ring_id_of(ctx["case"], labels[0])
    top = leg_mesh.ring_id_of(ctx["case"], labels[1])
    bm = leg_mesh.open_bmesh(obj)
    layer = leg_mesh.ring_layer(bm)
    for vert in bm.verts:
        vert[layer] = bottom if vert.co.z < 0 else top
    leg_mesh.close_bmesh(bm, obj)
    mirror = obj.modifiers.new("Mirror", "MIRROR")
    mirror.use_axis = (True, False, False)
    mirror.use_clip = True
    mirror.use_mirror_merge = True


def fit_cylinder(ctx, step):
    obj = leg_mesh.leg_object()
    bm = leg_mesh.open_bmesh(obj)
    case = ctx["case"]
    for label in case["rings_bottom_to_top"][:2]:
        leg_mesh.fit_ring(bm, leg_mesh.ring_id_of(case, label), label, ctx["ref"], case)
    leg_mesh.close_bmesh(bm, obj)


def extrude(ctx, step):
    obj = leg_mesh.leg_object()
    bm = leg_mesh.open_bmesh(obj)
    case = ctx["case"]
    layer = leg_mesh.ring_layer(bm)
    top = max(leg_mesh.ring_ids(bm))
    top_verts = set(leg_mesh.ring_verts(bm, top))
    edges = [edge for edge in bm.edges if edge.is_boundary and all(vert in top_verts for vert in edge.verts)]
    result = bmesh.ops.extrude_edge_only(bm, edges=edges)
    new_id = leg_mesh.ring_id_of(case, step["label"])
    for elem in result["geom"]:
        if isinstance(elem, bmesh.types.BMVert):
            elem[layer] = new_id
    if step["label"] == "groin_crease":
        leg_mesh.fit_groin_ring(bm, new_id, ctx["ref"], case)
    else:
        leg_mesh.fit_ring(bm, new_id, step["label"], ctx["ref"], case)
    leg_mesh.close_bmesh(bm, obj)


def loop_cut(bm, ring_a, ring_b, fraction_from_a, new_id):
    layer = leg_mesh.ring_layer(bm)
    edges = [edge for edge in bm.edges if {edge.verts[0][layer], edge.verts[1][layer]} == {ring_a, ring_b}]
    percents = {edge: (fraction_from_a if edge.verts[0][layer] == ring_a else 1 - fraction_from_a) for edge in edges}
    existing = {vert.co.to_tuple(7) for vert in bm.verts}
    bmesh.ops.subdivide_edges(bm, edges=edges, cuts=1, edge_percents=percents, use_grid_fill=True)
    for vert in bm.verts:
        if vert.co.to_tuple(7) not in existing:
            vert[layer] = new_id


def knee_loop_cuts(ctx, step):
    obj = leg_mesh.leg_object()
    bm = leg_mesh.open_bmesh(obj)
    case = ctx["case"]
    fraction = case["knee_loop_fraction"]
    knee = leg_mesh.ring_id_of(case, "knee")
    below = leg_mesh.ring_id_of(case, "below_knee")
    above = leg_mesh.ring_id_of(case, "above_knee")
    loop_cut(bm, knee, below, fraction, knee - leg_mesh.RING_SPACING // 2)
    loop_cut(bm, knee, above, fraction, knee + leg_mesh.RING_SPACING // 2)
    for ring_id in (knee - leg_mesh.RING_SPACING // 2, knee + leg_mesh.RING_SPACING // 2):
        verts = leg_mesh.ring_verts(bm, ring_id)
        _, _, z = leg_mesh.centroid(verts)
        leg_mesh.place_ring(verts, leg_mesh.target_at(ctx["ref"], z))
    leg_mesh.close_bmesh(bm, obj)


def merge_side_column(bm, column, ring_id):
    layer = leg_mesh.ring_layer(bm)
    target = leg_mesh.centroid(column)
    bmesh.ops.pointmerge(bm, verts=column, merge_co=target)
    pole = next(vert for vert in column if vert.is_valid)
    pole[layer] = ring_id
    edges = [edge for edge in pole.link_edges if len(edge.link_faces) == 2 and all(len(face.verts) == 3 for face in edge.link_faces)]
    bmesh.ops.dissolve_edges(bm, edges=edges, use_verts=False)


def knee_side_merge(ctx, step):
    obj = leg_mesh.leg_object()
    bm = leg_mesh.open_bmesh(obj)
    knee = leg_mesh.ring_id_of(ctx["case"], "knee")
    rings = [knee - leg_mesh.RING_SPACING // 2, knee, knee + leg_mesh.RING_SPACING // 2]
    for pick in (max, min):
        column = [pick(leg_mesh.ring_verts(bm, ring_id), key=lambda vert: vert.co.x) for ring_id in rings]
        merge_side_column(bm, column, knee)
    leg_mesh.close_bmesh(bm, obj)


def final_review(ctx, step):
    return None


ACTIONS = {
    "scene": scene,
    "cylinder": cylinder,
    "fit_cylinder": fit_cylinder,
    "extrude": extrude,
    "knee_loop_cuts": knee_loop_cuts,
    "knee_side_merge": knee_side_merge,
    "final_review": final_review,
}
