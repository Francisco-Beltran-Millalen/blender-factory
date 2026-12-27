"""Everyone side by side at true size:  blender -b --python races/lineup.py -- out.png"""
import os
import sys

import bpy
from mathutils import Vector

here = os.path.dirname(os.path.abspath(__file__))
for o in list(bpy.data.objects):
    bpy.data.objects.remove(o)
sc, x = bpy.context.scene, 0
crowd = [("../goblin/goblin.blend", ("Goblin", "Ears", "Tusks"), 1.25 / 1.482)] + [(n + ".blend", None, 1) for n in ("dwarf", "tiefling", "hobgoblin", "orc")]
for path, only, scale in crowd:
    with bpy.data.libraries.load(os.path.join(here, path)) as (src, dst):
        dst.objects = [n for n in src.objects if only is None or n in only]
    objs = [o for o in dst.objects if o and o.type == "MESH"]
    root = bpy.data.objects.new(path, None)
    sc.collection.objects.link(root)
    for o in objs:
        sc.collection.objects.link(o)
        o.parent = root
    root.scale = [scale] * 3
    bpy.context.view_layer.update()
    half = max(abs((o.matrix_world @ Vector(c)).x) for o in objs for c in o.evaluated_get(bpy.context.evaluated_depsgraph_get()).bound_box)
    x += half + 0.08
    root.location.x = x
    x += half + 0.08
bpy.ops.mesh.primitive_plane_add(size=30, location=(x / 2, 0, -0.001))
ground = bpy.data.materials.new("ground")
ground.diffuse_color = (0.09, 0.1, 0.12, 1)
bpy.context.object.data.materials.append(ground)
cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
sc.collection.objects.link(cam)
sc.camera = cam
cam.data.type, cam.data.ortho_scale = "ORTHO", x * 1.02
d = Vector((-0.25, -1, 0.18)).normalized()
cam.location = Vector((x / 2, 0, 1.24)) + d * 12
cam.rotation_euler = (-d).to_track_quat("-Z", "Y").to_euler()
goblin = bpy.data.materials.get("mat_palette")
if goblin:
    goblin.diffuse_color = (0.42, 0.33, 0.07, 1)
sc.render.engine = "BLENDER_WORKBENCH"
s = sc.display.shading
s.light, s.color_type, s.show_cavity, s.show_shadows = "STUDIO", "MATERIAL", True, True
sc.view_settings.view_transform = "Standard"
sc.render.resolution_x, sc.render.resolution_y = 1900, int(1900 * 2.95 / (x * 1.02))
sc.render.filepath = os.path.abspath(sys.argv[-1])
bpy.ops.render.render(write_still=True)
