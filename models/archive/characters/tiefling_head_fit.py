"""Carry the hand-sculpted head to the low-poly parts. Topology, materials and seams stay.

blender -b --factory-startup --python races/tiefling_head_fit.py -- parts.blend sculpt.blend out.blend

Points with a place of their own (eye, nose, mouth) go to the place found on the sculpt; a smooth
map carries the rest near, and each then lands on the surface.
"""

import sys

import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

PARTS, SCULPT, OUT = sys.argv[sys.argv.index("--") + 1:][:3]
NAMES = ("TieflingFace", "TieflingMask", "TieflingTorso")
EYE_BACK = 4.0
NECK = 1475.0

# x, z in millimetres on the sculpt; y is read from it.
MASK = {48: (0, 1634), 49: (0, 1613), 102: (0, 1599), 50: (0, 1583), 51: (0, 1568), 52: (0, 1554),
        53: (0, 1548.5), 54: (0, 1541.5), 56: (5, 1583), 57: (5.5, 1567), 58: (6, 1554),
        59: (7, 1547.5), 60: (12, 1551), 61: (9, 1542.5)}
FACE = {32: (0, 1524.9), 33: (11, 1525.8), 34: (21.5, 1527.7),
        41: (0, 1523.3), 42: (9, 1523.6), 43: (16, 1525.2),
        35: (0, 1526.6), 36: (9, 1526.9), 37: (16, 1527.9),
        38: (0, 1531), 39: (8, 1531.8), 40: (15, 1530.2),
        44: (0, 1517.5), 45: (9, 1518), 46: (16, 1522), 47: (0, 1537), 48: (7, 1537.5),
        52: (13, 1509), 53: (0, 1509)}
# inner rim, outer rim, place
LIDS = ((0, 1, 27.5, 1581), (97, 98, 30, 1586.5), (4, 5, 33, 1589.5), (8, 9, 39, 1591.5),
        (12, 13, 47, 1593), (16, 17, 55, 1593), (20, 21, 62, 1589.5), (24, 25, 56, 1581),
        (28, 29, 50, 1577.7), (32, 33, 41, 1576.6), (36, 37, 33, 1577.3))
BROW = range(67, 97)
CHEEK = (12, 24, 30, 50, 51)  # Face: the column that takes the corner between front and side
CHEST = 1430.0
SLIVER = 44, ("TieflingFace", 26), ("TieflingMask", 66)  # Mask point that rides between two others
ROUNDS = 12


def link(path, names=None):
    with bpy.data.libraries.load(path) as (src, dst):
        dst.objects = [n for n in src.objects if names is None or n in names]
    for obj in dst.objects:
        bpy.context.scene.collection.objects.link(obj)
    return dst.objects


def coords(mesh):
    out = np.empty(len(mesh.vertices) * 3)
    mesh.vertices.foreach_get("co", out)
    return out.reshape(-1, 3) * 1000


def tree(points, mesh):
    return BVHTree.FromPolygons([Vector(p) for p in points], [p.vertices[:] for p in mesh.polygons])


def front(bvh, x, z):
    hit = bvh.ray_cast(Vector((max(x, 0.05), -400, z)), Vector((0, 1, 0)))
    return hit[0].y if hit[0] else None


def corner(bvh, z, low, high, half=7):
    """x where the surface turns most between front and side, at one height."""
    def slope(a, b):
        return np.arctan2(front(bvh, b, z) - front(bvh, a, z), b - a)
    best = (-9, None)
    for x in np.arange(low, high, 0.5):
        if front(bvh, x + half, z) is None:
            break
        best = max(best, (slope(x, x + half) - slope(x - half, x), x))
    return best


def land(bvh, point, normal, reach=25):
    """Nearest place whose surface looks the same way: jaw points must not jump to the neck."""
    hits = [h for h in bvh.find_nearest_range(Vector(point), reach) if h[1].dot(normal) > 0.35]
    return min(hits, key=lambda h: h[3])[0] if hits else bvh.find_nearest(Vector(point))[0]


def warp(src, dst, points):
    """Exact at src, smooth elsewhere (radial, r)."""
    n = len(src)
    side = np.hstack([np.ones((n, 1)), src])
    a = np.zeros((n + 4, n + 4))
    a[:n, :n] = np.linalg.norm(src[:, None] - src[None], axis=2)
    a[:n, n:], a[n:, :n] = side, side.T
    w = np.linalg.solve(a, np.vstack([dst - src, np.zeros((4, 3))]))
    r = np.linalg.norm(points[:, None] - src[None], axis=2)
    return points + r @ w[:n] + np.hstack([np.ones((len(points), 1)), points]) @ w[n:]


bpy.ops.wm.read_factory_settings(use_empty=True)
link(PARTS, NAMES + ("TieflingEyes", "TieflingEars", "Horns"))
sculpt = link(SCULPT)[0]
clay = tree(coords(sculpt.data), sculpt.data)
objects = {n: bpy.data.objects[n] for n in NAMES}
old = {n: coords(o.data) for n, o in objects.items()}

place = {}
for name, table in (("TieflingMask", MASK), ("TieflingFace", FACE)):
    for index, (x, z) in table.items():
        place[name, index] = np.array((x, front(clay, x, z), z))
centre = np.array((45, 1585.0))
for inner, outer, x, z in LIDS:
    away = np.array((x, z)) - centre
    ox, oz = centre + away * (1 + 1.2 / np.linalg.norm(away))
    y = front(clay, ox, oz)
    place["TieflingMask", outer] = np.array((ox, y, oz))
    place["TieflingMask", inner] = np.array((x, y + 4, z))

for index in CHEEK:
    x, _, z = old["TieflingFace"][index]
    turn, found = corner(clay, z, max(x - 9, 16), x + 14)
    print("corner at", z.round(), "was", x.round(), "now", found, "turn deg", np.degrees(turn).round())
    place["TieflingFace", index] = np.array((found, front(clay, found, z), z))

anchors = dict(place)
for index in (69, 70, 71, 73, 74, 75, 77, 81, 85, 89, 93, 97):  # skull: hold, then land
    point = old["TieflingFace"][index]
    anchors["TieflingFace", index] = np.array(clay.find_nearest(Vector(point))[0])
src = np.array([old[n][i] for n, i in anchors])
dst = np.array(list(anchors.values()))

# One graph for all parts: shared points are one point, so seams stay closed.
ids, where, start, normals, links, fixed, brow = {}, {}, [], [], set(), {}, set()
for name, obj in objects.items():
    for i, point in enumerate(old[name]):
        loose = name == "TieflingMask" and i in BROW
        key = (name, i) if loose else tuple(np.round(point, 1))
        if key not in ids:
            ids[key] = len(start)
            start.append(point)
            normals.append(Vector((0, 0, 0)))
        k = where[name, i] = ids[key]
        normals[k] += obj.data.vertices[i].normal
        if (name, i) in place:
            fixed[k] = place[name, i]
        if loose:
            brow.add(k)
    for edge in obj.data.edges:
        links.add(tuple(sorted(where[name, v] for v in edge.vertices)))
start = np.array(start)
links = np.array(sorted(links))
count = np.maximum(np.bincount(links.ravel(), minlength=len(start)), 1)[:, None]
chest = start[:, 2] < CHEST
between = (start[:, 2] >= CHEST) & (start[:, 2] < NECK)
held = np.array(sorted(fixed))
held_at = np.array([fixed[k] for k in held])
middle = np.abs(start[:, 0]) < 0.05


def spread(shift):
    """Mean of the neighbours' displacement."""
    out = np.zeros_like(shift)
    np.add.at(out, links[:, 0], shift[links[:, 1]])
    np.add.at(out, links[:, 1], shift[links[:, 0]])
    return out / count


def hold(points):
    points[held] = held_at
    points[chest] = start[chest]
    points[middle, 0] = 0
    return points


points = hold(warp(src, dst, start))
for turn in range(ROUNDS):
    shift = points - start
    shift += (spread(shift) - shift) * 0.5
    points = hold(start + shift)
    for k in range(len(points)):
        if not (chest[k] or between[k] or k in fixed or k in brow):
            points[k] = land(clay, points[k], normals[k].normalized())
    points = hold(points)
shift = points - start
for _ in range(300):
    shift[between] = spread(shift)[between]
rider = where["TieflingMask", SLIVER[0]]
shift[rider] = (shift[where[SLIVER[1]]] + shift[where[SLIVER[2]]]) / 2
points = hold(start + shift)
warped = warp(src, dst, start)
for k in brow:
    points[k] = warped[k]
new = {name: np.array([points[where[name, i]] for i in range(len(old[name]))]) for name in objects}

# The brow is a loose strip: it keeps its height over the skin under it.
mask = objects["TieflingMask"].data
skin = [p.vertices[:] for p in mask.polygons if p.vertices[0] not in BROW]
face_skin = [p.vertices[:] for p in objects["TieflingFace"].data.polygons]
def skins(points):
    a, b = points["TieflingMask"], points["TieflingFace"]
    polys = skin + [[v + len(a) for v in p] for p in face_skin]
    return BVHTree.FromPolygons([Vector(p) for p in np.vstack([a, b])], polys)
under_old, under_new = skins(old), skins(new)
for i in BROW:
    before, now = old["TieflingMask"][i], new["TieflingMask"][i]
    a, b = front(under_old, before[0], before[2]), front(under_new, now[0], now[2])
    if a is not None and b is not None:
        now[1] = b + before[1] - a

for name, obj in objects.items():
    obj.data.vertices.foreach_set("co", (new[name] / 1000).ravel())
    obj.data.update()
    move = np.linalg.norm(new[name] - old[name], axis=1)
    print(name, "moved mm: mean", round(move.mean(), 1), "max", round(move.max(), 1), int(move.argmax()))
    turned = 0
    for poly in obj.data.polygons:
        c = Vector(np.mean([new[name][v] for v in poly.vertices], axis=0))
        near = clay.find_nearest(c)
        if name != "TieflingTorso" and near[1].dot(poly.normal) < 0 and poly.vertices[0] not in BROW:
            turned += 1
            print("  turned", poly.index, poly.vertices[:])
    print("  faces against the sculpt", turned)
bpy.data.objects["TieflingEyes"].location.y += EYE_BACK / 1000
bpy.data.libraries.write(OUT, {o for o in bpy.data.objects if o != sculpt})
