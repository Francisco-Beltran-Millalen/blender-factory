"""The foot as a piece, and the foot put on the leg of limb.py on the reference body of each sex. Left foot.

The piece is in its own place: its length is 1, the toes to the front (-y), the outside to +x, and the sole on the floor. On the body,
the leg is at level M and the foot at level C: both have 12 sides at the ankle, so the two rings become one and every face stays a quad.
The ring stays where the leg has it; the foot above the instep goes to it. Length, turn of the toes and place are those of the foot
of the reference, the sole is on the floor, and the accents of foot.py are on.
"""
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from body import match, real_body, real_leg, tall
from fit import outwards
from foot import accents, real_foot, toes, woman
from limb import laid, on_body
from piece import PIECES, Piece
from skin import blended

LEVEL = PIECES["foot"]["level"]
ANKLE = {"ankle down 40": 40, "ankle up 20": -20}


def outline(u, w):
    """Of a left foot, `u` across to the outside and `w` from heel to toes: the length, and the middle of the heel and of the ball."""
    long = np.ptp(w)
    t = (w - w.min()) / long
    middle = lambda on: (u[on].min() + u[on].max()) / 2
    return long, middle(t < .15), middle((t > .60) & (t < .75))


def stand(sex):
    """Where the foot of the reference stands: its length, the directions across and ahead, and the place of the back of the heel."""
    body = real_body(sex)[0]
    v = body[(body[:, 0] > 0) & (body[:, 0] < .35) & (body[:, 2] < .06)]
    model = real_foot()[0]
    if sex == "female":
        model = woman(model)
    model = model[model[:, 2] < .25]
    _, heel, ball = outline(model[:, 0], model[:, 1])
    turn = 0.
    for _ in range(8):              # turned until heel and ball lie to each other as in the foot the plan was fitted to
        aside, ahead = np.array([np.cos(turn), np.sin(turn)]), np.array([np.sin(turn), -np.cos(turn)])
        long, back, front = outline(v[:, :2] @ aside, v[:, :2] @ ahead)
        turn += np.arctan((front - back - long * (ball - heel)) / (.6 * long))      # .6: from heel to ball, over the length
    across = (back - long * heel + front - long * ball) / 2
    return long, aside, ahead, across * aside + (v[:, :2] @ ahead).min() * ahead


def shaped(sex):
    """The foot of foot.json for a sex, with its accents, in the units of the fit (y from heel to toes): points, quads, zones, port."""
    with open(os.path.join(HERE, "foot.json")) as fh:
        foot = json.load(fh)[LEVEL]
    p = np.array(foot["points"])
    if sex == "female":
        p = woman(p)
    return accents(p, foot), foot["faces"], toes(foot["faces"], LEVEL), foot["port"]


def joined(sex):
    """Leg and foot as one mesh, in metres: points, quads, zones, the rings of the leg, its number of points, the direction across
    the foot, and where each point of the foot is in the mesh."""
    at, faces, zone, rows = laid("leg", sex, PIECES["leg"]["level"])
    at = on_body("leg", at, sex)
    p, foot_faces, foot_zone, port = shaped(sex)
    long, aside, ahead, heel = stand(sex)
    new = np.c_[heel + long * (p[:, :1] * aside + p[:, 1:2] * ahead), long * (p[:, 2] - p[:, 2].min())]
    # the port becomes the ankle ring of the leg, and what hangs from it follows, less and less down to the instep
    ring = rows["ankle"]
    both = np.r_[new, at[ring]]
    order = match(port, list(range(len(new), len(both))), both)
    move = both[order] - new[port]
    fade = (new[:, 2] / new[port][:, 2].mean() - .5).clip(0, .5) * 2
    near = np.linalg.norm(new[:, None, :2] - new[port][None, :, :2], axis=2)
    pull = 1 / (near + .02 * long) ** 3
    new = new + (pull @ move / pull.sum(1, keepdims=True)) * fade[:, None]
    # one mesh: the points of the foot after those of the leg, its port left out
    rest = [i for i in range(len(new)) if i not in port]
    again = {i: len(at) + n for n, i in enumerate(rest)}
    again |= {i: ring[j - len(new)] for i, j in zip(port, order)}
    points = np.r_[at, new[rest]]
    faces = faces + [[again[i] for i in f] for f in foot_faces]
    zone = zone + foot_zone
    faces = outwards(points, faces)
    zone = ["seam" if set(f) & set(ring) else z for f, z in zip(faces, zone)]
    return points, faces, zone, rows, len(at), np.r_[aside, 0.], [again[i] for i in range(len(p))]


def build(sex):
    p, faces, zone, port = shaped(sex)
    p = p * [1, -1, 1]                  # the front of the body is -y
    return Piece("foot", sex, p, outwards(p, faces), zone, ["foot"] * len(p), dict(ankle=list(port)))


def poses(piece):
    """The ankle bent, on the leg. Weights of rule P5: the ring of the seam stays with the leg, the next ring of the foot goes half way,
    the rest all the way. Gives the points of the foot, where they are on the body, in heights."""
    at, _, _, rows, base, across, own = joined(piece.sex)
    share = np.zeros(len(at))
    share[base:] = 1
    share[base:base + len(rows["ankle"])] = .5     # the ankle ring of the foot: the first points of the foot after its port
    ankle, size = real_leg(piece.sex)[2][2], tall(piece.sex)
    return {name: blended(at, share, ankle, degrees, list(across))[own] / size for name, degrees in ANKLE.items()}
