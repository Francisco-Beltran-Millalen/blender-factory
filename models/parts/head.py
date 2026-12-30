"""Neck and head as a piece, on the ring that the chest leaves at the base of the neck. No character is touched.

    blender -b --factory-startup --python-exit-code 1 --python parts/head.py -- <male|female> <out.json> [chest.json]
    blender -b --factory-startup --python-exit-code 1 --python parts/head.py -- marks          # reads the style off goblin and orc again
    blender -b --factory-startup --python-exit-code 1 --python parts/head.py -- fit <out.json>  # the same loops on the orc and on the goblin

The flow is that of the reference mesh, the same as the chest: strips of its quads are closed one after another, the least needed first,
until the count is ours. The shape goes from the skin of a person towards that of the orc and the goblin ([head] in limbs.toml).
"""
import json
import os
import sys

import bpy
import numpy as np
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import chest as C
from body import real_body, tree_of
from chest import Mesh, key
from fit import outwards
from limb import LIMBS, quality

MARKS = os.path.join(HERE, "head.json")
LIPS = (8004, 8005)                 # edge of the reference mesh on the middle line, just inside the line where the lips meet
LIP = (8005, 8006)                  # the same, over the upper lip
STYLES = {"orc": ("races/orc_female.blend", ("OrcFemaleFace", "OrcFemaleMask", "OrcFemaleTorso"), 1.927),
          "goblin": ("goblin/goblin.blend", ("Goblin",), 1.482)}
# The same place on a person, on the orc and on the goblin. Person: M = middle line, depth and height; F = seen from the front, across and
# height; S = seen from the side, depth and height; thousandths of the height of the body. Orc and goblin: number of the point in their mesh.
PLACES = {
    "crown": ("M", -28, 1000, 351, 39), "hair line": ("M", -62, 990, 347, 40), "forehead": ("M", -82, 973, 344, 36),
    "low forehead": ("M", -85, 960, 227, 43), "between the brows": ("M", -87, 946, 228, 817), "root of the nose": ("M", -87, 936, 229, 809),
    "bridge": ("M", -94, 927, 230, 812), "tip of the nose": ("M", -102, 917, 231, 813), "under the tip": ("M", -101, 912, 232, 814),
    "under the nose": ("M", -94, 908, 298, 28), "upper lip": ("M", -96, 899, 321, 482), "lips above": ("M", -94, 894.5, 318, 29),
    "lips below": ("M", -93, 892.5, 315, 30), "lower lip": ("M", -94, 889, 324, 31), "under the lip": ("M", -91, 885.5, 327, 908),
    "chin": ("M", -88, 877, 337, 32), "low chin": ("M", -84, 868, 339, 34), "throat": ("M", -55, 861, 0, 37),
    "front of the neck": ("M", -48, 850, 125, 10), "back of the crown": ("M", -14, 999, 352, 44), "back high": ("M", 27, 962, 354, 48),
    "back": ("M", 28, 940, 379, 49), "back low": ("M", 22, 920, 389, 51), "nape": ("M", 8, 894, 292, 21), "low nape": ("M", 9, 877, 133, 185),
    "corner of the mouth": ("F", 14.4, 892.5, 317, 392), "wing of the nose": ("F", 9.4, 906, 300, 866), "side of the tip": ("F", 4.8, 917, 237, 846),
    "side of the bridge": ("F", 4.5, 927, 236, 845), "side of the root": ("F", 5, 936, 235, 842),
    "eye inside": ("F", 11.3, 933.3, 180, 828), "eye above": ("F", 21.7, 938.4, 191, 822), "eye outside": ("F", 28.6, 934.8, 200, 824),
    "eye below": ("F", 21.2, 931.6, 212, 880), "fold of the lid": ("F", 22.5, 940.8, 194, 895), "under the eye": ("F", 23, 929, 214, 902),
    "brow inside": ("F", 8, 942, 248, 872), "brow": ("F", 24, 946.5, 258, 849), "brow outside": ("F", 35, 942, 222, 851),
    "side of the forehead": ("F", 27, 974, 346, 407), "cheekbone": ("F", 36, 925, 294, 337), "cheek": ("F", 27, 911, 307, 706),
    "side of the chin": ("F", 9, 884, 328, 904), "before the ear": ("S", -47, 927, 309, 354), "behind the ear": ("S", -8, 930, 381, 434),
    "corner of the jaw": ("S", -38, 893, 343, 358), "jaw": ("S", -62, 878, 342, 362), "front of the jaw": ("S", -78, 870, 341, 346),
    "side of the neck": ("S", -12, 870, 130, 188), "side of the skull": ("S", -14, 972, 364, 437)}
EYE = [n for n in PLACES if n.startswith("eye ")]
BROW = ("brow inside", "brow", "brow outside")


def edges_of(faces):
    of = {}
    for k, f in enumerate(faces):
        for i in range(len(f)):
            of.setdefault(key(f[i - 1], f[i]), []).append(k)
    return of


def around(faces):
    near = {}
    for f in faces:
        for i in range(len(f)):
            near.setdefault(f[i], set()).update((f[i - 1], f[(i + 1) % len(f)]))
    return near


def borders(faces):
    """The open edges, as loops."""
    of, after, out = edges_of(faces), {}, []
    for f in faces:
        for i in range(len(f)):
            if len(of[key(f[i - 1], f[i])]) == 1:
                after[f[i - 1]] = f[i]
    while after:
        start, i = next(iter(after.items()))
        del after[start]
        loop = [start]
        while i != start and i in after:
            loop.append(i)
            i = after.pop(i)
        out.append(loop + ([i] if i != start else []))
    return out


def joined(faces, wall, point):
    """The faces that hang together with a point, not going over the wall."""
    of = edges_of(faces)
    got = {next(k for k, f in enumerate(faces) if point in f)}
    todo = list(got)
    while todo:
        f = faces[todo.pop()]
        new = {k for i in range(len(f)) if key(f[i - 1], f[i]) not in wall for k in of[key(f[i - 1], f[i])]} - got
        got |= new
        todo += new
    return [faces[k] for k in sorted(got)]


def strips(faces):
    """The edges of every strip of quads."""
    of, seen, out = edges_of(faces), set(), []

    def go(e, k, first):
        way = []
        while len(faces[k]) == 4:
            e2 = key(*[i for i in faces[k] if i not in e])
            if e2 == first:
                return way, True
            way.append(e2)
            on = [n for n in of[e2] if n != k]
            if not on:
                break
            e, k = e2, on[0]
        return way, False
    for e in of:
        if e not in seen:
            way, ring = go(e, of[e][0], e)
            if not ring and len(of[e]) == 2:
                way = go(e, of[e][1], e)[0][::-1] + [e] + way
            else:
                way = [e] + way
            way = list(dict.fromkeys(way))
            seen |= set(way)
            out.append(way)
    return out


def surface(p, faces):
    """The outer skin of the head: without mouth, inside of the eye and ear. Gives the faces, the edges at the neck that the chest
    keeps, all of those, and an edge of the strips that must stay: the lids and the lip, for every volume has a ring that draws it."""
    half = [f for f in faces if p[f][:, 0].min() > -.0014]
    m = Mesh(p, [f for f in half if len(f) == 4])
    r, loops = C.region(m)
    neck = {key(a, b) for a, b in zip(loops["neck"], loops["neck"][1:])}
    kept = {e for s in C.chosen(r, C.strips(r, loops), LIMBS["chest"]) for e in s["edges"] if e in neck}
    crown = max(m.near, key=lambda i: p[i][2])
    head = joined(half, neck, crown)
    m = Mesh(p, [f for f in head if len(f) == 4])
    drop, guard = set(), {key(*LIP)}
    for s in C.strips(m, {}):
        mid = np.array([p[list(e)].mean(0) for e in s["edges"]])
        ring = s["ends"][0] == "arm ring"
        # rings: behind the edge of the lids (20 quads; the two of 24 outside stay), inside the root of the ear
        if ring and (mid[:, 0].max() > .0466 if mid[:, 0].min() > .03 else len(s["faces"]) == 20) or key(*LIPS) in s["edges"]:
            drop |= {tuple(m.faces[k]) for k in s["faces"]}
        elif ring and mid[:, 0].max() < .03 and mid[:, 0].max() > .0282:
            guard.add(s["edges"][0])
    return joined([f for f in head if tuple(f) not in drop], neck, crown), kept, neck, guard


def wanted(c, d):
    """The length an edge should have at a place."""
    x, y, z = c * 1000
    fine = max(np.exp(-.5 * ((x - a) / w) ** 2 - .5 * ((z - b) / h) ** 2) for a, b, w, h in d["fine"]) if y < -55 else 0
    if y < -45 or z < 935 and y < -30:
        return d["face"] + (d["feature"] - d["face"]) * fine
    return d["skull"] if z > 880 else d["neck"]


def flow(d):
    """Quads of our count, by the points of the reference that became one."""
    p, all_faces = real_body("female")
    p = p / p[:, 2].max()
    faces, kept, neck, guard = surface(p, all_faces)
    middle = lambda i: abs(p[i][0]) < .0008
    whole = lambda fs: len({i for f in fs for i in f}) - len(edges_of(fs)) + len(fs)
    kind = whole(faces)
    at = {i: p[i].copy() for f in faces for i in f}
    groups = {i: [i] for i in at}

    def close(strip):
        parent = {}

        def root(i):
            while parent.get(i, i) != i:
                i = parent[i]
            return i
        for a, b in strip:
            a, b = root(a), root(b)
            if a != b:
                a, b = (b, a) if middle(b) and not middle(a) else (a, b)
                parent[b] = a
        new = []
        for f in faces:
            q = [root(i) for i in f]
            q = [i for n, i in enumerate(q) if i != q[n - 1]]
            if len(q) > 2:
                if len(set(q)) < len(q):
                    return None
                new.append(q)
        near, of = around(new), edges_of(new)
        rim = {i for e, k in of.items() if len(k) == 1 for i in e}
        one = {}
        for i in at:
            one.setdefault(root(i), []).append(i)
        if (max(map(len, of.values())) > 2 or whole(new) != kind or len({tuple(sorted(f)) for f in new}) < len(new)
                or any(len(n) < 3 for i, n in near.items() if i not in rim) or max(map(len, near.values())) > 6
                or any(middle(i) and np.ptp([at[j][0] for j in g]) > .02 for i, g in one.items())):
            return None
        for loop in borders(new):
            x = np.mean([at[i][0] for i in loop])
            if len(loop) < (10 if .014 < x < .028 else 8):
                return None
        return new, one, root

    base = {key(a, b) for a, b in edges_of(faces) if key(a, b) in neck}
    while len(faces) > d["quads"] or base - kept:
        cost = []
        for s in strips(faces):
            if not (kept | guard) & set(s):
                far = np.array([np.linalg.norm(at[a] - at[b]) / wanted((at[a] + at[b]) / 2, d) for a, b in s])
                # the columns that the chest closed go first
                cost.append((np.sqrt((far ** 2).mean()) + .175 * far.max() - 99 * bool(base & set(s)), s))
        for _, s in sorted(cost, key=lambda c: c[0]):
            done = close(s)
            if done:
                break
        else:
            sys.exit(f"no strip of the head can be closed any more: {len(faces)} quads")
        faces, one, root = done
        kept, base, guard = ({key(root(a), root(b)) for a, b in e if root(a) != root(b)} for e in (kept, base, guard))
        for r, g in one.items():
            groups[r] = [j for i in g for j in groups[i]]
            line = [j for j in groups[r] if middle(j)]
            at[r] = p[line].mean(0) if line else p[groups[r]].mean(0)
            for i in g:
                if i != r:
                    del at[i], groups[i]
    ids = {i: n for n, i in enumerate(sorted(at))}
    return [[ids[i] for i in f] for f in faces], [groups[i] for i in sorted(at)]


def look(tree, kind, a, b):
    """A place on the skin."""
    a, b = a / 1000, b / 1000
    if kind == "M":
        return np.array(tree.find_nearest(Vector((0, a, b)))[0]) * [0, 1, 1]
    start, way = ((a, -5, b), (0, 1, 0)) if kind == "F" else ((5, a, b), (-1, 0, 0))
    return np.array(tree.ray_cast(Vector(start), Vector(way))[0])


def warp(a, b, soft=1e-5):
    """The smoothest move of space that takes the places a to b, the same on both sides."""
    side = a[:, 0] > 1e-4
    a, b = np.r_[a, a[side] * [-1, 1, 1]], np.r_[b, b[side] * [-1, 1, 1]]
    n, one = len(a), np.c_[np.ones(len(a)), a]
    m = np.block([[np.linalg.norm(a[:, None] - a[None], axis=2) + soft * np.eye(n), one], [one.T, np.zeros((4, 4))]])
    w = np.linalg.solve(m, np.r_[b, np.zeros((4, 3))])
    return lambda q: np.linalg.norm(q[:, None] - a[None], axis=2) @ w[:n] + np.c_[np.ones(len(q)), q] @ w[n:]


def style_mesh(name):
    path, parts, tall = STYLES[name]
    with bpy.data.libraries.load(os.path.join(HERE, "..", path)) as (here, to):
        to.objects = [n for n in here.objects if n in parts]
    p, faces = [], []
    for ob in to.objects:
        n = len(p)
        p += [list(ob.matrix_basis @ v.co) for v in ob.data.vertices]
        faces += [[n + i for i in f.vertices] for f in ob.data.polygons]
    return np.array(p) / tall, faces


def marks():
    """The places on orc and goblin, kept in head.json so that building a piece does not read the characters."""
    out = {}
    for n, name in enumerate(STYLES):
        p, _ = style_mesh(name)
        out[name] = {k: np.round(p[v[3 + n]] * ([0, 1, 1] if v[0] == "M" else [1, 1, 1]), 5).tolist() for k, v in PLACES.items()}
    with open(MARKS, "w") as f:
        json.dump(out, f, indent=1)
    print("MARKS", {k: len(v) for k, v in out.items()})


def on_line(line, n):
    """n points evenly along a line."""
    far = np.r_[0, np.cumsum(np.linalg.norm(np.diff(line, axis=0), axis=1))]
    return np.array([np.interp(np.linspace(0, far[-1], n), far, line[:, c]) for c in range(3)]).T


class Head:
    """The loops on the skin of a man or a woman."""

    def __init__(self, sex):
        d = LIMBS["head"]
        self.faces, groups = flow(d)
        ref, _ = real_body("female")
        skin, skin_faces = real_body(sex)
        ref, skin = ref / ref[:, 2].max(), skin / skin[:, 2].max()
        self.tree, tree = tree_of(skin, skin_faces), tree_of(ref, real_body("female")[1])
        self.middle = np.array([any(abs(ref[i][0]) < .0008 for i in g) for g in groups])
        self.near = around(self.faces)
        # the places, by the point of the reference that is there: it has the same number on man and woman
        spots = np.array([look(tree, *v[:3]) for v in PLACES.values()])
        points = [int(np.argmin(np.linalg.norm(ref - s, axis=1) + (ref[:, 0] < -.001))) for s in spots]
        self.spots = skin[points] * np.where(spots[:, :1] < 1e-4, [[0, 1, 1]], [[1, 1, 1]])
        line = [[i for i in g if abs(ref[i][0]) < .0008] or g for g in groups]
        at = np.array([skin[g].mean(0) for g in line])
        size = np.array([ref[g].mean(0) for g in line])
        # the first border runs down the middle line too: only its two open parts count, from the middle to the middle
        main, eye, ear = sorted(borders(self.faces), key=lambda b: (len(b) < 12, size[b][:, 0].mean()))
        side = [n for n, (a, b) in enumerate(zip(main, main[1:] + main[:1])) if not (self.middle[a] and self.middle[b])]
        cut = next(n for n in side if (n - 1) % len(main) not in side)
        parts = [[]]
        for n in (np.arange(len(main)) + cut) % len(main):
            if n in side:
                parts[-1].append(main[n])
                if self.middle[main[(n + 1) % len(main)]]:
                    parts[-1].append(main[(n + 1) % len(main)])
                    parts.append([])
        parts = sorted((q for q in parts if q), key=lambda q: size[q][:, 2].mean())
        if len(parts) != 2:
            sys.exit(f"{len(parts)} openings on the middle line: neck and mouth needed")
        self.rims = dict(neck=parts[0] if size[parts[0][0]][1] < 0 else parts[0][::-1], lips=parts[1], eye=eye, ear=ear)
        self.held = {i for b in self.rims.values() for i in b}
        skull = (size[:, 2] > .95) | (size[:, 1] > -.035) | (size[:, 2] < .865)
        at = self.lay(at, 4, range(len(at)), .35)
        at = self.lay(at, 20, np.where(skull)[0], .35)
        self.at = self.brow(at)

    def onto(self, tree, p, i):
        return np.array(tree.find_nearest(Vector(p))[0]) * ([0, 1, 1] if self.middle[i] else [1, 1, 1])

    def lay(self, at, times, which, share, tree=None):
        """Evens the points out on a skin; those of the openings stay where they are."""
        at = at.copy()
        for i in range(len(at)):
            if i not in self.held or self.middle[i]:
                at[i] = self.onto(tree or self.tree, at[i], i)
        for _ in range(times):
            old = at.copy()
            for i in set(which) - self.held:
                beside = [j for j in self.near[i] if self.middle[j] or not self.middle[i]]
                at[i] = self.onto(tree or self.tree, (1 - share) * old[i] + share * old[beside].mean(0), i)
        return at

    def brow(self, at):
        """A line of edges lies on the edge of the brow; what is round it makes room."""
        eye = set(self.rims["eye"])
        self.lids = {j for i in eye for j in self.near[i]} - eye
        line = on_line(self.spots[[list(PLACES).index(n) for n in BROW]], 25)
        off = np.array([np.linalg.norm(line - q, axis=1).min() for q in at])
        first, last = (min(set(range(len(at))) - eye - self.lids, key=lambda i: np.linalg.norm(at[i] - q)) for q in (line[0], line[-1]))
        far, back, todo = {first: 0}, {}, {first}
        while todo:
            i = min(todo, key=far.get)
            todo.remove(i)
            for j in self.near[i] - eye - self.lids:
                step = far[i] + np.linalg.norm(at[i] - at[j]) + 4 * off[j]
                if step < far.get(j, 9):
                    far[j], back[j] = step, i
                    todo.add(j)
        way = [last]
        while way[-1] != first:
            way.append(back[way[-1]])
        self.brows = way[::-1]
        for i, q in zip(self.brows, on_line(line, len(way))):
            at[i] = self.onto(self.tree, q, i)
        beside = {j for i in self.brows for j in self.near[i]} - self.lids
        held, self.held = self.held, self.held | set(self.brows)
        at = self.lay(at, 6, beside | {k for j in beside for k in self.near[j]} - self.lids, .4)
        self.held = held
        return at

    def styled(self, d):
        """The person taken part of the way to orc and goblin, and the forms of [head.<sex>] on it."""
        with open(MARKS) as f:
            marks = json.load(f)
        names, a = list(PLACES), self.spots
        b = a.copy()
        for name, share in d["style"].items():
            s = np.array([marks[name][n] for n in names])
            s *= np.sqrt(((a - a.mean(0)) ** 2).sum() / ((s - s.mean(0)) ** 2).sum())
            s[:, 1:] += (a - s)[:, 1:].mean(0)
            b += share * (s - a)
        eye = [names.index(n) for n in EYE]
        b[eye] = b[eye].mean(0) + (b[eye] - b[eye].mean(0)) * d["eye"]
        low = (a[:, 2] < .862) | (a[:, 1] > 0) & (a[:, 2] < .9)
        b[low] = a[low]
        for name, *move in d["moves"]:
            b[names.index(name)] += np.array(move) / 1000
        self.styled_places = dict(zip(names, b.tolist()))
        at = warp(a, b)(self.at)
        at[self.middle, 0] = 0
        return at


def patched(at, faces, rim):
    """Six quads over the opening of the ear, which has ten points: the ear is a piece of its own that sits on them."""
    n, best = len(at), None
    if len(rim) != 10:
        sys.exit(f"the opening of the ear has {len(rim)} points: 10 needed")
    for turn in range(10):
        r = rim[turn:] + rim[:turn]
        a = (at[r[1]] + at[r[7]] + at[r[9]] + (at[r[2]] + at[r[6]]) / 2) / 4
        b = (at[r[2]] + at[r[6]] + at[r[4]] + (at[r[1]] + at[r[7]]) / 2) / 4
        new = [[r[0], r[1], n, r[9]], [r[1], r[2], n + 1, n], [r[2], r[3], r[4], n + 1], [r[9], n, r[7], r[8]], [n, n + 1, r[6], r[7]], [n + 1, r[4], r[5], r[6]]]
        p = np.r_[at, [a, b]]
        bad = sum(quality(p, new)[1])
        if best is None or bad < best[0]:
            best = bad, p, new
    return best[1], faces + best[2]


def lips_shut(at, rim):
    """Upper and lower lip meet on one line. Gives the two rows of points, from the middle to the corner."""
    corner = max(range(len(rim)), key=lambda n: at[rim[n]][0])
    rows = sorted((rim[:corner + 1], rim[corner:][::-1]), key=lambda r: -at[r[0]][2])
    line = np.mean([on_line(at[r], 9) for r in rows], 0)
    for r in rows:
        for i, q in zip(r, on_line(line, len(r))):
            at[i] = q
    return rows


def head(sex):
    """Points, quads, zones, the named lines of points (the neck from front to back), and the places of PLACES on the finished form."""
    h, d = Head(sex), LIMBS["head"][sex]
    at = h.styled(d)
    lips = lips_shut(at, h.rims["lips"])
    lids_apart(at, h)
    zone = ["head"] * len(h.faces)
    count = len(h.faces)
    at, faces = patched(at, h.faces, h.rims["ear"])
    zone += ["ear"] * (len(faces) - count)
    ring = set(h.rims["eye"])
    zone = ["lids" if set(f) & ring else "lips" if set(f) & {i for r in lips for i in r} else "neck" if at[f][:, 2].mean() < .862 else z for f, z in zip(faces, zone)]
    return at, outwards(at, faces), zone, dict(neck=h.rims["neck"], eye=h.rims["eye"], lids=sorted(h.lids), brow=h.brows, lips=lips), h.styled_places


def lids_apart(at, h, least=.0022):
    """The lid keeps a width all round the opening, seen from the front: without it the upper lid folds over itself."""
    eye = h.rims["eye"]
    c = at[eye].mean(0)
    for i in h.lids:
        for j in h.near[i] & set(eye):
            way = (at[j] - c) * [1, 0, 1]
            way /= np.linalg.norm(way)
            lack = least - (at[i] - at[j]) @ way
            if lack > 0:
                at[i] += way * lack


def report(at, faces, zone, name):
    twist, aspect = quality(at, faces)
    near, of = around(faces), edges_of(faces)
    rim = {i for e, k in of.items() if len(k) == 1 for i in e}
    print(f"HEAD {name}: {2 * len(faces)} quads in the whole, twist {twist.max():.0f}°, {(twist > 35).sum()} over 35° in the half, aspect {aspect.max():.1f}, "
          f"more than two faces on an edge: {sum(len(k) > 2 for k in of.values())}, poles of six: {sum(len(n) > 5 for n in near.values())}, "
          f"poles of 3 and 5 in the half: {sum(len(n) in (3, 5) for i, n in near.items() if i not in rim)}")
    for k in np.where(twist > 35)[0]:
        print(f"   {zone[k]} {twist[k]:.0f}° at", np.round(at[faces[k]].mean(0), 3))


def main():
    args = sys.argv[sys.argv.index("--") + 1:]
    if args[0] == "marks":
        return marks()
    if args[0] == "fit":
        h, out = Head("female"), {}
        with open(MARKS) as f:
            places = json.load(f)
        for name in STYLES:
            p, faces = style_mesh(name)
            tree = tree_of(np.r_[p, p * [-1, 1, 1]], faces + [[len(p) + i for i in f[::-1]] for f in faces])
            at = warp(h.spots, np.array(list(places[name].values())))(h.at)
            h.held |= set(h.brows)
            at = h.lay(at, 3, range(len(at)), .25, tree)
            lips_shut(at, h.rims["lips"])
            lids_apart(at, h)
            at, all_faces = patched(at, h.faces, h.rims["ear"])
            out[name] = dict(points=at.tolist(), faces=outwards(at, all_faces), eye=h.rims["eye"])
            report(at, all_faces, ["head"] * len(all_faces), name)
        with open(args[1], "w") as f:
            json.dump(out, f)
        return
    sex, out = args[:2]
    at, faces, zone, more, places = head(sex)
    report(at, faces, zone, sex)
    data = dict(points=at.tolist(), faces=faces, zone=zone, **more)
    if len(args) > 2:
        with open(args[2]) as f:
            body = json.load(f)
        low = body["neck"]
        if len(low) != len(more["neck"]):
            raise SystemExit(print(f"the neck has {len(more['neck'])} points and the chest {len(low)}, as many needed") or 1)
        low = low if body["points"][low[0]][1] < 0 else low[::-1]
        n = len(body["points"])
        name = {i: j for i, j in zip(more["neck"], low)}
        gap = max(np.linalg.norm(at[i] - body["points"][j]) for i, j in name.items())
        rest = [i for i in range(len(at)) if i not in name]
        name |= {i: n + k for k, i in enumerate(rest)}
        data = dict(points=body["points"] + at[rest].tolist(), faces=body["faces"] + [[name[i] for i in f] for f in faces], zone=body["zone"] + zone,
                    below=n, **{k: [[name[i] for i in r] for r in v] if k == "lips" else [name[i] for i in v] for k, v in more.items()})
        print(f"   on the chest: {len(low)} points, moved {gap * 1000:.1f} thousandths at most")
    with open(out, "w") as f:
        json.dump(data | dict(places=places), f)


if __name__ == "__main__":
    main()
