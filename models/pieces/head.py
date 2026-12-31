"""Neck and head as a piece, on the ring that the chest leaves at the base of the neck. No character is touched.

    python3 pieces/pieces.py job head marks [out.json]      # reads the style off goblin and orc again: head.json
    python3 pieces/pieces.py job head fit <out.json>        # the same loops on the orc and on the goblin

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
import head_bend
from body import real_body, tree_of
from chest import Mesh
from fit import outwards
from flow import reduced
from limb import LIMBS
from mesh import around, borders, edges_of, key, memo, quality, warp
from piece import Piece
from skin import harmonic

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
JAW = ("chin", "front of the jaw", "jaw", "corner of the jaw")      # and from there up to the lobe of the ear
AXIS = -.010                        # depth of the middle of the neck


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
    base = {e for e in edges_of(faces) if e in neck}              # the columns that the chest closed go first
    return reduced(p, faces, d["quads"], lambda c: wanted(c, d), lambda c: 10 if .014 < c[0] < .028 else 8,
                   lambda i: abs(p[i][0]) < .0008, kept, guard, base)


def look(tree, kind, a, b):
    """A place on the skin."""
    a, b = a / 1000, b / 1000
    if kind == "M":
        return np.array(tree.find_nearest(Vector((0, a, b)))[0]) * [0, 1, 1]
    start, way = ((a, -5, b), (0, 1, 0)) if kind == "F" else ((5, a, b), (-1, 0, 0))
    return np.array(tree.ray_cast(Vector(start), Vector(way))[0])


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


def marks(out=MARKS):
    """The places on orc and goblin, kept in head.json so that building a piece does not read the characters."""
    found = {}
    for n, name in enumerate(STYLES):
        p, _ = style_mesh(name)
        found[name] = {k: np.round(p[v[3 + n]] * ([0, 1, 1] if v[0] == "M" else [1, 1, 1]), 5).tolist() for k, v in PLACES.items()}
    with open(out, "w") as f:
        json.dump(found, f, indent=1)
    print("MARKS", {k: len(v) for k, v in found.items()})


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
        self.ref_spots = ref[points]
        self.spots = skin[points] * np.where(spots[:, :1] < 1e-4, [[0, 1, 1]], [[1, 1, 1]])
        line = [[i for i in g if abs(ref[i][0]) < .0008] or g for g in groups]
        at = np.array([skin[g].mean(0) for g in line])
        size = self.plan = np.array([ref[g].mean(0) for g in line])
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
        self.at = self.jaw(self.brow(at))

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

    def path(self, at, line, first, last, shut):
        """The way over the edges from one point to another that stays nearest to a line, not over the points of `shut`."""
        off = np.array([np.linalg.norm(line - q, axis=1).min() for q in at])
        far, back, todo = {first: 0}, {}, {first}
        while todo:
            i = min(todo, key=far.get)
            todo.remove(i)
            for j in self.near[i] - shut:
                step = far[i] + np.linalg.norm(at[i] - at[j]) + 4 * off[j]
                if step < far.get(j, 9):
                    far[j], back[j] = step, i
                    todo.add(j)
        way = [last]
        while way[-1] != first:
            way.append(back[way[-1]])
        return way[::-1]

    def drawn(self, at, way, places, shut, rings=2, times=6):
        """The points of a way laid on their places; what is round it makes room."""
        for i, q in zip(way, places):
            if i not in self.held:
                at[i] = self.onto(self.tree, q, i)
        round_it = set(way)
        for _ in range(rings):
            round_it |= {j for i in round_it for j in self.near[i]} - shut
        held, self.held = self.held, self.held | set(way)
        at = self.lay(at, times, round_it, .4)
        self.held = held
        return at

    def brow(self, at):
        """A line of edges lies on the edge of the brow."""
        eye = set(self.rims["eye"])
        self.lids = {j for i in eye for j in self.near[i]} - eye
        shut = eye | self.lids
        line = on_line(self.spots[[list(PLACES).index(n) for n in BROW]], 25)
        first, last = (min(set(range(len(at))) - shut, key=lambda i: np.linalg.norm(at[i] - q)) for q in (line[0], line[-1]))
        self.brows = self.path(at, line, first, last, shut)
        return self.drawn(at, self.brows, on_line(line, len(self.brows)), self.lids)

    def straight(self, a, b):
        """The point after a and b on their loop of edges: across a point of four edges, none where the loop ends."""
        if self.middle[b] or len(self.near[b]) != 4:
            return None
        sides = {i for f in self.faces if a in f and b in f for i in f}
        return next(iter(self.near[b] - sides), None)

    def jaw(self, at):
        """A loop of edges lies on the edge of the jaw: from the chin straight along its row, one turn at the corner of the jaw, and
        straight up to the lobe of the ear. A line that turns more often cuts across the rows and leaves points like stars."""
        lobe = min(self.rims["ear"], key=lambda i: self.plan[i][2])
        names = [list(PLACES).index(n) for n in JAW]
        plan, line = np.r_[self.ref_spots[names], self.plan[[lobe]]], np.r_[self.spots[names], at[[lobe]]]
        shut = set(self.brows) | self.lids | set(self.rims["neck"]) | set(self.rims["lips"])
        ways = []
        for first in np.where(self.middle & (self.plan[:, 1] < -.07) & (self.plan[:, 2] < .884))[0]:
            for second in self.near[first]:
                row = [int(first), second]
                while not self.middle[second] and row[-1] is not None and row[-1] not in shut:
                    if len(row) > 3:
                        ways += [w for up in self.near[row[-1]] - set(row) for w in self.climbs(row, up, lobe, shut)]
                    row.append(self.straight(*row[-2:]))
        if not ways:
            sys.exit("no loop goes from the chin to the ear with one turn")
        # the one that has to move least; on the reference of the flow, so that man and woman get the same (S7)
        self.jaws = min(ways, key=lambda w: np.linalg.norm(self.plan[w] - on_line(plan, len(w)), axis=1).max())
        mouth = set(np.where((self.plan[:, 1] < -.07) & (self.plan[:, 2] > .882))[0]) - set(self.jaws)
        return self.drawn(at, self.jaws, on_line(line, len(self.jaws)), shut | mouth, 4, 25)

    def climbs(self, row, up, lobe, shut):
        """The ways that leave a row at its last point and go straight up to the lobe; the last step may leave from a pole."""
        way = row + [up]
        while way[-1] is not None and way[-1] not in shut and len(way) < 20:
            if lobe in self.near[way[-1]]:
                return [way + [lobe]]
            nearly = sorted(self.near[way[-1]] & self.near[lobe] - set(way))
            if len(self.near[way[-1]]) != 4 and nearly:
                return [way + [i, lobe] for i in nearly]
            way.append(self.straight(*way[-2:]))
        return []

    def tucked(self, at, d):
        """The neck goes in under the jaw and behind it: whole on the first row under the line, nothing at the chest and on the skull."""
        jaw, rim = set(self.jaws), set(self.rims["neck"])
        under, todo = set(rim), list(rim)
        jaw |= set(self.rims["ear"])                              # the ear is made for that ring: it stays
        ceiling = at[self.jaws[-1]][2] + .006                     # behind the ear the neck ends a little over the lobe
        while todo:
            for j in self.near[todo.pop()] - jaw - under:
                if at[j][2] < ceiling:
                    under.add(j)
                    todo.append(j)
        chin = {i for i in under if at[i][1] < at[self.jaws[0]][1] + .022}          # the underside of the chin stays
        row = {j for i in self.jaws[:-1] for j in self.near[i]} & under - rim - chin
        still = {i: 0. for i in range(len(at)) if i not in under or i in rim | chin}
        share = harmonic(at, self.faces, still | {i: 1. for i in row})
        climb = [i for i in self.jaws[1:-1] if at[i][1] > self.styled_places["corner of the jaw"][1] - .008]
        hollow = {j for i in climb for j in self.near[i]} & row      # between the corner of the jaw and the lobe: the deepest place
        way = (at - [0, AXIS, 0]) * [1, 1, 0]
        way /= np.maximum(np.linalg.norm(way, axis=1), 1e-9)[:, None]
        at = at - way * [1, .5, 0] * (share * d["tuck"] / 1000)[:, None]
        for _ in range(4):                                       # the row that went in leaves facets: evened out, the edge of the jaw stays
            old = at.copy()
            for i in under - rim - chin - hollow:
                beside = [j for j in self.near[i] if self.middle[j] or not self.middle[i]]
                at[i] = .6 * old[i] + .4 * old[beside].mean(0)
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
        at = self.tucked(warp(a, b)(self.at), d)
        at[self.middle, 0] = 0
        return at


def patched(at, faces, rim, plan):
    """Six quads over the opening of the ear, which has ten points: the ear is a piece of its own that sits on them.

    plan: the points on the reference of the flow, where the turn is chosen, so that every head gets the same quads (S7)."""
    n, best = len(at), None
    if len(rim) != 10:
        sys.exit(f"the opening of the ear has {len(rim)} points: 10 needed")
    for turn in range(10):
        r = rim[turn:] + rim[:turn]
        inside = lambda p: [(p[r[1]] + p[r[7]] + p[r[9]] + (p[r[2]] + p[r[6]]) / 2) / 4, (p[r[2]] + p[r[6]] + p[r[4]] + (p[r[1]] + p[r[7]]) / 2) / 4]
        new = [[r[0], r[1], n, r[9]], [r[1], r[2], n + 1, n], [r[2], r[3], r[4], n + 1], [r[9], n, r[7], r[8]], [n, n + 1, r[6], r[7]], [n + 1, r[4], r[5], r[6]]]
        bad = sum(quality(np.r_[plan, inside(plan)], new)[1])
        if best is None or bad < best[0]:
            best = bad, np.r_[at, inside(at)], new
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


def alone(sex):
    """Points, quads, zones, the named lines of points (the neck from front to back), and the places of PLACES on the finished form."""
    h, d = Head(sex), LIMBS["head"][sex]
    at = h.styled(d)
    lips = lips_shut(at, h.rims["lips"])
    lids_apart(at, h)
    zone = ["head"] * len(h.faces)
    count = len(h.faces)
    at, faces = patched(at, h.faces, h.rims["ear"], h.plan)
    zone += ["ear"] * (len(faces) - count)
    ring = set(h.rims["eye"])
    zone = ["lids" if set(f) & ring else "lips" if set(f) & {i for r in lips for i in r} else "neck" if max(f) < len(h.plan) and h.plan[f][:, 2].mean() < .862 else z for f, z in zip(faces, zone)]
    lines = dict(neck=h.rims["neck"], eye=h.rims["eye"], ear=h.rims["ear"], lids=sorted(h.lids), brow=h.brows, jaw=h.jaws, lips=lips)
    return at, outwards(at, faces), zone, lines, h.styled_places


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


def fit_job(out):
    """The same loops, laid on the orc and on the goblin (rule P37)."""
    h, result = Head("female"), {}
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
        at, all_faces = patched(at, h.faces, h.rims["ear"], h.plan)
        result[name] = dict(points=at.tolist(), faces=outwards(at, all_faces), eye=h.rims["eye"])
        report(at, all_faces, ["head"] * len(all_faces), name)
    with open(out, "w") as f:
        json.dump(result, f)


@memo
def build(sex):
    """The head on the neck of the chest, with everything below."""
    at, faces, zone, more, places = alone(sex)
    body = C.build(sex)
    low = body.ports["neck"]
    if len(low) != len(more["neck"]):
        sys.exit(f"the neck has {len(more['neck'])} points and the chest {len(low)}, as many needed")
    low = low if body.points[low[0]][1] < 0 else low[::-1]
    n = len(body.points)
    name = {i: j for i, j in zip(more["neck"], low)}
    rest = [i for i in range(len(at)) if i not in name]
    name |= {i: n + k for k, i in enumerate(rest)}
    renamed = lambda ids: [name[i] for i in ids]
    upper, lower = (renamed(r) for r in more["lips"])
    ports = body.ports | dict(neck=renamed(more["neck"]), eye=renamed(more["eye"]),
                              mouth=upper + lower[::-1][1:])     # both lips end at the corner
    lines = dict(brow=renamed(more["brow"]), lids=renamed(more["lids"]), ear=renamed(more["ear"]))
    lines["jaw"] = renamed(more["jaw"])
    lines |= {"upper lip": upper, "lower lip": lower}
    data = dict(below=n, neck=ports["neck"], places=places, lips=[upper, lower], brow=lines["brow"], eye=ports["eye"])
    return Piece("head", sex, np.r_[body.points, at[rest]], body.faces + [renamed(f) for f in faces], body.zone + zone,
                 body.owner + ["head"] * len(rest), ports, lines, places, data)


def poses(piece):
    """The neck turned and the face moved."""
    return head_bend.poses(dict(piece.data, points=piece.points, faces=piece.faces, zone=piece.zone))


JOBS = {"marks": marks, "fit": fit_job}
