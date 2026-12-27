"""Another head on the goblin's body: the clean low-poly head of `base/body_v2.blend`, sewn to the neck and moved by landmarks.

For races whose face is nothing like the goblin's: its wrinkles, brow and muzzle stay in its edge flow whatever the shape.
The recipe (`[race.head_graft]`, millimetres of the base head, x left, y back, z up) says where landmarks go; a thin plate map takes the rest."""
import os

import bmesh
import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

from parts import add, curve, tube

HERE = os.path.dirname(os.path.abspath(__file__))
KEEP = list(range(213, 231)) + list(range(330, 626))        # from the second neck ring up, half a head
RING = list(range(213, 222))                                 # what is sewn to the goblin's neck, front to back
UPPER = list(range(222, 231))
LID = list(range(367, 369)) + list(range(383, 391)) + list(range(572, 594))
FOLD = list(range(478, 489))
BALL = list(range(594, 626))
EAR = list(range(509, 561))
TINT = {0: "skin", 1: "lips", 2: "dark", 3: "eyes", 4: "eyes", 5: "eyes", 7: "dark"}      # base material -> race material


def base_head():
    with bpy.data.libraries.load(os.path.join(HERE, "..", "base", "body_v2.blend")) as (src, dst):
        dst.objects = ["elf"]
    ob = dst.objects[0]
    v = np.array([c.co for c in ob.data.vertices]) * 1000
    f = [(list(q.vertices), q.material_index) for q in ob.data.polygons]
    keep = set(KEEP)
    f = [(q, m) for q, m in f if keep.issuperset(q)]
    bpy.data.objects.remove(ob)
    return v, f


def shape(v, r):
    """Landmarks, then eye and ear."""
    from make_race import spline
    ids = np.array([int(i) for i in r["points"]])
    src, dst = v[ids], np.array(list(r["points"].values()), float)
    still = np.array([i for i in RING + UPPER[1:] + [462, 461, 415, 414, 417, 419, 421] if i not in ids])
    src, dst = np.vstack([src, v[still]]), np.vstack([dst, v[still]])
    e = r["eye"]
    centre = np.array(e["from"], float)

    def eye(q):
        d = (q - centre) * [e["wide"], 1, e["tall"]]
        d[:, 2] += e["tilt"] * d[:, 0]
        d[:, 1] += e.get("wrap", 0) * np.maximum(d[:, 0], 0) ** 2
        return np.array(e["to"], float) + d
    src, dst = np.vstack([src, v[FOLD]]), np.vstack([dst, eye(v[FOLD])])
    off = src[:, 0] > 0.01
    flip = np.array([-1, 1, 1])
    warp = spline(np.vstack([src, src[off] * flip]), np.vstack([dst, dst[off] * flip]))
    out = v.copy()
    out[KEEP] = warp(v[KEEP])
    out[LID + BALL] = eye(v[LID + BALL])
    mid = np.array(e["to"], float)
    d = out[LID] - mid                       # the upper lid arches, the ball stays behind both
    across = np.clip(1 - (d[:, 0] / (17 * e["wide"])) ** 2, 0, 1)
    out[LID, 2] += np.where(d[:, 2] > e["tilt"] * d[:, 0], e.get("open", 0), 0) * across
    out[BALL, 1] += e.get("sunk", 0)
    ear = r["ear"]
    d = np.array(ear["along"], float)
    d /= np.linalg.norm(d)
    t = np.clip((v[EAR] - ear["root"]) @ d / ear["reach"], 0, 1)[:, None]
    out[EAR] += t ** ear.get("sharp", 1.6) * np.array(ear["pull"], float)
    out[EAR] = out[EAR] + t ** 2 * 0.6 * ((out[EAR] * t).sum(0) / t.sum() - out[EAR]) * [0, 0.6, 0.35]
    out[np.abs(v[:, 0]) < 0.01, 0] = 0
    return out


def neck_loop(bm, start):
    """The closed ring of the goblin's neck that begins at a seam vertex."""
    for e in start.link_edges:
        v, edge, loop = start, e, [start]
        while True:
            v = edge.other_vert(v)
            loop.append(v)
            if abs(v.co.x) < 1e-5:
                if len(loop) > 4:
                    return loop
                break
            on = [k for k in v.link_edges if not set(k.link_faces) & set(edge.link_faces)]
            if len(on) != 1 or len(v.link_edges) != 4:
                break
            edge = on[0]
    raise SystemExit("no ring round the neck")


def graft(ob, made, mats):
    r = made["recipe"]["head_graft"]
    v, faces = base_head()
    raw = shape(v, r)
    crown = raw[KEEP, 2].max()
    scale = r.get("scale", 1.0) / 1000
    place = lambda q: (np.asarray(q, float) - [0, 0, crown]) * scale + [0, r.get("back", 0) / 1000, made["recipe"]["height"]]
    p = place(raw)

    me = ob.data
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.verts.ensure_lookup_table()
    loop = neck_loop(bm, bm.verts[r.get("neck", 56)])
    edge, low = set(loop), min(q.co.z for q in loop)
    body, todo = set(loop), [min(bm.verts, key=lambda q: q.co.z)]
    while todo:
        q = todo.pop()
        if q not in body:
            body.add(q)
            todo += [k.other_vert(q) for k in q.link_edges]
    old = [q.index for q in bm.verts if q in body or q.co.z < low]
    bmesh.ops.delete(bm, geom=[q for q in bm.verts if q not in body and q.co.z >= low], context="VERTS")

    # the neck: its two rings go smoothly from the goblin's to the head's
    n = len(loop)
    ring = np.array([q.co for q in loop])
    even = np.array([[np.interp(t, np.linspace(0, 1, n), ring[:, c]) for c in range(3)] for t in np.linspace(0, 1, len(RING))])
    slim = r.get("neck_wide", 1.0)
    p[UPPER] = p[UPPER] * [slim, 1, 1]
    p[RING] = even * 0.5 + p[UPPER] * 0.5

    new = {i: bm.verts.new(p[i]) for i in KEEP}
    bm.verts.ensure_lookup_table()
    groups = {g.name: g.index for g in ob.vertex_groups}
    layer = bm.verts.layers.deform.verify()
    weight = {i: (0.55 if i in RING else 0.15 if i in UPPER else 0.0) for i in KEEP}         # how much of it is neck
    for i, q in new.items():
        q[layer][groups["Head"]] = 1 - weight[i]
        if weight[i]:
            q[layer][groups["Neck"]] = weight[i]

    slots = {m.name: k for k, m in enumerate(me.materials)}

    def slot(kind):
        name = mats[kind].name
        if name not in slots:
            slots[name] = len(me.materials)
            me.materials.append(mats[kind])
        return slots[name]
    painted, eyelid = set(r.get("paint", [])), set(LID)
    ears = set(EAR)
    skin_faces = []
    for q, m in faces:
        if set(q) <= set(RING):
            continue
        f = bm.faces.new([new[i] for i in q])
        kind = TINT.get(m, "skin")
        if kind == "skin" and len(set(q) & eyelid) >= 2 and (painted & set(q) or set(q) <= eyelid):
            kind = "paint"
        f.material_index = slot(kind)
        f.smooth = kind == "eyes"            # an even glow, no facets
        if not ears & set(q):
            skin_faces.append(f)
    a, b = loop, [new[i] for i in RING]
    i = j = 0
    while i < len(a) - 1 or j < len(b) - 1:                 # quads where both rings advance, one triangle where they do not
        both = abs((i + 1) / (len(a) - 1) - (j + 1) / (len(b) - 1)) < 0.08 and i < len(a) - 1 and j < len(b) - 1
        if both:
            f = [a[i], a[i + 1], b[j + 1], b[j]]
            i, j = i + 1, j + 1
        elif j < len(b) - 1 and (j + 1) / (len(b) - 1) <= (i + 1) / (len(a) - 1):
            f = [a[i], b[j + 1], b[j]]
            j += 1
        else:
            f = [a[i], a[i + 1], b[j]]
            i += 1
        f = bm.faces.new(f)
        f.material_index = slot("skin")
        skin_faces.append(f)
    bm.verts.index_update()
    if sum((f.normal @ (f.calc_center_median() - Vector(p[UPPER].mean(0) * [0, 1, 1]))) for f in skin_faces if not f.normal_update()) < 0:
        raise SystemExit("the head is inside out")
    where = {i: q.index for i, q in new.items()}
    kept = [[q.index for q in f.verts] for f in bm.faces if not {q.index for q in f.verts} & {where[i] for i in EAR + LID + BALL}]
    full = [[q.index for q in f.verts] for f in bm.faces]
    bm.to_mesh(me)
    bm.free()

    w = np.zeros((len(old) + len(KEEP), made["w"].shape[1]))
    w[:len(old)] = made["w"][old]
    for i, k in where.items():
        w[k, made["names"].index("Head")], w[k, made["names"].index("Neck")] = 1 - weight[i], weight[i]
    out = dict(made, p=np.array([c.co for c in me.vertices]), w=w, faces=kept, ride=place, unit=(crown - raw[448, 2]) * scale, eye=place([0, -45, 1600]))
    out["place"], out["all_faces"], out["at"] = place, full, where
    return out


def front(made):
    p, n = made["p"], len(made["p"])
    return BVHTree.FromPolygons([Vector(q) for q in np.vstack([p, p * [-1, 1, 1]])], made["all_faces"] + [[i + n for i in f[::-1]] for f in made["all_faces"]])


def on_face(made, tree, x, z, out):
    """A point of the face given only as seen from the front."""
    q = made["place"]([x, -400, z])
    hit = tree.ray_cast(Vector(q), Vector((0, 1, 0)))
    return np.array(hit[0]) + np.array(hit[1]) * out / 1000


def details(made, mats):
    """Brows, the mark on the forehead, and tendrils with rings."""
    from outfit import Body, join3
    r, u = made["recipe"]["head_graft"], made["unit"]
    tree = front(made)
    if "brow" in r:
        path = curve([on_face(made, tree, x, z, 1.2) for x, z in r["brow"]], 8)
        wide = r["brow_thick"] / 1000 * np.array([0.75, 1, 1.05, 1, 0.85, 0.65, 0.4, 0])
        add("Brows", *tube(path, wide * 0.6, wide, 4, (0, 0, 1)), mats["hair"])
    if "mark" in r:
        pieces = []
        for shape_ in r["mark"]:
            rim = [on_face(made, tree, x, z, 0.4) for x, z in shape_]
            mid = on_face(made, tree, np.mean([q[0] for q in shape_]) if shape_[0][0] or shape_[-1][0] else 0, np.mean([q[1] for q in shape_]), 2.2)
            pieces.append((rim + [mid], [[k, k + 1, len(rim)] for k in range(len(rim) - 1)]))
        add("Mark", *join3(*pieces), mats["glow"])
    chest = Body(made).points("Head", "Neck", "Chest", "LeftShoulder", "LeftUpperArm")
    lines, rings = [], []
    for t in r.get("tendrils", []):
        path = [made["place"](q) for q in t["from"]]
        for x, z in t["down"]:
            q = made["place"]([x, 0, z])
            near = chest[(np.abs(chest[:, 2] - q[2]) < 0.10 * u) & (np.abs(chest[:, 0] - q[0]) < 0.10 * u)]
            q[1] = min(near[:, 1].min() - 0.075 * u if len(near) else 9, path[-1][1] + 0.05 * u)
            path.append(q)
        path = curve(path, 11)
        k = np.linspace(0, 1, 11)
        wide = u * t["thick"] * (1 - 0.35 * k - 0.65 * k ** 4)
        lines.append(tube(path, wide, wide, 6, (0, -1, 0.1)))
        for at in t["rings"]:
            i = int(at * 10)
            d = (path[i + 1] - path[i]) / np.linalg.norm(path[i + 1] - path[i])
            s = wide[i] * 1.35
            rings.append(tube(np.array([path[i] - d * s, path[i] + d * s]), [s, s], [s, s], 6, (0, -1, 0.1), tip=False))
    if lines:
        add("Tendrils", *join3(*lines), mats["skin"])
        add("TendrilRings", *join3(*rings), mats["gold"])
