"""Una tira por clip para mirarlos juntos: blender -b <serie>.blend --python espada/tiras.py -- salida.png vista cuadros [clip…]"""
import os
import subprocess
import sys
import tempfile

import bpy
from mathutils import Vector

FUENTE = subprocess.run(["fc-match", "-f", "%{file}", "sans"], capture_output=True, text=True).stdout
salida, vista, n, *quiere = sys.argv[sys.argv.index("--") + 1:]
VISTAS = {"lado": Vector((4.6, -.2, .35)), "frente": Vector((-.6, -4.6, .5)), "tres": Vector((-3.2, -3.3, 1.0)), "juego": Vector((-1.9, 4.0, 1.9))}
n, d, e = int(n), VISTAS[vista], bpy.context.scene
e.render.engine, e.render.resolution_x, e.render.resolution_y, e.render.resolution_percentage = "BLENDER_WORKBENCH", 230, 250, 100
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
rig = bpy.data.objects.get("HumanRig") or bpy.data.objects["GoblinRig"]
alto = .88 if rig.name == "HumanRig" else .62
d = d * (alto / .88) ** .7
cam = bpy.data.objects.new("ver", bpy.data.cameras.new("ver"))
e.collection.objects.link(cam)
e.camera, cam.data.lens = cam, 60
carpeta = tempfile.mkdtemp(dir=os.path.dirname(os.path.abspath(salida)))
filas = []
for pista in rig.animation_data.nla_tracks:
    if quiere and pista.name not in quiere:
        continue
    accion = pista.strips[0].action
    rig.animation_data.action, largo = accion, pista.strips[0].frame_end
    rig.animation_data.action_slot = accion.slots[0]
    fila = []
    for k in range(n):
        f = largo * k / (n - 1)
        e.frame_set(int(f), subframe=f % 1)
        c = rig.pose.bones["Hips"].matrix.translation.copy()
        c.z = alto
        cam.location, cam.rotation_euler = c + d, (-d).to_track_quat("-Z", "Y").to_euler()
        e.render.filepath = os.path.join(carpeta, "%s_%02d.png" % (pista.name, k))
        bpy.ops.render.render(write_still=True)
        fila.append(e.render.filepath)
    hecha = os.path.join(carpeta, "f_%03d.png" % len(filas))
    subprocess.run(["montage", *fila, "-tile", "%dx1" % n, "-geometry", "+1+1", hecha], check=True)
    subprocess.run(["convert", hecha, "-gravity", "NorthWest", "-font", FUENTE, "-pointsize", "18", "-fill", "yellow", "-undercolor", "#0009", "-annotate", "+4+2",
                    "%s  %.2f s" % (pista.name, largo / 60), hecha], check=True)
    filas.append(hecha)
subprocess.run(["convert", *filas, "-append", salida], check=True)
subprocess.run(["rm", "-r", carpeta])
