"""Compose stage: smart materials over the maps, layer by layer, in texture space.   python stages/compose.py <recipe> [painted|pbr]

Order: painted light on the material's ramp -> `under` layers -> brush strokes -> `over` layers -> marks -> hand paint.
"""
import os
import sys
import time

import numpy as np
from PIL import Image
from scipy import ndimage as nd

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "lib"))
import colour as K
import common as C
import noise as N
import paint_layers

PROFILES = {"painted": 1.0, "pbr": 0.55}      # how much of the painted light stays in the colour
MIDDLE = 0.62


def smooth(x, a, b):
    if a == b:
        return (x >= a).astype(np.float32)
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


class Zone:
    """The texels of one material on one object, and the generators that can read them."""

    def __init__(self, m, ix, mat, r, top):
        self.m, self.ix, self.mat, self.r, self.top = m, ix, mat, r, top
        self.k = r.get("scale", 1.0)
        self.memo = {}

    def __getitem__(self, name):
        if name not in self.memo:
            self.memo[name] = self.m[name][self.ix]
        return self.memo[name]

    def place(self):
        """Mirrored parts carry the left side's texels: noise repeats itself across the middle so that both sides meet."""
        return np.abs(self["pos"]) * (1, 0, 0) + self["pos"] * (0, 1, 1)

    def light(self, amount):
        cfg = self.r["light"]
        n, w = self["nrm"], self["broad"]
        e = self.mat.get("relief", 1.0) * cfg.get("relief", 1.2)
        n = n + e * (n - w)
        n = n / np.linalg.norm(n, axis=1, keepdims=True)
        d = np.array(cfg["dir"], np.float32)
        d /= np.linalg.norm(d)
        if self.mat.get("shine") == "metal":                     # sky, dark horizon, bounce: metal is painted by what it mirrors
            t = np.interp(n[:, 2] * 0.8 - n[:, 1] * 0.35, (-1, -0.45, -0.15, 0.05, 0.35, 0.6, 1), (0.42, 0.30, 0.05, 0.22, 0.62, 1.0, 0.72))
        else:
            t = 0.62 * np.clip((n @ d) * 0.5 + 0.5, 0, 1) ** 1.35 + 0.38 * (n[:, 2] * 0.5 + 0.5)
        lit = t
        o = cfg.get("occlusion", 0.75) * self.mat.get("occlusion", 1.0)
        if "ease" in self.mat:                                   # where the shade is let off, without a border
            o = o * (1 - np.clip(self.gen(self.mat["ease"]), 0, 1))
        dark = lambda x, k: 1 - k * (1 - np.clip(x, 0, 1))
        t = t * dark(self["ao"], o * 0.75) * dark(self["form"], o * 0.6)
        if "contact" in self.m and self.r["sets"][self.m["set"]].get("contact", True):
            t = t * dark(np.minimum(self["contact"] / np.maximum(self["ao"], 0.15), 1), o * 0.55)
        t = smooth(t, 0.08, cfg.get("white", 0.86)) * 0.75 + np.clip(t / cfg.get("white", 0.86), 0, 1) * 0.25
        g = cfg.get("gradient", 0.25)
        fall = 1 - g * (1 - self.height())
        t = t * fall
        self.steps = {"2_occlusion": np.clip(self["ao"], 0, 1) * np.clip(self["form"], 0, 1), "3_top_light": np.clip(lit, 0, 1), "4_gradient": np.broadcast_to(fall, t.shape)}
        steps = self.mat.get("steps", cfg.get("steps", 5))
        if steps:                                                # a few values with soft borders, as a brush lays them
            x = t * steps + 0.35 * (N.value(self.place() * 18 / self.k, 5) - 0.5)
            f = np.floor(x)
            t = (1 - cfg.get("banding", 0.55)) * t + cfg.get("banding", 0.55) * np.clip((f + smooth(x - f, 0.25, 0.75)) / steps, 0, 1)
        self.t = np.clip(MIDDLE + (t - MIDDLE) * amount, 0, 1).astype(np.float32)
        return self.t

    def height(self):
        return np.clip(self["pos"][:, 2] / self.top, 0, 1)

    def gen(self, g):
        """One generator. `from` and `to` map its value to 0..1."""
        k = g["gen"]
        p = self.place()
        if k == "edge":
            x = (1 - np.clip(self["edge"], 0, 1)) * smooth(self["cavity"], 0.72, 0.95)
        elif k == "noise":
            s = np.array(g.get("stretch", (1, 1, 1)), np.float32) * g.get("scale", 10.0) / self.k
            x = N.fractal(p * s, g.get("octaves", 3), g.get("seed", 0) + self.r.get("seed", 0))
        elif k == "fibre":
            x = self.m["fibre"](self.ix, g.get("width", 0.004) * self.k, g.get("length", 0.06) * self.k, g.get("seed", 0))
        elif k in ("hem", "border", "convex", "ao", "form", "cavity", "contact", "thickness"):
            x = self[k] / (self.k if k in ("hem", "border") else 1)
        elif k == "stitch":
            a = self[g.get("on", "border") + "_along"] / self.k / g.get("step", 0.012)
            d = self[g.get("on", "border")] / self.k
            x = smooth(np.abs(d - g.get("at", 0.008)), g.get("width", 0.0016), g.get("width", 0.0016) * 0.45) * smooth(np.abs(a % 1 - 0.5), 0.36, 0.28)
        elif k == "up":
            x = self["nrm"][:, 2]
        elif k == "front":
            x = -self["nrm"][:, 1]
        elif k == "light":
            x = self.t
        elif k == "height":
            x = self.height()
        elif k == "radial":
            c = g.get("centre", (0, 0))
            x = np.hypot(self["local"][:, 0] - c[0], self["local"][:, 2] - c[1])
        elif k == "local":
            x = self["local"][:, "xyz".index(g["axis"])]
        else:
            raise KeyError(f"no generator {k}")
        if "from" in g:
            x = smooth(x, g["from"], g["to"])
        for q in g.get("times", []):
            x = x * self.gen(q)
        return x * g.get("amount", 1.0)


class Fibre:
    """Strands: noise drawn out along the way the hair lies (line integral convolution). Values are spread evenly over 0..1."""

    def __init__(self, m):
        self.m, self.memo = m, {}
        on = m["on"]
        self.yx = np.argwhere(on).astype(np.float32)
        self.flow, self.chart = np.zeros(on.shape + (2,), np.float32), np.full(on.shape, -1, np.int32)
        self.flow[on], self.chart[on] = m["flow"], m["chart"]
        self.scale = float(np.median(m["density"][m["chart"]]))

    def __call__(self, ix, width, length, seed):
        key = (int(ix[0]), len(ix), round(width, 5), round(length, 4), seed)
        if key in self.memo:
            return self.memo[key]
        h, w = self.chart.shape
        noise = nd.gaussian_filter(np.random.default_rng(seed).normal(size=(h, w)).astype(np.float32), max(0.6, width * self.scale / 2.4))
        own = self.m["chart"][ix]
        total, count = np.zeros(len(own), np.float32), np.zeros(len(own), np.float32)
        steps = max(4, int(length * self.scale / 2 / 2))
        for way in (1, -1):
            p = self.yx[ix]
            live = np.ones(len(p), bool)
            for _ in range(steps):
                i = np.clip(p.round().astype(np.int32), 0, (h - 1, w - 1))
                live &= self.chart[i[:, 0], i[:, 1]] == own
                total += noise[i[:, 0], i[:, 1]] * live
                count += live
                p += way * 2 * self.flow[i[:, 0], i[:, 1]][:, ::-1]
        x = total / np.maximum(count, 1) * np.sqrt(np.maximum(count, 1))      # short strands keep their contrast
        y0, x0 = self.yx[ix].min(0).astype(int)
        at = tuple((self.yx[ix] - (y0, x0)).astype(int).T)
        full = np.zeros((at[0].max() + 1, at[1].max() + 1), np.float32)
        w_ = full.copy()
        full[at], w_[at] = x, 1
        x = (nd.gaussian_filter(full, 0.9) / np.maximum(nd.gaussian_filter(w_, 0.9), 1e-3))[at]
        order = np.sort(x[::max(1, len(x) // 4000)])
        self.memo[key] = np.interp(x, order, np.linspace(0, 1, len(order))).astype(np.float32)
        return self.memo[key]


def paint(z, stops, col, layer, chan):
    a = layer.get("opacity", 1.0) * (z.gen(layer["mask"]) if "mask" in layer else np.ones(len(col), np.float32))
    a = np.clip(a, 0, 1).astype(np.float32)[:, None]
    c = layer.get("color")
    if c is not None:
        how, *val = c.split()
        if how.startswith("#"):
            to = K.lab(K.parse(how))[None]
            if layer.get("blend") == "tint":                      # takes hue and saturation, keeps the painted value
                to = np.concatenate([col[:, :1], np.broadcast_to(to[:, 1:], (len(col), 2))], 1)
        elif how in ("shadow", "base", "light"):
            to = stops[{"shadow": 0, "base": 2, "light": 3}[how]][None]
        elif how == "deep":
            to = stops[0][None] * (0.55, 0.8, 0.8)
            to[:, 0] = np.maximum(to[:, 0], 0.15)                 # never black
        elif how == "lighten":
            to = col + np.array([float(val[0]), 0, 0])
        elif how == "darken":
            to = col * (1 - float(val[0]), 1 - float(val[0]) * 0.5, 1 - float(val[0]) * 0.5)
        elif how == "saturate":
            to = col * (1, float(val[0]), float(val[0]))
        else:
            raise KeyError(c)
        col = col * (1 - a) + np.asarray(to, np.float32) * a
    for k in ("roughness", "metallic", "emission"):
        if k in layer:
            chan[k] = chan[k] * (1 - a[:, 0]) + layer[k] * a[:, 0]
    if "height" in layer:
        chan["height"] = chan["height"] + layer["height"] * z.k * a[:, 0]
    return col


def strokes(img, chart, amount, size, seed, on):
    """Lays brush strokes that follow the forms: each takes the colour under its middle and covers what is around it."""
    rng = np.random.default_rng(seed)
    out = img.copy()
    grey = nd.gaussian_filter(np.where(on, img[..., 0], 0), 3) / np.maximum(nd.gaussian_filter(on.astype(np.float32), 3), 1e-3)
    gx, gy = nd.sobel(grey, 1), nd.sobel(grey, 0)
    jxx, jyy, jxy = (nd.gaussian_filter(a, 10) for a in (gx * gx, gy * gy, gx * gy))
    angle = 0.5 * np.arctan2(2 * jxy, jxx - jyy) + np.pi / 2      # along the form, across the change of value
    h, w = chart.shape
    for r, cover in ((size, 0.9), (size * 0.5, 0.7)):
        step = max(2, int(r * 0.8))
        yy, xx = np.mgrid[0:h:step, 0:w:step]
        at = np.stack([yy.ravel(), xx.ravel()], 1) + rng.integers(0, step, (yy.size, 2))
        at = np.minimum(at, (h - 1, w - 1))
        at = at[on[at[:, 0], at[:, 1]] & (amount[at[:, 0], at[:, 1]] > 0)]
        at = at[rng.permutation(len(at))]
        tips = []
        L = int(r * 1.9) + 1
        gy2, gx2 = np.mgrid[-L:L + 1, -L:L + 1].astype(np.float32)
        for q in range(24):
            a = q * np.pi / 24
            u, v = gx2 * np.cos(a) + gy2 * np.sin(a), -gx2 * np.sin(a) + gy2 * np.cos(a)
            hair = np.interp(v.ravel(), np.linspace(-r, r, 9), np.random.default_rng(q).uniform(0.55, 1, 9)).reshape(v.shape)
            tip = np.clip((1 - np.maximum((u / (r * 1.8)) ** 4, 0) - (v / (r * 0.62)) ** 4) * 2.2, 0, 1) * hair
            tips.append(tip.astype(np.float32))
        turn = ((angle[at[:, 0], at[:, 1]] + rng.normal(0, 0.22, len(at))) / np.pi * 24).round().astype(int) % 24
        tone = rng.normal(0, 1, len(at)).astype(np.float32)
        for (y, x), q, e in zip(at, turn, tone):
            y0, y1, x0, x1 = max(y - L, 0), min(y + L + 1, h), max(x - L, 0), min(x + L + 1, w)
            tip = tips[q][y0 - y + L:y1 - y + L, x0 - x + L:x1 - x + L]
            a = (tip * cover * (chart[y0:y1, x0:x1] == chart[y, x]))[..., None]
            c = img[y, x] * (1, 1, 1)
            c[0] += e * 0.016 * amount[y, x]
            out[y0:y1, x0:x1] += (c - out[y0:y1, x0:x1]) * a
    k = np.clip(amount, 0, 1)[..., None]
    return img * (1 - k) + out * k


def marks(m, r, lab, size_top):
    """Strokes given as lines in space: the hand's touches that belong to one model."""
    pos, names = m["pos"], m["names"]
    for q in r.get("marks", []):
        ok = np.zeros(len(names), bool)
        for i, n in enumerate(names):
            ok[i] = C.match(n, q["on"]) or C.match(n.split(":")[1], q["on"])
        ix = np.flatnonzero(ok[m["cell"]])
        if not len(ix):
            continue
        p = pos[ix].astype(np.float32)
        if q.get("mirror", True):
            p = np.abs(p) * (1, 0, 0) + p * (0, 1, 1)
        pts = np.array(q["points"], np.float32)
        d = np.full(len(p), 9.0, np.float32)
        wide = np.array(q["width"] if isinstance(q["width"], list) else [q["width"]] * len(pts), np.float32)
        for i in range(max(1, len(pts) - 1)):
            a, b = pts[i], pts[min(i + 1, len(pts) - 1)]
            e = b - a
            t = np.clip((p - a) @ e / max(float(e @ e), 1e-9), 0, 1)
            d = np.minimum(d, np.linalg.norm(p - a - t[:, None] * e, axis=1) / (wide[i] + (wide[min(i + 1, len(wide) - 1)] - wide[i]) * t))
        a = (smooth(d, 1.0, q.get("hard", 0.2)) * q.get("opacity", 1.0))[:, None].astype(np.float32)
        how, *val = q["color"].split()
        c = lab[ix]
        if how == "darken":
            to = c * (1 - float(val[0]), 1, 1)
        elif how == "lighten":
            to = c + np.array([float(val[0]), 0, 0], np.float32)
        else:
            to = K.lab(K.parse(how))[None]
            if q.get("blend") == "tint":
                to = np.concatenate([c[:, :1], np.broadcast_to(to[:, 1:], (len(c), 2))], 1)
        lab[ix] = c * (1 - a) + to * a
    return lab


def spread(img, on):
    _, (iy, ix) = nd.distance_transform_edt(~on, return_indices=True)
    return img[iy, ix]


def normal_map(h, on, density, rounding):
    """Slope of the painted height, bent onto the rounded edges (reoriented normal mapping). +Y up."""
    h = spread(h, on)
    gy, gx = np.gradient(nd.gaussian_filter(h, 0.7))
    k = spread(density, on)
    d = np.stack([-gx * k, -gy * k, np.ones_like(h)], -1)
    d /= np.linalg.norm(d, axis=-1, keepdims=True)
    b = spread(rounding, on) * 2 - 1
    b[..., 2] = np.maximum(b[..., 2], 0.25)                      # a thin blade's bevel may look backwards
    b /= np.maximum(np.linalg.norm(b, axis=-1, keepdims=True), 1e-6)
    t, u = b + (0, 0, 1), d * (-1, -1, 1)
    n = t * ((t * u).sum(-1, keepdims=True) / np.maximum(t[..., 2:], 1e-3)) - u
    n[..., 2] = np.maximum(n[..., 2], 0.05)
    return (n / np.linalg.norm(n, axis=-1, keepdims=True)) * 0.5 + 0.5


def save(path, img):
    a = (np.clip(img[::-1], 0, 1) * 255 + 0.5).astype(np.uint8)
    Image.fromarray(a).save(path)


def maps(r, s):
    m = dict(np.load(C.work(r["name"], "maps", s + "_maps.npz")))
    m["set"] = s
    m["fibre"] = Fibre(m)
    return m


def compose(r, s, profile, m, tell=False):
    """tell: also saves the picture as it stands after every step of the method."""
    out = C.folder("out", r["name"])
    seen = {}

    def note(step, ix, value):
        if tell:
            seen.setdefault(step, np.zeros((n, 3), np.float32))[ix] = value if value.ndim == 2 else value[:, None]
    on, size = m["on"], m["on"].shape[0]
    n = on.sum()
    cells = m["object"].astype(int) * len(m["zones"]) + m["zone"]
    ids, m["cell"] = np.unique(cells, return_inverse=True)
    m["names"] = [f"{str(m['objects'][i // len(m['zones'])]).removeprefix(r.get('prefix', ''))}:{str(m['zones'][i % len(m['zones'])])}" for i in ids]
    library = {**C.materials(), **r.get("materials", {})}
    lab = np.zeros((n, 3), np.float32)
    ch = {k: np.zeros(n, np.float32) for k in ("roughness", "metallic", "emission", "height", "brush")}
    todo, top = [], r.get("height") or float(m["pos"][:, 2].max())
    for i, name in enumerate(m["names"]):
        cfg = next((v for p, v in r["zones"].items() if C.match(name, [p]) or C.match(name.split(":")[1], [p])), None)
        assert cfg, f"{name} has no material in the recipe"
        mat = {**library[cfg["use"]], **{k: v for k, v in cfg.items() if k not in ("use", "layers")}}
        mat["layers"] = library[cfg["use"]].get("layers", []) + cfg.get("layers", [])
        ix = np.flatnonzero(m["cell"] == i)
        z = Zone(m, ix, mat, r, top)
        stops = K.ramp(mat["color"], mat.get("shadow", {}), mat.get("light", {}))
        col = K.along(stops, z.light(PROFILES[profile] * r["light"].get("strength", 1.0)))
        if tell:
            note("1_flat", ix, np.broadcast_to(K.rgb(stops[2][None]), (len(ix), 3)))
            for k, v in z.steps.items():
                note(k, ix, v)
            note("5_underpainting", ix, z.t)
            note("6_gradient_map", ix, K.rgb(col))
        c = {k: np.full(len(ix), mat.get(k, 0.0), np.float32) for k in ch}
        for q in mat["layers"]:
            if q.get("pass") == "under" and profile in q.get("profile", PROFILES):
                col = paint(z, stops, col, q, c)
        c["brush"] = np.full(len(ix), mat.get("strokes", 0.8), np.float32) * smooth(z["inside"], 1, 7)
        lab[ix] = col
        for k in ch:
            ch[k][ix] = c[k]
        todo.append((z, stops, ix, mat))
    full = np.zeros((size, size, 3), np.float32)
    full[on] = lab
    chart = np.full((size, size), -1, np.int32)
    chart[on] = m["chart"]
    brush = np.zeros((size, size), np.float32)
    brush[on] = ch["brush"]
    full = strokes(full, chart, brush, r.get("brush", 0.011) * float(np.median(m["density"][m["chart"]])), r.get("seed", 0), on)
    lab = full[on].astype(np.float32)
    for z, stops, ix, mat in todo:
        c = {k: ch[k][ix] for k in ch}
        col = lab[ix]
        for q in mat["layers"]:
            if q.get("pass", "over") == "over" and profile in q.get("profile", PROFILES):
                col = paint(z, stops, col, q, c)
        lab[ix] = col
        for k in ch:
            ch[k][ix] = c[k]
    if tell:
        note("7_materials", slice(None), K.rgb(lab))
    lab = marks(m, r, lab, top)
    lab[:, 0] *= 1 - r["light"].get("final_gradient", 0.18) * (1 - np.clip(m["pos"][:, 2] / top, 0, 1))      # feet darker than head, once more over everything
    img = np.zeros((size, size, 3), np.float32)
    img[on] = K.rgb(lab)
    img = paint_layers.apply(img, r, s)
    if tell:
        note("8_focal", slice(None), img[on])
        note("9_grey_check", slice(None), np.clip(K.lab(img[on])[:, 0], 0, 1))
        for k, v in seen.items():
            f = np.zeros((size, size, 3), np.float32)
            f[on] = v
            save(C.work(r["name"], "steps", f"{r['name']}_{s}_{k}.png"), spread(f, on))
        return
    tag = os.path.join(out, f"{r['name']}_{s}_")
    save(tag + f"color_{profile}.png", spread(img, on))
    if profile == "pbr":
        plane = lambda x: (lambda f: (f.__setitem__(on, x), f)[1])(np.zeros((size, size) + x.shape[1:], np.float32))
        occ = np.clip(m["ao"] * 0.6 + m["form"] * 0.4, 0, 1)
        save(tag + "orm.png", spread(np.stack([plane(occ), plane(ch["roughness"]), plane(ch["metallic"])], -1), on))
        save(tag + "normal.png", normal_map(plane(ch["height"]), on, plane(m["density"][m["chart"]]), plane(m["round"])))
        if ch["emission"].any():
            save(tag + "emission.png", spread(img * plane(ch["emission"])[..., None], on))


if __name__ == "__main__":
    r = C.recipe(sys.argv[1])
    only = [a for a in sys.argv[2:] if a in PROFILES] or list(PROFILES)
    for s in [t for t in r["sets"] if t in sys.argv[2:]] or r["sets"]:
        m = maps(r, s)
        if "steps" in sys.argv:
            compose(r, s, "painted", m, True)
            print("STEPS", s)
            continue
        for p in only:
            t = time.time()
            compose(r, s, p, m)
            print("COMPOSE", s, p, round(time.time() - t, 1), "s")
