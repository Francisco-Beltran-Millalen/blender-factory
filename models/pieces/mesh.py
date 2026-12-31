"""What several pieces ask of a mesh of faces: edges, neighbours, borders, the shape of the quads. numpy only."""
import copy

import numpy as np


def key(a, b):
    return (min(a, b), max(a, b))


def edges_of(faces):
    """Edge: the faces on it."""
    of = {}
    for k, f in enumerate(faces):
        for i in range(len(f)):
            of.setdefault(key(f[i - 1], f[i]), []).append(k)
    return of


def around(faces):
    """Point: the points it shares an edge with."""
    near = {}
    for f in faces:
        for i in range(len(f)):
            near.setdefault(f[i], set()).update((f[i - 1], f[(i + 1) % len(f)]))
    return near


def borders(faces):
    """The open edges, as loops."""
    of, after, out = edges_of(faces), {}, []
    for f in faces:
        for i in range(len(f)):
            if len(of[key(f[i - 1], f[i])]) == 1:
                after[f[i - 1]] = f[i]
    while after:
        start, i = next(iter(after.items()))
        del after[start]
        loop = [start]
        while i != start and i in after:
            loop.append(i)
            i = after.pop(i)
        out.append(loop + ([i] if i != start else []))
    return out


def quality(at, faces):
    """Worst twist of a quad in degrees, and long side over short side."""
    unit = lambda v: v / max(np.linalg.norm(v), 1e-12)
    twist, aspect = [], []
    for f in faces:
        q = at[f]
        one = unit(np.cross(q[1] - q[0], q[2] - q[0])) @ unit(np.cross(q[2] - q[0], q[3] - q[0]))
        two = unit(np.cross(q[1] - q[0], q[3] - q[0])) @ unit(np.cross(q[2] - q[1], q[3] - q[1]))
        twist.append(np.degrees(np.arccos(np.clip(max(one, two), -1, 1))))
        e = np.linalg.norm(q - np.roll(q, 1, 0), axis=1)
        r = (e[0] + e[2]) / max(e[1] + e[3], 1e-12)
        aspect.append(max(r, 1 / max(r, 1e-12)))
    return np.array(twist), np.array(aspect)


def warp(a, b, soft=1e-5):
    """The smoothest move of space that takes the places a to b, the same on both sides."""
    side = a[:, 0] > 1e-4
    a, b = np.r_[a, a[side] * [-1, 1, 1]], np.r_[b, b[side] * [-1, 1, 1]]
    n, one = len(a), np.c_[np.ones(len(a)), a]
    m = np.block([[np.linalg.norm(a[:, None] - a[None], axis=2) + soft * np.eye(n), one], [one.T, np.zeros((4, 4))]])
    w = np.linalg.solve(m, np.r_[b, np.zeros((4, 3))])
    return lambda q: np.linalg.norm(q[:, None] - a[None], axis=2) @ w[:n] + np.c_[np.ones(len(q)), q] @ w[n:]


def memo(make):
    """Made once in a run; every caller gets its own copy, so that it may change it."""
    kept = {}

    def get(*args):
        if args not in kept:
            kept[args] = make(*args)
        return copy.deepcopy(kept[args])
    return get
