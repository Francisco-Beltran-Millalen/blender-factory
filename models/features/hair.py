"""Hair cards: a cap that follows the skull, and layers of curved strips that leave it and hang. Numbers in hair.toml.

A place on the skull is (side, over), degrees seen from a point inside the head: side from the middle plane (+ left), over from
the face (0) across the top (90) to the back (180) and down to the nape (210). Lengths are over the height of the head, crown to chin."""
import os
import zlib

import numpy as np
from mathutils import Vector

import hair_strands
from feature import KINDS, MODELS, Feature, smooth_step

FINE = 32                       # steps of a path before it is cut into the segments of a card
DOWN = np.array([0.0, 0.0, -1.0])


def unit(v):
    """v over its length."""
    return v / (np.linalg.norm(v, axis=-1, keepdims=True) + 1e-12)


class Skull:
    """The head of a host as hair sees it: its centre, its size, and the skin along a direction from inside."""

    def __init__(self, host):
        m = host.landmarks
        self.host, self.size = host, m["crown"][2] - m["chin"][2]
        self.centre = np.array([0, (m["forehead"][1] + m["back"][1]) / 2, host.ring("ear")[:, 2].mean()])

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


def card(skull, line, band, wide, twist, strip, flip):
    """Points (rows of 3), faces, uv and normals of one card along `line`: two quads across, its middle raised, narrow at the tip."""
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
    if np.cross(b - a, c - a) @ skull.normal((a + b + c) / 3) < 0:      # fronts look away from the head
        faces = [f[::-1] for f in faces]
    normals = []                                                        # mostly of the mass, a little of the card
    for p, up in zip(points, ups):
        proxy = skull.normal(p)
        normals.append(unit(proxy * .8 + up * (.2 if up @ proxy > 0 else -.2)))
    return points, faces, uvs, normals


def cap(skull, c, strip):
    """A grid cast onto the skull, from the hairline at the face to the hairline at the nape, pushed out a little."""
    line = np.array(c["hairline"], float)                               # side, over at the front, over at the back
    half, nb, na = line[-1, 0], c["columns"], c["rows"]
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
            wide = band["width"] * rng.uniform(.85, 1.15)
            twist = (band.get("twist", 0) + rng.uniform(-.25, .25) * j) * hand
            yield g, wide, twist, bool(rng.integers(2)), band["lift"] + rng.uniform(-.012, .012) * j


def build(variant, host):
    skull, atlas = Skull(host), KINDS["hair"]["atlas"]
    strips = hair_strands.columns(atlas)
    folder = os.path.join(MODELS, "work", "features")
    hair_strands.make(folder, atlas)                                    # the grey one, for an engine that tints
    name = hair_strands.make(folder, atlas, variant["colour"])
    c = KINDS["hair"]["cap"] | variant.get("cap", {})
    points, faces, uvs, rim = cap(skull, c, strips[c["strip"]])
    zone = ["cap"] * len(faces)
    normals = [skull.normal(p) for p in points]
    for n, band in enumerate(variant["band"]):
        rng = np.random.default_rng([variant["seed"], zlib.crc32(band["name"].encode()), n])
        for g, wide, twist, flip, lift in locks(band, rng):
            own = band | dict(lift=max(.01, lift))
            line = resample(path(skull, g, own), band.get("segments", variant["segments"]))
            p, f, uv, normal = card(skull, line, own, wide, twist, strips[band["strip"]], flip)
            base = len(points)
            points += p
            normals += normal
            faces += [[base + i for i in q] for q in f]
            uvs += [[uv[i] for i in q] for q in f]
            zone += ["card"] * len(f)
    return Feature(np.array(points), faces, zone, root=rim, uv=uvs, middle=True, texture=f"work/features/{name}",
                   normals=np.round(np.array(normals), 4).tolist())
