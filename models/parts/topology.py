"""Topology of a game mesh: what an engine, a rig or a weld would trip over, and where. It reads the file and never saves it.

    blender -b --factory-startup --python-exit-code 1 --python parts/topology.py -- <character> [part ...] [--file other.blend] [--picture out.png] [--all]

It checks the half body that is stored, as if mirrored at x = 0. No part named = the parts of the skin; extras (features, hair, gear) only by name. Method: docs/methods/parts.md, body.md B12.
Folded quads and crossings are not here: `parts.py check` has them. Exit code 1 when there is an error.
"""
import argparse
import math
import os
import subprocess
import sys
import tempfile
import types

import bpy
import numpy as np
from mathutils import Vector
from mathutils.kdtree import KDTree

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from bend import section, unit

# [p] = a proposal: our value, no source. Lengths in metres, angles in degrees.
LIMITS = dict(
    weld=2e-5,          # points of two objects closer than this are one, as in measure.py
    zero=1e-6,          # a point closer to x = 0 than this is on the mirror plane
    hair=1e-3,          # a point off the plane by less than this was meant to be on it
    duplicate=1e-4,     # [p] two points of one object closer than this
    near=5e-3,          # [p] an open edge this close to another part's open edge is a border that does not weld
    triangles=.15,      # [p] most share of triangle faces in a part
    zone=1.0,           # limb radii along the limb, on each side of a knee or elbow
    reach=2.0,          # [p] limb radii around the axis that still belong to that joint
    aspect=6.0,         # [p] long side of a quad over its short side
    quality=.2,         # [p] triangle quality, 1 = equilateral, 0 = a line
    corner=20.0,        # [p] smallest corner of a face
    warp=35.0,          # [p] angle between the two triangles of a quad
    density=5.0,        # [p] area of a face over the area of its neighbour
    opening=8,          # [p] a full ring of at least this many open edges in the head is an eye or a mouth, not a hole
    insert=.2,          # [p] a loose piece with fewer faces than this share of the largest is an insert (eyeball, spike):
)                       #     nothing bends there, so its poles and tips are not defects (parts.md P7)

# name: level, title, colour in the picture
CHECKS = {
    "sides":     ("error",   "more than 4 sides",             (1.0, 0.0, 1.0)),
    "pole6":     ("error",   "pole of 6+, not a merged hinge", (1.0, 0.0, 0.0)),
    "crotch":    ("warning", "pole of 6 between two toes or fingers", (0.8, 0.35, 0.35)),   # topology.md T10
    "open":      ("error",   "open edge",                     (1.0, 0.25, 0.0)),
    "opening":   ("warning", "opening of the head",           (0.6, 0.0, 0.35)),
    "shared":    ("error",   "edge with 3+ faces",            (0.5, 0.0, 0.0)),
    "border":    ("error",   "border that does not weld",     (0.0, 0.2, 1.0)),
    "duplicate": ("error",   "duplicate points",              (0.55, 0.0, 0.85)),
    "mirror":    ("error",   "point off the mirror by a hair", (0.0, 0.85, 1.0)),
    "loose":     ("error",   "loose point",                   (0.0, 0.0, 0.0)),
    "area":      ("error",   "face with no area",             (0.35, 0.2, 0.0)),
    "inward":    ("error",   "face turned inwards",           (0.0, 0.45, 0.0)),
    "joint":     ("warning", "pole of 3 or 5 in a joint",     (1.0, 0.55, 0.0)),
    "sliver":    ("warning", "sliver triangle",               (1.0, 0.3, 0.55)),
    "corner":    ("warning", "sharp corner",                  (0.75, 0.45, 0.2)),
    "aspect":    ("warning", "quad far from square",          (1.0, 0.9, 0.0)),
    "warp":      ("warning", "quad not flat",                 (0.1, 0.75, 0.35)),
    "density":   ("warning", "neighbours of uneven size",     (0.35, 0.65, 1.0)),
    "triangles": ("warning", "too many triangles",            (0.6, 0.6, 0.6)),
}
SKIN = ("torso", "arm", "hand", "leg", "foot", "head")
FOLDS = {"arm": (0, -1, 0), "leg": (0, 1, 0)}


def load_measure():
    """measure.py runs when imported; its last line is left out, as hinge.py does."""
    path = os.path.join(HERE, "measure.py")
    with open(path, encoding="utf-8") as fh:
        source = fh.read().replace("\nmain()\n", "\n")
    module = types.ModuleType("measure")
    module.__file__ = path
    exec(compile(source, path, "exec"), module.__dict__)
    return module


measure = load_measure()


class Half:
    """The half body as one mesh. Points of different objects weld; points of one object never do, so its seams stay open."""

    def __init__(self):
        self.points, self.at, self.mirrored = [], [], []      # per point: place, (object, index), object has a mirror
        self.faces, self.place, self.part = [], [], []        # per face: point numbers, (object, index), part
        self.twins, self.of_object = [], []                   # duplicate pairs, and which objects use each point


def join(pieces):
    """pieces: (object name, points, faces, part of each face, mirrored)."""
    half = Half()
    for name, points, faces, parts, mirrored in pieces:
        points = [tuple(float(c) for c in p) for p in points]
        near = KDTree(len(half.points))
        for i, p in enumerate(half.points):
            near.insert(p, i)
        near.balance()
        own = KDTree(len(points))
        for i, p in enumerate(points):
            own.insert(p, i)
        own.balance()
        ids, taken = [], set()
        for i, p in enumerate(points):
            found = next((j for _, j, _ in sorted(near.find_range(p, LIMITS["weld"]), key=lambda h: h[2]) if j not in taken), None)
            if found is None:
                found = len(half.points)
                half.points.append(p)
                half.at.append((name, i))
                half.mirrored.append(mirrored)
                half.of_object.append(set())
            taken.add(found)
            half.of_object[found].add(name)
            ids.append(found)
        for i, p in enumerate(points):
            half.twins += [(ids[i], ids[j], d) for _, j, d in own.find_range(p, LIMITS["duplicate"]) if j > i]
        for f, face in enumerate(faces):
            half.faces.append([ids[i] for i in face])
            half.place.append((name, f))
            half.part.append(parts[f])
    half.points = np.array(half.points, float).reshape(-1, 3)
    return half


def joint_zones(half, hinges):
    """For each knee and elbow: the joint, the direction of the limb, the side it folds to, and the limb's radius there."""
    zones = {}
    for limb, (upper, joint, lower) in hinges.items():
        upper, joint, lower = (np.asarray(p, float) for p in (upper, joint, lower))
        axis = unit(unit(joint - upper) + unit(lower - joint))
        inner = np.asarray(FOLDS[limb], float)
        inner = unit(inner - (inner @ axis) * axis)
        triangles = [[f[0], f[i], f[i + 1]] for f, q in zip(half.faces, half.part) if q == limb for i in range(1, len(f) - 1)]
        try:
            area, _ = section(half.points, triangles, joint, axis, inner)
        except ValueError as e:
            print(f"note: no joint zone for the {limb}: {e}")
            continue
        zones[limb] = dict(joint=joint, axis=axis, inner=inner, radius=math.sqrt(area / math.pi))
    return zones


def area_vector(p):
    return sum((np.cross(p[i] - p[0], p[i + 1] - p[0]) for i in range(1, len(p) - 1)), np.zeros(3)) / 2


def angle(a, b):
    n = np.linalg.norm(a) * np.linalg.norm(b)
    return math.degrees(math.acos(max(-1.0, min(1.0, float(a @ b) / n)))) if n > 0 else 0.0


def quality(a, b, c):
    """4√3 area / sum of the squared sides."""
    s = sum(float((x - y) @ (x - y)) for x, y in ((a, b), (b, c), (c, a)))
    return 2 * math.sqrt(3) * float(np.linalg.norm(np.cross(b - a, c - a))) / s if s else 0.0


def warp(p):
    """Angle between the two triangles of a quad, on the worse of its two diagonals."""
    return max(angle(np.cross(p[b] - p[a], p[c] - p[a]), np.cross(p[c] - p[a], p[d] - p[a])) for a, b, c, d in ((0, 1, 2, 3), (1, 2, 3, 0)))


def aspect(p):
    side = [float(np.linalg.norm(p[(i + 1) % 4] - p[i])) for i in range(4)]
    a, b = side[0] + side[2], side[1] + side[3]
    return max(a, b) / min(a, b) if min(a, b) > 0 else float("inf")


def cuts(points, faces):
    """The triangles of each face as Blender cuts them, which is what an exported game gets."""
    mesh = bpy.data.meshes.new("cut")
    mesh.from_pydata([tuple(p) for p in points], [], faces)
    mesh.calc_loop_triangles()
    found = [[] for _ in faces]
    for t in mesh.loop_triangles:
        found[t.polygon_index].append(points[list(t.vertices)])
    bpy.data.meshes.remove(mesh)
    return found


def corner(p):
    return min(angle(p[i - 1] - p[i], p[(i + 1) % len(p)] - p[i]) for i in range(len(p)))


def segment_distance(p, a, b):
    ab = b - a
    t = np.clip(((p - a) * ab).sum(1) / np.maximum((ab * ab).sum(1), 1e-30), 0, 1)
    return float(np.linalg.norm(a + ab * t[:, None] - p, axis=1).min())


def rings(edges, on_plane):
    """For each open edge, the edges of the full ring it is part of, counting the mirrored half; 0 when the chain does not close."""
    parent = {}

    def root(i):
        while parent.setdefault(i, i) != i:
            i = parent[i]
        return i
    degree = {}
    for a, b in edges:
        parent[root(a)] = root(b)
        for i in (a, b):
            degree[i] = degree.get(i, 0) + 1
    chains = {}
    for a, b in edges:
        chains.setdefault(root(a), []).append((a, b))
    size = {}
    for chain in chains.values():
        ends = [i for i in {i for e in chain for i in e} if degree[i] != 2]
        n = len(chain) if not ends else 2 * len(chain) if len(ends) == 2 and all(degree[i] == 1 and on_plane[i] for i in ends) else 0
        size.update({e: n for e in chain})
    return size


def inwards(half, edges, on_plane):
    """Faces whose winding points into the body. Each island is wound as one, then turned so that its volume is positive."""
    sign, inward = {}, []
    for start in range(len(half.faces)):
        if start in sign:
            continue
        sign[start], island, turned_over = 1, [start], False
        for k in island:
            f = half.faces[k]
            for a, b in zip(f, f[1:] + f[:1]):
                pair = edges[(min(a, b), max(a, b))]
                if len(pair) != 2:
                    continue
                other = pair[0] if pair[1] == k else pair[1]
                if other == k:
                    continue
                g = half.faces[other]
                same = any((x, y) == (a, b) for x, y in zip(g, g[1:] + g[:1]))
                wanted = -sign[k] if same else sign[k]
                if other not in sign:
                    sign[other] = wanted
                    island.append(other)
        used = sorted({i for k in island for i in half.faces[k]})
        origin = half.points[used].mean(0)
        if any(on_plane[i] for i in used):
            origin[0] = 0.0      # the missing other half is a flat lid through the origin: it adds nothing
        volume = sum(sign[k] * float(area_vector(half.points[half.faces[k]]) @ (half.points[half.faces[k]].mean(0) - origin)) for k in island)
        turned_over = volume < 0
        inward += [k for k in island if (sign[k] < 0) != turned_over]
    return inward


def check(half, zones=None):
    """Every defect, and what describes each part. Returns (findings, summary by part)."""
    zones, points, faces = zones or {}, half.points, half.faces
    found = []

    def add(name, parts, kind, ids, value=None, face=None):
        found.append(dict(check=name, parts=set(parts), kind=kind, ids=list(ids), value=value, face=face))

    edges, around = {}, [[] for _ in points]
    for k, f in enumerate(faces):
        for a, b in zip(f, f[1:] + f[:1]):
            edges.setdefault((min(a, b), max(a, b)), []).append(k)
        for i in f:
            around[i].append(k)
    x = points[:, 0] if len(points) else np.zeros(0)
    on_plane = np.array(half.mirrored, bool) & (np.abs(x) <= LIMITS["zero"])
    owners = [{half.part[k] for k in ks} for ks in around]
    object_parts = {}
    for (name, _), part in zip(half.place, half.part):
        object_parts.setdefault(name, set()).add(part)
    mine = [owners[i] or object_parts.get(half.at[i][0], set()) for i in range(len(points))]

    # faces
    shapes = measure.shape(points.tolist(), faces)
    flat, folded = set(shapes["flat"]), set(shapes["folded"])      # folded quads are told by parts.py, not here
    island = measure.islands(faces)
    largest = max((island.count(i) for i in set(island)), default=0)
    inserts = {k for k, i in enumerate(island) if island.count(i) < LIMITS["insert"] * largest}
    inserted = {i for k in inserts for i in faces[k]}
    triangles = cuts(points, faces)
    size = [float(np.linalg.norm(area_vector(points[f]))) for f in faces]
    for k, f in enumerate(faces):
        p, part = points[f], {half.part[k]}
        if len(f) > 4:
            add("sides", part, "face", f, len(f), k)
        if k in flat:
            add("area", part, "face", f, size[k], k)
            continue
        q = min(quality(*t) for t in triangles[k])
        if q < LIMITS["quality"]:
            add("sliver", part, "face", f, q, k)
        c = corner(p)
        if c < LIMITS["corner"] and k not in inserts:
            add("corner", part, "face", f, c, k)
        if len(f) == 4:
            a, w = aspect(p), 0.0 if k in folded else warp(p)
            if a > LIMITS["aspect"]:
                add("aspect", part, "face", f, a, k)
            if w > LIMITS["warp"]:
                add("warp", part, "face", f, w, k)

    # edges
    opened = []
    for (a, b), ks in edges.items():
        parts = {half.part[k] for k in ks}
        if len(ks) > 2:
            add("shared", parts, "edge", (a, b), len(ks))
        elif len(ks) == 1 and not (on_plane[a] and on_plane[b]):
            opened.append((a, b, half.part[ks[0]]))
        elif len(ks) == 2 and not flat & set(ks):
            small, big = sorted(ks, key=lambda k: size[k])
            if size[big] / size[small] > LIMITS["density"]:
                add("density", parts, "face", faces[small], size[big] / size[small], small)
    ring = rings([(a, b) for a, b, _ in opened], on_plane)
    for part in {q for *_, q in opened}:
        others = [(a, b) for a, b, q in opened if q != part]
        starts, ends = (points[[e[i] for e in others]] for i in (0, 1))
        theirs = points[sorted({i for e in others for i in e})]
        for a, b, q in opened:
            if q != part:
                continue
            if others and max(segment_distance(points[i], starts, ends) for i in (a, b)) <= LIMITS["near"]:
                off = max(float(np.linalg.norm(theirs - points[i], axis=1).min()) for i in (a, b))
                add("border", {part}, "edge", (a, b), off)
            elif q == "head" and ring[(a, b)] >= LIMITS["opening"]:
                add("opening", {part}, "edge", (a, b), ring[(a, b)])
            else:
                add("open", {part}, "edge", (a, b), ring[(a, b)] or None)

    # points
    open_points = {i for a, b, _ in opened for i in (a, b)}
    degree, flat_degree = [0] * len(points), [0] * len(points)
    for a, b in edges:
        for i in (a, b):
            degree[i] += 1
            flat_degree[i] += bool(on_plane[a] and on_plane[b])
    poles = {}
    for i in range(len(points)):
        if not around[i]:
            add("loose", mine[i], "point", [i])
            continue
        if i in open_points:
            continue                        # the edges of a border are not a pole
        v = 2 * degree[i] - flat_degree[i] if on_plane[i] else degree[i]
        if v == 3 or v >= 5:
            poles[i] = v
    zone_of, merged = {}, {}
    for limb, z in zones.items():
        side = np.cross(z["axis"], z["inner"])
        for i in poles:
            d = points[i] - z["joint"]
            along = float(d @ z["axis"])
            across = d - along * z["axis"]
            if abs(along) <= LIMITS["zone"] * z["radius"] and np.linalg.norm(across) <= LIMITS["reach"] * z["radius"]:
                zone_of[i] = limb
                lateral = float(across @ side)
                if poles[i] == 6 and abs(lateral) >= abs(float(across @ z["inner"])):
                    key = (limb, lateral > 0)
                    if key not in merged or np.linalg.norm(d) < np.linalg.norm(points[merged[key]] - z["joint"]):
                        merged[key] = i
    hinge = set(merged.values())
    # a pole on a border counts once, in the part that has most faces round it
    owner = {i: max(sorted(owners[i]), key=lambda q: sum(half.part[k] == q for k in around[i])) for i in poles}
    # the merge of B12 leaves points of three edges in the faces next to the pole of six
    beside = {j for i in hinge for k in around[i] for j in faces[k]}
    for i, v in poles.items():
        if i in inserted:
            continue
        if v == 6 and i not in hinge and owners[i] <= {"foot", "hand"} and all(len(faces[k]) == 4 for k in around[i]):
            add("crotch", {owner[i]}, "point", [i], v)
        elif v >= 6 and i not in hinge:
            add("pole6", {owner[i]}, "point", [i], v)
        elif i in zone_of and i not in hinge and not (v == 3 and i in beside):
            add("joint", {owner[i]}, "point", [i], v)
    for i in range(len(points)):
        if half.mirrored[i] and (points[i][0] < -LIMITS["zero"] or LIMITS["zero"] < points[i][0] < LIMITS["hair"]):
            add("mirror", mine[i], "point", [i], float(points[i][0]))
    for a, b, d in half.twins:
        add("duplicate", mine[a] | mine[b], "edge", (a, b), d)

    for k in inwards(half, edges, on_plane):
        add("inward", {half.part[k]}, "face", faces[k], None, k)

    summary = {}
    for part in dict.fromkeys(half.part):
        ks = [k for k, q in enumerate(half.part) if q == part]
        counts = measure.shape(points.tolist(), [faces[k] for k in ks])
        here = [i for i in poles if owner[i] == part]
        summary[part] = dict(faces=len(ks), quads=counts["quads"], tris=counts["tris"], triangles=counts["triangles"],
                             pole3=sum(poles[i] == 3 for i in here), pole5=sum(poles[i] == 5 for i in here), pole6=sum(poles[i] >= 6 for i in here),
                             merged=sum(i in hinge for i in here), inserted=sum(poles[i] >= 6 and i in inserted for i in here),
                             corner=min((corner(points[faces[k]]) for k in ks if k not in flat), default=0.0),
                             aspect=max((aspect(points[faces[k]]) for k in ks if k not in flat and len(faces[k]) == 4), default=0.0),
                             warp=max((warp(points[faces[k]]) for k in ks if k not in flat | folded and len(faces[k]) == 4), default=0.0))
        share = counts["tris"] / len(ks)
        summary[part]["share"] = share
        if share > LIMITS["triangles"]:
            found.append(dict(check="triangles", parts={part}, kind="part", ids=[], value=share, face=None))
    return found, summary


# ---------------------------------------------------------------- reading a character

def piece(name, part_of):
    ob = bpy.data.objects[name]
    matrix = ob.matrix_world
    points = [tuple(matrix @ v.co) for v in ob.data.vertices]
    faces = [list(p.vertices) for p in ob.data.polygons]
    if matrix.determinant() < 0:
        faces = [f[::-1] for f in faces]
    return name, points, faces, [part_of(p) for p in ob.data.polygons], any(m.type == "MIRROR" for m in ob.modifiers)


def read(who):
    """The skin as one half, and each extra as a half of its own."""
    skin, extra = [], {}
    if who["by"] == "objects":
        for part in ("torso", "arm", "leg", "foot", "head"):
            skin += [piece(who["prefix"] + n, lambda p, part=part: part) for n in who[part]]
    else:
        ob = bpy.data.objects[who["skin"]]
        skin.append(piece(ob.name, measure.by_group(ob) if who["by"] == "groups" else measure.by_bone(ob, who["bones"])))
    for part, names in who.get("extra", {}).items():
        extra[part] = [(who.get("prefix", "") + n, part) for n in names]
    return skin, extra


# ---------------------------------------------------------------- report

def place(half, x):
    """Object and numbers of a finding, and where it is."""
    if x["kind"] == "face":
        name, k = half.place[x["face"]]
        label = f"{name} f{k}"
    else:
        names = [half.at[i] for i in x["ids"]]
        label = f"{names[0][0]} v{names[0][1]}" + "".join(f"-{'' if n == names[0][0] else n + ' '}v{k}" for n, k in names[1:])
    return label, half.points[x["ids"]].mean(0)


def worst(name, values):
    values = [v for v in values if v is not None]
    if not values:
        return ""
    low = name in ("sliver", "corner", "duplicate")
    v = min(values) if low else max(values, key=abs)
    return {"open": "ring of {:.0f}", "opening": "ring of {:.0f}", "sides": "{:.0f} sides", "pole6": "{:.0f} edges", "crotch": "{:.0f} edges", "joint": "{:.0f} edges", "shared": "{:.0f} faces", "border": "{:.4f} m off",
            "duplicate": "{:.5f} m apart", "mirror": "x = {:.5f} m", "area": "", "sliver": "quality {:.2f} (< %g)" % LIMITS["quality"],
            "corner": "{:.0f}° (< %g)" % LIMITS["corner"], "aspect": "{:.1f} (> %g)" % LIMITS["aspect"], "warp": "{:.0f}° (> %g)" % LIMITS["warp"],
            "density": "× {:.1f} (> %g)" % LIMITS["density"], "triangles": "{:.0%%} (> %.0f%%)" % (100 * LIMITS["triangles"])}.get(name, "{}").format(v)


def report(character, part, half, found, s, everything):
    mine = [x for x in found if part in x["parts"]]
    errors = sum(CHECKS[x["check"]][0] == "error" for x in mine)
    print(f"\n{character} / {part}: {s['faces']} faces ({s['quads']} quads, {s['tris']} triangle faces = {s['share']:.0%}), {s['triangles']} triangles")
    print(f"  poles  3: {s['pole3']}   5: {s['pole5']}   6+: {s['pole6']} ({s['merged']} merged hinge, {s['inserted']} on inserts)   smallest corner {s['corner']:.0f}°, worst aspect {s['aspect']:.1f}, worst warp {s['warp']:.0f}°")
    clean = []
    for name, (level, title, _) in CHECKS.items():
        these = [x for x in mine if x["check"] == name]
        if these:
            print(f"  {level:7} {title:31} {len(these):4}   {worst(name, [x['value'] for x in these])}")
        else:
            clean.append(name)
    print(f"  {'errors: ' + str(errors) if errors else 'no errors'}; clean: {', '.join(clean)}")
    for name in CHECKS:
        these = [x for x in mine if x["check"] == name and x["ids"]]
        for x in these if everything else these[:6]:
            label, c = place(half, x)
            value = "" if x["value"] is None else f"  [{worst(name, [x['value']]).split(' (')[0]}]"
            print(f"    {name:9} {part:6} {label:28} ({c[0]:7.4f}, {c[1]:7.4f}, {c[2]:7.4f}){value}")
        if not everything and len(these) > 6:
            print(f"    {name:9} {part:6} ... {len(these) - 6} more (--all)")


# ---------------------------------------------------------------- picture

def material(name, colour):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.diffuse_color = (*colour, 1)
    return m


def picture(title, drawn, path):
    """drawn: list of (half, findings, parts). Front, outer side and back, with the bad places coloured and a legend."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    grey, black = material("skin", (.62, .60, .58)), material("wire", (.03, .03, .03))
    meshes, everything = [], []
    for half, found, parts in drawn:
        ks = [k for k, q in enumerate(half.part) if q in parts]
        everything += [half.points[i] for k in ks for i in half.faces[k]]
        meshes.append((half, found, parts, ks))
    low, high = np.min(everything, 0), np.max(everything, 0)
    centre, size = Vector((low + high) / 2), float(max(high[2] - low[2], high[0] - low[0], high[1] - low[1]))
    shown = set()

    def link(name, data):
        ob = bpy.data.objects.new(name, data)
        scene.collection.objects.link(ob)
        return ob

    order = list(CHECKS)
    for n, (half, found, parts, ks) in enumerate(meshes):
        here = [x for x in found if x["parts"] & set(parts)]
        colour = {}
        for x in sorted(here, key=lambda x: -order.index(x["check"])):
            if x["kind"] == "face" and half.part[x["face"]] in parts:
                colour[x["face"]] = x["check"]
                shown.add(x["check"])
        used = sorted({i for k in ks for i in half.faces[k]})
        new = {i: j for j, i in enumerate(used)}
        me = bpy.data.meshes.new(f"m{n}")
        me.from_pydata([tuple(half.points[i]) for i in used], [], [[new[i] for i in half.faces[k]] for k in ks])
        names = sorted(set(colour.values()))
        me.materials.append(grey)
        for name in names:
            me.materials.append(material(name, CHECKS[name][2]))
        for polygon, k in zip(me.polygons, ks):
            polygon.material_index = names.index(colour[k]) + 1 if k in colour else 0
        link(f"skin{n}", me)
        wire = me.copy()
        wire.materials.clear()
        wire.materials.append(black)
        for polygon in wire.polygons:
            polygon.material_index = 0
        w = link(f"wire{n}", wire).modifiers.new("w", "WIREFRAME")
        w.thickness, w.use_replace, w.use_even_offset = size * .0022, True, False
        for x in here:
            if x["kind"] in ("face", "part"):
                continue
            name = x["check"]
            shown.add(name)
            mat = material(name, CHECKS[name][2])
            if x["kind"] == "edge" and name != "duplicate":
                curve = bpy.data.curves.new("e", "CURVE")
                curve.dimensions, curve.bevel_depth, curve.bevel_resolution = "3D", size * .0045, 1
                line = curve.splines.new("POLY")
                line.points.add(1)
                for p, i in zip(line.points, x["ids"]):
                    p.co = (*half.points[i], 1)
                curve.materials.append(mat)
                link("e", curve)
            else:
                ball = bpy.data.meshes.new("p")
                import bmesh
                bm = bmesh.new()
                bmesh.ops.create_icosphere(bm, subdivisions=2, radius=size * .011)
                bm.to_mesh(ball)
                bm.free()
                ball.materials.append(mat)
                link("p", ball).location = half.points[x["ids"]].mean(0)
    cam = link("cam", bpy.data.cameras.new("cam"))
    scene.camera, cam.data.type, cam.data.ortho_scale = cam, "ORTHO", size * 1.08
    scene.render.engine = "BLENDER_WORKBENCH"
    scene.render.resolution_x = scene.render.resolution_y = 900
    scene.display.shading.light, scene.display.shading.color_type = "STUDIO", "MATERIAL"
    scene.world = bpy.data.worlds.new("w")
    scene.world.color = (.25, .25, .25)
    scene.view_settings.view_transform = "Standard"
    scene.render.film_transparent = True
    with tempfile.TemporaryDirectory() as folder:
        tiles = []
        for view, d in (("front", (0, -1, 0)), ("outer side", (1, 0, 0)), ("back", (0, 1, 0))):
            d = Vector(d)
            cam.location = centre + d * size * 4
            cam.rotation_euler = d.to_track_quat("Z", "Y").to_euler()
            scene.render.filepath = os.path.join(folder, view + ".png")
            bpy.ops.render.render(write_still=True)
            tiles += ["(", scene.render.filepath, "-background", "#b8b8b8", "-flatten", "-gravity", "north", "-fill", "black", "-pointsize", "30", "-annotate", "+0+8", view, ")"]
        legend = []
        for n, name in enumerate(x for x in CHECKS if x in shown):
            column, row = n % 3, n // 3
            left, top = 20 + column * 900, 70 + row * 42
            rgb = "#%02x%02x%02x" % tuple(int(c * 255) for c in CHECKS[name][2])
            legend += ["-fill", rgb, "-draw", f"rectangle {left},{top} {left + 30},{top + 30}",
                       "-fill", "black", "-annotate", f"+{left + 42}+{top + 2}", f"{CHECKS[name][0]}: {CHECKS[name][1]}"]
        height = 80 + 42 * max(1, math.ceil(len(shown) / 3))
        os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
        subprocess.run(["magick", "(", *tiles, "+append", ")",
                        "(", "-size", f"2700x{height}", "xc:white", "-gravity", "northwest", "-pointsize", "34", "-fill", "black", "-annotate", "+20+15", title, "-pointsize", "28", *legend, ")",
                        "-append", path], check=True)


# ---------------------------------------------------------------- command

def main(argv):
    who = measure.table("characters")
    p = argparse.ArgumentParser(prog="topology.py", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("character", choices=list(who), metavar="character")
    p.add_argument("part", nargs="*", help="torso, arm, hand, leg, foot, head, or an extra of characters.toml")
    p.add_argument("--file", help="another .blend instead of the one of characters.toml")
    p.add_argument("--picture", help="PNG with the bad places")
    p.add_argument("--all", action="store_true", help="list every place, not the first 6 of each check")
    a = p.parse_intermixed_args(argv)
    one = who[a.character]
    path = os.path.abspath(a.file) if a.file else os.path.join(os.path.dirname(HERE), one["file"])
    bpy.ops.wm.open_mainfile(filepath=path)
    skin, extra = read(one)
    half = join(skin)
    present = sorted(set(half.part), key=lambda q: SKIN.index(q) if q in SKIN else len(SKIN))      # the lizard's tail is skin too
    wanted = a.part or present
    wrong = [q for q in wanted if q not in present and q not in extra]
    if wrong:
        p.error(f"{a.character} has no {', '.join(wrong)}; it has {', '.join(present + list(extra))}")
    halves = {}
    if set(wanted) & set(present):
        found, summary = check(half, joint_zones(half, one.get("hinges", {})))
        halves.update({q: (half, found, summary) for q in present})
    for part in wanted:
        if part in extra:
            own = join([piece(n, lambda f, q=q: q) for n, q in extra[part]])
            halves[part] = (own, *check(own))
    print(f"topology of {os.path.relpath(path, os.path.dirname(HERE))}")
    bad, drawn = 0, []
    for part in wanted:
        h, found, summary = halves[part]
        report(a.character, part, h, found, summary[part], a.all)
        bad += sum(part in x["parts"] and CHECKS[x["check"]][0] == "error" for x in found)
        same = next((d for d in drawn if d[0] is h), None)
        if same:
            same[2].append(part)
        else:
            drawn.append((h, found, [part]))
    if a.picture:
        picture(f"{a.character}: {', '.join(wanted)}  ({os.path.basename(path)})", drawn, a.picture)
        print("\npicture:", os.path.abspath(a.picture))
    if bad:
        sys.exit(1)


if __name__ == "__main__":
    main(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
