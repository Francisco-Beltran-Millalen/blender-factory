"""Clothes and earrings of the female orc, after references/female-orc-turnaround.png.

    blender -b races/orc_female.blend --python races/orc_female_clothes.py -- out.blend     # from models/

Measures the body that is in the file and never changes it: every garment is cut from sections of the skin, pulled taut and
laid in layers. Replaces the collection Clothes. Units: K metres each, x from the middle, y minus = front, z from the floor.
"""
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

K = 1.95 / 1421
COLORS = dict(cloth=(0.35, 0.062, 0.036), cloth_dark=(0.19, 0.036, 0.024), leather=(0.12, 0.038, 0.028), leather_dark=(0.07, 0.024, 0.02),
              fur=(0.72, 0.47, 0.27), fur_dark=(0.52, 0.32, 0.18), metal=(0.30, 0.30, 0.32), copper=(0.42, 0.13, 0.05))
A = np.array


def unit(v):
    v = A(v, float)
    return v / np.linalg.norm(v)


# ---------------------------------------------------------------- the body as triangles, cut by planes
def skin(*names):
    dg = bpy.context.evaluated_depsgraph_get()
    out = []
    for n in names:
        o = bpy.data.objects["OrcFemale" + n].evaluated_get(dg)
        me = o.to_mesh()
        me.calc_loop_triangles()
        v = A([o.matrix_world @ q.co for q in me.vertices]) / K
        out.append(v[A([t.vertices[:] for t in me.loop_triangles])])
        o.to_mesh_clear()
    return np.concatenate(out)


def hull(p):
    p = sorted(set(map(tuple, np.round(p, 3))))
    def half(pts):
        h = []
        for q in pts:
            while len(h) > 1 and (h[-1][0] - h[-2][0]) * (q[1] - h[-2][1]) - (h[-1][1] - h[-2][1]) * (q[0] - h[-2][0]) <= 0:
                h.pop()
            h.append(q)
        return h
    return A(half(p)[:-1] + half(p[::-1])[:-1])


def reach(segs, d):
    """How far the segments go along direction d from the origin."""
    a, b = segs[:, 0], segs[:, 1]
    e = b - a
    den = d[0] * e[:, 1] - d[1] * e[:, 0]
    ok = np.abs(den) > 1e-9
    a, e, den = a[ok], e[ok], den[ok]
    t = (a[:, 0] * e[:, 1] - a[:, 1] * e[:, 0]) / den
    s = (a[:, 0] * d[1] - a[:, 1] * d[0]) / den
    ok = (s > -1e-6) & (s < 1 + 1e-6) & (t > 0)
    return t[ok].max() if ok.any() else 0.0


class Limb:
    """A body part along a line. s = height of the line; angle 0 = front, 90 = outside (+x), 180 = back."""

    def __init__(self, tris, line, wide=400):
        self.t, self.line, self.wide, self.memo = tris, A(sorted(line, key=lambda p: p[2]), float), wide, {}

    def centre(self, s):
        return A([np.interp(s, self.line[:, 2], self.line[:, k]) for k in (0, 1)] + [s])

    def frame(self, s):
        w = unit(self.centre(s + 25) - self.centre(s - 25)) if len(self.line) > 1 else A([0, 0, 1.0])
        if not np.isfinite(w).all():
            w = A([0, 0, 1.0])
        u = unit(A([1, 0, 0]) - w * w[0])
        return u, np.cross(w, u), w                  # u outside, v back

    def cut(self, s):
        s = round(float(s), 1)
        if s not in self.memo:
            c, (u, v, w) = self.centre(s), self.frame(s)
            h = (self.t - c) @ w
            segs = []
            for i in range(3):
                j, k = (i + 1) % 3, (i + 2) % 3
                m = ((h[:, i] > 0) != (h[:, j] > 0)) & ((h[:, i] > 0) != (h[:, k] > 0))
                p = [self.t[m, i] + (self.t[m, q] - self.t[m, i]) * (h[m, i] / (h[m, i] - h[m, q]))[:, None] for q in (j, k)]
                segs.append(np.stack([np.stack([(q - c) @ u, (q - c) @ v], 1) for q in p], 1))
            segs = np.concatenate(segs)
            segs = segs[(np.abs(segs) < self.wide).all((1, 2))]
            h = hull(segs.reshape(-1, 2))
            self.memo[s] = segs, np.stack([h, np.roll(h, -1, 0)], 1)
        return self.memo[s]

    def at(self, ang, s, off=0.0, taut=1.0):
        """Point of cloth: off = distance to the skin, taut 1 = stretched over hollows, 0 = follows them."""
        segs, h = self.cut(s)
        a = np.radians(ang)
        d = A([np.sin(a), -np.cos(a)])
        far = reach(h, d)
        r = reach(segs, d) or far
        r = r + (far - r) * taut + off
        u, v, _ = self.frame(s)
        return self.centre(s) + u * d[0] * r + v * d[1] * r


# ---------------------------------------------------------------- meshes
class Mesh:
    def __init__(self):
        self.v, self.f, self.m = [], [], []

    def add(self, pts):
        i = len(self.v)
        self.v += [A(p, float) for p in pts]
        return list(range(i, len(self.v)))

    def face(self, ids, mat):
        ids = [i for k, i in enumerate(ids) if i != ids[k - 1]]
        if len(ids) > 2:
            self.f.append(ids)
            self.m.append(mat)

    def strip(self, a, b, mat, closed=False):
        n = len(a)
        for i in range(n if closed else n - 1):
            j = (i + 1) % n
            self.face([a[i], a[j], b[j], b[i]], mat)

    def rows(self, rows, mats, closed=False):
        ids = [self.add(r) for r in rows]
        for k, (a, b) in enumerate(zip(ids, ids[1:])):
            self.strip(a, b, mats if isinstance(mats, str) else mats[k], closed)
        return ids

    def solid(self, pts, faces, mat):
        ids = self.add(pts)
        for f in faces:
            self.face([ids[i] for i in f], mat)

    def tooth(self, a, b, tip, out, mat, fat=0.35):
        """A closed tuft of fur: base a-b, a ridge that stands out, a tip."""
        a, b, tip, out = A(a), A(b), A(tip), A(out)
        w = np.linalg.norm(b - a)
        r = (a + b) / 2 * 0.6 + tip * 0.4 + out * w * fat
        self.solid([a, b, tip, r], ((0, 1, 3), (1, 2, 3), (2, 0, 3), (1, 0, 2)), mat)

    def strap(self, pts, side, out, width, thick, mat, close=False, wide=None):
        """A flat band along pts. side and out: one vector for each point."""
        rows = []
        for k, (p, s, o) in enumerate(zip(pts, side, out)):
            w = (wide[k] if wide else width) / 2
            p, s, o = A(p), unit(s) * w, unit(o) * thick
            rows.append([p - s - o * 0.5, p - s * 0.96 + o, p + s * 0.96 + o, p + s - o * 0.5])
        ids = [self.add(r) for r in rows]
        for a, b in zip(ids, ids[1:] + (ids[:1] if close else [])):
            self.strip(a, b, mat, closed=True)
        if not close:
            self.face(ids[0], mat)
            self.face(ids[-1][::-1], mat)

    def frame(self, c, right, up, out, w, h, bar, thick, mat, cut=0.0):
        """A buckle: rectangle with cut corners, bevelled, hollow."""
        c, right, up, out = A(c), unit(right), unit(up), unit(out)

        def loop(a, b, k, d):
            k = min(k, a * 0.9, b * 0.9)
            q = ((-a + k, -b), (a - k, -b), (a, -b + k), (a, b - k), (a - k, b), (-a + k, b), (-a, b - k), (-a, -b + k))
            return [c + right * x + up * y + out * d for x, y in q]
        a, b = w / 2, h / 2
        self.rows([loop(a, b, cut, -thick * 0.6), loop(a, b, cut, thick * 0.4), loop(a - bar * 0.3, b - bar * 0.3, cut * 0.8, thick),
                   loop(a - bar * 0.7, b - bar * 0.7, cut * 0.6, thick), loop(a - bar, b - bar, cut * 0.4, thick * 0.3), loop(a - bar, b - bar, cut * 0.4, -thick * 0.6)],
                  mat, closed=True)

    def make(self, name, mirror=False):
        me = bpy.data.meshes.new("OrcFemale" + name)
        me.from_pydata([Vector([float(c) for c in p]) * K for p in self.v], [], self.f)
        for n in dict.fromkeys(self.m):
            me.materials.append(material(n))
        for p, n in zip(me.polygons, self.m):
            p.material_index = me.materials.find("OrcF_" + n)
        bm = bmesh.new()
        bm.from_mesh(me)
        bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-6)
        if not mirror:
            bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        else:                                       # the half is open along the middle, so the outside is found with both halves
            both = bm.copy()
            twin = bmesh.ops.duplicate(both, geom=both.verts[:] + both.edges[:] + both.faces[:])["geom"]
            for q in twin:
                if isinstance(q, bmesh.types.BMVert):
                    q.co.x = -q.co.x
            n = len(bm.faces)
            both.faces.ensure_lookup_table()
            before = [f.normal.copy() for f in both.faces[:n]]
            both.normal_update()
            bmesh.ops.remove_doubles(both, verts=[q for q in both.verts if abs(q.co.x) < 1e-6], dist=1e-6)
            bmesh.ops.recalc_face_normals(both, faces=both.faces)
            both.normal_update()
            both.faces.ensure_lookup_table()
            bm.faces.ensure_lookup_table()
            bm.normal_update()
            tree = {tuple(round(c, 6) for c in f.calc_center_median()): f.normal.copy() for f in both.faces}
            flip = [f for f in bm.faces if tree.get(tuple(round(c, 6) for c in f.calc_center_median()), f.normal).dot(f.normal) < 0]
            bmesh.ops.reverse_faces(bm, faces=flip)
            both.free()
        bm.to_mesh(me)
        bm.free()
        ob = bpy.data.objects.new("OrcFemale" + name, me)
        bpy.data.collections["Clothes"].objects.link(ob)
        if mirror:
            mod = ob.modifiers.new("Mirror", "MIRROR")
            mod.use_clip = True
            mod.mirror_object = bpy.data.objects["OrcFemaleTorso"]
        return ob


def material(name):
    m = bpy.data.materials.get("OrcF_" + name) or bpy.data.materials.new("OrcF_" + name)
    m.use_nodes = True
    c = (*COLORS[name], 1)
    m.diffuse_color = c
    b = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    b.inputs["Base Color"].default_value = c
    b.inputs["Roughness"].default_value = 0.45 if name == "metal" else 0.8
    b.inputs["Metallic"].default_value = 0.0
    return m


def cloth_tree(objects):
    """What is already worn and the skin under it, to lay the next layer on."""
    v, f = [], []
    dg = bpy.context.evaluated_depsgraph_get()
    dg.update()
    for o in objects:
        e = o.evaluated_get(dg)
        me = e.to_mesh()
        n = len(v)
        v += [(e.matrix_world @ q.co) / K for q in me.vertices]
        f += [[n + i for i in p.vertices] for p in me.polygons]
        e.to_mesh_clear()
    return BVHTree.FromPolygons(v, f)


def body_objects(*names):
    return [bpy.data.objects["OrcFemale" + n] for n in names]


# ---------------------------------------------------------------- garments
HALF = (0, 9, 18, 27, 37, 49, 63, 78, 92, 106, 122, 140, 160, 180)       # columns of the torso, front to back
rng = np.random.default_rng(7)


def edge(ang):
    """Top of the bodice: heart in front, straight behind; never under the band painted on the body."""
    return np.interp(ang, (0, 9, 18, 27, 37, 49, 63, 78, 92, 106, 122, 140, 160, 180), (1071, 1067, 1094, 1110, 1119, 1108, 1088, 1072, 1064, 1060, 1058, 1056, 1054, 1052))


def bodice(T):
    m = Mesh()
    under = 984
    soft = lambda a: np.interp(a, (0, 10, 20, 60, 90, 180), (0.75, 0.45, 0.1, 0.1, 1, 1))
    rows = [[T.at(a, edge(a) + 2, -2, soft(a)) for a in HALF], [T.at(a, edge(a), 12, soft(a)) for a in HALF]]
    for t, off in ((0.22, 11), (0.42, 9), (0.62, 9), (0.82, 11), (1, 12)):
        rows.append([T.at(a, edge(a) + (under - edge(a)) * t, off, soft(a)) for a in HALF])
    m.rows(rows, "cloth")
    # wrapped cloth: each turn lies over the next, so its lower edge throws a shadow
    turns = ((986, 952, 3), (956, 926, -3), (940, 902, 4), (916, 868, -2))
    for k, (hi, lo, tilt) in enumerate(turns):
        lean = lambda a: tilt * np.cos(np.radians(a))
        m.rows([[T.at(a, hi + lean(a), 4.5) for a in HALF], [T.at(a, (hi + lo) / 2 + lean(a), 7.5) for a in HALF], [T.at(a, lo + lean(a), 9) for a in HALF],
                [T.at(a, lo + 2 + lean(a), 3) for a in HALF]], ["cloth", "cloth", "cloth_dark"])
    return m.make("Bodice", True)


def bodice_fur(T):
    m = Mesh()
    ang = [0, 4.5, 9, 13.5, 18, 22.5, 27, 32, 37, 43, 49, 56, 63, 70, 78, 85, 92, 99, 106]     # the columns of the bodice and one between each two
    soft = lambda a: np.interp(a, (0, 10, 20, 60, 90, 180), (0.75, 0.45, 0.1, 0.1, 1, 1))
    deep = lambda a: np.interp(a, (0, 12, 36, 64, 106), (32, 32, 25, 19, 10))
    top = [T.at(a, edge(a) + 4, -3, soft(a)) for a in ang]
    lip = [T.at(a, edge(a) + 7, 17, soft(a)) for a in ang]
    mid = [T.at(a, edge(a) - deep(a) * 0.45, 21, soft(a)) for a in ang]
    low = [T.at(a, edge(a) - deep(a), 17, soft(a)) for a in ang]
    tuck = [T.at(a, edge(a) - deep(a) + 2, 3, soft(a)) for a in ang]
    ids = m.rows([top, lip, mid, low, tuck], ["fur", "fur", "fur", "fur_dark"])
    m.face([i[-1] for i in ids], "fur")
    for i in range(1, len(ang) - 1):                # torn edge: tufts that lie outwards, up along the heart and down over the cloth
        a, b = ang[i], ang[i + 1]
        c = (a + b) / 2
        out = unit(A(mid[i]) * [1, 1, 0])
        rise = 11 if i % 2 else 7
        m.tooth(lip[i] * 0.75 + mid[i] * 0.25, lip[i + 1] * 0.75 + mid[i + 1] * 0.25, T.at(b if b < 40 else a, edge(c) + 7 + rise, 18, soft(c)), out, "fur", 0.2)
        if i % 2 == 0:
            m.tooth(low[i] * 0.7 + mid[i] * 0.3, low[i + 1] * 0.7 + mid[i + 1] * 0.3, T.at(c + 2, edge(c) - deep(c) - 11, 18, soft(c)), out, "fur", 0.2)
    ob = m.make("BodiceFur", True)
    k = Mesh()                                      # the crossed ends in the middle
    y = T.at(0, 1040, 0, 0.75)[1]
    for s, d, z in ((1, -15, 1036), (-1, -19, 1034)):
        p = [(-19 * s, y + d + 5, z - 15), (-3 * s, y + d - 2, z - 21), (21 * s, y + d + 2, z + 8), (13 * s, y + d - 1, z + 19), (1 * s, y + d - 5, z)]
        q = [(x, v + 9, w) for x, v, w in p[:4]]
        k.solid(p + q, ((0, 1, 4), (1, 2, 4), (2, 3, 4), (3, 0, 4), (0, 5, 6, 1), (1, 6, 7, 2), (2, 7, 8, 3), (3, 8, 5, 0), (8, 7, 6, 5)), "fur")
    k.make("BodiceKnot")
    return ob


def hoop(T, z0, z1, off, thick, mat, m, tilt=0.0, cols=None, bulge=1.0):
    """A closed belt round the body: hidden inner edges, two bevels and a face."""
    cols = cols or [a for a in HALF] + [-a for a in HALF[-2:0:-1]]
    z = lambda a, h: h + tilt * np.sin(np.radians(a))
    rows = [[T.at(a, z(a, z0), off - 5) for a in cols], [T.at(a, z(a, z0), off + thick * 0.6) for a in cols], [T.at(a, z(a, z0 - 4), off + thick) for a in cols],
            [T.at(a, z(a, z1 + 4), off + thick * bulge) for a in cols], [T.at(a, z(a, z1), off + thick * 0.6) for a in cols], [T.at(a, z(a, z1), off - 5) for a in cols]]
    m.rows(rows, mat, closed=True)


def small_belts(T):
    m = Mesh()
    b = Mesh()
    for z, tilt, x in ((965, 4, -20), (939, -4, -14)):
        hoop(T, z + 11, z - 11, 9, 5, "leather", m, tilt)
        y = min(T.at(a, z, 14)[1] for a in (-12, 0, 12))
        b.frame((x, y - 2, z + tilt * -0.1), (1, 0, 0), (0, 0, 1), (0, -1, 0), 34, 31, 6.5, 5, "metal", 5)
        b.solid([(x - 15, y - 2, z - 2.5), (x + 12, y - 5, z - 2.5), (x + 12, y - 5, z + 2.5), (x - 15, y - 2, z + 2.5), (x - 15, y - 7, z - 2), (x + 13, y - 9, z - 1.5), (x + 13, y - 9, z + 1.5), (x - 15, y - 7, z + 2)],
                ((4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7), (3, 2, 1, 0)), "metal")
        tip = x + 50                                # free end of the strap, tipped with metal, held by a keeper
        pts = [(x + 10, y - 3, z), (x + 26, y - 4, z + 1), (tip - 6, y - 1, z + 2)]
        m.strap(pts, [(0, 0, 1)] * 3, [(0, -1, 0)] * 3, 17, 4, "leather_dark")
        b.strap([(tip - 9, y - 1.5, z + 2), (tip, y - 1, z + 2), (tip + 7, y + 1, z + 2)], [(0, 0, 1)] * 3, [(0, -1, 0)] * 3, 18, 5, "metal", wide=[19, 18, 8])
    m.make("SmallBelts")
    b.make("SmallBuckles")


def sash(T):
    """Folded cloth under the belt: high on the hip, low in front."""
    m = Mesh()
    low = lambda a: np.interp(a, (0, 18, 37, 49, 63, 78, 92, 106, 122, 140, 160, 180), (750, 760, 774, 782, 788, 788, 786, 788, 786, 784, 780, 776))
    m.rows([[T.at(a, 862, 7) for a in HALF], [T.at(a, 836 + (low(a) - 836) * 0.25, 12) for a in HALF], [T.at(a, low(a) + 9, 14) for a in HALF], [T.at(a, low(a), 15) for a in HALF],
            [T.at(a, low(a) + 1, 8) for a in HALF], [T.at(a, low(a) + 5, -3) for a in HALF]], ["cloth", "cloth", "cloth_dark", "cloth_dark", "cloth_dark"])
    # a second turn, crossing it
    mid = lambda a: np.interp(a, (0, 37, 63, 92, 140, 180), (806, 822, 838, 846, 842, 836))
    m.rows([[T.at(a, 864, 10) for a in HALF], [T.at(a, mid(a) + 6, 17) for a in HALF], [T.at(a, mid(a), 18) for a in HALF], [T.at(a, mid(a) + 2, 6) for a in HALF]], ["cloth", "cloth", "cloth_dark"])
    return m.make("Sash", True)


def belt(T):
    m = Mesh()
    hoop(T, 892, 834, 13, 8, "leather", m, 0, bulge=1.0)
    m.make("Belt")
    b = Mesh()
    y = min(T.at(a, z, 21)[1] for a in (-20, 0, 20) for z in (885, 862, 840))
    b.frame((0, y - 4, 862), (1, 0, 0), (0, 0, 1), (0, -1, 0), 76, 78, 13, 9, "metal", 9)
    b.solid([(-34, y - 4, 857), (4, y - 7, 857.5), (4, y - 7, 866.5), (-34, y - 4, 867), (-34, y - 15, 858), (5, y - 15, 859), (9, y - 9, 862), (5, y - 15, 865), (-34, y - 15, 866)],
            ((4, 5, 7, 8), (5, 6, 7), (0, 1, 5, 4), (1, 6, 5), (1, 2, 6), (2, 7, 6), (2, 3, 8, 7), (3, 0, 4, 8), (3, 2, 1, 0)), "metal")
    for s in (-1, 1):                               # metal keepers
        for a, wide in ((46, 15),):
            p = [T.at(s * (a + 1.5 * k), z, o) for k, z, o in ((2, 899, 16), (2, 897, 23), (1, 880, 24), (-1, 845, 24), (-2, 829, 23), (-2, 827, 16))]
            c = T.at(s * a, 862, 0)
            out = unit((T.at(s * a, 862, 30) - c) * [1, 1, 0])
            side = np.cross(out, [0, 0, 1])
            b.strap(p, [side] * 6, [out * [1, 1, 0] + [0, 0, 0.9], out, out, out, out, out * [1, 1, 0] - [0, 0, 0.9]], wide, 4, "metal")
    b.make("Buckle")
    r = Mesh()                                      # eyelets
    for a in (-74, -61, 31, 61, 74, 100, -100):
        c = T.at(a, 862, 21)
        out = unit((T.at(a, 862, 40) - c) * [1, 1, 0])
        stud(r, c, out, 3.6, 2.2, "metal")
    r.make("BeltStuds")


def stud(m, c, out, size, high, mat):
    c, out = A(c, float), unit(out)
    side = unit(np.cross(out, [0, 0, 1]))
    up = np.cross(side, out)
    p = [c + (side * np.cos(t) + up * np.sin(t)) * size - out for t in np.radians((0, 90, 180, 270))] + [c + out * high]
    m.solid(p, ((0, 1, 4), (1, 2, 4), (2, 3, 4), (3, 0, 4), (3, 2, 1, 0)), mat)


def hang(T, x, z, back, memo={}):
    """Front (or back) of what a cloth rests on, at x: the furthest skin at this height or above it."""
    key = back, round(z, 1)
    if key not in memo:
        memo[key] = T.cut(z)[1]
    h, best = memo[key], []
    for a, b in h:
        if (a[0] - x) * (b[0] - x) <= 0 and a[0] != b[0]:
            best.append(a[1] + (b[1] - a[1]) * (x - a[0]) / (b[0] - a[0]))
    return (max(best) if back else min(best)) if best else 0


def sheet(m, xs, zs, y, hem, mat, thick=3.5, trim=()):
    """A cloth with body: grid xs by zs, front y(x, z, i); hem = for each column its height, for each cell its tip."""
    near = [[(x, y(x, z, i), z) for i, x in enumerate(xs)] for z in zs]
    ends, tips = hem
    last = [(x, y(x, min(z, zs[-1]), i) , z) for i, (x, z) in enumerate(zip(xs, ends))]
    far = lambda r: [(x, v + thick, z) for x, v, z in r]
    f = [m.add(r) for r in near + [last]]
    g = [m.add(far(r)) for r in near + [last]]
    n = len(xs)
    col = lambda i: trim[i] if trim else mat
    for a, b, flip in ((f, 0, 0), (g, 0, 1)):
        for r, s in zip(a, a[1:-1]):
            for i in range(n - 1):
                m.face([r[i], r[i + 1], s[i + 1], s[i]], col(i))
    t0 = m.add([((xs[i] + xs[i + 1]) / 2 + d, y((xs[i] + xs[i + 1]) / 2, zs[-1], i) - 1, z) for i, (d, z) in enumerate(tips)])
    t1 = m.add([(m.v[k][0], m.v[k][1] + thick, m.v[k][2]) for k in t0])
    for i in range(n - 1):
        for a, t in ((f, t0), (g, t1)):
            m.face([a[-2][i], a[-2][i + 1], a[-1][i + 1], t[i], a[-1][i]], col(i))
        m.face([f[-1][i], t0[i], t1[i], g[-1][i]], col(i))
        m.face([t0[i], f[-1][i + 1], g[-1][i + 1], t1[i]], col(i))
    for i in (0, n - 1):
        for (r, s), (p, q) in zip(zip(f, f[1:]), zip(g, g[1:])):
            m.face([r[i], s[i], q[i], p[i]], col(min(i, n - 2)))
    m.strip(f[0], g[0], mat)


def loincloth(T):
    zs = (846, 800, 755, 690, 610, 520)
    # in front: what it hangs from is the furthest point so far, then it falls straight
    run = {}

    def front(x, z, i):
        k = round(x, 1)
        if k not in run:
            run[k] = {}
            best = 0
            for h in np.arange(860, 505, -5):
                best = min(best, hang(T, x, h, False))
                run[k][h] = best
        base = run[k][max(510, 5 * round(z / 5))]
        fall = np.clip((800 - z) / 260, 0, 1)
        return base - 20 - 3 * fall

    fold = (0, 0, 5, -3, 4, -4, 3, -2, 5, 0, 0)
    def main(x, z, i):
        return front(x, z, i) + fold[i % 11] * np.clip((800 - z) / 160, 0, 1)
    m = Mesh()
    xs = (-91, -76, -56, -36, -16, 4, 22, 36)
    sheet(m, xs, zs, main, ((468, 462, 502, 456, 446, 508, 462, 488), ((-3, 432), (4, 440), (-4, 424), (5, 418), (-5, 404), (4, 436), (-2, 440))), "cloth", trim=("fur",) + ("cloth",) * 6)
    xs2 = (27, 44, 60, 76, 91)
    low = lambda x, z, i: front(x, z, i) + 5.5 * np.clip((800 - z) / 90, 0, 1) + (0, 3, -2, 0, 0)[i] * np.clip((760 - z) / 160, 0, 1)
    sheet(m, xs2, zs, low, ((500, 474, 512, 466, 478), ((2, 456), (-4, 440), (4, 426), (-3, 446))), "cloth", trim=("cloth_dark", "cloth", "cloth", "fur"))
    m.make("LoinclothFront")

    back = {}

    def behind(x, z, i):
        k = round(x, 1)
        if k not in back:
            back[k] = {}
            best = 0
            for h in np.arange(860, 505, -5):
                best = max(best, hang(T, x, h, True))
                back[k][h] = best
        base = back[k][max(510, 5 * round(z / 5))]
        return base + 14 + 2 * np.clip((800 - z) / 260, 0, 1)
    m = Mesh()
    f2 = (0, -4, 4, -3, 4, -4, 0)
    xs = (-48, -33, -16, 0, 16, 33, 48)
    sheet(m, xs, zs, lambda x, z, i: behind(x, z, i) + 5 + f2[i % 7] * np.clip((790 - z) / 160, 0, 1), ((462, 446, 478, 508, 474, 440, 466), ((-4, 406), (4, 432), (5, 458), (-5, 452), (-4, 424), (4, 402))), "cloth", thick=-3.5)
    for s in (-1, 1):
        xs = [s * q for q in ((38, 52, 66, 82) if s > 0 else (82, 66, 52, 38))]
        xs = sorted(xs)
        ends, tips = ((512, 520, 508, 516), ((2, 492), (-2, 500), (3, 480)))
        if s < 0:
            ends, tips = ends[::-1], tuple((-d, z) for d, z in tips[::-1])
        sheet(m, xs, zs[:-1] + (535,), lambda x, z, i: behind(x, z, i) + (0, 2, -2, 0)[i % 4] * np.clip((790 - z) / 160, 0, 1), (ends, tips), "cloth", thick=-3.5)
    m.make("LoinclothBack")


def lay(tree, x, z, off, y=-400):
    hit = tree.ray_cast(Vector((x, y, z)), Vector((0, 1 if y < 0 else -1, 0)))
    return hit[0].y - off if y < 0 else hit[0].y + off


def crossed(T):
    """Two straps from the belt that cross over the cloth, with metal ends."""
    m, b = Mesh(), Mesh()
    for s, (x0, z0), (x1, z1), off in ((1, (-94, 842), (28, 706), 2.5), (-1, (96, 842), (-38, 702), 9)):
        tree = cloth_tree(body_objects("Torso", "Legs") + [bpy.data.objects["OrcFemale" + n] for n in ("Sash", "LoinclothFront")])
        a, e = A([x0, z0], float), A([x1, z1], float)
        d = (e - a) / np.linalg.norm(e - a)
        n = A([-d[1], d[0]])
        if n[1] < 0:
            n = -n
        pts = []
        for t in np.linspace(0, 1, 8):
            c = a + (e - a) * t
            y = min(lay(tree, *(c + n * w), off) for w in (-13, 0, 13))
            pts.append(A([c[0], y, c[1]]))
        for _ in range(2):                          # a strap does not follow every fold
            for i in range(1, 7):
                pts[i][1] = min(pts[i][1], (pts[i - 1][1] + pts[i + 1][1]) / 2 + 0.5)
        side = [A([n[0], 0, n[1]])] * 8
        out = []
        for i in range(8):
            g = pts[min(i + 1, 7)] - pts[max(i - 1, 0)]
            o = np.cross(g, side[0])
            out.append(o if o[1] < 0 else -o)
        m.strap(pts, side, out, 28, 5, "leather")
        for i in (2, 4, 6) if s > 0 else (2, 3, 5):
            stud(m, pts[i] + unit(out[i]) * 5, out[i], 2.8, 1.6, "metal")
        y, o3 = pts[-1][1], A([d[0], 0, d[1]])
        if s < 0:                                   # pointed metal end
            q = [pts[-1] - o3 * 12, pts[-1] + o3 * 6, pts[-1] + o3 * 26, pts[-1] + o3 * 38]
            q = [p + [0, -1.5, 0] for p in q]
            b.strap(q, side[:4], out[-4:], 30, 6.5, "metal", wide=[31, 32, 22, 7])
        else:                                       # half ring
            c = pts[-1] + o3 * 10 + [0, -2, 0]
            ring = [c + side[0] * np.cos(t) * 17 + o3 * np.sin(t) * 19 for t in np.linspace(-0.55, np.pi + 0.55, 9)]
            rad = [unit(p - c) for p in ring]
            b.strap(ring, rad, [(0, -1, 0)] * 9, 11, 6, "metal", wide=[7, 10, 11, 12, 13, 12, 11, 10, 7])
    m.make("CrossedStraps")
    b.make("StrapEnds")


def pouch(T):
    m, b = Mesh(), Mesh()
    a = 132
    c = T.at(a, 850, 17)
    out = unit((T.at(a, 850, 40) - c) * [1, 1, 0])
    side = np.cross([0, 0, 1], out)
    up = unit(A([0, 0, 1]) + out * -0.28 + side * 0.10)      # hangs a little open and askew
    out2 = unit(out - up * (out @ up))
    side = np.cross(up, out2)
    P = lambda x, d, z: c + side * x + out2 * d + up * z

    def box(rows, mat):
        ids = [m.add([P(x, d, z) for x, d in ((-w, f), (-w + 5, g), (w - 5, g), (w, f), (w - 3, 0), (-w + 3, 0))]) for w, f, g, z in rows]
        for p, q in zip(ids, ids[1:]):
            m.strip(p, q, mat, closed=True)
        m.face(ids[0], mat)
        m.face(ids[-1][::-1], mat)
    box(((27, 22, 26, 34), (30, 27, 32, 10), (32, 30, 36, -30), (29, 26, 31, -50)), "leather")
    # flap over top and front
    flap = [[P(x, d, z - (k * abs(x) / 31 * -7 if i == 4 else 0)) for x in (-32, -16, 0, 16, 32)] for i, (d, z, k) in enumerate(((0, 38, 0), (17, 40, 0), (31, 34, 0), (39, 10, 0), (42, -16, 1)))]
    inner = [[p - (out2 * 4 if i > 1 else up * 4) for p in r] for i, r in enumerate(flap)]
    f, g = [m.add(r) for r in flap], [m.add(r) for r in inner]
    for q in (f, g):
        for r, s in zip(q, q[1:]):
            m.strip(r, s, "leather_dark")
    m.strip(f[-1], g[-1], "leather_dark")
    m.strip(f[0], g[0], "leather_dark")
    for i in (0, -1):
        m.strip([r[i] for r in f], [r[i] for r in g], "leather_dark")
    m.strap([P(0, 41, 14), P(0, 44, -8), P(0, 44, -24), P(0, 40, -34)], [side] * 4, [out2] * 4, 11, 3, "leather")
    stud(b, P(0, 47, -12), out2, 5, 3.5, "metal")
    for x in (-17, 17):                             # loops over the belt
        m.strap([P(x, 7, 22), P(x, 9, 36), P(x, 4, 47), P(x, -9, 48)], [side] * 4, [out2, out2, out2 + up, up], 10, 3.5, "leather_dark")
    m.make("Pouch")
    b.make("PouchStud")


# ---------------------------------------------------------------- fur, wraps and boots: for any limb
def ring(L, s, off, n, turn=0.0, tilt=(0, 0), taut=1.0):
    """n points round a limb. tilt = how much higher outside and in front."""
    out = []
    for i in range(n):
        a = 360 / n * (i + turn)
        out.append(L.at(a, s + tilt[0] * np.sin(np.radians(a)) + tilt[1] * np.cos(np.radians(a)), off, taut))
    return out


def cuff(m, L, hi, lo, off, thick, mat, n=12, tilt=(0, 0), low=None):
    """A turned band with visible edges."""
    low = low or tilt
    m.rows([ring(L, hi, off - 7, n, 0, tilt), ring(L, hi, off + thick * 0.7, n, 0, tilt), ring(L, hi - 5, off + thick, n, 0, tilt), ring(L, lo + 5, off + thick, n, 0, low),
            ring(L, lo, off + thick * 0.7, n, 0, low), ring(L, lo + 1, off - 7, n, 0, low)], mat, closed=True)


def fur(m, L, hi, lo, off, n, tilt=(0, 0), length=24, bulge=22, flare=10):
    """A collar of fur: a round roll, and three rows of tufts one over the other."""
    mid = (hi + lo) / 2
    m.rows([ring(L, hi - 8, off - 9, n, 0, tilt), ring(L, hi, off + 6, n, 0, tilt), ring(L, hi - (hi - lo) * 0.28, off + bulge * 0.85, n, 0, tilt),
            ring(L, lo + (hi - lo) * 0.25, off + bulge, n, 0, tilt), ring(L, lo, off + bulge * 0.7, n, 0, tilt), ring(L, lo + 4, off - 7, n, 0, tilt)], ["fur"] * 4 + ["fur_dark"], closed=True)
    t = lambda a: tilt[0] * np.sin(np.radians(a)) + tilt[1] * np.cos(np.radians(a))
    for z, o, turn, size, stick, share in ((lo + 7, off + bulge * 0.66, 0.0, 1.0, flare, 1.0), (lo + (hi - lo) * 0.42, off + bulge * 0.9, 0.5, 0.8, flare * 1.3, 0.45),
                                           (hi - (hi - lo) * 0.2, off + bulge * 0.72, 0.0, 0.62, flare * 1.5, 0.4)):
        for i in range(n):
            if rng.random() > share:
                continue
            a, b = 360 / n * (i + turn), 360 / n * (i + 1 + turn)
            c = a + (b - a) * rng.uniform(0.3, 0.7)
            l = length * size * rng.uniform(0.72, 1.2)
            p, q = L.at(a - 1, z + t(a), o), L.at(b + 1, z + t(b), o)
            tip = L.at(c, z - l + t(c), o + stick * rng.uniform(0.6, 1.3))
            out = unit(L.at(c, z + t(c), o + 10) - L.at(c, z + t(c), o))
            m.tooth(p, q, tip, out, "fur", 0.1)


def lace(m, L, tree, turns, width, thick, mat, off=0.6):
    """Raised strips over what is already there: turns = lists of (angle, height)."""
    for path in turns:
        pts, side, outs = [], [], []
        for a, s in path:
            c, far = L.centre(s), L.at(a, s, 200)
            d = unit(far - c)
            hit = tree.ray_cast(Vector(far), Vector(-d))[0]
            pts.append(A(hit) + d * off)
            outs.append(d)
        for i in range(len(pts)):
            g = pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]
            side.append(np.cross(outs[i], g))
        m.strap(pts, side, outs, width, thick, mat)


def boots(L):
    m = Mesh()
    n = 12
    m.rows([ring(L, 330, -3, n), ring(L, 318, 9, n), ring(L, 262, 10, n), ring(L, 215, 9, n), ring(L, 172, 9, n), ring(L, 138, 10, n), ring(L, 132, 0, n)], "leather", closed=True)
    cuff(m, L, 306, 246, 12, 7, "leather_dark", n)
    lift = lambda a: np.interp(abs((a + 180) % 360 - 180), (0, 60, 120, 180), (124, 108, 96, 90))
    hi = lambda a: np.interp(abs((a + 180) % 360 - 180), (0, 90, 180), (170, 160, 156))
    ang = [360 / n * i for i in range(n)]
    m.rows([[L.at(a, max(hi(a), 124), 6) for a in ang], [L.at(a, hi(a), 17) for a in ang], [L.at(a, hi(a) - 6, 20) for a in ang], [low(L, a, lift(a) + 6, 20) for a in ang], [low(L, a, lift(a), 17) for a in ang],
            [low(L, a, lift(a) + 2, 3) for a in ang]], "leather_dark", closed=True)
    ob = m.make("Boots", True)
    tree = cloth_tree([ob])
    k = Mesh()
    a1 = [(a, z) for a, z in zip(range(-60, 61, 30), np.linspace(243, 173, 5))]     # points on the corners of the boot, so the cord lies on its faces
    turns = [[(k + s * a, z) for a, z in a1] for k in (0, 120, 240) for s in (1, -1)]
    lace(k, L, tree, turns, 6, 2.6, "leather_dark")
    k.make("BootLaces", True)
    f = Mesh()
    fur(f, L, 366, 306, 6, 14, (4, -6), 40, 24, 10)
    f.make("BootFur", True)
    s = Mesh()
    for a in (20, 100):
        c = L.at(a, 135, 20)
        stud(s, c, L.at(a, 135, 40) - c, 5, 2.5, "metal")
    s.make("BootStuds", True)


def low(L, a, z, off):
    """Below the ankle the foot widens; the cuff keeps the width of the ankle."""
    p = L.at(a, max(z, 128), off)
    p[2] = z
    return p


def bracers(L):
    m = Mesh()
    n = 12
    m.rows([ring(L, 868, -3, n), ring(L, 860, 11, n), ring(L, 800, 8, n), ring(L, 750, 7, n), ring(L, 742, -2, n)], "leather_dark", closed=True)
    for hi, lo, off, tilt, turn in ((858, 822, 14, (-7, 4), 0), (832, 796, 9, (8, -5), 0), (804, 768, 8.5, (-7, 5), 0)):
        m.rows([ring(L, hi, off - 4, n, 0, tilt), ring(L, hi - 3, off + 2, n, 0, tilt), ring(L, lo + 3, off + 5, n, 0, tilt), ring(L, lo, off + 3, n, 0, tilt), ring(L, lo + 2, off - 4, n, 0, tilt)], "leather", closed=True)
    # the last turn runs to a point over the back of the hand
    ang = [360 / n * i for i in range(n)]
    point = lambda a: np.interp(abs((a - 90 + 180) % 360 - 180), (0, 30, 60, 100, 180), (704, 716, 732, 738, 740))
    m.rows([[L.at(a, 776, 5) for a in ang], [L.at(a, 774, 14) for a in ang], [L.at(a, 752, 18) for a in ang], [L.at(a, point(a) + 4, 16) for a in ang], [L.at(a, point(a), 13) for a in ang], [L.at(a, point(a) + 3, 1) for a in ang]],
           "leather_dark", closed=True)
    ob = m.make("Bracers", True)
    tree = cloth_tree([ob])
    k = Mesh()
    one = [(a, z) for a, z in zip(range(30, 151, 30), np.linspace(846, 778, 5))]
    two = [(180 - a, z) for a, z in one]
    lace(k, L, tree, [one, two], 5.5, 2.4, "leather_dark")
    k.make("BracerLaces", True)
    f = Mesh()
    fur(f, L, 902, 850, 4, 12, (8, 0), 26, 19, 7)
    f.make("BracerFur", True)


def armbands(L):
    m = Mesh()
    n = 12
    t = (6, 0)
    whole = L.at
    near = lambda a: np.clip((abs((a + 90 + 180) % 360 - 180) - 30) / 60, 0, 1)      # 0 against the ribs
    L.at = lambda a, s, off=0.0, taut=1.0: whole(a, s, off if off <= 0 else off * (0.65 + 0.35 * near(a)), taut)
    cuff(m, L, 1012, 970, 4, 6, "cloth", n, t)
    cuff(m, L, 974, 966, 6, 5, "cloth_dark", n, t)
    m.rows([ring(L, 1024, -3, n, 0, t), ring(L, 1024, 8, n, 0, t), ring(L, 1014, 13, n, 0, t), ring(L, 1004, 11, n, 0, t), ring(L, 1006, 3, n, 0, t)], "fur", closed=True)
    for i in range(n):
        a, b = 360 / n * i, 360 / n * (i + 1)
        q = lambda x: 6 * np.sin(np.radians(x))
        out = unit(L.at((a + b) / 2, 1010, 20) - L.at((a + b) / 2, 1010, 0))
        c = (a + b) / 2 + rng.uniform(-4, 4)
        m.tooth(L.at(a, 1017 + q(a), 9), L.at(b, 1017 + q(b), 9), L.at(c, 1029 + q(c) + rng.uniform(-2, 3), 10), out, "fur", 0.12)
        if i % 2:
            m.tooth(L.at(a, 1010 + q(a), 10), L.at(b, 1010 + q(b), 10), L.at(c, 992 + q(c), 13), out, "fur", 0.15)
    s = 990
    c = L.at(90, s + 6, 10)
    stud(m, c, L.at(90, s, 40) - c, 8, 4, "metal")
    m.make("Armbands", True)
    del L.at


def earrings():
    """Rings on the lower edge of the ear, as on the sheet: a wide one at the lobe, a copper tube between two rings, a thin one."""
    e = bpy.data.objects["OrcFemaleEars"]
    v = A([e.matrix_world @ q.co for q in e.data.vertices]) / K
    front, back = v[[6, 5, 4, 3]], v[[22, 21, 20, 19]]
    line = (front * 0.55 + back * 0.45)
    inner = v[[14, 13, 12, 11]]
    long = np.r_[0, np.cumsum(np.linalg.norm(np.diff(line, axis=0), axis=1))]

    def at(s, table):
        return A([np.interp(s, long, table[:, k]) for k in range(3)])
    m = Mesh()

    def tube(s0, s1, r, mat, thick=3.0, n=7):
        rows = []
        for s, g in ((s0, -thick), (s0, 0), (s1, 0), (s1, -thick)):
            c = at(s, line)
            axis = unit(at(s + 4, line) - at(s - 4, line))
            inn = unit((at(s, inner) - c) - axis * ((at(s, inner) - c) @ axis))
            w = np.cross(axis, inn)
            wide = np.linalg.norm(at(s, front) - at(s, back)) / 2 + r
            c = c + inn * (r * 0.9)
            rows.append([c + w * np.cos(t) * (wide + g) + inn * np.sin(t) * (r * 1.9 + g) for t in np.linspace(0, 2 * np.pi, n, endpoint=False)])
        ids = m.rows(rows, mat, closed=True)
        m.strip(ids[-1], ids[0], mat, closed=True)
    tube(8, 17, 5, "metal")
    tube(31, 34, 5.4, "metal")
    tube(34, 52, 4.2, "copper")
    tube(52, 55, 5.0, "metal")
    tube(66, 69.5, 4.0, "metal")
    # a loose ring through the lobe
    c = at(3, line)
    lobe = c + A([1.5, 0, -11])
    n, k = 9, 4
    rows = []
    for i in range(n):
        t = 2 * np.pi * i / n
        d = A([np.cos(t) * 0.55, np.cos(t) * -0.84, np.sin(t)])
        side = A([0.84, 0.55, 0])
        rows.append([lobe + d * (12 + 2.1 * np.cos(q)) + side * 2.1 * np.sin(q) for q in np.linspace(0, 2 * np.pi, k, endpoint=False)])
    ids = [m.add(r) for r in rows]
    for a, b in zip(ids, ids[1:] + ids[:1]):
        m.strip(a, b, "metal", closed=True)
    m.make("Earrings", True)


def build():
    col = bpy.data.collections.get("Clothes") or bpy.data.collections.new("Clothes")
    if col.name not in bpy.context.scene.collection.children:
        bpy.context.scene.collection.children.link(col)
    for o in list(col.objects):
        me = o.data
        bpy.data.objects.remove(o)
        if me.users == 0:
            bpy.data.meshes.remove(me)
    T = Limb(skin("Torso", "Bust", "Legs"), [(0, 0, 400), (0, -10, 860), (0, 0, 1000), (0, 0, 1150)][1:2])
    half = lambda t: t[(t[:, :, 0] > 1).all(1)]
    arm, leg = half(skin("Arms")), half(skin("Legs", "Feet"))
    hands = lambda z: arm[(np.abs(arm[:, :, 2].mean(1) - z) < 30)].reshape(-1, 3)
    middle = lambda p: (p.min(0) + p.max(0)) / 2
    Arm = Limb(arm, [(*middle(hands(z))[:2], z) for z in (1010, 960, 900, 840, 780, 740, 700)], 75)
    Leg = Limb(leg, [(155, 30, 100), (155, 26, 130), (153, 27, 180), (142, 25, 260), (138, 12, 340), (131, -5, 400)], 130)
    Leg.frame = lambda s: (A([1.0, 0, 0]), A([0, 1.0, 0]), A([0, 0, 1.0]))
    bodice(T)
    bodice_fur(T)
    small_belts(T)
    sash(T)
    belt(T)
    loincloth(T)
    crossed(T)
    pouch(T)
    boots(Leg)
    bracers(Arm)
    armbands(Arm)
    earrings()
    col.hide_render = col.hide_viewport = False
    return sum(len(o.data.polygons) for o in col.objects)


if __name__ == "__main__" and "--" in sys.argv:
    print("CLOTHES", build())
    bpy.ops.wm.save_as_mainfile(filepath=sys.argv[sys.argv.index("--") + 1], copy=True)
