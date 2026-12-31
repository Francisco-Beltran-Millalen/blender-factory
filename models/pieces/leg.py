"""The leg as a piece: the plan of limb.py on the reference body of each sex, from the ankle to the groin, with the foot on it. Left leg."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from body import real_leg, tall
from leg_foot import joined
from piece import Piece
from bend import bend                       # parts/bend.py, in reach once piece.py is read


def build(sex):
    at, faces, zone, rows, base, *_ = joined(sex)
    size = tall(sex)
    at = at / size
    joints = real_leg(sex)[2] / size
    ports = {name: list(rows[name]) for name in ("ankle", "thigh", "groin")}
    owner = ["leg"] * base + ["foot"] * (len(at) - base)
    return Piece("leg", sex, at, faces, zone, owner, ports, landmarks=dict(zip(("hip", "knee", "ankle"), joints)),
                 data=dict(joints=joints, base=base))


def poses(piece):
    """The knee bent, with the weights of parts/bend.py."""
    return {"knee 90": bend(piece.points, piece.faces, *piece.data["joints"], (0, 1, 0), shape=True)[1]}
