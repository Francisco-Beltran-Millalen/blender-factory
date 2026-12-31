"""Tails: a tube along a line in the middle plane, out of the skin of the sacrum, above the cleft of the buttocks.

Rings, in this order, each of `sides` points (point 0 on top, then round to the right side of the body): one under the skin, one that lies
on the skin and is wider (the root grows out of the body), then rings evenly spaced along the line, then the rings of the end. A rig reads
`line`: the root on the skin, the centre of every ring of the shaft, and the tip."""
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

from feature import Feature, smooth_step
from horn import direction

STEPS = 480                     # points of the fine line that the rings are picked from
SIDE = np.array([1., 0, 0])


def seat(host, rise):
    """The top of the cleft of the buttocks and the place of the skin `rise` above it, on the middle line, behind."""
    p = host.points
    strip = sorted({i for f, z in zip(host.faces, host.zone) if z == "strip" for i in f})
    behind = [p[i] for i in strip if abs(p[i, 0]) < 1e-9 and p[i, 1] > 0]
    cleft = max(q[2] for q in behind)
    z = cleft + rise
    return np.array(host.tree.ray_cast(Vector((0, 1, z)), Vector((0, -1, 0)))[0])


def walk(path, start, length, sink, curl):
    """The fine line: `sink` straight under the skin, then `length` along the directions of `path`, which are [back, up]."""
    s = np.linspace(-sink, length, STEPS + 1)
    u = np.clip((s[1:] + s[:-1]) / 2 / length, 0, 1) ** curl
    ways = np.array([direction([[0, b, up] for b, up in path], t) for t in u])
    line = np.r_[[[0., 0, 0]], np.cumsum(ways * np.diff(s)[:, None], axis=0)]
    at_skin = np.array([np.interp(0, s, line[:, i]) for i in range(3)])
    return s, line - at_skin + start


def behind(host, x, z):
    """How far back the skin goes at this place across and this height; None where the ray goes between the legs."""
    hit = host.tree.ray_cast(Vector((x, 1, z)), Vector((0, -1, 0)))[0]
    return None if hit is None else hit[1]


def clear_of_body(s, line, radius, host, gap):
    """Past its root the line is pushed back until a ring of its radius is behind the buttocks and the legs."""
    push = np.zeros(len(s))
    for i in np.where(s > 2 * radius(0))[0][::4]:      # nearer, the root is meant to meet the skin
        r, (_, y, z) = radius(s[i]), line[i]
        for share in (0., .55, .9):
            for up in (-.7, 0, .7):
                back = behind(host, share * r, z + up * r)
                if back is not None:
                    push[i] = max(push[i], back + gap + r * np.sqrt(1 - share ** 2) * np.sqrt(1 - up ** 2 * .5) - y)
    window = STEPS // 16
    wide = np.array([push[max(0, i - window):i + window + 1].max() for i in range(len(s))])
    soft = np.array([wide[max(0, i - window):i + window + 1].mean() for i in range(len(s))])
    line = line.copy()
    line[:, 1] += soft * smooth_step(s / (2.5 * radius(0)))    # nothing moves at the root
    return line


def build(variant, host):
    """One tail. Sizes are heights of the body."""
    tall = host.landmarks["crown"][2]
    n = variant["sides"]
    turn = np.linspace(0, 2 * np.pi, n, endpoint=False)
    across, top = np.sin(turn), np.cos(turn)
    across[np.abs(across) < 1e-9] = 0
    length, sink = variant["length"] * tall, variant["sink"] * tall
    knots = np.array(variant["radius"]) * [1, tall]

    def radius(s):
        return float(np.interp(s / length, knots[:, 0], knots[:, 1]))

    start = seat(host, variant["rise"] * tall)
    s, line = walk(variant["path"], start, length, sink, variant.get("curl", 1.))
    line = clear_of_body(s, line, radius, host, variant.get("gap", .006) * tall)
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(line, axis=0), axis=1))] - sink
    tangent = np.gradient(line, axis=0)
    tangent /= np.linalg.norm(tangent, axis=1, keepdims=True)

    def at(v):
        """Centre, tangent and the direction of the top of the ring at the length v."""
        c, t = (np.array([np.interp(v, s, a[:, i]) for i in range(3)]) for a in (line, tangent))
        if v > s[-1]:
            c = c + t * (v - s[-1])
        t = t / np.linalg.norm(t)
        return c, t, np.cross(SIDE, t)

    oval, crest, flat = variant.get("oval", (1., 1.)), variant.get("crest", 0.), variant.get("flat", 0.)
    shape = top * oval[1] * np.where(top > .99, 1 + crest, 1) * np.where(top < 0, 1 - flat, 1)

    def ring(v, rx, ry):
        c, _, up = at(v)
        return c + np.outer(across * rx * oval[0], SIDE) + np.outer(shape * ry, up)

    # the root: a ring under the skin, and a wider one that lies on the skin, so that the tail grows out of the body
    r0, flare, margin = radius(0), variant.get("flare", 1.35), .0015 * tall
    d0 = at(0)[1]
    seated, far = [], 0.
    for q in ring(0, r0 * flare, r0 * flare):
        near, normal, _ = host.skin(q)                  # each point of the ring goes to the nearest place of the skin
        p = near - normal * margin
        seated.append(p)
        far = max(far, float((p - start) @ d0))
    inner = ring(-sink, r0 * flare * .8, r0 * flare * .8)
    for p in inner:
        near, normal, height = host.skin(p)
        if height > -margin * 3:
            p -= normal * (height + margin * 3)

    # the shaft: rings evenly spaced
    end = variant.get("end", [])
    reach = end[-1][0] * tall if end else 0.
    first = min(max(far + .35 * r0, 1.7 * r0), length * .25)
    last = s[-1] - variant.get("short", 0.) * tall
    marks = np.linspace(first, last, variant["segments"] + 1)
    ridge = variant.get("ridges", 0.)
    if ridge:                           # a ring begins wide, narrows and drops to the next
        gap = (marks[1] - marks[0]) * .12
        picked = [(v, 1 + ridge) if k % 2 == 0 else (v, 1 - ridge) for a, b in zip(marks[:-1], marks[1:]) for k, v in enumerate((a, b - gap))]
        picked.append((marks[-1], 1.))
    else:
        picked = [(v, 1.) for v in marks]
    rings = [inner, np.array(seated)] + [ring(v, radius(v) * k, radius(v) * k) for v, k in picked]
    zone = ["root"] * (2 * n) + ["tail"] * ((len(picked) - 1) * n)

    # the end: a spade or a tuft, rings past the shaft. [distance, half width, half height, how far the jagged points lie back]
    jag = np.array(variant.get("jag", [0.] * n), float)
    name = variant.get("end_zone", "tail")
    for ds, rx, ry, back in (np.array(end) * tall if end else []):
        c, t, up = at(last + ds)
        out = 1 + variant.get("spread", 0.) * jag
        rings.append(c + np.outer(across * rx * out, SIDE) + np.outer(top * ry * out, up) - np.outer(jag * back, t))
        zone += [name] * n
    points = np.concatenate(rings)
    tip = at(last + reach + variant["point"] * tall)[0]
    points = np.r_[points, tip[None]]
    k = len(rings)
    faces = [[r * n + i, (r + 1) * n + i, (r + 1) * n + (i + 1) % n, r * n + (i + 1) % n] for r in range(k - 1) for i in range(n)]
    base = (k - 1) * n
    faces += [[base + i, len(points) - 1, base + (i + 1) % n] for i in range(n)]
    zone += ["tip"] * n
    q = points[faces[2 * n]]
    if np.cross(q[1] - q[0], q[2] - q[0]) @ (q.mean(0) - at(first)[0]) < 0:
        faces = [f[::-1] for f in faces]
    points[np.abs(points[:, 0]) < 1e-9, 0] = 0
    f = Feature(points, faces, zone, range(n), middle=True)
    f.line = [start] + [at(v)[0] for v in marks] + [tip]
    return f


def rules(f, variant, host):
    """T1 to T4: the root grows out of the skin, the rest goes through nothing and stays over the floor, the loops are even."""
    n, p, bad = variant["sides"], f.points, []
    if any(host.skin(q)[2] > 0 for q in p[:2 * n]):
        bad.append("T1 the root does not lie under the skin")
    free = [q for q in f.faces if min(q) >= 2 * n]
    tree = BVHTree.FromPolygons([tuple(q) for q in p], free)
    if tree.overlap(host.tree) or any(host.skin(q)[2] < 0 for q in p[2 * n:]):
        bad.append("T2 it goes through the body")
    if p[:, 2].min() < 0:
        bad.append(f"T3 it goes {-p[:, 2].min():.3f} under the floor")
    steps = np.linalg.norm(np.diff(np.array(f.line)[1:-1], axis=0), axis=1)
    if len(steps) < 10 or steps.max() > 1.15 * steps.min():
        bad.append(f"T4 {len(steps)} segments of {steps.min():.3f} to {steps.max():.3f}: at least 10, even")
    return bad
