"""Renders the files of a piece: wire, flat and smooth, from the front, three quarters, the side and the back. Cycles on the processor."""
import json

import bpy
import numpy as np
from mathutils import Vector

from piece import PIECES, face_pieces

VIEWS = (0., -np.pi / 4, -np.pi / 2, np.pi)
STYLES = ("wire", "flat", "smooth")
SAMPLES, LONGEST = 8, 2400


def material(name, colour, rough=.85):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    shader = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    shader.inputs["Base Color"].default_value = (*colour, 1)
    shader.inputs["Roughness"].default_value = rough
    return m


def mesh(name, points, faces, mats, which, smooth):
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(p) for p in points], [], faces)
    for m in mats:
        me.materials.append(m)
    me.polygons.foreach_set("material_index", which)
    me.polygons.foreach_set("use_smooth", [smooth] * len(faces))
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def shown(d):
    """The faces of the piece, mirrored when it reaches the middle line, and those below it that fit in the same frame."""
    p, of = np.array(d["points"]), face_pieces(d)
    entry = PIECES.get(d["piece"], {})
    if "show" in entry:
        p = p @ np.array(entry["show"]).T
    own = [list(f) for f, o in zip(d["faces"], of) if d["piece"] in (o, "body")]
    used = sorted({i for f in own for i in f})
    low, high = p[used].min(0), p[used].max(0)
    room = .12 * (high - low).max()
    near = [list(f) for f, o in zip(d["faces"], of) if d["piece"] not in (o, "body") and (p[f] > low - room).all()
            and (p[f] < high + room).all()]
    both = (p[used, 0] == 0).any() and entry.get("space") != "own"      # only what reaches the middle line has another half
    if both:
        n = len(p)
        p = np.r_[p, p * [-1, 1, 1]]
        own, near = (fs + [[i + n for i in f[::-1]] for f in fs] for fs in (own, near))
        used = used + [i + n for i in used]
    return p, own, near, p[used].min(0), p[used].max(0)


def eyes(d, p, turn, at, ball, iris):
    """Two balls behind the opening of each eye, only to look at."""
    e = np.array(d["points"])[d["ports"]["eye"]]
    wide = np.ptp(e[:, 0])
    centre, r = e.mean(0) + [0, wide * .60, 0], wide * .60
    for side in (1, -1):
        for where, radius, mat in ((centre, r, ball), (centre + [0, -r * .52, 0], r * .56, iris)):
            bpy.ops.mesh.primitive_uv_sphere_add(radius=radius, location=turn((where * [side, 1, 1] - at)[None])[0])
            bpy.context.object.data.materials.append(mat)
            bpy.ops.object.shade_smooth()


def render(files, out):
    """files: one piece per sex; each gives a row per style."""
    for ob in list(bpy.data.objects):
        bpy.data.objects.remove(ob)
    skin, under, ink = material("skin", (.6, .5, .42)), material("below", (.22, .21, .2)), material("ink", (.01, .01, .01))
    ball, iris = material("eye", (.75, .74, .7), .4), material("iris", (.05, .04, .03), .3)
    sets = []
    for path in files:
        with open(path) as f:
            d = json.load(f)
        sets.append((d, *shown(d)))
    wide = 1.15 * max(max(high[0] - low[0], high[1] - low[1]) for *_, low, high in sets)
    tall = 1.12 * max(high[2] - low[2] for *_, low, high in sets)
    deep = 2 * max(wide, tall)                  # each row stands further to the front, so that none throws its shadow on the next
    row = 0
    for d, p, own, near, low, high in sets:
        at = (low + high) / 2
        for style in STYLES:
            for column, t in enumerate(VIEWS):
                def turn(q, t=t, column=column, row=row):
                    return np.c_[q[:, 0] * np.cos(t) - q[:, 1] * np.sin(t) + column * wide,
                                 q[:, 0] * np.sin(t) + q[:, 1] * np.cos(t) - row * deep,
                                 q[:, 2] - row * tall]
                q = turn(p - at)
                ob = mesh("piece", q, own + near, [skin, under], [0] * len(own) + [1] * len(near), style == "smooth")
                ob.modifiers.new("cut", "TRIANGULATE").quad_method = "BEAUTY"
                if style == "wire":
                    lines = mesh("wire", q, own + near, [ink], [0] * (len(own) + len(near)), False)
                    lines.modifiers.new("wire", "WIREFRAME").thickness = .0035 * max(wide, tall)
                if "eye" in d["ports"] and d["piece"] in ("head", "body"):
                    eyes(d, p, turn, at, ball, iris)
            row += 1
    scene = bpy.context.scene
    width, height = len(VIEWS) * wide, row * tall
    world = bpy.data.worlds.new("world")
    scene.world = world
    world.use_nodes = True
    next(n for n in world.node_tree.nodes if n.type == "BACKGROUND").inputs[0].default_value = (.2, .2, .21, 1)
    sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
    scene.collection.objects.link(sun)
    sun.data.energy, sun.data.angle = 3.0, .2
    sun.rotation_euler = Vector((.6, -.9, .75)).to_track_quat("Z", "Y").to_euler()
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples, scene.cycles.use_denoising = SAMPLES, False
    scene.view_settings.view_transform = "Standard"
    pixels = LONGEST / max(width, height)
    scene.render.resolution_x, scene.render.resolution_y = int(width * pixels), int(height * pixels)
    camera = bpy.data.objects.new("camera", bpy.data.cameras.new("camera"))
    scene.collection.objects.link(camera)
    scene.camera = camera
    camera.data.type, camera.data.ortho_scale, camera.data.clip_end = "ORTHO", max(width, height), 1000
    camera.location = ((len(VIEWS) - 1) * wide / 2, -row * deep - 20, -(row - 1) * tall / 2)
    camera.rotation_euler = (np.pi / 2, 0, 0)
    scene.render.filepath = out
    bpy.ops.render.render(write_still=True)
