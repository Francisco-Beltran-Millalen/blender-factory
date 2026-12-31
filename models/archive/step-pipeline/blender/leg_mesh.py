import bisect
import json
import math

import bmesh
import bpy

LEG = "Leg.L"
RING = "ring"
RING_SPACING = 10
STEP_ANGLE = math.pi / 4


def ring_id_of(case, label):
    return (case["rings_bottom_to_top"].index(label) + 1) * RING_SPACING


def leg_object():
    return bpy.data.objects.get(LEG)


def open_bmesh(obj):
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.verts.ensure_lookup_table()
    return bm


def close_bmesh(bm, obj):
    bm.to_mesh(obj.data)
    obj.data.update()
    bm.free()


def ring_layer(bm):
    layer = bm.verts.layers.int.get(RING)
    return layer if layer is not None else bm.verts.layers.int.new(RING)


def ring_verts(bm, ring_id):
    layer = ring_layer(bm)
    return [vert for vert in bm.verts if vert[layer] == ring_id]


def ring_ids(bm):
    layer = ring_layer(bm)
    return sorted({vert[layer] for vert in bm.verts})


def profile_at(profile, z):
    heights = [row[0] for row in profile]
    index = bisect.bisect_left(heights, z)
    candidates = [i for i in (index - 1, index) if 0 <= i < len(profile)]
    best = min(candidates, key=lambda i: abs(heights[i] - z))
    return profile[best][1], profile[best][2]


def target_at(ref, z):
    x0, x1 = profile_at(ref["front_profile"], z)
    y0, y1 = profile_at(ref["side_profile"], z)
    return {"z": z, "cx": (x0 + x1) / 2, "rx": (x1 - x0) / 2, "cy": (y0 + y1) / 2, "ry": (y1 - y0) / 2}


def ring_target(ref, label):
    return target_at(ref, ref["landmarks_m"][label])


def groin_target(ref, case):
    spec = case["groin_crease"]
    z_inner = ref["landmarks_m"][spec["inner"]]
    z_outer = ref["landmarks_m"][spec["outer"]]
    x_inner = profile_at(ref["front_profile"], z_inner)[0]
    x_outer = profile_at(ref["front_profile"], z_outer)[1]
    return {"x_inner": x_inner, "x_outer": x_outer, "z_inner": z_inner, "z_outer": z_outer}


def centroid(verts):
    count = len(verts)
    return (
        sum(vert.co.x for vert in verts) / count,
        sum(vert.co.y for vert in verts) / count,
        sum(vert.co.z for vert in verts) / count,
    )


def snapped_angles(verts):
    ox, oy, _ = centroid(verts)
    return [round(math.atan2(vert.co.y - oy, vert.co.x - ox) / STEP_ANGLE) * STEP_ANGLE for vert in verts]


def tilt(verts, center, spec):
    cx, cy, cz = center
    back_up = math.radians(spec.get("back_up_deg", 0.0))
    inner_down = math.radians(spec.get("inner_down_deg", 0.0))
    for vert in verts:
        dy = vert.co.y - cy
        dz = vert.co.z - cz
        vert.co.y = cy + dy * math.cos(back_up) - dz * math.sin(back_up)
        vert.co.z = cz + dy * math.sin(back_up) + dz * math.cos(back_up)
    for vert in verts:
        dx = vert.co.x - cx
        dz = vert.co.z - cz
        vert.co.x = cx + dx * math.cos(inner_down) - dz * math.sin(inner_down)
        vert.co.z = cz + dx * math.sin(inner_down) + dz * math.cos(inner_down)


def place_ring(verts, target):
    for vert, angle in zip(verts, snapped_angles(verts)):
        vert.co.x = target["cx"] + target["rx"] * math.cos(angle)
        vert.co.y = target["cy"] + target["ry"] * math.sin(angle)
        vert.co.z = target["z"]


def fit_ring(bm, ring_id, label, ref, case):
    verts = ring_verts(bm, ring_id)
    target = ring_target(ref, label)
    place_ring(verts, target)
    spec = case.get("tilts", {}).get(label)
    if spec:
        tilt(verts, (target["cx"], target["cy"], target["z"]), spec)
    return target


def fit_groin_ring(bm, ring_id, ref, case):
    verts = ring_verts(bm, ring_id)
    target = groin_target(ref, case)
    cx = (target["x_inner"] + target["x_outer"]) / 2
    rx = (target["x_outer"] - target["x_inner"]) / 2
    slope = (target["z_outer"] - target["z_inner"]) / (target["x_outer"] - target["x_inner"])
    for vert, angle in zip(verts, snapped_angles(verts)):
        x = cx + rx * math.cos(angle)
        z = target["z_inner"] + (x - target["x_inner"]) * slope
        y0, y1 = profile_at(ref["side_profile"], z)
        vert.co.x = x
        vert.co.y = (y0 + y1) / 2 + (y1 - y0) / 2 * math.sin(angle)
        vert.co.z = z
    return target


def slice_extent(bm, z, axis):
    values = []
    for edge in bm.edges:
        a, b = edge.verts[0].co, edge.verts[1].co
        low, high = (a, b) if a.z <= b.z else (b, a)
        if low.z <= z <= high.z and high.z > low.z:
            t = (z - low.z) / (high.z - low.z)
            values.append(low[axis] + (high[axis] - low[axis]) * t)
    if not values:
        return None
    return min(values), max(values)


def export_mesh(obj, path):
    data = {
        "verts": [list(vert.co) for vert in obj.data.vertices],
        "edges": [list(edge.vertices) for edge in obj.data.edges],
        "faces": [list(poly.vertices) for poly in obj.data.polygons],
    }
    with open(path, "w") as handle:
        json.dump(data, handle)
