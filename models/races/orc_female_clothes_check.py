"""Checks of the clothes: blender -b dressed.blend --python races/orc_female_clothes_check.py

Skin that comes through a garment, loose or flat faces, holes, size.
"""
import bmesh
import bpy
from mathutils.bvhtree import BVHTree

K = 1.95 / 1421
dg = bpy.context.evaluated_depsgraph_get()


def solid(o):
    e = o.evaluated_get(dg)
    bm = bmesh.new()
    bm.from_mesh(e.to_mesh())
    bm.transform(e.matrix_world)
    bm.normal_update()
    return bm


body = [(o, solid(o)) for o in bpy.data.collections["Body"].objects if o.name.split("Female")[1] in ("Torso", "Bust", "Arms", "Legs", "Feet")]
v, f = [], []
for _, b in body:
    n = len(v)
    b.verts.index_update()
    v += [q.co.copy() for q in b.verts]
    f += [[n + q.index for q in p.verts] for p in b.faces]
skin = BVHTree.FromPolygons(v, f)
samples = []
for _, b in body:
    for p in b.faces:
        c = p.calc_center_median()
        samples += [(c, p.normal)] + [((c + q.co) / 2, p.normal) for q in p.verts] + [(q.co, q.normal) for q in p.verts]


def depth(p):
    """How deep under the skin (positive = inside)."""
    q, n, _, d = skin.find_nearest(p)
    return d if (p - q).dot(n) < 0 else -d


total = 0
for o in bpy.data.collections["Clothes"].objects:
    b = solid(o)
    b.faces.ensure_lookup_table()
    tris = sum(len(p.verts) - 2 for p in b.faces)
    total += tris
    flat = sum(p.calc_area() < 1e-8 for p in b.faces)
    many = sum(len(e.link_faces) > 2 for e in b.edges)
    tree = BVHTree.FromBMesh(b)
    outside = {}
    through = {}
    for c, n in samples:                            # skin with cloth right behind it, where that cloth was meant to lie outside
        hit = tree.ray_cast(c, -n, 14 * K)
        if hit[0] is None or hit[3] < 0.3 * K:
            continue
        p = b.faces[hit[2]]
        if p.index not in outside:
            outside[p.index] = all(depth(q.co) < -0.5 * K for q in p.verts)
        if outside[p.index]:
            at = tuple(round(q / K) for q in c)
            through[at] = round(hit[3] / K, 1)
    worst = sorted(through.items(), key=lambda t: -t[1])[:4]
    print("CHK %-16s tris %5d flat %d edges>2 %d open %d through %d %s" % (o.name[9:], tris, flat, many, sum(len(e.link_faces) == 1 for e in b.edges), len(through), worst))
print("CHK total tris", total)
