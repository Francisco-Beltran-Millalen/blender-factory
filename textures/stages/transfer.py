"""Transfer stage: hand paint made on older UVs or an older mesh goes to the present ones.   python stages/transfer.py <recipe>

Every texel takes the colour of the nearest point of the old surface that faces the same way. The old picture stays as <file>.old.png.
"""
import json
import os
import shutil
import sys

import numpy as np
from PIL import Image
from scipy import ndimage as nd
from scipy.spatial import cKDTree

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "lib"))
import common as C
import paint_layers
from maps_measure import fill

TURN = 0.12             # metres that a normal looking the other way counts as
FAR = 0.02              # farther than this from the old surface nothing is carried


def texels(g, size):
    tri, bar = fill(g["uv"], size)
    on = tri >= 0
    t, b = tri[on], bar[on][..., None]
    pos, nrm = ((g[k][t] * b).sum(1) for k in ("pos", "nrm"))
    return on, pos, nrm / np.maximum(np.linalg.norm(nrm, axis=1, keepdims=True), 1e-9)


def main(name):
    r = C.recipe(name)
    for s, t in r["sets"].items():
        now = paint_layers.keys(r, s)
        for q, path in paint_layers.files(r, s):
            with open(path + ".json", encoding="utf-8") as fh:
                if json.load(fh)["uv"] == now["uv"]:
                    print("TRANSFER", q["file"], "is on the present UVs already")
                    continue
            old = np.asarray(Image.open(path).convert("RGBA"), np.float32)[::-1] / 255
            size = old.shape[0]
            on0, p0, n0 = texels(dict(np.load(path + ".npz")), size)
            new = paint_layers.surface(r, s)
            on1, p1, n1 = texels(new, size)
            d, i = cKDTree(np.hstack([p0, n0 * TURN / 2])).query(np.hstack([p1, n1 * TURN / 2]), k=4, workers=8)
            w = 1 / (d + 1e-4)
            c = old[on0]
            c = np.concatenate([c[:, :3] * c[:, 3:], c[:, 3:]], 1)
            v = (c[i] * w[..., None]).sum(1) / w.sum(1, keepdims=True)
            v[d[:, 0] > FAR] = 0
            v[:, :3] /= np.maximum(v[:, 3:], 1e-6)
            out = np.zeros_like(old)
            out[on1] = v
            _, (y, x) = nd.distance_transform_edt(~on1, return_indices=True)
            shutil.copy(path, path.removesuffix(".png") + ".old.png")
            Image.fromarray((np.clip(out[y, x][::-1], 0, 1) * 255 + 0.5).astype(np.uint8), "RGBA").save(path)
            with open(path + ".json", "w", encoding="utf-8") as fh:
                json.dump(now, fh, indent=1)
            np.savez_compressed(path + ".npz", **new)
            print("TRANSFER", q["file"], "carried; texels without a source", int((d[:, 0] > FAR).sum()), "of", len(d))


if __name__ == "__main__":
    main(sys.argv[1])
