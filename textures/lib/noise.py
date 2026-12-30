"""Value noise in space: it runs on across UV seams."""
import numpy as np


def corner(i, seed):
    h = (i[..., 0] * 374761393 + i[..., 1] * 668265263 + i[..., 2] * 2147483647 + seed * 1274126177) & 0xFFFFFFFF
    h = ((h ^ (h >> 13)) * 1274126177) & 0xFFFFFFFF
    return ((h ^ (h >> 16)) & 0xFFFF).astype(np.float32) / 65535


def value(p, seed=0):
    i = np.floor(p).astype(np.int64)
    f = (p - i).astype(np.float32)
    f = f * f * (3 - 2 * f)
    out = 0
    for d in np.ndindex(2, 2, 2):
        w = np.prod([f[:, k] if d[k] else 1 - f[:, k] for k in range(3)], axis=0)
        out = out + w * corner(i + np.array(d), seed)
    return out


def fractal(p, octaves=3, seed=0):
    s, a, t = 0, 1.0, 0
    for o in range(octaves):
        s = s + a * value(p * 2 ** o + 17.3 * o, seed + o)
        t += a
        a *= 0.5
    return s / t
