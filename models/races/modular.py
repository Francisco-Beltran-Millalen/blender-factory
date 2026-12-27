"""Cuts a finished character into the modules of a modular character: one mesh per body slot, left and right apart.

    blender -b races/orc_female.blend --python races/modular.py -- races/orc_female_modular.blend     # from models/

The file it reads stays the place to sculpt; run this again after a change. A cut is a closed edge loop of the welded body, named by
a point near its middle, so it is found again after reshaping. Every module keeps the origin of the character, and neighbours keep
the same points on the cut: any set of modules on one skeleton closes. Left is +X, the character's own left.
"""
import os
import sys
from collections import defaultdict

import bmesh
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

K = 1.95 / 1421
RACE = dict(
    source="OrcFemale", name="OrcF",
    skin=("Torso", "Bust", "Arms", "Legs", "Feet", "Face", "Mask"),
    # the knee and elbow cuts lie below the joint and inside boot and bracer, so shin and forearm can be hidden under them
    # name of the cut: middle of the loop in units, points in the loop
    cuts=dict(neck=((0, 8, 1193), 18), waist=((0, -27, 899), 18), shoulder=((124, 18, 1089), 10), elbow=((224, 10, 837), 10),
              wrist=((250, -7, 748), 10), hip=((81, -12, 650), 14), knee=((137, 16, 331), 12), ankle=((157, 24, 128), 12)),
    # module: a point of its skin
    modules=dict(Head=(0, -100, 1330), Chest=(0, -90, 1000), Hips=(0, -106, 800), UpperArm=(150, 20, 1000), LowerArm=(240, 0, 790),
                 Hand=(270, -20, 650), UpperLeg=(110, -60, 500), LowerLeg=(150, 25, 250), Foot=(170, -40, 40)),
    features=dict(Eyes=("Eyes",), Ears=("Ears",), Tusks=("Tusks",), Hair=("Hair",)),
    gear=dict(Chest=("Bodice", "BodiceFur", "BodiceKnot", "SmallBelts", "SmallBuckles"),
              Waist=("Sash", "Belt", "Buckle", "BeltStuds", "CrossedStraps", "StrapEnds", "Pouch", "PouchStud"),
              Tabard=("LoinclothFront", "LoinclothBack"), Armband=("Armbands",), Bracer=("Bracers", "BracerLaces", "BracerFur"),
              Boot=("Boots", "BootLaces", "BootFur", "BootStuds"), Earrings=("Earrings",)),
    paired=("UpperArm", "LowerArm", "Hand", "UpperLeg", "LowerLeg", "Foot", "Armband", "Bracer", "Boot"),
)


class Soup:
    """Faces of several objects, modifiers applied, points welded, materials by name."""

    def __init__(self):
        self.v, self.f, self.at = [], [], {}

    def add(self, o):
        e = o.evaluated_get(bpy.context.evaluated_depsgraph_get())
        me, ids = e.to_mesh(), {}
        flip = o.matrix_world.determinant() < 0
        for v in me.vertices:
            c = o.matrix_world @ v.co
            near = [k for k in self.at.get(self.cell(c), ()) if (self.v[k] - c).length < 2e-5]
            if not near:
                near = [len(self.v)]
                self.v.append(c.copy())
                for d in range(27):
                    self.at.setdefault(tuple(a + b - 1 for a, b in zip(self.cell(c), (d % 3, d // 3 % 3, d // 9))), []).append(near[0])
            ids[v.index] = near[0]
        for p in me.polygons:
            f = [ids[i] for i in p.vertices]
            if len(set(f)) == len(f):
                self.f.append((f[::-1] if flip else f, o.data.materials[p.material_index], p.use_smooth))
        e.to_mesh_clear()
        return self

    @staticmethod
    def cell(c):
        return tuple(int(q // 1e-3) for q in c)


def loops(faces):
    """All closed edge loops: straight on over points with four edges."""
    ef, adj = defaultdict(set), defaultdict(set)
    for i, (f, *_) in enumerate(faces):
        for a, b in zip(f, f[1:] + f[:1]):
            ef[frozenset((a, b))].add(i), adj[a].add(b), adj[b].add(a)
    seen, out = set(), []
    for k in ef:
        if k in seen:
            continue
        path = list(k)
        while len(adj[path[-1]]) == 4:
            a, b = path[-2:]
            on = [c for c in adj[b] if c != a and not ef[frozenset((a, b))] & ef[frozenset((b, c))]]
            if len(on) != 1 or on[0] in path:
                if on == path[:1]:
                    out.append(path)
                    seen |= {frozenset(e) for e in zip(path, path[1:] + path[:1])}
                break
            path += on
    return out, ef


def make(name, faces, points, col, **props):
    ids = sorted({i for f, *_ in faces for i in f})
    new, mats = {i: k for k, i in enumerate(ids)}, []
    for _, m, _ in faces:
        if m not in mats:
            mats.append(m)
    me = bpy.data.meshes.new(name)
    me.from_pydata([points[i] for i in ids], [], [[new[i] for i in f] for f, *_ in faces])
    for m in mats:
        me.materials.append(m)
    for p, (_, m, s) in zip(me.polygons, faces):
        p.material_index, p.use_smooth = mats.index(m), s
    me.validate()
    o = bpy.data.objects.new(name, me)
    for k, v in props.items():
        o[k] = v
    col.objects.link(o)
    return o


def build(race):
    src = lambda n: bpy.data.objects[race["source"] + n]
    for c in bpy.data.collections:                       # a hidden collection is not evaluated: its mirrors would be lost
        c.hide_viewport = False
    for c in bpy.context.view_layer.layer_collection.children:
        c.hide_viewport = c.exclude = False
    for o in bpy.data.objects:
        o.hide_viewport = False
        o.hide_set(False)
    bpy.context.view_layer.update()
    body = Soup()
    for n in race["skin"]:
        body.add(src(n))
    # loose pieces on the skin (the brows) are a feature of their own
    up = list(range(len(body.v)))
    def root(i):
        while up[i] != i:
            up[i] = up[up[i]]
            i = up[i]
        return i
    for f, *_ in body.f:
        for i in f[1:]:
            up[root(i)] = root(f[0])
    size = defaultdict(int)
    for f, *_ in body.f:
        size[root(f[0])] += 1
    main = max(size, key=size.get)
    brows, faces = [f for f in body.f if root(f[0][0]) != main], [f for f in body.f if root(f[0][0]) == main]

    found, ef = loops(faces)
    cut = set()
    for name, (at, n) in race["cuts"].items():
        for side in (1, -1) if at[0] > 40 else (1,):
            p = Vector((at[0] * side, *at[1:])) * K
            ring = min((r for r in found if len(r) == n), key=lambda r: (sum((body.v[i] for i in r), Vector()) / n - p).length)
            off = (sum((body.v[i] for i in ring), Vector()) / n - p).length / K
            assert off < 25, f"cut {name}: the nearest loop of {n} points is {off:.0f} units away"
            cut |= {frozenset(e) for e in zip(ring, ring[1:] + ring[:1])}
    piece, area = [-1] * len(faces), 0
    near = defaultdict(set)
    for e, fs in ef.items():
        if e not in cut:
            for i in fs:
                near[i] |= fs
    for i in range(len(faces)):
        if piece[i] < 0:
            todo = [i]
            while todo:
                j = todo.pop()
                if piece[j] < 0:
                    piece[j] = area
                    todo += near[j]
            area += 1

    tree = BVHTree.FromPolygons(body.v, [f for f, *_ in faces])
    sides = lambda n: (("_L", 1), ("_R", -1)) if n in race["paired"] else (("", 1),)
    out, cols = [], {}
    scene = bpy.context.scene
    for c in ("Body", "Features", "Gear"):
        cols[c] = bpy.data.collections.new(f"{race['name']}_{c}")
        scene.collection.children.link(cols[c])
    taken = {}
    for n, at in race["modules"].items():
        for tag, s in sides(n):
            k = piece[tree.find_nearest(Vector((at[0] * s, *at[1:])) * K)[2]]
            assert k not in taken, f"{n}{tag} and {taken[k]} are one piece: a cut is missing"
            taken[k] = n + tag
            out.append(make(f"{race['name']}_{n}{tag}", [f for f, q in zip(faces, piece) if q == k], body.v, cols["Body"], slot=n + tag))
    assert len(taken) == area, f"{area} pieces, {len(taken)} modules"
    if brows:
        make(f"{race['name']}_Brows", brows, body.v, cols["Features"], slot="Brows")
    for kind, table in (("Features", race["features"]), ("Gear", race["gear"])):
        for n, parts in table.items():
            s = Soup()
            for q in parts:
                s.add(src(q))
            for tag, side in sides(n):
                fs = [f for f in s.f if tag == "" or sum(s.v[i].x for i in f[0]) * side > 0]
                make(f"{race['name']}_{'Gear_' if kind == 'Gear' else ''}{n}{tag}", fs, s.v, cols[kind], slot=n + tag)
    covers(cols)
    keep = {o for c in cols.values() for o in c.objects}
    for o in list(bpy.data.objects):
        if o not in keep:
            bpy.data.objects.remove(o)
    for c in list(bpy.data.collections):
        if c not in cols.values():
            bpy.data.collections.remove(c)
    bpy.data.orphans_purge(do_recursive=True)
    return cols


def covers(cols):
    """How much of each body module lies right under each garment; the ones wholly under it can be hidden while it is worn."""
    for g in cols["Gear"].objects:
        t = BVHTree.FromPolygons([v.co for v in g.data.vertices], [p.vertices for p in g.data.polygons])
        for b in cols["Body"].objects:
            on = total = 0
            for p in b.data.polygons:
                hit = t.ray_cast(p.center + p.normal * 1e-5, p.normal, 45 * K)[0]
                total += p.area
                on += p.area if hit else 0
            if on / total > 0.02:
                g["covers_" + b["slot"]] = round(on / total, 2)


if __name__ == "__main__" and "--" in sys.argv:
    cols = build(RACE)
    for c in cols.values():
        for o in c.objects:
            print("MOD", o.name, "faces", len(o.data.polygons), "tris", sum(len(p.vertices) - 2 for p in o.data.polygons), {k: v for k, v in o.items() if k != "slot"} or "")
    bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(sys.argv[sys.argv.index("--") + 1]))
