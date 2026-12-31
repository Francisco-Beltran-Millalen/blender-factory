"""Ears: ten stations round the port of the head, and rings from there over the back, the rim, the groove, the ridge and the bowl."""
import numpy as np

from feature import KINDS, Feature, smooth_step

FREE = (3, 2, 1, 0, 9, 8, 7, 6)         # stations of `outline`: lobe, round the back, the tip, to the top of the root
FRONT = (4, 5)                          # stations that lie on the cheek: lower notch and tragus
ACROSS = (7, 6, 5, 4, 3, 2, 1, 0, 9, 8) # the station on the other edge of the ear, by station
CAP = ((4, 5, 2, 3), (5, 6, 1, 2), (6, 7, 0, 1), (7, 8, 9, 0))


def axes(back, up, face):
    """Unit vectors of the ear: along it (root to tip), the way its hollow looks, and across to the front or top edge."""
    back, up, face = np.radians((back, up, face))
    along = np.array([np.cos(up) * np.cos(back), np.cos(up) * np.sin(back), np.sin(up)])
    look = np.array([np.cos(face), -np.sin(face), 0.])
    look -= (look @ along) * along
    look /= np.linalg.norm(look)
    return along, look, np.cross(look, along)


def build(variant, host):
    """One ear on the left port: the root is the ring of the head, everything else comes from the numbers of the variant."""
    if "size" in variant:                       # a real ear, not the ten stations
        import ear_human
        return ear_human.build(variant, host)
    s = KINDS["ear"]["shape"]
    root = host.ring("ear")
    centre = root.mean(0)
    head = host.landmarks["crown"][2] - host.landmarks["chin"][2]
    along, look, edge = axes(variant["back"], variant["up"], variant["face"])
    length = variant["length"] * head
    base = centre + head * np.array([variant["stand"], 0, variant["raise"]])

    rim = np.zeros((10, 3))
    for k, (a, b) in zip(FREE, variant["outline"]):
        rim[k] = base + length * (a * along + b * edge + max(a, 0) ** 2 * np.array(variant["bend"]))
    for k, move in zip(FRONT, variant["front"]):
        rim[k] = root[k] + head * np.array(move)

    # where the inner rings shrink to: half way to the other edge; at the far end, a place short of the tip
    middle = (rim + rim[list(ACROSS)]) / 2
    # 8 and 9, and 3 and 4, are neighbours: half way to each other their rings would cross
    middle[[8, 9]] = middle[7] + (rim[8] - middle[7]) * variant["reach"]
    middle[[3, 4]] = (middle[3] + middle[2]) / 2

    weight, hollow = np.array(s["rim"])[:, None], np.array(s["hollow"])[:, None]
    thick, deep = variant["thick"] * head, variant["deep"] * head

    def ring(share, out):
        return rim + (middle - rim) * np.array(share)[:, None] + look * out

    f = s["share"]
    behind = np.array(s["behind"])[:, None]
    back_edge = ring([f["back"]] * 10, -thick * behind)
    stalk = root + (back_edge - root) * s["stalk"] - look * (thick * variant["belly"] + deep * s["keel"]) * behind    # behind the bowl
    for k in FRONT:                                                         # on the cheek the back is only the step up from the port
        stalk[k], back_edge[k] = root[k] + (rim[k] - root[k]) / 3, root[k] + (rim[k] - root[k]) * 2 / 3
    w = s["root_step"]                                                      # the root of the rim, between the two
    stalk[6] += w * (root[6] + (rim[6] - root[6]) / 3 - stalk[6])
    back_edge[6] += w * (root[6] + (rim[6] - root[6]) * 2 / 3 - back_edge[6])
    lip = ring(f["lip"], thick * s["lip"] * weight)
    groove = ring(f["groove"], -deep * .55 * hollow)
    fold = np.array(s["fold"])[:, None]
    ridge = ring(f["ridge"], -deep * hollow * (s["slope"] - fold * (s["slope"] - variant["ridge"])))
    bowl = ring(f["bowl"], -deep * hollow)
    # the tragus: one point of the ridge ring stands up over the hole of the ear
    ridge[5] += head * np.array(variant["tragus"])

    rings = np.array([root, stalk, back_edge, rim, lip, groove, ridge, bowl])
    # nothing goes under the skin
    least = s["clear"] * head
    for p in rings[1:].reshape(-1, 3):
        q, n, out = host.skin(p)
        if out < least:
            p += n * (least - out) * smooth_step(1 - out / head)

    points = rings.reshape(-1, 3)
    n = 10
    faces = [[k * n + i, k * n + (i + 1) % n, (k + 1) * n + (i + 1) % n, (k + 1) * n + i] for k in range(len(rings) - 1) for i in range(n)]
    zone = [name for name in ("stalk", "back", "rim", "rim", "groove", "ridge", "bowl") for _ in range(n)]
    faces += [[(len(rings) - 1) * n + i for i in q] for q in CAP]
    zone += ["bowl"] * len(CAP)
    return Feature(points, [f[::-1] for f in faces], zone, range(10))        # out: against the faces of the head round the port
