import json
import math
import sys
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from factory.body_spec import lerp, load, result

RING_ANGLES = [180, 225, 270, 315, 0, 45, 90, 135]


def leg_ankle(mesh):
    low = min(vert[2] for vert in mesh["verts"])
    ring = [vert for vert in mesh["verts"] if vert[2] - low < 1e-6]
    cx = sum(vert[0] for vert in ring) / len(ring)
    cy = sum(vert[1] for vert in ring) / len(ring)
    slots = [None] * 8
    for vert in ring:
        angle = round(math.degrees(math.atan2(vert[1] - cy, vert[0] - cx)) / 45) * 45 % 360
        slots[RING_ANGLES.index(angle)] = vert
    return slots, (cx, cy)


def section(breadth, peak, shape):
    top = [[across * breadth, height * peak] for across, height in zip(shape["across"], shape["height"])]
    inset = shape["sole_inset"]
    return top + [[(1 - inset) * breadth, 0.0], [shape["sole_mid"] * breadth, 0.0], [inset * breadth, 0.0]]


def perimeter(points):
    return sum(math.dist(a, b) for a, b in zip(points, points[1:] + points[:1]))


def peak_for_girth(breadth, girth, shape):
    low, high = 0.0, breadth * 2
    for _ in range(60):
        middle = (low + high) / 2
        if perimeter(section(breadth, middle, shape)) < girth:
            low = middle
        else:
            high = middle
    return (low + high) / 2


def build(case, body_case):
    ratios = {name: entry[body_case["mix"]] for name, entry in load(ROOT / body_case["ratios"])["ratios"].items()}
    shape = load(ROOT / "cases" / "foot-shape.json")["proposals"]
    race = tomllib.loads((ROOT / "races.toml").read_text())[case["race"]]["foot"]
    leg_work = ROOT / "work" / body_case["leg_case"]
    crotch = load(leg_work / "reference.json")["landmarks_m"]["crotch"]
    stature = crotch / (ratios["crotchheight"] - ratios["lateralmalleolusheight"])
    ankle, (cx, cy) = leg_ankle(load(leg_work / "results" / "S12.mesh.json"))
    ankle_breadth = ankle[4][0] - ankle[0][0]
    port = ankle_breadth / (ratios["bimalleolarbreadth"] * stature)
    size_scale = lerp(1.0, port, shape["length_port_share"])

    length = ratios["footlength"] * stature * size_scale * race["length"]
    breadth = ratios["footbreadthhorizontal"] * stature * port * race["breadth"]
    heel_breadth = ratios["heelbreadth"] * stature * port * lerp(1.0, race["breadth"], 0.5)
    ball_at = ratios["balloffootlength"] / ratios["footlength"] * length
    human_peak = peak_for_girth(ratios["footbreadthhorizontal"] * stature, ratios["balloffootcircumference"] * stature, shape)
    ball_peak = human_peak * size_scale * race["height"]
    ground = ankle[2][2] - ratios["lateralmalleolusheight"] * stature
    ankle_height = ankle[2][2] - ground

    heel_back = max(vert[1] for vert in ankle) + shape["heel_overhang"] * length
    front_at = heel_back - min(vert[1] for vert in ankle)
    center_at = heel_back - cy
    turn = math.tan(math.radians(race["toe_out_deg"]))
    tilt = math.tan(math.radians(shape["ball_tilt_deg"]))

    def place(at, across, up):
        return [cx + turn * (at - center_at) + across, heel_back - at, ground + up]

    def ring(at, wide, peak):
        points = section(wide, peak, shape)
        return [place(at - tilt * max(0.0, across), across - wide * shape["medial_share"], up) for across, up in points]

    midfoot_at = lerp(front_at, ball_at, shape["midfoot_fraction"])
    midfoot_peak = lerp(ankle_height, ball_peak, shape["midfoot_fraction"])
    rings = {
        "ankle": ankle,
        "midfoot": ring(midfoot_at, breadth * shape["midfoot_breadth"], midfoot_peak),
        "ball": ring(ball_at, breadth, ball_peak),
    }
    half = heel_breadth / 2
    heel = {4: (half, center_at), 5: (half * 0.75, center_at * 0.3), 6: (0.0, 0.0), 7: (-half * 0.75, center_at * 0.3), 0: (-half, center_at)}
    rings["heel"] = [None if slot not in heel else [cx + heel[slot][0], heel_back - heel[slot][1], ground] for slot in range(8)]
    rings["heel_mid"] = [cx, heel_back - center_at, ground]

    toe_wide = breadth * shape["toe_breadth"] * race["toe_breadth"]
    toe_peak = ball_peak * shape["toe_peak"]
    toe_section = section(toe_wide, toe_peak, shape)
    arc = [ball_at + (length - ball_at) * value for value in shape["toe_arc"]]
    offset = toe_wide * shape["medial_share"]
    rings["toes"] = [place(at, across - offset, up) for at, (across, up) in zip(arc, toe_section)]
    rings["toe_tip"] = [rings["toes"][slot][:2] + [ground] if slot in (1, 2, 3) else None for slot in range(8)]
    direction = [math.sin(math.radians(race["toe_out_deg"])), -math.cos(math.radians(race["toe_out_deg"]))]
    return {
        "race": case["race"],
        "stature_m": stature,
        "port_scale": port,
        "ground_z": ground,
        "direction": direction,
        "targets": {"length": length, "breadth": breadth, "heel_breadth": heel_breadth, "ball_at": ball_at, "ball_peak": ball_peak, "ankle_height": ankle_height},
        "rings": rings,
    }


def main():
    case = load(sys.argv[1])
    work = Path(sys.argv[2])
    body = build(case, load(ROOT / "cases" / f"{case['body']}.json"))
    (work / "body.json").write_text(json.dumps(body, indent=1))
    rings, targets = body["rings"], body["targets"]
    ontology = tomllib.loads((ROOT / "ontology.toml").read_text())["foot"]
    ys = [min(vert[1] for vert in rings[label] if vert) for label in ("ankle", "midfoot", "ball", "toes")]
    checks = [
        result("rings_are_the_ontology_landmarks", case["rings"] == ontology["landmarks"], f"{case['rings']}"),
        result("ankle_port_complete", all(rings["ankle"]), "8 slots from the leg's final ring"),
        result("rings_advance_forward", ys == sorted(ys, reverse=True) and len(set(ys)) == 4, f"front y {[round(y, 3) for y in ys]}"),
        result("instep_descends", targets["ankle_height"] > targets["ball_peak"], f"ankle {targets['ankle_height'] * 1000:.0f} mm, ball {targets['ball_peak'] * 1000:.0f} mm"),
        result("port_scale_reported", body["port_scale"] < 1.6, f"the leg's ankle is {body['port_scale']:.2f} x ANSUR; breadths follow it"),
    ]
    results = work / "results"
    results.mkdir(exist_ok=True)
    (results / "R00.json").write_text(json.dumps({"id": "R00", "passed": all(check["passed"] for check in checks), "checks": checks}, indent=1))


if __name__ == "__main__":
    main()
