"""Tusks: the tube of the horns, coming out of the lower lip, its root buried back in the jaw and the rest kept off the face."""
import numpy as np

from horn import grow, head


def on_lip(variant, host):
    """Where it comes out: `at` of the way to the corner of the mouth, `drop` below the lower lip and `deep` behind its skin."""
    lip = host.ring("lower lip")
    lip = lip[np.argsort(lip[:, 0])]
    x = variant["at"] * host.landmarks["corner of the mouth"][0]
    deep, drop = (variant[k] * head(host)[0] for k in ("deep", "drop"))
    return np.array([x, np.interp(x, lip[:, 0], lip[:, 1]) + deep, np.interp(x, lip[:, 0], lip[:, 2]) - drop])


def build(variant, host):
    return grow(variant, host, on_lip(variant, host))
