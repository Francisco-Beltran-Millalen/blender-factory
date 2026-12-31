"""The whole body: every piece that can be joined, in one mesh. The head's file has all but the foot, which goes on at the ankle.

The hand is left out: it is not placed on the arm yet, and putting it there would be new geometry."""
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import head
import leg
from piece import WHOLE, Piece


def build(sex):
    top, foot = head.build(sex), leg.build(sex)
    base, ankle = foot.data["base"], top.ports["ankle"]
    gap = np.abs(top.points[ankle] - foot.points[foot.ports["ankle"]]).max()
    if gap > 1e-9:
        sys.exit(f"the ankle of the leg under the pelvis is {gap} away from the one of the foot")
    name = dict(zip(foot.ports["ankle"], ankle)) | {i: len(top.points) + i - base for i in range(base, len(foot.points))}
    faces, zone = zip(*((f, z) for f, z in zip(foot.faces, foot.zone) if max(f) >= base))
    return Piece(WHOLE, sex, np.r_[top.points, foot.points[base:]], top.faces + [[name[i] for i in f] for f in faces],
                 top.zone + list(zone),
                 top.owner + ["foot"] * (len(foot.points) - base), top.ports, top.lines, top.landmarks)
