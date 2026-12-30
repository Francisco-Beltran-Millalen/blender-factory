"""Reads a model into plain arrays, modifiers applied, in world space. Never changes the file it reads."""
import math
import os
import sys

import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C


def open_model(r):
    bpy.ops.wm.open_mainfile(filepath=os.path.join(C.REPO, r["model"]), load_ui=False)
    pats = [(s, p) for s, t in r["sets"].items() for p in t["objects"]]
    out = {}
    for o in sorted(bpy.data.objects, key=lambda o: o.name):
        if o.type != "MESH":
            continue
        names = [o.name] + [c.name for c in o.users_collection]
        for s, p in pats:
            if any(C.match(n, [p]) for n in names):
                out[o.name] = s
                break
    show(out)
    if "palette" in r:
        palette_ids(out, r["palette"])
    return out


def palette_ids(names, columns):
    """A model painted from a palette picture: the column a face lies on is its material."""
    mats = [bpy.data.materials.new(c) for c in columns]
    for me in {bpy.data.objects[n].data for n in names}:
        uv = me.uv_layers[0].uv
        at = [int(sum(uv[i].vector[0] for i in p.loop_indices) / p.loop_total * len(columns)) for p in me.polygons]
        me.materials.clear()
        for m in mats:
            me.materials.append(m)
        me.polygons.foreach_set("material_index", at)


def show(names):
    def walk(layer):
        layer.exclude = layer.hide_viewport = False
        layer.collection.hide_viewport = layer.collection.hide_render = False
        for c in layer.children:
            walk(c)
    walk(bpy.context.view_layer.layer_collection)
    for n in names:
        o = bpy.data.objects[n]
        o.hide_viewport = o.hide_render = False
        o.hide_set(False)
    bpy.context.view_layer.update()


def applied(o):
    """The object's mesh with its modifiers, except the armature, as a new mesh in world space."""
    for m in o.modifiers:
        if m.type == "ARMATURE":
            m.show_viewport = False
    dg = bpy.context.evaluated_depsgraph_get()
    dg.update()
    me = bpy.data.meshes.new_from_object(o.evaluated_get(dg), preserve_all_data_layers=True, depsgraph=dg)
    if o.matrix_world.determinant() < 0:
        me.flip_normals()
    me.transform(o.matrix_world)
    one_way(me, o.name)
    return me


def faces_in(me, comp, sign):
    """Do the normals run into the piece itself more often than the way back does?"""
    at = {v: k for k, v in enumerate({v for i in comp for v in me.polygons[i].vertices})}
    tree = BVHTree.FromPolygons([me.vertices[v].co for v in at], [[at[v] for v in me.polygons[i].vertices] for i in comp])
    ahead = behind = 0.0
    for i, w in zip(comp, sign):
        q = me.polygons[i]
        for way in (1, -1):
            d = q.normal * w * way
            if tree.ray_cast(q.center + d * 1e-4, d)[0] is not None:
                ahead, behind = (ahead + q.area, behind) if way == 1 else (ahead, behind + q.area)
    return ahead > 1.5 * behind


def one_way(me, name=""):
    """Faces wound against their neighbours are turned to agree with the larger part of their piece. No point moves."""
    at = {}
    for p in me.polygons:
        v = list(p.vertices)
        for a, b in zip(v, v[1:] + v[:1]):
            at.setdefault((min(a, b), max(a, b)), []).append((p.index, a < b))
    near = {}
    for q in at.values():
        if len(q) == 2:
            (i, s), (j, t) = q
            near.setdefault(i, []).append((j, s != t)), near.setdefault(j, []).append((i, s != t))
    side, turn, inside = {}, [], 0
    for p in me.polygons:
        if p.index in side:
            continue
        side[p.index], todo, comp = True, [p.index], []
        while todo:
            i = todo.pop()
            comp.append(i)
            for j, same in near.get(i, ()):
                if j not in side:
                    side[j] = side[i] == same
                    todo.append(j)
        area = [sum(me.polygons[i].area for i in comp if side[i] == w) for w in (True, False)]
        keep = area[0] >= area[1]
        # a piece that encloses a volume and gets a negative one is inside out as a whole
        vol = 0.0
        mid = sum((me.polygons[i].center * me.polygons[i].area for i in comp), Vector()) / max(sum(area), 1e-12)
        for i in comp:
            q = me.polygons[i]
            vol += (q.center - mid).dot(q.normal) * q.area / 3 * (1 if side[i] == keep else -1)
        if vol < -0.12 * sum(area) ** 1.5 / (6 * math.pi ** 0.5) and faces_in(me, comp, [1 if side[i] == keep else -1 for i in comp]):
            keep = not keep
            inside += 1
        turn += [i for i in comp if side[i] != keep]
    for i in turn:
        me.polygons[i].flip()
    if turn:
        me.update()
        print("WINDING", name, "faces turned", len(turn), "pieces inside out", inside)


def triangles(me):
    """Corners of the triangles of every polygon, as Blender and glTF cut them."""
    me.calc_loop_triangles()
    out = [[] for _ in me.polygons]
    for t in me.loop_triangles:
        start = me.polygons[t.polygon_index].loop_start
        out[t.polygon_index].append([i - start for i in t.loops])
    return out


def topology(me):
    v = np.empty(len(me.loops), np.int32)
    me.loops.foreach_get("vertex_index", v)
    s = np.empty(len(me.polygons), np.int32)
    me.polygons.foreach_get("loop_start", s)
    return C.digest(v, s)


def part_of(name, r):
    """OrcF_Gear_Boot_L -> Gear_Boot, side 1."""
    n = name.removeprefix(r.get("prefix", ""))
    for tag, side in (("_L", 1), ("_R", -1)):
        if n.endswith(tag):
            return n[:-2], side
    return n, 0


def face_parts(me, o, r):
    """Part and side of every face: from the bone that weighs most if the recipe maps bones to parts, else from the object's name."""
    base, side = part_of(o.name, r)
    n = len(me.polygons)
    bones = r.get("parts", {}).get(o.name)
    if not bones:
        return [base] * n, [side] * n
    group = {g.index: next((p for p, pats in bones.items() if C.match(g.name, pats)), None) for g in o.vertex_groups}
    of_vert = []
    for v in me.vertices:
        w = {}
        for g in v.groups:
            if group.get(g.group):
                w[group[g.group]] = w.get(group[g.group], 0) + g.weight
        of_vert.append(w)
    parts, sides = [], []
    for p in me.polygons:
        w = {}
        for i in p.vertices:
            for k, x in of_vert[i].items():
                w[k] = w.get(k, 0) + x
        parts.append(max(w, key=w.get) if w else base)
        sides.append(1 if p.center.x > 0 else -1)
    return parts, sides
