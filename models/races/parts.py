"""What a race adds to the skin, each piece its own low-poly object: ears, tusks, horns, tail, hair, beard, clothes; and the colours.

Places are goblin vertices or goblin head coordinates taken through `ride`, so a part lands on the same spot of every race.
Sizes are in heads (`unit`), or in body heights for tail and clothes."""
import sys

import bpy
import numpy as np
from mathutils import Vector

COLUMN = {0: "skin", 1: "skin", 2: "accent", 3: "accent", 5: "tusk", 7: "eyes", 9: "dark", 11: "dark"}     # goblin palette column -> material


def material(name, rgb):
    m = bpy.data.materials.new(name)
    m.diffuse_color = (*rgb, 1)
    m.use_nodes = True
    node = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    node.inputs["Base Color"].default_value = (*rgb, 1)
    node.inputs["Roughness"].default_value = 0.8
    return m


LIPS = {29, 30, 31, 342, 343, 344, 377, 378, 376, 389, 391, 392}


def paint(ob, mats, lips=False, paint_at=None):
    """The goblin's palette swatches become materials of the race."""
    me = ob.data
    uv = me.uv_layers.active.data
    kind = [COLUMN.get(int(np.mean([uv[i].uv.x for i in f.loop_indices]) * 16), "skin") for f in me.polygons]
    if paint_at is not None:                # dark paint round the eyes, running down the cheeks
        q = [np.mean([paint_at[i] for i in f.vertices], 0) for f in me.polygons]
        eye = lambda c: ((c[0] - 0.055) / 0.041) ** 2 + ((c[2] - 1.316) / 0.021) ** 2 < 1
        tear = lambda c: 1.248 < c[2] < 1.312 and abs(c[0] - 0.074) < 0.0035 + 0.12 * (c[2] - 1.248)
        kind = ["paint" if k == "skin" and c[1] < -0.045 and (eye(c) or tear(c)) else k for k, c in zip(kind, q)]
    if lips:                                # red lips instead of the goblin's red nose
        kind = ["skin" if k == "accent" else k for k in kind]
        kind = ["accent" if set(f.vertices) <= LIPS else k for f, k in zip(me.polygons, kind)]
    used = sorted(set(kind), key=lambda k: k != "skin")
    me.materials.clear()
    for k in used:
        me.materials.append(mats[k])
    for f, k in zip(me.polygons, kind):
        f.material_index = used.index(k)


def add(name, verts, faces, mat, mirror=True):
    if mirror:                              # the mirror makes the other half: nothing beyond the seam, no wall on it
        verts = [np.array([v[0] if v[0] > 1e-4 else 0, v[1], v[2]]) for v in verts]
        faces = [f for f in faces if max(verts[i][0] for i in f) > 0]
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(v) for v in verts], [], faces)
    me.validate()
    me.materials.append(mat)
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    if mirror:
        m = ob.modifiers.new("Mirror", "MIRROR")
        m.use_clip, m.merge_threshold = True, 0.001
    import bmesh
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
    bm.to_mesh(me)
    if not any(e.is_boundary for e in bm.edges):
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        bm.to_mesh(me)
    bm.free()
    return ob


def curve(points, count):
    """Catmull-Rom through the points, `count` samples evenly spread over the spans."""
    p = np.array(points, float)
    p = np.vstack([2 * p[0] - p[1], p, 2 * p[-1] - p[-2]])
    out = []
    for s in np.linspace(0, len(points) - 1, count):
        i = min(int(s), len(points) - 2)
        t = s - i
        a, b, c, d = p[i:i + 4]
        out.append(0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3))
    return np.array(out)


def tube(path, wide, thick, sides, face_to, tip=True):
    """Rings along a path; `face_to` is the direction the flat side looks at. Closed at the start, pointed at the end."""
    verts, faces, count = [], [], len(path)
    for i, c in enumerate(path):
        d = path[min(i + 1, count - 1)] - path[max(i - 1, 0)]
        d /= np.linalg.norm(d)
        up = np.array(face_to, float)
        up -= up @ d * d
        up /= np.linalg.norm(up)
        side = np.cross(d, up)
        if tip and i == count - 1:
            verts.append(c)
            break
        for k in range(sides):
            a = 2 * np.pi * (k + 0.5) / sides
            verts.append(c + np.cos(a) * side * wide[i] + np.sin(a) * up * thick[i])
    rings = count - 1 if tip else count
    for i in range(rings - 1):
        for k in range(sides):
            a, b = i * sides + k, i * sides + (k + 1) % sides
            faces.append([a, b, b + sides, a + sides])
    faces.append(list(range(sides))[::-1])
    last = (rings - 1) * sides
    if tip:
        faces += [[last + k, last + (k + 1) % sides, len(verts) - 1] for k in range(sides)]
    else:
        faces.append([last + k for k in range(sides)])
    return verts, faces


def join(pieces):
    verts, faces = [], []
    for v, f in pieces:
        faces += [[i + len(verts) for i in q] for q in f]
        verts += list(v)
    return verts, faces


def shell(p, faces, choose, thick, tuck):
    """A layer over the chosen faces: raised by `thick`, its border folded back under the skin by `tuck`."""
    chosen = [f for f in faces if choose(f)]
    n = np.zeros_like(p)
    for f in faces:
        k = np.cross(p[f[2]] - p[f[0]], p[f[-1]] - p[f[1]])
        n[f] += k
    n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
    ids = sorted({i for f in chosen for i in f})
    at = {i: k for k, i in enumerate(ids)}
    seam = np.abs(p[:, 0]) < 1e-5
    n[seam, 0] = 0
    height = np.array([thick(i) if callable(thick) else thick for i in range(len(p))])
    out = [[at[i] for i in f] for f in chosen]
    count = {}
    for f in chosen:
        for a, b in zip(f, f[1:] + f[:1]):
            count[(a, b)] = 1
    edge = [e for e in count if (e[1], e[0]) not in count and not (seam[e[0]] and seam[e[1]])]
    for e in edge:
        for i in e:
            if height[i] > 0:
                height[i] = -abs(height[i]) * 0.5         # thinner at the rim, once
    verts = [p[i] + n[i] * abs(height[i]) for i in ids]
    under = {}
    for a, b in edge:
        for i in (a, b):
            if i not in under:
                under[i] = len(verts)
                verts.append(p[i] - n[i] * tuck)
        out.append([at[b], at[a], under[a], under[b]])
    return verts, out


# ---------------------------------------------------------------- the pieces
def tusks(made, r, mats):
    """Out of the lower lip, near the corner."""
    p, u = made["p"], made["unit"]
    long, thick, out = r["tusks"]
    root = p[376] * 0.5 + p[391] * 0.5 + np.array([0, 0.012, -0.02]) * u
    path = curve([root, root + u * long * np.array([0.10 * out, -0.22, 0.35]), root + u * long * np.array([0.16 * out, -0.24, 1.0])], 5)
    wide = u * thick * np.array([1, 1.05, 0.8, 0.45, 0])
    add("Tusks", *tube(path, wide, wide, 5, (0, -1, 0)), mats["tusk"])


def horns(made, r, mats):
    root = made["ride"](np.array([r.get("horn_root", [0.062, -0.066, 1.432])]))[0]
    u = made["unit"]
    path = root + u * curve(r["horns"], 11)
    k = np.linspace(0, 1, 11)
    wide = u * r.get("horn_thick", 0.085) * (1 - k ** 1.7) * (1 + 0.05 * np.where(np.arange(11) % 2, 1, -1)) + 1e-4
    path[0] -= u * np.array([0.03, -0.05, 0.07])
    add("Horns", *tube(path, wide, wide * 0.85, 6, (1, 0, 0.2)), mats["horn"])


def tail(made, r, mats):
    p, p0, h = made["p"], made["p0"], r["height"]
    back = [i for i in range(len(p)) if abs(p0[i, 0]) < 1e-4 and p0[i, 1] > 0.03 and 0.6 < p0[i, 2] < 0.85]
    root = p[min(back, key=lambda i: abs(p0[i, 2] - 0.72))]
    path = root + h * curve(r["tail"], 20)
    k = np.linspace(0, 1, 20)
    wide = h * (0.031 * (1 - k) ** 1.3 + 0.0065)
    v, f = tube(path, wide, wide, 6, (1, 0, 0), tip=False)
    d = path[-1] - path[-2]
    d /= np.linalg.norm(d)
    flat = np.cross(d, (1, 0, 0))
    e, s = path[-1] - d * 0.004 * h, h * r.get("spade", 0.05)
    # the spade: a flat blade with two barbs, thick in the middle
    spade = [e, e + (flat * 0.62 - d * 0.28) * s, e + (flat * 0.5 + d * 0.5) * s, e + d * 1.75 * s, e + (-flat * 0.5 + d * 0.5) * s, e + (-flat * 0.62 - d * 0.28) * s,
             e + d * 0.45 * s + np.array([0.17, 0, 0]) * s, e + d * 0.45 * s - np.array([0.17, 0, 0]) * s]
    ring = [0, 1, 2, 3, 4, 5]
    sf = [[ring[i], ring[(i + 1) % 6], 6] for i in range(6)] + [[ring[(i + 1) % 6], ring[i], 7] for i in range(6)]
    add("Tail", v, f, mats["skin"], mirror=False)
    add("TailSpade", spade, sf, mats["accent"], mirror=False)


def over(p0, line):
    y, z = zip(*line)
    return lambda f: p0[f, 2].mean() > np.interp(p0[f, 1].mean(), y, z)


def hair(made, r, mats):
    p, p0, u, w = made["p"], made["p0"], made["unit"], made["w"][:, made["names"].index("Head")]
    line = over(p0, r["hairline"])
    t = r.get("hair_thick", 0.05) * u
    pieces = [shell(p, made["faces"], lambda f: w[f].min() > 0.5 and line(f), lambda i: t * (1 + 0.35 * ((i * 7) % 3 - 1)), 0.02 * u)]
    for lock in r.get("locks", []):
        start = made["ride"](np.array([lock["from"]]))[0]
        path = start + u * curve([(0, 0, 0)] + lock["path"], 7)
        k = np.linspace(0, 1, 7)
        wide = u * lock["wide"] * (0.75 + 0.6 * k - 1.35 * k ** 3)
        pieces.append(tube(path, wide, wide * lock.get("flat", 0.4), 6, lock.get("face", (0, 1, 0))))
    add("Hair", *join(pieces), mats["hair"])


def jaw_shell(made):
    p, p0, u, w = made["p"], made["p0"], made["unit"], made["w"][:, made["names"].index("Head")]

    def jaw(f):
        x, y, z = p0[f].mean(0)
        return w[f].min() > 0.3 and y < 0.062 and z < np.interp(y, [-0.15, -0.115, -0.10, -0.07, -0.02, 0.0, 0.05], [1.200, 1.205, 1.215, 1.245, 1.272, 1.345, 1.355])
    t = 0.05 * u
    return shell(p, made["faces"], jaw, lambda i: t * (0.6 + 1.0 * np.clip((1.27 - p0[i, 2]) / 0.09, 0, 1)), 0.02 * u)


def beard(made, r, mats):
    p, u = made["p"], made["unit"]
    pieces = [jaw_shell(made)]
    chin = p[33]
    for x, y, z, ex, ey, ez, wide, deep in r["beard"]:      # root and end from the chin, in heads
        a, b = chin + u * np.array([x, y, z]), chin + u * np.array([ex, ey, ez])
        mid = (a + b) / 2 + u * np.array([0, -0.07, 0])
        k = np.linspace(0, 1, 6)
        shape = np.array([0.8, 1.0, 1.0, 0.82, 0.5, 0])
        pieces.append(tube(curve([a, mid, b], 6), u * wide * shape, u * deep * shape, 6, (0, -1, 0)))
    lip = p[28] * 0.4 + p[482] * 0.6                  # moustache: from under the nose, over the corner, down
    corner = p[391]
    m = curve([lip + u * np.array([0.0, -0.03, 0.0]), p[481] + u * np.array([0, -0.06, -0.01]), corner + u * np.array([0.05, -0.05, -0.05]), corner + u * np.array([0.10, -0.05, -0.32])], 7)
    ww = u * np.array([0.045, 0.065, 0.075, 0.075, 0.06, 0.04, 0])
    v, f = tube(m, ww, ww * 0.75, 5, (0, -1, 0))
    for c in v[:5]:
        c[0] = 0                                      # the two sides meet under the nose
    pieces.append((v, f))
    add("Beard", *join(pieces), mats["hair"])


def brows(made, r, mats):
    p, u = made["p"], made["unit"]
    out = u * np.array([0, -0.022, 0.0])
    path = curve([p[861] + out, p[848] + out + [0, 0, .012 * u], p[849] + out + [0, 0, .02 * u], p[850] + out + [0, 0, .01 * u], p[851] + out + u * np.array([.03, .01, .0])], 7)
    ww = u * r["brows"] * np.array([0.8, 1.0, 1.1, 1.05, 0.9, 0.6, 0])
    add("Brows", *tube(path, ww, ww * 0.6, 5, (0, -1, 0)), mats["hair"])


def finish(ob, made):
    for o in list(bpy.data.objects):
        if o.name not in ("Goblin", "Ears", "Tusks"):
            bpy.data.objects.remove(o)
    r = made["recipe"]
    ob.name = ob.data.name = r["object"]
    colours = dict(dark=(0.03, 0.02, 0.015), eyes=(0.8, 0.6, 0.12), tusk=(0.85, 0.78, 0.6), horn=(0.09, 0.07, 0.07), hair=(0.1, 0.05, 0.03))
    colours.update(r["colours"])
    mats = {k: material(r["object"] + "_" + k, c) for k, c in colours.items()}
    for k in ("eyes", "glow") if r.get("head_graft") else ():          # eyes without pupil that shine
        node = next(n for n in mats[k].node_tree.nodes if n.type == "BSDF_PRINCIPLED")
        node.inputs["Emission Color"].default_value = (*colours[k], 1)
        node.inputs["Emission Strength"].default_value = 1.5
    paint(ob, mats, r.get("lips", False), made["p0"] if r.get("eye_paint") else None)
    bpy.data.objects.remove(bpy.data.objects["Tusks"])
    ears = bpy.data.objects["Ears"]
    p = np.array([ears.matrix_world @ v.co for v in ears.data.vertices])
    q = made["ride"](p)
    ears.matrix_world.identity()
    size = r["ears"]
    root = q[np.argsort(np.abs(p[:, 0]))[:8]].mean(0)
    q = (q - root) * size + root
    if r.get("round_ears"):                 # the point pulled in, for races with human ears
        way = q[np.argmax(p[:, 0])] - root
        t = (q - root) @ way / (way @ way)
        q -= (np.maximum(t - 0.4, 0) * r["round_ears"])[:, None] * way
    for v, c in zip(ears.data.vertices, q):
        v.co = c
    paint(ears, mats)
    import outfit
    dressed = "--dressed" in sys.argv
    if r.get("cloths") and dressed:
        outfit.armour(made, r, mats)
    if r.get("gear") and dressed:
        import gear
        gear.wear(made, r, mats)
    if r.get("tail"):
        tail(made, r, mats)
    if r.get("head_graft"):                 # from here on the head is another one
        import head
        bpy.data.objects.remove(ears)
        ears = ob
        made = head.graft(ob, made, mats)
        head.details(made, mats)
    if r.get("full_beard"):
        import gear
        gear.full_beard(made, r, mats, outfit.Body(made))
    if r.get("parting") and (dressed or not r.get("bald")):
        outfit.mane(made, r, mats)
    for name in ("tusks", "horns", "hairline", "beard", "brows"):
        if r.get(name):
            {"hairline": hair}.get(name, globals().get(name))(made, r, mats)
    if r.get("muscle"):
        import muscle
        muscle.refine(ob, made)
    for o in bpy.data.objects:
        if o.type == "MESH":
            for g in list(o.vertex_groups) if o not in (ob, ears) else []:
                o.vertex_groups.remove(g)
    bpy.ops.outliner.orphans_purge(do_recursive=True)
