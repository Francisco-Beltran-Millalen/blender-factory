import math

import bpy

import leg_mesh


def result(name, passed, detail):
    return {"name": name, "passed": bool(passed), "detail": detail}


def check_scene(ctx, step):
    names = sorted(obj.name for obj in bpy.data.objects)
    checks = [result("only_reference_empties", names == ["RefFront", "RefSide"], f"objects {names}")]
    for name in ("RefFront", "RefSide"):
        obj = bpy.data.objects.get(name)
        ok = obj is not None and obj.empty_display_type == "IMAGE" and obj.data is not None and obj.data.size[0] > 0
        checks.append(result(f"{name}_image_loaded", ok, f"size {tuple(obj.data.size) if ok else None}"))
    front = bpy.data.objects.get("RefFront")
    side = bpy.data.objects.get("RefSide")
    if front and side:
        delta = abs(front.location.z - side.location.z)
        checks.append(result("references_share_vertical_origin", delta < 1e-6, f"delta {delta:.6f} m"))
    return checks


def check_cylinder(ctx, step):
    obj = leg_mesh.leg_object()
    if obj is None:
        return [result("leg_exists", False, "no Leg.L")]
    bm = leg_mesh.open_bmesh(obj)
    sides = sorted({len(face.verts) for face in bm.faces})
    boundary = sum(1 for edge in bm.edges if edge.is_boundary)
    rings = [len(leg_mesh.ring_verts(bm, ring_id)) for ring_id in leg_mesh.ring_ids(bm)]
    checks = [
        result("eight_vertices_per_ring", rings == [8, 8], f"rings {rings}"),
        result("no_caps_all_quads", len(bm.faces) == 8 and sides == [4], f"faces {len(bm.faces)} sides {sides}"),
        result("two_open_rings", boundary == 16, f"boundary edges {boundary}"),
        result("origin_on_mirror_plane", obj.location.length < 1e-9, f"location {tuple(obj.location)}"),
    ]
    mirror = [mod for mod in obj.modifiers if mod.type == "MIRROR"]
    mirror_ok = len(mirror) == 1 and tuple(mirror[0].use_axis) == (True, False, False) and mirror[0].use_clip
    checks.append(result("mirror_x_with_clipping", mirror_ok, f"modifiers {[mod.type for mod in obj.modifiers]}"))
    bm.free()
    return checks


def ring_checks(bm, ring_id, label, ctx):
    case = ctx["case"]
    verts = leg_mesh.ring_verts(bm, ring_id)
    target = leg_mesh.ring_target(ctx["ref"], label)
    _, _, z = leg_mesh.centroid(verts)
    width_x = max(vert.co.x for vert in verts) - min(vert.co.x for vert in verts)
    width_y = max(vert.co.y for vert in verts) - min(vert.co.y for vert in verts)
    ref_x = 2 * target["rx"]
    ref_y = 2 * target["ry"]
    tolerance = case["ring_width_tolerance"]
    checks = [
        result(f"{label}_height", abs(z - target["z"]) <= case["ring_height_tolerance_m"], f"z {z:.4f} target {target['z']:.4f}"),
        result(f"{label}_front_width", abs(width_x - ref_x) <= tolerance * ref_x, f"{width_x:.4f} vs {ref_x:.4f}"),
        result(f"{label}_side_depth", abs(width_y - ref_y) <= tolerance * ref_y, f"{width_y:.4f} vs {ref_y:.4f}"),
    ]
    spec = case.get("tilts", {}).get(label, {})
    if spec.get("back_up_deg"):
        _, cy, _ = leg_mesh.centroid(verts)
        back = [vert.co.z for vert in verts if vert.co.y > cy + 1e-6]
        front = [vert.co.z for vert in verts if vert.co.y < cy - 1e-6]
        checks.append(result(f"{label}_back_higher", sum(back) / len(back) > sum(front) / len(front), "calf ring tilts up at the back"))
    if spec.get("inner_down_deg"):
        cx, _, _ = leg_mesh.centroid(verts)
        inner = [vert.co.z for vert in verts if vert.co.x < cx - 1e-6]
        outer = [vert.co.z for vert in verts if vert.co.x > cx + 1e-6]
        checks.append(result(f"{label}_inner_lower", sum(inner) / len(inner) < sum(outer) / len(outer), "thigh ring tilts down on the inside"))
    return checks


def groin_checks(bm, ring_id, ctx):
    case = ctx["case"]
    verts = leg_mesh.ring_verts(bm, ring_id)
    target = leg_mesh.groin_target(ctx["ref"], case)
    inner = min(verts, key=lambda vert: vert.co.x)
    outer = max(verts, key=lambda vert: vert.co.x)
    tolerance = case["ring_height_tolerance_m"]
    expected_angle = math.degrees(math.atan2(target["z_outer"] - target["z_inner"], target["x_outer"] - target["x_inner"]))
    angle = math.degrees(math.atan2(outer.co.z - inner.co.z, outer.co.x - inner.co.x))
    slope = (outer.co.z - inner.co.z) / (outer.co.x - inner.co.x)
    off_plane = max(abs(vert.co.z - (inner.co.z + (vert.co.x - inner.co.x) * slope)) for vert in verts)
    gap = case["groin_inner_gap_max_m"]
    return [
        result("groin_inner_at_crotch", abs(inner.co.z - target["z_inner"]) <= tolerance, f"inner z {inner.co.z:.4f} crotch {target['z_inner']:.4f}"),
        result("groin_outer_at_upper_thigh", abs(outer.co.z - target["z_outer"]) <= tolerance, f"outer z {outer.co.z:.4f} upper thigh {target['z_outer']:.4f}"),
        result("groin_angle", abs(angle - expected_angle) <= case["groin_angle_tolerance_deg"], f"{angle:.1f} deg vs {expected_angle:.1f} deg"),
        result("groin_ring_planar", off_plane <= tolerance, f"max off-plane {off_plane:.4f} m"),
        result("groin_inner_near_mirror_plane", 0 <= inner.co.x <= gap, f"inner x {inner.co.x:.4f} m, max {gap}"),
    ]


def check_rings(ctx, step):
    case = ctx["case"]
    obj = leg_mesh.leg_object()
    bm = leg_mesh.open_bmesh(obj)
    labels = case["rings_bottom_to_top"][: step["rings"]]
    expected_ids = [leg_mesh.ring_id_of(case, label) for label in labels]
    ids = leg_mesh.ring_ids(bm)
    sizes = [len(leg_mesh.ring_verts(bm, ring_id)) for ring_id in ids]
    checks = [result("ring_ids", ids == expected_ids, f"{ids}, expected {expected_ids}")]
    checks.append(result("eight_vertices_per_ring", all(size == 8 for size in sizes), f"sizes {sizes}"))
    checks.append(result("all_quads", all(len(face.verts) == 4 for face in bm.faces), f"faces {len(bm.faces)}"))
    heights = [leg_mesh.centroid(leg_mesh.ring_verts(bm, ring_id))[2] for ring_id in ids]
    checks.append(result("rings_ascend", all(b > a for a, b in zip(heights, heights[1:])), f"heights {[round(h, 3) for h in heights]}"))
    if ids == expected_ids:
        for ring_id, label in zip(ids, labels):
            if label == "groin_crease":
                checks.extend(groin_checks(bm, ring_id, ctx))
            else:
                checks.extend(ring_checks(bm, ring_id, label, ctx))
    bm.free()
    return checks


def knee_rings(case):
    knee = leg_mesh.ring_id_of(case, "knee")
    half = leg_mesh.RING_SPACING // 2
    return knee - half, knee, knee + half


def check_knee_loop_cuts(ctx, step):
    case = ctx["case"]
    obj = leg_mesh.leg_object()
    bm = leg_mesh.open_bmesh(obj)
    lower, knee, upper = knee_rings(case)
    sizes = {ring_id: len(leg_mesh.ring_verts(bm, ring_id)) for ring_id in leg_mesh.ring_ids(bm)}
    z = {ring_id: leg_mesh.centroid(leg_mesh.ring_verts(bm, ring_id))[2] for ring_id in (lower, knee, upper)}
    z_below = leg_mesh.centroid(leg_mesh.ring_verts(bm, leg_mesh.ring_id_of(case, "below_knee")))[2]
    z_above = leg_mesh.centroid(leg_mesh.ring_verts(bm, leg_mesh.ring_id_of(case, "above_knee")))[2]
    fraction = case["knee_loop_fraction"]
    expected_lower = z[knee] - (z[knee] - z_below) * fraction
    expected_upper = z[knee] + (z_above - z[knee]) * fraction
    tolerance = case["ring_height_tolerance_m"]
    checks = [
        result("two_new_rings_of_eight", sizes.get(lower) == 8 and sizes.get(upper) == 8, f"sizes {sizes}"),
        result("lower_loop_height", abs(z[lower] - expected_lower) <= tolerance, f"{z[lower]:.4f} vs {expected_lower:.4f}"),
        result("upper_loop_height", abs(z[upper] - expected_upper) <= tolerance, f"{z[upper]:.4f} vs {expected_upper:.4f}"),
        result("all_quads", all(len(face.verts) == 4 for face in bm.faces), f"faces {len(bm.faces)}"),
    ]
    bm.free()
    return checks


def check_knee_side_merge(ctx, step):
    case = ctx["case"]
    obj = leg_mesh.leg_object()
    bm = leg_mesh.open_bmesh(obj)
    lower, knee, upper = knee_rings(case)
    sizes = {ring_id: len(leg_mesh.ring_verts(bm, ring_id)) for ring_id in leg_mesh.ring_ids(bm)}
    expected = {ring_id: 8 for ring_id in sizes}
    expected[lower] = 6
    expected[upper] = 6
    knee_verts = leg_mesh.ring_verts(bm, knee)
    valences = sorted(len(vert.link_edges) for vert in knee_verts)
    poles = [vert for vert in knee_verts if len(vert.link_edges) == 6]
    pole_sides = sorted(vert.co.x for vert in poles)
    knee_x = [vert.co.x for vert in knee_verts]
    front = min(knee_verts, key=lambda vert: vert.co.y)
    front_lower = min(leg_mesh.ring_verts(bm, lower), key=lambda vert: vert.co.y)
    front_upper = min(leg_mesh.ring_verts(bm, upper), key=lambda vert: vert.co.y)
    boundary = sum(1 for edge in bm.edges if edge.is_boundary)
    non_manifold = sum(1 for edge in bm.edges if len(edge.link_faces) > 2)
    checks = [
        result("all_quads", all(len(face.verts) == 4 for face in bm.faces), f"faces {len(bm.faces)}"),
        result("knee_loops_reduced_to_six", sizes == expected, f"ring sizes {sizes}"),
        result("knee_valence_signature", valences == [3, 3, 3, 3, 4, 4, 6, 6], f"knee valences {valences}"),
        result("poles_on_both_sides", len(poles) == 2 and abs(pole_sides[0] - min(knee_x)) < 1e-6 and abs(pole_sides[1] - max(knee_x)) < 1e-6, f"pole x {[round(x, 4) for x in pole_sides]}"),
        result("kneecap_most_forward", front.co.y <= front_lower.co.y and front.co.y <= front_upper.co.y, f"knee front y {front.co.y:.4f}, loops {front_lower.co.y:.4f} / {front_upper.co.y:.4f}"),
        result("only_ankle_and_top_open", boundary == 16, f"boundary edges {boundary}"),
        result("manifold", non_manifold == 0, f"edges with more than two faces {non_manifold}"),
    ]
    bm.free()
    return checks


def iou(bm, profile, axis, z_max):
    overlap = 0.0
    union = 0.0
    for z, a0, a1 in profile:
        if z > z_max:
            continue
        extent = leg_mesh.slice_extent(bm, z, axis)
        if extent is None:
            union += a1 - a0
            continue
        b0, b1 = extent
        inter = max(0.0, min(a1, b1) - max(a0, b0))
        overlap += inter
        union += (max(a1, b1) - min(a0, b0)) if inter > 0 else (a1 - a0) + (b1 - b0)
    return overlap / union if union else 0.0


def check_final(ctx, step):
    obj = leg_mesh.leg_object()
    bm = leg_mesh.open_bmesh(obj)
    top_id = max(leg_mesh.ring_ids(bm))
    z_max = min(vert.co.z for vert in leg_mesh.ring_verts(bm, top_id))
    front = iou(bm, ctx["ref"]["front_profile"], 0, z_max)
    side = iou(bm, ctx["ref"]["side_profile"], 1, z_max)
    threshold = ctx["case"]["silhouette_iou_min"]
    triangles = sum(len(face.verts) - 2 for face in bm.faces)
    low, high = ctx["case"]["triangle_budget"]
    checks = [
        result("front_silhouette_iou", front >= threshold, f"IoU {front:.3f}, minimum {threshold}, up to z {z_max:.3f}"),
        result("side_silhouette_iou", side >= threshold, f"IoU {side:.3f}, minimum {threshold}, up to z {z_max:.3f}"),
        result("all_quads", all(len(face.verts) == 4 for face in bm.faces), f"faces {len(bm.faces)}"),
        result("triangle_budget", low <= triangles <= high, f"{triangles} triangles, budget {low}-{high}"),
    ]
    bm.free()
    return checks


CHECKS = {
    "scene": check_scene,
    "cylinder": check_cylinder,
    "rings": check_rings,
    "knee_loop_cuts": check_knee_loop_cuts,
    "knee_side_merge": check_knee_side_merge,
    "final": check_final,
}
