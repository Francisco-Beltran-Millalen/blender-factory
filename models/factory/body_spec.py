import json
import math
import sys
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HALF_ANGLES = [-90, -54, -18, 18, 54, 90]
ARM_ANGLES = [0, 60, 120, 180, 240, 300]
LEG_HOLE_ANGLES = [-135, -90, -45, 0, 45, 90, 135, 180]


def load(path):
    return json.loads(Path(path).read_text())


def leg_hole(mesh):
    verts = mesh["verts"]
    count = {}
    for face in mesh["faces"]:
        for a, b in zip(face, face[1:] + face[:1]):
            key = (min(a, b), max(a, b))
            count[key] = count.get(key, 0) + 1
    top = max(vert[2] for vert in verts)
    boundary = {index for edge, used in count.items() if used == 1 for index in edge if verts[index][2] > top / 2}
    ring = [verts[index] for index in boundary]
    cx = sum(vert[0] for vert in ring) / len(ring)
    cy = sum(vert[1] for vert in ring) / len(ring)
    slots = [None] * 8
    for vert in ring:
        angle = round(math.degrees(math.atan2(vert[1] - cy, vert[0] - cx)) / 45) * 45
        angle = 180 if angle == -180 else angle
        slots[LEG_HOLE_ANGLES.index(angle)] = [round(value, 6) for value in vert]
    return slots


def superellipse_half(z, breadth, depth, cy, exponent):
    power = 2 / exponent
    a = breadth / 2 / math.cos(math.radians(18)) ** power
    slots = []
    for angle in HALF_ANGLES:
        phi = math.radians(angle)
        x = 0.0 if abs(angle) == 90 else a * abs(math.cos(phi)) ** power
        y = math.copysign(abs(math.sin(phi)) ** power, phi) * depth / 2
        slots.append([x, cy + y, z])
    return slots


def full_perimeter(slots):
    return 2 * sum(math.dist(a, b) for a, b in zip(slots, slots[1:]))


def half_ring(z, breadth, depth, cy, circumference=None):
    if circumference is None or full_perimeter(superellipse_half(z, breadth, depth, cy, 2.0)) >= circumference:
        return superellipse_half(z, breadth, depth, cy, 2.0)
    low, high = 2.0, 12.0
    for _ in range(60):
        middle = (low + high) / 2
        if full_perimeter(superellipse_half(z, breadth, depth, cy, middle)) < circumference:
            low = middle
        else:
            high = middle
    return superellipse_half(z, breadth, depth, cy, (low + high) / 2)


def ellipse_perimeter_factor(flatness):
    return math.pi * (3 * (flatness + 1) - math.sqrt((3 * flatness + 1) * (flatness + 3)))


def polygon_girth_factor(sides):
    return math.pi / (sides * math.sin(math.pi / sides))


def lerp(a, b, t):
    return a + (b - a) * t


def spine_curve(knots, sva, anchor_z):
    heights = [height for height, _ in knots]
    angles = [angle for _, angle in knots]

    def theta(height):
        if height <= heights[0]:
            return angles[0]
        for index in range(len(heights) - 1):
            if height <= heights[index + 1]:
                t = (height - heights[index]) / (heights[index + 1] - heights[index])
                return lerp(angles[index], angles[index + 1], t)
        return angles[-1]

    steps = 400
    grid = [lerp(heights[0], heights[-1], index / steps) for index in range(steps + 1)]
    offsets = [0.0]
    for low, high in zip(grid, grid[1:]):
        offsets.append(offsets[-1] - math.tan(math.radians(theta((low + high) / 2))) * (high - low))

    def raw(height):
        height = min(max(height, grid[0]), grid[-1])
        index = min(int((height - grid[0]) / (grid[-1] - grid[0]) * steps), steps - 1)
        t = (height - grid[index]) / (grid[index + 1] - grid[index])
        return lerp(offsets[index], offsets[index + 1], t)

    s1, c7 = heights[0], heights[-2]
    lean = (-sva - (raw(c7) - raw(s1))) / (c7 - s1)
    anchor = raw(anchor_z) + lean * (anchor_z - s1)

    def offset(height):
        return raw(height) + lean * (height - s1) - anchor

    def tilt(height):
        return math.degrees(math.atan(math.tan(math.radians(theta(height))) - lean))

    return offset, tilt


def bend(ring, offset, tilt, factor, amplitude, anchor_depth):
    center_y = sum(vert[1] for vert in ring) / len(ring)
    center_z = sum(vert[2] for vert in ring) / len(ring)
    depth = max(vert[1] for vert in ring) - min(vert[1] for vert in ring)
    alpha = math.radians(tilt(center_z) * factor)
    shift = amplitude * offset(center_z) + (anchor_depth - depth) / 2
    out = []
    for x, y, height in ring:
        dy, dz = y - center_y, height - center_z
        out.append([x, center_y + dy * math.cos(alpha) - dz * math.sin(alpha) + shift, center_z + dz * math.cos(alpha) + dy * math.sin(alpha)])
    return out


def hermite(start, end, leave, arrive, t):
    a, b, c, d = 2 * t**3 - 3 * t**2 + 1, t**3 - 2 * t**2 + t, 3 * t**2 - 2 * t**3, t**3 - t**2
    return [a * start[k] + b * leave[k] + c * end[k] + d * arrive[k] for k in range(3)]


def shoulder_fan(opening, armpit, down, roundness, stops):
    rings = [[] for _ in stops]
    for start, end in zip(opening, armpit):
        reach = math.dist(start, end) * roundness
        weight = max(0.0, min(1.0, (start[2] - end[2]) / reach)) if reach else 0.0
        chord = [end[k] - start[k] for k in range(3)]
        flat = math.hypot(chord[0], chord[1]) or 1.0
        out = [chord[0] / flat, chord[1] / flat, 0.0]
        leave = [lerp(chord[k], out[k] * reach, weight) for k in range(3)]
        arrive = [lerp(chord[k], down[k] * reach, weight) for k in range(3)]
        for ring, stop in zip(rings, stops):
            ring.append(hermite(start, end, leave, arrive, stop))
    return rings


RACE_SCALES = {
    "breadth": ["biacromialbreadth", "bideltoidbreadth"],
    "chest": ["chestbreadth", "chestdepth", "chestcircumference"],
    "arm_thickness": ["bicepscircumferenceflexed", "forearmcircumferenceflexed", "wristcircumference"],
}


def race_scales(race):
    if race is None:
        return {}
    values = tomllib.loads((ROOT / "races.toml").read_text())[race]["shoulder"]
    return {measure: values[name] for name, measures in RACE_SCALES.items() for measure in measures}


def build(body_case, race=None):
    scales = race_scales(race)
    ratios = {name: entry[body_case["mix"]] for name, entry in load(ROOT / body_case["ratios"])["ratios"].items()}
    leg_work = ROOT / "work" / body_case["leg_case"]
    leg_ref = load(leg_work / "reference.json")
    hole = leg_hole(load(leg_work / "results" / "S12.mesh.json"))
    proposals = body_case["proposals"]
    measured = {name: entry["value"] for name, entry in body_case["measured"].items()}
    base = ratios["lateralmalleolusheight"]
    stature = leg_ref["landmarks_m"]["crotch"] / (ratios["crotchheight"] - base)
    stature_from_knee = leg_ref["landmarks_m"]["knee"] / (ratios["kneeheightmidpatella"] - base)

    def z(name):
        return (ratios[name] - base) * stature

    def size(name):
        return ratios[name] * stature * scales.get(name, 1.0)

    yc = sum(vert[1] for vert in hole) / 8
    rings = {}
    waist = half_ring(z("waistheightomphalion"), size("waistbreadth"), size("waistdepth"), yc, size("waistcircumference"))
    rings["waist"] = waist

    min_band = proposals["min_band_ratio"] * stature
    hip_half = size("hipbreadth") / 2
    scale_x = hip_half / hole[3][0]
    crotch = hole[7]
    slope = math.tan(math.radians(measured["leg_loop_front_angle_deg"]))
    fold_z = z("buttockheight")

    def above(index, height):
        return max(height, hole[index][2] + min_band)

    front_seam = [0.0, hole[0][1], above(0, crotch[2])]
    front = [hole[1][0] * scale_x, hole[1][1], above(1, crotch[2] + hole[1][0] * scale_x * slope)]
    front_outer = [hole[2][0] * scale_x, hole[2][1], above(2, crotch[2] + hole[2][0] * scale_x * slope)]
    outer = [hip_half, hole[3][1], above(3, z("trochanterionheight"))]
    back_outer = [hole[4][0] * scale_x, hole[4][1], above(4, fold_z)]
    back_seam = [0.0, hole[5][1], above(5, fold_z)]
    cleft = [0.0, hole[6][1], max(lerp(crotch[2], back_seam[2], 0.5), hole[6][2] + min_band / 2)]
    loop = [front_seam, front, front_outer, outer, back_outer, back_seam, cleft, [0.0, crotch[1], crotch[2]]]
    rings["leg_loop"] = loop
    rings["leg_hole"] = hole

    mix = proposals["hip_ring_mix"]
    hip = [[lerp(loop[index][k], waist[index][k], mix) for k in range(3)] for index in range(6)]
    front_most = min(vert[1] for vert in loop + hip)
    buttock_y = front_most + size("buttockdepth")
    hip[5][1] = buttock_y
    hip[4][1] = lerp(hip[4][1], buttock_y, proposals["buttock_spread"])
    loop[5][1] = lerp(loop[5][1], buttock_y, proposals["gluteal_fold_back"])
    loop[4][1] = lerp(loop[4][1], buttock_y, proposals["gluteal_fold_back"] * proposals["buttock_spread"])
    rings["hip"] = hip

    chest_z = z("chestheight")
    rib_z = z("tenthribheight")
    rib_t = (rib_z - waist[0][2]) / (chest_z - waist[0][2])
    rings["rib"] = half_ring(rib_z, lerp(size("waistbreadth"), size("chestbreadth"), rib_t), lerp(size("waistdepth"), size("chestdepth"), rib_t), yc, lerp(size("waistcircumference"), size("chestcircumference"), rib_t))
    rings["chest"] = half_ring(chest_z, size("chestbreadth"), size("chestdepth"), yc, size("chestcircumference"))
    axilla_z = z("axillaheight")
    rings["axilla"] = half_ring(axilla_z, size("chestbreadth"), size("chestdepth"), yc, size("chestcircumference"))
    acromion_z = z("acromialheight")
    supra_z = z("suprasternaleheight")
    center_z = lerp(axilla_z, supra_z, proposals["shoulder_center_mix"])
    shoulder = half_ring(center_z, size("biacromialbreadth"), size("chestdepth") * proposals["shoulder_depth_factor"], yc)
    for index, angle in enumerate(HALF_ANGLES):
        weight = {90: 0.0, 54: 0.5, 18: 1.0}[abs(angle)]
        shoulder[index][2] = lerp(center_z, acromion_z, weight)
    corner = proposals["scapula_corner"]
    shoulder[4][0] = lerp(shoulder[4][0], shoulder[3][0], corner)
    shoulder[4][2] = lerp(shoulder[4][2], shoulder[3][2], corner)
    shoulder[2][1] = lerp(shoulder[2][1], shoulder[1][1], proposals["pectoral_corner"])
    rings["shoulder"] = shoulder
    neck_r = size("neckcircumferencebase") / (2 * math.pi) * polygon_girth_factor(10)
    neck_cy = yc + proposals["neck_back_factor"] * size("chestdepth") / 2
    cervicale_z = z("cervicaleheight")
    neck_depth = math.sqrt((2 * neck_r) ** 2 - (cervicale_z - supra_z) ** 2)
    neck_base = half_ring(0.0, 2 * neck_r * math.cos(math.radians(18)), neck_depth, neck_cy)
    for vert in neck_base:
        vert[2] = lerp(supra_z, cervicale_z, (vert[1] - (neck_cy - neck_depth / 2)) / neck_depth)
    rings["neck_base"] = neck_base
    top_r = size("neckcircumference") / (2 * math.pi) * polygon_girth_factor(10)
    neck_top_z = cervicale_z + proposals["neck_length_ratio"] * stature
    rings["neck_top"] = half_ring(neck_top_z, 2 * top_r * math.cos(math.radians(18)), 2 * top_r, neck_cy)
    lift = proposals["rib_sternum_lift"] * (chest_z - rib_z)
    rings["rib"][0][2] += lift
    rings["rib"][1][2] += lift / 2

    sacral = measured["sacral_slope_deg"]
    lumbar = sacral - measured["lumbar_lordosis_deg"]
    thoracic = lumbar + measured["thoracic_kyphosis_deg"]
    cervical = thoracic - measured["cervical_lordosis_deg"]
    knots = [(z("iliocristaleheight") - proposals["s1_below_iliac_crest_ratio"] * stature, sacral), (rib_z, lumbar), (cervicale_z, thoracic), (neck_top_z, cervical)]
    offset, tilt = spine_curve(knots, measured["sva_m"], waist[0][2])
    for label in ("rib", "chest", "axilla", "shoulder", "neck_base", "neck_top"):
        rings[label] = bend(rings[label], offset, tilt, proposals["ring_tilt_factor"], proposals["curve_amplitude"], size("waistdepth"))
    spine = {"knots": knots, "profile": [[round(lerp(waist[0][2], neck_top_z, t / 20), 4), round(offset(lerp(waist[0][2], neck_top_z, t / 20)), 4)] for t in range(21)]}

    theta = math.radians(measured["upper_arm_angle_deg"])
    down = [math.sin(theta), 0.0, -math.cos(theta)]
    lateral = [math.cos(theta), 0.0, math.sin(theta)]
    elbow_s = size("acromionradialelength")
    wrist_s = elbow_s + size("radialestylionlength")
    armpit_s = (acromion_z - axilla_z) / math.cos(theta)
    girth = polygon_girth_factor(len(ARM_ANGLES))
    biceps_r = size("bicepscircumferenceflexed") / (2 * math.pi) * girth
    forearm_r = size("forearmcircumferenceflexed") / (2 * math.pi) * girth
    elbow_r = proposals["elbow_radius_factor"] * (biceps_r + forearm_r) / 2
    flat = proposals["wrist_flatness"]
    wrist_b = size("wristcircumference") / ellipse_perimeter_factor(flat) * girth
    outer_x = size("bideltoidbreadth") / 2
    inner_x = rings["axilla"][3][0] + proposals["armpit_gap_ratio"] * stature
    armpit_r = min(biceps_r, (outer_x - inner_x) / 2 / math.cos(theta))
    top_x = outer_x - armpit_r * math.cos(theta) - armpit_s * math.sin(theta)
    top = [top_x, yc + proposals["arm_back_ratio"] * stature + proposals["curve_amplitude"] * offset(acromion_z), acromion_z]
    biceps_s = lerp(armpit_s, elbow_s, proposals["biceps_fraction"])
    above_s = elbow_s - proposals["above_elbow_fraction"] * (elbow_s - armpit_s)
    below_s = lerp(elbow_s, wrist_s, proposals["below_elbow_fraction"])
    forearm_s = lerp(elbow_s, wrist_s, proposals["forearm_fraction"])
    sections = {
        "armpit": (armpit_s, armpit_r, biceps_r),
        "biceps": (biceps_s, biceps_r, biceps_r),
        "above_elbow": (above_s, lerp(biceps_r, elbow_r, 0.5), lerp(biceps_r, elbow_r, 0.5)),
        "elbow": (elbow_s, elbow_r, elbow_r),
        "below_elbow": (below_s, lerp(elbow_r, forearm_r, 0.5), lerp(elbow_r, forearm_r, 0.5)),
        "forearm": (forearm_s, forearm_r, forearm_r),
        "wrist": (wrist_s, wrist_b * flat, wrist_b),
    }
    olecranon = proposals["olecranon_ratio"] * stature
    for label, (s, radius_lateral, radius_depth) in sections.items():
        center = [top[k] + s * down[k] for k in range(3)]
        ring = []
        for angle in ARM_ANGLES:
            phi = math.radians(angle)
            point = [center[k] + radius_lateral * math.cos(phi) * lateral[k] for k in range(3)]
            point[1] += radius_depth * math.sin(phi)
            if label == "elbow" and angle in (60, 120):
                point[1] += olecranon
            ring.append(point)
        rings[label] = ring
    rings["axilla"][3][1] = lerp(rings["axilla"][3][1], rings["armpit"][3][1], proposals["armpit_centering"])
    hole_rows = [("shoulder", 3), ("shoulder", 4), ("axilla", 4), ("axilla", 3), ("axilla", 2), ("shoulder", 2)]
    opening = [rings[label][index] for label, index in hole_rows]
    rings["deltoid_cap"], rings["deltoid"] = shoulder_fan(opening, rings["armpit"], down, proposals["deltoid_roundness"], proposals["deltoid_stops"])
    for label in ("deltoid_cap", "deltoid"):
        for slot in (0, 1, 5):
            rings[label][slot][1] = lerp(top[1], rings[label][slot][1], proposals["deltoid_depth"])
    return {
        "spine": spine,
        "stature_m": stature,
        "stature_from_knee_m": stature_from_knee,
        "y_center": yc,
        "arm": {"top": top, "down": down, "lateral": lateral, "angle_deg": measured["upper_arm_angle_deg"], "armpit_s": armpit_s, "elbow_s": elbow_s, "wrist_s": wrist_s},
        "arm_hole_slots": hole_rows,
        "targets": {
            "waist_breadth": size("waistbreadth"),
            "waist_depth": size("waistdepth"),
            "waist_circumference": size("waistcircumference"),
            "chest_circumference": size("chestcircumference"),
            "hip_breadth": size("hipbreadth"),
            "buttock_depth": size("buttockdepth"),
            "chest_breadth": size("chestbreadth"),
            "chest_depth": size("chestdepth"),
            "biacromial_breadth": size("biacromialbreadth"),
            "bideltoid_breadth": size("bideltoidbreadth"),
            "neck_base_circumference": size("neckcircumferencebase"),
            "upper_arm_length": elbow_s,
            "forearm_length": wrist_s - elbow_s,
            "biceps_circumference": size("bicepscircumferenceflexed"),
            "forearm_circumference": size("forearmcircumferenceflexed"),
            "wrist_circumference": size("wristcircumference"),
        },
        "rings": {label: [[round(value, 6) for value in vert] for vert in ring] for label, ring in rings.items()},
    }


def result(name, passed, detail):
    return {"name": name, "passed": bool(passed), "detail": detail}


def main():
    case = load(sys.argv[1])
    work = Path(sys.argv[2])
    body_case = load(ROOT / "cases" / f"{case['body']}.json")
    body = build(body_case, case.get("race"))
    (work / "body.json").write_text(json.dumps(body, indent=1))
    rings = body["rings"]
    gap = abs(body["stature_m"] - body["stature_from_knee_m"]) / body["stature_m"]
    labels = case["rings"]
    expected = {"pelvis": 6, "torso": 6, "arm": 6}[case["part"]]
    sizes = {label: len(rings[label]) for label in labels}
    loop_ok = case["part"] != "pelvis" or (len(rings["leg_loop"]) == 8 and all(abs(rings["leg_loop"][index][0]) < 1e-9 for index in (0, 5, 6, 7)))
    hole = rings["leg_hole"]
    checks = [
        result("leg_hole_found", all(slot is not None for slot in hole), "8 slots from the leg's final ring"),
        result("stature_plausible", 1.4 <= body["stature_m"] <= 2.0, f"{body['stature_m']:.3f} m from the leg crotch height"),
        result("leg_matches_ansur_within_10_percent", gap <= 0.10, f"stature from knee {body['stature_from_knee_m']:.3f} m, gap {gap:.1%}"),
        result("rings_for_every_label", all(sizes[label] == (8 if label == "leg_loop" else expected) for label in labels), f"sizes {sizes}"),
        result("leg_loop_seam_on_mirror_plane", loop_ok, "front, back, cleft and crotch slots on x = 0"),
    ]
    payload = {"id": "R00", "passed": all(check["passed"] for check in checks), "checks": checks}
    results = work / "results"
    results.mkdir(exist_ok=True)
    (results / "R00.json").write_text(json.dumps(payload, indent=1))


if __name__ == "__main__":
    main()
