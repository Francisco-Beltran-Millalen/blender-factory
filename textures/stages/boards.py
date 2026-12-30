"""Boards that put pictures side by side.   python stages/boards.py <recipe>"""
import os
import sys

from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "lib"))
import common as C


def board(path, rows, size, names=None, heads=None):
    """rows of picture paths; a missing picture leaves its place empty and is reported."""
    w, h = size
    left, top = 90 if names else 0, 30 if heads else 0
    out = Image.new("RGB", (left + w * max(map(len, rows)), top + h * len(rows)), (24, 24, 26))
    pen, font = ImageDraw.Draw(out), ImageFont.load_default(18)
    for y, row in enumerate(rows):
        if names:
            pen.text((8, top + h * y + h // 2), names[y], (230, 230, 230), font)
        for x, p in enumerate(row):
            if not os.path.exists(p):
                print("BOARD missing", p)
                continue
            i = Image.open(p).convert("RGB")
            i.thumbnail(size, Image.LANCZOS)
            out.paste(i, (left + w * x + (w - i.width) // 2, top + h * y + (h - i.height) // 2))
    for x, t in enumerate(heads or []):
        pen.text((left + w * x + 12, 5), t, (230, 230, 230), font)
    out.save(path)
    print("BOARD", path)


if __name__ == "__main__":
    name = sys.argv[1]
    d, g, to = C.work(name, "steps"), C.work(name, "godot"), C.work(name, "boards")
    steps = sorted({f[5:-9] for f in os.listdir(d) if f.startswith("view_") and f.endswith("_body.png")})
    if steps:
        board(os.path.join(to, f"{name}_method.png"), [[os.path.join(d, f"view_{n}_{s}.png") for n in steps] for s in ("body", "face")], (230, 345), None,
              [n.replace("_", " ") for n in steps])
    P, L = ("unlit", "painted", "pbr"), ("front", "back", "dark")
    for clip in ("idle-loop", "run-forward-loop"):
        rows = [[os.path.join(g, f"{name}_{p}_{l}_{clip}.png") for l in L] for p in P]
        if os.path.exists(rows[0][0]):
            board(os.path.join(to, f"{name}_godot_{clip}.png"), rows, (360, 540), P, L)
