import hashlib
import json

from mathutils import Vector

import kit
from body_checks import all_quads, boundary_edges, junction, manifold, neighbour_verts, positions_match, result, unfolded
from body_steps import part_object, ring_id


def dimension(name, measured, target, tolerance):
    gap = abs(measured - target) / target
    return result(name, gap <= tolerance, f"{measured * 1000:.1f} mm vs race target {target * 1000:.1f} mm ({gap:.1%})")


def opened(ctx):
    obj = part_object(ctx["case"])
    return kit.open_bmesh(obj)


def check_heel(ctx, step):
    case = ctx["case"]
    bm = opened(ctx)
    ankle = kit.ring_verts(bm, ring_id(case, "ankle"))
    heel = kit.ring_verts(bm, ring_id(case, "heel"))
    ground = ctx["body"]["ground_z"]
    checks = [
        result("ankle_port_has_eight", len(ankle) == 8, f"{len(ankle)} vertices"),
        junction("ankle_is_the_leg_ring", [vert.co for vert in ankle], neighbour_verts(ctx, "generic-leg"), case["junction_tolerance_m"]),
        result("back_half_only", len(heel) == 5 and len(bm.faces) == 4, f"{len(heel)} heel vertices, {len(bm.faces)} faces"),
        result("heel_on_the_ground", max(abs(vert.co.z - ground) for vert in heel) < 1e-6, f"ground z {ground:.4f}"),
        result("heel_is_behind_the_ankle", max(v.co.y for v in heel) > max(v.co.y for v in ankle), "the calcaneus sticks out behind"),
        all_quads(bm),
    ]
    bm.free()
    return checks


def check_ring(ctx, step):
    case = ctx["case"]
    bm = opened(ctx)
    verts = kit.ring_verts(bm, ring_id(case, step["label"]))
    checks = [
        result("ring_has_eight", len(verts) == 8, f"{len(verts)} vertices"),
        positions_match(bm, verts, ctx["body"]["rings"][step["label"]], case["position_tolerance_m"], f"{step['label']}_placed"),
        all_quads(bm),
        manifold(bm),
        unfolded(bm),
    ]
    bm.free()
    return checks


def closed(ctx, bm):
    ankle = set(kit.ring_verts(bm, ring_id(ctx["case"], "ankle")))
    edges = boundary_edges(bm)
    return result("open_only_at_the_ankle", len(edges) == 8 and all(vert in ankle for edge in edges for vert in edge.verts), f"{len(edges)} open edges")


def check_closed(ctx, step):
    bm = opened(ctx)
    checks = [closed(ctx, bm), all_quads(bm), manifold(bm), unfolded(bm)]
    bm.free()
    return checks


def topology_digest(bm):
    faces = sorted(sorted(vert.index for vert in face.verts) for face in bm.faces)
    return hashlib.sha256(json.dumps(faces).encode()).hexdigest()[:12]


def check_final(ctx, step):
    case = ctx["case"]
    body = ctx["body"]
    targets = body["targets"]
    tolerance = case["dimension_tolerance"]
    bm = opened(ctx)
    triangles = sum(len(face.verts) - 2 for face in bm.faces)
    low, high = case["triangle_budget"]
    ankle_id = ring_id(case, "ankle")
    ring = kit.int_layer(bm, kit.RING)
    slot = kit.int_layer(bm, kit.SLOT)
    merged = {vert: len(vert.link_edges) + (1 if vert[ring] == ankle_id else 0) for vert in bm.verts}
    poles = sorted((vert[ring], vert[slot]) for vert, valence in merged.items() if valence > 4)
    ys = [vert.co.y for vert in bm.verts]
    ball = kit.ring_verts(bm, ring_id(case, "ball"))
    heel = kit.ring_verts(bm, ring_id(case, "heel"))
    sole = [vert for vert in bm.verts if vert.co.z < body["ground_z"] + 1e-6]
    volume = sum(face.normal.dot(face.calc_center_median() - Vector((0.11, 0.0, body["ground_z"]))) * face.calc_area() for face in bm.faces)
    checks = [
        closed(ctx, bm),
        all_quads(bm),
        manifold(bm),
        unfolded(bm),
        result("normals_outwards", volume > 0, f"signed volume {volume:.6f}"),
        result("triangle_budget", low <= triangles <= high, f"{triangles} triangles, budget {low}-{high}"),
        result("only_two_poles_where_the_tube_turns", poles == [(ankle_id, 0), (ankle_id, 4)], f"vertices with more than 4 edges once joined to the leg (ring, slot): {poles}"),
        result("ball_hinge_has_three_loops", all(len(kit.ring_verts(bm, ring_id(case, label))) == 8 for label in ("midfoot", "ball", "toes")), "midfoot, ball and toes, 8 vertices each"),
        result("sole_is_flat", len(sole) == 18, f"{len(sole)} vertices on the ground"),
        result("stays_on_its_side", min(vert.co.x for vert in bm.verts) > 0.005, f"closest to the mirror plane {min(vert.co.x for vert in bm.verts) * 1000:.0f} mm"),
        dimension("foot_length", max(ys) - min(ys), targets["length"], tolerance),
        dimension("foot_breadth", max(v.co.x for v in ball) - min(v.co.x for v in ball), targets["breadth"], tolerance),
        dimension("heel_breadth", max(v.co.x for v in heel) - min(v.co.x for v in heel), targets["heel_breadth"], tolerance),
        result("topology", True, topology_digest(bm)),
    ]
    bm.free()
    return checks


CHECKS = {"foot_heel": check_heel, "foot_ring": check_ring, "foot_closed": check_closed, "foot_final": check_final}
