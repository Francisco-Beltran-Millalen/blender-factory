"""The belly as a piece: from the waist to the lower edge of the ribs, on top of the pelvis. No character is touched.

[belly] in limbs.toml says where the rows are, what they were measured on, and the forms of man and woman.
One half, with pelvis and leg; the other is its mirror.
"""
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import pelvis
from body import muscled, real_body, swell, tree_of
from fit import outwards
from limb import LIMBS, STRENGTH
from mesh import memo
from piece import Piece
from skin import bent, harmonic

# angle, axis; the piece takes all of it, a real spine gives a third of it or more to the ribs
BENDS = {"forward 45": (45, "X"), "back 25": (-25, "X"), "side 30": (30, "Y"), "other side 30": (-30, "Y"), "twist 35": (35, "Z"), "twist 35 mirrored": (-35, "Z")}


def trunk(sex):
    """The forms of belly and chest together: both pieces lie on the same skin, or a step shows where they meet."""
    return LIMBS["belly"][sex]["forms"] + LIMBS["chest"][sex]["forms"]


@memo
def build(sex):
    """Pelvis, leg and belly; with the points that do not follow the ribs."""
    d = LIMBS["belly"][sex]
    under = pelvis.build(sex)
    at, faces, zone, names = under.points, under.faces, under.zone, under.data["names"]
    body, body_faces = real_body(sex)
    tall = body[:, 2].max()
    tree = tree_of(muscled(body, body_faces, tall, STRENGTH, trunk(sex)) / tall, body_faces)
    rows = [[i for i, n in enumerate(names) if n == "waist"]]
    for spec in d["rows"]:
        rows.append(list(range(len(at), len(at) + len(spec["z"]))))
        at = np.r_[at, pelvis.row(tree, spec)]
    for a, b in zip(rows, rows[1:]):
        for k in range(len(a) - 1):
            faces.append([a[k], a[k + 1], b[k + 1], b[k]])
            zone.append("belly")
    free = np.zeros(len(at))
    free[[i for r in rows for i in r] + [i for i, n in enumerate(names) if n in ("hip", "crest")]] = 1     # the forms go on into the pelvis
    faces = outwards(at, faces)
    at = swell(at, faces, tree, free)
    still = [i for i, n in enumerate(names) if n not in ("waist", "crest")] + list(range(len(names), rows[1][0]))
    owner = under.owner + ["belly"] * (len(at) - len(under.owner))
    return Piece("belly", sex, at, faces, zone, owner, under.ports | dict(ribs=rows[-1]), data=dict(rows=rows, still=still))


def poses(piece):
    """Straight, and the spine bent forward, back, to both sides and twisted."""
    at, d = piece.points, piece.data
    share = harmonic(at, piece.faces, {i: 0. for i in d["still"]} | {i: 1. for i in d["rows"][-1]})
    pivot = np.array(LIMBS["belly"]["spine"])
    return {"straight": at} | {name: bent(at, share, degrees, axis, pivot) for name, (degrees, axis) in BENDS.items()}
