"""Smooth weights and arm poses for the chest piece. numpy only, no bpy.

    python3 parts/chest_pose.py <chest.json> [name]
"""
import json
import sys

import numpy as np

PIVOT_X, PIVOT_Z = .008, .823       # collar bone on the breast bone
FREE_UP_TO, SHARE = 60, 1 / 3       # raising above this many degrees, the girdle takes this share
REACH = 18                          # unless the piece says otherwise: degrees that the shoulder goes forward round the breast bone when the arm points ahead


def load(path):
    d = json.load(open(path))
    d["points"] = np.array(d["points"], float)
    d["joints"] = np.array(d["joints"], float)
    n = len(d["points"])
    for k in ("arm", "still"):
        d[k] = sorted(set(d.get(k, [])))
        assert all(0 <= i < n for i in d[k]), f"index out of range in {k}"
    assert len(d["zone"]) == len(d["faces"]), "one zone for each face"
    return d


def harmonic(at, faces, fixed):
    """As weights() in pelvis.py: smooth between the fixed points, edges pull by 1/length."""
    n = len(at)
    pull = np.zeros((n, n))
    for f in faces:
        for i, j in zip(f, f[1:] + f[:1]):
            pull[i, j] = pull[j, i] = 1 / max(np.linalg.norm(at[i] - at[j]), 1e-6)
    system, known = np.diag(pull.sum(1) + 1e-9) - pull, np.zeros(n)
    for i, v in fixed.items():
        system[i], system[i, i], known[i] = 0, 1, v
    return np.linalg.solve(system, known).clip(0, 1)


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
    w = harmonic(at, faces, fixed)
    low = armpit_height(d)
    fixed = {i: 0. for i in range(len(at)) if at[i, 2] < low + 1e-6 or at[i, 0] <= PIVOT_X} | {i: 0. for i in d["still"] + mid} | {i: 1. for i in d["arm"]}
    s = harmonic(at, faces, fixed)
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


def quality(at, faces):
    """Same as quality() in limb.py: worst twist of a quad in degrees, long side over short side."""
    u = lambda v: v / max(np.linalg.norm(v), 1e-12)
    twist, aspect = [], []
    for f in faces:
        q = at[f]
        one = u(np.cross(q[1] - q[0], q[2] - q[0])) @ u(np.cross(q[2] - q[0], q[3] - q[0]))
        two = u(np.cross(q[1] - q[0], q[3] - q[0])) @ u(np.cross(q[2] - q[1], q[3] - q[1]))
        twist.append(np.degrees(np.arccos(np.clip(max(one, two), -1, 1))))
        e = np.linalg.norm(q - np.roll(q, 1, 0), axis=1)
        r = (e[0] + e[2]) / max(e[1] + e[3], 1e-12)
        aspect.append(max(r, 1 / max(r, 1e-12)))
    return np.array(twist), np.array(aspect)


class Volume:
    """Both halves of everything above `cut`, every opening closed with a fan from its middle."""

    def __init__(self, d, cut=.60):
        at = d["points"]
        n = len(at)
        self.n = n
        other = [i if at[i, 0] < 1e-6 else i + n for i in range(n)]
        faces = [f for f in d["faces"] if at[f, 2].max() > cut]
        faces = faces + [[other[i] for i in f[::-1]] for f in faces]
        sides = {(f[i - 1], f[i]) for f in faces for i in range(len(f))}
        follow = {b: a for a, b in sides if (b, a) not in sides}      # the boundary, turned the way the caps need
        self.tris = np.array([(f[0], f[i], f[i + 1]) for f in faces for i in range(1, len(f) - 1)])
        self.loops = []
        while follow:
            start, i = next(iter(follow.items()))
            del follow[start]
            loop = [start]
            while i != start and i in follow:
                loop.append(i)
                i = follow.pop(i)
            self.loops.append(loop + ([i] if i != start else []))

    def __call__(self, p):
        p = np.r_[p, p * [-1, 1, 1]]
        a, b, c = (p[self.tris[:, i]] for i in range(3))
        v = (a * np.cross(b, c)).sum()
        for loop in self.loops:
            q = p[loop]
            v += (q.mean(0) * np.cross(q, np.roll(q, -1, 0))).sum()
        return abs(v) / 6


def report(d, name=""):
    at, faces, zone = d["points"], d["faces"], d["zone"]
    w, s = weights(d)
    moving = [k for k, f in enumerate(faces) if s[f].max() > .02]
    f4 = [faces[k] for k in moving]
    vol = Volume(d)
    rest_volume = vol(at)
    edge = lambda p: np.array([[np.linalg.norm(p[f[i]] - p[f[i - 1]]) for i in range(4)] for f in f4])
    rest = edge(at)
    def where(k, ids):
        c = at[ids].mean(0)
        return f"{zone[moving[k]]} ({c[0]:.3f} {c[1]:.3f} {c[2]:.3f})"
    t = quality(at, f4)[0]
    print(f"POSE {name}: {len(at)} points, {len(faces)} faces in the half, {len(moving)} move; armpit z {armpit_height(d):.3f}")
    print(f"POSE {name} rest      : folded {(t > 90).sum():3}, twist {t.max():3.0f}° {where(t.argmax(), f4[t.argmax()])}")
    at_ = lambda m, i: at[m, i]
    half = w > .5
    free = half.copy(); free[d["arm"]] = False
    if free.any():
        print(f"POSE {name} reach     : w > .5 outside the arm goes down to z {at_(free, 2).min():.3f} and in to x {at_(free, 0).min():.3f} ({free.sum()} points)")
    out = {}
    for pose, total in turns(d).items():
        p, g = posed(d, total, w, s)
        out[pose] = p
        t = quality(p, f4)[0]
        r = edge(p) / np.maximum(rest, 1e-12)
        lo, hi = np.unravel_index(r.argmin(), r.shape), np.unravel_index(r.argmax(), r.shape)
        ends = lambda k: [f4[k[0]][k[1]], f4[k[0]][k[1] - 1]]
        folded = {}
        for k in np.where(t > 90)[0]:
            folded[zone[moving[k]]] = folded.get(zone[moving[k]], 0) + 1
        print(f"POSE {name} {pose:10}: folded {(t > 90).sum():3} {folded if folded else ''} volume {100 * vol(p) / rest_volume:3.0f} % girdle {g:2.0f}°\n"
              f"      twist {t.max():3.0f}° {where(t.argmax(), f4[t.argmax()])} | short {r[lo]:.2f} {where(lo[0], ends(lo))} | long {r[hi]:.2f} {where(hi[0], ends(hi))}")
    return w, s, out


if __name__ == "__main__":
    report(load(sys.argv[1]), sys.argv[2] if len(sys.argv) > 2 else "")
