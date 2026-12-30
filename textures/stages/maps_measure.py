"""Map stage, numpy half: fills the texture from the triangles, and joins the baked maps.   python stages/maps_measure.py <recipe>"""
import os
import sys

import numpy as np
from scipy import ndimage as nd

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "lib"))
import common as C


def fill(uv, size, *corner, owner=None):
    """Triangle index and barycentric coordinates of every texel; texels just outside an edge take the nearest triangle."""
    tri = np.full((size, size), -1, np.int32)
    bar = np.zeros((size, size, 3), np.float32)
    for i in range(len(uv)):
        if owner is not None and not owner[i]:
            continue
        p = uv[i] * size - 0.5
        lo = np.maximum(np.floor(p.min(0)).astype(int) - 1, 0)
        hi = np.minimum(np.ceil(p.max(0)).astype(int) + 2, size)
        if (hi <= lo).any():
            continue
        x, y = np.meshgrid(np.arange(lo[0], hi[0]), np.arange(lo[1], hi[1]))
        a, b, c = p
        den = (b[1] - c[1]) * (a[0] - c[0]) + (c[0] - b[0]) * (a[1] - c[1])
        if abs(den) < 1e-9:
            continue
        u = ((b[1] - c[1]) * (x - c[0]) + (c[0] - b[0]) * (y - c[1])) / den
        v = ((c[1] - a[1]) * (x - c[0]) + (a[0] - c[0]) * (y - c[1])) / den
        w = np.stack([u, v, 1 - u - v], -1)
        inside = w.min(-1) >= -1e-6
        sub = tri[lo[1]:hi[1], lo[0]:hi[0]]
        sub[inside] = i
        bar[lo[1]:hi[1], lo[0]:hi[0]][inside] = w[inside]
    return tri, bar


def chain(seg):
    """Length travelled along the hem at the start of every segment, and its direction: stitches need it."""
    key = lambda x, y, c: (round(x * 1e5), round(y * 1e5), int(c))
    at = {}
    for i, (x0, y0, x1, y1, _, c) in enumerate(seg):
        for k in (key(x0, y0, c), key(x1, y1, c)):
            at.setdefault(k, []).append(i)
    start, sign, seen = np.zeros(len(seg)), np.ones(len(seg)), set()
    for i in sorted(range(len(seg)), key=lambda i: min(len(at[key(*seg[i][:2], seg[i][5])]), len(at[key(*seg[i][2:4], seg[i][5])]))):
        if i in seen:
            continue
        a, b = key(*seg[i][:2], seg[i][5]), key(*seg[i][2:4], seg[i][5])
        p, s = (b, 0.0) if len(at[b]) == 1 else (a, 0.0)
        j = i
        while j is not None:
            seen.add(j)
            a, b = key(*seg[j][:2], seg[j][5]), key(*seg[j][2:4], seg[j][5])
            n = float(np.hypot(seg[j][2] - seg[j][0], seg[j][3] - seg[j][1]))
            start[j], sign[j] = (s, 1) if a == p else (s + n, -1)
            s, p = s + n, b if a == p else a
            j = next((q for q in at[p] if q not in seen), None)
    return start, sign


def lines(seg, size):
    """Texels crossed by segments, with the chart and the length along the hem."""
    start, sign = chain(seg)
    along = np.zeros((size, size), np.float32)
    out = np.zeros((size, size), bool)
    chart = np.full((size, size), -1, np.int32)
    for i, (x0, y0, x1, y1, _, c) in enumerate(seg):
        n = int(max(abs(x1 - x0), abs(y1 - y0)) * size * 1.5) + 2
        t = np.linspace(0, 1, n)
        x = np.clip(((x0 + (x1 - x0) * t) * size).astype(int), 0, size - 1)
        y = np.clip(((y0 + (y1 - y0) * t) * size).astype(int), 0, size - 1)
        out[y, x] = True
        chart[y, x] = c
        along[y, x] = (start[i] + sign[i] * t * np.hypot(x1 - x0, y1 - y0)) * size
    return out, chart, along


def main(name, only=()):
    r = C.recipe(name)
    work = C.work(name, "maps")
    for s, table in r["sets"].items():
        if only and s not in only:
            continue
        size = table["size"]
        g = dict(np.load(os.path.join(work, s + "_geometry.npz")))
        tri, bar = fill(g["uv"], size, owner=g["owner"])
        on = tri >= 0
        t, b = tri[on], bar[on][..., None]
        m = {"on": on, "zones": g["zones"], "objects": g["objects"]}
        for k in ("pos", "nrm", "broad"):
            m[k] = (g[k][t] * b).sum(1).astype(np.float32)
        for k in ("nrm", "broad"):
            m[k] /= np.linalg.norm(m[k], axis=1, keepdims=True)
        # the way hair lies: down, and away from the middle where the surface is level, as a direction in the texture
        q1, q2 = g["pos"][:, 1] - g["pos"][:, 0], g["pos"][:, 2] - g["pos"][:, 0]
        w1, w2 = g["uv"][:, 1] - g["uv"][:, 0], g["uv"][:, 2] - g["uv"][:, 0]
        det = w1[:, 0] * w2[:, 1] - w1[:, 1] * w2[:, 0]
        det = np.where(np.abs(det) < 1e-12, 1e-12, det)[:, None]
        pu, pv = (q1 * w2[:, 1:] - q2 * w1[:, 1:]) / det, (q2 * w1[:, :1] - q1 * w2[:, :1]) / det
        m["pu"], m["pv"] = pu[t].astype(np.float32), pv[t].astype(np.float32)
        m["convex"] = (g["convex"][t] * b[..., 0]).sum(1).astype(np.float32)
        for k in ("zone", "object", "chart"):
            m[k] = g[k][t].astype(np.int16)
        # texels per metre, chart by chart
        e1, e2 = g["pos"][:, 1] - g["pos"][:, 0], g["pos"][:, 2] - g["pos"][:, 0]
        a3 = np.linalg.norm(np.cross(e1, e2), axis=1) / 2
        d1, d2 = g["uv"][:, 1] - g["uv"][:, 0], g["uv"][:, 2] - g["uv"][:, 0]
        a2 = np.abs(d1[:, 0] * d2[:, 1] - d1[:, 1] * d2[:, 0]) / 2 * size * size
        n = g["chart"].max() + 1
        o = g["owner"]
        dens = np.sqrt(np.bincount(g["chart"][o], a2[o], n) / np.maximum(np.bincount(g["chart"][o], a3[o], n), 1e-12))
        m["density"] = dens.astype(np.float32)
        m["ports"] = g["ports"]
        for k, kinds in (("hem", (1, 2, 3)), ("border", (1, 2))):
            seg = g["hard"][np.isin(g["hard"][:, 4], kinds)] if len(g["hard"]) else g["hard"].reshape(0, 6)
            line, chart, along = lines(seg, size)
            if not line.any():
                m[k] = np.full(on.sum(), 1.0, np.float32)
                m[k + "_along"] = np.zeros(on.sum(), np.float32)
                continue
            d, (iy, ix) = nd.distance_transform_edt(~line, return_indices=True)
            same = chart[iy, ix][on] == m["chart"]
            m[k + "_along"] = (along[iy, ix][on] / dens[m["chart"]]).astype(np.float32)
            m[k] = np.where(same, d[on] / dens[m["chart"]], 1.0).astype(np.float32)
        rays = np.load(os.path.join(work, s + "_rays.npz"))
        for k in rays.files:
            x = rays[k].astype(np.float32)
            f = size // x.shape[0]
            known = nd.zoom(on, 1 / f, order=0) if f > 1 else on
            _, (iy, ix) = nd.distance_transform_edt(~known, return_indices=True)
            x = x[iy, ix]
            x = nd.gaussian_filter(x, (0.8, 0.8) + (0,) * (x.ndim - 2))
            if f > 1:
                x = np.stack([nd.zoom(c, f, order=1, grid_mode=True, mode="nearest") for c in np.atleast_3d(x).transpose(2, 0, 1)], -1).squeeze()
            m[k] = x[on]
        # every loose piece knows its own middle and size: eyes, studs
        up = {}
        def root(a):
            while up.setdefault(a, a) != a:
                up[a] = up[up[a]]
                a = up[a]
            return a
        key = np.round(g["pos"] * 2e4).astype(np.int64)
        z = g["zone"]
        ks = [[(int(z[i]), *map(int, q)) for q in key[i]] for i in range(len(key))]
        for q in ks:
            root(q[0]), up.__setitem__(root(q[1]), root(q[0])), up.__setitem__(root(q[2]), root(q[0]))
        ids = {}
        piece = np.array([ids.setdefault(root(q[0]), len(ids)) for q in ks])
        mid = np.stack([np.bincount(piece, (g["pos"].mean(1)[:, k] * a3)) for k in range(3)], 1) / np.maximum(np.bincount(piece, a3), 1e-12)[:, None]
        rad = np.zeros(len(ids))
        np.maximum.at(rad, piece, np.linalg.norm(g["pos"] - mid[piece][:, None], axis=2).max(1))
        m["local"] = ((m["pos"] - mid[piece[t]]) / rad[piece[t]][:, None]).astype(np.float32)
        away = m["local"] * (1, 1, 0)
        if "flow" in r:
            f = np.tile(np.array(r["flow"], float), (len(t), 1))
        else:
            f = np.array((0, 0, -1.0)) + 0.55 * away / np.maximum(np.linalg.norm(away, axis=1, keepdims=True), 0.05)
        f -= (f * m["nrm"]).sum(1, keepdims=True) * m["nrm"]
        pu, pv = m.pop("pu"), m.pop("pv")
        uu, vv, uv_ = (pu * pu).sum(1), (pv * pv).sum(1), (pu * pv).sum(1)
        fu, fv = (f * pu).sum(1), (f * pv).sum(1)
        d = np.stack([vv * fu - uv_ * fv, uu * fv - uv_ * fu], 1)
        full = np.zeros(on.shape + (2,), np.float32)
        full[on] = d / np.maximum(np.linalg.norm(d, axis=1, keepdims=True), 1e-9)
        full = nd.gaussian_filter(full, (4, 4, 0))[on]
        m["flow"] = (full / np.maximum(np.linalg.norm(full, axis=1, keepdims=True), 1e-9)).astype(np.float32)
        m["piece"] = piece[t].astype(np.int32)
        edge = nd.distance_transform_edt(nd.binary_erosion(on & (np.abs(nd.maximum_filter(np.where(on, g["chart"][tri], -1), 3) - np.where(on, g["chart"][tri], -1)) == 0)))
        m["inside"] = edge[on].astype(np.float32)
        np.savez(os.path.join(work, s + "_maps.npz"), **m)
        print("RASTER", s, "coverage", round(on.mean(), 3), "median density", round(float(np.median(dens[m["chart"]])) / 100, 1), "px/cm")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2:])
