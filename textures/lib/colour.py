"""Colour in OKLab, and the ramp every smart material paints with."""
import numpy as np

M1 = np.array([[0.4122214708, 0.5363325363, 0.0514459929], [0.2119034982, 0.6806995451, 0.1073969566], [0.0883024619, 0.2817188376, 0.6299787005]])
M2 = np.array([[0.2104542553, 0.7936177850, -0.0040720468], [1.9779984951, -2.4285922050, 0.4505937099], [0.0259040371, 0.7827717662, -0.8086757660]])
I1, I2 = np.linalg.inv(M1).astype(np.float32), np.linalg.inv(M2).astype(np.float32)
M1, M2 = M1.astype(np.float32), M2.astype(np.float32)


def linear(c):
    return np.where(c <= 0.04045, c / 12.92, ((np.maximum(c, 0) + 0.055) / 1.055) ** 2.4)


def srgb(c):
    c = np.clip(c, 0, 1)
    return np.where(c <= 0.0031308, c * 12.92, 1.055 * c ** (1 / 2.4) - 0.055)


def lab(c):
    return np.cbrt(np.maximum(linear(np.asarray(c, np.float32)) @ M1.T, 0)) @ M2.T


def rgb(x):
    return srgb((np.asarray(x, np.float32) @ I2.T) ** 3 @ I1.T).astype(np.float32)


def parse(h):
    return np.array([int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)], np.float32)


def shift(base, value=1.0, saturation=1.0, hue=0.0, lift=0.0):
    """value scales lightness, lift moves it towards white, hue is in turns: from green, + goes to blue and - to yellow."""
    l, a, b = base
    c, h = np.hypot(a, b) * saturation, np.arctan2(b, a) + hue * 2 * np.pi
    l = l * value
    return np.array([l + (1 - l) * lift, c * np.cos(h), c * np.sin(h)], np.float32)


def ramp(base, shadow, light):
    """Shadow, half shadow, base, light as OKLab stops."""
    b = lab(parse(base))
    lo, hi = shift(b, **shadow), shift(b, **light)
    half = lo * 0.45 + b * 0.55
    return np.array([lo, half, b, hi])


STOPS = np.array([0.0, 0.36, 0.68, 1.0], np.float32)


def along(stops, t):
    return np.stack([np.interp(t, STOPS, stops[:, k]) for k in range(3)], -1).astype(np.float32)
