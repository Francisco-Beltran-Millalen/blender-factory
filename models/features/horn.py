"""Horns: a faceted tube that follows a list of directions, root under the skin, the rest kept off the skull. Tusks use `grow` too."""
import numpy as np
from mathutils import Vector

from feature import Feature, frames, smooth_step, swept

NEAR = .06                      # head heights: further from the skin nothing is pushed
STEPS = 240                     # points of the fine line that the rings are picked from


def head(host):
    """Height of the head, the unit of every size, and the point inside the skull that roots are aimed from."""
    mark = host.landmarks
    centre = np.array([0, (mark["low forehead"][1] + mark["back"][1]) / 2, mark["brow"][2]])
    return mark["crown"][2] - mark["chin"][2], centre


def on_skull(at, host):
    """A place of the skin and its normal: a landmark, or [degrees round from the front, degrees up] seen from inside the skull."""
    if isinstance(at, str):
        return host.skin(host.landmarks[at])[:2]
    round_, up = np.radians(at)
    way = Vector((np.sin(round_) * np.cos(up), -np.cos(round_) * np.cos(up), np.sin(up)))
    hit = host.tree.ray_cast(Vector(head(host)[1]), way)
    return np.array(hit[0]), np.array(hit[1])


def direction(path, t):
    """Smooth direction at t (0 to 1) through the directions of `path`, evenly spaced."""
    d = np.array(path, float)
    d /= np.linalg.norm(d, axis=1, keepdims=True)
    if len(d) == 1:
        return d[0]
    d = np.r_[[2 * d[0] - d[1]], d, [2 * d[-1] - d[-2]]]
    k = min(int(t * (len(d) - 3)), len(d) - 4)
    f = t * (len(d) - 3) - k
    a, b, c, e = d[k:k + 4]
    v = .5 * (2 * b + (c - a) * f + (2 * a - 5 * b + 4 * c - e) * f ** 2 + (3 * b - a - 3 * c + e) * f ** 3)
    return v / np.linalg.norm(v)


def off_skin(line, s, sink, radii, host, clear, middle):
    """Past its root the tube never goes back into the skin: its axis stays `clear` radii away, with a soft push."""
    near = [host.skin(p) for p in line]
    ahead = np.gradient(line, axis=0)
    ahead /= np.linalg.norm(ahead, axis=1, keepdims=True)
    # a far point may lie behind the plane of the nearest face, a long nose for one, and still be out of the skin
    touch = NEAR * head(host)[0]
    push = np.array([n * max(0., clear * r - h) * (np.linalg.norm(p - q) < max(touch, clear * r)) for p, (q, n, h), r in zip(line, near, radii)])
    push -= (push * ahead).sum(1)[:, None] * ahead          # sideways only, or the line doubles back on itself
    size = np.linalg.norm(push, axis=1)
    window = STEPS // 10
    soft = np.array([push[max(0, i - window):i + window + 1].mean(0) for i in range(len(line))])
    wanted = np.array([size[max(0, i - window):i + window + 1].max() for i in range(len(line))])
    soft *= (wanted / np.maximum(np.linalg.norm(soft, axis=1), 1e-9))[:, None]
    line = line + soft * smooth_step((s - sink - radii[0]) / (2 * radii[0]))[:, None]      # nothing moves at the root
    if middle:
        line[:, 0] = 0
    return line


def grow(variant, host, start, normal=None, middle=False):
    """The tube of a variant from a point of the body; with `normal`, it leaves the skin square. Variant lengths are head heights."""
    unit = head(host)[0]
    sink, length, radius = (variant[k] * unit for k in ("sink", "length", "radius"))
    total = sink + length
    s = np.linspace(0, total, STEPS + 1)
    u = np.clip((s - sink) / length, 0, 1)
    curl = variant.get("curl", 1.)
    ways = np.array([direction(variant["path"], t ** curl) for t in (u[1:] + u[:-1]) / 2])
    if normal is not None:              # the seat: square to the skin, then into the path
        if middle:
            normal = normal * [0, 1, 1] / np.linalg.norm(normal[1:])
        k = smooth_step(((s[1:] + s[:-1]) / 2 - sink) / (variant.get("bend", 2.) * radius))[:, None]
        ways = normal * (1 - k) + ways * k
        ways /= np.linalg.norm(ways, axis=1, keepdims=True)
    line = np.r_[[start], start + np.cumsum(ways * total / STEPS, axis=0)] - ways[0] * sink

    a, b = variant.get("taper", (1.5, 1.))
    tip = variant.get("tip", .14)
    radii = radius * (tip + (1 - tip) * (1 - u ** a) ** b)
    line = off_skin(line, s, sink, radii, host, variant.get("clear", .8), middle)

    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(line, axis=0), axis=1))]
    tangent, across, up = frames(line)
    turn = np.r_[0, np.cumsum(np.arccos(np.clip((tangent[1:] * tangent[:-1]).sum(1), -1, 1)))]

    # rings: one under the skin, one where it comes out, the rest where the line is long or bends
    first = min(sink + .3 * radius, total * .3)
    weight = .5 * s / s[-1] + .5 * turn / max(turn[-1], 1e-6)
    low = np.interp(first, s, weight)
    steps, step = variant.get("ridges", (0, 0.))
    if steps:                           # a ridge is a segment that begins wide, narrows and drops to the next
        edge = np.linspace(low, weight[-1], steps + 1)
        gap = (edge[1] - edge[0]) * .16
        at = [s[0]] + [np.interp(w, weight, s) for k in range(steps) for w in (edge[k], edge[k + 1] - gap * (k < steps - 1))]
        fade = step * (1 - .75 * np.arange(steps) / steps)        # the ridges die out towards the tip
        scale = [1 + fade[0]] + [v for f in fade for v in (1 + f, 1 - f)]
        scale[-1] = 1.
    else:
        at = [s[0], *np.interp(np.linspace(low, weight[-1], variant["rings"] - 1), weight, s)]
        scale = [1.] * len(at)
    r = np.interp(at, s, radii) * scale
    r[:2] *= 1 + variant.get("collar", 0.)

    def along(v):
        return np.array([np.interp(at, s, v[:, i]) for i in range(3)]).T

    centres, t, x, y = along(line), along(tangent), along(across), along(up)
    t /= np.linalg.norm(t, axis=1, keepdims=True)
    # the first axis of the section looks to the front of the head, then `roll` and `twist` turn it
    want = np.array([0, -1, 0] if abs(tangent[0][1]) < .8 else [0, 0, 1])
    base = np.arctan2(want @ up[0], want @ across[0])
    turned = base + np.radians(variant.get("roll", 0) + variant.get("twist", 0) * np.interp(at, s, s / s[-1]))
    x, y = (x.T * np.cos(turned) + y.T * np.sin(turned)).T, (y.T * np.cos(turned) - x.T * np.sin(turned)).T

    n = variant["sides"]
    ring = np.linspace(0, 2 * np.pi, n, endpoint=False)
    outline = np.c_[np.cos(ring), np.sin(ring)]
    outline[0] *= 1 + variant.get("crest", 0.)
    thick = np.r_[variant.get("oval", (1., 1.))]
    p, faces, zone, root = swept(centres, x, y, r[:, None] * thick, outline)

    end, last = t[-1], r[-1]
    jag = variant.get("broken", 0.)
    if jag:                             # a broken end: uneven rim, hollow middle
        rim = slice(len(p) - 1 - n, len(p) - 1)
        p[rim] += end * last * jag * np.array([1., -.3, .5, -.5, .8, -.6, .2, -.2, .7, -.4][:n])[:, None]
        p[-1] = centres[-1] - end * last * jag * .4
    else:
        p[-1] = centres[-1] + end * last * variant.get("point", 2.5)
    margin = .02 * unit
    for i in root:                      # V3: the open edge lies under the skin
        _, normal, height = host.skin(p[i])
        if height > -margin:
            p[i] -= normal * (height + margin)
    if middle:
        p[np.abs(p[:, 0]) < 1e-9, 0] = 0
    return Feature(p, faces, zone, root, middle=middle)


def build(variant, host):
    return grow(variant, host, *on_skull(variant["at"], host), variant.get("middle", False))
