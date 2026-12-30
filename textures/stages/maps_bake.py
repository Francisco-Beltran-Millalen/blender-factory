"""Map stage, Blender half: geometry as arrays, and what needs rays baked with Cycles.
    blender -b --factory-startup --python stages/maps_bake.py -- <recipe>
"""
import math
import os
import sys
import time
from collections import defaultdict

import bpy
import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "lib"))
import common as C
import scene as S

HARD = math.cos(math.radians(50))


def weld(co):
    """Index of the merged point of every vertex."""
    _, inv = np.unique(np.round(co / 2e-5).astype(np.int64), axis=0, return_inverse=True)
    return inv.ravel()


def unit(v):
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-12)


def geometry(meshes, uvs, r):
    """Every triangle of a set, with normals of the welded surface so that neighbours modules agree at their port."""
    co = np.concatenate([[v.co[:] for v in me.vertices] for me in meshes.values()])
    first, k = {}, 0
    for n, me in meshes.items():
        first[n] = k
        k += len(me.vertices)
    ids = weld(co)
    m = ids.max() + 1
    point = np.zeros((m, 3))
    point[ids] = co
    zones = sorted({x.name for me in meshes.values() for x in me.materials if x})
    fn, fa, fv, fz, fo, fl = [], [], [], [], [], []
    names = list(meshes)
    cut = {n: S.triangles(me) for n, me in meshes.items()}
    for n, me in meshes.items():
        for p in me.polygons:
            fn.append(p.normal[:]), fa.append(p.area)
            fv.append([ids[first[n] + v] for v in p.vertices])
            fz.append(zones.index(me.materials[p.material_index].name) if me.materials else 0)
            fo.append(names.index(n)), fl.append((n, p.index, p.loop_start))
    fn, fa = np.array(fn), np.array(fa)
    vn = np.zeros((m, 3))
    edges = defaultdict(list)
    for i, f in enumerate(fv):
        q = point[f]
        for j, v in enumerate(f):
            a, b = q[j - 1] - q[j], q[(j + 1) % len(f)] - q[j]
            w = math.acos(np.clip(a @ b / max(np.linalg.norm(a) * np.linalg.norm(b), 1e-12), -1, 1))
            vn[v] += fn[i] * w
            edges[tuple(sorted((v, f[(j + 1) % len(f)])))].append((i, j))
    vn = unit(vn)
    e = np.array(list(edges))
    size = np.linalg.norm(point[e[:, 0]] - point[e[:, 1]], axis=1)
    deg = np.bincount(e.ravel(), minlength=m)

    def spread(x, steps):
        for _ in range(steps):
            s = np.zeros_like(x)
            np.add.at(s, e[:, 0], x[e[:, 1]])
            np.add.at(s, e[:, 1], x[e[:, 0]])
            x = 0.4 * x + 0.6 * s / np.maximum(deg, 1).reshape((-1,) + (1,) * (x.ndim - 1))
        return x
    broad = unit(spread(vn, 6))
    # how much a point stands out of its neighbourhood, over the length of its edges: + ridge, - valley
    d = np.zeros(m)
    c = ((vn[e[:, 1]] - vn[e[:, 0]]) * (point[e[:, 1]] - point[e[:, 0]])).sum(1) / np.maximum(size, 1e-6)
    np.add.at(d, e[:, 0], c), np.add.at(d, e[:, 1], c)
    convex = spread(d / np.maximum(deg, 1), 1)

    tri, seg = defaultdict(list), []
    for i, f in enumerate(fv):
        n, p, start = fl[i]
        uv = uvs[n + "/uv"][start:start + len(f)]
        for t in cut[n][p]:
            tri["uv"].append(uv[t]), tri["pos"].append(point[f][t]), tri["nrm"].append(vn[f][t]), tri["broad"].append(broad[f][t])
            tri["convex"].append(convex[f][t]), tri["zone"].append(fz[i]), tri["object"].append(fo[i])
            tri["chart"].append(uvs[n + "/chart"][p]), tri["owner"].append(uvs[n + "/owner"][p]), tri["poly"].append(i)
    # a sharp edge round a scrap of its own shell is modelling, not a hem
    up, whole = list(range(len(fv))), list(range(len(fv)))

    def root(u, i):
        while u[i] != i:
            u[i] = u[u[i]]
            i = u[i]
        return i
    for k, fs in edges.items():
        for (a, _), (b, _) in zip(fs, fs[1:]):
            whole[root(whole, a)] = root(whole, b)
            if len(fs) == 2 and fz[a] == fz[b] and fn[a] @ fn[b] >= HARD:
                up[root(up, a)] = root(up, b)
    region, shell = np.array([root(up, i) for i in range(len(fv))]), np.array([root(whole, i) for i in range(len(fv))])
    ra, sa = np.bincount(region, fa, len(fv))[region], np.bincount(shell, fa, len(fv))[shell]
    scrap = ra < 0.04 * sa
    hard = defaultdict(int)
    for k, fs in edges.items():
        if len(fs) != 2:
            hard[k] = 1                                                       # open rim
        elif fz[fs[0][0]] != fz[fs[1][0]]:
            hard[k] = 2                                                       # another material
        elif fn[fs[0][0]] @ fn[fs[1][0]] < HARD and not (scrap[fs[0][0]] or scrap[fs[1][0]]):
            hard[k] = 3                                                       # sharp corner
        if hard[k]:
            for i, j in fs:
                n, p, start = fl[i]
                if uvs[n + "/owner"][p]:
                    a = uvs[n + "/uv"][start:start + len(fv[i])]
                    seg.append((*a[j], *a[(j + 1) % len(a)], hard[k], uvs[n + "/chart"][p]))
    out = {k: np.array(v) for k, v in tri.items()}
    out["hard"], out["zones"], out["objects"] = np.array(seg), np.array(zones), np.array(names)
    out["ports"] = ports(fv, fl, fo, uvs, point)
    return out


def ports(fv, fl, fo, uvs, point):
    """Corners of different objects on the same point: their colours must agree."""
    at = defaultdict(dict)
    for i, f in enumerate(fv):
        n, p, start = fl[i]
        for j, v in enumerate(f):
            at[v].setdefault(fo[i], uvs[n + "/uv"][start + j])
    rows = []
    for v, by in at.items():
        ks = sorted(by)
        rows += [(ks[0], k, *by[ks[0]], *by[k], *point[v]) for k in ks[1:]]
    return np.array(rows).reshape(-1, 9)


def join(meshes, uvs, own):
    pts, faces, uv, k = [], [], [], 0
    for n, me in meshes.items():
        for p in me.polygons:
            if bool(uvs[n + "/owner"][p.index]) == own:
                faces.append([k + v for v in p.vertices])
                uv.append(uvs[n + "/uv"][p.loop_start:p.loop_start + p.loop_total])
        pts += [v.co[:] for v in me.vertices]
        k += len(me.vertices)
    me = bpy.data.meshes.new("bake")
    me.from_pydata(pts, [], faces)
    me.polygons.foreach_set("use_smooth", [True] * len(faces))
    if own:
        me.uv_layers.new(name="UVMap").uv.foreach_set("vector", np.concatenate(uv).astype(np.float32).ravel())
    o = bpy.data.objects.new("bake", me)
    bpy.context.scene.collection.objects.link(o)
    return o


def shader(img):
    m = bpy.data.materials.new("bake")
    m.use_nodes = True
    t = m.node_tree
    t.nodes.clear()
    new = t.nodes.new
    tex, emit, bsdf, out, geo = (new(k) for k in ("ShaderNodeTexImage", "ShaderNodeEmission", "ShaderNodeBsdfDiffuse",
                                                  "ShaderNodeOutputMaterial", "ShaderNodeNewGeometry"))
    tex.image = img
    t.nodes.active = tex

    def ao(dist, inside=False):
        n = new("ShaderNodeAmbientOcclusion")
        n.samples, n.inside = 8, inside
        n.inputs["Distance"].default_value = dist
        return n.outputs["AO"]

    def bevel(radius):
        n = new("ShaderNodeBevel")
        n.samples = 8
        n.inputs["Radius"].default_value = radius
        return n.outputs["Normal"]

    def edge(radius):
        d = new("ShaderNodeVectorMath")
        d.operation = "DOT_PRODUCT"
        t.links.new(bevel(radius), d.inputs[0])
        t.links.new(geo.outputs["Normal"], d.inputs[1])
        return d.outputs["Value"]

    def use(kind, *a):
        if kind == "round":
            t.links.new(bevel(*a), bsdf.inputs["Normal"])
            t.links.new(bsdf.outputs[0], out.inputs[0])
            return "NORMAL"
        t.links.new({"ao": ao, "edge": edge}[kind](*a), emit.inputs["Color"])
        t.links.new(emit.outputs[0], out.inputs[0])
        return "EMIT"
    return m, use


def main(name):
    r = C.recipe(name)
    sets = S.open_model(r)
    work = C.work(name, "maps")
    uvs = dict(np.load(os.path.join(work, "uv.npz")))
    meshes = {s: {n: S.applied(bpy.data.objects[n]) for n, t in sets.items() if t == s} for s in r["sets"]}
    for s in meshes:
        for n, me in meshes[s].items():
            assert str(uvs[n + "/topology"]) == S.topology(me), f"{n} changed since its UVs were made: run the uv stage"
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.use_denoising = False
    sc.cycles.seed = 0
    sc.render.bake.use_clear = True
    sc.render.bake.margin = 2
    k = r.get("scale", 1.0)
    for s, ms in meshes.items():
        g = geometry(ms, uvs, r)
        np.savez_compressed(os.path.join(work, s + "_geometry.npz"), **g)
        if "geometry" in sys.argv:
            continue
        size = r["sets"][s].get("bake_size", 1024)
        img = bpy.data.images.new("bake", size, size, alpha=False, float_buffer=True)
        img.colorspace_settings.name = "Non-Color"
        mat, use = shader(img)
        low = join(ms, uvs, True)
        low.data.materials.append(mat)
        rest = [join(ms, uvs, False)]
        around = r["sets"][s].get("around", [])
        others = [join(meshes[t], uvs, own) for t in meshes if t != s for own in (True, False)]
        for o in bpy.data.objects:
            o.select_set(o is low)
        bpy.context.view_layer.objects.active = low
        jobs = dict(ao=("ao", 0.25 * k), form=("ao", 0.07 * k), cavity=("ao", 0.015 * k), thickness=("ao", 0.08 * k, True),
                    edge=("edge", 0.006 * k), round=("round", 0.006 * k))
        if others:
            jobs["contact"] = ("ao", 0.10 * k)
        maps = {}
        for j, a in jobs.items():
            for o in others:
                o.hide_render = not (j == "contact" or around)
            sc.cycles.samples = 24
            t = time.time()
            bpy.ops.object.bake(type=use(*a), normal_space="TANGENT")
            px = np.empty(size * size * 4, np.float32)
            img.pixels.foreach_get(px)
            px = px.reshape(size, size, 4)
            maps[j] = (px[..., :3] if j == "round" else px[..., 0]).astype(np.float16)
            print("MAP", s, j, round(time.time() - t, 1), "s")
        np.savez_compressed(os.path.join(work, s + "_rays.npz"), **maps)
        for o in [low, *rest, *others]:
            bpy.data.objects.remove(o)


if __name__ == "__main__":
    main(sys.argv[sys.argv.index("--") + 1])
