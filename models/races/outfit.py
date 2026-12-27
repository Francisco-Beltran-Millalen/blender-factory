"""Clothes and hair measured on the body: every ring asks the skin how far it reaches in each direction, so nothing is typed by hand
for one body. Sizes in body heights (`h`); hair and horns in heads (`u`)."""
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

from parts import add, curve, shell, tube


class Body:
    def __init__(self, made):
        self.made, self.p, self.p0, self.h, self.u = made, made["p"], made["p0"], made["recipe"]["height"], made["unit"]
        self.w, self.names, self.bones = made["w"], made["names"], made["bones"]
        # low poly: long limbs have rings far apart, so the edges are sampled too
        e = np.array(sorted({(min(a, b), max(a, b)) for f in made["faces"] for a, b in zip(f, f[1:] + f[:1])}))
        t = np.linspace(0, 1, 6)[:, None, None]
        self.dense = (self.p[e[:, 0]] * (1 - t) + self.p[e[:, 1]] * t).reshape(-1, 3)
        self.dense_w = (self.w[e[:, 0]] * (1 - t) + self.w[e[:, 1]] * t).reshape(-1, self.w.shape[1])
        self.full = np.vstack([self.p, self.p * [-1, 1, 1]])

    def weight(self, *names):
        return sum(self.w[:, self.names.index(n)] for n in names)

    def near(self, much, *names):
        return self.dense[sum(self.dense_w[:, self.names.index(n)] for n in names) > much]

    def points(self, *names):
        """Both halves of the vertices that belong to these bones."""
        near = self.near(0.5, *names)
        return np.vstack([near, near * [-1, 1, 1]])


def reach(points, centre, direction):
    return ((points - centre) @ direction).max()


def slab(grid, back, thick):
    """A closed sheet from rows of points; `back` is the direction its thickness goes."""
    rows, cols = len(grid), len(grid[0])
    front = [np.array(c, float) for row in grid for c in row]
    verts = front + [c + np.array(back[i] if isinstance(back, list) else back) * thick for i, c in enumerate(front)]
    n, faces = rows * cols, []
    for r in range(rows - 1):
        for c in range(cols - 1):
            q = [r * cols + c, r * cols + c + 1, (r + 1) * cols + c + 1, (r + 1) * cols + c]
            faces += [q, [i + n for i in q[::-1]]]
    rim = [c for c in range(cols)] + [r * cols + cols - 1 for r in range(1, rows)] + [(rows - 1) * cols + c for c in range(cols - 2, -1, -1)] + [r * cols for r in range(rows - 2, 0, -1)]
    faces += [[b, a, a + n, b + n] for a, b in zip(rim, rim[1:] + rim[:1])]
    return verts, faces


def sleeve(body, bone, end, rings, sides=8, tips=None):
    """A band round a limb. `rings`: [place along the bone, margin]; `tips` lifts every other corner of the last ring into points."""
    a, b = body.bones[bone], body.bones[end]
    axis = (b - a) / np.linalg.norm(b - a)
    long = np.linalg.norm(b - a)
    x = np.array([1.0, 0, 0]) - axis[0] * axis
    x /= np.linalg.norm(x)
    y = np.cross(axis, x)
    mine = body.near(0.4, bone) if end.endswith("Foot") else body.near(0.4, bone, end)      # a foot is wider than its ankle
    t = (mine - a) @ axis / long
    outer, inner = [], []
    for k, (at, margin) in enumerate(rings):
        near = mine[np.abs(np.clip(t, t.min() + 0.05, t.max() - 0.05) - np.clip(at, t.min() + 0.05, t.max() - 0.05)) < 0.07]
        c = a + axis * at * long
        for s in range(sides):
            ang = 2 * np.pi * (s + 0.5) / sides
            d = np.cos(ang) * x + np.sin(ang) * y
            r = max(reach(near, c, d), 0.01 * body.h)
            lift = tips * long * (1 if s % 2 else 0) if tips and k == len(rings) - 1 else 0
            outer.append(c + d * (r + margin * body.h) + axis * lift)
            inner.append(c + d * r * 0.85 + axis * lift)
    n, faces = len(outer), []
    for k in range(len(rings) - 1):
        for s in range(sides):
            q = [k * sides + s, k * sides + (s + 1) % sides, (k + 1) * sides + (s + 1) % sides, (k + 1) * sides + s]
            faces += [q, [i + n for i in q[::-1]]]
    for s in range(sides):
        e = (s + 1) % sides
        last = (len(rings) - 1) * sides
        faces += [[e, s, s + n, e + n], [last + s, last + e, last + e + n, last + s + n]]
    return outer + inner, faces


def boot(body, tall=0.072, room=0.003, look=0.12, toe=0.4):
    """A plain foot in seven rings from heel to toe, big enough for the toes, on a flat sole."""
    h = body.h
    foot = body.near(0.5, "LeftFoot", "LeftToes")
    y0, y1 = foot[:, 1].max(), foot[:, 1].min()
    verts, faces = [], []
    for k, t in enumerate((0, 0.12, 0.3, 0.5, 0.7, 0.88, 1.0)):
        y = y0 + (y1 - y0) * t
        near = foot[np.abs(foot[:, 1] - y) < look * abs(y1 - y0)]
        x0, x1 = near[:, 0].min() - room * h, near[:, 0].max() + room * h
        top = min(near[:, 2].max() + 0.004 * h, tall * h)
        mid, half = (x0 + x1) / 2, (x1 - x0) / 2
        if t in (0, 1.0):
            half, top, y = half * (0.7 if t == 0 else toe), top * 0.8, y + (0.009 if t == 0 else -0.022) * h
        verts += [np.array([mid + half * a, y, z]) for a, z in ((-1, 0), (-1, top * 0.55), (-0.5, top), (0.5, top), (1, top * 0.55), (1, 0))]
    for k in range(6):
        for s in range(6):
            faces.append([k * 6 + s, k * 6 + (s + 1) % 6, (k + 1) * 6 + (s + 1) % 6, (k + 1) * 6 + s])
    return verts, faces + [list(range(6))[::-1], list(range(36, 42))]


def armour(made, r, mats):
    """Closed bodice, leggings, belt with a stone, hanging cloths, armbands, gauntlets and boots."""
    b = Body(made)
    p0, h, faces = b.p0, b.h, made["faces"]
    arm, hand, legs = b.weight("LeftUpperArm", "LeftLowerArm"), b.weight("LeftHand"), b.weight("LeftUpperLeg", "LeftLowerLeg")
    add("Leggings", *shell(b.p, faces, lambda f: 0.25 < p0[f, 2].mean() < 0.80 and arm[f].max() < 0.3 and hand[f].max() < 0.1, 0.0035 * h, 0.004 * h), mats["leggings"])
    add("Bodice", *shell(b.p, faces, lambda f: 0.75 < p0[f, 2].mean() < 1.10 and arm[f].mean() < 0.5 and hand[f].max() < 0.1 and p0[f, 0].max() < 0.155, 0.0075 * h, 0.004 * h), mats["bodice"])
    for name, bone, end, rings, tips, mat in (
            ("Armbands", "LeftUpperArm", "LeftLowerArm", [[0.42, 0.006], [0.50, 0.010], [0.60, 0.006]], None, "leather"),
            ("Gauntlets", "LeftLowerArm", "LeftHand", [[0.99, 0.004], [0.75, 0.005], [0.45, 0.006], [0.22, 0.014]], -0.14, "leather")):
        add(name, *sleeve(b, bone, end, rings, tips=tips), mats[mat])
    shaft = sleeve(b, "LeftLowerLeg", "LeftFoot", [[1.06, 0.006], [0.85, 0.005], [0.6, 0.007], [0.35, 0.010], [0.12, 0.011]])
    cuff = sleeve(b, "LeftLowerLeg", "LeftFoot", [[0.24, 0.011], [0.13, 0.013], [0.05, 0.015]], tips=-0.07)
    add("Boots", *join3(shaft, cuff, boot(b)), mats["boots"])

    ring = Waist(b, r["belt"])
    belt(ring, mats["leather"])
    top = ring.c + way(0) * (ring.out(0) + 0.040 * h) + [0, 0, ring.z - 0.024 * h]
    s = 0.036 * h
    gem = [top + np.array(v) * s for v in ((0, -0.35, 0), (0, 0, 0.8), (1.0, 0.1, 0.05), (0, 0, -1.25), (0, 1.0, 0))]
    add("Stone", gem, [[0, 2, 1], [0, 3, 2], [4, 1, 2], [4, 2, 3]], mats["stone"])
    hang(ring, r["cloths"], mats)


def way(deg):
    """A level direction, in degrees from the front."""
    return np.array([np.sin(np.radians(deg)), -np.cos(np.radians(deg)), 0])


class Waist:
    """Where the belt goes: the hips decide the belt, hips and legs decide how far out a cloth falls."""
    def __init__(self, b, height):
        self.h, self.z = b.h, height * b.h
        self.points = np.vstack([b.points("Hips", "Spine"), b.points("LeftUpperLeg"), b.points("LeftLowerLeg")])
        self.ring = self.at(self.z, 0.012)
        self.c = np.array([0, (self.ring[:, 1].min() + self.ring[:, 1].max()) / 2, 0])

    def at(self, z, s=0.035):
        return self.points[np.abs(self.points[:, 2] - z) < s * self.h] * [1, 1, 0]

    def out(self, deg):
        return reach(self.ring, self.c, way(deg))


def belt(w, mat, name="Belt", rows=((0.018, 0.006), (0.009, 0.013), (-0.009, 0.013), (-0.018, 0.006)), dip=0.022):
    """`rows`: [height, margin] from the top edge to the bottom one."""
    h, grid, turns = w.h, [[] for _ in rows], np.linspace(0, 180, 11)
    for deg in turns:
        low = -dip * h * max(np.cos(np.radians(deg)), 0) ** 2
        for row, (z, m) in zip(grid, rows):
            row.append(w.c + way(deg) * (w.out(deg) + m * h) + [0, 0, w.z + z * h + low])
    add(name, *slab(grid, [-way(d) for _ in rows for d in turns], 0.02 * h), mat)


def hang(w, cloths, mats):
    h, c, zb, pieces = w.h, w.c, w.z, {}
    for deg, wide, end, sharp, layer, tone in cloths:
        d, side = way(deg), way(deg + 90)
        middle = deg in (0, 180)
        cols = [0, 0.5, 1] if middle else [-1, 0, 1]
        rows, far = [], 0
        zs = np.linspace(zb - (0.03 if deg < 90 else 0.0) * h, end * h, 6)
        for k, z in enumerate(zs):
            far = max(far * 0.995, reach(w.at(z, 0.06), c, d) + (0.007 + 0.005 * layer) * h)
            spread = wide * h * (0.8 + 0.35 * k / 5)
            drop = lambda a: -sharp * h * (1 - abs(a)) if k == 5 else 0
            flip = -1 if deg == 180 else 1
            rows.append([c + d * (far - 0.12 * abs(a) * spread) + side * a * spread * flip + [0, 0, z + drop(a)] for a in cols])
        pieces.setdefault(tone, []).append((rows, -d))
    for tone, made_ in pieces.items():
        for half, part in (("Top", slice(0, 4)), ("Hem", slice(3, 6))):          # two tones, the hem darker
            add(f"Cloth{tone}{half}", *join3(*[slab(rows[part], d, 0.004 * h) for rows, d in made_]), mats[f"cloth_{tone}_{half}".lower()])


def join3(*pieces):
    verts, faces = [], []
    for v, f in pieces:
        faces += [[i + len(verts) for i in q] for q in f]
        verts += list(v)
    return verts, faces


def mane(made, r, mats):
    """Long straight hair, parted: a cap whose rim is a clean line, a curtain down the back and a lock on each side of the face."""
    b = Body(made)
    p, u, h, ride = b.p, b.u, b.h, made["ride"]
    n = len(p)
    tree = BVHTree.FromPolygons([Vector(v) for v in b.full], made["faces"] + [[i + n for i in f[::-1]] for f in made["faces"]])
    eye = (made["eye"] if "eye" in made else ride(np.array([[0.0, 0.02, 1.36]]))[0]) * [0, 1, 1]
    line = r["parting"]
    turns = np.array([0, 10, 22, 35, 48, 62, 80, 100, 120, 140, 160, 180.0])

    def skull(phi, el):
        d = np.array([np.sin(np.radians(phi)) * np.cos(np.radians(el)), -np.cos(np.radians(phi)) * np.cos(np.radians(el)), np.sin(np.radians(el))])
        hit = tree.ray_cast(Vector(eye + d * u * 2), Vector(-d))[0]
        return np.array(hit) if hit else eye + d * 0.4 * u, d
    grid, back = [], []
    for k, t in enumerate(np.linspace(0, 1, 7)):
        row = []
        for phi in turns:
            low = np.interp(phi, *zip(*line))
            s, d = skull(phi, low + (85.0 - low) * t)
            row.append(s + d * u * r.get("cap", 1) * (0.035 + 0.055 * np.sin(np.pi * min(t * 0.9 + 0.12, 1))))
            back.append(-d)
        grid.append(row)
    verts, faces = slab(grid, back, 0.09 * u)
    crown = [c + (c - eye) * [0.5, 0.5, -0.006] for c in grid[-1]]      # a small lid where the rows meet
    pieces = [(verts, faces), (crown + [eye + (grid[-1][0] - eye) * [0, 0, 1.02]], [[i, i + 1, len(crown)] for i in range(len(crown) - 1)])]

    if "hair_end" not in r:                  # only the cap
        return add("Hair", *join3(*pieces), mats["hair"])
    low = b.points("Neck", "Chest", "Spine", "LeftShoulder")
    trunk = np.vstack([b.points("Head"), low[np.abs(low[:, 0]) < 0.27 * u]])          # it lies on the back, not on the shoulders
    rows, back = [], []
    zs = np.linspace(eye[2] + 0.02 * u, r["hair_end"] * h, 8)
    far = np.zeros(7)
    for k, z in enumerate(zs):
        near = trunk[np.abs(trunk[:, 2] - z) < 0.05 * h]
        c = np.array([0, eye[1], z])
        row = []
        for i, phi in enumerate(np.linspace(180, r.get("curtain", 104) + 26 * k / 7, 7)):
            d = np.array([np.sin(np.radians(phi)), -np.cos(np.radians(phi)), 0])
            far[i] = max(far[i] * 0.93, reach(near * [1, 1, 0], c * [1, 1, 0], d) + 0.06 * u)
            row.append(c + d * far[i] - [0, 0, (0.16 * u if i % 2 else 0) * (k == 7)])
            back.append(-d)
        rows.append(row)
    pieces.append(slab(rows, back, 0.05 * u))

    if "lock_end" not in r:
        add("Hair", *join3(*pieces), mats["hair"])
        return
    front, _ = skull(52, 0)
    path = [eye + u * np.array([0.20, -0.12, 0.10]), front + u * np.array([-0.015, 0.02, 0.07])]
    chest = b.points("Head", "Neck", "Chest", "LeftShoulder")
    for z, x in ((-0.12, 0.35), (-0.34, 0.36), (-0.60, 0.35), (-0.9, 0.34), (-1.2, 0.33), (r["lock_end"], 0.30)):
        z = eye[2] + z * u
        near = chest[(np.abs(chest[:, 2] - z) < 0.13 * u) & (np.abs(chest[:, 0] - x * u) < 0.10 * u)]
        path.append(np.array([x * u, min(near[:, 1].min() - 0.07 * u if len(near) else 9, front[1] + 0.12 * u), z]))
    path = curve(path, 9)
    wide = u * np.array([0.04, 0.08, 0.10, 0.10, 0.095, 0.09, 0.08, 0.06, 0])
    pieces.append(tube(path, wide, wide * 0.42, 6, (0.35, -1, 0)))
    add("Hair", *join3(*pieces), mats["hair"])
