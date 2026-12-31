"""The spine bent with belly and chest joined (rule P33). The arm and the whole armpit follow the rib cage."""
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from limb import LIMBS
from skin import bent, harmonic

RIGID = .775        # from this height on, the rib cage turns whole
ROWS = 4            # rows of the belly, the last one shared with the chest
BENDS = {"forward 60": (60, "X"), "back 30": (-30, "X"), "side 35": (35, "Y"), "other side 35": (-35, "Y"),
         "twist 45": (45, "Z"), "other twist 45": (-45, "Z")}


def poses(d):
    """d: points, faces, zone, below (points under the chest) and arm (points that follow the arm) of a chest."""
    at, faces, below = d["points"], d["faces"], d["below"]
    whole = {i for i in range(below, len(at)) if at[i, 2] > RIGID} | set(d["arm"]) | {i for f, z in zip(faces, d["zone"]) if z == "hole"
        for i in f}
    share = harmonic(at, faces, {i: 0. for i in range(below - 13 * ROWS)} | {i: 1. for i in whole})
    pivot = np.array(LIMBS["belly"]["spine"])
    return {f"spine {name}": bent(at, share, degrees, axis, pivot) for name, (degrees, axis) in BENDS.items()}
