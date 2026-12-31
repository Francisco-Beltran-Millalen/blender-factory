"""A foot with its own loops, fitted to a real one at several polygon counts. Rules P12 to P14 of docs/methods/pieces.md.

    python3 pieces/pieces.py job foot fit <out.json> [male|female] [level ...]   # fits the plan again; foot.json: to 5 decimals

One piece for both sexes (rule P22): male, the default, is the fit; female is the same points and faces, reshaped a little.
Units: the length of the foot is 1. x to the outside, y from heel to toes, z up; left foot.
Plan: the leg arrives as a ring of 12. At the instep it splits: 3 front edges start the forefoot, 9 go down as the heel.
The forefoot is a ring of 12 too: its 5 top edges and the 5 below them are the five toes. One 5-edge pole on each side, none elsewhere.
The real foot is "Foot - Realistic" of Blender Studio's Human Base Meshes (CC0).
"""
import json
import os
import sys

import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from body import faces_of, objects, points_of
from fit import fit, nearest, outwards, spread, triangles

PORT = .49                      # height where the leg takes over
# stations: extra rings of the forefoot (y); toe: segments per toe; ankle: ring at the bones; shin: ring above them
LEVELS = {
    "A": dict(stations=(.62,), toe=1, ankle=False),
    "B": dict(stations=(.62,), toe=1, ankle=True),
    "C": dict(stations=(.54, .67), toe=2, ankle=True),
    "D": dict(stations=(.50, .60, .70), toe=3, ankle=True, shin=True),
}
# ring of the leg, from the inner front corner round by the outside: x from -1 inside to 1 outside, y from 0 at the back to 1 at the front
RING = [(-.8, .82), (-.35, 1), (.35, 1), (.8, .82), (1, .55), (.95, .3), (.65, .08), (.22, 0), (-.22, 0), (-.65, .08), (-.95, .3), (-1, .55)]
CROTCH = dict(x=(-.183, -.061, .017, .076, .131, .178), y=(.77, .83, .835, .82, .80, .75), top=(.09, .12, .12, .11, .09, .07), low=(.03, .04, .05, .05, .045, .035))
# y, x from, x to, z from, z to: at the middle joint and at the tip
TOES = [((.90, -.170, -.058, .016, .109), (.985, -.148, -.068, .035, .095)), ((.89, -.045, .012, .045, .117), (.97, -.034, .012, .035, .075)),
        ((.875, .023, .073, .040, .107), (.94, .030, .068, .035, .065)), ((.85, .079, .127, .032, .090), (.90, .085, .120, .030, .055)),
        ((.82, .133, .174, .030, .080), (.865, .138, .167, .030, .058))]

# woman over man, each over the length of the foot: ANSUR II, people of normal weight, 936 women and 1061 men.
# The ball length is 1.00, so the ball stays where it is. Breadth and circumference of the ball are both 1.01: one factor.
WOMAN = dict(ball=1.01, heel_breadth=1.036, ankle_bone_height=.962, ankle_circumference=1.058)
BONE_Z = .325                   # height of the outer ankle bone on the piece: the ankle ring, outside
ANKLE_X = -.034                 # middle of the ring of the leg, across
BONE = .016                     # how much further than in a person the ankle bones stand out, over the length of the foot [p]
TOES_UP = 1.25                  # toes thicker than in a person, only upwards [p]


def real_foot():
    ob = objects("Foot - Realistic")[0]
    p = points_of(ob)
    p[:, 2] -= p[:, 2].min()
    sole = p[p[:, 2] < .05]
    length = np.ptp(sole[:, 1])
    p = np.c_[p[:, 0] - (p[:, 0].min() + p[:, 0].max()) / 2, sole[:, 1].max() - p[:, 1], p[:, 2]] / length
    faces = [f[::-1] for f in faces_of(ob)]
    return p, [f for f in faces if len(f) == 4]


def template(stations, toe, ankle, shin=False):
    """Points and faces of the plan, close enough to the real foot for the fit to find its way."""
    points, faces = [], []

    def add(p):
        points.append(p)
        return len(points) - 1

    def bridge(a, b, closed=True):
        for i in range(len(a) if closed else len(a) - 1):
            j = (i + 1) % len(a)
            faces.append([a[i], a[j], b[j], b[i]])

    def ring(z, x0, x1, y0, y1, tilt=0.):
        return [add((x0 + (x1 - x0) * (u + 1) / 2, y0 + (y1 - y0) * v, z - tilt * u)) for u, v in RING]

    port = ring(PORT, -.155, .087, .021, .342)
    rings = [port]
    if shin:
        rings.append(ring(.42, -.163, .093, .024, .362))
    if ankle:
        rings.append(ring(.345, -.168, .102, .024, .405, .02))
    split = ring(.24, -.153, .10, .012, .40)
    for i, p in ((0, (-.12, .37, .26)), (1, (-.075, .45, .31)), (2, (0., .45, .305)), (3, (.055, .37, .25))):
        points[split[i]] = p
    rings.append(split)
    for a, b in zip(rings, rings[1:]):
        bridge(b, a)
    heel = [split[i] for i in (3, 4, 5, 6, 7, 8, 9, 10, 11, 0)]
    rows = [heel]
    for z, x0, x1, y0, y1 in ((.15, -.165, .125, .001, .40), (.065, -.165, .125, .004, .40), (.004, -.12, .085, .05, .37)):
        rows.append([add((x0 + (x1 - x0) * (u + 1) / 2, y0 + (y1 - y0) * min(v, .82) / .82, z)) for u, v in [RING[i] for i in (3, 4, 5, 6, 7, 8, 9, 10, 11, 0)]])
        for k, x in ((0, x1), (-1, x0)):
            points[rows[-1][k]] = (x, *points[rows[-1][k]][1:])
        bridge(rows[-1], rows[-2], closed=False)
    g = rows[-1]
    sole = [[g[9], None, None, g[0]], [g[8], None, None, g[1]], [g[7], None, None, g[2]], [g[6], g[5], g[4], g[3]]]
    for row in sole[:3]:
        a, b = np.array(points[row[0]]), np.array(points[row[3]])
        row[1], row[2] = add(tuple(a + (b - a) / 3)), add(tuple(a + (b - a) * 2 / 3))
    for a, b in zip(sole, sole[1:]):
        bridge(a, b, closed=False)
    tube = [rows[1][9], split[0], split[1], split[2], split[3], rows[1][0], rows[2][0], g[0], sole[0][2], sole[0][1], g[9], rows[2][9]]

    def section(y):
        t = (y - .45) / .3
        x0, x1, top = -.163 - .025 * t, .160 + .028 * t, .319 - .155 * t
        up = [(-1, .42), (-.72, .85), (-.25, 1), (.2, .85), (.65, .58), (1, .3)]
        down = [(.97, .10), (.68, 0), (.22, 0), (-.22, 0), (-.68, 0), (-.97, .12)]
        return [add((x0 + (x1 - x0) * (u + 1) / 2, y - .04 * (u > .5), .005 + top * v)) for u, v in up + down]

    for y in stations:
        new = section(y)
        bridge(tube, new)
        tube = new
    c = CROTCH
    root = [add((c["x"][i], c["y"][i], c["top"][i])) for i in range(6)] + [add((c["x"][i], c["y"][i] - .02, c["low"][i])) for i in range(5, -1, -1)]
    bridge(tube, root)
    for i, (mid, tip) in enumerate(TOES):
        last = [root[i], root[i + 1], root[10 - i], root[11 - i]]
        steps = {1: (tip,), 2: (mid, tip), 3: (mid, tuple(np.array(mid) * .4 + np.array(tip) * .6), tip)}[toe]
        for y, x0, x1, z0, z1 in steps:
            new = [add(p) for p in ((x0, y, z1), (x1, y, z1), (x1, y, z0), (x0, y, z0))]
            bridge(last, new)
            last = new
        faces.append(last[::-1])
    return np.array(points), outwards(np.array(points), faces), port


def smooth(v, a, b):
    """0 below a, 1 above b, no corners between."""
    t = np.clip((v - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def woman(p):
    """Points of the man's foot, or of the real one, to the woman's. Heel and ankle change apart from the forefoot, blended."""
    x, y, z = p.T
    back = 1 - smooth(y, .40, .60)              # 1 in heel and ankle, 0 in the forefoot
    ankle = smooth(z, .12, .24)                 # 0 at the heel, 1 round the ankle
    ball, heel, round_ = WOMAN["ball"], WOMAN["heel_breadth"], WOMAN["ankle_circumference"]
    across = ball + back * (heel + (round_ - heel) * ankle - ball)
    lower = np.interp(z, (0, BONE_Z, PORT), (0, BONE_Z * WOMAN["ankle_bone_height"], PORT))     # the leg takes over where it did
    axis = ANKLE_X * back
    return np.c_[axis + (x - axis) * across,
                 y * (1 + back * ankle * (round_ - 1)),     # from the back of the heel, so the length stays
                 z + back * (lower - z) + (1 - back) * (ball - 1) * z]


def off(points, faces, target):
    """Distance of 5000 places of the real foot to the flat faces, as in fit."""
    goal, goal_faces = target
    q = spread(goal, triangles(goal_faces), 5000, np.random.default_rng(1))[0]
    tree = BVHTree.FromPolygons([Vector(p) for p in points], triangles(faces).tolist())
    return nearest(tree, q[q[:, 2] < PORT])[3]


def accents(p, plan):
    """What a low-poly foot has to say louder than a real one."""
    p, port = p.copy(), len(plan["port"])
    # the ring at the height of the ankle bones carries them; a dense foot has a shin ring above it
    ring = min((range(k * port, (k + 1) * port) for k in (1, 2)), key=lambda r: abs(p[r, 2].mean() - BONE_Z))
    out, in_ = max(ring, key=lambda i: p[i, 0] - .5 * abs(p[i, 1] - .17)), min(ring, key=lambda i: p[i, 0] + .5 * abs(p[i, 1] - .23))
    p[out] += (BONE, 0, -.012)
    p[in_] += (-BONE, 0, .008)
    tips = p[:, 1] > .80
    p[tips, 2] = p[tips, 2] * TOES_UP
    return p


def toes(faces, level):
    """The zone of each face of a level: the toes are the last ones that template() makes, a tube of four sides and a cap each."""
    n = len(TOES) * (4 * LEVELS[level]["toe"] + 1)
    return ["foot"] * (len(faces) - n) + ["toes"] * n


def fit_job(out, *levels):
    """Fits the plan of every level, or of those named, to the real foot."""
    sex = "female" if "female" in levels else "male"
    levels = [a for a in levels if a not in ("male", "female")]
    target = real_foot()
    result = {"real": dict(points=target[0].tolist(), faces=target[1])}
    for name in levels or LEVELS:
        points, faces, port = template(**LEVELS[name])
        first = points.copy()
        points, far = fit(points, faces, target, lambda q: q[:, 2] < PORT, [(port, 2, PORT)])
        points[:, 2] = points[:, 2].clip(0)
        if sex == "female":
            points = woman(points)
            far = off(points, faces, (woman(target[0]), target[1]))
        result[name] = dict(points=points.tolist(), faces=faces, port=port, template=first.tolist())
        print(f"FOOT {name} {sex}: {len(triangles(faces))} triangles, off the real foot by {100 * far.mean():.2f} % of its length on average, {100 * np.percentile(far, 95):.2f} % at worst (95 %)")
    with open(out, "w") as f:
        json.dump(result, f)


JOBS = {"fit": fit_job}
