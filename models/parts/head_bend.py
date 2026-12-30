"""Turns the neck and moves the face of a head joined to its chest, and says where the skin folds.

    blender -b --factory-startup --python-exit-code 1 --python parts/head_bend.py -- <bust.json> [name] [poses.json]

The face moves with the expressions of GNM (work/gnm, see docs/methods/face.md 5): each point of ours finds its place on that head through
the landmarks both have, and takes the move from there. GNM lends the movement, not the form. Without work/gnm only the neck is tested.
"""
import json
import os
import sys

import numpy as np
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from belly import bent
from body import tree_of
from head import warp
from limb import LIMBS, quality
from pelvis import weights

GNM = os.path.join(HERE, "..", "work", "gnm")
BENDS = {"turn 60": (60, "Z"), "other turn 60": (-60, "Z"), "nod 40": (40, "X"), "look up 40": (-40, "X"), "tilt 30": (30, "Y")}
FACES = {"happy": 5, "wide smile": 10, "surprise": 0, "disgust": 1, "snarl": 18, "corners down": 11, "squint": 6, "kiss": 12}
# landmark of the 68 of GNM: place of head.py
SAME = {8: "chin", 16: "before the ear", 27: "root of the nose", 28: "bridge", 30: "tip of the nose", 33: "under the nose",
        35: "wing of the nose", 51: "upper lip", 57: "lower lip"}


def decode(net, labels):
    out = np.hstack([np.zeros((len(labels), int(net["latent_dim"]))), labels]).astype("f")
    for i, kind in enumerate(net["activations"]):
        out = out @ net[f"kernel_{i}"] + net[f"bias_{i}"]
        if (kind.decode() if isinstance(kind, bytes) else str(kind)) == "relu":
            out = np.maximum(out, 0)
    return out


def expressions(d, at):
    """The move of every point in every expression."""
    g, net = np.load(os.path.join(GNM, "head.npz")), np.load(os.path.join(GNM, "ex.npz"))
    turn = lambda p: np.stack([p[..., 0], -p[..., 2], p[..., 1]], -1)
    rest, group = turn(g["template_vertex_positions"]), dict(zip(g["vertex_group_names"], g["vertex_groups"] > .5))
    basis = g["expression_basis"]
    codes = decode(net, np.eye(20)[list(FACES.values())])
    moves = [turn(np.tensordot(c, basis[:len(c)], 1)) for c in codes]
    spots = []
    for line in open(os.path.join(GNM, "head_sparse_68.txt")):
        v = line.split()
        if v:
            spots.append(np.array(v[1::2], float) @ rest[np.array(v[::2], int)])
    pairs = [(d["places"][name], spots[n]) for n, name in SAME.items()]
    up, low, eye = d["lips"][0], d["lips"][1], np.array(d["eye"])
    e = at[eye]
    pairs += [(at[up[-1]], spots[54]), (at[up[0]], (spots[62] + spots[66]) / 2), (at[d["brow"][0]], spots[22]), (at[d["brow"][-1]], spots[26]),
              (at[d["brow"][len(d["brow"]) // 2]], spots[24]), (e[e[:, 0].argmin()], spots[42]), (e[e[:, 0].argmax()], spots[45]),
              (e[e[:, 2].argmax()], (spots[43] + spots[44]) / 2), (e[e[:, 2].argmin()], (spots[46] + spots[47]) / 2)]
    skin = group["skin_exterior"]
    pairs += [(d["places"]["crown"], rest[skin][rest[skin][:, 2].argmax()]), (d["places"]["back"], rest[skin][rest[skin][:, 1].argmax()])]
    ours, theirs = (np.array(x, float) for x in zip(*pairs))
    for q in (ours, theirs):
        q[np.abs(ours[:, 0]) < 1e-4, 0] = 0
    size = np.linalg.norm(ours[0] - ours[2]) / np.linalg.norm(theirs[0] - theirs[2])
    there = warp(ours, theirs, 1e-4)(at)
    # over the mouth only skin over the mouth is looked at, and the same below
    quads = g["quads"][skin[g["quads"]].all(1)]
    trees = {}
    for side, other in (("up", "lower_lip"), ("low", "upper_lip")):
        mouth = spots[62][2], spots[66][2]
        wrong = group[other] | ((rest[:, 1] < spots[54][1] + .01) & (np.abs(rest[:, 0]) < spots[54][0] * .9) & ((rest[:, 2] < mouth[1]) if side == "up" else (rest[:, 2] > mouth[0])))
        mine = quads[~wrong[quads].any(1)]
        trees[side] = tree_of(rest, mine.tolist()), mine
    out = np.zeros((len(moves), *at.shape))
    line = at[up[0]][2]
    for i in range(d["below"], len(at)):
        side = "up" if i in up and i not in low or i not in low and at[i][2] >= line else "low"
        tree, mine = trees[side]
        q, _, k, _ = tree.find_nearest(Vector(there[i]))
        v = mine[k]
        w = 1 / (np.linalg.norm(rest[v] - np.array(q), axis=1) + 1e-6)
        for n, m in enumerate(moves):
            out[n, i] = w @ m[v] / w.sum() * size
    corner = up[-1]
    for i in np.where(np.abs(at[:, 0]) < 1e-6)[0]:
        out[:, i, 0] = 0
    print(f"   landmarks {len(ours)}, a head {1 / size:.2f} m per height, corner of the mouth moves {np.linalg.norm(out[:, corner], axis=1).max() * 1000:.1f} thousandths at most")
    return dict(zip(FACES, out))


def main():
    path, *more = sys.argv[sys.argv.index("--") + 1:]
    with open(path) as f:
        d = json.load(f)
    name = more[0] if more else ""
    at, faces, zone, below = np.array(d["points"]), d["faces"], d["zone"], d["below"]
    n, lims = len(at), LIMBS["head"]
    # the head turns whole from the jaw up; the neck shares the turn out, down to one row of the chest
    ring = set(d["neck"])
    beside = {i for f in faces for i in f if set(f) & ring}
    still = {i: 0. for i in range(below) if i not in beside}
    line = lambda q: lims["jaw"][0] + (q[1] - lims["jaw"][1]) * lims["jaw"][2]
    whole = {i: 1. for i in range(below, n) if at[i][2] > line(at[i])}
    share = weights(at, faces, still | whole)
    pivot = np.array(lims["pivot"])
    poses, near = {}, [k for k, f in enumerate(faces) if max(f) >= below or set(f) & beside]
    for bend, (degrees, axis) in BENDS.items():
        poses[bend] = bent(at, share, degrees, axis, pivot)
    if os.path.exists(os.path.join(GNM, "ex.npz")):
        poses |= {k: at + m for k, m in expressions(d, at).items()}
    else:
        print("   work/gnm is missing: the face was NOT tested")
    folded = 0
    base = quality(at, faces)[0]
    for pose, p in poses.items():
        twist = quality(p, faces)[0]
        bad = [k for k in near if twist[k] > 90]
        folded += len(bad)
        far = max((np.linalg.norm(p[f[i]] - p[f[i - 1]]) / np.linalg.norm(at[f[i]] - at[f[i - 1]]) for k in near for f in [faces[k]] for i in range(4)))
        worst = near[int(twist[near].argmax())]
        print(f"BEND {name} {pose}: folded {len(bad)}, twist {twist[worst]:.0f}° ({base[worst]:.0f}° at rest) {zone[worst]} at {np.round(at[faces[worst]].mean(0), 3)}, stretch {far:.2f}")
    if len(more) > 1:
        with open(more[1], "w") as f:
            json.dump({k: p.tolist() for k, p in poses.items()}, f)
    if folded:
        sys.exit(f"{folded} folded quads")


if __name__ == "__main__":
    main()
