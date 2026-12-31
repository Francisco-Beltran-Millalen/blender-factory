"""Draws the strand atlas of the hair cards: our own painted locks, CC0. numpy and zlib only; root at the top of the picture, tips below."""
import hashlib
import json
import os
import struct
import zlib

import numpy as np

from feature import smooth_step as smooth

VERSION = 9                     # raise it when the drawing changes, so old pictures are made again
PAD = 4                         # transparent columns at each side of a strip, so that the smaller copies of the picture do not mix them


def columns(atlas):
    """Name of a strip: its (u0, u1) in the picture, from the widths in the .toml."""
    size, total, at, out = atlas["size"], sum(s["wide"] for s in atlas["strip"]), 0, {}
    for s in atlas["strip"]:
        wide = s["wide"] / total
        out[s["name"]] = (at + PAD / size, at + wide - PAD / size)
        at += wide
    return out


def light(t, at):
    """Painted value along a lock: dark root, a band of shine, a slightly darker tip."""
    shine = .17 * np.exp(-((t - at) / .085) ** 2) + .05 * np.exp(-((t - at - .4) / .1) ** 2)
    return .58 + .24 * smooth(t / .24) + shine - .12 * smooth((t - .7) / .3)


def stroke(alpha, value, x, half, tone, live):
    """Lay one soft-edged line over the strip: x, half width and value per row."""
    px = np.arange(alpha.shape[1])[None, :] + .5
    cover = np.clip(half[:, None] - np.abs(px - x[:, None]) + .5, 0, 1) * live[:, None]
    value += cover * (tone[:, None] - value)
    alpha += cover * (1 - alpha)


def locks(rng, wide, tall, s):
    """One strip: clumps that taper to a point, each one a solid core under fine strands."""
    alpha, value = np.zeros((tall, wide)), np.full((tall, wide), .55)
    t = (np.arange(tall) + .5) / tall
    n = s["clumps"]
    step = wide / n
    order = rng.permutation(n)
    px = np.arange(wide)[None, :] + .5
    for k in order:
        home = (k + .5) * step + rng.uniform(-.12, .12) * step
        long = rng.uniform(s.get("short", .78), 1.0) if k != order[-1] else 1.0
        wave, phase = rng.uniform(.04, .14) * step, rng.uniform(0, 6.3)
        cx = home + wave * np.sin(phase + t * rng.uniform(3.5, 6.5)) * smooth(t * 2)
        cx = cx + (wide / 2 - cx) * s["gather"] * smooth((t - .35) / .65)
        half = step * s["fill"] * (1 - np.clip((t / long - .55) / .45, 0, 1) ** 1.4 * .9)
        cx = np.clip(cx, half * .8 + 1, wide - half * .8 - 1)
        at, tone = rng.uniform(.2, .34), rng.uniform(.88, 1.1)
        live = (t <= long).astype(float)
        if s["core"] > 0:                                               # the painted body of the clump
            across = (px - cx[:, None]) / np.maximum(half[:, None], 1e-3)
            core = half * s["core"]
            cover = np.clip(core[:, None] - np.abs(px - cx[:, None]) + .5, 0, 1) * live[:, None]
            paint = (light(t, at) * tone)[:, None] * (1.03 - .3 * np.abs(across) ** 2.2 - .07 * np.clip(across, -1, 1))
            value += cover * (paint - value)
            alpha += cover * (1 - alpha)
        for _ in range(s["strands"]):
            u = rng.uniform(-1, 1)
            end = long * rng.uniform(.8, .99)
            x = cx + u * half * .97 + rng.uniform(.4, 1.6) * np.sin(rng.uniform(0, 6.3) + t * rng.uniform(5, 13))
            thick = s["thick"] * rng.uniform(.6, 1.35) * (1 - .75 * smooth((t / end - .5) / .5))
            shade = light(t, at + rng.uniform(-.035, .035)) * tone * rng.choice([.83, .92, 1.0, 1.05, 1.13]) * (1 - .18 * u * u)
            stroke(alpha, value, x, thick, shade, (t <= end).astype(float))
    ragged = rng.uniform(0, 1, wide // 3 + 1).repeat(3)[:wide]          # no straight cut at the root
    alpha *= smooth((t[:, None] - ragged[None, :] * s.get("root", .035)) / .012)
    return alpha, value


def scalp(rng, wide, tall, s):
    """A full strip with fine strands, frayed where it ends: the cap (both ends) and the solid fins (tips only)."""
    t = (np.arange(tall) + .5) / tall
    base = .6 + .2 * np.sin(np.pi * np.clip(t * 1.1, 0, 1)) ** 2 + .08 * np.exp(-((t - .36) / .07) ** 2)
    alpha, value = np.ones((tall, wide)), np.repeat(base[:, None], wide, axis=1)
    for _ in range(s["strands"]):
        x = rng.uniform(0, wide) + rng.uniform(1, 4) * np.sin(rng.uniform(0, 6.3) + t * rng.uniform(4, 9))
        mid, span = rng.uniform(0, 1), rng.uniform(.1, .35)
        thick = s["thick"] * rng.uniform(.5, 1.3) * smooth(1 - np.abs(t - mid) / span)
        stroke(alpha, value, x, thick, base * rng.choice([.72, .86, 1.1, 1.24]), (np.abs(t - mid) < span).astype(float))
    teeth = rng.uniform(0, 1, wide // 4 + 1).repeat(4)[:wide] * .6 + rng.uniform(0, .4, wide)
    for end, fray in ((t, s.get("root_fray", s["fray"])), (1 - t, s["fray"])):
        if fray > 0:
            alpha *= smooth((end[:, None] - teeth[None, :] * fray) / .02 + .5)
    return alpha, value


def chunk(rng, wide, tall, s):
    """One big solid lock, a leaf with a second shorter point beside it: the chunky locks of the references."""
    t = (np.arange(tall) + .5) / tall
    px = (np.arange(wide) + .5) / wide
    alpha, value = np.zeros((tall, wide)), np.full((tall, wide), .55)
    for centre, half, start, end in ((.68, .3, .45, s["short"]), (.43, .42, s["full"], 1.0)):
        cx = centre + (.5 - centre) * .35 * smooth((t - .4) / .6) + .03 * np.sin(t * 5 + centre * 9)
        h = half * np.clip(1 - np.clip((t - start) / (end - start), 0, 1) ** 1.6, 0, 1)
        across = (px[None, :] - cx[:, None]) / np.maximum(h[:, None], 1e-3)
        cover = np.clip((h[:, None] - np.abs(px[None, :] - cx[:, None])) * wide + .5, 0, 1) * (t <= end)[:, None]
        paint = light(t, .28)[:, None] * (1.05 - .28 * np.abs(across) ** 2 - .08 * np.clip(across, -1, 1))
        value += cover * (paint - value)
        alpha += cover * (1 - alpha)
    for _ in range(s["strands"]):
        x = rng.uniform(.05, .95) * wide + rng.uniform(1, 3) * np.sin(rng.uniform(0, 6.3) + t * rng.uniform(3, 7))
        x = x + (wide * .46 - x) * .6 * smooth((t - .5) / .5)
        mid, span = rng.uniform(.1, .8), rng.uniform(.12, .35)
        thick = s["thick"] * rng.uniform(.5, 1.3) * smooth(1 - np.abs(t - mid) / span)
        over = alpha.copy()
        stroke(over, value, x, thick, light(t, .28) * rng.choice([.74, .86, 1.12, 1.25]), (np.abs(t - mid) < span) * alpha.max(1))
    ragged = rng.uniform(0, 1, wide // 3 + 1).repeat(3)[:wide]
    alpha *= smooth((t[:, None] - ragged[None, :] * .03) / .012)
    return alpha, value


def braid(rng, wide, tall, s):
    """A plait seen from the front: lumps that cross from each edge to the middle, the two sides half a step apart."""
    x, y = (np.arange(wide) + .5) / wide, (np.arange(tall) + .5) / tall * s["knots"]
    d, right = np.abs(x - .5)[None, :] * 2, (x > .5)[None, :]
    q = (y[:, None] - d * .75 + .5 * right) % 1
    value = .36 + .5 * np.sin(np.pi * q) ** .55 - .12 * d ** 3 - .12 * np.exp(-(d / .09) ** 2)
    value += .11 * np.exp(-((q - .36) / .1) ** 2) * (1 - d)
    value += .045 * np.sin(2 * np.pi * (d * 3.2 - q * 1.3)) + .025 * np.sin(2 * np.pi * (d * 8.0 - q * 2.9))
    return np.ones((tall, wide)), value


def dread(rng, wide, tall, s):
    """A matted rope: rough dabs, short hairs and creases round it."""
    t = (np.arange(tall) + .5) / tall
    value = np.repeat((.55 + .24 * smooth(t / .4) + .08 * smooth((t - .7) / .3))[:, None], wide, axis=1)
    alpha = np.ones((tall, wide))
    for _ in range(s["strands"]):
        mid, span, tone = rng.uniform(0, 1), rng.uniform(.008, .03), rng.choice([.72, .84, 1.14, 1.26])
        x = rng.uniform(0, wide) + rng.uniform(-30, 30) * (t - mid) * wide / 80
        thick = s["thick"] * rng.uniform(.6, 1.5) * np.clip(1 - np.abs(t - mid) / span, 0, 1)
        stroke(alpha, value, x, thick, np.full(tall, tone * .7), (np.abs(t - mid) < span).astype(float))
    for k in range(int(1 / s["crease"])):
        at = (k + rng.uniform(.2, .8)) * s["crease"]
        value *= 1 - .22 * np.exp(-((t[:, None] - at - .004 * np.sin(np.arange(wide) / wide * 9 + k)) / .004) ** 2)
    return alpha, value


def wrap(rng, wide, tall, s):
    """A band wound round a tail or a plait: slanted turns with a dark edge between them."""
    x, y = (np.arange(wide) + .5) / wide, (np.arange(tall) + .5) / tall * s["turns"]
    q = (y[:, None] + x[None, :] * .8) % 1
    return np.ones((tall, wide)), .42 + .42 * np.sin(np.pi * q) ** .5 + .06 * np.exp(-((q - .35) / .12) ** 2)


def bleed(value, alpha):
    """Carry the colour of the painted pixels under the clear ones, so that no dark or light rim shows."""
    known = alpha > .35
    out = np.where(known, value, 0.0)
    for _ in range(12):
        total, n = np.zeros_like(out), np.zeros_like(out)
        for axis, way in ((0, 1), (0, -1), (1, 1), (1, -1)):
            total += np.roll(out * known, way, axis)
            n += np.roll(known.astype(float), way, axis)
        new = ~known & (n > 0)
        out[new] = total[new] / n[new]
        known |= new
    out[~known] = out[known].mean()
    return out


def draw(atlas):
    """The whole atlas in grey: (alpha, value), size x size."""
    size = atlas["size"]
    alpha, value = np.zeros((size, size)), np.full((size, size), .6)
    edges = columns(atlas)
    for n, s in enumerate(atlas["strip"]):
        u0, u1 = edges[s["name"]]
        a, b = round(u0 * size), round(u1 * size)
        rng = np.random.default_rng([atlas["seed"], n])
        al, va = {f.__name__: f for f in (locks, scalp, chunk, braid, dread, wrap)}[s["kind"]](rng, b - a, size, s)
        alpha[:, a:b], value[:, a - PAD:b + PAD] = al, np.pad(bleed(va, al), ((0, 0), (PAD, PAD)), mode="edge")
    return alpha, value


def png(path, rgba, note):
    """Write an 8-bit RGBA picture, with the settings it was made from inside it."""
    tall, wide, _ = rgba.shape

    def chunk(name, data):
        return struct.pack(">I", len(data)) + name + data + struct.pack(">I", zlib.crc32(name + data))

    rows = np.concatenate([np.zeros((tall, 1), np.uint8), rgba.reshape(tall, -1)], axis=1).tobytes()
    with open(path, "wb") as f:
        head = struct.pack(">IIBBBBB", wide, tall, 8, 6, 0, 0, 0)
        f.write(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", head) + chunk(b"tEXt", b"made\x00" + note)
                + chunk(b"IDAT", zlib.compress(rows, 6)) + chunk(b"IEND", b""))


def stale(path, note):
    """Whether the picture is missing or was made from other settings."""
    if not os.path.exists(path):
        return True
    with open(path, "rb") as f:
        return b"made\x00" + note not in f.read(400)


def make(folder, atlas, colour=None):
    """hair_atlas.png (grey) or hair_atlas_<colour>.png in folder, drawn only when missing or changed. Gives the file name."""
    name = "hair_atlas.png" if colour is None else f"hair_atlas_{colour.lstrip('#')}.png"
    note = hashlib.sha1(json.dumps([VERSION, atlas, colour], sort_keys=True).encode()).hexdigest().encode()
    path = os.path.join(folder, name)
    if stale(path, note):
        os.makedirs(folder, exist_ok=True)
        alpha, value = draw(atlas)
        if colour is None:
            rgb = np.repeat(value[..., None], 3, axis=2)
        else:                                                           # tint: cool in the dark, warm in the shine
            base = np.array([int(colour.lstrip("#")[i:i + 2], 16) for i in (0, 2, 4)]) / 255
            v = value[..., None]
            rgb = base * v / .8
            rgb = rgb * (1 + np.array([-.06, -.02, .08]) * smooth((.75 - v) / .35))
            rgb += smooth((v - .84) / .3) * atlas["shine"] * (np.array([1.0, .9, .72]) - rgb)
            for s in atlas["strip"]:                                    # a strip of its own colour: the leather of the ties
                if "colour" in s:
                    a, b = (round(u * atlas["size"]) for u in columns(atlas)[s["name"]])
                    own = np.array([int(s["colour"].lstrip("#")[i:i + 2], 16) for i in (0, 2, 4)]) / 255
                    rgb[:, a - PAD:b + PAD] = own * v[:, a - PAD:b + PAD] / .7
        png(path, (np.clip(np.dstack([rgb, alpha]), 0, 1) * 255 + .5).astype(np.uint8), note)
    return name
