"""Noses: the landmarks of the nose move by the numbers of the variant; eyes, lids and lips stay."""
from shape import Skin

# held unless the variant moves them: the ring of face round the nose
ROUND = ("between the brows", "root of the nose", "under the eye", "eye inside", "cheek", "cheekbone", "upper lip", "under the nose")
REACH = 3


def beside(skin):
    """Points with no landmark: the front of the wing of the nose, and where the wing ends on the cheek, above and below."""
    wing = skin.at("wing of the nose")
    front = min(skin.near[wing], key=lambda j: skin.p[j][1])
    out = sorted((j for j in skin.near[wing] - {front} if skin.p[j][0] > skin.p[wing][0]), key=lambda j: skin.p[j][2])
    return {"front of the wing": front, "above the wing": out[-1], "below the wing": out[0]}


def nostrils(skin, handles):
    """The rim of the nostril has no handle of its own: it widens with the wing, by where it is across, or it would overtake it."""
    wing = skin.at("wing of the nose")
    front = beside(skin)["front of the wing"]
    if wing not in handles or front not in handles:
        return {}
    got = {}
    for outer, points in ((front, skin.near[front] & skin.ring(skin.near[wing] - {front})), (wing, skin.near[wing] - {front})):
        for i in points:
            share = skin.p[i][0] / skin.p[outer][0]
            if .5 < share < .97 and i not in handles:
                got[i] = handles[outer] * [share, 1, 1]
    return got


def build(variant, host):
    skin = Skin(host)
    handles = skin.marked(variant["move"], beside(skin))
    handles |= nostrils(skin, handles)
    lips = set(host.lines["upper lip"]) | set(host.lines["lower lip"])
    hold = set(host.lines["lids"]) | set(host.ports["eye"]) | lips | {skin.at(n) for n in ROUND}
    return skin.move(handles, REACH, hold)
