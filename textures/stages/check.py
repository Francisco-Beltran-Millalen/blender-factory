"""Check stage: what can be measured on the arrays and pictures.   python stages/check.py <recipe>

Every line ends in PASS or FAIL; one FAIL stops the run.
"""
import os
import sys

import numpy as np
from PIL import Image
from scipy import ndimage as nd

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "lib"))
import colour as K
import common as C
import paint_layers
import maps_measure

COVERAGE = 0.35         # share of the texture that is used
SPREAD = 1.25           # density of a chart against what its recipe asks
PORT = 0.075            # OKLab distance across modules
STRETCH = 1.45
bad = 0


def tell(rule, s, what, ok, value):
    global bad
    bad += not ok
    print("CHECK", rule, s, what, value, "PASS" if ok else "FAIL")


def load(path):
    return np.asarray(Image.open(path).convert("RGB"), np.float32)[::-1] / 255


def ratios(p, w):
    """Stretch of every triangle from space to texture."""
    e1, e2 = p[:, 1] - p[:, 0], p[:, 2] - p[:, 0]
    x = np.maximum(np.linalg.norm(e1, axis=1), 1e-9)
    u = e1 / x[:, None]
    a = (e2 * u).sum(1)
    b = np.maximum(np.linalg.norm(e2 - a[:, None] * u, axis=1), 1e-9)
    d1, d2 = w[:, 1] - w[:, 0], w[:, 2] - w[:, 0]
    j1 = d1 / x[:, None]
    j2 = (d2 - a[:, None] * j1) / b[:, None]
    s = np.linalg.svd(np.stack([j1, j2], 2), compute_uv=False)
    return s, x * b / 2


def art(r, tag, s, m):
    """The rules of the picture itself: docs/method.md, A."""
    rgb = load(tag + "color_painted.png")[m["on"]]
    lab = K.lab(rgb)
    texel = 1 / m["density"][m["chart"]] ** 2                                      # m2: a dense chart must not count more
    tell("A1", s, "texels with a channel at its end, share", (m_ := float(((rgb > 0.985) | (rgb.max(1, keepdims=True) < 0.02)).any(1).mean())) < 0.002, round(m_, 4))
    z = m["pos"][:, 2]
    top = r.get("height") or float(z.max())
    for i in np.unique(m["zone"]):
        k = m["zone"] == i
        if np.ptp(z[k]) > 0.25 * top:
            w = texel[k]
            dz, dl = z[k] / top - np.average(z[k] / top, weights=w), lab[k, 0] - np.average(lab[k, 0], weights=w)
            gain.append(((w * dz * dl).sum() / (w * dz * dz).sum(), w.sum()))
    if "focal" in r:
        f = np.linalg.norm(m["pos"] - np.array(r["focal"]["at"]), axis=1) < r["focal"]["radius"]
        if f.any() and not f.all():
            spread_of = lambda k: float(np.subtract(*np.percentile(lab[k, 0], (95, 5))))
            tell("A3", s, "range of lightness, focal point against the rest", spread_of(f) > spread_of(~f), [round(spread_of(f), 2), round(spread_of(~f), 2)])
    hue, chroma = np.degrees(np.arctan2(lab[:, 2], lab[:, 1])) % 360, np.hypot(lab[:, 1], lab[:, 2])
    share = np.bincount((hue[chroma > 0.04] // 30).astype(int), texel[chroma > 0.04], 12) / texel.sum()
    many = int((share > 0.05).sum())
    tell("A4", s, "hue families over 5 % of the surface", many <= 4, many)


gain = []                # per material that spans the figure: lightness gained from feet to head, and its area


def main(name):
    r = C.recipe(name)
    work, out = C.work(name, "maps"), C.folder("out", name)
    for s, t in r["sets"].items():
        g, m = dict(np.load(os.path.join(work, s + "_geometry.npz"))), dict(np.load(os.path.join(work, s + "_maps.npz")))
        size, own = t["size"], g["owner"]
        uv, chart = g["uv"], g["chart"]
        tell("U1", s, "inside 0..1", bool((uv >= 0).all() and (uv <= 1).all()), "")
        # overlap: a texel whose middle lies well inside two triangles
        count = np.zeros((size, size), np.int16)
        for i in np.flatnonzero(own):
            p = uv[i] * size - 0.5
            lo, hi = np.maximum(np.floor(p.min(0)).astype(int), 0), np.minimum(np.ceil(p.max(0)).astype(int) + 1, size)
            x, y = np.meshgrid(np.arange(lo[0], hi[0]), np.arange(lo[1], hi[1]))
            (ax, ay), (bx, by), (cx, cy) = p
            den = (by - cy) * (ax - cx) + (cx - bx) * (ay - cy)
            if abs(den) > 1e-9:
                u, v = ((by - cy) * (x - cx) + (cx - bx) * (y - cy)) / den, ((cy - ay) * (x - cx) + (ax - cx) * (y - cy)) / den
                e = 0.25 / max(np.sqrt(abs(den)), 1)
                count[lo[1]:hi[1], lo[0]:hi[0]] += (u > e) & (v > e) & (1 - u - v > e)
        tell("U2", s, "texels used twice", int((count > 1).sum()) <= 1e-4 * count.size, int((count > 1).sum()))
        sv, area = ratios(g["pos"][own], uv[own])
        ch = chart[own]
        worst = []
        uvz = np.load(os.path.join(work, "uv.npz"))
        dark = {int(c) for o in g["objects"] for c in uvz[f"{o}/hidden"]}
        for c in np.unique(ch):
            k = ch == c
            if area[k].sum() < 20e-4:
                continue
            scale = np.sqrt((sv[k, 0] * sv[k, 1] * area[k]).sum() / area[k].sum())
            q = np.maximum(sv[k, 0] / scale, scale / np.maximum(sv[k, 1], 1e-9))
            _, face = np.unique(g["poly"][own][k], return_inverse=True)      # by face, as the uv stage measures it
            size_f = np.bincount(face, area[k])
            q = np.bincount(face, np.minimum(q, 50) * area[k]) / np.maximum(size_f, 1e-15)
            o = np.argsort(q)
            cum = np.cumsum(size_f[o])
            seen = int(c) not in dark                                   # nobody sees the rest: it may stretch more
            worst.append((float(q[o][np.searchsorted(cum, 0.9 * cum[-1])]) / (1 if seen else 1.4), int(c)))
        tell("U3", s, "stretch of 90 % of the worst chart", max(worst)[0] <= STRETCH + 0.05, [round(max(worst)[0], 2), str(g["objects"][g["object"][own][ch == max(worst)[1]][0]])])
        # distance between charts
        lab = np.full((size, size), -1, np.int32)
        lab[m["on"]] = m["chart"]
        gap = 1e9
        for q in range(1, t["padding"] + 1):
            grown = nd.maximum_filter(lab, 2 * q + 1)
            small = -nd.maximum_filter(np.where(lab < 0, -10 ** 6, -lab), 2 * q + 1)
            if ((grown >= 0) & (small < 10 ** 6) & (grown != small)).any():
                gap = 2 * q if not ((nd.maximum_filter(lab, 2 * q + 1) != lab) & (lab >= 0) & (nd.maximum_filter(lab, 2 * q + 1) >= 0)).any() else q
                break
        tell("U4", s, "texels between charts, at least", gap >= 4, "over " + str(t["padding"]) if gap == 1e9 else gap)
        tell("U5", s, "coverage", m["on"].mean() >= COVERAGE, round(float(m["on"].mean()), 3))
        tag = os.path.join(out, f"{name}_{s}_")
        need = ["color_painted.png", "color_pbr.png", "normal.png", "orm.png"]
        lost = [f for f in need if not os.path.exists(tag + f)]
        tell("M1", s, "files", not lost, lost or len(need))
        if lost:
            continue
        old = [f for f in need if os.path.getmtime(tag + f) < os.path.getmtime(os.path.join(work, s + "_maps.npz"))]
        tell("M2", s, "pictures newer than their maps", not old, old or "")
        n = load(tag + "normal.png") * 2 - 1
        size_n = np.linalg.norm(n[m["on"]], axis=1)
        tell("M3", s, "normals of length 1, facing out", bool(np.abs(size_n - 1).max() < 0.03 and n[m["on"]][:, 2].min() > 0), round(float(np.abs(size_n - 1).max()), 3))
        flat = float(np.degrees(np.arccos(np.clip(n[m["on"]][:, 2], -1, 1))).mean())
        tell("M4", s, "mean slope of the normal map in degrees", 0.5 < flat < 20, round(flat, 1))
        orm = load(tag + "orm.png")[m["on"]]
        tell("M5", s, "roughness never under 0.08, metal is yes or no", bool(orm[:, 1].min() > 0.08), [round(float(orm[:, 1].min()), 2), round(float(((orm[:, 2] > 0.2) & (orm[:, 2] < 0.8)).mean()), 3)])
        col = load(tag + "color_painted.png")
        for f in ("painted", "pbr"):
            v = K.lab(load(tag + f"color_{f}.png")[m["on"]][::7])[:, 0]
            lo, hi = np.percentile(v, (2, 98))
            tell("C1", s, f"{f}: range of lightness, 2 % to 98 %", lo > 0.10 and hi < 0.97 and hi - lo > 0.25, [round(float(lo), 2), round(float(hi), 2)])
        art(r, tag, s, m)
        if len(g["ports"]):
            at = lambda q: K.lab(col[np.clip((q[:, 1] * size).astype(int), 0, size - 1), np.clip((q[:, 0] * size).astype(int), 0, size - 1)])
            pr = g["ports"]
            names = [str(o) for o in g["objects"]]
            zone = np.full((size, size), -1, np.int32)
            zone[m["on"]] = m["zone"]
            zone = zone[tuple(nd.distance_transform_edt(zone < 0, return_distances=False, return_indices=True))]
            near = lambda q: zone[np.clip((q[:, 1] * size).astype(int), 0, size - 1), np.clip((q[:, 0] * size).astype(int), 0, size - 1)]
            pr = pr[near(pr[:, 2:4]) == near(pr[:, 4:6])]                      # two materials may meet at a port: their step is meant
            d = np.linalg.norm(at(pr[:, 2:4]) - at(pr[:, 4:6]), axis=1)
            tell("S1", s, f"colour step across {len(d)} port points, 95 %", np.percentile(d, 95) <= PORT, round(float(np.percentile(d, 95)), 3))
            if np.percentile(d, 95) > PORT:
                for i in np.argsort(-d)[:6]:
                    print("PORT", names[int(pr[i, 0])], names[int(pr[i, 1])], np.round(pr[i, 6:], 2), round(float(d[i]), 3))
        for q, path in paint_layers.files(r, s):
            tell("P1", s, "hand paint " + q["file"], os.path.exists(path) and os.path.exists(path + ".json"), "")
    if gain and r.get("figure", True):
        g_ = float(np.average([a for a, _ in gain], weights=[w for _, w in gain]))
        tell("A2", "figure", "lightness gained from feet to head", g_ > 0.03, round(g_, 3))
    if bad:
        sys.exit(f"CHECK {bad} failed")


if __name__ == "__main__":
    main(sys.argv[1])
