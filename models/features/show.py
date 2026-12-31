"""Pictures of variants on the head: wire at three quarters, then flat from the front, three quarters, the side and the back. One row each.

A kind may choose in its .toml: `low` and `high`, the heights of the body that are shown; `views`, a list of [degrees, wire]; `hide`, pieces
of the body that are not drawn; `flesh`, a seat drawn as skin; `dark`, zones of the feature drawn dark (hoof, claw)."""
import json
import os

import bpy
import numpy as np
from mathutils import Vector

from feature import KINDS, MODELS, Host
from view import material

VIEWS = ((-np.pi / 4, True), (0., False), (-np.pi / 4, False), (-np.pi / 2, False), (np.pi, False))
LOW = .80                       # the neck and the top of the shoulders are shown
WIDTH, SAMPLES = 2000, 12


def card(name, path):
    """A material that takes colour and holes from a picture."""
    m = material(name, (.3, .2, .12), .6)
    tree = m.node_tree
    shader = next(n for n in tree.nodes if n.type == "BSDF_PRINCIPLED")
    picture = tree.nodes.new("ShaderNodeTexImage")
    picture.image = bpy.data.images.load(path)
    tree.links.new(picture.outputs["Color"], shader.inputs["Base Color"])
    tree.links.new(picture.outputs["Alpha"], shader.inputs["Alpha"])
    return m


def whole(p, faces, middle):
    if middle:
        return p, faces
    n = len(p)
    return np.r_[p, p * [-1, 1, 1]], faces + [[i + n for i in f[::-1]] for f in faces]


def add(name, p, faces, mat, uv=None, wire=0., normals=None):
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(q) for q in p], [], faces)
    me.materials.append(mat)
    if uv:
        layer = me.uv_layers.new()
        layer.data.foreach_set("uv", [c for f in uv for corner in f for c in corner])
    if normals is not None:
        me.polygons.foreach_set("use_smooth", [True] * len(faces))
        me.normals_split_custom_set_from_vertices([tuple(n) for n in normals])
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    if wire:
        lines = ob.modifiers.new("wire", "WIREFRAME")
        lines.thickness, lines.use_even_offset = wire, False        # even offset throws long spikes out of narrow quads
    return ob


def render(rows, out):
    for ob in list(bpy.data.objects):
        bpy.data.objects.remove(ob)
    skin, own, ink = material("skin", (.60, .50, .42)), material("own", (.62, .47, .36)), material("ink", (.01, .01, .01))
    horn, ball, iris = material("horn", (.55, .50, .40), .5), material("eye", (.75, .74, .7), .4), material("iris", (.05, .04, .03), .3)
    shade = material("dark", (.16, .12, .10), .45)
    sets = []
    for host_file, *files in rows:
        host, parts = Host(host_file), []
        for file in files:
            with open(file) as f:
                d = json.load(f)
            table = KINDS[d["feature"]]
            if table["attach"] == "shape":
                host = host.moved(d["points"])
            else:
                parts.append((d, table))
        gone = set().union(*(host.replaced(t) for _, t in parts if t["attach"] == "port"))
        low = min([t.get("low", LOW) for _, t in parts] or [LOW])
        high = max([t.get("high", 9.) for _, t in parts] or [9.])
        hidden = [set(t.get("hide", ())) for _, t in parts]           # a piece is hidden when every feature shown hides it
        hide = set.intersection(*hidden) if hidden else set()
        body = [f for k, f in enumerate(host.faces) if k not in gone and host.owner[k] not in hide
                and host.points[f][:, 2].min() > low and host.points[f][:, 2].max() < high]
        sets.append((host, body, parts))
    tables = [t for _, _, parts in sets for _, t in parts]         # own views only when every feature shown has them
    views = [(np.radians(d), w) for d, w in tables[0]["views"]] if tables and all("views" in t for t in tables) else VIEWS
    ends = []
    for host, body, parts in sets:
        q = np.r_[host.points[sorted({i for f in body for i in f})], *(np.array(d["points"]).reshape(-1, 3) for d, _ in parts)]
        ends.append((q.min(0), q.max(0)))
    half = max(max(abs(a[0]), abs(b[0]), (b[1] - a[1]) / 2) for a, b in ends)
    tall = max(b[2] - a[2] for a, b in ends)
    wide, z = 2.25 * half, 0.
    deep = 6 * half + .5 + tall
    for r, ((host, body, parts), (a, b)) in enumerate(zip(sets, ends)):
        z -= b[2] + .008
        mid = np.array([0, (a[1] + b[1]) / 2, 0])
        meshes = [("body", *whole(host.points, body, False), skin, None, False, None)]
        for n, (d, table) in enumerate(parts):
            uv = d["uv"] and (d["uv"] if d["middle"] else d["uv"] + [f[::-1] for f in d["uv"]])
            light = d.get("normals") and np.array(d["normals"])
            if light is not None and not d["middle"]:
                light = np.r_[light, light * [-1, 1, 1]]
            mat = card(f"card{r}.{n}", os.path.join(MODELS, d["texture"])) if d["texture"] else horn if table["attach"] == "seat" and not table.get("flesh") else own
            p, faces = whole(np.array(d["points"], float).reshape(-1, 3), d["faces"], d["middle"])
            zones = d["zone"] * (1 if d["middle"] else 2)
            for tone, m in ((False, mat), (True, shade)):
                chosen = [k for k, z in enumerate(zones) if (z in table.get("dark", ())) == tone]
                if chosen:
                    meshes.append(("feature", p, [faces[k] for k in chosen], m, uv and [uv[k] for k in chosen], bool(d["texture"]), light))
        for c, (t, wire) in enumerate(views):
            spin = lambda n: np.c_[n[:, 0] * np.cos(t) - n[:, 1] * np.sin(t), n[:, 0] * np.sin(t) + n[:, 1] * np.cos(t), n[:, 2]]

            def turn(q):
                q = q - mid
                return np.c_[q[:, 0] * np.cos(t) - q[:, 1] * np.sin(t) + c * wide, q[:, 0] * np.sin(t) + q[:, 1] * np.cos(t) - r * deep, q[:, 2] + z]
            for name, p, faces, m, u, cards, light in meshes:
                if not faces:
                    continue
                ob = add(name, turn(p), faces, m if not (wire and cards) else horn, u, 0., None if light is None else spin(light))
                if not cards:
                    ob.modifiers.new("cut", "TRIANGULATE").quad_method = "BEAUTY"
                if wire:
                    add("wire", turn(p), faces, ink, None, .0007 if name == "body" else .0009)
            e = host.ring("eye")
            size = np.ptp(e[:, 0])
            seen = body and min(host.points[f][:, 2].min() for f in body) < e[:, 2].mean() < max(host.points[f][:, 2].max() for f in body)
            for side in (1, -1) if seen else ():
                for back, radius, m in ((size * .80, size * .80, ball), (size * .29, size * .336, iris)):
                    bpy.ops.mesh.primitive_uv_sphere_add(radius=radius, location=turn(((e.mean(0) + [0, back, 0]) * [side, 1, 1])[None])[0])
                    bpy.context.object.data.materials.append(m)
                    bpy.ops.object.shade_smooth()
        z += a[2] - .008
    scene = bpy.context.scene
    scene.world = world = bpy.data.worlds.new("world")
    world.use_nodes = True
    next(n for n in world.node_tree.nodes if n.type == "BACKGROUND").inputs[0].default_value = (.22, .22, .23, 1)
    sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
    scene.collection.objects.link(sun)
    sun.data.energy, sun.data.angle = 3.0, .2
    sun.rotation_euler = Vector((.6, -.9, .75)).to_track_quat("Z", "Y").to_euler()
    scene.render.engine, scene.cycles.device = "CYCLES", "CPU"
    scene.cycles.samples, scene.cycles.use_denoising, scene.cycles.transparent_max_bounces = SAMPLES, False, 24
    scene.view_settings.view_transform = "Standard"
    across = len(views) * wide
    scene.render.resolution_x, scene.render.resolution_y = WIDTH, int(WIDTH * -z / across)
    camera = bpy.data.objects.new("camera", bpy.data.cameras.new("camera"))
    scene.collection.objects.link(camera)
    scene.camera = camera
    camera.data.type, camera.data.ortho_scale, camera.data.clip_end = "ORTHO", max(across, -z), 1000
    camera.location = ((len(views) - 1) * wide / 2, -len(rows) * deep - 5, z / 2)
    camera.rotation_euler = (np.pi / 2, 0, 0)
    scene.render.filepath = out
    bpy.ops.render.render(write_still=True)
