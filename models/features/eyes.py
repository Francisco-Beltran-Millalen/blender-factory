"""Eyes and brow: the opening and the ring of the lids are scaled, turned and pushed as one, so lids never cross; the brow line
moves over them. The brow only ever falls towards the middle: `frown` and `lift` cannot be negative (no sad brows)."""
import numpy as np

from shape import Skin

NOSE = ("root of the nose", "side of the root", "bridge", "side of the bridge", "tip of the nose")
REACH = 3


def opening(skin, variant):
    """Handles of the eye and of its lids: one affine move in the view from the front; the depth follows the face."""
    host, p, unit = skin.host, skin.p, skin.unit
    eye, lids = host.ports["eye"], host.lines["lids"]
    centre = p[eye].mean(0)
    inside, outside = p[min(eye, key=lambda i: p[i][0])], p[max(eye, key=lambda i: p[i][0])]
    tilt = np.arctan2(outside[2] - inside[2], outside[0] - inside[0])
    turn = lambda a: np.array([[np.cos(a), -np.sin(a)], [np.sin(a), np.cos(a)]])
    move = turn(tilt + np.radians(variant["tilt"])) @ np.diag([variant["wide"], variant["tall"]]) @ turn(-tilt)
    # how the depth of the face changes across and up, round the lids
    around = p[lids] - p[lids].mean(0)
    slope = np.linalg.lstsq(around[:, [0, 2]], around[:, 1], rcond=None)[0]

    handles = {}
    for i in set(eye) | set(lids):
        was = p[i][[0, 2]] - centre[[0, 2]]
        step = move @ was - was + np.array([variant["apart"], variant["high"]]) * unit
        handles[i] = np.array([step[0], np.clip(slope @ step, -.04 * unit, .04 * unit) + variant["deep"] * unit, step[1]]) / unit
    return handles


def brow(skin, variant):
    """Handles of the brow line, from the middle outwards, and of the skin between the two brows."""
    line = skin.host.lines["brow"]
    frown, lift = max(variant["frown"], 0), max(variant["lift"], 0)
    base = np.array([0, -variant["brow_forward"], -variant["brow_down"]])
    handles = {}
    for n, i in enumerate(line):
        t = n / (len(line) - 1)
        handles[i] = base * (1 if t < .8 else .7) + np.array([0, 0, lift * t * t - frown * (1 - t) ** 2])
    between = skin.at("between the brows")
    inner = line[0]
    for i in skin.near[between] & skin.near[inner]:         # one bar of bone from brow to brow, with no notch in it
        handles[i] = base + [0, 0, -frown]
    handles[between] = (base + [0, 0, -frown]) * [1, 1, .8]
    handles[skin.at("low forehead")] = base * [0, .4, 0]
    return handles


def build(variant, host):
    skin = Skin(host)
    handles = brow(skin, variant) | opening(skin, variant)
    nose = {skin.at(n) for n in NOSE}
    hold = nose | (skin.ring(nose) - set(handles)) | set(host.lines["ear"]) | set(host.lines["upper lip"]) | {skin.at("cheek")}
    return skin.move(handles, REACH, hold)
