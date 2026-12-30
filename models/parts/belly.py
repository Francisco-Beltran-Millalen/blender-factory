"""The belly as a piece: from the waist to the lower edge of the ribs, on top of the pelvis. No character is touched.

    blender -b --factory-startup --python-exit-code 1 --python parts/belly.py -- <male|female> <out.json>

[belly] in limbs.toml says where the rows are, what they were measured on, and the forms of man and woman.
Writes one half with pelvis and leg, straight and with the spine bent forward, back, to both sides and twisted; the other half is its mirror.
"""
import json
import os
import sys

import numpy as np
from mathutils import Matrix

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from body import muscled, real_body, swell, tree_of
from fit import outwards
from limb import LIMBS, STRENGTH, quality
from pelvis import build, row, weights

# angle, axis; the piece takes all of it, a real spine gives a third of it or more to the ribs
BENDS = {"forward 45": (45, "X"), "back 25": (-25, "X"), "side 30": (30, "Y"), "other side 30": (-30, "Y"), "twist 35": (35, "Z"), "twist 35 mirrored": (-35, "Z")}


def trunk(sex):
    """The forms of belly and chest together: both pieces lie on the same skin, or a step shows where they meet."""
    return LIMBS["belly"][sex]["forms"] + LIMBS["chest"][sex]["forms"]


def belly(sex):
    """Pelvis, leg and belly: points, quads, zones, the rows of the belly, and which points do not follow the ribs."""
    d = LIMBS["belly"][sex]
    at, faces, zone, names, *_ = build(sex)
    body, body_faces = real_body(sex)
    tall = body[:, 2].max()
    tree = tree_of(muscled(body, body_faces, tall, STRENGTH, trunk(sex)) / tall, body_faces)
    rows = [[i for i, n in enumerate(names) if n == "waist"]]
    for spec in d["rows"]:
        rows.append(list(range(len(at), len(at) + len(spec["z"]))))
        at = np.r_[at, row(tree, spec)]
    for a, b in zip(rows, rows[1:]):
        for k in range(len(a) - 1):
            faces.append([a[k], a[k + 1], b[k + 1], b[k]])
            zone.append("belly")
    free = np.zeros(len(at))
    free[[i for r in rows for i in r] + [i for i, n in enumerate(names) if n in ("hip", "crest")]] = 1     # the forms go on into the pelvis
    faces = outwards(at, faces)
    at = swell(at, faces, tree, free)
    still = [i for i, n in enumerate(names) if n not in ("waist", "crest")] + list(range(len(names), rows[1][0]))
    return at, faces, zone, rows, still


def bent(at, share, degrees, axis, pivot):
    """Every point turned by its share of the angle, as with several bones in the spine."""
    out = []
    for p, s in zip(at, share):
        m = np.array(Matrix.Rotation(np.radians(degrees * s), 3, axis))
        out.append(m @ (p - pivot) + pivot)
    return np.array(out)


def main():
    sex, out = sys.argv[sys.argv.index("--") + 1:][:2]
    at, faces, zone, rows, still = belly(sex)
    mine = np.array(zone) == "belly"
    twist, aspect = quality(at, faces)
    print(f"BELLY {sex}: {2 * mine.sum()} quads in the whole, twist {twist[mine].max():.0f}°, aspect {aspect[mine].max():.1f}")
    share = weights(at, faces, {i: 0. for i in still} | {i: 1. for i in rows[-1]})
    pivot = np.array(LIMBS["belly"]["spine"])
    poses, near = {"straight": at}, mine | (np.array(zone) == "pelvis")
    for name, (degrees, axis) in BENDS.items():
        poses[name] = bent(at, share, degrees, axis, pivot)
    for name, p in poses.items():
        t = quality(p, faces)[0][near]
        edge = [np.linalg.norm(p[f[i]] - p[f[i - 1]]) / np.linalg.norm(at[f[i]] - at[f[i - 1]]) for f, m in zip(faces, near) if m for i in range(4)]
        print(f"   {name}: {(t > 90).sum()} quads folded on themselves, worst twist {t.max():.0f}°, edges {min(edge):.2f} to {max(edge):.2f} of their length")
    with open(out, "w") as f:
        json.dump(dict(poses={k: v.tolist() for k, v in poses.items()}, faces=faces, zone=zone), f)


if __name__ == "__main__":
    main()
