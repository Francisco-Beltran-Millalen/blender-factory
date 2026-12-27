"""The body drawn in quads that carry muscle, after Markus Art's orc and Grant Abbitt's workflow (`references/README.md`).

The goblin's edges get one more level on the body and none on the head. The form is sculpted on a denser copy, where the muscles of the
race's anatomical body are drawn louder than life, and the quads rest on it. The goblin's vertices keep their numbers; new ones follow.

`[race.muscle]`: `loud` times the relief (trunk, arms, legs), `soft` passes that decide what is relief and what is build,
`cuts` grooves and `swells` bellies by hand, `even` steps to melt, `plain` places without relief, all in body heights."""
import bmesh
import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

from make_race import closest, crossings, normals, smooth


def split(faces, region, count):
    """Every face of the region in quads round its centre. Returns faces, their parents and the new points as pairs/lists of old ones."""
    new, mid, out, parent = [], {}, [], []

    def half(a, b):
        key = (min(a, b), max(a, b))
        if key not in mid:
            mid[key] = count + len(new)
            new.append(key)
        return mid[key]
    for k, f in enumerate(faces):
        if region[k]:
            for a, b in zip(f, f[1:] + f[:1]):
                half(a, b)
    for k, f in enumerate(faces):
        ring = []
        for a, b in zip(f, f[1:] + f[:1]):
            ring.append(a)
            m = mid.get((min(a, b), max(a, b)))
            if m is not None:
                ring.append(m)
        if not region[k]:
            out.append(ring)
            parent.append(k)
            continue
        c = count + len(new)
        new.append(tuple(f))
        n = len(ring)
        for i in range(0, n, 2):
            out.append([ring[i], ring[i + 1], c, ring[i - 1]])
            parent.append(k)
    return out, np.array(parent), new


class Mean:
    """Average of the neighbours; seam points only listen to the seam's own plane."""
    def __init__(self, faces, count):
        e = np.array(sorted({(min(a, b), max(a, b)) for f in faces for a, b in zip(f, f[1:] + f[:1])}))
        self.a, self.b = np.r_[e[:, 0], e[:, 1]], np.r_[e[:, 1], e[:, 0]]
        self.n = np.maximum(np.bincount(self.a, minlength=count), 1)

    def __call__(self, p):
        return np.stack([np.bincount(self.a, p[self.b, c], len(self.n)) / self.n for c in range(p.shape[1])], 1)


def soften(p, mean, weight, turns, seam, back=0.0):
    for _ in range(turns):
        for k in (0.5, -back):
            if k:
                p = p + k * weight[:, None] * (mean(p) - p)
                p[seam, 0] = 0
    return p


def refine(ob, made):
    r, m = made["recipe"], made["recipe"]["muscle"]
    me, h = ob.data, made["recipe"]["height"]
    p = np.array([v.co for v in me.vertices])
    faces = [list(f.vertices) for f in me.polygons]
    settled = np.array([d.vector for d in me.attributes["settled"].data])
    groups = [g.name for g in ob.vertex_groups]
    w = np.zeros((len(p), len(groups)))
    for v in me.vertices:
        for g in v.groups:
            w[v.index, g.group] = g.weight
    free = np.array([d.value for d in me.attributes["free"].data])
    few = np.array([d.value for d in me.attributes["few"].data])
    kind = np.array([d.value for d in me.attributes["where"].data])
    part = np.eye(3)[kind]
    face_mat = np.array([f.material_index for f in me.polygons])
    tone = np.array([[me.uv_layers.active.data[i].uv[:] for i in f.loop_indices][0] for f in me.polygons])

    for level in range(2):                                  # the second level is only to sculpt on
        if level == 1:
            quads = (len(p), faces, face_mat, tone)
        region = [free[f].min() > 0.05 for f in faces]
        faces, parent, new = split(faces, region, len(p))
        grow = lambda a: np.concatenate([a, np.array([a[list(q)].mean(0) for q in new])]) if new else a
        p, settled, w, free, few, part = map(grow, (p, settled, w, free, few, part))
        face_mat, tone = face_mat[parent], tone[parent]
    seam = np.abs(p[:, 0]) < 1e-5
    mean = Mean(faces, len(p))
    hold = smooth(free * 1.5)
    p = soften(p, mean, hold, 5, seam, 0.52)                # the facets of the low mesh are not relief
    p = soften(p, mean, np.minimum(1, few * 3), m.get("face_turns", 6), seam, 0.52)
    for z, tall, turns in m.get("even", []):                # a step across the trunk melts: height, reach, turns
        p = soften(p, mean, hold * (part[:, 1] < 0.5) * np.exp(-((p[:, 2] / h - z) / tall) ** 2), turns, seam, 0.2)
    base = soften(settled, mean, hold, 5, seam, 0.52)

    # relief: the anatomical skin minus a softened copy of itself
    n, skin, side = normals(base, faces), base.copy(), part.argmax(1)
    got = np.zeros(len(p))
    for i in np.nonzero(free > 0.05)[0]:
        hit = closest(made["trees"][side[i]], base[i], n[i], 0.05)
        if hit is not None:
            skin[i], got[i] = hit, 1
    skin = soften(skin, mean, hold, 2, seam)                # nothing finer than a low-poly plane
    relief = (skin - soften(skin, mean, hold, m.get("soft", 60), seam)) * made["scale"]
    big = np.linalg.norm(relief, axis=1)
    top = m.get("most", 0.012) * h                          # a bad hit must not become a spike
    relief *= np.minimum(1, top / np.maximum(big, 1e-9))[:, None]
    loud = m["loud"] if isinstance(m["loud"], list) else [m["loud"]] * 3          # trunk, arms, legs
    loud = soften((part @ loud)[:, None] * [1, 1, 1], mean, np.ones(len(p)), 12, np.zeros(len(p), bool))[:, 0]
    for x, z, rx, rz in m.get("plain", []):                 # places left smooth, on the front: x, height and radii
        q = np.hypot((np.abs(p[:, 0]) / h - x) / rx, (p[:, 2] / h - z) / rz)
        calm = smooth(1.6 - q) * hold * (p[:, 1] < p[:, 1][hold > 0.5].mean())
        loud = loud * (1 - calm)
        p = soften(p, mean, calm, m.get("plain_turns", 30), seam)
    p = p + loud[:, None] * relief * hold[:, None]
    p[seam, 0] = 0
    slid = by_hand(p, faces, m, h, hold, draw=False)        # slide on the surface first, then cut
    tree = BVHTree.FromPolygons([Vector(v) for v in p], faces)
    moved = np.linalg.norm(slid - p, axis=1) > 1e-6
    if moved.any():
        p[moved] = [tree.find_nearest(Vector(v))[0] for v in slid[moved]]
    p[seam, 0] = 0
    p = by_hand(p, faces, m, h, hold)
    for bone in ("LowerArm", "LowerLeg", "Foot"):           # no step where one limb's bulk meets the next
        near = np.exp(-(np.linalg.norm(p - made["bones"]["Left" + bone], axis=1) / (m.get("joint", 0.05) * h)) ** 2)
        p = soften(p, mean, near * hold, m.get("joint_turns", 12), seam, 0.3)
    p[seam, 0] = 0
    n, faces, face_mat, tone = quads
    p, w, hold, part, seam = p[:n], w[:n], hold[:n], part[:n], seam[:n]
    mean = Mean(faces, n)
    p = clear(p, faces, mean, seam, np.maximum(hold, few[:n]), h, part)

    old = me
    me = bpy.data.meshes.new(old.name)
    me.from_pydata(p.tolist(), [], faces)
    for mat in old.materials:
        me.materials.append(mat)
    me.polygons.foreach_set("material_index", face_mat)
    uv = me.uv_layers.new(name="UVMap")
    for f, t in zip(me.polygons, tone):
        for i in f.loop_indices:
            uv.data[i].uv = t
    ob.data = me
    bpy.data.meshes.remove(old)
    ob.vertex_groups.clear()
    for k, name in enumerate(groups):
        g = ob.vertex_groups.new(name=name)
        for i in np.nonzero(w[:, k] > 1e-4)[0]:
            g.add([int(i)], float(w[i, k]), "REPLACE")
    bm = bmesh.new()                                        # where the body's quads meet the head's, wrists' and ankles' bigger ones
    bm.from_mesh(me)
    bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 4])
    bm.to_mesh(me)
    bm.free()
    faces = [list(f.vertices) for f in me.polygons]
    p = clear(p, faces, Mean(faces, n), seam, np.maximum(hold, few[:n]), h, part)
    me.vertices.foreach_set("co", p.ravel())
    print("RACE quads", sum(len(f.vertices) == 4 for f in me.polygons), "triangles", sum(len(f.vertices) == 3 for f in me.polygons))


def by_hand(p, faces, m, h, hold, draw=True):
    """`cuts`: a groove along a line of points (x, z), on the front or the back. `swells`: a belly at a point."""
    for c in m.get("cuts", []) + (m.get("swells", []) if draw else []):
        n = normals(p, faces)
        line = np.array(c["path"], float) * h
        q = p[:, [0, 2]]
        best, foot = np.full(len(p), 9.0), q.copy()
        for a, b in zip(line, line[1:]) if len(line) > 1 else [(line[0], line[0])]:
            d = b - a
            t = np.clip((q - a) @ d / max(d @ d, 1e-12), 0, 1)
            on = a + t[:, None] * d
            far = np.linalg.norm(q - on, axis=1)
            foot[far < best] = on[far < best]
            best = np.minimum(best, far)
        if draw is False:                                   # the edges come to the line, so a crease runs along edges
            near = np.exp(-(best / (c.get("reach", 0.016) * h)) ** 2) * hold * (n[:, 1] * (1 if c.get("side") == "back" else -1) > 0.2)
            p = p + near[:, None] * np.stack([foot[:, 0] - p[:, 0], np.zeros(len(p)), foot[:, 1] - p[:, 2]], 1)
            continue
        front = smooth((-n[:, 1] if c.get("side", "front") == "front" else n[:, 1]) * 2.5)
        p = p + (n * (c["deep"] * h * np.exp(-(best / (c["wide"] * h)) ** 2) * front * hold)[:, None])
    return p


def clear(p, faces, mean, seam, may, h, part=None, turns=40):
    """Nothing of one half beyond the middle, and faces that cut each other are relaxed until they do not."""
    near = 0.0005 * h if part is None else np.where(part[:, 2] > 0.5, 0.004, 0.0005) * h
    apart = 0 if part is None else np.where(part[:, 1] > 0.5, 0.0018, np.where(part[:, 0] > 0.5, -0.0018, 0)) * h * np.minimum(1, p[:, 0] / (0.06 * h))
    push = lambda q: np.where((~seam) & (may > 0.3), np.maximum(q, near), q)
    for turn in range(turns):
        p[:, 0] = push(p[:, 0])
        pairs = crossings(p, faces)
        zone = np.zeros(len(p))
        zone[[i for pair in pairs for f in pair for i in faces[f]]] = 1
        if not (zone * (may > 0.05)).any():
            break
        for _ in range(turn // 5):
            zone = np.maximum(zone, 0.7 * (mean(zone[:, None])[:, 0] > 0))
        p = soften(p, mean, zone * (may > 0.05), 2, seam)
        p[:, 0] += zone * may * apart                       # the arm leaves the ribs, the ribs leave the arm
    print("RACE may", round(float(may.max()), 2), "cleared in", turn, "turns, left", len(pairs))
    return p
