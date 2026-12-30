"""The pelvis as a piece: from the waist to the crease of the legs, with the strip that runs between them. No character is touched.

    blender -b --factory-startup --python-exit-code 1 --python parts/pelvis.py -- <male|female> <out.json>

[pelvis] in limbs.toml says where the lines are and what they were measured on. Nothing is added to the shape of the reference.
Writes one half with the leg on it, straight and with the leg bent; the other half is its mirror.
"""
import json
import os
import sys

import numpy as np
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import leg as legs
from body import match, real_body, swell, tree_of
from fit import outwards
from limb import LIMBS, STRENGTH, lay, plan, quality, reference

FROM = .17, .55                 # rays start this far from the middle at half the height, and so much nearer further up: inside hands and arms [p]
STILL = ("waist", "crest", "hip")               # rows that do not follow the leg
# 3 to 1: the first of the four points above, and the point below where the one edge begins
REDUCE = (("outer", "side"), ("belly in", "inner"))


def stretched(outline):
    """A half outline as a tape round it lies: over the hollows, not into them, so that a cleft does not swallow the lines."""
    around = np.r_[outline, outline[::-1] * [-1, 1]]
    order = sorted(map(tuple, around))
    chains = []
    for points in (order, order[::-1]):
        chain = []
        for p in points:
            while len(chain) > 1 and (chain[-1][0] - chain[-2][0]) * (p[1] - chain[-2][1]) <= (chain[-1][1] - chain[-2][1]) * (p[0] - chain[-2][0]):
                chain.pop()
            chain.append(p)
        chains += chain[:-1]
    hull, result = np.array(chains), []
    a, b = hull, np.roll(hull, -1, 0)
    n = np.c_[b[:, 1] - a[:, 1], a[:, 0] - b[:, 0]]
    middle = np.array([0, -.012])
    for p in outline:
        v = p - middle
        with np.errstate(divide="ignore", invalid="ignore"):
            t = ((a - middle) * n).sum(1) / (n @ v)
        result.append(middle + v * t[(n @ v) > 1e-12].min())
    return np.array(result)


def row(tree, spec):
    """The points of one row on the reference, in heights of the body."""
    z, n = np.array(spec["z"]), len(spec["z"]) - 1
    phi = np.radians(np.linspace(0, 180, 181))
    share = phi / np.pi * n                     # which line each direction belongs to
    for _ in range(14):
        height = np.interp(share, np.arange(n + 1), z)
        out = []
        for a, h in zip(phi, height):
            v = Vector((np.sin(a), -np.cos(a), 0))
            if h > .6:                          # above the hands: from the inside, the arms are not in the way
                out.append(tree.ray_cast(Vector((0, -.012, h)), v)[0] or sys.exit(f"no skin at {np.degrees(a):.0f}°, height {h:.3f}"))
                continue
            for up in range(12):                # beside the cleft there may be only air: a little higher there is skin
                z_ = h + .003 * up
                hit = tree.ray_cast(Vector((0, -.012, z_)) + v * (FROM[0] - FROM[1] * max(0, z_ - .5)), -v)[0]
                if hit is not None and (hit - Vector((0, -.012, z_))).dot(v) > .02:     # not the far side, seen between the legs
                    break
                hit = None
            if hit is None:
                sys.exit(f"no skin at {np.degrees(a):.0f}°, height {h:.3f}")
            out.append(hit)
        out = np.array(out)
        tape = np.c_[stretched(out[:, :2]), out[:, 2]]
        run = np.r_[0, np.cumsum(np.linalg.norm(np.diff(tape, axis=0), axis=1))]
        first, last = (s or run[-1] / n for s in spec["strip"])
        stops = np.r_[0, np.linspace(first, run[-1] - last, n - 1), run[-1]]
        share = (share + np.interp(run, stops, np.arange(n + 1))) / 2
    points = np.c_[[np.interp(stops, run, out[:, k]) for k in range(3)]].T
    points[[0, -1], 0] = 0
    if spec["strip"][1] and points[-2][0] < .8 * spec["strip"][1]:      # deep in the cleft: out to the border of the strip
        x, h = spec["strip"][1], z[-2]
        for up in range(8):
            hit = tree.ray_cast(Vector((x, 5, h + .002 * up)), Vector((0, -1, 0)))[0]
            if hit is not None and hit.y > points[-1][1] - .012:
                points[-2] = hit
                break
    x = (points[-4][0] + points[-2][0]) / 2
    if points[-3][0] < .75 * x:                 # the fold: seen from behind, half way between its neighbours
        hit = tree.ray_cast(Vector((x, 5, z[-3])), Vector((0, -1, 0)))[0]
        if hit is not None:
            points[-3] = hit
    return points


def pelvis(points, faces, sex):
    """Points, quads, name of the row of each point, and the loop where the leg begins."""
    d, tree = LIMBS["pelvis"], tree_of(points, faces)
    at, names, rows = [], [], []
    for spec in d[sex]["rows"]:
        rows.append(list(range(len(at), len(at) + len(spec["z"]))))
        at += list(row(tree, spec))
        names += [spec["name"]] * len(spec["z"])
    quads = [[a[k], a[k + 1], b[k + 1], b[k]] for a, b in zip(rows, rows[1:]) for k in range(len(a) - 1)]
    # the floor: the strip goes on from the front of the crease to its back
    front, back = at[rows[0][0]], at[rows[0][-1]]
    middle, edge = [rows[0][0]], [rows[0][1]]
    for s in np.arange(1, 6) / 6:
        y = front[1] + s * (back[1] - front[1])
        skin = tree.ray_cast(Vector((0, y, .40)), Vector((0, 0, 1)))[0]
        middle.append(len(at))
        at.append(np.array([0, y, skin.z]))
        edge.append(len(at))
        at.append(np.array([d["floor"], y, skin.z - .003]))
        names += ["floor", "floor"]
    middle.append(rows[0][-1])
    edge.append(rows[0][-2])
    quads += [[middle[i], edge[i], edge[i + 1], middle[i + 1]] for i in range(6)]
    return np.array(at), quads, names, rows[0][1:-1] + edge[5:0:-1]


def turned(at, share, hip, degrees, axis):
    """The points after the leg has turned round the hip."""
    m = np.array(Matrix.Rotation(np.radians(degrees), 3, axis))
    return at + share[:, None] * ((at - hip) @ m.T + hip - at)


def weights(at, faces, fixed):
    """How much each point follows the leg: smooth over the mesh between the points that are fixed, near ones counting more."""
    n = len(at)
    pull = np.zeros((n, n))
    for f in faces:
        for i, j in zip(f, f[1:] + f[:1]):
            pull[i, j] = pull[j, i] = 1 / max(np.linalg.norm(at[i] - at[j]), 1e-6)
    system, known = np.diag(pull.sum(1)) - pull, np.zeros(n)
    for i, v in fixed.items():
        system[i], system[i, i], known[i] = 0, 1, v
    return np.linalg.solve(system, known)


def thigh(sex):
    """The leg of 12 columns, with 16 from the reduction up: points, quads, zones, and its last ring."""
    skin = reference("leg", sex, "realistic")
    made = {}
    for level in "MH":
        p, quads, zone, rows = plan("leg", level, sex)
        at, quads, _ = lay("leg", p, quads, rows, skin, STRENGTH, sex)
        made[level] = at, quads, zone, rows, [c[0] for c in LIMBS["leg"]["columns"] if level in c[1]]
    at, quads, zone, rows, low_names = made["M"]
    gone = set(rows["thigh high"]) | set(rows["groin"])
    keep = [i for i in range(len(at)) if i not in gone]
    again = {i: n for n, i in enumerate(keep)}
    inside = [not gone & set(f) for f in quads]
    faces = [[again[i] for i in f] for f, ok in zip(quads, inside) if ok]
    zone = [z for z, ok in zip(zone, inside) if ok]
    low = [again[i] for i in rows["thigh"]]
    points = list(at[keep])
    dense, _, _, rows, names = made["H"]
    rings = []
    for ring in ("thigh high", "groin"):
        rings.append(list(range(len(points), len(points) + 16)))
        points += list(dense[rows[ring]])
    top = rings[0]
    starts = {names.index(a): low_names.index(b) for a, b in REDUCE}
    i, j = next(iter(starts.items()))
    for _ in range(16):
        if i in starts and starts[i] == j:
            a, b, c, d = (top[(i + k) % 16] for k in range(4))
            p, q = low[j], low[(j + 1) % 12]
            m, n = len(points), len(points) + 1
            for x, near, far in ((b, p, q), (c, q, p)):
                points.append(.5 * points[x] + .5 * (2 * points[near] + points[far]) / 3)
            faces += [[a, b, m, p], [b, c, n, m], [c, d, q, n], [m, n, q, p]]
            zone += ["reduction"] * 4
            i, j = (i + 3) % 16, (j + 1) % 12
        else:
            faces.append([top[i], top[(i + 1) % 16], low[(j + 1) % 12], low[j]])
            zone.append("thigh")
            i, j = (i + 1) % 16, (j + 1) % 12
        if i == names.index(REDUCE[0][0]):
            break
    for k in range(16):
        faces.append([rings[0][k], rings[0][(k + 1) % 16], rings[1][(k + 1) % 16], rings[1][k]])
        zone.append("thigh")
    at = np.array(points)
    h = 1 + np.where(at[:, 2] < 0, at[:, 2] / skin.sizes[0], at[:, 2] / skin.sizes[1])
    joints = legs.real_leg(sex)[2]
    return legs.Line(joints).back(h, np.c_[-at[:, 1], at[:, 0]]), faces, zone, rings[1]


def build(sex):
    """Pelvis and leg joined, on the reference: points, quads, zones, names of the points of the pelvis, the loop where the leg begins, the points of the leg."""
    body, body_faces = real_body(sex)
    tall = body[:, 2].max()
    body = body / tall
    tree = tree_of(body, body_faces)
    at, faces, names, loop = pelvis(body, body_faces, sex)
    own, wide = len(faces), len(LIMBS["pelvis"][sex]["rows"][0]["z"]) - 1
    zone = ["strip" if i >= own - wide // 2 or (i % wide in (0, wide - 1) and i < 3 * wide) else "pelvis" for i in range(own)]
    leg, quads, leg_zone, root = thigh(sex)
    base = len(at)
    at = np.r_[at, leg / tall]
    faces += [[i + base for i in f] for f in quads]
    zone += leg_zone
    root = match(loop, [i + base for i in root], at)
    # one more loop under the crease: three in all where the leg folds
    under = list(range(len(at), len(at) + len(loop)))
    middle = (at[loop] + at[root]) / 2
    near = [np.array(tree.find_nearest(Vector(m))[0]) for m in middle]
    at = np.r_[at, [n if np.linalg.norm(n - m) < .012 else m for n, m in zip(near, middle)]]
    for a, b in ((loop, under), (under, root)):
        for i in range(len(loop)):
            j = (i + 1) % len(loop)
            faces.append([a[i], a[j], b[j], b[i]])
            zone.append("seam")
    faces = outwards(at, faces)
    free = np.zeros(len(at))
    free[:base] = 1
    free[under] = 1
    at = swell(at, faces, tree, free)
    return at, faces, zone, names, root, base, len(leg)


def main():
    sex, out = sys.argv[sys.argv.index("--") + 1:][:2]
    at, faces, zone, names, root, base, leg = build(sex)
    twist, aspect = quality(at, faces)
    mine = np.isin(zone, ("pelvis", "strip", "seam", "reduction"))
    count = {}
    for f, m in zip(faces, mine):
        if m:
            for i in f:
                count[i] = count.get(i, 0) + 1
    near = {}
    for f in faces:
        for i in range(4):
            near.setdefault(f[i], set()).update((f[i - 1], f[(i + 1) % 4]))
    poles = [i for i in range(base) if at[i, 0] > 1e-6 and len(near[i]) != 4 and names[i] != "waist"]
    print(f"PELVIS {sex}: {2 * mine.sum()} quads in the whole, twist {twist[mine].max():.0f}°, {(twist[mine] > 35).sum()} over 35° in the half, aspect {aspect[mine].max():.1f}, "
          f"poles in the half: {[(names[i], len(near[i])) for i in poles]}")
    for i in np.where(mine & (twist > 35))[0]:
        print(f"   {zone[i]} {twist[i]:.0f}° at", np.round(at[faces[i]].mean(0), 3))
    fixed = {i: 0. for i, n in enumerate(names) if n in STILL or abs(at[i, 0]) < 1e-6}      # the middle belongs to both legs
    fixed |= {i: 1. for i in range(base, base + leg) if i not in root}
    share = weights(at, faces, fixed)
    hip = np.array(LIMBS["pelvis"]["hip"])
    poses = {"straight": at, "forward 75": turned(at, share, hip, -75, "X"), "open 35": turned(at, share, hip, -35, "Y")}
    for name, p in poses.items():
        t = quality(p, faces)[0]
        folded = [(zone[i], [round(float(v), 3) for v in at[faces[i]].mean(0)]) for i in np.where(mine & (t > 90))[0]]
        t = t[mine]
        print(f"   {name}: {(t > 90).sum()} quads folded on themselves, worst twist {t.max():.0f}°", *folded)
    with open(out, "w") as f:
        json.dump(dict(poses={k: v.tolist() for k, v in poses.items()}, faces=faces, zone=zone), f)


if __name__ == "__main__":
    main()
