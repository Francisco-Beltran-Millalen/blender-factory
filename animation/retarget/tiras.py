"""Tiras de imágenes de la muestra: diez cuadros de cada clip desde la cámara, para juzgar sin abrir Blender.

    blender --gpu-backend opengl -b simulacion/work/humano_muestra.blend --python retarget/tiras.py -- carpeta [clips]
"""
import os
import sys

import bpy

carpeta, *pedidos = sys.argv[sys.argv.index("--") + 1:]
os.makedirs(carpeta, exist_ok=True)
e = bpy.context.scene
e.render.engine = "BLENDER_WORKBENCH"
e.render.resolution_x, e.render.resolution_y = 300, 260
e.display.shading.color_type = "MATERIAL"
e.display.shading.show_shadows = True
e.render.image_settings.file_format = "PNG"
marcas = sorted(e.timeline_markers, key=lambda m: m.frame)
for m, sigue in zip(marcas, [x.frame for x in marcas[1:]] + [e.frame_end + 1]):
    if pedidos and m.name not in pedidos:
        continue
    for i in range(10):
        e.frame_set(round(m.frame + (sigue - 16 - m.frame) * i / 9))
        e.render.filepath = os.path.join(carpeta, "%s_%02d.png" % (m.name, i))
        bpy.ops.render.render(write_still=True)
