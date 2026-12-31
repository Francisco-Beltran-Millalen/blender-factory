"""Every check of topology.py on small made-up meshes: one that must fail and one that must pass.
    python3 parts/test_topology.py     (from anywhere; one Blender run, a few seconds; it reads no .blend)"""
import math
import os
import subprocess
import sys
import tempfile

try:
    import bpy
except ImportError:
    run = subprocess.run(["blender", "-b", "--factory-startup", "--python-exit-code", "1", "--python", os.path.abspath(__file__)], capture_output=True, text=True)
    print("\n".join(x for x in run.stdout.splitlines() if x.startswith(("ok", "FAIL", "Traceback", "  ")) or "Error" in x))
    sys.exit(run.returncode)

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import topology as T

wrong = 0


def that(good, text):
    global wrong
    wrong += not good
    print("ok   " if good else "FAIL ", text)


def made(points, faces, part="torso", mirrored=True, name="a"):
    return name, points, faces, [part] * len(faces), mirrored


def look(*pieces, zones=None):
    half = T.join(list(pieces))
    found, summary = T.check(half, zones)
    return half, found, summary


def count(check, *pieces, zones=None):
    return sum(x["check"] == check for x in look(*pieces, zones=zones)[1])


def pair(check, bad, good, text, n=None):
    """`bad` and `good`: pieces, or lists of pieces."""
    b, g = (count(check, *(x if isinstance(x, list) else [x])) for x in (bad, good))
    that((b == n if n else b > 0) and g == 0, f"{check:9} {text}: {b} and {g}")


def shift(points, x=0.0, y=0.0, z=0.0):
    return [(p[0] + x, p[1] + y, p[2] + z) for p in points]


def grid(xs, zs, at=1.0):
    """A wall in x and z, facing -Y."""
    points = [(at + x, 0, z) for z in zs for x in xs]
    n = len(xs)
    return points, [[r * n + i, r * n + i + 1, (r + 1) * n + i + 1, (r + 1) * n + i] for r in range(len(zs) - 1) for i in range(n - 1)]


BOX = [(x, y, z) for x in (0, 1) for y in (0, 1) for z in (0, 1)]
SIDES = [[0, 1, 3, 2], [4, 6, 7, 5], [0, 4, 5, 1], [2, 3, 7, 6], [0, 2, 6, 4], [1, 5, 7, 3]]      # all outwards; the first one is x = 0


def box(at=1.0, faces=SIDES, **more):
    return made(shift(BOX, x=at), faces, **more)


def fan(n, centre=(1, 0, 0), part="torso"):
    """n triangles round one point."""
    cx, cy, cz = centre
    ring = [(cx + math.cos(2 * math.pi * i / n), cy, cz + math.sin(2 * math.pi * i / n)) for i in range(n)]
    return made([centre] + ring, [[0, 1 + i, 1 + (i + 1) % n] for i in range(n)], part)


def poles6(joint=(0, 0, 0)):
    """A closed shape of quads with two poles of six, at x = ±1 of the joint, and points of three round them."""
    jx, jy, jz = joint
    ring = [(jx + (.3 if i % 2 == 0 else -.3), jy + math.cos(math.pi * i / 6), jz + math.sin(math.pi * i / 6)) for i in range(12)]
    points = [(jx + 1, jy, jz), (jx - 1, jy, jz)] + ring
    r = lambda i: 2 + i % 12
    faces = [[0, r(i), r(i + 1), r(i + 2)] for i in range(0, 12, 2)] + [[1, r(i + 2), r(i + 1), r(i)] for i in range(1, 13, 2)]
    return made(points, faces, "arm", mirrored=False)


ZONE = {"arm": dict(joint=np.array((5.0, 0, 0)), axis=np.array((0.0, 0, 1)), inner=np.array((0.0, -1, 0)), radius=1.0)}

# the baseline says nothing
half, found, summary = look(box())
that(not found and summary["torso"]["pole3"] == 8, f"a closed box has no finding and 8 poles of three: {[x['check'] for x in found]}")

# faces
pair("sides", made([(1, 0, 0), (2, 0, 0), (2.3, 0, 1), (1.5, 0, 1.6), (.7, 0, 1)], [[0, 1, 2, 3, 4]]), box(), "a pentagon / a box")
pair("triangles", made([(1, 0, 0), (2, 0, 0), (1.5, 1, 0), (1.5, .5, 1)], [[0, 2, 1], [0, 1, 3], [1, 2, 3], [2, 0, 3]]), box(), "a tetrahedron / a box")
pair("aspect", made(*grid((0, 10), (0, 1))), made(*grid((0, 1), (0, 1))), "a 10 × 1 quad / a square")
pair("sliver", made([(1, 0, 0), (2, 0, 0), (1.5, 0, .05)], [[0, 1, 2]]), made([(1, 0, 0), (2, 0, 0), (1.5, 0, .87)], [[0, 1, 2]]), "a flat triangle / an equilateral one")
pair("corner", made([(1, 0, 0), (2, 0, 0), (2, 0, .18)], [[0, 1, 2]]), made([(1, 0, 0), (2, 0, 0), (2, 0, .6)], [[0, 1, 2]]), "a corner of 10° / of 31°")
square = lambda lift: made([(1, 0, 0), (2, 0, 0), (2, lift, 1), (1, 0, 1)], [[0, 1, 2, 3]])
pair("warp", square(1.0), square(.1), "a lifted corner / almost flat")
pair("warp", square(1.0), made([(1, 0, 0), (3, 0, 0), (1.6, 0, .6), (1, 0, 2)], [[0, 1, 2, 3]]), "a lifted corner / a flat folded quad, which is for parts.py")
pair("density", made(*grid((0, 1, 11), (0, 1))), made(*grid((0, 1, 3), (0, 1))), "areas 1 and 10 / 1 and 2")
pair("area", made([(1, 0, 0), (2, 0, 0), (3, 0, 0)], [[0, 1, 2]]), box(), "three points in a line / a box")
pair("inward", box(faces=[f[::-1] for f in SIDES]), box(), "a box inside out", n=6)
pair("inward", box(faces=[f[::-1] if k == 3 else f for k, f in enumerate(SIDES)]), box(), "one face turned", n=1)
pair("inward", box(0, [f[::-1] for f in SIDES[1:]]), box(0, SIDES[1:]), "a half box open at the mirror, inside out", n=5)

# edges
pair("open", box(faces=SIDES[1:]), box(0, SIDES[1:]), "a face missing off the mirror / on it", n=4)
pair("shared", [box(), made([(1, 0, 0), (1, 0, 1), (0.5, -1, .5)], [[0, 1, 2]], name="a")], box(), "a fin on an edge / a box")
welded_fin = made([(1, 0, 0), (1, 0, 1), (.5, -1, .5)], [[0, 1, 2]], name="b")
that(count("shared", box(), welded_fin) == 1, "shared    the same fin as another object")


def hole(n, part):
    """A band of quads round a hole of n edges, and its outer ring closed to a point behind."""
    ring = lambda r, y: [(5 + r * math.cos(2 * math.pi * i / n), y, r * math.sin(2 * math.pi * i / n)) for i in range(n)]
    faces = [[i, n + i, n + (i + 1) % n, (i + 1) % n] for i in range(n)] + [[n + i, 2 * n, n + (i + 1) % n] for i in range(n)]
    return made(ring(1, 0) + ring(2, 0) + [(5, 1, 0)], faces, part)


that((count("opening", hole(8, "head")), count("open", hole(8, "head"))) == (8, 0), "opening   a ring of 8 in the head is an eye")
that((count("opening", hole(8, "arm")), count("open", hole(8, "arm"))) == (0, 8), "open      the same ring in an arm is a hole")
that((count("opening", hole(4, "head")), count("open", hole(4, "head"))) == (0, 4), "open      a ring of 4 in the head is a hole")

# points
two = lambda gap: made([(1, 0, 0), (2, 0, 0), (2, 0, 1), (1, 0, 1), (2 + gap, 0, 0), (3, 0, 0), (3, 0, 1), (2 + gap, 0, 1)], [[0, 1, 2, 3], [4, 5, 6, 7]])
pair("duplicate", two(5e-5), two(1e-2), "points 0.05 mm apart / 10 mm", n=2)
that(count("open", two(0.0)) == 8, "open      doubled points leave the seam open")
pair("mirror", made(*grid((0, 1), (0, 1), at=5e-4)), made(*grid((0, 1), (0, 1), at=0.0)), "0.5 mm off the plane / on it", n=2)
pair("mirror", made(*grid((0, 1), (0, 1), at=-.5)), made(*grid((0, 1), (0, 1), at=-.5), mirrored=False), "across the plane / an object without mirror", n=2)
pair("loose", made(BOX + [(3, 3, 3)], SIDES), made(BOX, SIDES), "a point in no face / none", n=1)

# poles
pair("pole6", fan(6), fan(5), "six edges / five", n=1)
pair("pole6", made([(0, 0, 0), (0, 0, 1), (1, 0, 1), (1, 0, 0), (1, 0, -1), (0, 0, -1)], [[0, 2, 1], [0, 3, 2], [0, 4, 3], [0, 5, 4]]),
     made(*grid((0, 1), (0, 1, 2), at=0.0)), "on the mirror: 4 edges and their image are 6 / a straight seam is 4", n=1)
foot = __import__("json").load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "pieces", "foot.json")))["C"]
toes = made(foot["points"], foot["faces"], "foot")
that((count("crotch", toes), count("pole6", toes)) == (8, 0), "crotch    the foot of pieces/foot.json: eight between the toes, no other pole of six")
that((count("crotch", fan(6, part="foot")), count("pole6", fan(6, part="foot"))) == (0, 1), "crotch    six triangles in a foot are still an error")
big = made(*grid([i * .5 for i in range(9)], [i * .5 for i in range(9)], at=10.0), name="b")
pair("pole6", fan(6), [fan(6), big], "a body / an insert beside a much larger piece (eyeball, spike)", n=1)

near, far, front = (look(poles6((5, 0, 0)), zones=ZONE), look(poles6((5, 0, 4)), zones=ZONE),
                    look((lambda n, p, f, q, m: (n, [(5 + y, -(x - 5), z) for x, y, z in p], f, q, m))(*poles6((5, 0, 0))), zones=ZONE))
tally = lambda r: (sum(x["check"] == "pole6" for x in r[1]), sum(x["check"] == "joint" for x in r[1]), r[2]["arm"]["merged"])
that(tally(near) == (0, 0, 2), f"pole6     at the sides of a knee it is the merged hinge, and its threes are part of it: {tally(near)}")
that(tally(far) == (2, 0, 0), f"pole6     the same away from the joint: {tally(far)}")
that(tally(front)[0] == 2, f"pole6     the same in front and behind the joint: {tally(front)}")
pair_of = lambda n, at: count("joint", fan(n, at, "arm"), zones=ZONE)
that((pair_of(5, (5, 0, 0)), pair_of(5, (5, 0, 4))) == (1, 0), "joint     a pole of five inside the joint / outside it")


def tube(radius=.05, sides=8):
    ring = [(1 + radius * math.cos(2 * math.pi * i / sides), radius * math.sin(2 * math.pi * i / sides)) for i in range(sides)]
    points = [(x, y, z) for z in (-.3, -.03, 0, .03, .3) for x, y in ring]
    faces = [[r * sides + i, r * sides + (i + 1) % sides, (r + 1) * sides + (i + 1) % sides, (r + 1) * sides + i] for r in range(4) for i in range(sides)]
    return made(points, faces, "arm")


zone = T.joint_zones(T.join([tube()]), {"arm": ((1, 0, -.3), (1, 0, 0), (1, 0, .3))})
that(.045 < zone["arm"]["radius"] < .05, f"joint     radius of a tube of 50 mm: {1000 * zone['arm']['radius']:.1f} mm")

# borders between objects and parts
left = made(*grid((0, 1), (0, 1)), part="leg", name="leg")


def right(points=None, faces=None):
    return made(points or grid((0, 1), (0, 1), at=2.0)[0], faces or [[0, 1, 3, 2]], "foot", name="foot")


exact = right()
close = right(shift(grid((0, 1), (0, 1), at=2.0)[0], x=1e-5))
off = right(shift(grid((0, 1), (0, 1), at=2.0)[0], x=1e-3))
more = right([(2, 0, 0), (3, 0, 0), (2, 0, .5), (3, 0, .5), (2, 0, 1), (3, 0, 1)], [[0, 1, 3, 2], [2, 3, 5, 4]])
pair("border", [left, off], [left, exact], "1 mm apart / the same points")
pair("border", [left, more], [left, close], "a point more on one side / 0.01 mm apart")
whole = look(box(faces=SIDES[:3], part="leg", name="leg"), box(faces=SIDES[3:], part="foot", name="foot"))[1]
that(not whole, f"border    a box cut in two objects welds into a closed one: {[x['check'] for x in whole]}")

# reading objects: the world matrix, a turned object, the mirror
bpy.ops.wm.read_factory_settings(use_empty=True)
for name, scale in (("plain", (1, 1, 1)), ("turned", (-1, 1, 1))):
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(BOX, [], SIDES)
    ob = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(ob)
    ob.scale, ob.location = scale, (3 if scale[0] < 0 else 1, 0, 0)
    ob.modifiers.new("m", "MIRROR")
bpy.context.view_layer.update()
for name in ("plain", "turned"):
    half, found, _ = look(T.piece(name, lambda p: "torso"))
    that(not found and half.mirrored[0] and half.points[:, 0].min() > .9, f"read      {name} object: in the world, facing out")

# the picture is written
with tempfile.TemporaryDirectory() as folder:
    half, found, _ = look(box(faces=SIDES[1:]), made([(3, 0, 0)], [], name="c"))
    out = os.path.join(folder, "p.png")
    T.picture("test", [(half, found, ["torso"])], out)
    that(os.path.getsize(out) > 1000, "picture   written")

print("FAIL " if wrong else "ok   ", f"{wrong} wrong")
sys.exit(bool(wrong))
