"""Draft: the torso as a piece, and the body put together from its pieces. The pelvis is still missing. No character is touched.

    blender -b --factory-startup --python-exit-code 1 --python parts/body.py -- <male|female> <out.json> [strength]

The torso is a net of loops ([torso] in limbs.toml) laid on the reference; its openings have as many sides as the limbs, so that every seam is
a band of quads: 12 for a leg, 10 for an arm. Writes one half; the other is its mirror.
"""
import json
import os
import sys

import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import arm as arms
import leg as legs
from fit import nearest, outwards, spread, triangles
from limb import LIMBS, STRENGTH, Skin, lay, plan, quality

ROUNDS = 10


def real_body(sex):
    name = f"GEO-body_{sex}_realistic"
    with bpy.data.libraries.load(legs.BUNDLE) as (_, to):
        to.objects = [name]
    ob = to.objects[0]
    p = np.array([ob.matrix_basis @ v.co for v in ob.data.vertices])
    p[:, 0] -= (p[:, 0].min() + p[:, 0].max()) / 2
    p[:, 2] -= p[:, 2].min()
    return p, [list(f.vertices) for f in ob.data.polygons]


def tree_of(points, faces):
    return BVHTree.FromPolygons([Vector(p) for p in points], faces)


def muscled(points, faces, tall, strength, table=None):
    """The reference with the muscles of the torso on it."""
    tris = triangles(faces)
    normal = np.zeros_like(points)
    n = np.cross(points[tris[:, 1]] - points[tris[:, 0]], points[tris[:, 2]] - points[tris[:, 0]])
    for c in range(3):
        np.add.at(normal, tris[:, c], n)
    normal /= np.linalg.norm(normal, axis=1, keepdims=True) + 1e-12
    p, out = points / tall, 0
    for _, side, x, z, wide, high, far in table or LIMBS["torso"]["muscles"]:
        out = out + far * np.exp(-.5 * ((abs(p[:, 0]) - x) / wide) ** 2 - .5 * ((p[:, 2] - z) / high) ** 2) * np.clip(.5 + 2 * side * normal[:, 1], 0, 1)
    return points + normal * (strength * tall * out)[:, None]


def torso(points, faces, tall, sex):
    """The net on the reference: points, quads, names of the rings, and the loops where leg and arm begin."""
    d, tree = LIMBS["torso"], tree_of(points, faces)
    hit = lambda o, v: tree.ray_cast(Vector(o), Vector(v))[0]
    at, index = [], {}
    names = [r[0] for r in d["rings"]]
    for i, (name, heights) in enumerate(d["rings"]):
        for k, z in enumerate(heights):
            if not z:
                continue
            z *= tall
            if name in d["wide"]:
                w = d["wide"][name]
                x = w[min(k, 8 - k)] * tall * d['narrow'][sex] if min(k, 8 - k) < len(w) else None
            else:
                x = None
            if k == 4 and name != "shoulder":
                middle = [hit((0, s * 5, z), (0, -s, 0)).y for s in (-1, 1)]
                p = hit((0, sum(middle) / 2, z), (1, 0, 0))
            elif k == 4:
                y = [hit((x, s * 5, z - .03 * tall), (0, -s, 0)).y for s in (-1, 1)]
                p = hit((x, sum(y) / 2, 5), (0, 0, -1))
            else:
                if x is None:
                    middle = [hit((0, s * 5, z), (0, -s, 0)).y for s in (-1, 1)]
                    x = d["across"][k] * hit((0, sum(middle) / 2, z), (1, 0, 0)).x
                p = None
                for less in (1, .95, .9, .85, .8):          # a thinner neck
                    p = p or hit((x * less, -5 if k < 4 else 5, z), (0, 1 if k < 4 else -1, 0))
            if p is None:
                sys.exit(f"no skin for {name}, line {k}")
            index[i, k] = len(at)
            at.append(list(p))
    under = []
    for y, z in d["crotch"]:
        under.append(len(at))
        p = tree.find_nearest(Vector((0, y * tall, z * tall)))[0]
        at.append([0, p.y, p.z])
    quads, low, high = [], names.index("chest"), names.index("shoulder")
    for i in range(len(names) - 1):
        for k in range(8):
            if not (low <= i < high and k in (3, 4)):
                quads.append([index[i, k], index[i, k + 1], index[i + 1, k + 1], index[i + 1, k]])
    leg = [index[0, k] for k in range(9)] + under[::-1]
    arm = [index[low, k] for k in (4, 3)] + [index[i, 3] for i in range(low + 1, high)] + [index[high, k] for k in (3, 4, 5)] + \
          [index[i, 5] for i in range(high - 1, low, -1)] + [index[low, 5]]
    return np.array(at), quads, names, leg, arm


def swell(at, faces, tree, free, rounds=ROUNDS):
    """The points of `free` go out along the normal until the flat faces hold the volume of the reference. The middle line stays in the middle."""
    tris, rng = triangles(faces), np.random.default_rng(3)
    middle = abs(at[:, 0]) < 1e-6
    for _ in range(rounds):
        s, pick, w = spread(at, tris, 9000, rng)
        near = nearest(tree, s)[0]
        a, b, c = (at[tris[pick][:, i]] for i in range(3))
        n = np.cross(b - a, c - a)
        n /= np.linalg.norm(n, axis=1, keepdims=True) + 1e-12
        gap = ((near - s) * n).sum(1).clip(-.02, .02)
        push, total = np.zeros_like(at), np.zeros(len(at)) + 1e-9
        for i in range(3):
            np.add.at(push, tris[pick][:, i], n * (gap * w[:, i])[:, None])
            np.add.at(total, tris[pick][:, i], w[:, i])
        step = .6 * push / total[:, None]
        step[middle, 0] = 0
        at = at + step * free[:, None]
    return at


def limb(kind, sex, strength):
    """A limb of the standard level, back on the body: points, quads, zones and the ring at its root.

    The last ring of the piece stays out: the loop of the torso takes its place."""
    points, faces, joints = legs.real_leg(sex) if kind == "leg" else arms.real_arm(sex)
    skin = Skin(kind, points, faces, joints[::-1])
    p, quads, zone, rows = plan(kind, "M", sex)
    at, quads, _ = lay(kind, p, quads, rows, skin, strength, sex)
    h = 1 + np.where(at[:, 2] < 0, at[:, 2] / skin.sizes[0], at[:, 2] / skin.sizes[1])
    off = np.c_[-at[:, 1], at[:, 0]]
    at = legs.Line(joints).back(h, off) if kind == "leg" else arms.Line(joints).back(2 - h, off)
    last = set(list(rows.values())[-1])         # the last ones made before the cap: the numbers close up behind them
    keep = [i for i in range(len(at)) if i not in last]
    again = {i: n for n, i in enumerate(keep)}
    inside = [not last & set(f) for f in quads]
    quads = [[again[i] for i in f] for f, ok in zip(quads, inside) if ok]
    return at[keep], quads, [z for z, ok in zip(zone, inside) if ok], [again[i] for i in list(rows.values())[-2]]


def match(a, b, at):
    """The loop b turned so that it runs beside a."""
    best = min(((sum(np.linalg.norm(at[x] - at[y]) for x, y in zip(a, c)), c) for d in (b, b[::-1]) for c in (d[i:] + d[:i] for i in range(len(b)))), key=lambda v: v[0])
    return best[1]


def build(sex, strength):
    body, body_faces = real_body(sex)
    tall = body[:, 2].max()
    goal = muscled(body, body_faces, tall, strength)
    tree = tree_of(goal, body_faces)
    at, faces, names, leg_loop, arm_loop = torso(goal, body_faces, tall, sex)
    zone = ["torso"] * len(faces)
    for kind, loop in (("leg", leg_loop), ("arm", arm_loop)):
        p, q, z, root = limb(kind, sex, strength)
        base = len(at)
        at = np.r_[at, p]
        faces += [[i + base for i in f] for f in q]
        zone += z
        root = match(loop, [i + base for i in root], at)
        bands = [loop]
        if kind == "arm":           # the shoulder muscle needs one loop more
            middle = (at[loop] + at[root]) / 2
            # on the skin where it is close; in the armpit the closest skin is the wall of the ribs, and it stays between the two
            near = [np.array(tree.find_nearest(Vector(m))[0]) for m in middle]
            reach = [.03 if m[2] > at[loop][:, 2].mean() else .006 for m in middle]
            put = [n if np.linalg.norm(n - m) < r * tall else m for n, m, r in zip(near, middle, reach)]
            armpit = [len(at) + i for i in range(len(loop)) if middle[i][2] < at[loop][:, 2].mean()]
            bands.append(list(range(len(at), len(at) + len(loop))))
            at = np.r_[at, np.array(put)]
        bands.append(root)
        for a, b in zip(bands, bands[1:]):
            for i in range(len(a)):
                j = (i + 1) % len(a)
                faces.append([a[i], a[j], b[j], b[i]])
                zone.append("seam")
    faces = outwards(at, faces)
    free = np.zeros(len(at))
    free[sorted({i for f, z in zip(faces, zone) if z in ("torso", "seam") for i in f})] = 1
    free[[i for f, z in zip(faces, zone) if z not in ("torso", "seam") for i in f]] = 0
    free[armpit] = .25
    at = swell(at, faces, tree, free)
    return at, faces, zone, tall


def main():
    args = sys.argv[sys.argv.index("--") + 1:]
    sex, out = args[:2]
    strength = float(args[2]) if len(args) > 2 else STRENGTH
    at, faces, zone, tall = build(sex, strength)
    twist, aspect = quality(at, faces)
    zone_ = np.array(zone)
    for z in ("torso", "seam"):
        on = zone_ == z
        print(f"BODY {sex} {z}: {on.sum()} quads in the half, twist {twist[on].max():.0f}°, {(twist[on] > 35).sum()} over 35°, aspect {aspect[on].max():.1f}")
    print(f"BODY {sex}: {4 * len(faces)} triangles in the whole, without head, hands and feet")
    with open(out, "w") as f:
        json.dump(dict(points=(at / tall).tolist(), faces=faces, zone=zone), f)


if __name__ == "__main__":
    main()
