"""Checks a body made of separate parts, both halves, and prints what is wrong:
    blender -b <file>.blend --python races/parts_check.py -- Tiefling      # prefix of the parts; OrcFemale for the orc
Open seams, faces that cross, folded quads, flat faces, points under the floor, and the triangle count."""
import sys

import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

prefix = sys.argv[sys.argv.index("--") + 1]
SKIN = "Torso Bust Arms Legs Feet Face Mask".split()
index, verts, polys, owner = {}, [], [], []
for n in SKIN:
    o = bpy.data.objects[prefix + n]
    for s in (1, -1):
        ids = []
        for v in o.data.vertices:
            c = o.matrix_world @ v.co
            c = (0.0 if abs(c.x) < 1e-5 else c.x * s, c.y, c.z)
            k = tuple(int(round(a / 2e-5)) for a in c)
            if k not in index:
                index[k] = len(verts)
                verts.append(Vector(c))
            ids.append(index[k])
        for p in o.data.polygons:
            f = [ids[i] for i in p.vertices]
            polys.append(f if s == 1 else f[::-1])
            owner.append((n, p.index, s))
edges = {}
for f in polys:
    for a, b in zip(f, f[1:] + f[:1]):
        edges[frozenset((a, b))] = edges.get(frozenset((a, b)), 0) + 1
lone = [e for e, k in edges.items() if k == 1]
part = {i: owner[q][0] for q, f in enumerate(polys) for i in f}
opened = {}
for e in lone:
    n = part[min(e)]
    opened[n] = opened.get(n, 0) + 1
print("open edges by part:", opened, "| edges with more than two faces:", sum(k > 2 for k in edges.values()))
tree = BVHTree.FromPolygons(verts, polys)
cross = {tuple(sorted((a, b))) for a, b in tree.overlap(tree) if a != b and not set(polys[a]) & set(polys[b])}
print("crossing pairs:", len(cross), sorted({(owner[a][0], owner[b][0]) for a, b in cross}), [(owner[a], owner[b]) for a, b in list(cross)[:12]])
fold, flat = [], []
for q, f in enumerate(polys):
    if owner[q][2] < 0:
        continue
    p = [verts[i] for i in f]
    n = sum(((p[i] - p[0]).cross(p[i + 1] - p[0]) for i in range(1, len(p) - 1)), Vector())
    if n.length / 2 < 1e-7:
        flat.append(owner[q])
    if len(p) == 4:
        c = [(p[i] - p[i - 1]).cross(p[(i + 1) % 4] - p[i]).dot(n) for i in range(4)]
        if min(c) < 0:
            fold.append(owner[q][:2])
print("folded quads:", len(fold), fold[:30])
print("flat faces:", flat, "| lowest point:", round(min(v.z for v in verts), 4), "| highest:", round(max(v.z for v in verts), 4))
print("triangles, skin:", sum(len(f) - 2 for f in polys))
