"""The tiefling's body and head: the female orc's mesh, as sculpted by hand, carried to the measures of the tiefling's sheet.
    blender -b races/versions/orc_female_2026-12-26_base.blend --python races/tiefling_body.py -- out.blend
Method in docs/methods/races.md. It writes a new file and never the donor."""
import os
import sys

import bpy
import numpy as np
from math import cos, pi, radians, sin
from mathutils import Vector

U = 1.75 / 868                          # metres in one pixel of the sheet's figures: skull at 62, floor at 930
FLOOR, MID, BACK = 930, 188, 472        # floor; middle of the front figure; pixel over y = 0 in the side figure
PARTS = "Torso Bust Arms Legs Feet Face Mask Ears".split()
Z = lambda p: (FLOOR - p) * U
Y = lambda p: (p - BACK) * U

body = {n: bpy.data.objects["OrcFemale" + n] for n in PARTS + ["Eyes", "Tusks"]}
src = {n: np.array([body[n].matrix_world @ v.co for v in body[n].data.vertices]) for n in PARTS}


def surface(names):
    """Points along the edges of some parts, dense enough to measure a section."""
    out = []
    for n in names:
        for e in body[n].data.edges:
            a, b = src[n][list(e.vertices)]
            out += [a + (b - a) * t for t in np.linspace(0, 1, 25)]
    return np.array(out)


TRUNK, LIMB, ARM = surface(("Torso", "Bust", "Legs")), surface(("Legs",)), surface(("Arms",))


def near(cloud, z, tol=0.004):
    return cloud[abs(cloud[:, 2] - z) < tol]


class Warp:
    """Smooth map that takes each landmark to its place; the figure's two halves are both given, so the middle stays in the middle."""
    def __init__(self, pairs):
        a, b = (np.array([p[i] for p in pairs], float) for i in (0, 1))
        keep = np.unique((a / 5e-4).round(), axis=0, return_index=True)[1]
        a, b = a[keep], b[keep]
        side = a[:, 0] > 1e-4
        flip = np.array([-1, 1, 1])
        self.a = np.vstack([a, a[side] * flip])
        b = np.vstack([b, b[side] * flip])
        n, P = len(self.a), self.poly(self.a)
        A = np.zeros((n + 4, n + 4))
        A[:n, :n], A[:n, n:], A[n:, :n] = self.kernel(self.a), P, P.T
        self.w = np.linalg.solve(A, np.vstack([b - self.a, np.zeros((4, 3))]))

    def poly(self, p):
        return np.hstack([np.ones((len(p), 1)), p])

    def kernel(self, p):
        return np.linalg.norm(p[:, None] - self.a[None], axis=2)

    def __call__(self, p):
        return p + np.hstack([self.kernel(p), self.poly(p)]) @ self.w


def ring(cloud, z, to_z, out, inn, front, back):
    """Four landmarks of a limb's section: outer, inner, front and back points. Metres."""
    s = near(cloud, z)
    lo, hi = s.min(0), s.max(0)
    pairs = []
    for axis, pick, value in ((0, np.argmax, out), (0, np.argmin, inn), (1, np.argmin, front), (1, np.argmax, back)):
        p = s[pick(s[:, axis])].copy()
        p[2] = z
        t = (p - lo) / np.maximum(hi - lo, 1e-6)
        q = np.array([inn + (out - inn) * t[0], front + (back - front) * t[1], to_z])
        q[axis] = value
        pairs.append((p, q))
    return pairs


# ---- trunk: donor height; sheet height, half width, front and back, in pixels (front and back at the middle plane)
trunk = [
    (1.665, 194, 17.5, 459, 490),
    (1.560, 226, None, 450, 505),
    (1.490, 250, None, 433, 512),
    (1.420, 285, None, 420, 509),
    (1.355, 312, 48, 411, 501),
    (1.300, 328, 44, 409, 494),
    (1.240, 347, 41.5, 407, 490),
    (1.170, 372, 50, 403, 492),
    (1.100, 402, 72, 402, 503),
    (1.000, 440, 90, 403, 517),
]
pairs = []
for z, y, half, front, back in trunk:
    s = near(TRUNK, z, 0.006)
    m = s[s[:, 0] < 0.004]
    for p, v in ((m[np.argmin(m[:, 1])], front), (m[np.argmax(m[:, 1])], back)):
        pairs.append(((0, p[1], z), (0, Y(v), Z(y))))
    if half:
        p = s[np.argmax(s[:, 0])]
        t = (p[1] - s[:, 1].min()) / np.ptp(s[:, 1])
        pairs.append(((p[0], p[1], z), (half * U, Y(front + (back - front) * t), Z(y))))
# trapezius, collar, shoulder, armpit and bust: nearest donor point to a place, and where the sheet has it
P = lambda n, at: src[n][np.argmin(np.linalg.norm(src[n] - np.array(at), axis=1))]
for n, at, to in (
    ("Torso", (0.075, 0.03, 1.645), (21, 481, 205)),
    ("Torso", (0.150, 0.03, 1.610), (50, 484, 217)),
    ("Torso", (0.225, 0.03, 1.595), (74, 486, 227.5)),
    ("Torso", (0.120, -0.07, 1.575), (45, 455, 238)),
):
    pairs.append((P(n, at), (to[0] * U, Y(to[1]), Z(to[2]))))
b = src["Bust"]
for i, to in ((np.argmin(b[:, 1]), (30, 397, 282)), (np.argmax(b[:, 0]), (61, 438, 284)),
              (np.argmin(b[:, 2]), (29, 412, 308)), (np.argmax(b[:, 2]), (31, 428, 250)), (np.argmin(b[:, 0]), (3, 417, 281)),
              (P("Bust", (0.145, -0.13, 1.43)), (56, 417, 284)), (P("Bust", (0.083, -0.17, 1.485)), (31, 412, 264)),
              (P("Bust", (0.130, -0.12, 1.49)), (51, 428, 262))):
    pairs.append((b[i] if np.ndim(i) == 0 else i, (to[0] * U, Y(to[1]), Z(to[2]))))
# ---- legs: donor height; sheet height, outer and inner half distance, front and back
crotch = min((p for p in src["Legs"] if p[0] < 1e-4), key=lambda p: p[2])
pairs.append((crotch, (0, Y(462), Z(481))))
legs = [
    (0.880, 500, 96, 6, 405, 508),
    (0.750, 560, 92, 23, 414, 497),
    (0.670, 610, 86, 35, 431, 487),
    (0.620, 645, 89, 44, 436, 484),
    (0.550, 680, 101, 51, 450, 504),
    (0.440, 735, 107, 60, 459, 516),
    (0.320, 790, 104, 70, 467, 509),
    (0.210, 858, 101, 76.5, 473, 503),
    (0.176, 874, 101.5, 76, 472, 505),
]
for z, y, out, inn, front, back in legs:
    pairs += ring(LIMB, z, Z(y), out * U, inn * U, Y(front), Y(back))

# ---- head: millimetres, read off the front and side faces of the sheet; indices of the donor's points
EYE = np.array([36, -61, 1588.0])       # centre of the eyeball
LID = 32.8                              # radius of the lids' inner edge


def on_ball(x, z, r=LID):
    return EYE[1] - np.sqrt(max(r * r - (x - EYE[0]) ** 2 - (z - EYE[2]) ** 2, 16))


mask = {
    48: (0, -117, 1634), 49: (0, -114, 1613), 102: (0, -109, 1600), 50: (0, -105, 1584), 51: (0, -112, 1569), 52: (0, -125, 1555),
    53: (0, -122.5, 1549), 54: (0, -110, 1543.5), 55: (6, -113, 1612.5), 103: (5.5, -107, 1600), 56: (5, -102.5, 1584), 57: (6, -108, 1568),
    58: (6, -119, 1555), 59: (6.5, -118, 1548.5), 60: (12, -104, 1552), 61: (9, -107, 1544), 40: (9.5, -98, 1579), 101: (11, -103, 1595),
    41: (15, -109, 1603), 42: (42, -106, 1615), 43: (66, -87, 1618), 44: (78.5, -42, 1598), 45: (71, -64, 1573), 46: (47, -87, 1561),
    47: (19, -97, 1562), 62: (18, -115, 1633), 63: (43, -103, 1640), 64: (68, -62, 1642), 65: (77, -44, 1632), 66: (79, -42, 1607)}
# lids, column by column from the inner corner over the top: (hidden edge, edge, lash line, fold); x and z of the last three
lids = {(0, 1, 2, 3): ((24, 1581.5), (20, 1580), (14.5, 1579)), (97, 98, 99, 100): ((27, 1587), (24, 1592.5), (17.5, 1593)),
        (4, 5, 6, 7): ((31, 1591.8), (28.5, 1598), (24, 1603.5)), (8, 9, 10, 11): ((38, 1596), (37, 1604), (36, 1609.5)),
        (12, 13, 14, 15): ((47, 1597.8), (48, 1606), (49, 1611.5)), (16, 17, 18, 19): ((56.5, 1597.3), (59.5, 1606), (62, 1611)),
        (20, 21, 22, 23): ((64, 1593.3), (71, 1603.5), (75.5, 1600)), (24, 25, 26, 27): ((58.5, 1584), (60.5, 1582), (63, 1575)),
        (28, 29, 30, 31): ((50.5, 1578), (51, 1575.7), (51.5, 1568)), (32, 33, 34, 35): ((41, 1576.3), (41, 1574), (39.5, 1566.5)),
        (36, 37, 38, 39): ((31, 1578), (30, 1575.8), (25.5, 1569.5))}
depth = {99: -95, 6: -96.5, 10: -95.5, 14: -90.5, 18: -82, 22: -68, 23: -59, 3: -95, 100: -98, 7: -100, 11: -101, 15: -98.5, 19: -89, 27: -77, 31: -87, 35: -92, 39: -94}
for (a, b1, c, d), (p, q, r) in lids.items():
    mask[b1] = (p[0], on_ball(*p), p[1])
    mask[a] = (p[0], on_ball(*p) + 4, p[1])
    mask[c] = (q[0], depth.get(c, on_ball(*q) - 1.4), q[1])
    mask[d] = (r[0], depth[d], r[1])
face = {
    38: (0, -111, 1534), 39: (8, -110, 1535.3), 40: (15.5, -104, 1531.5), 35: (0, -111, 1529.3), 36: (9, -109, 1529.3), 37: (16.5, -103.5, 1528.8),
    32: (0, -105, 1527.6), 33: (11, -102, 1527.8), 34: (21.5, -95, 1528.3), 41: (0, -108.5, 1526), 42: (9, -106.5, 1526.2), 43: (16, -101.5, 1527.3),
    44: (0, -107, 1519.5), 45: (9, -104.5, 1520), 46: (16, -98.5, 1524), 47: (0, -109, 1539), 48: (7.5, -107, 1540), 49: (22, -96, 1541),
    50: (36, -83.5, 1530), 51: (24, -90, 1515), 52: (13, -98, 1511), 53: (0, -100, 1511), 54: (0, -96, 1499), 55: (8.5, -94, 1499.5),
    56: (0, -89, 1489.5), 57: (7.5, -87, 1490.5), 58: (17, -79, 1495), 59: (31, -59, 1505), 31: (40, -64, 1521), 60: (46, -29, 1520),
    121: (38.5, -44, 1511.5), 120: (25, -63, 1500), 23: (25, -95, 1551), 24: (45, -86, 1549), 30: (41, -82.5, 1539.5), 29: (55, -60, 1544),
    28: (60, -30, 1540), 25: (64, -62, 1559), 27: (71, -33, 1558), 26: (77.5, -41, 1579),
    61: (0, -112, 1667), 62: (19, -110, 1668), 63: (42, -90, 1667), 64: (0, -86, 1708), 65: (18, -82, 1707), 66: (44, -70, 1703), 67: (65, -58, 1676),
    68: (0, -41, 1738), 72: (24, -37, 1735.5), 69: (0, 13, 1733), 70: (0, 58, 1708), 71: (0, 84, 1671), 117: (20, 89, 1652), 96: (0, 92, 1630),
    101: (0, 86, 1605), 106: (0, 71, 1587), 111: (0, 58, 1577), 116: (0, 45, 1561), 9: (0, 33, 1534), 8: (11, 32, 1537), 7: (20, 29, 1535),
    6: (30, 23, 1533), 5: (35, 11, 1530), 4: (36.5, -2, 1525), 3: (34, -16, 1518), 2: (27, -28, 1513), 1: (14, -37, 1510), 0: (0, -39, 1508),
    118: (0, -63, 1498), 119: (9, -61, 1498), 92: (79, -6, 1604), 84: (75, -20, 1652), 88: (78, -9, 1633), 80: (68, -20, 1693), 76: (50, -31, 1717),
    93: (70, 36, 1604), 97: (77, -8, 1578), 102: (67, 0, 1556), 107: (62, -5, 1541), 112: (57, -11, 1529), 122: (53, 2, 1533), 123: (57, 7, 1545)}
pairs += [(src["Mask"][i], np.array(p) / 1000) for i, p in mask.items()]
pairs += [(src["Face"][i], np.array(p) / 1000) for i, p in face.items()]
main = Warp(pairs)

# ---- arms: donor height; sheet height, outer and inner half distance, front and back
arms = [
    (1.585, 233, 84, None, 468, 507),
    (1.550, 243, 91, None, 463, 512),
    (1.490, 262, 95, None, 459, 513),
    (1.400, 305, 95, 63, 465, 506),
    (1.320, 330, 97, 68, 464, 503),
    (1.250, 353, 102, 74, 462, 500),
    (1.180, 385, 113, 80, 457, 499),
    (1.080, 425, 127, 98, 456, 491),
    (0.990, 465, 136, 117, 453, 480),
]
hang = []
for z, y, out, inn, front, back in arms:
    if inn is None:
        s = near(ARM, z)
        p = s[np.argmax(s[:, 0])]
        hang.append(((p[0], p[1], z), (out * U, Y(486), Z(y))))
        for pick, v in ((np.argmin, front), (np.argmax, back)):
            p = s[pick(s[:, 1])]
            hang.append(((p[0], p[1], z), (p[0] / s[:, 0].max() * out * U, Y(v), Z(y))))
    else:
        hang += ring(ARM, z, Z(y), out * U, inn * U, Y(front), Y(back))
arm = Warp([p for p in pairs if p[0][2] > 1.40 and p[0][2] < 1.70 and p[0][0] < 0.2] + hang)


def smooth(t):
    t = np.clip(t, 0, 1)
    return t * t * (3 - 2 * t)


def turn(p, a):
    return np.stack([p[:, 0] * cos(a) - p[:, 1] * sin(a), p[:, 0] * sin(a) + p[:, 1] * cos(a), p[:, 2]], 1)


def rigid(p, z, to, size, yaw):
    """Hands and feet keep their form: only size and turn. `z` is the donor's section that lands on `to`."""
    s = near(ARM if z > 0.5 else LIMB, z)
    c = (s.min(0) + s.max(0)) / 2
    c[2] = z
    return turn((p - c) * np.array(size), radians(yaw)) + np.array(to)


HAND, FOOT = 0.990, 0.176
new = {n: main(src[n]) for n in PARTS if n not in ("Arms", "Ears")}
p = src["Arms"]
hung = arm(p)
hand = rigid(p, HAND, (127 * U, Y(466.5), Z(465)), (0.56, 0.60, 0.74), 0)
t = smooth((HAND - p[:, 2]) / 0.05)[:, None]
hung = hung * (1 - t) + hand * t
rim = {tuple(k) for k in (src["Torso"] / 1e-4).round().astype(int)}
border = [i for i, k in enumerate((p / 1e-4).round().astype(int)) if tuple(k) in rim]
d = np.linalg.norm(p[:, None] - p[border][None], axis=2).min(1)
t = smooth(d / 0.10)[:, None]
new["Arms"] = main(p) * (1 - t) + hung * t
p = src["Feet"]
s = near(LIMB, FOOT)
foot = rigid(p, FOOT, (88.75 * U, Y(488.5), Z(874)), (0.56, 0.59, Z(874) / FOOT), 5)
t = smooth((p[:, 2].max() - 0.006 - p[:, 2]) / 0.03)[:, None]   # the ring of the ankle stays with the leg
new["Feet"] = new["Feet"] * (1 - t) + foot * t
new["Feet"][p[:, 2] < 2e-4, 2] = 0

# ---- ears: the top edge almost level, swept back
ear = {0: (76, -9, 1607), 1: (99, 8, 1615), 2: (121, 38, 1616), 3: (147, 79, 1615), 4: (128, 55, 1596), 5: (110, 28, 1575), 6: (86, 4, 1555),
       7: (75, -2, 1557), 23: (58, 30, 1569), 16: (70, 24, 1607), 17: (94, 24, 1615), 18: (113, 48, 1614), 19: (143, 80, 1615.5),
       20: (119, 63, 1597), 21: (102, 44, 1579), 22: (80, 27, 1561)}
new["Ears"] = Warp([(src["Ears"][i], np.array(q) / 1000) for i, q in ear.items()])(src["Ears"])

# ---- brows: six sections of five points: top behind, top, bottom, bottom behind, inside
for k, (x, y, z, h) in enumerate(((17.5, -112, 1606, 6.5), (32, -110.5, 1610.5, 7), (47, -105.5, 1615.5, 6.5), (59.5, -95.5, 1619.5, 5),
                                  (68, -85, 1618.5, 3.2), (74, -72, 1614.5, 0.6))):
    for j, (dy, dz) in enumerate(((3, 0.5), (-2.4, 0.4), (-2.4, -0.4), (3, -0.5), (6, 0))):
        new["Mask"][67 + 5 * k + j] = np.array((x, y + dy, z + dz * h)) / 1000

# ---- eyeballs: five rings of twelve; pupil and iris on a flat disc, white and rim on the ball
ball, R = [], LID - 2.2
for k, (cx, cz, rx, rz) in enumerate(((42, 1589, 3.0, 5.2), (42, 1588.5, 11.8, 11.8), (43, 1589, 16.5, 14), (44, 1589, 22, 16.5), (43, 1589, 25, 19.5))):
    for a in np.arange(12) * pi / 6:
        x, z = cx - rx * cos(a), cz + rz * sin(a)
        y = -90.4 + (x - 42) * 0.13 if k < 2 else on_ball(x, z, R)
        ball.append((x, y, z))
eyes = body["Eyes"]
eyes.location = EYE / 1000
for v, q in zip(eyes.data.vertices, ball):
    v.co = (np.array(q) - EYE) / 1000

# ---- write
for n in PARTS:
    q = new[n]
    q[abs(src[n][:, 0]) < 1e-4, 0] = 0
    inv = body[n].matrix_world.inverted()
    for v, c in zip(body[n].data.vertices, q):
        v.co = inv @ Vector(c)
bpy.data.objects.remove(body.pop("Tusks"))
SKIN = dict(skin=(0.56, 0.085, 0.035), under=(0.05, 0.032, 0.032), lips=(0.28, 0.035, 0.025), ear=(0.32, 0.045, 0.022), nose=(0.28, 0.035, 0.02),
            shade=(0.36, 0.05, 0.022), lash=(0.012, 0.007, 0.007), brow=(0.022, 0.011, 0.009), iris=(0.85, 0.24, 0.015), eyes=(0.95, 0.85, 0.72))
for key, c in SKIN.items():
    m = bpy.data.materials["OrcF_" + key]
    m.name = "TieflingF_" + key
    m.diffuse_color = (*c, 1)
    if m.node_tree:
        for node in m.node_tree.nodes:
            if node.type == "BSDF_PRINCIPLED":
                node.inputs["Base Color"].default_value = (*c, 1)
for n, o in body.items():
    o.name = o.data.name = "Tiefling" + n
    o.data.update()
keep = set(body.values())
for o in list(bpy.data.objects):
    if o not in keep:
        bpy.data.objects.remove(o)
for c in list(bpy.data.collections):
    if c.name != "Body":
        bpy.data.collections.remove(c)
bpy.data.orphans_purge(do_recursive=True)
out = os.path.abspath(sys.argv[sys.argv.index("--") + 1])
bpy.ops.wm.save_as_mainfile(filepath=out, copy=True)
print("wrote", out)
