"""Checks the modules against the character they were cut from: blender -b races/orc_female_modular.blend --python races/modular_check.py -- races/orc_female.blend

Same faces, seams with the same points, no holes but the eyes, origins at zero.
"""
import os
import sys
from collections import Counter

import bpy

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from modular import RACE, K, Soup

name = RACE["name"]
body = list(bpy.data.collections[name + "_Body"].objects)
key = lambda c: tuple(round(q / K, 1) for q in c)


def faces(objs):
    return Counter(tuple(sorted(key(o.matrix_world @ o.data.vertices[i].co) for i in p.vertices)) for o in objs for p in o.data.polygons)


def rim(o):
    e = Counter(k for p in o.data.polygons for k in p.edge_keys)
    return {frozenset(key(o.data.vertices[i].co) for i in k) for k, n in e.items() if n == 1}


rims = {o["slot"]: rim(o) for o in body}
for a in rims:
    print("CHK seam", a, {b: len(rims[a] & rims[b]) for b in rims if b != a and rims[a] & rims[b]},
          "alone", len(rims[a] - set().union(*(rims[b] for b in rims if b != a))))
print("CHK origins at zero", all(o.matrix_world.is_identity for o in bpy.data.objects), "names", len(bpy.data.objects), "materials", sorted(m.name for m in bpy.data.materials))
mine = faces(body + [bpy.data.objects[name + "_Brows"]])
bpy.ops.wm.open_mainfile(filepath=os.path.abspath(sys.argv[sys.argv.index("--") + 1]))
s = Soup()
for n in RACE["skin"]:
    s.add(bpy.data.objects[RACE["source"] + n])
theirs = Counter(tuple(sorted(key(s.v[i]) for i in f)) for f, *_ in s.f)
print("CHK faces", sum(mine.values()), "in the source", sum(theirs.values()), "only here", sum((mine - theirs).values()), "only there", sum((theirs - mine).values()))
