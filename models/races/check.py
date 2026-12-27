"""Checks a race file:  blender -b races/orc.blend --python races/check.py -- orc
Fails on: wrong height, feet off the floor, non-manifold or degenerate faces, faces that cross.
The goblin itself has 48 open edges (behind the eyes and the eyeballs) and 8 folds; those are not failures.
In a grafted head (`head.py`) the lids go into the eyeball on purpose, as in `base/`: that pair is not counted."""
import os
import sys
import tomllib

import bmesh
import bpy
from mathutils.bvhtree import BVHTree

name = sys.argv[sys.argv.index("--") + 1]
r = tomllib.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "races.toml"), "rb"))[name]
bad, total = [], 0
dg = bpy.context.evaluated_depsgraph_get()
for o in sorted((o for o in bpy.data.objects if o.type == "MESH"), key=lambda o: o.name != r["object"]):
    me = o.evaluated_get(dg).to_mesh()
    bm = bmesh.new()
    bm.from_mesh(me)
    tris = sum(len(f.verts) - 2 for f in bm.faces)
    total += tris
    edge = sum(e.is_boundary for e in bm.edges)
    many = sum(len(e.link_faces) > 2 for e in bm.edges)
    flat = sum(f.calc_area() < 1e-8 for f in bm.faces)
    fold = [e for e in bm.edges if len(e.link_faces) == 2 and e.link_faces[0].normal.dot(e.link_faces[1].normal) < -0.85]
    crossing = 0
    if o.name == r["object"]:
        bm.faces.ensure_lookup_table()
        tree = BVHTree.FromBMesh(bm)
        for a, b in tree.overlap(tree):
            if a < b:
                eye = "head_graft" in r and any(me.materials[bm.faces[i].material_index].name.endswith("_eyes") for i in (a, b))
                crossing += not eye and not ({v.index for v in bm.faces[a].verts} & {v.index for v in bm.faces[b].verts})
        z = [v.co.z for v in bm.verts]
        if abs(max(z) - min(z) - r["height"]) > 0.01 or abs(min(z)) > 0.005:
            bad.append(f"height {min(z):.3f} to {max(z):.3f}")
        if crossing:
            bad.append(f"{crossing} faces cross")
        if many or flat:
            bad.append(f"non-manifold {many}, degenerate {flat}")
        print(f"CHECK {name} height {max(z) - min(z):.3f} m, spread between hands {max(v.co.x for v in bm.verts) * 2:.2f} m")
    print(f"CHECK {name} {o.name}: {tris} tris, open edges {edge}, over-shared {many}, zero faces {flat}, folds {len(fold)}, crossings {crossing}", [tuple(round(c, 2) for c in e.verts[0].co) for e in fold[:6]])
    bm.free()
print(f"CHECK {name} total {total} tris", "FAIL " + "; ".join(bad) if bad else "ok")
sys.exit(bool(bad))
