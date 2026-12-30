"""Blend stage: a new file with the model, its UVs and one material per set and profile.
    blender -b --factory-startup --python stages/blend.py -- <recipe> [painted|unlit|pbr]
"""
import math
import os
import sys
from collections import defaultdict

import bpy
import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "lib"))
import common as C
import scene as S

GLOW = 0.45             # share of the painted picture that needs no light


def image(path, colour):
    i = bpy.data.images.load(path, check_existing=True)
    i.colorspace_settings.name = "sRGB" if colour else "Non-Color"
    return i


def material(r, s, profile):
    """painted: rough and half lit by itself; unlit: the picture alone; pbr: every channel."""
    name = f"{r['name']}_{s}_{profile}"
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True
    m.use_fake_user = True
    m.use_backface_culling = False
    t = m.node_tree
    t.nodes.clear()
    new, link = t.nodes.new, t.links.new
    tag = os.path.join(C.folder("out", r["name"]), f"{r['name']}_{s}_")

    def tex(file, colour, y):
        n = new("ShaderNodeTexImage")
        n.image, n.location = image(tag + file, colour), (-600, y)
        return n
    out = new("ShaderNodeOutputMaterial")
    out.location = (500, 0)
    if profile == "unlit":
        e = new("ShaderNodeEmission")
        link(tex("color_painted.png", True, 0).outputs[0], e.inputs[0])
        ray, clear, mix = new("ShaderNodeLightPath"), new("ShaderNodeBsdfTransparent"), new("ShaderNodeMixShader")
        link(ray.outputs["Is Camera Ray"], mix.inputs[0])            # the pattern the glTF exporter reads as KHR_materials_unlit
        link(clear.outputs[0], mix.inputs[1])
        link(e.outputs[0], mix.inputs[2])
        link(mix.outputs[0], out.inputs[0])
        return m
    b = new("ShaderNodeBsdfPrincipled")
    link(b.outputs[0], out.inputs[0])
    if profile == "painted":
        c = tex("color_painted.png", True, 0)
        mul = new("ShaderNodeMix")
        mul.data_type, mul.blend_type, mul.location = "RGBA", "MULTIPLY", (-250, 100)
        mul.inputs["Factor"].default_value = 1
        a, k = [i for i in mul.inputs if i.type == "RGBA"]
        k.default_value = (1 - GLOW,) * 3 + (1,)
        link(c.outputs[0], a)
        link(next(o for o in mul.outputs if o.type == "RGBA"), b.inputs["Base Color"])
        link(c.outputs[0], b.inputs["Emission Color"])
        b.inputs["Emission Strength"].default_value = GLOW
        b.inputs["Roughness"].default_value = 1
        b.inputs["Specular IOR Level"].default_value = 0
        return m
    link(tex("color_pbr.png", True, 300).outputs[0], b.inputs["Base Color"])
    split = new("ShaderNodeSeparateColor")
    split.location = (-250, -100)
    link(tex("orm.png", False, 0).outputs[0], split.inputs[0])
    link(split.outputs[1], b.inputs["Roughness"])
    link(split.outputs[2], b.inputs["Metallic"])
    n = new("ShaderNodeNormalMap")
    n.location = (-250, -350)
    link(tex("normal.png", False, -350).outputs[0], n.inputs["Color"])
    link(n.outputs[0], b.inputs["Normal"])
    if os.path.exists(tag + "emission.png"):
        link(tex("emission.png", True, -650).outputs[0], b.inputs["Emission Color"])
        b.inputs["Emission Strength"].default_value = 1
    g = bpy.data.node_groups.get("glTF Material Output")
    if g is None:
        g = bpy.data.node_groups.new("glTF Material Output", "ShaderNodeTree")
        g.interface.new_socket("Occlusion", socket_type="NodeSocketFloat")
    o = new("ShaderNodeGroup")
    o.node_tree, o.location = g, (500, -300)
    link(split.outputs[0], o.inputs["Occlusion"])
    return m


def agree(objs):
    """Neighbour modules get the same normal at the points they share, so that light runs across the port."""
    at = defaultdict(list)
    for o in objs:
        for v in o.data.vertices:
            at[tuple(round(c * 5e4) for c in v.co)].append((o, v.index))
    ports = {k: q for k, q in at.items() if len({o.name for o, _ in q}) > 1}
    total = defaultdict(lambda: np.zeros(3))
    where = {(o.name, i): k for k, q in ports.items() for o, i in q}
    for o in objs:
        for p in o.data.polygons:
            vs = list(p.vertices)
            for j, i in enumerate(vs):
                k = where.get((o.name, i))
                if k:
                    a = np.array(o.data.vertices[vs[j - 1]].co) - np.array(o.data.vertices[i].co)
                    b = np.array(o.data.vertices[vs[(j + 1) % len(vs)]].co) - np.array(o.data.vertices[i].co)
                    c = a @ b / max(np.linalg.norm(a) * np.linalg.norm(b), 1e-12)
                    total[k] += np.array(p.normal) * math.acos(max(-1, min(1, c)))
    for o in objs:
        if any(n == o.name for n, _ in where):
            n = [list(c.vector) for c in o.data.corner_normals]
            for i, loop in enumerate(o.data.loops):
                k = where.get((o.name, loop.vertex_index))
                if k:
                    v = total[k]
                    n[i] = list(v / max(np.linalg.norm(v), 1e-12))
            o.data.normals_split_custom_set(n)
    return len(ports)


def dress(r, sets, profile, bake_modifiers=True):
    """Puts UVs and materials on the objects of the open file. The meshes must be those the UVs were made on."""
    uvs = np.load(C.work(r["name"], "maps", "uv.npz"))
    mats = {(s, p): material(r, s, p) for s in r["sets"] for p in ("painted", "unlit", "pbr")}
    for n, s in sets.items():
        o = bpy.data.objects[n]
        if bake_modifiers and any(m.type != "ARMATURE" for m in o.modifiers):
            me = S.applied(o)
            me.transform(o.matrix_world.inverted())
            if o.matrix_world.determinant() < 0:
                me.flip_normals()
            o.data = me
            for m in list(o.modifiers):
                if m.type != "ARMATURE":
                    o.modifiers.remove(m)
        elif o.data.users > 1:
            o.data = o.data.copy()
        me = o.data
        S.one_way(me, n)
        assert str(uvs[n + "/topology"]) == S.topology(me), f"{n} is not the mesh its UVs were made on: run the uv stage"
        while me.uv_layers:
            me.uv_layers.remove(me.uv_layers[0])
        me.uv_layers.new(name="Texture").uv.foreach_set("vector", uvs[n + "/uv"].ravel())
        me.materials.clear()
        me.materials.append(mats[s, profile])
        me.polygons.foreach_set("material_index", [0] * len(me.polygons))
        me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
        me.edges.foreach_set("use_edge_sharp", [False] * len(me.edges))


def main(name, profile):
    r = C.recipe(name)
    sets = S.open_model(r)
    dress(r, sets, profile)
    for s in r["sets"]:
        print("BLEND", s, "shared points", agree([bpy.data.objects[n] for n, t in sets.items() if t == s]))
    for o in list(bpy.data.objects):
        if o.name not in sets and o.type != "ARMATURE":
            bpy.data.objects.remove(o)
    bpy.data.orphans_purge(do_recursive=True)
    path = os.path.join(C.folder("out", name), name + ".blend")
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=path, relative_remap=True, compress=True)
    bpy.ops.file.make_paths_relative()
    bpy.ops.wm.save_mainfile(compress=True)


if __name__ == "__main__":
    a = sys.argv[sys.argv.index("--") + 1:]
    main(a[0], next((x for x in a[1:] if x in ("painted", "unlit", "pbr")), C.recipe(a[0]).get("profile", "painted")))
