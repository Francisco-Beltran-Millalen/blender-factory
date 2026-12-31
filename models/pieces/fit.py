"""Fits a plan of loops to a real surface, by least squares. Used by foot.py, hand.py and the pieces that follow them. Rules P12 and P13.

Points are numpy arrays (n, 3); faces are lists of point indices, quads and triangles. Runs inside Blender.
"""
import sys

import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree


def outwards(points, faces):
    """Every face turned the way of its neighbours, and all of them out."""
    sides = {}
    for k, f in enumerate(faces):
        for i in range(len(f)):
            sides.setdefault(frozenset((f[i - 1], f[i])), []).append((k, f[i - 1]))
    done, todo = {0: False}, [0]
    while todo:
        k = todo.pop()
        f = faces[k]
        for i in range(len(f)):
            for other, first in sides[frozenset((f[i - 1], f[i]))]:
                if other != k and other not in done:
                    done[other] = done[k] ^ (first == f[i - 1])
                    todo.append(other)
    faces = [f[::-1] if done[k] else f for k, f in enumerate(faces)]
    a, b, c = (points[triangles(faces)[:, i]] - points.mean(0) for i in range(3))
    return faces if (a * np.cross(b, c)).sum() > 0 else [f[::-1] for f in faces]


def triangles(faces):
    return np.array([(f[0], f[i], f[i + 1]) for f in faces for i in range(1, len(f) - 1)])


def spread(points, tris, n, rng):
    """n points spread evenly over the surface: positions, triangle and weights."""
    a, b, c = (points[tris[:, i]] for i in range(3))
    area = np.linalg.norm(np.cross(b - a, c - a), axis=1)
    pick = rng.choice(len(tris), n, p=area / area.sum())
    r, s = np.sqrt(rng.random(n)), rng.random(n)
    w = np.c_[1 - r, r * (1 - s), r * s]
    return (points[tris[pick]] * w[:, :, None]).sum(1), pick, w


def weights(p, a, b, c):
    m = np.stack([b - a, c - a], 2)
    uv = np.einsum("nij,nj->ni", np.linalg.pinv(m), p - a)
    w = np.c_[1 - uv.sum(1), uv].clip(0, 1)
    return w / w.sum(1, keepdims=True)


def nearest(tree, points):
    hits = [tree.find_nearest(Vector(p)) for p in points]
    return np.array([h[0] for h in hits]), np.array([h[1] for h in hits]), np.array([h[2] for h in hits]), np.array([h[3] for h in hits])


def fit(points, faces, target, inside, held=(), rounds=30):
    """Moves the points until the flat faces lie as close as they can to the real surface, both ways.

    target: (points, quads) of the real part. inside: which points of the real surface count, a function of an array of points.
    held: list of (point indices, axis, value): borders that stay in their plane, such as the ring where the next part begins.
    Returns the points and the distance of 5000 places of the real surface to the result.
    """
    rng = np.random.default_rng(1)
    goal, goal_faces = target
    goal_tris, tris = triangles(goal_faces), triangles(faces)
    goal_tree = BVHTree.FromPolygons([Vector(p) for p in goal], goal_tris.tolist())
    n = len(points)
    edges = {frozenset((f[i], f[i - 1])) for f in faces for i in range(len(f))}
    lap = np.zeros((n, n))
    for i, j in map(tuple, edges):
        lap[i, i] += 1; lap[j, j] += 1; lap[i, j] -= 1; lap[j, i] -= 1
    lap /= np.diag(lap)[:, None]
    q, qt, _ = spread(goal, goal_tris, 5000, rng)
    normal = np.cross(goal[goal_tris[:, 1]] - goal[goal_tris[:, 0]], goal[goal_tris[:, 2]] - goal[goal_tris[:, 0]])
    normal /= np.linalg.norm(normal, axis=1, keepdims=True)
    keep = inside(q)
    q, qn = q[keep], normal[qt[keep]]
    start = points.copy()
    for step in range(rounds):
        tree = BVHTree.FromPolygons([Vector(p) for p in points], tris.tolist())
        hit, hn, t, _ = nearest(tree, q)
        same = (hn * qn).sum(1) > .2          # a toe does not pull on its neighbour
        rows, want = [], []
        w = weights(hit[same], *(points[tris[t[same]][:, i]] for i in range(3)))
        a = np.zeros((same.sum(), n)); np.put_along_axis(a, tris[t[same]], w, 1)
        s, st, sw = spread(points, tris, 2500, rng)
        sn = np.cross(points[tris[st][:, 1]] - points[tris[st][:, 0]], points[tris[st][:, 2]] - points[tris[st][:, 0]])
        there, tn, _, _ = nearest(goal_tree, s)
        good = (sn * tn).sum(1) > 0
        b = np.zeros((good.sum(), n)); np.put_along_axis(b, tris[st[good]], sw[good], 1)
        smooth = (40 if step < 10 else 14 if step < 20 else 6) ** .5
        A = np.vstack([a, b, smooth * lap, .3 * np.eye(n)])
        B = np.vstack([q[same], there[good], smooth * lap @ start, .3 * points])
        normal_, right = A.T @ A, A.T @ B
        new = np.linalg.solve(normal_, right)
        for axis in {axis for _, axis, _ in held}:
            fixed, side = normal_.copy(), right[:, axis].copy()
            for which, own, value in held:
                if own == axis:
                    fixed[which, which] += 900
                    side[which] += 900 * value
            new[:, axis] = np.linalg.solve(fixed, side)
        points = new
    tree = BVHTree.FromPolygons([Vector(p) for p in points], tris.tolist())
    _, hn, _, far = nearest(tree, q)
    if ((hn * qn).sum(1) < 0).mean() > .03:
        sys.exit("part of the plan faces inwards")
    return points, far
