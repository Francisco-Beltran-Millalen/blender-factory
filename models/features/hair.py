"""Hair cards: a cap that follows the skull, and layers of curved strips that leave it and hang. Numbers in hair.toml.

A place on the skull is (side, over), degrees seen from a point inside the head: side from the middle plane (+ left), over from
the face (0) across the top (90) to the back (180) and down to the nape (210). Lengths are over the height of the head, crown to chin."""
import os
import zlib

import numpy as np
from mathutils import Vector

import hair_strands
from feature import KINDS, MODELS, Feature, smooth_step, swept
from feature import frames as free_frames

FINE = 32                       # steps of a path before it is cut into the segments of a card
DOWN = np.array([0.0, 0.0, -1.0])


def unit(v):
    """v over its length."""
    return v / (np.linalg.norm(v, axis=-1, keepdims=True) + 1e-12)


class Skull:
    """The head of a host as hair sees it: its centre, its size, and the skin along a direction from inside."""

    def __init__(self, host, centre=None):
        """centre: [back, up] over the head from the chin, to see the jaw instead of the skull."""
        m = host.landmarks
        self.host, self.size = host, m["crown"][2] - m["chin"][2]
        self.centre = np.array([0, (m["forehead"][1] + m["back"][1]) / 2, host.ring("ear")[:, 2].mean()])
        if centre:
            self.centre = m["chin"] + np.array([0, *centre]) * self.size

    def way(self, side, over):
        """The direction of the place (side, over)."""
        b, a = np.radians(side), np.radians(over)
        return np.array([np.sin(b), -np.cos(b) * np.cos(a), np.cos(b) * np.sin(a)])

    def at(self, way, out=0.0):
        """The skin along `way`, pushed `out` (over the head) from the centre."""
        hit = self.host.tree.ray_cast(Vector(self.centre), Vector(way))[0]
        r = np.linalg.norm(np.array(hit) - self.centre) if hit else self.size * .4
        return self.centre + way * (r + out * self.size)

    def clear(self, p, gap):
        """p, pushed off the skin of the whole body until it is `gap` (over the head) away."""
        _, n, d = self.host.skin(p)
        return p + n * (gap * self.size - d) if d < gap * self.size else p

    def normal(self, p):
        """The normal of a smooth stand-in of the hair: a ball on the skull, a tube below it. It lights the cards as one mass."""
        d = p - self.centre
        if d[2] < 0:
            d = np.array([d[0], d[1], d[2] * .25 + .012])
        return unit(d)


def arc(a, b, t):
    """Directions along the great circle from a to b."""
    w = np.arccos(np.clip(a @ b, -1, 1))
    if w < 1e-4:
        return np.repeat(a[None], len(t), 0)
    return (np.sin((1 - t) * w)[:, None] * a + np.sin(t * w)[:, None] * b) / np.sin(w)


def path(skull, g, band):
    """The line of one card: along the skull from its root to where it leaves, then free in the air. g: side, over, side, over, free."""
    start, leave, free = skull.way(g[0], g[1]), skull.way(g[2], g[3]), g[4] * skull.size
    t = np.linspace(0, 1, FINE)
    ways = arc(start, leave, t)
    onskin = np.arccos(np.clip(start @ leave, -1, 1)) > np.radians(14)        # a few degrees is a root that stands, not a path
    pts = []
    if onskin:
        rise = smooth_step(t / band.get("rise", .35))
        lift = band.get("under", .012) + (band["lift"] - band.get("under", .012)) * rise
        lift = lift + band.get("swell", 0) * np.sin(np.pi * t) ** 2
        pts = [skull.at(w, o) for w, o in zip(ways, lift)]
        v = unit(pts[-1] - pts[-3])
    else:
        pts = [skull.at(start, band.get("under", .012))]
        v = skull.way(g[0], g[1] + 90)                                  # towards the back
    v = unit(v + leave * band.get("stand", 0))
    if free > 0:
        step = free / FINE
        for k in range(FINE):
            s = (k + 1) / FINE
            p = pts[-1]
            radial = unit(np.array([p[0], p[1] - skull.centre[1], 0]))
            v = v + DOWN * band["gravity"] * step / skull.size
            v = v + radial * (band.get("flare", 0) * (1 - s) + band.get("bend", 0) * smooth_step((s - .55) / .45) * 4) * step / skull.size
            v[1] += band.get("sweep", 0) * step / skull.size               # behind the shoulders (+) or in front of them (-)
            v = unit(v)
            v[0] *= 1 - band.get("straight", 0) * step / skull.size
            v = unit(v)
            q = skull.clear(p + v * step, band["lift"] * band.get("drape", .6))
            v = unit(q - p)
            pts.append(q)
    pts = np.array(pts)
    if "wave" in band and free > 0:
        pts = wave(skull, pts, free, *band["wave"], (g[0] * 7.3 + g[2] * 3.1) % 6.3)
    for _ in range(3):
        pts[1:-1] = (pts[:-2] + 2 * pts[1:-1] + pts[2:]) / 4
    return pts


def wave(skull, pts, free, size, long, phase):
    """A sideways wave over the hanging part: `size` wide, one turn every `long` of free hair, both over the head."""
    d = np.r_[0, np.cumsum(np.linalg.norm(np.diff(pts, axis=0), axis=1))]
    s = np.maximum(d - (d[-1] - free), 0)
    T = unit(np.gradient(pts, axis=0))
    out = unit((pts - [0, skull.centre[1], 0]) * [1, 1, 0])
    side = unit(np.cross(T, out))
    swing = np.sin(2 * np.pi * s / (long * skull.size) + phase) * smooth_step(s / (.5 * skull.size)) * size * skull.size
    return pts + side * swing[:, None] + out * np.abs(swing)[:, None] * .4


def resample(pts, n):
    """n + 1 points along a line, closer together where it turns."""
    step = np.linalg.norm(np.diff(pts, axis=0), axis=1)
    d = unit(np.diff(pts, axis=0))
    turn = np.r_[0, np.arccos(np.clip((d[1:] * d[:-1]).sum(1), -1, 1))]
    w = np.r_[0, np.cumsum(step + turn * step.sum() * .06)]
    at = np.linspace(0, w[-1], n + 1)
    return np.array([np.interp(at, w, pts[:, k]) for k in range(3)]).T


def card(skull, line, band, wide, twist, strip, flip, refs=None):
    """Points (rows of 3), faces, uv and normals of one card along `line`: two quads across, its middle raised, narrow at the tip.

    refs: the direction that is outside, per row, for a card of a tail; without it, outside is away from the head."""
    rows = len(line)
    s = np.linspace(0, 1, rows)
    T = unit(np.gradient(line, axis=0))
    rows3, ups, uvs = [], [], []
    u0, u1 = strip[::-1] if flip else strip
    width = wide * skull.size * (band.get("neck", .8) + (1 - band.get("neck", .8)) * smooth_step(s / .25))
    width = width * (1 - band.get("taper", .5) * smooth_step((s - .5) / .5))
    side = None
    for k in range(rows):
        p = line[k]
        d = p - skull.centre
        flat = np.array([d[0], d[1], 0])
        ref = unit(d if d[2] > 0 else flat + [0, 0, max(0, d[2] + .02)])
        if refs is not None:
            ref = refs[k]
        if band.get("face"):                                            # a card that stands up shows its broad side to one direction
            ref = unit(np.array(band["face"], float) * [1 if line[0][0] >= 0 else -1, 1, 1])
        across = np.cross(T[k], ref)
        if np.linalg.norm(across) < .25 and side is not None:
            across = side
        across = unit(across - (across @ T[k]) * T[k])
        if side is not None:
            across = unit(across + side * 1.2)                          # no sudden flips
        side = across
        up = unit(np.cross(across, T[k]))
        turn = twist * s[k]
        a = across * np.cos(turn) + up * np.sin(turn)
        u = up * np.cos(turn) - across * np.sin(turn)
        roof = band.get("roof", .2) * width[k]
        row = [p + a * x * width[k] + u * (h * roof - roof / 2) for x, h in ((-.5, 0), (0, 1), (.5, 0))]
        rows3.append(row)
        ups += [u] * 3
        for uu in (u0, (u0 + u1) / 2, u1):
            uvs.append((float(uu), float(1 - .005 - .99 * s[k])))
    rows3 = np.array(rows3)
    if not band.get("face"):                                            # out of the body a row at a time, so that no quad folds
        push = np.zeros((rows, 3))
        for k in range(rows):
            gap = band.get("skin", .01) - max(0, 1 - k / 2) * .05
            moves = [skull.clear(q, gap) - q for q in rows3[k]]
            push[k] = max(moves, key=np.linalg.norm)
        for k in range(1, rows - 1):
            near = (push[k - 1] + push[k + 1]) / 2
            if np.linalg.norm(near) > np.linalg.norm(push[k]):
                push[k] = near
        rows3 = rows3 + push[:, None]
    points = list(rows3.reshape(-1, 3))
    faces = [[r * 3 + i, r * 3 + i + 1, (r + 1) * 3 + i + 1, (r + 1) * 3 + i] for r in range(rows - 1) for i in (0, 1)]
    a, b, c = (points[i] for i in faces[len(faces) // 2][:3])
    proxies = [skull.normal(p) for p in points] if refs is None else [unit(refs[i // 3]) for i in range(len(points))]
    if np.cross(b - a, c - a) @ proxies[faces[len(faces) // 2][0]] < 0:  # fronts look away from the head
        faces = [f[::-1] for f in faces]
    normals = []                                                        # mostly of the mass, a little of the card
    if refs is not None:                                                # a tail is lit from above too: no black underside
        proxies = [unit(q + np.array([0, 0, .7])) for q in proxies]
    for proxy, up in zip(proxies, ups):
        normals.append(unit(proxy * .8 + up * (.2 if up @ proxy > 0 else -.2)))
    return points, faces, [[uvs[i] for i in f] for f in faces], normals


def combed(skull, c, strip):
    """Hair drawn back into a knot: one surface from the hairline to the knot, so no card stands over the forehead.

    `knot` is how far over the head for one knot on the middle, with `rim` the hairline of one half; or [side, over] for a knot on
    each side, with `rim` the closed edge of one half, hairline and parting."""
    rim, two = np.array(c["rim"], float), isinstance(c["knot"], list)   # side, over, from the front middle on
    if two:
        rim = np.r_[rim, rim[:1]]
    d = np.r_[0, np.cumsum(np.linalg.norm(np.diff(rim, axis=0), axis=1))]
    edge = np.array([np.interp(np.linspace(0, d[-1], c["columns"] + 1), d, rim[:, k]) for k in (0, 1)]).T
    edge[1::2] += [0, c.get("ragged", 1.5)]                             # the hairline is not a ruled line
    if two:
        sheets = [(edge[:-1] * [hand, 1], skull.way(c["knot"][0] * hand, c["knot"][1])) for hand in (1, -1)]
    else:
        sheets = [(np.r_[edge, edge[-2:0:-1] * [-1, 1]], skull.way(0, c["knot"]))]
    rows, n = c["rows"], c["rows"] + 1
    points, faces, uvs, starts = [], [], [], []
    u0, u1 = strip
    for places, knot in sheets:
        base, first = len(points), len(faces)
        for i, place in enumerate(places):
            starts.append(len(points))
            for k, w in enumerate(arc(skull.way(*place), knot, np.linspace(0, c.get("reach", .9), n))):
                swell = c.get("ridge", .01) * (i % 2) * np.sin(np.pi * k / rows) * (1 - k / rows)   # every other column: a lock
                points.append(skull.at(w, c["offset"] * min(1, .75 + k / 4) + swell))
        for i in range(len(places)):
            j = (i + 1) % len(places)
            for k in range(rows):
                faces.append([base + i * n + k, base + j * n + k, base + j * n + k + 1, base + i * n + k + 1])
                us = [u0 + (u1 - u0) * (1 - abs(2 * (x % c["repeat"]) / c["repeat"] - 1)) for x in (i, i + 1)]
                vs = [1 - .004 - .992 * (k + x) / rows for x in (0, 1)]
                uvs.append([(float(us[x]), float(vs[y])) for x, y in ((0, 0), (1, 0), (1, 1), (0, 1))])
        points.append(skull.at(knot, c["offset"]))                      # closed with a fan, so that no skin shows at the knot
        for i in range(len(places)):
            j = (i + 1) % len(places)
            faces.append([base + i * n + rows, base + j * n + rows, len(points) - 1])
            uvs.append([(float(u0 + (u1 - u0) * x), float(y)) for x, y in ((0, .01), (1, .01), (.5, .004))])
        a, b, e = (points[q] for q in faces[first + rows // 2][:3])
        if np.cross(b - a, e - a) @ skull.normal(a) < 0:
            faces[first:] = [f[::-1] for f in faces[first:]]
            uvs[first:] = [u[::-1] for u in uvs[first:]]
    return points, faces, uvs, starts


def cap(skull, c, strip):
    """A grid cast onto the skull, from the hairline at the face to the hairline at the nape, pushed out a little."""
    line = np.array(c["hairline"], float)                               # side, over at the front, over at the back
    half, nb, na = min(c.get("half", line[-1, 0]), line[-1, 0]), c["columns"], c["rows"]
    if half <= 0:
        return [], [], [], []
    points, uvs, faces = [], [], []
    for side in np.linspace(-half, half, nb + 1):
        front, back = (np.interp(abs(side), line[:, 0], line[:, k]) for k in (1, 2))
        for k in range(na + 1):
            over = front + (back - front) * k / na
            w = skull.way(side, over)
            points.append(skull.clear(skull.at(w, c["offset"]), c["offset"] * .7))
    u0, u1 = strip
    n = na + 1
    for i in range(nb):
        for k in range(na):
            faces.append([i * n + k, (i + 1) * n + k, (i + 1) * n + k + 1, i * n + k + 1])
            ends = [(i % c["repeat"]) / c["repeat"], (i % c["repeat"] + 1) / c["repeat"]]
            if (i // c["repeat"]) % 2:
                ends = [1 - e for e in ends]
            us = [u0 + (u1 - u0) * e for e in ends]
            vs = [1 - .004 - .992 * (k + j) / na for j in (0, 1)]
            uvs.append([(float(us[x]), float(vs[y])) for x, y in ((0, 0), (1, 0), (1, 1), (0, 1))])
    a, b, d = (points[j] for j in faces[len(faces) // 2][:3])
    if np.cross(b - a, d - a) @ skull.normal(a) < 0:
        faces, uvs = [f[::-1] for f in faces], [u[::-1] for u in uvs]
    rim = [*range(n), *range(n + na, nb * n + na + 1, n), *range(nb * n + na - 1, nb * n - 1, -1), *range((nb - 1) * n, 0, -n)]
    return points, faces, uvs, rim


def locks(band, rng):
    """The guides of a band spread into its cards: (numbers of the path, width, twist, flip, lift)."""
    guides = np.array(band["guides"], float)
    for hand in ((1, -1) if band.get("both", True) else (1,)):
        n = band["count"]
        for k in range(n):
            t = (k + .5 + rng.uniform(-.25, .25)) / n if n > 1 else .5
            at = t * (len(guides) - 1)
            i = min(int(at), len(guides) - 2) if len(guides) > 1 else 0
            g = guides[i] if len(guides) == 1 else guides[i] + (guides[i + 1] - guides[i]) * (at - i)
            j = band.get("jitter", 1.0)
            move = rng.uniform(-1, 1, 2) * 2.5 * j                       # together: a standing root must not get a path
            g = g + np.r_[move, move + rng.uniform(-1, 1, 2) * j, rng.uniform(-1, 1) * g[4] * band.get("ragged", .1)]
            g[[0, 2]] *= hand
            wide = band.get("width", 0) * rng.uniform(.85, 1.15)
            twist = (band.get("twist", 0) + rng.uniform(-.25, .25) * j) * hand
            yield g, wide, twist, bool(rng.integers(2)), band["lift"] + rng.uniform(-.012, .012) * j


def curve(points):
    """A smooth line through the points (Catmull-Rom)."""
    p = np.array(points, float)
    p = np.r_[2 * p[:1] - p[1:2], p, 2 * p[-1:] - p[-2:-1]]
    t = np.linspace(0, 1, FINE, endpoint=False)[:, None]
    parts = [.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t ** 2 + (3 * b - a - 3 * c + d) * t ** 3)
             for a, b, c, d in (p[i:i + 4] for i in range(len(p) - 3))]
    return np.r_[np.concatenate(parts), p[-2:-1]]


def spine(skull, band, hand):
    """A line drawn by hand: offsets [side, back, up], over the head, from a landmark or a skull place [side, over, out]."""
    at = band["anchor"]
    base = skull.host.landmarks[at] if isinstance(at, str) else skull.at(skull.way(at[0], at[1]), at[2])
    line = curve([(base + np.array(o) * skull.size) * [hand, 1, 1] for o in band["spine"]])
    deep = band.get("flat", band.get("squash", [1, 1, 1])[1])          # a flat lock may lie nearer
    reach = profile(band, len(line)) * deep + band.get("skin", .004)
    line = np.array([skull.clear(p, r) for p, r in zip(line, reach)])   # the whole lock stays out of the body
    for _ in range(80):                                                 # wide bends: nothing folds on their inner side
        line[1:-1] = (line[:-2] + 2 * line[1:-1] + line[2:]) / 4
    return line


def profile(band, n):
    """The radius of a lock at n places along it: the numbers of `radius` spread from root to tip."""
    r = np.atleast_1d(np.array(band.get("radius", 0), float))
    return np.interp(np.linspace(0, 1, n), np.linspace(0, 1, len(r)), r)


def along(line, at):
    """The points of a line at these lengths from its start."""
    d = np.r_[0, np.cumsum(np.linalg.norm(np.diff(line, axis=0), axis=1))]
    return np.array([np.interp(at, d, line[:, k]) for k in range(3)]).T, d[-1]


def frames(skull, line):
    """Tangent, across and outside at each point of a line that goes over or round the head."""
    T = unit(np.gradient(line, axis=0))
    across, side = [], None
    for p, t in zip(line, T):
        d = p - skull.centre
        a = np.cross(t, unit(d if d[2] > 0 else d * [1, 1, 0]))
        if side is not None:
            a = a + side * (1.2 if np.linalg.norm(a) > .25 else 8)
        side = unit(a - (a @ t) * t)
        across.append(side)
    return T, np.array(across), np.cross(np.array(across), T)


def ring(sides):
    """The outline of a round lock, starting at its inner side."""
    a = np.linspace(0, 2 * np.pi, sides, endpoint=False)
    return np.c_[np.sin(a), -np.cos(a)]


def solid(skull, line, across, up, radii, outline, strip, place, tip=True):
    """A closed lock swept along `line`: it has no holes from any side. place(k, i): where (u, t) of the strip a point is."""
    p, faces, zones, _ = swept(line, across, up, radii, outline, "tip" if tip else None)
    n = len(outline)
    where = [place(k, i) for k in range(len(line)) for i in range(n)] + ([(.5, place(len(line) - 1, 0)[1])] if tip else [])
    uv = [(float(strip[0] + (strip[1] - strip[0]) * u), float(1 - .005 - .99 * t)) for u, t in where]
    core = [line[min(i // n, len(line) - 1)] for i in range(len(where))]
    normals = [unit(unit(q - c) * .75 + skull.normal(q) * .25) for q, c in zip(p, core)]
    return list(p), faces, [[uv[i] for i in f] for f in faces], normals, zones


def around(sides, v):
    """The place of a round lock: the strip goes round it and back, so that it has no seam, and down it by v."""
    return lambda k, i: (1 - abs(2 * i / sides - 1), v[k])


def tie(skull, line, at, long, radius, strip):
    """A band wound round a lock at `at` (a share of its length); long and radius over the head."""
    total = along(line, 0)[1]
    mid = np.clip(at * total, long * skull.size / 2, total - long * skull.size / 2)
    part = along(line, mid + np.array([-.5, -.17, .17, .5]) * long * skull.size)[0]
    _, across, up = free_frames(part)
    r = np.array([.88, 1.08, 1.08, .88])[:, None] * radius * skull.size
    return solid(skull, part, across, up, np.c_[r, r], ring(8), strip, around(8, np.linspace(0, 1, 4)), tip=False)


def tube(skull, line, band, strips, rows):
    """A solid lock along a line: a plait if the band has a `pitch`, else a smooth or matted rope."""
    total = along(line, 0)[1]
    if "pitch" in band:
        rows = max(4, int(np.ceil(total / (band["pitch"] * skull.size / 2))))
    part = along(line, np.linspace(0, total, rows + 1))[0]
    T, across, up = (frames(skull, part) if "pitch" in band else free_frames(part))     # a plait shows its face outwards
    r = profile(band, rows + 1) * skull.size
    sides = band.get("sides", 6)
    if "pitch" in band:
        swing = (-1.0) ** np.arange(rows + 1)
        part = part + across * (swing * r * band.get("zigzag", .3))[:, None]
        r = r * (1 + .12 * swing)
        knots = next(s["knots"] for s in KINDS["hair"]["atlas"]["strip"] if s["name"] == band["strip"])
        v = np.minimum(np.arange(rows + 1) / 2 / knots, 1)
    else:
        v = np.linspace(0, 1, rows + 1)
    radii = np.c_[r, r * band.get("flat", 1.0)]
    return solid(skull, part, across, up, radii, ring(sides), strips[band["strip"]], around(sides, v))


def bundle(skull, line, band, strips, rng):
    """Cards round a line: a tail with volume. The `radius` of the band is how far from the line they run."""
    total = along(line, 0)[1]
    count = band["count"]
    for k in range(count):
        turn = 2 * np.pi * (k + rng.uniform(-.25, .25)) / count + band.get("turn", 0)
        end = 1 - rng.uniform(0, band.get("ragged", .25))
        fine = along(line, np.linspace(0, total * end, FINE))[0]
        _, across, up = free_frames(fine)
        out = across * np.cos(turn) + up * np.sin(turn)
        fine = fine + out * band.get("squash", [1, 1, 1]) * (profile(band, FINE) * skull.size * rng.uniform(.8, 1.2))[:, None]
        for _ in range(6):                                              # no cusp on the inner side of a bend
            fine[1:-1] = (fine[:-2] + 2 * fine[1:-1] + fine[2:]) / 4
        own = band | dict(skin=band.get("skin", .006))
        cut = resample(fine, band.get("segments", 8))
        refs = out[[np.linalg.norm(fine - q, axis=1).argmin() for q in cut]]    # outside as it is at that place of the line
        yield card(skull, cut, own, band["width"] * rng.uniform(.85, 1.15), rng.uniform(-.1, .1),
                   strips[band["strip"]], bool(rng.integers(2)), refs)


def fin(skull, band, strips):
    """A solid crest on the middle line: `overs` where it starts and ends, `height` along it, jagged and leaning back."""
    rows = band["segments"]
    t = np.linspace(0, 1, rows + 1)
    line = np.array([skull.at(skull.way(0, o), band.get("under", -.01)) for o in np.linspace(*band["overs"], rows + 1)])
    T = unit(np.gradient(line, axis=0))
    out = unit(line - skull.centre)
    tall = np.interp(t, np.linspace(0, 1, len(band["height"])), band["height"]) * skull.size
    jag = 1 - band.get("jag", .25) * (np.arange(rows + 1) % 2)
    wide = band["width"] * skull.size * np.clip(np.minimum(t, 1 - t) / .15 + .35, 0, 1)
    up = unit(out + T * band.get("lean", .4))
    across = np.repeat([[1.0, 0, 0]], rows + 1, 0)
    outline = np.array([[-1, 0], [-.7, .5], [0, 1], [.7, .5], [1, 0]], float)
    def place(k, i):
        return 1 - abs(k * band.get("repeat", .34) % 2 - 1), outline[i][1] * .84    # the frayed end of the strip stays unused
    return solid(skull, line, across, up, np.c_[wide, tall * jag], outline, strips[band["strip"]], place)


def with_zone(piece):
    return (*piece, ["card"] * len(piece[1]))


def lock(skull, band, line, strips, rows, rng):
    """A solid lock with its ties and the tuft under the last one."""
    yield tube(skull, line, band, strips, rows)
    for at, long, radius in band.get("ties", []):
        yield tie(skull, line, at, long, radius, strips["wrap"])
    if "tassel" in band:
        total = along(line, 0)[1]
        end, before = along(line, [total * .97, total * .85])[0]
        way = unit(end - before)
        tuft = curve([end + way * d * band["tassel"]["long"] * skull.size for d in (0, .5, 1)])
        yield from map(with_zone, bundle(skull, tuft, band["tassel"], strips, rng))


def pieces(skull, band, variant, strips, rng):
    """Everything one band of the .toml makes: (points, faces, uv, normals, zones) of each card or lock."""
    kind, segments = band.get("kind", "cards"), band.get("segments", variant["segments"])
    if kind == "fin":
        yield fin(skull, band, strips)
    elif "spine" in band:
        for hand in ((1, -1) if band.get("both", True) else (1,)):
            line = spine(skull, band, hand)
            if kind == "tube":
                yield from lock(skull, band, line, strips, segments, rng)
            else:
                yield from map(with_zone, bundle(skull, line, band, strips, rng))
                for at, long, radius in band.get("ties", []):
                    yield tie(skull, line, at, long, radius, strips["wrap"])
    else:
        for g, wide, twist, flip, lift in locks(band, rng):
            own = band | dict(lift=max(.004, lift))
            line = path(skull, g, own)
            if kind == "tube":
                yield from lock(skull, band, line, strips, segments, rng)
            else:
                yield with_zone(card(skull, resample(line, segments), own, wide, twist, strips[band["strip"]], flip))


def build(variant, host, table=None):
    """The hair of a variant of `table` (hair.toml, or another kind made of cards), with the atlas of hair.toml."""
    table = table or KINDS["hair"]
    skull, atlas = Skull(host, table.get("centre")), KINDS["hair"]["atlas"]
    strips = hair_strands.columns(atlas)
    folder = os.path.join(MODELS, "work", "features")
    hair_strands.make(folder, atlas)                                    # the grey one, for an engine that tints
    name = hair_strands.make(folder, atlas, variant["colour"])
    c = table["cap"] | variant.get("cap", {})
    points, faces, uvs, rim = (combed if "knot" in c else cap)(skull, c, strips[c["strip"]])
    zone = ["cap" if len(f) == 4 else "tip" for f in faces]
    normals = [skull.normal(p) for p in points]
    for n, band in enumerate(variant["band"]):
        rng = np.random.default_rng([variant["seed"], zlib.crc32(band["name"].encode()), n])
        for p, f, uv, normal, zones in pieces(skull, band, variant, strips, rng):
            base = len(points)
            points += p
            normals += normal
            faces += [[base + i for i in q] for q in f]
            uvs += uv
            zone += zones
    return Feature(np.array(points), faces, zone, root=rim, uv=uvs, middle=True, texture=f"work/features/{name}",
                   normals=np.round(np.array(normals), 4).tolist())
