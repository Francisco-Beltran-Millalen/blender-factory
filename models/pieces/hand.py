"""The hand as a piece, on the wrist of the arm. Left hand, on the reference body of each sex.

The flow is that of the reference mesh, as in chest and head: whole strips of its quads are closed until the count is ours (rule P30).
The fingers keep six sides. Numbers in [hand] of limbs.toml. An earlier hand with loops of our own is in archive/hand-plan/: its quads
between two fingers were folded."""
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import arm
from body import match, nearest, real_arm, real_body, swell, tall, tree_of
from fit import outwards
from flow import reduced, relieved, strips
from limb import LIMBS
from mesh import around, borders, edges_of, key, memo
from piece import Piece
from skin import blended, harmonic

FINGERS = ("thumb", "index", "middle", "ring", "little")
WRIST = 20                      # edges of the loop of the reference round the wrist
CURL = {"fist": (75, 95, 55, 30, 45), "half closed": (40, 45, 25, 15, 25)}      # knuckle, middle and last joint; thumb: middle, last
SOFT = (1.6, 1.2)               # where the knuckles begin and end to turn, in half thicknesses of a finger, behind and ahead of the joint
SOFT_WRIST = 2.5                # length of the bend of the wrist, in radii of the arm there
RELAX = (3, 8)                  # rows by the wrist that even out, and times
BEND = {"wrist down 60": 60, "wrist up 50": -50}


@memo
def flow():
    """Quads of our count, by the points of the reference that became one."""
    d = LIMBS["hand"]
    p, faces = real_body("female")
    p = np.array(p / p[:, 2].max())
    wrist = real_arm("female")[2][2] / tall("female")
    near = [f for f in faces if p[f][:, 0].min() > .12 and .36 < p[f][:, 2].min() and p[f][:, 2].max() < .66]
    middle = lambda s: p[[i for e in s for i in e]]
    band = min((s for s in strips(near) if len(s) == WRIST and np.ptp(middle(s), 0).max() < .05),
               key=lambda s: np.linalg.norm(middle(s).mean(0) - wrist))
    rest = [f for f in near if sum(key(f[i - 1], f[i]) in set(band) for i in range(4)) < 2]
    # what hangs together with the finger tips, below the loop
    of = edges_of(rest)
    got = {min((k for k, f in enumerate(rest) if p[f][:, 0].min() > .17), key=lambda k: p[rest[k]][:, 2].min())}
    todo = list(got)
    while todo:
        f = rest[todo.pop()]
        new = {k for i in range(4) for k in of[key(f[i - 1], f[i])]} - got
        got |= new
        todo += new
    hand = [rest[k] for k in sorted(got)]

    def wanted(c):
        """Shorter in the thumb and past the knuckles."""
        palm = 0 if c[1] < -.045 and c[2] < .505 else np.clip((c[2] - .455) / .03, 0, 1)
        return d["finger"] + (d["palm"] - d["finger"]) * palm
    faces, groups = reduced(p, hand, d["quads"], wanted, lambda c: 10, tube=d["tube"])
    at = np.array([p[g].mean(0) for g in groups])
    # between two fingers a pole of six stays: turning an edge there leaves slivers on the knuckles (topology.md T10)
    webs = {i for name, ids in fingers(at, faces).items() if name != "thumb" for i in ids}
    return relieved(at, faces, webs), groups


def fingers(at, faces):
    """For every finger, its rings of points from the tip to the palm, in the order of FINGERS."""
    near, tube, found = around(faces), LIMBS["hand"]["tube"], []
    for s in strips(faces):
        if tube <= len(s) <= tube + 4:
            ids = {i for e in s for i in e}
            if np.ptp(at[sorted(ids)], 0).max() < .03:
                found.append(ids)
    groups = []
    for ids in found:               # rings one on the other are one finger; two fingers may share a corner of the web
        touching = [g for g in groups if len(g & ids) >= tube]
        groups = [g for g in groups if len(g & ids) < tube] + [ids.union(*touching)]
    out = []
    for g in groups:
        g = g | {j for i in g for j in near[i] if near[j] <= g | {j}}       # and the quads that close the tip
        out.append(sorted(g))
    if len(out) != 5:
        sys.exit(f"{len(out)} fingers found, 5 needed")
    thumb = max(out, key=lambda g: at[g][:, 2].mean())
    rest = sorted((g for g in out if g is not thumb), key=lambda g: at[g][:, 1].mean())
    return dict(zip(FINGERS, [thumb, *rest]))


def wrist_ring(sex):
    limb = arm.build(sex)
    return np.array([limb.points[i] for i in limb.ports["wrist"]])


def turn_of_wrist():
    """Which point of the arm each point of the loop meets, found on the woman, so that both sexes have the same port (S7)."""
    piece = build("female")
    loop = max(borders(piece.faces), key=len)
    return [len(piece.points) + piece.ports["wrist"].index(i) for i in loop]


@memo
def build(sex):
    faces, groups = flow()
    body, body_faces = real_body(sex)
    size = tall(sex)
    skin = np.array(body / size)
    tree = tree_of(skin, body_faces)
    at = np.array([skin[g].mean(0) for g in groups])
    faces = outwards(at, faces)
    loop = max(borders(faces), key=len)
    free = np.ones(len(at))
    free[loop] = 0
    at = swell(at, faces, tree, free)
    # the loop becomes the wrist of the arm; what hangs from it follows less and less
    ring = wrist_ring(sex)
    order = turn_of_wrist() if sex != "female" else match(loop, list(range(len(at), len(at) + len(ring))), np.r_[at, ring])
    order = [k - len(at) for k in order]
    move = ring[order] - at[loop]
    down = real_arm(sex)[2] / size
    along = (at - at[loop].mean(0)) @ ((down[2] - down[1]) / np.linalg.norm(down[2] - down[1]))
    pull = 1 / (np.linalg.norm(at[:, None] - at[loop][None], axis=2) + .002) ** 3
    at = at + (pull @ move / pull.sum(1, keepdims=True)) * np.clip(1 - along / .035, 0, 1)[:, None]
    at[loop] = ring[order]
    port = [loop[order.index(k)] for k in range(len(ring))]
    # the rows by the wrist even out over the skin: the loop came down from another place
    near, row, rows = around(faces), set(loop), []
    for _ in range(RELAX[0]):
        row = {j for i in row for j in near[i]} - set(loop) - {i for r in rows for i in r}
        rows.append(sorted(row))
    for _ in range(RELAX[1]):
        for k, r in enumerate(rows):
            to = at[r] + (np.array([at[list(near[i])].mean(0) for i in r]) - at[r]) * .5 / (k + 1)
            at[r] = nearest(tree, to)[0]
    lines, landmarks, zone = {}, {}, ["palm"] * len(faces)
    for name, ids in fingers(at, faces).items():
        tip = at[ids][np.argmax((at[ids] - at[port].mean(0)) @ (at[ids].mean(0) - at[port].mean(0)))]
        landmarks[f"{name} tip"] = tip
        lines[name] = ids
        for k, f in enumerate(faces):
            if set(f) <= set(ids):
                zone[k] = name
    return Piece("hand", sex, at, faces, zone, ["hand"] * len(at), dict(wrist=port), lines, landmarks | dict(wrist=down[2]),
                 dict(axis=down[2] - down[1]))


def joints(piece):
    """For every finger, the places of its joints from the knuckle to the tip: along the middle of its tube."""
    out = {}
    for name in FINGERS:
        p, tip = piece.points[piece.lines[name]], piece.landmarks[f"{name} tip"]
        axis = np.linalg.svd(p - p.mean(0))[2][0]
        axis = axis if (tip - p.mean(0)) @ axis > 0 else -axis
        h = (tip - p) @ axis                    # from the tip on
        root = p[h > h.max() * .8].mean(0)
        long = (tip - root) @ axis * (1.35 if name != "thumb" else 1.1)       # the knuckle is inside the palm
        middle = lambda t: next(p[abs(h - t * long) < w].mean(0) for w in np.linspace(.004, .03, 27) if (abs(h - t * long) < w).sum() > 5)
        last, second = LIMBS["hand"]["joints"] if name != "thumb" else (.40, .85)
        out[name] = [root - axis * (long - (tip - root) @ axis), middle(second), middle(last), tip]
    return out


def poses(piece):
    """The fingers curled round their joints, each turn shared over one width of the finger; and the wrist bent on the arm's axis."""
    at, faces, out = piece.points, piece.faces, {}
    where = joints(piece)
    across = where["little"][0] - where["index"][0]          # a turn round it closes the hand
    across /= np.linalg.norm(across)
    # the four knuckles are one hinge: the skin between two fingers goes with both
    four = [i for name in FINGERS[1:] for i in piece.lines[name]]
    knuckles = np.array([where[name][0] for name in FINGERS[1:]])
    ahead = np.mean([where[name][1] for name in FINGERS[1:]], 0) - knuckles.mean(0)
    ahead -= (ahead @ across) * across
    ahead /= np.linalg.norm(ahead)
    wide = np.mean([np.ptp((at[piece.lines[n]] - where[n][1]) @ np.cross(ahead, across)) for n in FINGERS[1:]]) * .5
    on = lambda i: (at[i] - knuckles[np.linalg.norm(knuckles - at[i], axis=1).argmin()]) @ ahead
    fixed = {i: 1. for i in four if on(i) > SOFT[1] * wide}
    fixed |= {i: 0. for i in range(len(at)) if i in piece.lines["thumb"] or on(i) < -SOFT[0] * wide}
    hinge = harmonic(at, faces, fixed)
    for pose, (knuckle, second, last, thumb, thumb_last) in CURL.items():
        p = at.copy()
        for name in FINGERS:
            line, ids = where[name], np.array(piece.lines[name])
            axis = (line[3] - line[1]) / np.linalg.norm(line[3] - line[1])
            thick = np.ptp((at[ids] - line[1]) @ np.cross(axis, across)) * .5
            turn = across - (across @ axis) * axis
            if name == "thumb":         # it closes over the palm
                turn = np.cross(axis, knuckles.mean(0) - line[3])
            turn /= np.linalg.norm(turn)
            for k, degrees in ((2, last), (1, second)) if name != "thumb" else ((2, thumb_last), (1, thumb)):
                share = np.zeros(len(at))
                share[ids] = np.clip(.5 + (at[ids] - line[k]) @ axis / (1.4 * thick), 0, 1)
                p = blended(p, share, line[k], degrees, list(turn))
        out[pose] = blended(p, hinge, knuckles.mean(0), knuckle, list(across))
    axis = piece.data["axis"] / np.linalg.norm(piece.data["axis"])
    wrist = piece.landmarks["wrist"]
    radius = np.linalg.norm(at[piece.ports["wrist"]] - at[piece.ports["wrist"]].mean(0), axis=1).mean()
    share = np.clip(((at - at[piece.ports["wrist"]].mean(0)) @ axis) / (SOFT_WRIST * radius), 0, 1)
    turn = across - (across @ axis) * axis
    for name, degrees in BEND.items():
        out[name] = blended(at, share, wrist, degrees, list(turn / np.linalg.norm(turn)))
    return out
