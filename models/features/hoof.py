"""Cloven hooves, and what every fantasy foot shares: a tube of 12 from the ring of the ankle down to the floor (claw.py uses it too).

Port points: 0 to the front, 3 to the outside, 6 to the back, 9 to the inside. Point 0 runs down the instep, point 6 down the heel.
Local space: x to the outside and f ahead, both over the width of the ankle ring (a); z over its height (H), 0 on the floor.
The last ring is split from front to back (points 0 and 6) into two loops of 8, one per claw of the hoof."""
import numpy as np

from feature import Feature

N = 12


def bent(value, power):
    return np.sign(value) * np.abs(value) ** power


class Build:
    def __init__(self, host, size):
        self.size = size                # of everything across and ahead, and of the toes: Warcraft feet are a bit too large
        self.ring = host.ring("ankle")
        self.origin, self.high = self.ring.mean(0)[:2], self.ring[:, 2].mean()
        self.wide = 2 * np.linalg.norm(self.ring[:, :2] - self.origin, axis=1).mean()
        # the foot points where the foot it replaces points
        toes = sorted({i for f, z in zip(host.faces, host.zone) if z == "toes" for i in f})
        ahead = host.points[toes].mean(0)[:2] - self.origin
        self.ahead = ahead / np.linalg.norm(ahead)
        self.out = np.array([-self.ahead[1], self.ahead[0]])
        self.points, self.faces, self.zone = [p for p in self.ring], [], []

    def place(self, x, f, z):
        """A point of the local space in the space of the body."""
        xy = self.origin + self.wide * self.size * (x * self.out + f * self.ahead)
        return np.array([*xy, max(z, 0.) * self.high])

    def add(self, points):
        first = len(self.points)
        self.points += list(points)
        return list(range(first, len(self.points)))

    def join(self, upper, lower, zone):
        n = len(upper)
        for i in range(n):
            self.faces.append([upper[i], lower[i], lower[(i + 1) % n], upper[(i + 1) % n]])
            self.zone.append(zone)

    def point_to(self, ring, tip):
        t = self.add([tip])[0]
        for i in range(len(ring)):
            self.faces.append([ring[(i + 1) % len(ring)], ring[i], t])
            self.zone.append("tip")

    def leg_ring(self, row, variant):
        """A ring of the foot from [z of the front, f of the front, z of the back, f of the back, half width, jag down, jag out]."""
        z1, f1, z0, f0, half, *jag = row
        down, out = jag or (0, 0)
        points = []
        for i in range(N):
            a = 2 * np.pi * i / N
            share = (1 + bent(np.cos(a), variant.get("box", .8))) / 2
            x = half * bent(np.sin(a), variant.get("box", .8))
            f, z = f0 + (f1 - f0) * share, z0 + (z1 - z0) * share
            if z0 == 0 and np.cos(a) < -.8:             # the sole of the foot lies flat
                z = 0
            if i % 2 == 0:                              # a lock of hair hangs and stands out
                x, f, z = x + out * np.sin(a), f + out * np.cos(a), z - down
            points.append(self.place(x, f, z))
        return self.add(points)


def hooves(b, last, variant):
    """Two claws: the last ring split from front to back."""
    wall = b.add([(b.points[last[0]] + b.points[last[6]]) / 2])[0]
    outline = np.array(variant["sole"], float)          # [x, f] of the outer claw: port points 0 to 6, then the middle of the cleft side
    centre = outline.mean(0)
    top, lean = variant["hoof_top"], np.array([0, -variant["lean"]])
    height = variant["hoof_height"]
    for side, ids, order in ((1, (0, 1, 2, 3, 4, 5, 6, None), range(8)), (-1, (6, 7, 8, 9, 10, 11, 0, None), (6, 5, 4, 3, 2, 1, 0, 7))):
        loop = [wall if i is None else last[i] for i in ids]
        shape = outline[list(order)] * [side, 1]
        middle = centre * [side, 1]
        # the two claws open towards the floor: at the top the cleft is narrow
        near = [variant["cleft"] * side if k in (0, 6, 7) else None for k in order]
        upper = b.add([b.place(x if near[n] is None else near[n], f, height)
                       for n, (x, f) in enumerate(middle + (shape - middle) * top + lean)])
        sole = b.add([b.place(*q, 0) for q in shape])
        b.join(loop, upper, "foot")
        b.join(upper, sole, "hoof")
        k = [sole[list(order).index(j)] for j in range(8)]     # in the order of the outline
        for quad in ((0, 1, 2, 7), (7, 2, 5, 6), (2, 3, 4, 5)):
            face = [k[j] for j in quad]
            b.faces.append(face[::-1] if side == 1 else face)
            b.zone.append("hoof")


def legs(variant, host):
    """The tube down the `rows` of a variant: the build and its rings, the first one the ankle."""
    b = Build(host, variant.get("size", 1.))
    rows = [list(range(N))]
    for row in variant["rows"]:
        rows.append(b.leg_ring(row, variant))
        b.join(rows[-2], rows[-1], "tuft" if len(rows) - 2 in variant.get("tuft", ()) else "foot")
    return b, rows


def build(variant, host):
    """One left foot with a hoof on the ankle of the body."""
    b, rows = legs(variant, host)
    hooves(b, rows[-1], variant)
    return Feature(np.array(b.points), b.faces, b.zone, range(N))


def rules(f, variant, host):
    """F1 to F4: nothing under the floor, a flat sole on it, the two feet apart, one side out all over."""
    p, bad = f.points, []
    high = host.ring("ankle")[:, 2].mean()
    if p[:, 2].min() < 0:
        bad.append(f"F1 {-p[:, 2].min():.4f} under the floor")
    down = p[:, 2] < .03 * high
    if np.abs(p[down, 2]).max() > 0 or down.sum() < 8:
        bad.append(f"F2 the sole is not flat on the floor: {(p[:, 2] == 0).sum()} points on it, {(p[down, 2] > 0).sum()} just over it")
    if p[:, 0].min() <= 0:
        bad.append("F3 the two feet go through each other")
    sides = [(q[i - 1], q[i]) for q in f.faces for i in range(len(q))]
    if len(sides) != len(set(sides)):
        bad.append("F4 two neighbour faces look to opposite sides")
    return bad
