"""Clawed feet with three or four toes: the tube of hoof.py, its last ring upright and split by walls from top to bottom into three
loops (6, 8, 6) or four of 6, one per toe. A spur may stand on the heel."""
import numpy as np

from feature import Feature
from hoof import N, bent, legs, rules                # the rules F1 to F4 are those of every foot

# per toe: the points of the last ring of the foot, in order, and the wall points ("a", "b", "c") that are added
LOOPS = {3: ((9, 10, 11, "a", 7, 8), (11, 0, 1, "b", 5, 6, 7, "a"), (1, 2, 3, 4, 5, "b")),
         4: ((9, 10, 11, "a", 7, 8), (11, 0, "b", 6, 7, "a"), (0, 1, "c", 5, 6, "b"), (1, 2, 3, 4, 5, "c"))}
WALLS = {3: {"a": (11, 7), "b": (1, 5)}, 4: {"a": (11, 7), "b": (0, 6), "c": (1, 5)}}
# where each point of a loop lies on the section of its toe: degrees from the outside, up positive, seen from the front
ANGLES = {6: {9: (180, 120, 60, 0, -60, -120), 1: (120, 60, 0, -60, -120, 180), "mid": (135, 45, 0, -45, -135, 180)},
          8: (135, 90, 45, 0, -45, -90, -135, 180)}


def toes(b, last, variant):
    """Three or four toes with a claw each, out of an upright ring."""
    count = len(variant["toe"])
    walls = {}
    for name, (up, low) in WALLS[count].items():
        mid = (b.points[last[up]] + b.points[last[low]]) / 2
        mid[:2] -= b.ahead * b.wide * b.size * variant.get("web", .1)
        walls[name] = b.add([mid])[0]
    for (splay, length, width, height), keys in zip(variant["toe"], LOOPS[count]):
        loop = [walls[k] if isinstance(k, str) else last[k] for k in keys]
        angles = ANGLES[8] if len(keys) == 8 else ANGLES[6][keys[0] if keys[0] in (9, 1) else "mid"]
        base = np.mean([b.points[i] for i in loop], axis=0)
        x0, f0 = (base[:2] - b.origin) @ b.out / (b.wide * b.size), (base[:2] - b.origin) @ b.ahead / (b.wide * b.size)
        turn = np.radians(splay)
        way, side = np.array([np.sin(turn), np.cos(turn)]), np.array([np.cos(turn), -np.sin(turn)])
        previous = loop
        # [along the toe, half width, half height, bottom over the floor], sizes over the toe's own; the last rings are the claw
        for n, (s, w, h, off) in enumerate(variant["profile"]):
            at = np.array([x0, f0]) + way * s * length
            half, tall = w * width, h * height
            ring = []
            for angle in np.radians(angles):
                c, sine = bent(np.cos(angle), .75), bent(np.sin(angle), .75)
                flat = off == 0 and np.sin(angle) < -.5
                z = 0 if flat else (off + (1 + sine) * tall) * b.size * b.wide / b.high
                ring.append(b.place(*(at + side * half * c), z))
            new = b.add(ring)
            b.join(previous, new, "claw" if n >= variant["claw_from"] else "toe")
            previous = new
        tip = np.array([x0, f0]) + way * variant["tip"] * length
        b.point_to(previous, b.place(*tip, 0))


def spur(b, rows, variant):
    """A claw on the heel: the two faces at the back between two rings are pulled out to a point."""
    upper, lower = rows[variant["at"]], rows[variant["at"] + 1]
    gone = [[upper[i], lower[i], lower[i + 1], upper[i + 1]] for i in (5, 6)]
    for f in gone:
        k = b.faces.index(f)
        del b.faces[k], b.zone[k]
    loop = [upper[5], lower[5], lower[6], lower[7], upper[7], upper[6]]
    centre = np.mean([b.points[i] for i in loop], axis=0)
    back = np.r_[-b.ahead, 0]
    out, drop = variant["length"] * b.wide * b.size, variant["drop"] * b.high
    ring = b.add([centre + (b.points[i] - centre) * variant["width"] + back * out * .35 - [0, 0, drop * .2] for i in loop])
    for i in range(6):
        b.faces.append([loop[i], loop[(i + 1) % 6], ring[(i + 1) % 6], ring[i]])
        b.zone.append("claw")
    tip = centre + back * out - [0, 0, drop]
    tip[2] = max(tip[2], 0)
    t = b.add([tip])[0]
    for i in range(6):
        b.faces.append([ring[i], ring[(i + 1) % 6], t])
        b.zone.append("tip")


def build(variant, host):
    """One left clawed foot on the ankle of the body."""
    b, rows = legs(variant, host)
    toes(b, rows[-1], variant)
    if "spur" in variant:
        spur(b, rows, variant["spur"])
    return Feature(np.array(b.points), b.faces, b.zone, range(N))
