"""The arm as a piece: the plan of limb.py on the reference body of each sex, from the wrist to the shoulder. Left arm."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from body import real_arm, tall
from limb import laid, on_body
from piece import PIECES, Piece
from bend import bend                       # parts/bend.py, in reach once piece.py is read

LEVEL = PIECES["arm"]["level"]
TAKEN = "biceps high"           # the ring of the plan where the chest takes over


def made(sex):
    """Points on the body in heights, quads, zones, rings by name."""
    at, faces, zone, rows = laid("arm", sex, LEVEL)
    return on_body("arm", at, sex) / tall(sex), faces, zone, rows


def under_chest(sex):
    """The arm as the chest takes it: without the last ring of the plan, whose place the loop of the trunk takes.

    Gives points, quads, zones and the rings that are left."""
    at, faces, zone, rows = made(sex)
    last = set(list(rows.values())[-1])         # the last ones made before the cap: the numbers close up behind them
    keep = [i for i in range(len(at)) if i not in last]
    again = {i: n for n, i in enumerate(keep)}
    inside = [not last & set(f) for f in faces]
    faces = [[again[i] for i in f] for f, ok in zip(faces, inside) if ok]
    rows = {name: [again[i] for i in ring] for name, ring in list(rows.items())[:-1]}
    return at[keep], faces, [z for z, ok in zip(zone, inside) if ok], rows


def build(sex):
    at, faces, zone, rows = made(sex)
    joints = real_arm(sex)[2] / tall(sex)
    ports = dict(wrist=list(rows["wrist"]), arm=list(rows[TAKEN]), shoulder=list(rows["shoulder"]))
    return Piece("arm", sex, at, faces, zone, ["arm"] * len(at), ports, landmarks=dict(zip(("shoulder", "elbow", "wrist"), joints)),
                 data=dict(joints=joints))


def poses(piece):
    """The elbow bent, with the weights of parts/bend.py."""
    return {"elbow 90": bend(piece.points, piece.faces, *piece.data["joints"], (0, -1, 0), shape=True)[1]}
