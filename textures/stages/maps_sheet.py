"""Pictures to judge the maps by: the islands, and every map.   python stages/maps_sheet.py <recipe>"""
import colorsys
import os
import sys

import numpy as np
from PIL import Image, ImageDraw

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "lib"))
import common as C


def layout(work, s, size=1400):
    g = np.load(os.path.join(work, s + "_geometry.npz"))
    img = Image.new("RGB", (size, size), (24, 24, 26))
    d = ImageDraw.Draw(img)
    tint = lambda c, v=0.8: tuple(int(255 * x) for x in colorsys.hsv_to_rgb(c * 0.381966 % 1, 0.45, v))
    q = lambda p: [(x * size, (1 - y) * size) for x, y in p]
    keep = g["owner"]
    for uv, c in zip(g["uv"][keep], g["chart"][keep]):
        d.polygon(q(uv), fill=tint(int(c)))
    for uv in g["uv"][keep]:
        d.line(q(uv) + q(uv[:1]), fill=(40, 40, 46))
    for x0, y0, x1, y1, k, _ in g["hard"]:
        d.line(q([(x0, y0), (x1, y1)]), fill=(255, 255, 255) if k == 2 else (20, 20, 20), width=2)
    return img


def maps(work, s, size=700):
    m = np.load(os.path.join(work, s + "_maps.npz"))
    on = m["on"]
    f = on.shape[0] // size
    out = []
    for k in ("ao", "form", "cavity", "edge", "thickness", "contact", "convex", "hem", "nrm", "broad", "round", "local"):
        if k not in m.files:
            continue
        x = m[k]
        if x.ndim == 2:
            x = x if k == "round" else x * 0.5 + 0.5
        elif k == "convex":
            x = x * 0.03 + 0.5
        elif k == "hem":
            x = np.clip(x / 0.03, 0, 1)
        full = np.zeros(on.shape + (3,), np.float32)
        full[on] = x[:, None] if x.ndim == 1 else x
        im = Image.fromarray((np.clip(full[::-1][::f, ::f], 0, 1) * 255).astype(np.uint8))
        ImageDraw.Draw(im).text((6, 6), k, fill=(255, 220, 0))
        out.append(im)
    w = out[0].width
    sheet = Image.new("RGB", (w * 4, w * ((len(out) + 3) // 4)))
    for i, im in enumerate(out):
        sheet.paste(im, (i % 4 * w, i // 4 * w))
    return sheet


if __name__ == "__main__":
    name = sys.argv[1]
    work = C.work(name, "maps")
    for s in C.recipe(name)["sets"]:
        layout(work, s).save(C.work(name, "boards", f"{name}_{s}_layout.png"))
        maps(work, s).save(C.work(name, "boards", f"{name}_{s}_maps.png"))
