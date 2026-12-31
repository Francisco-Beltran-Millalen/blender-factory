"""Smooth weights and arm poses for the chest piece (rule P28)."""
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from skin import harmonic

PIVOT_X, PIVOT_Z = .008, .823       # collar bone on the breast bone
FREE_UP_TO, SHARE = 60, 1 / 3       # raising above this many degrees, the girdle takes this share
REACH = 18                          # unless the piece says otherwise: degrees that the shoulder goes forward round the breast bone when the arm points ahead


def armpit_height(d):
    """Lowest point of the faces where arm and body meet, kept in a sensible range under the shoulder joint."""
    arm, z = set(d["arm"]), d["joints"][0][2]
    low = [d["points"][i, 2] for f in d["faces"] if 0 < len(arm & set(f)) < len(f) for i in f]
    return float(np.clip(min(low, default=z - .09), z - .13, z - .05))


def weights(d):
    """w: share of each point that follows the arm; s: share that follows collar bone and shoulder blade (s >= w)."""
    at, faces = d["points"], d["faces"]
    mid = [i for i in range(len(at)) if at[i, 0] < 1e-6]
    fixed = {i: 0. for i in d["still"] + mid} | {i: 1. for i in d["arm"]}
    w = harmonic(at, faces, fixed, 1e-9).clip(0, 1)
    low = armpit_height(d)
    fixed = {i: 0. for i in range(len(at)) if at[i, 2] < low + 1e-6 or at[i, 0] <= PIVOT_X} | {i: 0. for i in d["still"] + mid} | {i: 1. for i in d["arm"]}
    s = harmonic(at, faces, fixed, 1e-9).clip(0, 1)
    return w, np.maximum(w, s)


def unit(v):
    v = np.array(v, float)
    return v / np.linalg.norm(v)


def about(axis, angle):
    """Rotation matrices for one axis and one or many angles (radians)."""
    x, y, z = unit(axis)
    k = np.array([[0, -z, y], [z, 0, -x], [-y, x, 0]])
    a = np.asarray(angle)[..., None, None]
    return np.eye(3) + np.sin(a) * k + (1 - np.cos(a)) * (k @ k)


def arc(a, b):
    a, b = unit(a), unit(b)
    c = np.cross(a, b)
    if np.linalg.norm(c) < 1e-9:
        return np.eye(3)
    return about(c, np.arccos(np.clip(a @ b, -1, 1)))


def turns(d):
    """Name -> whole rotation of the upper arm from the rest pose."""
    rest = d["joints"][1] - d["joints"][0]
    deg = np.radians
    down = arc(rest, (np.sin(deg(8)), 0, -np.cos(deg(8))))
    front = about((1, 0, 0), deg(-90)) @ down
    return {"side 90": arc(rest, (1, 0, 0)),
            "up 150": arc(rest, (np.sin(deg(150)), 0, -np.cos(deg(150)))),
            "forward 90": front,
            "back 40": about((1, 0, 0), deg(40)) @ down,
            "down": down,
            "across": about((0, 0, 1), deg(-35)) @ front}


def posed(d, total, w, s):
    """The points after the arm has turned by `total`; the girdle takes its part of a high raise. Returns points and girdle degrees."""
    at, shoulder = d["points"], d["joints"][0]
    piv = np.array([PIVOT_X, -.035, PIVOT_Z])
    direction = unit(total @ (d["joints"][1] - d["joints"][0]))
    raised = np.degrees(np.arccos(np.clip(-direction[2], -1, 1)))
    g = max(0, raised - FREE_UP_TO) * SHARE
    # upward turn of the shoulder blade: about the front-back axis, the outer side goes up
    ahead = about((0, 0, 1), np.radians(-d.get("reach", REACH) * max(0, -direction[1])))
    girdle = ahead @ about((0, 1, 0), np.radians(-g))
    own = girdle.T @ total
    by_girdle = piv + (at - piv) @ girdle.T
    by_arm = piv + (shoulder + (at - shoulder) @ own.T - piv) @ girdle.T
    return at + (s - w)[:, None] * (by_girdle - at) + w[:, None] * (by_arm - at), g


def poses(d):
    """d: points, faces, arm (points that follow the arm), still (points that never do), joints and reach of a chest."""
    d = dict(d, arm=sorted(set(d["arm"])), still=sorted(set(d["still"])))
    w, s = weights(d)
    return {f"arm {name}": posed(d, total, w, s)[0] for name, total in turns(d).items()}
