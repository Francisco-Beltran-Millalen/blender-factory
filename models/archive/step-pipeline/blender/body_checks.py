import json
import math

import bpy
from mathutils import Vector

import body_steps
import kit


def result(name, passed, detail):
    return {"name": name, "passed": bool(passed), "detail": detail}


def all_quads(bm):
    sides = sorted({len(face.verts) for face in bm.faces})
    return result("all_quads", sides == [4], f"{len(bm.faces)} faces, sides {sides}")


def manifold(bm):
    bad = sum(1 for edge in bm.edges if len(edge.link_faces) > 2 or len(edge.link_faces) == 0)
    return result("manifold", bad == 0, f"edges with no face or more than two faces: {bad}")


def unfolded(bm):
    worst = 1.0
    for face in bm.faces:
        a, b, c, d = (vert.co for vert in face.verts)
        for first, second in (((b - a).cross(c - a), (c - a).cross(d - a)), ((c - b).cross(d - b), (d - b).cross(a - b))):
            worst = min(worst, first.normalized().dot(second.normalized()))
    return result("quads_not_folded", worst > 0.0, f"worst cosine between the two halves of a quad {worst:.2f}")


def is_half(case):
    return case["part"] in ("pelvis", "torso")


def positions_match(bm, verts, positions, tolerance, name):
    slot = kit.int_layer(bm, kit.SLOT)
    worst = max((vert.co - Vector(positions[vert[slot]])).length for vert in verts) if verts else math.inf
    return result(name, worst <= tolerance, f"max distance to the body spec {worst * 1000:.2f} mm")


def seam_on_mirror_plane(bm):
    seam = [vert for vert in bm.verts if abs(vert.co.x) < 1e-4]
    off = max((abs(vert.co.x) for vert in seam), default=0.0)
    return result("seam_on_mirror_plane", off == 0.0 and all(vert.co.x >= 0 for vert in bm.verts), f"{len(seam)} seam vertices, max |x| {off:.2e}")


def boundary_edges(bm):
    return [edge for edge in bm.edges if edge.is_boundary]


def open_rings(bm, half):
    ring = kit.int_layer(bm, kit.RING)
    counts = {}
    for edge in boundary_edges(bm):
        a, b = edge.verts
        if half and a.co.x == 0.0 and b.co.x == 0.0:
            continue
        key = a[ring] if a[ring] == b[ring] else "mixed"
        counts[key] = counts.get(key, 0) + 1
    return counts


def check_scene(ctx, step):
    names = sorted(obj.name for obj in bpy.data.objects)
    expected = sorted(f"Guide.{name}" for name in ctx["case"].get("requires", []))
    return [result("only_guides_of_finished_parts", names == expected, f"objects {names}")]


def check_start_cylinder(ctx, step):
    case = ctx["case"]
    obj = body_steps.part_object(case)
    if obj is None:
        return [result("part_exists", False, f"no {case['object']}")]
    bm = kit.open_bmesh(obj)
    half = is_half(case)
    per_ring = 6 if half else case["sides"]
    sizes = [len(kit.ring_verts(bm, ring)) for ring in kit.ring_ids(bm)]
    slot = kit.int_layer(bm, kit.SLOT)
    slots_ok = all(sorted(vert[slot] for vert in kit.ring_verts(bm, ring)) == list(range(per_ring)) for ring in kit.ring_ids(bm))
    mirror = [mod for mod in obj.modifiers if mod.type == "MIRROR"]
    checks = [
        result("two_rings", sizes == [per_ring, per_ring], f"ring sizes {sizes}, expected {per_ring}"),
        result("slots_cover_each_ring", slots_ok, "every ring has slots 0..n-1 once"),
        result("open_quads", len(bm.faces) == per_ring - (1 if half else 0) and all(len(face.verts) == 4 for face in bm.faces), f"faces {len(bm.faces)}"),
        result("origin_on_mirror_plane", obj.location.length < 1e-9, f"location {tuple(obj.location)}"),
        result("mirror_x", len(mirror) == 1 and tuple(mirror[0].use_axis) == (True, False, False) and mirror[0].use_clip == half, f"modifiers {[mod.type for mod in obj.modifiers]}"),
    ]
    if half:
        checks.append(seam_on_mirror_plane(bm))
        checks.append(result("sides_from_ten_cylinder", case["sides"] == 10, f"cylinder with {case['sides']} vertices, half kept"))
    bm.free()
    return checks


def check_rings(ctx, step):
    case = ctx["case"]
    obj = body_steps.part_object(case)
    bm = kit.open_bmesh(obj)
    labels = case["rings"][: step["rings"]]
    expected_ids = [body_steps.ring_id(case, label) for label in labels]
    ids = kit.ring_ids(bm)
    sizes = [len(kit.ring_verts(bm, ring)) for ring in ids]
    per_ring = 6
    checks = [
        result("ring_ids", ids == expected_ids, f"{ids}, expected {expected_ids}"),
        result("ring_sizes", all(size == per_ring for size in sizes), f"sizes {sizes}"),
        all_quads(bm),
        manifold(bm),
    ]
    if ids == expected_ids:
        for ring, label in zip(ids, labels):
            checks.append(positions_match(bm, kit.ring_verts(bm, ring), ctx["body"]["rings"][label], case["position_tolerance_m"], f"{label}_placed"))
    if is_half(case):
        checks.append(seam_on_mirror_plane(bm))
    bm.free()
    return checks


def nearest_distances(points, others):
    return [min((Vector(point) - Vector(other)).length for other in others) for point in points]


def leg_ring_from_mesh(path):
    data = json.loads(open(path).read())
    verts = data["verts"]
    count = {}
    for face in data["faces"]:
        for a, b in zip(face, face[1:] + face[:1]):
            key = (min(a, b), max(a, b))
            count[key] = count.get(key, 0) + 1
    top = max(vert[2] for vert in verts)
    return [verts[index] for index in {index for edge, used in count.items() if used == 1 for index in edge if verts[index][2] > top / 2}]


def check_leg_hole(ctx, step):
    case = ctx["case"]
    obj = body_steps.part_object(case)
    bm = kit.open_bmesh(obj)
    loop_id = body_steps.ring_id(case, "leg_loop")
    hole_id = loop_id + kit.RING_SPACING
    hole = kit.ring_verts(bm, hole_id)
    loop = kit.ring_verts(bm, loop_id)
    leg = leg_ring_from_mesh(body_steps.final_mesh_path(ctx["root"], "generic-leg"))
    distances = nearest_distances([vert.co for vert in hole], leg) if hole else [math.inf]
    reverse = nearest_distances(leg, [vert.co for vert in hole]) if hole else [math.inf]
    tolerance = case["leg_hole_tolerance_m"]
    rings = open_rings(bm, True)
    waist_id = body_steps.ring_id(case, "waist")
    checks = [
        result("leg_loop_has_eight", len(loop) == 8, f"{len(loop)} vertices"),
        result("hole_has_eight", len(hole) == 8, f"{len(hole)} vertices"),
        result("hole_matches_leg_top_ring", max(distances + reverse) <= tolerance, f"max gap to the leg's groin ring {max(distances + reverse) * 1000:.2f} mm, leg ring has {len(leg)} vertices"),
        result("open_only_at_waist_and_leg", rings == {waist_id: 5, hole_id: 8}, f"open edges by ring {rings}"),
        all_quads(bm),
        manifold(bm),
        seam_on_mirror_plane(bm),
    ]
    bm.free()
    return checks


def shoulder_loops(ctx, bm, last):
    case = ctx["case"]
    slot = kit.int_layer(bm, kit.SLOT)
    ring = kit.int_layer(bm, kit.RING)
    verts = {(vert[ring], vert[slot]): vert.co for vert in bm.verts}
    loops = [[verts[body_steps.ring_id(case, label), index] for label, index in ctx["body"]["arm_hole_slots"]]]
    labels = body_steps.SHOULDER_LOOPS[: body_steps.SHOULDER_LOOPS.index(last) + 1]
    return loops + [[verts[body_steps.shoulder_id(case, label), index] for index in range(6)] for label in labels]


def loops_fan_from_armpit(loops):
    outer = [(b[0] - a[0]).length for a, b in zip(loops, loops[1:])]
    inner = [(b[3] - a[3]).length for a, b in zip(loops, loops[1:])]
    text = ", ".join(f"{o * 1000:.0f}/{i * 1000:.0f}" for o, i in zip(outer, inner))
    return result("loops_fan_from_the_armpit", all(o > i for o, i in zip(outer, inner)), f"gap over the deltoid / at the armpit, mm: {text}")


def shoulder_silhouette(ctx, loops):
    path = [loop[0] for loop in loops] + [Vector(ctx["body"]["rings"]["biceps"][0])]
    slopes = [math.degrees(math.atan2(a.z - b.z, b.x - a.x)) for a, b in zip(path, path[1:])]
    turns = [b - a for a, b in zip(slopes, slopes[1:])]
    return result("no_shelf_on_the_shoulder", min(turns) > -15 and max(turns) < 45, f"slope below horizontal from acromion to biceps {[round(value) for value in slopes]}")


def check_shoulder_loop(ctx, step):
    case = ctx["case"]
    obj = body_steps.part_object(case)
    bm = kit.open_bmesh(obj)
    label = step["label"]
    verts = kit.ring_verts(bm, body_steps.shoulder_id(case, label))
    rings = open_rings(bm, True)
    expected = {body_steps.ring_id(case, "waist"): 5, body_steps.ring_id(case, "neck_top"): 5}
    checks = [
        result("loop_has_six", len(verts) == 6, f"{len(verts)} vertices"),
        positions_match(bm, verts, ctx["body"]["rings"][label], case["position_tolerance_m"], f"{label}_placed"),
        result("cap_closed", rings == expected, f"open edges by ring {rings}, expected {expected}"),
        loops_fan_from_armpit(shoulder_loops(ctx, bm, label)),
        all_quads(bm),
        manifold(bm),
        seam_on_mirror_plane(bm),
    ]
    bm.free()
    return checks


def check_arm_hole(ctx, step):
    case = ctx["case"]
    obj = body_steps.part_object(case)
    bm = kit.open_bmesh(obj)
    hole_id = body_steps.shoulder_id(case, "armpit")
    hole = kit.ring_verts(bm, hole_id)
    rings = open_rings(bm, True)
    expected = {body_steps.ring_id(case, "waist"): 5, body_steps.ring_id(case, "neck_top"): 5, hole_id: 6}
    loops = shoulder_loops(ctx, bm, "armpit")
    checks = [
        result("arm_hole_has_six", len(hole) == 6, f"{len(hole)} vertices"),
        positions_match(bm, hole, ctx["body"]["rings"]["armpit"], case["position_tolerance_m"], "arm_hole_on_armpit_ring"),
        result("open_at_waist_neck_and_arm", rings == expected, f"open edges by ring {rings}, expected {expected}"),
        dimension("bideltoid_breadth", 2 * max(vert.co.x for vert in bm.verts), ctx["body"]["targets"]["bideltoid_breadth"], case["dimension_tolerance"]),
        loops_fan_from_armpit(loops),
        shoulder_silhouette(ctx, loops),
        all_quads(bm),
        manifold(bm),
        unfolded(bm),
        seam_on_mirror_plane(bm),
    ]
    bm.free()
    return checks


def axis_position(ctx, point):
    arm = ctx["body"]["arm"]
    return (Vector(point) - Vector(arm["top"])).dot(Vector(arm["down"]))


def check_joint_loop_cuts(ctx, step):
    case = ctx["case"]
    obj = body_steps.part_object(case)
    bm = kit.open_bmesh(obj)
    labels = case["rings"]
    joint = body_steps.ring_id(case, case["joint"])
    half = kit.RING_SPACING // 2
    fraction = ctx["body_case"]["measured"]["joint_loop_fraction"]["value"]
    sizes = {ring: len(kit.ring_verts(bm, ring)) for ring in kit.ring_ids(bm)}
    s = {ring: axis_position(ctx, kit.centroid(kit.ring_verts(bm, ring))) for ring in sizes}
    above = body_steps.ring_id(case, labels[labels.index(case["joint"]) - 1])
    below = body_steps.ring_id(case, labels[labels.index(case["joint"]) + 1])
    expected_upper = s[joint] - (s[joint] - s[above]) * fraction
    expected_lower = s[joint] + (s[below] - s[joint]) * fraction
    tolerance = case["position_tolerance_m"]
    checks = [
        result("two_new_rings_of_six", sizes.get(joint - half) == 6 and sizes.get(joint + half) == 6, f"sizes {sizes}"),
        result("upper_loop_position", abs(s[joint - half] - expected_upper) <= tolerance, f"{s[joint - half]:.4f} vs {expected_upper:.4f} along the arm"),
        result("lower_loop_position", abs(s[joint + half] - expected_lower) <= tolerance, f"{s[joint + half]:.4f} vs {expected_lower:.4f} along the arm"),
        all_quads(bm),
    ]
    bm.free()
    return checks


def check_joint_side_merge(ctx, step):
    case = ctx["case"]
    obj = body_steps.part_object(case)
    bm = kit.open_bmesh(obj)
    joint = body_steps.ring_id(case, case["joint"])
    half = kit.RING_SPACING // 2
    sizes = {ring: len(kit.ring_verts(bm, ring)) for ring in kit.ring_ids(bm)}
    expected = {ring: 6 for ring in sizes}
    expected[joint - half] = 4
    expected[joint + half] = 4
    joint_verts = kit.ring_verts(bm, joint)
    valences = sorted(len(vert.link_edges) for vert in joint_verts)
    key = body_steps.lateral_key(ctx)
    poles = sorted((vert for vert in joint_verts if len(vert.link_edges) == 6), key=key)
    extremes = sorted(joint_verts, key=key)
    back = max(joint_verts, key=lambda vert: vert.co.y)
    back_loops = [max(kit.ring_verts(bm, ring), key=lambda vert: vert.co.y).co.y for ring in (joint - half, joint + half)]
    checks = [
        all_quads(bm),
        result("joint_loops_reduced_to_four", sizes == expected, f"ring sizes {sizes}"),
        result("elbow_valence_signature", valences == [3, 3, 3, 3, 6, 6], f"elbow valences {valences}, goblin [3, 3, 3, 3, 6, 6]"),
        result("poles_lateral_and_medial", len(poles) == 2 and poles[0] is extremes[0] and poles[1] is extremes[-1], "the two 6-poles are the most medial and most lateral elbow vertices"),
        result("olecranon_most_back", back.co.y >= max(back_loops), f"elbow back y {back.co.y:.4f}, loops {[round(y, 4) for y in back_loops]}"),
        result("open_only_at_armpit_and_wrist", open_rings(bm, False) == {body_steps.ring_id(case, case["rings"][0]): 6, body_steps.ring_id(case, case["rings"][-1]): 6}, f"open edges by ring {open_rings(bm, False)}"),
        manifold(bm),
    ]
    bm.free()
    return checks


def ring_perimeter_projected(verts, center, normal):
    normal = Vector(normal).normalized()
    points = [vert.co - normal * (vert.co - center).dot(normal) for vert in verts]
    u = (points[0] - center).normalized()
    w = normal.cross(u)
    ordered = sorted(points, key=lambda point: math.atan2((point - center).dot(w), (point - center).dot(u)))
    return sum((b - a).length for a, b in zip(ordered, ordered[1:] + ordered[:1]))


def dimension(name, measured, target, tolerance):
    gap = abs(measured - target) / target
    return result(name, gap <= tolerance, f"{measured * 1000:.1f} mm vs ANSUR {target * 1000:.1f} mm ({gap:.1%})")


def junction(name, points, others, tolerance):
    if not others:
        return result(name, False, "neighbour mesh not found")
    gap = max(nearest_distances(points, others))
    return result(name, gap <= tolerance, f"max gap {gap * 1000:.2f} mm")


def neighbour_verts(ctx, name):
    path = body_steps.final_mesh_path(ctx["root"], name)
    return json.loads(path.read_text())["verts"] if path.exists() else []


def half_ring_girth(verts, bm):
    path = kit.by_slot(verts, bm)
    return 2 * sum((b.co - a.co).length for a, b in zip(path, path[1:]))


def slice_extent(bm, z, axis):
    values = []
    for edge in bm.edges:
        a, b = edge.verts[0].co, edge.verts[1].co
        low, high = (a, b) if a.z <= b.z else (b, a)
        if low.z <= z <= high.z and high.z > low.z:
            t = (z - low.z) / (high.z - low.z)
            values.append(low[axis] + (high[axis] - low[axis]) * t)
    return min(values), max(values)


def final_pelvis(ctx, bm):
    case = ctx["case"]
    targets = ctx["body"]["targets"]
    tolerance = case["dimension_tolerance"]
    waist = kit.ring_verts(bm, body_steps.ring_id(case, "waist"))
    width = 2 * max(vert.co.x for vert in bm.verts)
    buttock = max(bm.verts, key=lambda vert: vert.co.y)
    front, back = slice_extent(bm, buttock.co.z, 1)
    depth = back - front
    return [
        dimension("waist_breadth", 2 * max(vert.co.x for vert in waist), targets["waist_breadth"], tolerance),
        dimension("waist_depth", max(vert.co.y for vert in waist) - min(vert.co.y for vert in waist), targets["waist_depth"], tolerance),
        dimension("waist_circumference", half_ring_girth(waist, bm), targets["waist_circumference"], tolerance),
        dimension("hip_breadth", width, targets["hip_breadth"], tolerance),
        dimension("buttock_depth", depth, targets["buttock_depth"], tolerance),
        junction("waist_ready_for_torso", [vert.co for vert in waist], ctx["body"]["rings"]["waist"], case["position_tolerance_m"]),
    ]


def final_torso(ctx, bm):
    case = ctx["case"]
    targets = ctx["body"]["targets"]
    tolerance = case["dimension_tolerance"]
    chest = kit.ring_verts(bm, body_steps.ring_id(case, "chest"))
    shoulder = kit.ring_verts(bm, body_steps.ring_id(case, "shoulder"))
    neck = kit.ring_verts(bm, body_steps.ring_id(case, "neck_base"))
    waist = kit.ring_verts(bm, body_steps.ring_id(case, "waist"))
    neck_path = kit.by_slot(neck, bm)

    def back(label):
        return max(vert.co.y for vert in kit.ring_verts(bm, body_steps.ring_id(case, label)))

    def center_y(label):
        return kit.centroid(kit.ring_verts(bm, body_steps.ring_id(case, label)))[1]

    lumbar, thoracic = back("rib"), max(back("chest"), back("axilla"))
    return [
        result("lumbar_back_in_front_of_thoracic_back", lumbar < thoracic, f"back y rib {lumbar:.4f}, chest/axilla {thoracic:.4f}"),
        result("neck_leans_forward", center_y("neck_top") < center_y("neck_base"), f"neck centre y base {center_y('neck_base'):.4f}, top {center_y('neck_top'):.4f}"),
        dimension("chest_breadth", 2 * max(vert.co.x for vert in chest), targets["chest_breadth"], tolerance),
        dimension("chest_depth", max(vert.co.y for vert in chest) - min(vert.co.y for vert in chest), targets["chest_depth"], tolerance),
        dimension("chest_circumference", half_ring_girth(chest, bm), targets["chest_circumference"], tolerance),
        dimension("biacromial_breadth", 2 * max(vert.co.x for vert in shoulder), targets["biacromial_breadth"], tolerance),
        dimension("neck_base_circumference", 2 * sum((b.co - a.co).length for a, b in zip(neck_path, neck_path[1:])), targets["neck_base_circumference"], tolerance),
        junction("waist_meets_pelvis", [vert.co for vert in waist], neighbour_verts(ctx, "generic-pelvis"), case["junction_tolerance_m"]),
    ]


def final_arm(ctx, bm):
    case = ctx["case"]
    body = ctx["body"]
    targets = body["targets"]
    tolerance = case["dimension_tolerance"]
    arm = body["arm"]
    down = Vector(arm["down"])

    def ring(label):
        return kit.ring_verts(bm, body_steps.ring_id(case, label))

    def center(label):
        return Vector(kit.centroid(ring(label)))

    def girth(label):
        return ring_perimeter_projected(ring(label), center(label), down)

    elbow_s = axis_position(ctx, center("elbow"))
    wrist_s = axis_position(ctx, center("wrist"))
    ratios = json.loads((ctx["root"] / ctx["body_case"]["ratios"]).read_text())["ratios"]
    mix = ctx["body_case"]["mix"]
    base = ratios["lateralmalleolusheight"][mix]
    wrist_height = (ratios["wristheight"][mix] - base) * body["stature_m"]
    return [
        dimension("upper_arm_length", elbow_s, targets["upper_arm_length"], tolerance),
        dimension("forearm_length", wrist_s - elbow_s, targets["forearm_length"], tolerance),
        dimension("biceps_circumference", girth("biceps"), targets["biceps_circumference"], tolerance),
        dimension("forearm_circumference", girth("forearm"), targets["forearm_circumference"], tolerance),
        dimension("wrist_circumference", girth("wrist"), targets["wrist_circumference"], tolerance),
        junction("armpit_meets_torso", [vert.co for vert in ring("armpit")], neighbour_verts(ctx, "generic-torso"), case["junction_tolerance_m"]),
        dimension("wrist_height_independent", center("wrist").z, wrist_height, tolerance),
    ]


def check_final(ctx, step):
    case = ctx["case"]
    obj = body_steps.part_object(case)
    bm = kit.open_bmesh(obj)
    triangles = sum(len(face.verts) - 2 for face in bm.faces)
    low, high = case["triangle_budget"]
    checks = [all_quads(bm), manifold(bm), result("triangle_budget", low <= triangles <= high, f"{triangles} triangles in the half, budget {low}-{high}")]
    checks.extend({"pelvis": final_pelvis, "torso": final_torso, "arm": final_arm}[case["part"]](ctx, bm))
    bm.free()
    return checks


CHECKS = {
    "scene": check_scene,
    "start_cylinder": check_start_cylinder,
    "rings": check_rings,
    "leg_hole": check_leg_hole,
    "shoulder_loop": check_shoulder_loop,
    "arm_hole": check_arm_hole,
    "joint_loop_cuts": check_joint_loop_cuts,
    "joint_side_merge": check_joint_side_merge,
    "final": check_final,
}
