"""One race from front, three quarters, side and back, and its face from three:  blender -b races/orc.blend --python races/sheet.py -- out.png"""
import os
import sys

import bpy
import numpy as np
from mathutils import Vector

sc = bpy.context.scene
for o in list(bpy.data.objects):
    if o.type != "MESH":
        bpy.data.objects.remove(o)
dg = bpy.context.evaluated_depsgraph_get()
box = np.array([o.matrix_world @ Vector(c) for o in bpy.data.objects for c in o.evaluated_get(dg).bound_box])
top, wide = box[:, 2].max(), np.abs(box[:, 0]).max() * 2
ear = next((o for o in bpy.data.objects if o.name == "Ears"), None)
head = np.array([ear.matrix_world @ v.co for v in ear.data.vertices]) if ear else np.array([[0, 0, top * 0.9]])
face = Vector((0, head[:, 1].min(), head[:, 2].min()))
if not ear:                                                  # ears in the same mesh: the face is just under the top
    face = Vector((0, 0, top * 0.90))
cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
sc.collection.objects.link(cam)
sc.camera = cam
cam.data.type = "ORTHO"
sc.render.engine = "BLENDER_WORKBENCH"
s = sc.display.shading
s.light, s.color_type, s.show_cavity, s.show_shadows = "STUDIO", "MATERIAL", True, True
sc.view_settings.view_transform = "Standard"
sc.world = sc.world or bpy.data.worlds.new("w")
s.background_type, s.background_color = "VIEWPORT", (0.18, 0.19, 0.21)
sc.render.resolution_x = sc.render.resolution_y = 640
sc.render.image_settings.file_format = "PNG"
views = [((0, -1, 0.05), 0), ((0.7, -1, 0.15), 0), ((1, 0, 0.05), 0), ((-0.5, 1, 0.15), 0), ((0, -1, 0), 1), ((0.75, -1, 0.05), 1), ((1, 0, 0), 1), ((0.6, -1, 0.1), 2)]
tiles = []
out = os.path.abspath(sys.argv[-1])
for d, close in views:
    if close == 2:                                          # the edges of the skin
        close, body = 0, max(bpy.data.objects, key=lambda o: len(o.data.vertices) if o.type == "MESH" else 0)
        line = bpy.data.materials.new("line")
        line.diffuse_color = (0.01, 0.01, 0.01, 1)
        wire = body.copy()
        wire.data = body.data.copy()
        wire.data.materials.clear()
        wire.data.materials.append(line)
        sc.collection.objects.link(wire)
        m = wire.modifiers.new("Wire", "WIREFRAME")
        m.thickness, m.use_even_offset = 0.0022 * top, False
        for o in bpy.data.objects:
            o.hide_render = o.type == "MESH" and o not in (body, wire)
    d = Vector(d).normalized()
    at = face if close else Vector((0, 0, top / 2))
    cam.data.ortho_scale = top * (0.36 if close else 1) * 1.05 if close else max(top, wide) * 1.05
    cam.location = at + d * 10
    cam.rotation_euler = (-d).to_track_quat("-Z", "Y").to_euler()
    sc.render.filepath = out + ".tile.png"
    bpy.ops.render.render(write_still=True)
    im = bpy.data.images.load(sc.render.filepath)
    a = np.empty(640 * 640 * 4, np.float32)
    im.pixels.foreach_get(a)
    tiles.append(a.reshape(640, 640, 4))
    bpy.data.images.remove(im)
os.remove(out + ".tile.png")
sheet = np.vstack([np.hstack(tiles[4:]), np.hstack(tiles[:4])])
im = bpy.data.images.new("sheet", 2560, 1280)
im.pixels.foreach_set(sheet.ravel())
im.filepath_raw, im.file_format = out, "PNG"
im.save()
