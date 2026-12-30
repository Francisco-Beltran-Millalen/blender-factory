"""Paint stage: a file to paint by hand in Blender, and back.
    blender -b --factory-startup --python stages/paint.py -- <recipe> open     work/<recipe>/paint/paint.blend, ready in Texture Paint
    blender -b --factory-startup --python stages/paint.py -- <recipe> keep     its layers to paint/<recipe>/*.png with their keys and the surface they lie on

In between, open the file, choose a layer image in Texture Paint, paint and save the images (Alt S) or the file.
"""
import json
import os
import sys

import bpy
import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "lib"))
import common as C
import paint_layers


def layer_name(q):
    return "PAINT " + q["file"]


def open_(r):
    name = r["name"]
    bpy.ops.wm.open_mainfile(filepath=os.path.join(C.folder("out", name), name + ".blend"), load_ui=False)
    for s in r["sets"]:
        for q, path in paint_layers.files(r, s):
            if os.path.exists(path):
                img = bpy.data.images.load(path)
                img.name = layer_name(q)
            else:
                size = r["sets"][s]["size"]
                img = bpy.data.images.new(layer_name(q), size, size, alpha=True)
                img.generated_color = (0, 0, 0, 0)
            img.pack()
            m = bpy.data.materials[f"{name}_{s}_unlit"]
            t = m.node_tree
            emit = next(n for n in t.nodes if n.type == "EMISSION")
            below = emit.inputs[0].links[0].from_socket
            tex, mix = t.nodes.new("ShaderNodeTexImage"), t.nodes.new("ShaderNodeMix")
            tex.image, mix.data_type = img, "RGBA"
            mix.blend_type = "MULTIPLY" if q.get("blend") == "multiply" else "MIX"
            a, b = [i for i in mix.inputs if i.type == "RGBA"]
            t.links.new(below, a), t.links.new(tex.outputs[0], b), t.links.new(tex.outputs[1], mix.inputs["Factor"])
            t.links.new(next(o for o in mix.outputs if o.type == "RGBA"), emit.inputs[0])
            t.nodes.active = tex
    for o in bpy.data.objects:
        if o.type == "MESH":
            s = o.data.materials[0].name.rsplit("_", 1)[0]
            o.data.materials[0] = bpy.data.materials[s + "_unlit"]
    path = C.work(name, "paint", "paint.blend")
    bpy.ops.wm.save_as_mainfile(filepath=path)
    print("PAINT open", path)


def keep(r):
    name = r["name"]
    bpy.ops.wm.open_mainfile(filepath=C.work(name, "paint", "paint.blend"), load_ui=False)
    for s in r["sets"]:
        for q, path in paint_layers.files(r, s):
            img = bpy.data.images[layer_name(q)]
            os.makedirs(os.path.dirname(path), exist_ok=True)
            img.filepath_raw, img.file_format = path, "PNG"
            img.save()
            with open(path + ".json", "w", encoding="utf-8") as fh:
                json.dump(paint_layers.keys(r, s), fh, indent=1)
            np.savez_compressed(path + ".npz", **paint_layers.surface(r, s))
            print("PAINT kept", path)


if __name__ == "__main__":
    a = sys.argv[sys.argv.index("--") + 1:]
    (keep if "keep" in a else open_)(C.recipe(a[0]))
