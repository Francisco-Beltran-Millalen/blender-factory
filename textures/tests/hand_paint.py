"""Hand paint from end to end on a throwaway copy of a recipe.   .venv/bin/python tests/hand_paint.py

Paints a band by position in space, so that it can be found again after the UVs change.
"""
import hashlib
import os
import shutil
import subprocess
import sys

import numpy as np
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "lib"))
NAME = "test_paint"
RECIPE = os.path.join(ROOT, "recipes", NAME + ".toml")
PNG = os.path.join(ROOT, "paint", NAME, "hand.png")
bad = 0


def run(*stages, fails=False):
    p = subprocess.run([sys.executable, os.path.join(ROOT, "run.py"), NAME, *stages], capture_output=True, text=True)
    assert fails or p.returncode == 0, p.stdout + p.stderr
    return p


def tell(what, ok, value=""):
    global bad
    bad += not ok
    print("TEST", what, value, "PASS" if ok else "FAIL")


def digest(path):
    with open(path, "rb") as fh:
        return hashlib.sha256(fh.read()).hexdigest()[:12]


def band():
    """Texels of the set, and which of them the band covers."""
    m = np.load(os.path.join(ROOT, "work", NAME, "maps", "weapons_maps.npz"))
    return m["on"], (m["pos"][:, 1] > 0.05) & (m["pos"][:, 1] < 0.15)


def covered():
    on, want = band()
    got = np.asarray(Image.open(PNG).convert("RGBA"))[::-1][on][:, 3] > 127
    return float((got & want).sum() / (got | want).sum())


try:
    with open(os.path.join(ROOT, "recipes", "weapons.toml"), encoding="utf-8") as fh:
        text = fh.read() + '\n[[paint]]\nfile = "hand.png"\nset = "weapons"\n'
    with open(RECIPE, "w", encoding="utf-8") as fh:
        fh.write(text)
    run("uv", "maps", "compose", "blend")
    run("paint", "open")
    # the hand: pixels written in the working file, as a brush would leave them
    on, want = band()
    a = np.zeros(on.shape + (4,), np.float32)
    f = np.zeros((on.sum(), 4), np.float32)
    f[want] = (0.1, 0.2, 0.9, 1)
    a[on] = f
    np.save(os.path.join(ROOT, "work", NAME, "paint", "hand.npy"), a)
    code = (f"import bpy,numpy as np;bpy.ops.wm.open_mainfile(filepath=r'{ROOT}/work/{NAME}/paint/paint.blend');"
            f"i=bpy.data.images['PAINT hand.png'];i.pixels.foreach_set(np.load(r'{ROOT}/work/{NAME}/paint/hand.npy').ravel());i.update();i.pack();bpy.ops.wm.save_mainfile()")
    subprocess.run(["blender", "-b", "--factory-startup", "--python-exit-code", "1", "--python-expr", code], check=True, capture_output=True)
    run("paint", "keep")
    tell("kept paint covers its band", covered() > 0.98, round(covered(), 3))
    before = digest(PNG)
    run("compose")
    col = os.path.join(ROOT, "out", NAME, NAME + "_weapons_color_painted.png")
    px = np.asarray(Image.open(col).convert("RGB"), np.float32)[::-1][on][want] / 255
    tell("the paint is in the picture", float(np.abs(px - (0.1, 0.2, 0.9)).max()) < 0.02)
    first = digest(col)
    with open(RECIPE, "w", encoding="utf-8") as fh:
        fh.write(text.replace("#6e4526", "#3f5a2a"))
    run("compose")
    tell("a new colour underneath changes the result", digest(col) != first)
    tell("and leaves the paint alone", digest(PNG) == before)
    with open(RECIPE, "w", encoding="utf-8") as fh:
        fh.write(text.replace("padding = 6", "padding = 14"))
    old = digest(col)
    run("uv", "maps")
    p = run("compose", fails=True)
    tell("paint on other UVs stops the stage", p.returncode != 0 and "painted on other UVs" in p.stdout)
    tell("and nothing is written", digest(col) == old)
    run("transfer")
    tell("the paint finds its place on the new UVs", covered() > 0.93, round(covered(), 3))
    run("compose")
    tell("and composes again", digest(col) != old)
finally:
    if os.path.exists(RECIPE):
        os.remove(RECIPE)
    for d in ("work", "out", "paint"):
        shutil.rmtree(os.path.join(ROOT, d, NAME), ignore_errors=True)
sys.exit(bad)
