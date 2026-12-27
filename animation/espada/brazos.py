"""Los brazos de cerca, desde delante y desde el lado de cada codo: blender -b x.blend --python espada/brazos.py -- salida cuadro [cuadro...]"""
import os
import sys

import bpy
from mathutils import Vector

carpeta, *cuadros = sys.argv[sys.argv.index("--") + 1:]
e = bpy.context.scene
e.render.engine, e.render.resolution_x, e.render.resolution_y, e.render.resolution_percentage = "BLENDER_WORKBENCH", 420, 420, 100
s = e.display.shading
s.light, s.color_type, s.show_shadows, s.show_cavity = "STUDIO", "MATERIAL", False, True
s.background_type, s.background_color = "VIEWPORT", (.8, .82, .85)
rig = bpy.data.objects["HumanRig"]
cam = bpy.data.objects.new("ver", bpy.data.cameras.new("ver"))
e.collection.objects.link(cam)
e.camera, cam.data.lens = cam, 75
os.makedirs(carpeta, exist_ok=True)
for f in map(int, cuadros):
    e.frame_set(f)
    pos = lambda b: rig.pose.bones[b].matrix.translation.copy()
    c = (pos("LeftUpperArm") + pos("RightUpperArm") + pos("LeftHand") + pos("RightHand")) / 4
    q = rig.pose.bones["Chest"].matrix.to_quaternion() @ rig.data.bones["Chest"].matrix_local.to_quaternion().inverted()
    for n, d in (("a", Vector((0, -1, .15))), ("b", Vector((1, -.45, .1))), ("c", Vector((-1, -.45, .1))), ("d", Vector((0, -.35, 1)))):
        d = (q @ d).normalized() * 2.6
        cam.location, cam.rotation_euler = c + d, (-d).to_track_quat("-Z", "Y").to_euler()
        e.render.filepath = os.path.join(carpeta, "%03d_%s.png" % (f, n))
        bpy.ops.render.render(write_still=True)
