"""UV stage: seams by rule, unwrap, pack.   blender -b --factory-startup --python stages/uv.py -- <recipe>

A seam goes where the model is seen least. Every piece is cut to a disc along its cheapest edges, unwrapped, and cut again from the
point that stretches most until it passes. Mirrored parts and repeated small pieces share one island. Points are never moved.
"""
import heapq
import math
import os
import sys
from collections import defaultdict

import bmesh
import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "lib"))
import common as C
import scene as S

STRETCH = 1.45          # 90 % of a chart's area stays under this ratio
MAX_CUTS = 16
CUTS_PER_TURN = 3
HALVE = 12, 1.9         # turn and stretch from which a chart is cut in two
UNTANGLE = 4            # turn from which a chart that lies over itself is split instead of cut
HIDDEN = 0.05           # openness below this: under hair, inside a garment
HIDDEN_DENSITY = 0.4
CREASE = math.radians(60)
SMALL_HOLE = 0.45       # a hole shorter than this share of the longest rim is left closed
STACK_AREA = 12e-4      # m2: smaller pieces of the same shape share islands
STACK_COPIES = 5


def rays(n=40):
    out = []
    for i in range(n):
        z = 1 - 2 * (i + 0.5) / n
        a = i * math.pi * (3 - 5 ** 0.5)
        s = math.sqrt(1 - z * z)
        d = Vector((math.cos(a) * s, math.sin(a) * s, z))
        out.append((d, 1 + 1.5 * max(0, -d.y) + 0.4 * d.z))      # the front counts more, and above more than below
    return out


class Work:
    """The faces that get an island of their own, as one mesh per set."""

    def __init__(self, r, name, objs):
        self.r, self.name, self.table = r, name, r["sets"][name]
        self.meshes, self.faces = {}, []         # face: (object, polygon, part, side)
        for n in objs:
            o = bpy.data.objects[n]
            me = S.applied(o)
            parts, sides = S.face_parts(me, o, r)
            self.meshes[n] = me
            self.faces += [(n, p.index, parts[p.index], sides[p.index]) for p in me.polygons]
        self.cut = {n: S.triangles(me) for n, me in self.meshes.items()}
        self.co = {n: np.array([v.co[:] for v in me.vertices]) for n, me in self.meshes.items()}
        self.share = {}                          # face -> (face it copies, corner order)
        self.mirrors()
        self.shells()
        self.stacks()

    def poly(self, f):
        return list(self.meshes[f[0]].polygons[f[1]].vertices)

    def points(self, f):
        return self.co[f[0]][self.poly(f)]

    def mirrors(self):
        pats = self.table.get("mirror", [])
        left = {}
        for f in self.faces:
            if f[3] == 1 and C.match(f[2], pats):
                left.setdefault(tuple(np.round(self.points(f).mean(0) / 4e-3).astype(int)), []).append(f)
        miss = 0
        for f in self.faces:
            if f[3] == -1 and C.match(f[2], pats):
                p = self.points(f) * (-1, 1, 1)
                k = np.round(p.mean(0) / 4e-3).astype(int)
                best = None
                for d in np.ndindex(3, 3, 3):
                    for g in left.get(tuple(k + np.array(d) - 1), ()):
                        q = self.points(g)
                        if len(q) == len(p) and g[2] == f[2]:
                            order = [int(((q - x) ** 2).sum(1).argmin()) for x in p]
                            err = np.abs(q[order] - p).max()
                            if len(set(order)) == len(p) and err < 4e-3 and (best is None or err < best[0]):
                                best = (err, g, order)
                if best:
                    self.share[f] = best[1:]
                else:
                    miss += 1
        print("UV", self.name, "mirrored faces", len(self.share), "without a twin", miss)

    def shells(self):
        """Connected pieces of own faces inside one part and side."""
        own = [f for f in self.faces if f not in self.share]
        up = {}

        def root(a):
            while up.setdefault(a, a) != a:
                up[a] = up[up[a]]
                a = up[a]
            return a
        for f in own:
            ks = [(f[0], f[2], f[3] if C.match(f[2], self.table.get("mirror", [])) else 0, v) for v in self.poly(f)]
            for k in ks[1:]:
                up[root(k)] = root(ks[0])
        out = defaultdict(list)
        for f in own:
            out[root((f[0], f[2], f[3] if C.match(f[2], self.table.get("mirror", [])) else 0, self.poly(f)[0]))].append(f)
        self.pieces = list(out.values())

    def stacks(self):
        area = lambda fs: sum(self.meshes[f[0]].polygons[f[1]].area for f in fs)
        seen, keep = defaultdict(list), []
        for fs in self.pieces:
            if area(fs) > self.table.get("stack_area", STACK_AREA):
                keep.append(fs)
                continue
            ids, sig = {}, []
            for f in fs:
                sig.append(tuple(ids.setdefault(v, len(ids)) for v in self.poly(f)) + (self.meshes[f[0]].polygons[f[1]].material_index,))
            twins = seen[(fs[0][2], tuple(sig))]
            if len(twins) < STACK_COPIES:
                twins.append(fs)
                keep.append(fs)
            else:
                size = lambda q: np.ptp(np.concatenate([self.points(f) for f in q]), axis=0)
                t = min(twins, key=lambda q: float(np.abs(np.sort(size(q)) - np.sort(size(fs))).sum()))
                for f, g in zip(fs, t):
                    self.share[f] = (g, list(range(len(self.poly(f)))))
        print("UV", self.name, "pieces", len(self.pieces), "with an island of their own", len(keep))
        self.pieces = keep


class Piece:
    """Adjacency, costs and seams of one connected piece."""

    def __init__(self, w, fs, vis, open_):
        self.fs = fs
        self.f = [[(f[0], v) for v in w.poly(f)] for f in fs]
        self.p = {k: w.co[k[0]][k[1]] for f in self.f for k in f}
        self.t = [w.cut[f[0]][f[1]] for f in fs]
        self.n = [np.array(w.meshes[f[0]].polygons[f[1]].normal) for f in fs]
        self.a = np.array([w.meshes[f[0]].polygons[f[1]].area for f in fs])
        self.ef = defaultdict(list)
        for i, f in enumerate(self.f):
            for a, b in zip(f, f[1:] + f[:1]):
                self.ef[frozenset((a, b))].append(i)
        self.cost, self.bend = {}, {}
        for e, fi in self.ef.items():
            a, b = tuple(e)
            pa, pb = self.p[a], self.p[b]
            self.bend[e] = math.acos(max(-1, min(1, float(self.n[fi[0]] @ self.n[fi[1]])))) if len(fi) == 2 else 0
            c = np.linalg.norm(pa - pb) * (0.06 + (vis[a] + vis[b]) / 2)
            if self.bend[e] > math.radians(45):
                c *= 0.45
            if abs(pa[0]) < 1e-3 and abs(pb[0]) < 1e-3:
                c *= 0.55
            self.cost[e] = c
        self.rim = {e for e, fi in self.ef.items() if len(fi) != 2}
        self.seams, self.filled = set(), set()
        self.vis = vis
        self.hidden = np.zeros(len(self.f), bool)
        self.cover(open_)
        self.creases()
        self.flat(C.lookup(w.table.get("flat", {}), fs[0][2], None))
        self.to_disc()

    def loops(self, edges):
        adj = defaultdict(set)
        for e in edges:
            a, b = tuple(e)
            adj[a].add(b), adj[b].add(a)
        seen, out = set(), []
        for s in adj:
            if s in seen:
                continue
            todo, comp = [s], set()
            while todo:
                x = todo.pop()
                if x not in comp:
                    comp.add(x)
                    todo += adj[x] - comp
            seen |= comp
            out.append(comp)
        return out

    def cover(self, open_):
        """A large region nobody sees becomes a chart of its own, to be drawn smaller."""
        near = defaultdict(list)
        for fi in self.ef.values():
            if len(fi) == 2:
                near[fi[0]].append(fi[1]), near[fi[1]].append(fi[0])
        h = np.array([max(open_[v] for v in f) < HIDDEN * 2 and sum(open_[v] for v in f) / len(f) < HIDDEN for f in self.f])
        for _ in range(3):
            h = np.array([h[i] if not near[i] else (sum(h[j] for j in near[i]) + 0.5 * h[i]) / (len(near[i]) + 0.5) > 0.5 for i in range(len(h))])
        if self.a.sum() < 50e-4:
            return
        for want in (True, False):                               # islands of either kind that are too small join the other
            left = {i for i in range(len(h)) if h[i] == want}
            while left:
                todo, comp = [left.pop()], []
                while todo:
                    i = todo.pop()
                    comp.append(i)
                    todo += [j for j in near[i] if j in left and not left.discard(j)]
                if len(comp) < len(h) and self.a[comp].sum() < max(0.15 * self.a.sum(), 25e-4):
                    h[comp] = not want
        if h.any():
            self.hidden = h
            self.seams |= {e for e, fi in self.ef.items() if len(fi) == 2 and h[fi[0]] != h[fi[1]]}

    def creases(self):
        """Thick cloth: the outside, the rim and the lining are charts of their own."""
        if len(self.f) < 30:
            return
        up = list(range(len(self.f)))

        def root(i):
            while up[i] != i:
                up[i] = up[up[i]]
                i = up[i]
            return i
        for e, fi in self.ef.items():
            if len(fi) == 2 and self.bend[e] < CREASE:
                up[root(fi[0])] = root(fi[1])
        total = self.a.sum()
        while True:
            area, touch = defaultdict(float), defaultdict(lambda: defaultdict(float))
            for i in range(len(self.f)):
                area[root(i)] += self.a[i]
            for e, fi in self.ef.items():
                if len(fi) == 2 and root(fi[0]) != root(fi[1]):
                    a, b = map(root, fi)
                    size = float(np.linalg.norm(self.p[tuple(e)[0]] - self.p[tuple(e)[1]]))
                    touch[a][b] += size
                    touch[b][a] += size
            small = min((r for r in area if area[r] < 0.12 * total and touch[r]), key=area.get, default=None)
            if small is None:
                break
            up[small] = max(touch[small], key=touch[small].get)
        if 1 < len(area) <= 4 and not (self.hidden.any() and not self.hidden.all()):
            self.seams |= {e for e, fi in self.ef.items() if len(fi) == 2 and root(fi[0]) != root(fi[1])}

    def flat(self, way):
        """The recipe may name a side that is a chart of its own: the sole of a foot."""
        if way is None:
            return
        near = defaultdict(list)
        for e, fi in self.ef.items():
            if len(fi) == 2:
                near[fi[0]].append(fi[1]), near[fi[1]].append(fi[0])
        left, best = {i for i, n in enumerate(self.n) if n @ np.array(way) > 0.6}, []
        while left:
            todo, comp = [left.pop()], []
            while todo:
                i = todo.pop()
                comp.append(i)
                todo += [j for j in near[i] if j in left and not left.discard(j)]
            best = max(best, comp, key=lambda c: self.a[c].sum())
        self.seams |= {e for e, fi in self.ef.items() if len(fi) == 2 and (fi[0] in best) != (fi[1] in best)}

    def to_disc(self):
        """Joins the faces across their dearest edges; what is left over, without its dead ends, is the cut."""
        up = list(range(len(self.f)))

        def root(i):
            while up[i] != i:
                up[i] = up[up[i]]
                i = up[i]
            return i
        size = lambda es: sum(float(np.linalg.norm(self.p[tuple(e)[0]] - self.p[tuple(e)[1]])) for e in es)
        rims = [[e for e in self.rim if tuple(e)[0] in c] for c in self.loops(self.rim)]
        longest = max(map(size, rims), default=0)
        filled = self.filled = set()
        for es in rims:
            if size(es) < SMALL_HOLE * longest:                 # eyes and nostrils: a face that is not there
                filled |= set(es)
                up.append(len(up))
                for e in es:
                    up[root(self.ef[e][0])] = root(len(up) - 1)
        left = set()
        inner = [e for e, fi in self.ef.items() if len(fi) == 2 and e not in self.seams]
        for e in sorted(inner, key=lambda e: -self.cost[e]):
            a, b = map(root, self.ef[e])
            if a == b:
                left.add(e)
            else:
                up[a] = b
        fixed = self.seams | (self.rim - filled)
        deg = defaultdict(set)
        for e in left | fixed:
            for v in e:
                deg[v].add(e)
        ends = [v for v in deg if len(deg[v]) == 1]
        while ends:
            v = ends.pop()
            for e in list(deg[v]):
                if len(deg[v]) == 1 and e in left:
                    left.discard(e)
                    for x in e:
                        deg[x].discard(e)
                        if len(deg[x]) == 1:
                            ends.append(x)
        self.seams |= left
        if not self.seams and not self.rim:                     # closed ball: open it from its least seen point to the far end
            a = min(self.p, key=lambda v: self.vis[v])
            b = max(self.p, key=lambda v: float(np.linalg.norm(self.p[v] - self.p[a])))
            self.seams |= set(self.path(b, {a}))

    def path(self, start, goals):
        adj = defaultdict(list)
        for e, c in self.cost.items():
            a, b = tuple(e)
            adj[a].append((b, c, e)), adj[b].append((a, c, e))
        best, back, heap, n = {start: 0}, {}, [(0, 0, start)], 0
        while heap:
            d, _, v = heapq.heappop(heap)
            if v in goals:
                out = []
                while v != start:
                    v, e = back[v]
                    out.append(e)
                return out
            if d > best[v]:
                continue
            for x, c, e in adj[v]:
                if d + c < best.get(x, 1e9):
                    best[x], back[x] = d + c, (v, e)
                    n += 1
                    heapq.heappush(heap, (d + c, n, x))
        return []

    def open_points(self):
        """Points a cut may start from. The rim of a closed hole counts only once a cut has reached it."""
        cut = {v for e in self.seams | (self.rim - self.filled) for v in e}
        for c in self.loops(self.filled):
            if c & cut:
                cut |= c
        return cut


def singular(p3, p2):
    """Largest and smallest stretch of a triangle's map from space to UV."""
    e1, e2 = p3[1] - p3[0], p3[2] - p3[0]
    x = np.linalg.norm(e1)
    if x < 1e-9:
        return 1, 1, 0
    u = e1 / x
    n = np.cross(e1, e2)
    area = np.linalg.norm(n) / 2
    if area < 1e-12:
        return 1, 1, 0
    v = np.cross(n / (2 * area), u)
    m = np.linalg.inv(np.array([[x, e2 @ u], [0, e2 @ v]]))
    s = np.linalg.svd(np.array([p2[1] - p2[0], p2[2] - p2[0]]).T @ m, compute_uv=False)
    return s[0], s[1], area


def stretch(faces3, faces2, cuts):
    """Per face: worst ratio against the mean scale of the chart, and area."""
    out = []
    for p3, p2, ts in zip(faces3, faces2, cuts):
        rows = [singular(p3[t], p2[t]) for t in ts]
        out.append(rows)
    a = np.array([t for rows in out for t in rows])
    scale = math.sqrt((a[:, 0] * a[:, 1] * a[:, 2]).sum() / max(a[:, 2].sum(), 1e-12)) or 1
    x, w = np.maximum(a[:, 0] / scale, scale / np.maximum(a[:, 1], 1e-9)), np.maximum(a[:, 2], 1e-12)
    face = np.repeat(np.arange(len(out)), [len(rows) for rows in out])
    area = np.bincount(face, w)
    return np.bincount(face, np.minimum(x, 50) * w) / area, area


def quantile(x, w, q):
    o = np.argsort(x)
    c = np.cumsum(w[o])
    return float(x[o][np.searchsorted(c, q * c[-1])])


def visibility(w):
    pts, tris = [], []
    for n, me in w.meshes.items():
        k = len(pts)
        pts += [v.co.copy() for v in me.vertices]
        tris += [[k + i for i in p.vertices] for p in me.polygons]
    tree = BVHTree.FromPolygons(pts, tris)
    out, raw, dirs = {}, {}, rays()
    for n, me in w.meshes.items():
        for v in me.vertices:
            s = t = 0
            for d, k in dirs:
                c = v.normal.dot(d)
                if c > 0.05:
                    t += c * k
                    if tree.ray_cast(v.co + v.normal * 2e-3 + d * 1e-3, d, 1.2)[0] is None:
                        s += c * k
            raw[(n, v.index)] = s / t if t else 0
            out[(n, v.index)] = (s / t if t else 0) * (0.35 + 0.65 * max(0, 0.6 - 0.6 * v.normal.y + 0.2 * v.normal.z))
    return out, raw


def charts(piece):
    """Faces of the piece grouped by its seams."""
    up = list(range(len(piece.f)))

    def root(i):
        while up[i] != i:
            up[i] = up[up[i]]
            i = up[i]
        return i
    for e, fi in piece.ef.items():
        if len(fi) == 2 and e not in piece.seams:
            up[root(fi[0])] = root(fi[1])
    out = defaultdict(list)
    for i in range(len(piece.f)):
        out[root(i)].append(i)
    return list(out.values())


def build(w, pieces):
    """One mesh with every own face; the pieces stay apart."""
    ids, pts, faces, src = {}, [], [], []
    for k, q in enumerate(pieces):
        for i, f in enumerate(q.f):
            for v in f:
                if (k, v) not in ids:
                    ids[(k, v)] = len(pts)
                    pts.append(q.p[v])
            faces.append([ids[(k, v)] for v in f])
            src.append((k, i))
    me = bpy.data.meshes.new("uvwork")
    me.from_pydata(pts, [], faces)
    me.uv_layers.new(name="UVMap")
    o = bpy.data.objects.new("uvwork", me)
    bpy.context.scene.collection.objects.link(o)
    return o, ids, src


def edit(o, *ops, only=None):
    """Runs operators on every face, or on the faces listed."""
    for x in bpy.context.view_layer.objects:
        x.select_set(False)
    bpy.context.view_layer.objects.active = o
    o.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT" if only is None else "DESELECT")
    if only is not None:
        bpy.context.tool_settings.mesh_select_mode = (False, False, True)
        bm = bmesh.from_edit_mesh(o.data)
        bm.faces.ensure_lookup_table()
        for i in only:
            bm.faces[i].select_set(True)
        bmesh.update_edit_mesh(o.data)
    bpy.ops.uv.select_all(action="SELECT")
    for f in ops:
        f()
    bpy.ops.object.mode_set(mode="OBJECT")


def read(o):
    a = np.empty(len(o.data.loops) * 2, np.float32)
    o.data.uv_layers[0].uv.foreach_get("vector", a)
    return a.reshape(-1, 2).astype(float)


def crosses(q, ch, uvs):
    """Two boundary edges of the chart cross: it lies over itself."""
    turned = [sum(x[0] * y[1] - x[1] * y[0] for x, y in zip(uvs[i], np.roll(uvs[i], -1, 0))) / 2 for i in ch]
    if min(-min(turned), max(turned)) > 1e-3 * abs(sum(turned)):
        return True                                             # a face folded back
    segs = []
    inside = set(ch)
    for i in ch:
        f = q.f[i]
        for j, (a, b) in enumerate(zip(f, f[1:] + f[:1])):
            e = frozenset((a, b))
            if e in q.seams or len([x for x in q.ef[e] if x in inside]) < 2:
                segs.append((uvs[i][j], uvs[i][(j + 1) % len(f)]))
    s = np.array(segs)
    if len(s) < 4:
        return False
    p, d = s[:, 0], s[:, 1] - s[:, 0]
    den = d[:, None, 0] * d[None, :, 1] - d[:, None, 1] * d[None, :, 0]
    r = p[None] - p[:, None]
    with np.errstate(all="ignore"):
        t = (r[..., 0] * d[None, :, 1] - r[..., 1] * d[None, :, 0]) / den
        u = (r[..., 0] * d[:, None, 1] - r[..., 1] * d[:, None, 0]) / den
    e = 1e-3
    return bool(((np.abs(den) > 1e-14) & (t > e) & (t < 1 - e) & (u > e) & (u < 1 - e)).any())


def halve(q, ch):
    """Last resort: two shells, as the back and the palm of a hand; a chart that has one side only is cut across."""
    mid = np.array([np.mean([q.p[v] for v in q.f[i]], axis=0) for i in ch])
    c = mid - (mid * q.a[ch][:, None]).sum(0) / q.a[ch].sum()
    axes = np.linalg.svd(c * np.sqrt(q.a[ch])[:, None], full_matrices=False)[2]
    front = np.array([q.n[i] for i in ch]) @ axes[2] > 0
    share = q.a[ch][front].sum() / q.a[ch].sum()
    side = dict(zip(ch, front if 0.2 < share < 0.8 else c @ axes[0] > 0))
    return {e for e, fi in q.ef.items() if len(fi) == 2 and e not in q.seams and fi[0] in side and fi[1] in side and side[fi[0]] != side[fi[1]]}


def untangle(q, ch, uvs):
    """Seams that take off the part of a chart that lies over the rest: grown from its middle, a face that finds its place taken stays out."""
    all_ = np.concatenate(list(uvs.values()))
    lo, k = all_.min(0), 800 / np.ptp(all_, axis=0).max()
    grid = np.zeros((802, 802), bool)

    def cells(f):
        out = []
        for j in range(1, len(f) - 1):
            p = (f[[0, j, j + 1]] - lo) * k
            a, b = np.floor(p.min(0)).astype(int), np.ceil(p.max(0)).astype(int) + 1
            x, y = np.meshgrid(np.arange(a[0], b[0]), np.arange(a[1], b[1]))
            den = (p[1, 1] - p[2, 1]) * (p[0, 0] - p[2, 0]) + (p[2, 0] - p[1, 0]) * (p[0, 1] - p[2, 1])
            if abs(den) < 1e-9:
                continue
            u = ((p[1, 1] - p[2, 1]) * (x - p[2, 0]) + (p[2, 0] - p[1, 0]) * (y - p[2, 1])) / den
            v = ((p[2, 1] - p[0, 1]) * (x - p[2, 0]) + (p[0, 0] - p[2, 0]) * (y - p[2, 1])) / den
            e = 0.5 / max(math.sqrt(abs(den)), 1)
            m = (u > e) & (v > e) & (1 - u - v > e)
            out.append(np.stack([y[m], x[m]], 1))
        return np.concatenate(out) if out else np.zeros((0, 2), int)
    near = defaultdict(list)
    inside = set(ch)
    for e, fi in q.ef.items():
        if len(fi) == 2 and e not in q.seams and fi[0] in inside and fi[1] in inside:
            near[fi[0]].append(fi[1]), near[fi[1]].append(fi[0])
    mid = sum(uvs[i].mean(0) * q.a[i] for i in ch) / q.a[ch].sum()
    start = min(ch, key=lambda i: float(np.linalg.norm(uvs[i].mean(0) - mid)))
    todo, n, seen, kept = [(0, 0, start)], 0, {start}, set()
    while todo:
        d, _, i = heapq.heappop(todo)
        c = cells(uvs[i])
        if len(c) and grid[c[:, 0], c[:, 1]].mean() > 0.02:
            seen.discard(i)
            continue
        grid[c[:, 0], c[:, 1]] = True
        kept.add(i)
        for j in near[i]:
            if j not in seen:
                seen.add(j)
                n += 1
                heapq.heappush(todo, (d + float(np.linalg.norm(uvs[i].mean(0) - uvs[j].mean(0))), n, j))
    return {e for e, fi in q.ef.items() if len(fi) == 2 and e not in q.seams and fi[0] in inside and fi[1] in inside and (fi[0] in kept) != (fi[1] in kept)}


def unwrap(w, pieces):
    o, ids, src = build(w, pieces)
    loop = [p.loop_start for p in o.data.polygons]
    index = {k: i for i, k in enumerate(src)}
    edge = {frozenset(e.vertices): e.index for e in o.data.edges}
    best = {}
    active = set(range(len(pieces)))
    for turn in range(MAX_CUTS + 1):
        for k, q in enumerate(pieces):
            for e in q.seams:
                a, b = tuple(e)
                o.data.edges[edge[frozenset((ids[(k, a)], ids[(k, b)]))]].use_seam = True
        edit(o, lambda: bpy.ops.uv.unwrap(method="MINIMUM_STRETCH", iterations=40, no_flip=True, margin=0.002, fill_holes=True),
             only=[j for j, (k, i) in enumerate(src) if k in active])
        uv = read(o)
        again = set()
        for k in sorted(active):
            q = pieces[k]
            for ch in charts(q):
                uvs = {i: uv[loop[index[(k, i)]]: loop[index[(k, i)]] + len(q.f[i])] for i in ch}
                bad, area = stretch([np.array([q.p[v] for v in q.f[i]]) for i in ch], [uvs[i] for i in ch], [q.t[i] for i in ch])
                worst = quantile(bad, area, 0.9)
                over = crosses(q, ch, uvs)
                if over and turn >= UNTANGLE and turn < MAX_CUTS:
                    more = untangle(q, ch, uvs)
                    if more:
                        q.seams |= more
                        again.add(k)
                        continue
                if HALVE[0] <= turn < MAX_CUTS and worst > HALVE[1] and not q.hidden[ch].any() and len(ch) > 3:
                    q.seams |= halve(q, ch)
                    again.add(k)
                    continue
                if (worst > (STRETCH if not q.hidden[ch].any() else 2) or over) and turn < MAX_CUTS and len(ch) > 3:
                    at, on = defaultdict(float), q.open_points()
                    for i, b, a in zip(ch, bad, area):
                        for v in q.f[i]:
                            if v not in on:
                                at[v] += (b - 1) * math.sqrt(a)
                    done = []
                    for v in sorted(at, key=at.get, reverse=True):
                        if at[v] < 0.35 * at[max(at, key=at.get)] or len(done) == CUTS_PER_TURN:
                            break
                        if all(np.linalg.norm(q.p[v] - q.p[x]) > 0.25 * np.linalg.norm(np.ptp(np.array(list(q.p.values())), axis=0)) for x in done):
                            q.seams |= set(q.path(v, q.open_points()))
                            done.append(v)
                            again.add(k)
        print("UV", w.name, "turn", turn, "pieces to cut again", len(again))
        if os.environ.get("TELL"):
            print("UV cut again", [pieces[k].fs[0][0] + ":" + pieces[k].fs[0][2] for k in again])
        if not again or turn == MAX_CUTS:
            for k, q in enumerate(pieces):
                for ch in charts(q):
                    bad, area = stretch([np.array([q.p[v] for v in q.f[i]]) for i in ch], [uv[loop[index[(k, i)]]: loop[index[(k, i)]] + len(q.f[i])] for i in ch], [q.t[i] for i in ch])
                    if quantile(bad, area, 0.9) > STRETCH and area.sum() > 20e-4:
                        print("UV", w.name, "stretch left", q.fs[0][0], q.fs[0][2], round(quantile(bad, area, 0.9), 2), "hidden" if q.hidden[ch].all() else "")
        if not again:
            break
        active = again
    return o, src, index, loop


def finish(w, pieces, o, src, index, loop):
    """Upright charts, asked density, packing."""
    uv = read(o)
    dens = w.table.get("density", {})
    labels = np.empty(len(src), int)
    n = 0
    for k, q in enumerate(pieces):
        for ch in charts(q):
            corners = np.concatenate([np.arange(loop[index[(k, i)]], loop[index[(k, i)]] + len(q.f[i])) for i in ch])
            p3 = np.concatenate([[q.p[v] for v in q.f[i]] for i in ch])
            p2 = uv[corners]
            c = p2 - p2.mean(0)
            g = np.linalg.lstsq(c, p3[:, 2] - p3[:, 2].mean(), rcond=None)[0]
            if np.linalg.norm(g) > 1e-9:
                g /= np.linalg.norm(g)
                c = np.stack([c @ (g[1], -g[0]), c @ g], 1)
            a2 = sum(abs(sum(x[0] * y[1] - x[1] * y[0] for x, y in zip(f, np.roll(f, -1, 0)))) / 2
                     for f in (uv[loop[index[(k, i)]]: loop[index[(k, i)]] + len(q.f[i])] for i in ch))
            c *= math.sqrt(sum(q.a[i] for i in ch) / max(a2, 1e-12)) * C.lookup(dens, q.fs[0][2], 1.0)
            c *= HIDDEN_DENSITY if q.hidden[ch].all() else 1
            uv[corners] = c + (n % 40 * 3, n // 40 * 3)
            for i in ch:
                labels[index[(k, i)]] = n
            n += 1
    o.data.uv_layers[0].uv.foreach_set("vector", uv.astype(np.float32).ravel())
    pad = w.table["padding"] / w.table["size"]
    edit(o, lambda: bpy.ops.uv.pack_islands(rotate=True, rotate_method=os.environ.get("ROT", w.table.get("rotate", "CARDINAL")), scale=True, margin_method="FRACTION", margin=pad, shape_method="CONCAVE"))
    after = read(o)
    print("UV", w.name, "charts", n, "coverage", round(sum(abs(sum(x[0] * y[1] - x[1] * y[0] for x, y in zip(f, np.roll(f, -1, 0)))) / 2
          for f in (after[p.loop_start:p.loop_start + p.loop_total] for p in o.data.polygons)), 3))
    return read(o), labels


def main(name):
    r = C.recipe(name)
    sets = S.open_model(r)
    out = {}
    for s in r["sets"]:
        w = Work(r, s, [n for n, t in sets.items() if t == s])
        vis, open_ = visibility(w)
        pieces = [Piece(w, fs, vis, open_) for fs in w.pieces]
        o, src, index, loop = unwrap(w, pieces)
        uv, labels = finish(w, pieces, o, src, index, loop)
        dark = {int(labels[j]) for j, (k, i) in enumerate(src) if pieces[k].hidden[i]}
        where = {pieces[k].fs[i]: (loop[j], int(labels[j])) for j, (k, i) in enumerate(src)}
        for n, me in w.meshes.items():
            table, chart, owner = np.zeros((len(me.loops), 2), np.float32), np.empty(len(me.polygons), np.int32), np.ones(len(me.polygons), bool)
            faces = {f[1]: f for f in w.faces if f[0] == n}
            for p in me.polygons:
                f = faces[p.index]
                g, order = w.share.get(f, (f, list(range(p.loop_total))))
                while g in w.share:
                    g2, o2 = w.share[g]
                    g, order = g2, [o2[i] for i in order]
                at, chart[p.index] = where[g]
                owner[p.index] = g == f
                for c, i in enumerate(order):
                    table[p.loop_start + c] = uv[at + i]
            out[n + "/uv"], out[n + "/chart"], out[n + "/owner"] = table, chart, owner
            out[n + "/hidden"] = np.array(sorted({int(c) for c in chart if c in dark}), np.int32)
            out[n + "/topology"] = np.array(S.topology(me))
        bpy.data.objects.remove(o)
    np.savez_compressed(os.environ.get("OUT", C.work(name, "maps", "uv.npz")), **out)


if __name__ == "__main__":
    main(sys.argv[sys.argv.index("--") + 1])
