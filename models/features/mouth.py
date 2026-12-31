"""Mouths, with their jaw: the two lips, still shut, are widened and pushed as one; the landmarks of chin and jaw move by numbers."""
import numpy as np

from feature import reshaped, smooth_step
from shape import Skin

NOSE = ("under the nose", "under the tip", "tip of the nose", "wing of the nose", "side of the tip", "bridge")
REACH = 4
FAR = .95               # the stretch across ends here, over the half width of the face at the cheekbone
BAND = (.05, .14)       # heights of the head: full this far above and below the lips, then fading over that much


def widened(host, wide):
    """The mouth made wider or narrower: across, the skin from the middle to the cheekbone is stretched without ever passing
    itself; it fades above and below the lips. Both lips get the same, so they stay shut."""
    skin = Skin(host)
    p, unit = skin.p, skin.unit
    line = set(host.lines["upper lip"]) | set(host.lines["lower lip"])
    end = max(line, key=lambda i: p[i][0])
    half, height = p[end][0], p[end][2]
    far = max(p[skin.at("cheekbone")][0] * FAR, half * wide + .06 * unit)
    outer, cheek = skin.at("corner of the mouth"), skin.at("cheek")
    # how far back the face goes for every step to the side, beside the mouth
    slope = (p[cheek][1] - p[outer][1]) / (p[cheek][0] - p[outer][0])
    x = p[:, 0]
    across = np.interp(x, [0, half, far], [0, half * wide, far]) - x
    across[x > far] = 0
    across *= smooth_step(1 - (np.abs(p[:, 2] - height) / unit - BAND[0]) / BAND[1])
    across *= p[:, 1] < p[skin.at("before the ear")][1]                 # the face, not the back of the neck
    across[list(skin.under_throat())] = 0
    across[x < 1e-9] = 0
    q = p.copy()
    q[:, 0] += across
    q[:, 1] += slope * across * np.clip(x / half, 0, 1)
    return host.moved(q)


def lips(skin, variant):
    """Handles of the two lips: their line, where they meet, and the points that draw their border."""
    host, p = skin.host, skin.p
    upper, lower = host.lines["upper lip"], host.lines["lower lip"]
    line = set(upper) | set(lower)
    end = max(line, key=lambda i: p[i][0])
    half = p[end][0]

    def meet(i):
        """The same for both lips at the same place, so they stay shut."""
        x = min(p[i][0] / half, 1.)
        return np.array([0, -variant["forward"] * (1 - .6 * x * x), variant["corner"] * x * x])

    handles = {i: meet(i) for i in line}
    for row, name, way in ((upper, "upper_lip", 1), (lower, "lower_lip", -1)):
        forward, full = variant[name]
        for i in skin.ring(row) - line - skin.ring([end]) - {end}:
            if (p[i][2] - p[end][2]) * way <= 0:
                continue
            beside = min(row, key=lambda j: abs(p[j][0] - p[i][0]))
            fade = 1 - min(p[i][0] / half, 1.) ** 2
            handles[i] = meet(beside) + np.array([0, -forward, way * full]) * fade
    handles[skin.at("corner of the mouth")] = meet(end)
    return handles


def build(variant, host):
    wider = widened(host, variant["wide"])
    skin = Skin(wider)
    handles = lips(skin, variant) | skin.marked(variant["jaw"])
    nose = {skin.at(n) for n in NOSE}
    hold = set(host.lines["lids"]) | set(host.ports["eye"]) | set(host.lines["ear"]) | nose | skin.ring(nose)
    return reshaped(host, skin.move(handles, REACH, hold).points)
