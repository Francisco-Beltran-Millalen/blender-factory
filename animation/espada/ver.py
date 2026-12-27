"""Imágenes de un clip del humano: blender ... --python espada/ver.py -- carpeta vista[,vista] paso [ancho alto]"""
import os
import sys

import bpy
from mathutils import Vector

carpeta, vistas, paso, *medida = sys.argv[sys.argv.index("--") + 1:]
VISTAS = {"lado": Vector((4.6, -.2, .35)), "frente": Vector((-.6, -4.6, .5)), "tres": Vector((-3.2, -3.3, 1.0)),
          "atras": Vector((-1.5, 4.4, 1.3)), "juego": Vector((-1.9, 4.0, 1.9))}
e = bpy.context.scene
ancho, alto = (int(x) for x in medida) if medida else (300, 300)
e.render.engine, e.render.resolution_x, e.render.resolution_y, e.render.resolution_percentage = "BLENDER_WORKBENCH", ancho, alto, 100
s = e.display.shading
s.light, s.color_type, s.show_shadows, s.show_cavity = "STUDIO", "MATERIAL", True, True
s.background_type, s.background_color = "VIEWPORT", (.62, .66, .7)
bpy.ops.mesh.primitive_grid_add(size=16, x_subdivisions=33, y_subdivisions=33)
suelo = bpy.context.object
for i, tono in enumerate(((.40, .44, .48, 1), (.46, .50, .54, 1))):
    m = bpy.data.materials.new("suelo%d" % i)
    m.diffuse_color = tono
    suelo.data.materials.append(m)
for p in suelo.data.polygons:
    p.material_index = (int(p.center.x * 2 + 100) + int(p.center.y * 2 + 100)) % 2
rig = bpy.data.objects["HumanRig"]
cam = bpy.data.objects.new("ver", bpy.data.cameras.new("ver"))
e.collection.objects.link(cam)
e.camera, cam.data.lens = cam, 62
os.makedirs(carpeta, exist_ok=True)
sitio = []
for f in range(e.frame_end + 1):
    e.frame_set(f)
    sitio.append(rig.pose.bones["Hips"].matrix.translation.copy())
for v in vistas.split(","):
    for k, f in enumerate(range(0, e.frame_end + 1, int(paso))):
        e.frame_set(f)
        cerca = [sitio[min(max(x, 0), len(sitio) - 1)] for x in range(f - 14, f + 15)]
        c = sum(cerca, Vector()) / len(cerca)
        c.z = .88
        d = VISTAS[v]
        cam.location, cam.rotation_euler = c + d, (-d).to_track_quat("-Z", "Y").to_euler()
        e.render.filepath = os.path.join(carpeta, "%s_%04d.png" % (v, k))
        bpy.ops.render.render(write_still=True)
