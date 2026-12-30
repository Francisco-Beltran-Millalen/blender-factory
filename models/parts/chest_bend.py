"""Bends the spine with belly and chest joined, and says where the skin folds. The arm and the whole armpit follow the rib cage.

    blender -b --factory-startup --python-exit-code 1 --python parts/chest_bend.py -- <chest.json> [name]
"""
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from belly import bent
from limb import LIMBS, quality
from pelvis import weights

RIGID = .775        # from this height on, the rib cage turns whole
ROWS = 4            # rows of the belly, the last one shared with the chest
BENDS = {"forward 60": (60, "X"), "back 30": (-30, "X"), "side 35": (35, "Y"), "other side 35": (-35, "Y"),
         "twist 45": (45, "Z"), "other twist 45": (-45, "Z")}


def main():
    path, *name = sys.argv[sys.argv.index("--") + 1:]
    with open(path) as f:
        d = json.load(f)
    at, faces, zone, below = np.array(d["points"]), d["faces"], d["zone"], d["below"]
    whole = {i for i in range(below, len(at)) if at[i, 2] > RIGID} | set(d["arm"]) | {i for f, z in zip(faces, zone) if z == "hole" for i in f}
    share = weights(at, faces, {i: 0. for i in range(below - 13 * ROWS)} | {i: 1. for i in whole})
    mine = [k for k, z in enumerate(zone) if z in ("belly", "chest", "breast", "hole")]
    folded = 0
    for bend, (degrees, axis) in BENDS.items():
        twist = quality(bent(at, share, degrees, axis, np.array(LIMBS["belly"]["spine"])), faces)[0][mine]
        folded += (twist > 90).sum()
        print(f"BEND {' '.join(name)} {bend}: folded {(twist > 90).sum()}, twist {twist.max():.0f}° {zone[mine[twist.argmax()]]} "
              f"at {np.round(at[faces[mine[twist.argmax()]]].mean(0), 3)}")
    if folded:
        sys.exit(f"{folded} folded quads")


if __name__ == "__main__":
    main()
