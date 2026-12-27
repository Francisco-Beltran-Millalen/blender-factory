"""The female orc beside her reference sheet, front and side at the same scale, then her face, her edges and her parts pulled apart:
    blender -b races/orc_female.blend --python races/orc_female_compare.py -- out.png [--dressed]"""
import os
import sys

import bpy
import numpy as np
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
K = 1.95 / 1421
U = 1421 / 812 * K                      # metres in one pixel of the sheet's figures: 812 pixels from floor to hair
args = sys.argv[sys.argv.index("--") + 1:]
out, S = os.path.abspath(args[0]), 900
sc = bpy.context.scene
bpy.data.collections["Clothes"].hide_render = "--dressed" not in args
cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
sc.collection.objects.link(cam)
sc.camera, cam.data.type = cam, "ORTHO"
sc.render.engine = "BLENDER_WORKBENCH"
s = sc.display.shading
s.light, s.color_type, s.show_cavity, s.show_shadows = "STUDIO", "MATERIAL", True, True
sc.view_settings.view_transform = "Standard"
s.background_type, s.background_color = "VIEWPORT", (0.9, 0.9, 0.88)
sc.render.resolution_x = sc.render.resolution_y = S
sc.render.image_settings.file_format = "PNG"


def pixels(path):
    im = bpy.data.images.load(path)
    a = np.empty(im.size[0] * im.size[1] * 4, np.float32)
    im.pixels.foreach_get(a)
    a = a.reshape(im.size[1], im.size[0], 4)
    bpy.data.images.remove(im)
    return a


def shot(d, at, size):
    d = Vector(d).normalized()
    cam.data.ortho_scale, cam.location = size, Vector(at) + d * 10
    cam.rotation_euler = (-d).to_track_quat("-Z", "Y").to_euler()
    sc.render.filepath = out + ".tile.png"
    bpy.ops.render.render(write_still=True)
    a = pixels(sc.render.filepath)
    os.remove(sc.render.filepath)
    return a


ref = pixels(os.path.join(HERE, "references/female-orc-turnaround.png"))[::-1]


def crop(cx, cy, size):
    """A square of the sheet, centre and side in pixels from the top left."""
    i = np.arange(S) / S * size - size / 2
    y, x = np.clip((cy + i).astype(int), 0, ref.shape[0] - 1), np.clip((cx + i).astype(int), 0, ref.shape[1] - 1)
    return ref[y][:, x][::-1]


mid, big = 0.99, 860 * U
front, side = shot((0, -1, 0), (0, 0, mid), big), shot((1, 0, 0), (0, 0, mid), big)
at = 840 - mid / U
rows = [[crop(185, at, 860), front, crop(476, at, 860), side]]
hair = [o for o in bpy.data.objects if o.name.startswith("OrcFemaleHair")]
z, near = 1300 * K, 0.40
rows.append([crop(1388, 122, 214), shot((0, -1, 0), (0, 0, z), near), crop(1388, 519, 214), shot((1, 0, 0), (0, 0, z), near)])
body = list(bpy.data.collections["Body"].objects)
for o in hair:
    o.hide_render = True
rows.append([shot((0.7, -1, 0.1), (0, 0, z), near), shot((-0.6, 1, 0.1), (0, 0, mid), big)])
line = bpy.data.materials.new("line")
line.diffuse_color = (0.01, 0.01, 0.01, 1)
for o in body:
    w = o.copy()
    w.data = o.data.copy()
    for i in range(len(w.data.materials)):
        w.data.materials[i] = line
    sc.collection.objects.link(w)
    m = w.modifiers.new("Wire", "WIREFRAME")
    m.thickness, m.use_even_offset = 0.003, False
    w.parent = o
rows[-1].append(shot((0.5, -1, 0.1), (0, 0, mid), big))
apart = dict(Torso=(0, 0, 0), Bust=(0, -0.3, 0), Arms=(0, 0, 0), Legs=(0, 0, -0.12), Feet=(0, 0, -0.24), Face=(0, 0, 0.12), Mask=(0, -0.45, 0.08), Eyes=(0, -0.62, 0.08), Tusks=(0, -0.6, 0.0), Ears=(0, 0.1, 0.2))
for o in body:
    name = o.name.replace("OrcFemale", "")
    o.location = apart[name]
    if name in ("Arms", "Ears"):                             # each side outwards: the mirror turns round the torso, not round the piece
        o.modifiers["Mirror"].mirror_object = bpy.data.objects["OrcFemaleTorso"]
        o.location.x = 0.15 if name == "Arms" else 0.08
        for w in o.children:
            w.modifiers["Mirror"].mirror_object = bpy.data.objects["OrcFemaleTorso"]
rows[-1].append(shot((0.7, -1, 0.1), (0, 0, mid), big * 1.2))
sheet = np.vstack([np.hstack(r) for r in rows[::-1]])
im = bpy.data.images.new("sheet", sheet.shape[1], sheet.shape[0])
im.pixels.foreach_set(sheet.ravel())
im.filepath_raw, im.file_format = out, "PNG"
im.save()
