"""Hand paint: one RGBA picture per layer in paint/<recipe>/, never written by the compose stage.

Beside each picture, <file>.json holds the keys of the UVs it was painted on. If they no longer fit, composing stops.
"""
import json
import os

import numpy as np

import common as C


def keys(r, s):
    uv = np.load(C.work(r["name"], "maps", "uv.npz"))
    names = [str(n) for n in np.load(C.work(r["name"], "maps", s + "_geometry.npz"))["objects"]]
    return {"uv": C.digest(*[np.round(uv[n + "/uv"] * 4096).astype(np.int32) for n in names]), "topology": C.digest([str(uv[n + "/topology"]) for n in names])}


def surface(r, s, folder=None):
    """Where the texels of a set lie in space: what a transfer needs to know of the UVs the paint was made on."""
    g = np.load(C.work(r["name"], "maps", s + "_geometry.npz"))
    own = g["owner"]
    return {k: g[k][own].astype(np.float32) for k in ("uv", "pos", "nrm")}


def files(r, s):
    return [(q, os.path.join(C.ROOT, "paint", r["name"], q["file"])) for q in r.get("paint", []) if q["set"] == s]


def apply(img, r, s):
    now = keys(r, s)
    for q, path in files(r, s):
        if not os.path.exists(path):
            print("PAINT", q["file"], "does not exist yet")
            continue
        with open(path + ".json", encoding="utf-8") as fh:
            then = json.load(fh)
        if then["uv"] != now["uv"]:
            raise SystemExit(f"PAINT {q['file']} was painted on other UVs. Nothing was written. Run: run.py {r['name']} transfer")
        from PIL import Image
        a = np.asarray(Image.open(path).convert("RGBA").resize(img.shape[:2]), np.float32)[::-1] / 255
        k = a[..., 3:] * q.get("opacity", 1.0)
        img = img * (1 - k) + (img * a[..., :3] if q.get("blend") == "multiply" else a[..., :3]) * k
    return img
