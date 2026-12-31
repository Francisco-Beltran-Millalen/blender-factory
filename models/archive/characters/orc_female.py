"""A low-poly female orc modelled from nothing, in the order of Markus Art's timelapse (`references/README.md`):

    blender -b --factory-startup --python races/orc_female.py -- [out.blend] [--bare] [--nohair]

Torso, shoulders, arms, legs; the goblin's hands and feet (`goblin_ends.json`); then the head: eye mask, nose, mouth, tusks, jaw,
skull, ears; hair; clothes. Half a body and a mirror. The shape follows `references/female-orc-turnaround.png`: x from the middle,
y from the side view (front negative), z from the floor, 1421 units to the top of the hair; `K` turns them into metres.
The skin comes out as separate objects: Torso, Bust, Arms, Legs, Feet, Face, Mask (brow, lids, nose), Eyes, Tusks, Ears."""
import json
import os
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

HERE = os.path.dirname(os.path.abspath(__file__))
K = 1.95 / 1421                 # hair top at 1.95 m
A = np.array


class Mesh:
    def __init__(self):
        self.v, self.f, self.m, self.part, self.parts = [], [], [], "", []

    def add(self, points):
        first = len(self.v)
        self.v += [A(p, float) for p in points]
        return list(range(first, len(self.v)))

    def face(self, ids, mat="skin"):
        ids = [i for n, i in enumerate(ids) if i != ids[n - 1]]
        if len(set(ids)) > 2:
            self.f.append(ids)
            self.m.append(mat)
            self.parts.append(self.part)

    def strip(self, a, b, mat="skin", closed=False):
        n = len(a)
        for i in range(n if closed else n - 1):
            j = (i + 1) % n
            self.face([a[i], a[j], b[j], b[i]], mat)

    def bridge(self, a, b, mat="skin"):
        """Two closed loops of different counts, both starting at the same place: quads, and triangles where one has more."""
        i = j = 0
        n, m = len(a), len(b)
        while i < n or j < m:
            u, v = (i + 1) / n if i < n else 9, (j + 1) / m if j < m else 9
            if abs(u - v) < 0.55 / max(n, m):
                self.face([a[i], a[(i + 1) % n], b[(j + 1) % m], b[j % m]], mat)
                i, j = i + 1, j + 1
            elif u < v:
                self.face([a[i], a[(i + 1) % n], b[j % m]], mat)
                i += 1
            else:
                self.face([a[i % n], b[(j + 1) % m], b[j]], mat)
                j += 1

    def objects(self, name, mats, mirror=True, scale=K):
        """One object per part. They share the points of their edge, so joining them is a merge by distance."""
        names, used = list(dict.fromkeys(self.parts)), list(dict.fromkeys(self.m))
        me = bpy.data.meshes.new("whole")
        me.from_pydata([tuple(p * scale) for p in self.v], [], self.f)
        whole = bmesh.new()
        whole.from_mesh(me)
        bpy.data.meshes.remove(me)
        tag = whole.faces.layers.int.new("part")
        for f, part, mat in zip(whole.faces, self.parts, self.m):
            f[tag], f.material_index = names.index(part), used.index(mat)
        if mirror:
            for v in whole.verts:
                v.co.x = 0 if v.co.x < 1e-5 else v.co.x
            bmesh.ops.delete(whole, geom=[f for f in whole.faces if all(v.co.x == 0 for v in f.verts)], context="FACES")
        bmesh.ops.recalc_face_normals(whole, faces=whole.faces)     # before the cut: an open piece alone may turn inside out
        out = []
        for n, part in enumerate(names):
            bm = whole.copy()
            layer = bm.faces.layers.int["part"]
            bmesh.ops.delete(bm, geom=[f for f in bm.faces if f[layer] != n], context="FACES")
            bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
            mine = sorted({f.material_index for f in bm.faces})
            for f in bm.faces:
                f.material_index = mine.index(f.material_index)
            bm.faces.layers.int.remove(layer)
            me = bpy.data.meshes.new(name + part)
            bm.to_mesh(me)
            bm.free()
            for i in mine:
                me.materials.append(mats[used[i]])
            ob = bpy.data.objects.new(name + part, me)
            if mirror:
                m = ob.modifiers.new("Mirror", "MIRROR")
                m.use_clip, m.merge_threshold = True, 0.0005
            out.append(ob)
        whole.free()
        return out


def power(c, n):
    return np.sign(c) * abs(c) ** (2 / n)


# ---------------------------------------------------------------- 1 torso
# Half a body in ten columns, from the breastbone over the shoulder side to the spine. Every point is placed: an ellipse per row gave a
# barrel. Column 5 is the side; the arm hole takes columns 4 to 6 of the rows shoulder, top and armpit. `collar` is the ridge of the
# collar bone in front and of the trapezius behind. The breast is not made of this grid: `breast` puts a dome of rings on the edge of
# columns 1 to 4, rows top to under; the inner points of those rows only serve the clothes.
TORSO = dict(
    neck=[(0, -50, 1228), (15, -48, 1229), (30, -40, 1231), (40, -27, 1234), (45, -9, 1238), (45, 11, 1243), (39, 30, 1248), (25, 40, 1252), (13, 47, 1254), (0, 49, 1255)],
    base=[(0, -42, 1184), (13, -44, 1186), (28, -38, 1189), (41, -25, 1191), (51, -5, 1193), (56, 18, 1197), (48, 41, 1203), (31, 55, 1209), (15, 61, 1212), (0, 62, 1212)],
    collar=[(0, -47, 1143), (15, -64, 1150), (48, -65, 1154), (83, -51, 1157), (111, -20, 1159), (101, 24, 1169), (88, 60, 1170), (62, 84, 1167), (30, 93, 1161), (0, 88, 1159)],
    shoulder=[(0, -54, 1124), (17, -58, 1131), (50, -58, 1136), (87, -50, 1138), (118, -31, 1138), (128, 22, 1157), (119, 72, 1141), (84, 100, 1132), (40, 108, 1126), (0, 97, 1125)],
    top=[(0, -63, 1106), (14, -67, 1106), (48, -75, 1115), (90, -71, 1113), (118, -48, 1098), None, (126, 88, 1096), (88, 110, 1088), (42, 112, 1085), (0, 98, 1083)],
    armpit=[(0, -70, 1070), (6, -77, 1070), (50, -128, 1072), (98, -118, 1070), (128, -50, 1060), (124, 14, 1040), (120, 74, 1050), (82, 104, 1046), (40, 104, 1044), (0, 90, 1043)],
    apex=[(0, -76, 1032), (5, -82, 1032), (52, -146, 1034), (98, -140, 1034), (127, -50, 1024), (113, 12, 1008), (106, 60, 1012), (74, 88, 1012), (36, 90, 1012), (0, 76, 1012)],
    under=[(0, -84, 994), (16, -88, 992), (52, -94, 977), (92, -86, 980), (117, -58, 994), (107, 10, 977), (97, 54, 974), (67, 73, 972), (33, 74, 972), (0, 60, 972)],
    fold=[(0, -90, 954), (20, -94, 950), (55, -95, 944), (86, -84, 946), (103, -50, 948), (100, 8, 944), (89, 46, 940), (61, 60, 938), (30, 61, 938), (0, 47, 938)],
    waist=[(0, -98, 904), (24, -99, 904), (53, -90, 906), (77, -67, 910), (89, -34, 912), (92, 2, 910), (82, 34, 904), (54, 47, 900), (27, 48, 898), (0, 37, 898)],
    belly=[(0, -102, 848), (28, -102, 850), (62, -92, 856), (95, -70, 864), (115, -34, 868), (120, 6, 866), (109, 45, 860), (74, 65, 852), (36, 68, 848), (0, 50, 846)],
    hip=[(0, -94, 780), (32, -98, 786), (76, -101, 798), (123, -84, 812), (157, -44, 818), (165, 8, 816), (149, 58, 808), (106, 86, 800), (52, 91, 794), (0, 66, 790)],
    seat=[(0, -76, 716), (26, -84, 722), (68, -102, 740), (120, -101, 762), (168, -62, 774), (188, 2, 770), (175, 60, 752), (128, 99, 738), (66, 107, 730), (0, 76, 722)])
ROWS = list(TORSO)
# the leg's first two rings follow the groin in front and the seat behind; then rings: height, inner x, outer x, front y, back y, tilt, squareness
THIGH = [[(16, -66, 676), (44, -92, 686), (90, -113, 700), (142, -107, 714), (184, -64, 722), (199, 0, 716), (188, 56, 700), (143, 95, 684), (82, 105, 676), (22, 84, 668), (7, 40, 654), (6, -24, 658)],
         [(20, -74, 632), (50, -98, 638), (94, -116, 646), (144, -108, 654), (185, -64, 658), (200, -2, 652), (188, 46, 638), (143, 72, 622), (86, 78, 612), (38, 64, 606), (14, 34, 606), (11, -28, 616)]]
LEG = [(560, 26, 190, -112, 62, 10, 2.2), (500, 44, 176, -105, 44, 8, 2.2), (456, 56, 178, -107, 37, -4, 2.3), (420, 60, 188, -98, 48, 0, 2.5),
       (382, 60, 201, -78, 72, 4, 2.4), (326, 60, 214, -60, 94, 12, 2.2), (262, 74, 213, -44, 92, 12, 2.2), (190, 104, 204, -28, 74, 6, 2.2), (128, 118, 204, -26, 72, 0, 2.2)]
# The deltoid is a ball: it starts under the end of the collar bone, is widest a hand below it and tucks in where it meets the arm.
# Eight points a ring: front top, top, back top, back, back below, inside, front below, front.
DELTOID = [[(145, -33, 1135), (152, 28, 1147), (146, 80, 1136), (150, 101, 1092), (142, 84, 1046), (131, 22, 1024), (138, -32, 1042), (141, -41, 1090)],
           [(175, -27, 1118), (180, 30, 1126), (174, 83, 1118), (176, 105, 1080), (160, 87, 1036), (135, 24, 1005), (144, -27, 1026), (165, -40, 1076)],
           [(196, -16, 1080), (202, 32, 1085), (195, 83, 1080), (190, 99, 1050), (168, 79, 1018), (136, 26, 990), (148, -20, 1008), (180, -31, 1044)],
           [(190, -7, 1038), (195, 32, 1041), (189, 74, 1038), (185, 88, 1020), (166, 72, 996), (137, 28, 974), (149, -12, 986), (177, -20, 1010)],
           [(191, -13, 996), (200, 32, 1000), (193, 77, 996), (187, 86, 982), (166, 71, 966), (137, 29, 950), (150, -13, 960), (180, -25, 978)]]
ARM = [(924, 144, 230, -33, 76, 8, 2.2), (890, 154, 242, -29, 70, 0, 2.3), (864, 162, 258, -34, 70, 6, 2.4),
       (824, 173, 280, -48, 64, 12, 2.2), (774, 188, 290, -58, 52, 10, 2.2), (722, 214, 287, -56, 30, 3, 2.3), (688, 226, 282, -50, 14, 0, 2.4)]
ARM_OUT = 4                     # degrees the arm opens at the shoulder, over the sheet's
HAND, FOOT = 1.55, 1.85          # big, as in the sheet
TOES_OUT = 14


def ring(row, count, first, side, grow=0.0):
    """A closed ring of a limb. `first` turns the start; `side` +1 runs front to outside to back."""
    z, xi, xo, yf, yb, tilt, n = row
    out = []
    for i in range(count):
        t = 2 * np.pi * (i + first) / count
        s, c = power(np.sin(t), n), power(np.cos(t), n)
        out.append([(xi + xo) / 2 + ((xo - xi) / 2 + grow) * s * side, (yf + yb) / 2 - ((yb - yf) / 2 + grow) * c, z + tilt * s])
    return out


def leg_ring(row, grow=0.0, count=12):
    return ring(row, count, -2 * count / 12, 1, grow)


def arm_ring(row, grow=0.0, count=8):
    return open_arm(ring(row, count, count / 8, 1, grow))


def open_arm(points):
    p, t, pivot = A(points, float), np.radians(ARM_OUT), A([140, 0, 1110])
    d = p - pivot
    w = np.clip((p[:, 0] - 128) / 45, 0, 1) * t               # the deltoid takes the turn little by little
    return pivot + np.stack([d[:, 0] * np.cos(w) - d[:, 2] * np.sin(w), d[:, 1], d[:, 0] * np.sin(w) + d[:, 2] * np.cos(w)], 1)


def at(table, z):
    t = A(table, float)[::-1]
    return [z] + [np.interp(z, t[:, 0], t[:, k]) for k in range(1, 7)]


def graft(m, name, last, size, turn=None):
    """Sews the goblin's hand or foot to the last ring of a limb."""
    part = json.load(open(os.path.join(HERE, "goblin_ends.json")))[name]
    p = A(part["points"], float)
    ring_ids = part["ring"]
    p = (p - p[ring_ids].mean(0)) @ (turn if turn is not None else np.eye(3)).T * size / K
    end = A([m.v[i] for i in last])
    p += end.mean(0)
    if name == "foot":
        p[:, 2] = (p[:, 2] - p[:, 2].min()) * (end[:, 2].mean() - 26) / (p[ring_ids, 2].mean() - p[:, 2].min())
    else:
        p += A(ARM_DOWN) * 20
    ids = m.add(p)
    for f in part["faces"]:
        m.face([ids[i] for i in f])
    r = [ids[i] for i in ring_ids]
    best = min(((s, k) for s in (1, -1) for k in range(8)), key=lambda q: sum(np.linalg.norm(m.v[r[(q[1] + q[0] * i) % 8]] - end[int(i * len(last) / 8)]) for i in range(8)))
    m.bridge(last, [r[(best[1] + best[0] * i) % 8] for i in range(8)])


ARM_DOWN = [np.sin(np.radians(ARM_OUT + 6)), -0.10, -np.cos(np.radians(ARM_OUT + 6))]


BREAST = A([75, -148, 1031])


def breast(m, edge):
    """A dome of rings on twelve points of the rib cage: a long slope above, full below and at the sides."""
    rim = A([m.v[i] for i in edge])
    last = edge
    for s in (0.86, 0.66, 0.42):
        flat = BREAST + (rim - BREAST) * s
        up = np.clip((rim[:, 2] - BREAST[2]) / 60, 0, 1)
        rise = (1 - up) * (1 - s ** 2.6) ** 0.62 + up * (1 - s ** 1.3)
        flat[:, 1] = rim[:, 1] + (BREAST[1] - rim[:, 1]) * rise
        now = m.add(flat)
        for i in range(12):
            j = (i + 1) % 12
            bare = s == 0.86 and i in (11, 0, 1, 2, 3)
            m.face([last[i], last[j], now[j], now[i]], "skin" if bare else "under")
        last = now
    # the last ring has the twelve points of a 3 x 3 grid: four points inside close it in quads, without a star at the tip
    p = [m.v[k] for k in last]
    inner = []
    for u, v in ((1 / 3, 1 / 3), (2 / 3, 1 / 3), (2 / 3, 2 / 3), (1 / 3, 2 / 3)):
        q = (1 - v) * ((1 - u) * p[0] + u * p[3]) + v * ((1 - u) * p[9] + u * p[6])
        q[1] = BREAST[1] + (3.5 if v < 0.5 else 0)
        inner.append(q)
    a, b, c, d = m.add(inner)
    t = last
    for f in ((t[0], t[1], a, t[11]), (t[1], t[2], b, a), (t[2], t[3], t[4], b), (t[11], a, d, t[10]), (a, b, c, d), (b, t[4], t[5], c), (t[10], d, t[8], t[9]), (d, c, t[7], t[8]), (c, t[5], t[6], t[7])):
        m.face(f, "under")


def body(m):
    m.part = "Torso"
    rows = {k: [m.add([p])[0] if p else None for p in v] for k, v in TORSO.items()}
    for a, b in zip(ROWS, ROWS[1:]):
        for i in range(9):
            if (a, b) in (("shoulder", "top"), ("top", "armpit")) and i in (4, 5):
                continue
            if a in ("top", "armpit", "apex") and i in (1, 2, 3):
                continue
            paint = "skin"
            if b in ("apex", "under", "fold"):
                paint = "under"                                 # a plain band and shorts painted on the skin
            if b == "seat":
                paint = "under"
            p, q = rows[a], rows[b]
            m.face([p[i], p[i + 1], q[i + 1], q[i]], paint)
    a, b, c, d = (rows[k] for k in ("top", "armpit", "apex", "under"))
    m.part = "Bust"
    breast(m, [a[1], a[2], a[3], a[4], b[4], c[4], d[4], d[3], d[2], d[1], c[1], b[1]])
    s, t, u = rows["shoulder"], rows["top"], rows["armpit"]
    m.part = "Arms"
    last = [s[4], s[5], s[6], t[6], u[6], u[5], u[4], t[4]]
    for pts in [open_arm(d) for d in DELTOID] + [arm_ring(r) for r in ARM]:
        now = m.add(pts)
        m.strip(last, now, closed=True)
        last = now
    graft(m, "hand", last, HAND, np.diag([1.05, 1, 0.86]))
    m.part = "Legs"
    last = rows["seat"] + m.add([(0, 34, 662), (0, -28, 668)])
    for k, pts in enumerate(THIGH + [leg_ring(r) for r in LEG]):
        now = m.add(pts)
        m.strip(last, now, "under" if k < 1 else "skin", closed=True)
        last = now
    m.part = "Feet"
    t = np.radians(TOES_OUT)
    graft(m, "foot", last, FOOT, A([[np.cos(t), -np.sin(t), 0], [np.sin(t), np.cos(t), 0], [0, 0, 1]]))
    return rows["neck"]


# ---------------------------------------------------------------- 5 head
# Tapered: widest at the cheekbone, narrow jaw, small chin. Middle profile and the depth 58 to the side, by height.
CENTRE = [(1400, -52), (1384, -74), (1364, -87), (1340, -96), (1322, -101), (1312, -97), (1300, -97), (1284, -97), (1264, -100), (1244, -94), (1231, -92), (1221, -86)]
SIDE = [(1400, -20), (1372, -34), (1330, -39), (1300, -37), (1270, -26), (1245, -14), (1218, 0)]


def depth(x, z):
    c, s = (np.interp(z, *zip(*t[::-1])) for t in (CENTRE, SIDE))
    return c + (s - c) * (abs(x) / 58) ** 2.2


EYE, BALL = A([25, -65, 1311]), 20.0          # centre and radius of the eyeball; the opening lies to its outer side, as the socket turns


def on_ball(x, z, lift):
    return [x, EYE[1] - np.sqrt(max((BALL + lift) ** 2 - (x - EYE[0]) ** 2 - (z - EYE[2]) ** 2, 9)), z]


def eyeball(m):
    """The front of a ball in rings round the pupil: pupil, iris and white are its own faces, nothing is stuck on it."""
    look = A(on_ball(28.5, 1311.4, 0)) - EYE
    look /= np.linalg.norm(look)
    side = np.cross(look, [0, 0, 1])
    side /= np.linalg.norm(side)
    up = np.cross(side, look)
    last = None
    for angle, mat in ((0.13, "brow"), (0.35, "iris"), (0.62, "eyes"), (0.92, "eyes"), (1.2, "eyes")):
        now = m.add([EYE + BALL * (np.cos(angle) * look + np.sin(angle) * (np.cos(t) * side + np.sin(t) * up)) for t in 2 * np.pi * np.arange(12) / 12])
        if last:
            m.strip(last, now, mat, closed=True)
        else:
            m.face(now, mat)
        last = now


def brow(m):
    """A closed wedge that grows out of the brow bone: its edges are under the skin, its ridge in front."""
    skin = BVHTree.FromPolygons([tuple(p) for p in m.v], [f for f, part in zip(m.f, m.parts) if part in ("Mask", "Face")])
    pts = A([(10.5, 1320.5, 3.4), (20, 1325, 3.8), (31, 1329.8, 3.5), (40, 1332.6, 2.7), (46, 1332, 1.7), (52, 1328.5, 0.5)], float)
    last = first = None
    for i, (x, z, w) in enumerate(pts):
        d = pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]
        n = A([-d[1], d[0]]) / np.hypot(d[0], d[1])
        row = []
        for k, lift in ((1, -0.9), (0.55, -2.6), (-0.55, -2.8), (-1, -0.9), (0, 3)):
            q = (x + n[0] * w * k, z + n[1] * w * k)
            row.append([q[0], skin.ray_cast(Vector((q[0], -200, q[1])), Vector((0, 1, 0)))[0].y + lift, q[1]])
        now = m.add(row)
        if last:
            m.strip(last, now, "brow", closed=True)
        else:
            first = now
        last = now
    m.face(first, "brow")
    m.face(last, "brow")


MASK = {f"e{i}" for i in range(10)} | set("n0 n1 n2 n3 n4 n5 n6 s1 s2 s3 w4 w8 wg w6 r1 r2 r3 T2 T3".split()) | {k + str(i) for k in "hilm" for i in range(10)}      # brow, eyes and nose


def head(m, neck):
    P = {}
    m.part = "Face"

    def put(**points):
        for name, p in points.items():
            x, z = p[0], p[1]
            P[name] = m.add([[x, p[3] if len(p) > 3 else depth(x, z) + (p[2] if len(p) > 2 else 0), z]])[0]

    def q(names, mat="skin"):
        for f in names.split(","):
            m.part = "Mask" if set(f.split()) <= MASK else "Face"
            m.face([P[n] for n in f.split()], mat)
        m.part = "Face"
    # eye: the opening on the ball, its rim going in, the lash line, the fold of the lid, the socket under the brow bone
    rim = [(15.5, 1308), (20, 1312.6), (26.5, 1315.4), (33.5, 1316), (39.5, 1314.8), (43.8, 1312), (39.5, 1307.4), (33.5, 1305.2), (26.5, 1304.9), (20, 1305.9)]
    lash = [(13, 1307), (18.4, 1314.6), (26, 1318.4), (34, 1319.4), (41.5, 1318.2), (49.5, 1315), (41, 1306), (34, 1303.6), (26.2, 1303.2), (19, 1304.4)]
    fold = [(10.8, 1306.5, -88), (17, 1316.8, -85), (25.5, 1321.2, -84), (35, 1322.4, -81), (44, 1320.8, -71), (53, 1313.5, -57), (44, 1302, -70), (34.5, 1298.8, -81), (25.5, 1298.8, -86), (16.5, 1301.2, -87)]
    socket = [(9, 1308, -92), (13, 1321.5, -99.5), (30, 1327.5, -95), (46.5, 1330, -79), (57.5, 1318, -54), (50.5, 1297.5, -64), (34, 1291.5, -84), (18, 1293.5, -92)]
    for i in range(10):
        P[f"i{i}"], P[f"e{i}"] = m.add([on_ball(*rim[i], -1.5), on_ball(*rim[i], 1.0)])
        P[f"h{i}"] = m.add([[49.5, -64.5, 1315] if i == 5 else on_ball(*lash[i], 1.9 if 0 < i < 5 else 1.4)])[0]
        P[f"l{i}"] = m.add([(fold[i][0], fold[i][2], fold[i][1])])[0]
    for i, (x, z, y) in enumerate(socket):
        P[f"m{i}"] = m.add([(x, y, z)])[0]
    for i in range(10):
        j = (i + 1) % 10
        dark = "lash" if i < 5 else "shade"
        q(f"i{i} i{j} e{j} e{i},e{i} e{j} h{j} h{i}", dark)
        q(f"h{i} h{j} l{j} l{i}", "shade" if i < 5 else "skin")
    q("l0 l1 m1 m0,l1 l2 m2 m1,l2 l3 m2,l3 l4 m3 m2,l4 l5 m4 m3,l5 l6 m5 m4,l6 l7 m6 m5,l7 l8 m6,l8 l9 m7 m6,l9 l0 m0 m7")
    # brow bone and nose
    put(n0=(0, 1346, -1), n1=(0, 1331, -2), n2=(0, 1314, 0, -99), n3=(0, 1301, 0, -106), n4=(0, 1290, 0, -113), n6=(0, 1282, 0, -112), n5=(0, 1277, 0, -103))
    put(s1=(7, 1331, -1), s2=(7, 1314, 0, -96), s3=(8.5, 1301, 0, -102), w4=(9, 1289.5, 0, -108.5), w8=(8.5, 1281.5, 0, -107.5), wg=(18, 1284, 0, -95), w6=(11, 1277.5, 0, -98))
    put(r1=(14, 1343, -4), r2=(31, 1350, -3), r3=(52, 1352, 0), T2=(58, 1343, 3), T3=(60, 1322, 2))
    q("n0 r1 s1 n1,n1 s1 s2 n2,n2 s2 s3 n3,n3 s3 w4 n4,s1 m1 m0 s2,s2 m0 m7 s3,s1 r1 m1,s3 m7 wg w4,w4 wg w6 w8,n4 w4 w8 n6,m1 r1 r2 m2,m2 r2 r3 m3")
    q("n6 w8 w6 n5", "nose")
    # cheeks
    put(k7=(23, 1279, -1), k6=(38, 1279, -3), k5=(52, 1286, -5), k4=(60, 1302, -2), E=(58, 1284, 6), J0=(56.5, 1267, 8), X5=(47, 1268, 3), X6=(37, 1265, 1), Y=(43, 1251, 2))
    # mouth: contact line, the full part of each lip, its edge, the skin round it
    put(a0=(0, 1259, 0, -98.5), a1=(12, 1259, 0, -96), ac=(28, 1256, 0, -78.5))
    put(M0=(0, 1260.8, 0, -103), M1=(8, 1261.8, 0, -102), M2=(18, 1260.2, 0, -91.5), U0=(0, 1265.2, 0, -102.5), U1=(7, 1267.2, 0, -101.5), U2=(18, 1263.4, 0, -91))
    put(N0=(0, 1254.6, 0, -101.5), N1=(9, 1254.7, 0, -100), N2=(19, 1254.8, 0, -89.5), L0=(0, 1248.8, 0, -99), L1=(9, 1249, 0, -97.5), L2=(20, 1250.8, 0, -87))
    put(V0=(0, 1272.5, 0, -99), V1=(9.5, 1273, 0, -98), V2=(25, 1270, 0), Vc=(35, 1256.5, 0), D2=(28, 1245.5, 1), D1=(14, 1240, 0.5), D0=(0, 1240.5, 0.5))
    put(C0=(0, 1229.5, 0), C1=(15, 1229.5, 0.5), J5=(0, 1220, 1), J4=(13, 1220.5, 1), J3=(21, 1224, 3), J2=(38, 1237, 5), J1=(53.5, 1252, 11))
    q("m7 k7 wg,wg k7 w6,n5 w6 V1 V0,w6 k7 V2 V1,m7 m6 k6 k7,m6 m5 k5 k6,m5 m4 k4 k5,m4 T3 k4,m3 T2 T3 m4,m3 r3 T2")
    q("k5 k4 E,k7 k6 X6 V2,V2 X6 Vc,k6 k5 X5 X6,k5 E J0 X5,X6 X5 Y Vc,X5 J0 J1 Y,Vc Y D2,Y J1 J2,Y J2 D2,D2 J2 J3,D2 J3 D1,D1 J3 J4 C1,D1 C1 C0 D0,C1 J4 J5 C0")
    q("V0 V1 U1 U0,V1 V2 U2 U1,V2 Vc ac U2,L0 L1 D1 D0,L1 L2 D2 D1,L2 ac Vc D2")
    q("U0 U1 M1 M0,U1 U2 M2 M1,U2 ac M2,N0 N1 L1 L0,N1 N2 L2 L1,N2 ac L2", "lips")
    q("M0 M1 a1 a0,M1 M2 ac a1,a0 a1 N1 N0,a1 ac N2 N1", "lips")
    # forehead and skull: every line of the front runs to one point at the back of the head
    put(f0=(0, 1368, 0), f1=(16, 1368, 0), f2=(33, 1368, 1), g0=(0, 1388, 0), g1=(16, 1387, 2), g2=(33, 1383, 4), g3=(48, 1370, 5))
    q("n0 r1 f1 f0,r1 r2 f2 f1,r2 r3 g3 f2,f0 f1 g1 g0,f1 f2 g2 g1,f2 g3 g2")
    middle, pole, radius = A([0, -18, 1322]), A([0, 72, 1316]), A([64, 86, 82])

    def over(a, t):
        u, w = (a - middle) / radius, (pole - middle) / radius
        ru, rw = np.linalg.norm(u), np.linalg.norm(w)
        u, w = u / ru, w / rw
        ang = np.arccos(np.clip(u @ w, -1, 1))
        d = (np.sin((1 - t) * ang) * u + np.sin(t * ang) * w) / np.sin(ang)
        r = ru + (rw - ru) * t + (1.0 - (ru + rw) / 2) * np.sin(np.pi * t)
        return middle + d * r * radius
    steps = (0.2, 0.42, 0.64, 0.84)
    front = "g0 g1 g2 g3 r3 T2 T3".split()
    lines = [[P[n]] + m.add([over(m.v[P[n]], t) * [0 if n == "g0" else 1, 1, 1] for t in steps]) for n in front]
    end = m.add([pole])[0]
    for a, b in zip(lines, lines[1:]):
        m.strip(a, b)
        m.face([a[-1], b[-1], end])
    # from temple and jaw round to the nape
    level, down = lines[-1] + [end], [P[n] for n in "T3 k4 E J0 J1".split()]
    nape = A([[0, 72, 1316], [0, 72, 1298], [0, 66, 1282], [0, 59, 1268], [0, 53, 1258]], float)
    low = A([[46, 0, 1247], [50, 0, 1251], [49, 18, 1254], [41, 36, 1256], [24, 48, 1257], [0, 53, 1258]], float)
    low[0] = m.v[down[4]]
    rows = [level]
    for i in range(1, 5):
        u, row = i / 4, [down[i]]
        for j in range(1, 6):
            t = j / 5
            c = [m.v[down[0]], nape[0], m.v[down[4]], nape[4]]
            p = (1 - t) * m.v[down[i]] + t * nape[i] + (1 - u) * m.v[level[j]] + u * low[j] - ((1 - t) * (1 - u) * c[0] + t * (1 - u) * c[1] + (1 - t) * u * c[2] + t * u * c[3])
            row.append(m.add([p * [0 if j == 5 else 1, 1, 1]])[0])
        rows.append(row)
    for a, b in zip(rows, rows[1:]):
        m.strip(a, b)
    m.strip([P[n] for n in ("J5", "J4", "J3", "J2")] + rows[-1], neck)
    m.part = "Tusks"                                        # thick at the root, out of the lower lip at the corner of the mouth
    base, tip = A([23, -85, 1253]), A([25.5, -93, 1274])
    last = None
    for t, r in ((0, 4.4), (0.35, 4.0), (0.7, 2.4)):
        c = base + (tip - base) * t + A([1.5, -3, 0]) * np.sin(np.pi * t)
        now = m.add([c + r * A([np.cos(a), np.sin(a), 0]) for a in 2 * np.pi * np.arange(5) / 5])
        if last:
            m.strip(last, now, "tusk", closed=True)
        else:
            m.face(now, "tusk")
        last = now
    t = m.add([tip])[0]
    for i in range(5):
        m.face([last[i], last[(i + 1) % 5], t], "tusk")
    m.part = "Ears"
    ear(m)
    m.part = "Mask"
    brow(m)
    m.part = "Eyes"
    eyeball(m)


def ear(m):
    """A long leaf with a hollow: rim, inside, back."""
    rim = A([[57, -10, 1322], [79, -4, 1341], [106, 18, 1351], [136, 54, 1359], [115, 40, 1326], [93, 25, 1303], [74, 10, 1284], [55, 0, 1286]], float)
    mid = rim.mean(0)
    deep = mid + (rim - mid) * A([0.70, 0.70, 0.62]) + A([-7, 9, 0])
    back = mid + (rim - mid) * A([0.78, 0.78, 0.72]) + A([-6, 22, 0])
    r, d, b = m.add(rim), m.add(deep), m.add(back)
    m.strip(r, d, closed=True)
    for q in ((0, 1, 6, 7), (1, 2, 5, 6), (2, 3, 4, 5)):
        m.face([d[i] for i in q], "ear")
        m.face([b[i] for i in q])
    m.strip(r, b, closed=True)


# ---------------------------------------------------------------- 6 hair
def hair(m):
    """Lines from the parting: over the brow and temple, down before the ear as a lock, down behind it as a curtain in pointed strands."""
    #        parting            crown side          widest            at the brow or ear
    lines = [[(0, -84, 1386), (18, -92, 1382), (35, -90, 1358), (53, -72, 1330)],
             [(0, -76, 1406), (34, -78, 1402), (60, -62, 1370), (68, -46, 1328)],
             [(0, -56, 1418), (42, -50, 1412), (70, -32, 1374), (74, -24, 1328)],
             [(0, -24, 1424), (44, -18, 1416), (74, 0, 1378), (75, 2, 1349)],
             [(0, 16, 1420), (42, 24, 1410), (72, 38, 1378), (76, 40, 1350)],
             [(0, 50, 1406), (36, 60, 1394), (58, 74, 1364), (64, 74, 1318)],
             [(0, 76, 1384), (22, 84, 1376), (34, 96, 1350), (36, 98, 1310)],
             [(0, 88, 1366), (0, 94, 1358), (0, 102, 1340), (0, 104, 1306)]]
    rows = [m.add([line[k] for line in lines]) for k in range(4)]
    for a, b in zip(rows, rows[1:]):
        m.strip(a, b, "hair")
    last = rows[-1][:4]                                     # the lock before the ear, to the chest
    for pts in ([(53, -66, 1290), (68, -44, 1288), (74, -22, 1290), (73, -4, 1292)], [(54, -66, 1240), (69, -50, 1236), (75, -26, 1240), (70, -8, 1244)],
                [(56, -80, 1188), (73, -70, 1184), (80, -46, 1188), (74, -28, 1192)], [(58, -108, 1138), (74, -102, 1132), (82, -82, 1140), (76, -70, 1146)],
                [(62, -128, 1094), (72, -128, 1080), (80, -112, 1096), (76, -104, 1104)]):
        row = m.add(pts)
        m.strip(last, row, "hair")
        last = row
    m.face(last + m.add([(70, -142, 1040)]), "hair")
    last = rows[-1][4:]                                     # the curtain behind it
    for pts in ([(76, 40, 1270), (66, 78, 1264), (36, 100, 1260), (0, 106, 1258)], [(84, 58, 1206), (76, 92, 1200), (42, 114, 1196), (0, 120, 1194)],
                [(98, 82, 1136), (84, 116, 1130), (46, 134, 1126), (0, 138, 1124)], [(102, 104, 1066), (86, 130, 1058), (48, 144, 1052), (0, 148, 1050)],
                [(94, 114, 1006), (78, 136, 996), (44, 148, 988), (0, 152, 986)]):
        row = m.add(pts)
        m.strip(last, row, "hair")
        last = row
    tips = m.add([(86, 126, 944), (58, 144, 926), (20, 152, 908)])
    for i, t in enumerate(tips):
        m.face([last[i], last[i + 1], t], "hair")


# ---------------------------------------------------------------- 7 clothes: every piece is a grown copy of the body's rings
def band(m, ring, table, rows, mats, zig=()):
    """Closed rings round a limb: (height, how far out). In the rows of `zig` every other point drops, for torn fur."""
    last = None
    for i, (z, out) in enumerate(rows):
        pts = ring(at(table, z), out, 16)
        if i in zig:
            pts = [[x, y, q + (zig[i] if k % 2 else 0)] for k, (x, y, q) in enumerate(pts)]
        now = m.add(pts)
        if last:
            m.strip(last, now, mats[i - 1], closed=True)
        last = now


def torso_at(z, column, grow):
    """The skin of one column at any height, pushed out of the body."""
    line = A([TORSO[k][column] for k in ROWS[4:] if TORSO[k][column]][::-1], float)
    p = A([np.interp(z, line[:, 2], line[:, k]) for k in range(3)])
    out = A([p[0] / 1.2, p[1], 0])
    return p + out / np.linalg.norm(out) * grow * [0 if column in (0, 9) else 1, 1, 1]


def top(m):
    """Bodice with a heart-shaped edge, on the body's own rows so that it keeps the bust, and the belt."""
    high = (1082, 1096, 1116, 1108, 1070, 1041, 1064, 1064, 1062, 1062)
    rows = [m.add([torso_at(z, i, 9) for i, z in enumerate(high)]), m.add([torso_at(z - 13, i, 8) for i, z in enumerate(high)])]
    rows += [m.add([torso_at(TORSO[k][i][2], i, 6) for i in range(10)]) for k in ("apex", "under", "fold", "waist", "belly")]
    for k, (a, b) in enumerate(zip(rows, rows[1:])):
        m.strip(a, b, "leather" if k else "fur")
    rows = [m.add([torso_at(z, i, g) for i in range(10)]) for z, g in ((888, 12), (858, 16), (826, 13), (784, 12))]
    for k, (a, b) in enumerate(zip(rows, rows[1:])):
        m.strip(a, b, "leather" if k == 2 else "dark_leather")


def cloths(m):
    for y, bow, sign, ends in (((-104, -122, -128, -130, -128), 12, 1, (430, 462, 440, 478, 470)), ((52, 118, 138, 128, 120), 5, -1, (452, 428, 466, 440, 480))):
        last = None
        for k, z in enumerate((842, 770, 660, 560, None)):
            wide = (70, 74, 76, 78, 76)[k]
            row = m.add([[wide * q, y[k] + sign * bow * q * q, z or e] for q, e in zip((0, 0.3, 0.6, 0.86, 1), ends)])
            if last:
                for i in range(4):
                    m.face([last[i], last[i + 1], row[i + 1], row[i]], "fur" if i == 3 and sign > 0 else "cloth")
            last = row


def straps(m):
    for side, y in ((1, 0), (-1, -6)):
        last = None
        for k, (x, d, z) in enumerate(((104, -88, 846), (62, -122, 790), (10, -136, 730), (-24, -138, 690), (-46, -138, 664))):
            w = (17, 17, 16, 17, 5)[k]
            row = m.add([[side * (x + w * 0.62), d + y, z - w * 0.78], [side * (x - w * 0.62), d + y, z + w * 0.78]])
            if last:
                m.strip(last, row, "metal" if k == 4 else "leather")
            last = row


def buckle(m):
    def ring(x, z, y):
        return m.add([[a * x, y, 862 + b * z] for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))])
    a, b, c, d = ring(35, 37, -120), ring(23, 25, -128), ring(35, 37, -106), ring(23, 25, -106)
    for p, q in ((a, b), (a, c), (b, d)):
        m.strip(p, q, "metal", closed=True)
    p = m.add([[-26, -123, 866], [6, -123, 866], [6, -123, 858], [-26, -123, 858]])
    m.face(p, "metal")


def limbs(m):
    band(m, leg_ring, LEG, ((345, 9), (300, 11), (292, 6), (230, 7), (176, 7), (170, 13), (122, 14)), ["dark_leather"] * 6)
    band(m, leg_ring, LEG, ((396, 18), (352, 27), (300, 19)), ["fur", "fur"], {0: 18, 2: -34})
    band(m, arm_ring, ARM, ((850, 7), (800, 8), (745, 8), (738, 12), (700, 12)), ["dark_leather"] * 4)
    band(m, arm_ring, ARM, ((892, 14), (856, 22), (822, 16)), ["fur", "fur"], {0: 16, 2: -24})
    band(m, arm_ring, ARM, ((984, 8), (974, 9), (946, 7)), ["fur", "leather"])


# the sheet's palette
COLOURS = dict(skin=(0.29, 0.40, 0.06), shade=(0.17, 0.24, 0.04), nose=(0.20, 0.28, 0.045), lips=(0.19, 0.235, 0.045), ear=(0.42, 0.15, 0.05), eyes=(0.80, 0.78, 0.50),
               iris=(0.72, 0.47, 0.02), lash=(0.014, 0.012, 0.012), brow=(0.014, 0.012, 0.012), tusk=(0.80, 0.70, 0.47), hair=(0.036, 0.027, 0.027), under=(0.23, 0.045, 0.03),
               leather=(0.23, 0.045, 0.03), dark_leather=(0.085, 0.032, 0.026), fur=(0.72, 0.47, 0.27), cloth=(0.27, 0.05, 0.032), metal=(0.22, 0.22, 0.23))


def materials():
    out = {}
    for k, c in COLOURS.items():
        mat = bpy.data.materials.new("OrcF_" + k)
        mat.diffuse_color = (*c, 1)
        mat.use_nodes = True
        node = next(n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
        node.inputs["Base Color"].default_value = (*c, 1)
        node.inputs["Roughness"].default_value = 0.8
        out[k] = mat
    return out


def main():
    args = sys.argv[sys.argv.index("--") + 1:]
    paths = [a for a in args if not a.startswith("--")]
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    mats = materials()
    m = Mesh()
    head(m, body(m))
    made = {"Body": m.objects("OrcFemale", mats)}
    pieces = [] if "--nohair" in args else [("Hair", hair, True, 5)]
    if "--bare" not in args:
        pieces += [("Top", top, True, 3), ("Loincloth", cloths, True, 3), ("Straps", straps, False, 4), ("Buckle", buckle, False, 0), ("Cuffs", limbs, True, 3)]
    for name, make, mirror, thick in pieces:
        c = Mesh()
        c.part = name
        make(c)
        ob, = c.objects("OrcFemale", mats, mirror)
        made.setdefault("Hair" if name == "Hair" else "Clothes", []).append(ob)
        if thick:
            mod = ob.modifiers.new("Solidify", "SOLIDIFY")
            mod.thickness, mod.offset = thick * K, 0
    for name, obs in made.items():
        group = bpy.data.collections.new(name)
        bpy.context.scene.collection.children.link(group)
        for ob in obs:
            group.objects.link(ob)
        group.hide_viewport = group.hide_render = name == "Clothes"    # the skin is what is judged; one click shows them
    sys.path.insert(0, HERE)
    import orc_female_reference
    orc_female_reference.add(os.path.join(HERE, "references"))
    path = os.path.abspath(paths[0]) if paths else os.path.join(HERE, "orc_female.blend")
    bpy.ops.wm.save_as_mainfile(filepath=path)
    print("ORC saved", path, "faces", len(m.f), "triangles", sum(len(f) == 3 for f in m.f))


if __name__ == "__main__":
    main()
