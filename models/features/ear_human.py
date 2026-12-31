"""The human ear, with the flow of a real one: strips of the reference ear are closed (pieces.md P30), and a band of quads takes its
opening down to the port of the head."""
import os
from itertools import combinations

import numpy as np

import head
from body import real_body
from feature import KINDS, MODELS, Feature, Host
from flow import reduced, relieved
from mesh import around, borders, memo, quality


PORT = 10                       # points of the port `ear` of the head


@memo
def flow():
    """Quads of the ear without its band, and the points of the reference that became one."""
    p, faces = real_body("female")
    p = np.array(p / p[:, 2].max())
    skin = {tuple(sorted(f)) for f in head.surface(p, faces)[0]}
    rest = [f for f in faces if tuple(sorted(f)) not in skin and p[f][:, 0].min() > .02 and p[f][:, 2].min() > .87]
    # of what the head leaves out (ear, inside of eye and mouth) the ear is what lies furthest out
    near, seen, todo = around(rest), set(), [max((i for f in rest for i in f), key=lambda i: p[i, 0])]
    while todo:
        i = todo.pop()
        if i not in seen:
            seen.add(i)
            todo += near[i]
    d = KINDS["ear"]["human"]
    faces, groups = reduced(p, [f for f in rest if f[0] in seen], d["quads"], lambda c: d["edge"], lambda c: 10)
    return relieved(np.array([p[g].mean(0) for g in groups]), faces), groups


def band(outer, inner, bodies):
    """Quads from the longer ring `outer` to `inner`, both the same way round: one to one, and three to one where the rings need it.

    Of all the ways, the one with the shortest edges across, over all the `bodies` (points of each)."""
    n, m = len(outer), len(inner)
    many = (n - m) // 2
    far = sum(((at[outer][:, None] - at[inner][None]) ** 2).sum(2) for at in bodies)
    best = (np.inf,)
    for threes in combinations(range(m), many):
        steps = np.cumsum([0] + [3 if k in threes else 1 for k in range(m - 1)])
        for turn in range(n):
            on = (steps + turn) % n
            best = min(best, (far[on, range(m)].sum(), threes, on.tolist()))
    _, threes, on = best
    faces = []
    for k in range(m):
        a, b = inner[k], inner[(k + 1) % m]
        o = [outer[(on[k] + i) % n] for i in range(4 if k in threes else 2)]
        faces += [[a, b, o[1], o[0]], [b, o[3], o[2], o[1]]] if k in threes else [[a, b, o[1], o[0]]]
    return faces


def placed(variant, host):
    """The ten points of the port and those of the ear over it, by the size and the lean of the variant."""
    faces, groups = flow()
    body, _ = real_body(host.sex)
    p = np.array(body / body[:, 2].max())
    at = np.array([p[g].mean(0) for g in groups])
    root = host.ring("ear")
    lean, tilt = np.radians((variant["lean"], variant["tilt"]))
    q = (at - at[max(borders(faces), key=len)].mean(0)) * np.array(variant["size"])
    q = q @ np.array([[np.cos(lean), np.sin(lean), 0], [-np.sin(lean), np.cos(lean), 0], [0, 0, 1]])       # the back edge stands off the head
    q = q @ np.array([[1, 0, 0], [0, np.cos(tilt), np.sin(tilt)], [0, -np.sin(tilt), np.cos(tilt)]])
    return np.r_[root, q + root.mean(0) + np.array([variant["stand"], 0, 0])]


def joined(variant):
    """All the faces, those of the band last, and how many the band has. Chosen on man and woman at once, so that both have the same."""
    bodies = [placed(variant, Host(os.path.join(MODELS, "work", "pieces", f"head_{sex}.json"))) for sex in ("female", "male")]
    points = bodies[0]
    faces = [[i + PORT for i in f] for f in flow()[0]]
    port, ring = list(range(PORT)), max(borders(faces), key=len)
    turn = lambda ids: np.cross(points[ids] - points[ids].mean(0), np.roll(points[ids], -1, 0) - points[ids].mean(0)).sum(0)
    if turn(ring) @ turn(port) < 0:
        ring = ring[::-1]
    new = band(ring, port, bodies)
    sides = {(f[i - 1], f[i]) for f in faces for i in range(len(f))}
    if any((f[i - 1], f[i]) in sides for f in new for i in range(4)):
        faces = [f[::-1] for f in faces]
    return [f[::-1] for f in faces + new], len(new)              # out: against the faces of the head round the port


def build(variant, host):
    faces, new = joined(variant)
    points = eased(placed(variant, host), faces, set(range(PORT)))
    least = KINDS["ear"]["shape"]["clear"] * (host.landmarks["crown"][2] - host.landmarks["chin"][2])
    for i in range(PORT, len(points)):
        _, normal, out = host.skin(points[i])
        if out < least:
            points[i] += normal * (least - out)
    return Feature(points, faces, ["rim"] * (len(faces) - new) + ["stalk"] * new, range(PORT))


def eased(points, faces, fixed):
    """The corners of a quad that is folded go towards their neighbours, a little at a time, until none is over 55 degrees."""
    near = around(faces)
    for _ in range(60):
        twist = quality(points, faces)[0]
        bad = {i for k in np.where(twist > 55)[0] for i in faces[k]} - fixed
        if not bad:
            break
        points = points.copy()
        for i in bad:
            points[i] += .15 * (points[list(near[i])].mean(0) - points[i])
    return points
