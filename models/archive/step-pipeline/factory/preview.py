import json
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from PIL import Image


def to_front_px(ref, x, z):
    crop = ref["front_crop"]
    mpp = ref["meters_per_px"]
    return x / mpp + ref["front_center_px"] - crop["x0"], ref["ankle_row"] - z / mpp


def to_side_px(ref, y, z):
    crop = ref["side_crop"]
    mpp = ref["meters_per_px"]
    return y / mpp + ref["side_center_px"] - crop["x0"], ref["ankle_row"] - z / mpp


def draw(ax, image, segments, title):
    ax.imshow(image, alpha=0.55)
    for (x0, y0), (x1, y1), color in segments:
        ax.plot([x0, x1], [y0, y1], color=color, lw=1.2)
    ax.set_title(title)
    ax.axis("off")


def render(work, step_id, title):
    ref = json.loads((work / "reference.json").read_text())
    mesh = json.loads((work / "results" / f"{step_id}.mesh.json").read_text())
    verts = mesh["verts"]
    front_segments = []
    side_segments = []
    for a, b in mesh["edges"]:
        va, vb = verts[a], verts[b]
        front_segments.append((to_front_px(ref, va[0], va[2]), to_front_px(ref, vb[0], vb[2]), "#c0392b"))
        front_segments.append((to_front_px(ref, -va[0], va[2]), to_front_px(ref, -vb[0], vb[2]), "#2471a3"))
        side_segments.append((to_side_px(ref, va[1], va[2]), to_side_px(ref, vb[1], vb[2]), "#c0392b"))
    fig, axes = plt.subplots(1, 2, figsize=(11, 9), gridspec_kw={"width_ratios": [ref["front_crop"]["width"], ref["side_crop"]["width"]]})
    draw(axes[0], Image.open(work / ref["front_crop"]["file"]), front_segments, "front (red: Leg.L, blue: mirror)")
    draw(axes[1], Image.open(work / ref["side_crop"]["file"]), side_segments, "side")
    fig.suptitle(title)
    fig.tight_layout()
    out = work / "preview" / f"{step_id}.png"
    out.parent.mkdir(exist_ok=True)
    fig.savefig(out, dpi=90)
    plt.close(fig)
    return out


if __name__ == "__main__":
    print(render(Path(sys.argv[1]), sys.argv[2], sys.argv[2]))
