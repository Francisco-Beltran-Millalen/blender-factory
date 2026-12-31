"""A hand with its own loops, fitted to a real one at several polygon counts. Rules P12 and P13 of docs/methods/pieces.md.

    python3 pieces/pieces.py job hand fit <out.json> [male|female] [level ...]      # fits the plan again: hand.json is its result

The piece is in its own place, not yet on the arm: the units and directions are those below.

One piece for both sexes (rule P22): male, the default, is the fit; female is the same points and faces, narrower and flatter.
Units: from the wrist crease to the tip of the middle finger is 1. x to the thumb, y to the finger tips, z out of the back; left hand.
Plan: the arm arrives as a ring of 10 (5 on the back, 5 on the palm). Rings of 10: at the wrist before the palm widens (N,
with the head of the ulna), round the heel of the hand (W), across the metacarpals (M), behind the web (R2) and behind the
knuckles (K). Each finger has its own ring of 4: its back edge is the knuckle, raised, its palm edge the web, further out.
Between two fingers, two quads with one edge across the web. The thumb leaves an opening of 8 in the side of the palm (6 at
level A), keeps a ring as wide round its ball and turns into 4 sides with one quad on the palm side (from B, one on the back too).
Level A has only the rings W, R2 and K. All quads.
The real hand is "Hand  - Realistic" of Blender Studio's Human Base Meshes (CC0), a right hand, mirrored here.
"""
import json
import os
import sys

import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from body import faces_of, objects, points_of
from fit import fit, outwards, triangles
from piece import PIECES, Piece


WRIST = (1.405, -.335, -.011)   # wrist crease of the real hand, after mirroring
LENGTH = .186                   # crease to middle tip, metres
PORT = -.12                     # where the arm takes over

# rings of the palm between the port and the knuckle ring K; joints: full loops across each finger joint
LEVELS = {
    "A": dict(palm=("W", "R2"), joints=1),
    "B": dict(palm=("N", "W", "M", "R2"), joints=1),
    "C": dict(palm=("N", "W", "M", "R2"), joints=2),
    "D": dict(palm=("N", "W", "M", "R2"), joints=3),
}

# palm rings: 5 points on the back from the little finger to the thumb side, then 5 on the palm back again: x, y, z
RINGS = {
    "port": [(-.13, PORT, .05), (-.075, PORT, .105), (0, PORT, .117), (.08, PORT, .105), (.145, PORT, .055),
             (.148, PORT, -.055), (.08, PORT, -.105), (0, PORT, -.118), (-.08, PORT, -.11), (-.14, PORT, -.055)],
    # the palm starts to widen here; d0 is the head of the ulna
    "N": [(-.145, -.05, .068), (-.08, -.045, .10), (0, -.045, .106), (.08, -.045, .092), (.155, -.04, .04),
          (.16, -.035, -.08), (.08, -.04, -.124), (0, -.05, -.133), (-.08, -.055, -.122), (-.15, -.06, -.082)],
    "W": [(-.17, .05, .05), (-.075, .07, .088), (.02, .07, .092), (.12, .075, .072), (.24, .09, .025),
          (.275, .11, -.09), (.165, .105, -.175), (.01, .07, -.152), (-.09, .07, -.142), (-.18, .06, -.085)],
    "M": [(-.20, .19, .01), (-.10, .21, .065), (.0, .215, .082), (.11, .21, .08), (.24, .21, .025),
          (.26, .22, -.12), (.12, .21, -.148), (.0, .19, -.115), (-.10, .19, -.128), (-.20, .19, -.11)],     # its 5th point falls inside the thumb
    "R2": [(-.23, .31, -.005), (-.125, .345, .06), (-.005, .355, .08), (.12, .36, .078), (.262, .385, .02),
           (.27, .36, -.05), (.14, .33, -.095), (.015, .31, -.08), (-.095, .31, -.10), (-.205, .30, -.105)],
    "K": [(-.255, .365, -.025), (-.145, .39, .01), (-.01, .47, .045), (.13, .46, .062), (.255, .425, .045),
          (.26, .47, -.035), (.132, .545, -.04), (.0, .555, -.048), (-.14, .49, -.06), (-.25, .435, -.075)],
}
# the ball of the thumb, a ring of 8 in the order of its opening: back and outside first, then under, then the web
BALL = [(.29, .165, .005), (.325, .165, -.09), (.245, .135, -.19), (.165, .215, -.19), (.195, .295, -.135), (.27, .325, -.085), (.29, .335, -.02), (.305, .235, .0)]

# finger: tip, direction towards it, the top of its knuckle (raised), and by distance from the tip: DIP, PIP, web; sections (d, centre, width, thickness)
FINGERS = {
    "little": dict(tip=(-.281, .789, -.122), axis=(-.174, .934, -.311), dip=.115, pip=.205, knuckle=(-.217, .445, .0), web=.305,
                   sec=[(.02, (-.275, .771, -.113), .052, .047), (.10, (-.263, .695, -.091), .076, .066), (.20, (-.242, .602, -.062), .083, .079), (.30, (-.222, .51, -.033), .095, .095)]),
    "ring": dict(tip=(-.068, .937, -.123), axis=(.031, .909, -.415), dip=.135, pip=.265, knuckle=(-.082, .541, .057), web=.40,
                 sec=[(.02, (-.066, .919, -.115), .057, .059), (.10, (-.068, .844, -.085), .081, .069), (.20, (-.074, .755, -.04), .084, .082), (.30, (-.073, .661, -.006), .094, .103), (.36, (-.069, .599, .003), .097, .106)]),
    "middle": dict(tip=(.107, .997, -.081), axis=(.101, .946, -.308), dip=.14, pip=.28, knuckle=(.058, .533, .088), web=.41,
                   sec=[(.02, (.099, .977, -.08), .064, .059), (.10, (.096, .901, -.057), .09, .076), (.20, (.087, .808, -.02), .093, .088), (.30, (.076, .713, .008), .104, .105), (.40, (.067, .611, .018), .102, .11)]),
    "index": dict(tip=(.299, .912, -.079), axis=(.196, .925, -.326), dip=.13, pip=.26, knuckle=(.209, .49, .076), web=.375,
                  sec=[(.02, (.288, .895, -.071), .061, .05), (.10, (.277, .819, -.048), .092, .073), (.20, (.26, .727, -.014), .097, .087), (.30, (.234, .632, .007), .11, .111), (.36, (.22, .575, .016), .112, .11)]),
    "thumb": dict(tip=(.474, .512, -.147), axis=(.51, .848, -.142), dip=.15, pip=.265, web=None,
                  sec=[(.02, (.48, .486, -.137), .072, .057), (.11, (.419, .418, -.131), .111, .088), (.20, (.379, .339, -.115), .108, .099), (.30, (.33, .27, -.105), .106, .11)]),
}
# the web from the thumb to the index, set by hand after the fit: it is a film, and the fit leaves it a straight cut
CLEFT = {"thumb.ball.5": (.27, .325, -.09), "thumb.ball.6": (.285, .33, -.03), "R2.d4": (.252, .39, .028), "R2.p4": (.258, .375, -.055)}
NAMES = ("little", "ring", "middle", "index")
HALF = .43                      # corner of a section, in widths from its centre
FULL = .9                       # side of a square section over the width of the round one, so fingers keep their width [p]
TIP = .8                        # the last ring, smaller, to round the end [p]
KNUCKLE = .045                  # half the width of a knuckle
WEBS = (0, 1, 0)                # which way the edge across each web runs: the choice that leaves no fold
ASPECT = 4                      # most long side over short side of a quad of the palm (topology.md T14)
LOOP = dict(dip=.028, pip=.036)  # from the middle of a joint to its outer loops

# woman over man, each over the length of the hand: ANSUR II, people of normal weight, 936 women and 1061 men.
# The palm length is 1.00, so nothing moves along y.
WOMAN = dict(breadth=.958, circumference=.952, wrist_circumference=.954)
BLEND = (.05, .35)              # from the wrist to the knuckles, where one set of factors passes into the other


def real_hand():
    ob = objects("Hand  - Realistic")[0]
    p = points_of(ob)
    p = (np.c_[p[:, 0], -p[:, 2], -p[:, 1]] - WRIST) / LENGTH
    faces = [f[::-1] for f in faces_of(ob)]
    return p, [f for f in faces if len(f) == 4]


def frame(name):
    """Axis of a finger, its way to the next finger towards the thumb, and out of its nail."""
    a = np.array(FINGERS[name]["axis"])
    a /= np.linalg.norm(a)
    up = np.array((0, 0, 1.)) if name != "thumb" else np.array((.62, -.3, .72))
    up -= a * (up @ a)
    up /= np.linalg.norm(up)
    return a, np.cross(a, up), up


def section(name, d):
    """Centre, width and thickness of a finger at d from its tip."""
    a, _, _ = frame(name)
    sec = FINGERS[name]["sec"]
    ds = [s[0] for s in sec]
    centre = np.array([np.interp(d, ds, [s[1][i] for s in sec]) for i in range(3)])
    centre -= a * max(d - ds[-1], 0)
    return centre, np.interp(d, ds, [s[2] for s in sec]), np.interp(d, ds, [s[3] for s in sec])


def knuckle(name):
    """The two ends of a finger's knuckle: little side, thumb side."""
    side = frame(name)[1]
    return [np.array(FINGERS[name]["knuckle"]) + side * KNUCKLE * u for u in (-1, 1)]


def template(palm, joints):
    """Points, faces, names and the port of the plan, close enough to the real hand for the fit to find its way."""
    points, faces, names, rings = [], [], [], []

    def add(p, name):
        points.append(np.array(p, float))
        names.append(name)
        return len(points) - 1

    def bridge(a, b, skip=()):
        for i in range(len(a)):
            j = (i + 1) % len(a)
            if i not in skip:
                faces.append([a[i], a[j], b[j], b[i]])

    def corners(name, d, size=(1, 1)):
        """The 4 corners of a section: back little side, back thumb side, palm thumb side, palm little side."""
        _, side, up = frame(name)
        c, w, t = section(name, d)
        return [c + side * HALF * w * size[0] * u + up * HALF * t * size[1] * v for u, v in ((-1, 1), (1, 1), (1, -1), (-1, -1))]

    def finger_ring(name, d, tag):
        at = corners(name, d)
        if tag == "web":
            at[:2] = knuckle(name)
        new = [add(p, f"{name}.{tag}.{i}") for i, p in enumerate(at)]
        rings.append((new, name, d, tag))
        return new

    def thumb_ring(d, tag):
        # q0 back outer, q1 palm outer, q2 palm by the index, q3 back by the index
        at = corners("thumb", d)
        new = [add(at[i], f"thumb.{tag}.{n}") for n, i in enumerate((1, 2, 3, 0))]
        rings.append((new, "thumb", d, tag))
        return new

    def stations(name):
        f = FINGERS[name]
        out = []
        for joint in ("pip", "dip"):
            steps = {1: (("", 0),), 2: (("+", 1), ("-", -1)), 3: (("+", 1), ("", 0), ("-", -1))}[joints]
            out += [(joint + tag, f[joint] + LOOP[joint] * k) for tag, k in steps]
        return out + [("tip", .015)]

    def grow(name, last):
        for tag, d in stations(name):
            new = finger_ring(name, d, tag)
            bridge(last, new)
            last = new
        faces.append(last[::-1])

    tags = [f"d{i}" for i in range(5)] + [f"p{i}" for i in range(4, -1, -1)]
    ring = {r: [add(p, f"{r}.{t}") for p, t in zip(RINGS[r], tags)] for r in ("port", *palm, "K")}
    order = ["port", *palm, "K"]
    for a, b in zip(order, order[1:]):
        bridge(ring[a], ring[b], skip=(4, 5) if a in ("W", "M") and b in ("M", "R2") else ())     # the thumb's opening

    # each finger has its own ring. Between two of them, two quads and one edge across the web: 5-edge poles only
    k = ring["K"]
    roots = [finger_ring(name, FINGERS[name]["web"], "web") for name in NAMES]
    for i, new in enumerate(roots):
        faces += [[k[i], k[i + 1], new[1], new[0]], [k[8 - i], k[9 - i], new[3], new[2]]]
    for i, (a, b) in enumerate(zip(roots, roots[1:])):
        d, p = k[i + 1], k[8 - i]
        faces += [[d, a[1], a[2], b[0]], [b[0], a[2], p, b[3]]] if WEBS[i] else [[d, a[1], b[3], b[0]], [a[1], a[2], p, b[3]]]
    faces += [[k[9], k[0], roots[0][0], roots[0][3]], [k[4], k[5], roots[3][2], roots[3][1]]]
    for name, new in zip(NAMES, roots):
        grow(name, new)

    w, r = ring["W"], ring["R2"]
    f = FINGERS["thumb"]
    half = LOOP["pip"] * .7
    steps = {1: [("mcp", f["pip"] - .02), ("ip", f["dip"])],
             2: [("mcp+", f["pip"] + .02), ("mcp-", f["pip"] - half), ("ip+", f["dip"] + LOOP["dip"]), ("ip-", f["dip"] - LOOP["dip"])],
             3: [("mcp+", f["pip"] + .02), ("mcp", f["pip"] - .012), ("mcp-", f["pip"] - .044),
                 ("ip+", f["dip"] + LOOP["dip"]), ("ip", f["dip"]), ("ip-", f["dip"] - LOOP["dip"])]}[joints]
    q = thumb_ring(steps[0][1], steps[0][0])
    if "M" in ring:
        m = ring["M"]
        mouth = [w[4], w[5], w[6], m[6], r[6], r[5], r[4], m[4]]
        ball = [add(p, f"thumb.ball.{k}") for k, p in enumerate(BALL)]
        bridge(mouth, ball)
        b = ball
        faces += [[b[0], b[1], q[0], q[3]], [b[1], b[2], q[1], q[0]], [b[2], b[3], b[4], q[1]],
                  [b[4], b[5], q[2], q[1]], [b[5], b[6], q[3], q[2]], [b[6], b[7], b[0], q[3]]]
    else:
        # a ring of 6 half way between the opening and the knuckle, a little out and down on the wrist side
        mouth = [w[4], w[5], w[6], r[6], r[5], r[4]]
        to = [points[q[0]], (points[q[0]] + points[q[1]]) / 2, points[q[1]], points[q[2]], (points[q[2]] + points[q[3]]) / 2, points[q[3]]]
        ball = [add((points[i] + t) / 2 + np.array((.015, -.01, -.015)) * (k < 3), f"thumb.ball.{k}") for k, (i, t) in enumerate(zip(mouth, to))]
        bridge(mouth, ball)
        a0, a1, a2, a3, a4, a5 = ball
        faces += [[a0, a1, q[1], q[0]], [a1, a2, a3, q[1]], [a3, a4, q[2], q[1]], [a4, a5, q[3], q[2]], [a5, a0, q[0], q[3]]]
    last = q
    for tag, d in steps[1:] + [("tip", .015)]:
        new = thumb_ring(d, tag)
        bridge(last, new)
        last = new
    faces.append(last[::-1])

    # the point of M inside the thumb's opening has no face
    used = sorted({i for face in faces for i in face})
    new = {old: i for i, old in enumerate(used)}
    points = np.array([points[i] for i in used])
    faces = [[new[i] for i in face] for face in faces]
    rings = [([new[i] for i in ids], *rest) for ids, *rest in rings]
    return points, outwards(points, faces), [names[i] for i in used], [new[i] for i in ring["port"]], rings


def keep_in_place(points, rings, names):
    """A thin square tube fitted by distance comes out narrower than the round finger, and its rings slide and wander.

    Each ring goes back to the real centre at its distance from the tip, as wide and thick as FULL of the real section.
    The back edge of the ring at the web goes back to the knuckle, and the web of the thumb to CLEFT.
    """
    points = points.copy()
    for ids, name, d, tag in rings:
        _, side, up = frame(name)
        centre, width, thick = section(name, d)
        q = points[ids] - points[ids].mean(0)
        for axis, size in ((side, width), (up, thick)):
            now = q @ axis
            q += np.outer(now * (FULL * size * (TIP if d < .02 else 1) / np.ptp(now) - 1), axis)
        points[ids] = centre + q
        if tag == "web":
            points[ids[:2]] = knuckle(name)
    for name, at in CLEFT.items():
        if name in names:
            points[names.index(name)] = at
    return points


def woman(knuckles):
    """The man's hand to the woman's, as a function of points, from the points of his knuckle ring.

    Across (x) and through (z) only, by factors that change only along the hand. Past BLEND they are constant, so the fingers
    shrink as one and cannot come to touch.
    """
    width, thick = np.ptp(knuckles[:, 0]), np.ptp(knuckles[:, 2])
    breadth, wrist = WOMAN["breadth"], WOMAN["wrist_circumference"]
    through = (WOMAN["circumference"] * (width + thick) - breadth * width) / thick      # a flat section is about 2 (width + thick) round

    def reshape(p):
        t = np.clip((p[:, 1] - BLEND[0]) / (BLEND[1] - BLEND[0]), 0, 1)
        t = t * t * (3 - 2 * t)
        return p * np.c_[wrist + (breadth - wrist) * t, np.ones(len(p)), wrist + (through - wrist) * t]

    return reshape


def aspect(points, face):
    """Long sides over short sides of a quad, as parts/topology.py measures it."""
    side = [np.linalg.norm(points[face[(i + 1) % 4]] - points[face[i]]) for i in range(4)]
    a, b = side[0] + side[2], side[1] + side[3]
    return max(a, b) / min(a, b)


def check(points, faces, names, port, target):
    """Stops unless the surface is closed but for the wrist, with no fold, face inwards, crossing or long quad in the palm.

    Returns the poles and the worst aspect of the palm and of the whole hand.
    """
    sides, valence = {}, {}
    for k, f in enumerate(faces):
        for i in range(len(f)):
            sides.setdefault(frozenset((f[i - 1], f[i])), []).append((k, f[i - 1]))
    border = {i for e, s in sides.items() if len(s) == 1 for i in e}
    if any(len(s) > 2 for s in sides.values()) or border != set(port) or sum(len(s) == 1 for s in sides.values()) != 10:
        sys.exit(f"not closed: border {sorted(names[i] for i in border)}")
    if any(len(s) == 2 and s[0][1] == s[1][1] for s in sides.values()):
        sys.exit("two neighbours turn opposite ways")
    for e in sides:
        for i in e:
            valence[i] = valence.get(i, 0) + 1
    poles = {names[i]: v for i, v in sorted(valence.items()) if v != (3 if i in border else 4)}
    if set(poles.values()) - {3, 5}:
        sys.exit(f"poles of other than 3 or 5 edges: {poles}")
    normals = []
    for f in faces:
        q = points[f]
        normals.append(np.cross(q[2] - q[0], q[3] - q[1]))
        normals[-1] /= np.linalg.norm(normals[-1])
    folded = sum(len(s) == 2 and normals[s[0][0]] @ normals[s[1][0]] < -.34 for s in sides.values())      # over 110 degrees
    goal, goal_faces = target
    tree = BVHTree.FromPolygons([Vector(p) for p in goal], goal_faces)
    inwards = 0
    for f, n in zip(faces, normals):
        centre = points[f].mean(0)
        if centre[1] > PORT + .02:
            inwards += n @ np.array(tree.find_nearest(Vector(centre))[1]) < -.2
    tris = triangles(faces)
    own = BVHTree.FromPolygons([Vector(p) for p in points], tris.tolist())
    crossed = {(a // 2, b // 2) for a, b in own.overlap(own) if a < b and not set(tris[a]) & set(tris[b]) and not set(faces[a // 2]) & set(faces[b // 2])}
    if folded or inwards or crossed:
        sys.exit(f"{folded} folds, {inwards} faces inwards, {len(crossed)} pairs of faces cross")
    palm = [aspect(points, f) for f in faces if any(names[i].split(".")[0] in RINGS for i in f)]
    if folded or inwards or crossed or max(palm) > ASPECT:
        sys.exit(f"{folded} folds, {inwards} faces inwards, {len(crossed)} pairs of faces cross, worst aspect of the palm {max(palm):.1f}")
    return poles, max(palm), max(aspect(points, f) for f in faces)


def off(points, faces, target):
    """Distance of 5000 places of the real hand to the flat faces, as in fit."""
    goal, goal_faces = target
    tris = triangles(goal_faces)
    a, b, c = (goal[tris[:, i]] for i in range(3))
    area = np.linalg.norm(np.cross(b - a, c - a), axis=1)
    rng = np.random.default_rng(2)
    pick = rng.choice(len(tris), 5000, p=area / area.sum())
    r, s = np.sqrt(rng.random(5000)), rng.random(5000)
    q = a[pick] * (1 - r)[:, None] + b[pick] * (r * (1 - s))[:, None] + c[pick] * (r * s)[:, None]
    q = q[q[:, 1] > PORT]
    tree = BVHTree.FromPolygons([Vector(p) for p in points], triangles(faces).tolist())
    return np.array([tree.find_nearest(Vector(p))[3] for p in q])


def fit_job(out, *levels):
    """Fits the plan of every level, or of those named, to the real hand, and checks it."""
    sex = "female" if "female" in levels else "male"
    levels = [a for a in levels if a not in ("male", "female")]
    target = real_hand()
    result = {}
    for name in levels or LEVELS:
        points, faces, names, port, rings = template(**LEVELS[name])
        first = points.copy()
        points, _ = fit(points, faces, target, lambda q: q[:, 1] > PORT, [(port, 1, PORT)])
        points = keep_in_place(points, rings, names)
        real = target
        if sex == "female":
            reshape = woman(points[[n.startswith("K.") for n in names]])
            points, real = reshape(points), (reshape(target[0]), target[1])
        far = off(points, faces, real)
        poles, palm, worst = check(points, faces, names, port, real)
        result[name] = dict(points=points.round(5).tolist(), faces=faces, port=port, names=names, template=first.round(5).tolist())
        print(f"HAND {name} {sex}: {len(triangles(faces))} triangles, off the real hand by {100 * far.mean():.2f} % of its length on average, {100 * np.percentile(far, 95):.2f} % at worst (95 %)")
        print(f"HAND {name} {sex}: closed but for the wrist, no folds; worst aspect {palm:.1f} in the palm, {worst:.1f} in all; {len(poles)} poles: " + ", ".join(f"{n} ({v})" for n, v in poles.items()))
    with open(out, "w") as f:
        json.dump(result, f)


def build(sex):
    with open(os.path.join(HERE, "hand.json")) as fh:
        d = json.load(fh)[PIECES["hand"]["level"]]
    p = np.array(d["points"])
    if sex == "female":
        p = woman(p[[n.startswith("K.") for n in d["names"]]])(p)
    return Piece("hand", sex, p, d["faces"], ["hand"] * len(d["faces"]), ["hand"] * len(p), dict(wrist=list(d["port"])))


def poses(piece):
    return {}


JOBS = {"fit": fit_job}
