"""The plan of loops of the arm and the leg at three densities, laid on any body. No character is touched.

    python3 pieces/pieces.py job limb study <leg|arm> <out.json> [strength]     # every level, body and strength, to compare them

limbs.toml says where loops and columns are, and the forms of man and woman. To make a limb:
1. the reference is measured from the line of the bones: how far the skin is at every height and angle;
2. the girth and the forms of that sex are added on top, as strong as asked: 0 is without forms, 1 the standard, more for a brute;
3. every point of the plan goes to its height and angle on that skin, then out until the flat faces hold the same volume.
Another body is another reference: the points move, the faces stay the same.
"""
import json
import os
import sys
import tomllib

import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from body import ArmLine, LegLine, real_arm, real_leg
from fit import nearest, outwards, spread, triangles
from mesh import memo, quality
from bend import bend                               # parts/bend.py: body.py, through piece.py, puts it in reach

LEVELS = "LMH"
HINGE = .85                     # the outer rings of the joint stand this many radii from it on the side of the cap, nearer in the fold [p]
DRAWN = .3                      # how far the inner ring of the cap is drawn in towards its middle [p]
SWELL = 12                      # rounds of the volume fit [p]
STRENGTH = 1.                   # of the forms; each sex has its own in limbs.toml
WARP, ASPECT = 35, 6            # limits of topology.md
with open(os.path.join(HERE, "limbs.toml"), "rb") as fh:
    LIMBS = tomllib.load(fh)


def plan(limb, level, sex="male"):
    """Points as (height or ("joint", radii), angle or (column, column, share)), faces, the zone of each face, the rings and their names."""
    d = LIMBS[limb]
    moved = d[sex].get("rings", {})
    rings = [[r[0], *moved.get(r[0], r[1:5]), r[5]] for r in d["rings"] if level in r[5]]
    columns = [c for c in d["columns"] if level in c[1]]
    n, names = len(columns), [r[0] for r in rings]
    front = 1 if d["folds"] == "back" else -1
    points, rows, faces, zone = [], [], [], []
    for r in rings:
        rows.append(list(range(len(points), len(points) + n)))
        points += [(tuple(r[1:]), c) for c in columns]
    low, mid, high = (i for i, r in enumerate(rings) if r[1] == "joint")
    of = lambda i: next(z for z, a, b in d["zones"] if names.index(a) <= i < names.index(b))
    centre = next(i for i, c in enumerate(columns) if c[0] == ("front" if front > 0 else "back"))
    w = {8: 0, 10: 1, 12: 1, 16: 2}[n]
    if limb == "arm" and w:
        w = 1
    cap = {(centre + k) % n for k in range(-w, w)}
    for i in range(len(rows) - 1):
        for k in range(n):
            if not (low <= i < high and k in cap):
                j = (k + 1) % n
                faces.append([rows[i][k], rows[i][j], rows[i + 1][j], rows[i + 1][k]])
                zone.append(of(i))
    if w:
        # the cap: the patch over the bone drawn in, with a closed ring of quads round it; four poles of 5 outside, four of 3 inside
        across = [(centre + k) % n for k in range(-w, w + 1)]
        outer = [[rows[i][k] for k in across] for i in (low, mid, high)]
        inner = []
        for r in range(3):
            line = []
            for c, k in enumerate(across):
                if r == 1 and 0 < c < 2 * w:
                    points[outer[1][c]] = (points[outer[1][c]][0], (columns[k], columns[centre], DRAWN))
                    line.append(outer[1][c])
                    continue
                line.append(len(points))
                points.append((("joint", (r - 1) * .52, 0, 0), (columns[k], columns[centre], DRAWN)))
            inner.append(line)

        def cell(a, b, c, e, z):
            faces.append([a, b, c, e])
            zone.append(z)
        for c in range(2 * w):
            cell(outer[0][c], outer[0][c + 1], inner[0][c + 1], inner[0][c], "ring")
            cell(inner[2][c], inner[2][c + 1], outer[2][c + 1], outer[2][c], "ring")
            for r in range(2):
                cell(inner[r][c], inner[r][c + 1], inner[r + 1][c + 1], inner[r + 1][c], "cap")
        for r in range(2):
            cell(outer[r][0], inner[r][0], inner[r + 1][0], outer[r + 1][0], "ring")
            cell(inner[r][-1], outer[r][-1], outer[r + 1][-1], inner[r + 1][-1], "ring")
    return points, faces, zone, dict(zip(names, rows))


class Skin:
    """The reference in the space of the limb: straight along z, front -y, outside +x. Distances from the middle of the flesh, by height and angle."""

    def __init__(self, limb, points, faces, joints):
        """joints: end, middle joint, root."""
        self.sizes = np.linalg.norm(joints[1] - joints[0]), np.linalg.norm(joints[2] - joints[1])
        if limb == "leg":
            t, off = LegLine(joints[::-1]).place(points)
        else:
            t, off = ArmLine(joints[::-1]).place(points)
            t = 2 - t
        self.points, self.faces = np.c_[off[:, 1], -off[:, 0], self.z(t)], faces
        tree = BVHTree.FromPolygons([Vector(p) for p in self.points], faces)
        self.angles = np.radians(np.arange(0, 360, 5))
        self.heights = np.linspace(max(.04, t.min() + .02), min(1.95, t.max() - .02), 130)
        away = [Vector((np.sin(a), -np.cos(a), 0)) for a in self.angles]
        centre, whole = np.zeros(2), []
        grid = np.full((len(self.heights), len(away)), np.nan)
        middle = np.full((len(self.heights), 2), np.nan)

        def rays(h, c):
            return np.array([(lambda x: x[3] if x[0] is not None else np.nan)(tree.ray_cast(Vector((*c, float(self.z(h)))), v)) for v in away])
        for i, h in enumerate(self.heights):
            c = centre
            for _ in range(5):
                r = rays(h, c)
                if np.isnan(r).any():
                    break
                hit = c + np.c_[r * np.sin(self.angles), -r * np.cos(self.angles)]
                c = (hit.min(0) + hit.max(0)) / 2
            else:
                centre, middle[i] = c, c
                whole.append(i)
        for k in (0, 1):
            curve = np.polyfit(self.heights[whole], middle[whole, k], 5)
            middle[:, k] = np.polyval(curve, np.clip(self.heights, self.heights[whole[0]], self.heights[whole[-1]]))
        for i, h in enumerate(self.heights):
            grid[i] = rays(h, middle[i])
        self.middle = middle
        # where the piece is cut slanting there is no skin: the last one goes on
        for k in range(len(away)):
            ok = ~np.isnan(grid[:, k])
            grid[:, k] = np.interp(self.heights, self.heights[ok], grid[ok, k])
        self.grid = grid
        self.radius = grid[abs(self.heights - 1).argmin()].mean()

    def z(self, h):
        h = np.asarray(h, float)
        return np.where(h < 1, (h - 1) * self.sizes[0], (h - 1) * self.sizes[1])

    def formed(self, own, strength):
        """The same skin with the girth and the forms of one sex on it."""
        h, a = self.heights[:, None], np.degrees(self.angles)[None]
        add = 0
        for _, at, angle, tall, wide, out in own["forms"]:
            turn = (a - angle + 180) % 360 - 180
            add = add + out * np.exp(-.5 * ((h - at) / tall) ** 2 - .5 * (turn / wide) ** 2)
        grid = self.grid * np.interp(self.heights, *zip(*own["girth"]))[:, None] if "girth" in own else self.grid
        return grid + strength * add * grid.mean(1, keepdims=True)

    def at(self, grid, h, a):
        """The points of the skin at heights and angles (radians)."""
        i = np.interp(h, self.heights, np.arange(len(self.heights)))
        k = (a / self.angles[1]) % len(self.angles)
        i0, k0 = np.minimum(i.astype(int), len(grid) - 2), k.astype(int) % len(self.angles)
        k1, u, v = (k0 + 1) % len(self.angles), i - i0, k - k.astype(int)
        r = (grid[i0, k0] * (1 - v) + grid[i0, k1] * v) * (1 - u) + (grid[i0 + 1, k0] * (1 - v) + grid[i0 + 1, k1] * v) * u
        c = [np.interp(h, self.heights, self.middle[:, m]) for m in (0, 1)]
        return np.c_[c[0] + r * np.sin(a), c[1] - r * np.cos(a), self.z(h)]


def lay(limb, points, faces, rows, skin, strength, sex="male"):
    """The points of the plan on the skin with its muscles; how far the result is from it, on average, over the length of the limb."""
    d = LIMBS[limb]
    front = 1 if d["folds"] == "back" else -1

    def angle(c, h):
        if isinstance(c, tuple):
            a, b = angle(c[0], h), angle(c[1], h)
            return a + c[2] * ((b - a + 180) % 360 - 180)
        return np.interp(h, d["at"], np.degrees(np.unwrap(np.radians(c[2]))))
    H, A = [], []
    for ring, column in points:
        a = np.radians(angle(column, 1. if ring[0] == "joint" else ring[0]))
        if ring[0] == "joint":
            up = ring[1] * HINGE * (.8 + .2 * front * np.cos(a)) * skin.radius
            h = 1 + up / skin.sizes[int(up > 0)]
        else:
            h = ring[0] + ring[1] * np.sin(a) + ring[2] * np.cos(a) + ring[3] * max(0., -np.cos(a)) ** 4
        H.append(h)
        A.append(np.radians(angle(column, h)))
    H, A = np.array(H), np.array(A)
    grid = skin.formed(d[sex], strength)
    at = skin.at(grid, H, A)
    n = len(skin.angles)
    hh, aa = np.meshgrid(skin.heights, skin.angles, indexing="ij")
    goal = skin.at(grid, hh.ravel(), aa.ravel())
    quads = [[i * n + k, i * n + (k + 1) % n, (i + 1) * n + (k + 1) % n, (i + 1) * n + k] for i in range(len(skin.heights) - 1) for k in range(n)]
    tree = BVHTree.FromPolygons([Vector(p) for p in goal], quads)
    faces = outwards(at, faces)
    tris, rng, start = triangles(faces), np.random.default_rng(3), at.copy()
    for _ in range(SWELL):
        s, pick, w = spread(at, tris, 6000, rng)
        near = nearest(tree, s)[0]
        a, b, c = (at[tris[pick][:, i]] for i in range(3))
        normal = np.cross(b - a, c - a)
        normal /= np.linalg.norm(normal, axis=1, keepdims=True)
        gap = ((near - s) * normal).sum(1)
        push, total = np.zeros_like(at), np.zeros(len(at)) + 1e-9
        for i in range(3):
            np.add.at(push, tris[pick][:, i], normal * (gap * w[:, i])[:, None])
            np.add.at(total, tris[pick][:, i], w[:, i])
        step = .6 * push / total[:, None]
        step[:, 2] = 0                      # the loops keep their height
        at = at + step
    s = spread(at, tris, 6000, rng)[0]
    return at, faces, nearest(tree, s)[3].mean() / sum(skin.sizes)


@memo
def reference(limb, sex, kind="realistic"):
    points, faces, joints = real_leg(sex, kind) if limb == "leg" else real_arm(sex)
    return Skin(limb, points, faces, joints[::-1])


@memo
def laid(limb, sex, level):
    """The plan of one level on the reference of that sex, in the space of the limb: points, faces, zones, rings by name."""
    points, faces, zone, rows = plan(limb, level, sex)
    at, faces, _ = lay(limb, points, faces, rows, reference(limb, sex), STRENGTH, sex)
    return at, faces, zone, rows


def on_body(limb, at, sex):
    """Points from the space of the limb back to the reference body, in metres."""
    sizes, joints = reference(limb, sex).sizes, (real_leg(sex) if limb == "leg" else real_arm(sex))[2]
    h = 1 + np.where(at[:, 2] < 0, at[:, 2] / sizes[0], at[:, 2] / sizes[1])
    off = np.c_[-at[:, 1], at[:, 0]]
    return LegLine(joints).back(h, off) if limb == "leg" else ArmLine(joints).back(2 - h, off)


def study(limb, out, strength=STRENGTH):
    """Every level on every reference body, and the standard one without forms and with more."""
    kinds = [("male", "realistic"), ("female", "realistic")] + ([("male", "stylized"), ("female", "stylized")] if limb == "leg" else [])
    skins = {f"{s} {k}": reference(limb, s, k) for s, k in kinds}
    result = {}
    for level in LEVELS:
        plans = {sex: plan(limb, level, sex) for sex in ("male", "female")}
        _, faces, zone, rows = plans["male"]
        result[level] = dict(zone=zone, rows=rows, bodies={})
        print(f"PLAN {limb} {level}: {len(faces)} quads = {2 * len(faces)} triangles, {len(next(iter(rows.values())))} columns, {len(rows)} rings")
        jobs = [(name, skins[name], float(strength)) for name in skins]
        jobs += [(f"{sex} realistic x{s}", skins[f"{sex} realistic"], s) for sex, s in (("male", 0), ("male", 1.7), ("female", 0))]
        for name, skin, strength_ in jobs:
            sex = name.split()[0]
            at, turned, off = lay(limb, plans[sex][0], faces, rows, skin, strength_, sex)
            twist, aspect = quality(at, turned)
            joints = np.array([[0, 0, float(skin.z(h))] for h in (2, 1, 0)])
            joints[:, :2] = [skin.middle[abs(skin.heights - h).argmin()] for h in (2, 1, 0)]
            kept = bend(at, turned, *joints, (0, 1, 0) if limb == "leg" else (0, -1, 0))["volume"]
            result[level]["faces"] = turned
            result[level]["bodies"][name] = dict(points=at.tolist(), joints=joints.tolist())
            print(f"   {name:18} strength {strength_}: off {100 * off:.2f} %, bent 90° keeps {100 * kept:.0f} %, "
                  f"twist {twist.max():.0f}° ({zone[twist.argmax()]}), {(twist > WARP).sum()} over {WARP}°, "
                  f"aspect {aspect.max():.1f} ({zone[aspect.argmax()]})")
    with open(out, "w") as f:
        json.dump(result, f)


JOBS = {"study": study}
