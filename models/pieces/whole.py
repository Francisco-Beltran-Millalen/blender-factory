"""The whole body: every piece in one mesh. The head's file has all but the foot and the hand, which go on at the ankle and the wrist."""
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hand
import head
import leg
from piece import WHOLE, Piece


def joined(top, end, piece, port, base=0):
    """The body with the piece `piece` at its end: ring on ring, point on point. base: the points of `end` before it belong to the body."""
    here, there = top.ports[port], end.ports[port]
    ring = [here[np.linalg.norm(top.points[here] - end.points[i], axis=1).argmin()] for i in there]
    gap = np.abs(top.points[ring] - end.points[there]).max()
    if gap > 1e-9 or len(set(ring)) < len(there):
        sys.exit(f"the {port} of the body is {gap} away from the one of the {piece}")
    new = [i for i in range(base, len(end.points)) if i not in set(there)]
    name = dict(zip(there, ring)) | {i: len(top.points) + n for n, i in enumerate(new)}
    faces, zone = zip(*((f, z) for f, z in zip(end.faces, end.zone) if set(f) & set(new)))
    return Piece(WHOLE, top.sex, np.r_[top.points, end.points[new]], top.faces + [[name[i] for i in f] for f in faces],
                 top.zone + list(zone), top.owner + [piece] * len(new), top.ports, top.lines, top.landmarks)


def build(sex):
    foot = leg.build(sex)
    return joined(joined(head.build(sex), foot, "foot", "ankle", foot.data["base"]), hand.build(sex), "hand", "wrist")
