"""The bend test must tell apart the joints of the references.  python3 parts/test_bend.py"""
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from bend import bend

SIDES = 8


def tube(front, back):
    """A tube of radius 1 and length 12. `front` and `back`: heights of the loops at the joint on each side; when they differ, the extra ones merge."""
    rows, middle = [-6, -3], max(len(front), len(back))
    f, b = ([h[0]] * (middle - len(h)) + list(h) for h in (front, back))
    points, faces = [], []
    angle = [2 * np.pi * (i + .5) / SIDES for i in range(SIDES)]
    for z in rows:
        points += [(np.cos(a), np.sin(a), z) for a in angle]
    for i in range(middle):
        points += [(np.cos(a), np.sin(a), f[i] if np.sin(a) < 0 else b[i]) for a in angle]
    for z in (3, 6):
        points += [(np.cos(a), np.sin(a), z) for a in angle]
    n = len(points) // SIDES
    for r in range(n - 1):
        for i in range(SIDES):
            j = (i + 1) % SIDES
            faces.append([r * SIDES + i, r * SIDES + j, (r + 1) * SIDES + j, (r + 1) * SIDES + i])
    return np.array(points), faces


def measure(front, back):
    points, faces = tube(front, back)
    return bend(points, faces, (0, 0, -6), (0, 0, 0), (0, 0, 6), (0, 1, 0))


three_two, two_two, two_one, one = measure((-.6, 0, .6), (-.6, .6)), measure((-.6, .6), (-.6, .6)), measure((-.6, .6), (0,)), measure((0,), (0,))
for name, m in (("three in front, two behind", three_two), ("two full loops", two_two), ("two that merge into one", two_one), ("a single loop", one)):
    print(f"{name:28}", m)
assert three_two["volume"] > two_two["volume"] > two_one["volume"], "the order of the references is lost"
assert three_two["volume"] >= .8 and one["volume"] < .8, "the limit does not separate good from bad"
assert (three_two["outer"], one["outer"], one["inner"]) == (3, 1, 1), "loops counted wrong"
print("ok")
