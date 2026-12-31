"""Puts the sheet of the female orc in the open scene, at her scale: front figure over the front view, side figure over the
right view, both see-through, and the whole sheet beside her. Run it from Blender's text editor or let `orc_female.py` call it; it never touches the meshes."""
import os

import bpy
from math import pi

# The figure of the sheet leans: its middle runs 188 at the chest, 182 at the feet. `-mirror` is it straightened, one half doubled.
U = 1.95 / 812                          # metres in one pixel of the sheet's figures: 812 from floor to hair
FLOOR = 840
#            file                          its left, top, width, height in the sheet; pixel over the origin; place; turn
VIEWS = dict(Front=("female-orc-front-mirror.png", (0, 10, 372, 840), 186, (0, 0.7, 0), 0),
             Side=("female-orc-side.png", (374, 10, 194, 840), 476, (-0.8, 0, 0), pi / 2),
             Sheet=("female-orc-turnaround.png", (0, 0, 1536, 1024), 0, (0.9, 0.7, 0), 0))


def add(folder):
    group = bpy.data.collections.get("Reference") or bpy.data.collections.new("Reference")
    if group.name not in bpy.context.scene.collection.children:
        bpy.context.scene.collection.children.link(group)
    for name, (file, (left, top, w, h), middle, place, turn) in VIEWS.items():
        name = "Ref" + name
        ob = bpy.data.objects.get(name) or bpy.data.objects.new(name, None)
        if ob.name not in group.objects:
            group.objects.link(ob)
        ob.empty_display_type = "IMAGE"
        ob.data = bpy.data.images.load(os.path.join(folder, file), check_existing=True)
        ob.empty_display_size = max(w, h) * U
        ob.empty_image_offset = ((left - middle) / w, (top + h - FLOOR) / -h)
        over = name != "RefSheet"           # the two figures lie over the model, see-through, only in the straight orthographic views
        ob.empty_image_depth, ob.empty_image_side = "FRONT" if over else "BACK", "FRONT"
        ob.use_empty_image_alpha, ob.color[3] = over, 0.35 if over else 1
        ob.show_empty_image_perspective, ob.show_empty_image_only_axis_aligned = not over, over
        ob.location, ob.rotation_euler = place, (pi / 2, 0, turn)
        ob.hide_select = True               # so that it is not picked while sculpting
    return group


if __name__ == "__main__":
    add(os.path.join(os.path.dirname(bpy.data.filepath), "references"))
