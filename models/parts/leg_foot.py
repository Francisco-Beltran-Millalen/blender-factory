"""The leg of parts/limb.py with the foot of parts/foot.json on it, one piece, on the reference body of each sex. No character is touched.

    blender -b --factory-startup --python-exit-code 1 --python parts/leg_foot.py -- <male|female> <out.json>

The leg is at level M and the foot at level C: both have 12 sides at the ankle, so the two rings become one and every face stays a quad.
The ring stays where the leg has it; the foot above the instep goes to it. Length, turn of the toes and place are those of the foot
of the reference, the sole is on the floor, and the accents of foot_attach.py are on. Left leg, in metres.
"""
import json
import os
import sys

import numpy as np
from mathutils import Matrix

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import leg as legs
from body import match, real_body
from fit import outwards
from foot import real_foot, woman
from foot_attach import accents
from limb import STRENGTH, lay, plan, quality, reference

BENDS = {"down 40": 40, "up 20": -20}


def leg(sex):
    """The leg on its reference: points, quads, zones, rows, and the joints: hip, knee, ankle."""
    skin, joints = reference("leg", sex, "realistic"), legs.real_leg(sex)[2]
    points, faces, zone, rows = plan("leg", "M", sex)
    at, faces, _ = lay("leg", points, faces, rows, skin, STRENGTH, sex)
    h = 1 + np.where(at[:, 2] < 0, at[:, 2] / skin.sizes[0], at[:, 2] / skin.sizes[1])
    return legs.Line(joints).back(h, np.c_[-at[:, 1], at[:, 0]]), faces, zone, rows, joints


def outline(u, w):
    """Of a left foot, `u` across to the outside and `w` from heel to toes: the length, and the middle of the heel and of the ball."""
    long = np.ptp(w)
    t = (w - w.min()) / long
    middle = lambda on: (u[on].min() + u[on].max()) / 2
    return long, middle(t < .15), middle((t > .60) & (t < .75))


def stand(sex):
    """Where the foot of the reference stands: its length, the directions across and ahead, and the place of the back of the heel."""
    body = real_body(sex)[0]
    v = body[(body[:, 0] > 0) & (body[:, 0] < .35) & (body[:, 2] < .06)]
    model = real_foot()[0]
    if sex == "female":
        model = woman(model)
    model = model[model[:, 2] < .25]
    _, heel, ball = outline(model[:, 0], model[:, 1])
    turn = 0.
    for _ in range(8):              # turned until heel and ball lie to each other as in the foot the plan was fitted to
        aside, ahead = np.array([np.cos(turn), np.sin(turn)]), np.array([np.sin(turn), -np.cos(turn)])
        long, back, front = outline(v[:, :2] @ aside, v[:, :2] @ ahead)
        turn += np.arctan((front - back - long * (ball - heel)) / (.6 * long))      # .6: from heel to ball, over the length
    across = (back - long * heel + front - long * ball) / 2
    return long, aside, ahead, across * aside + (v[:, :2] @ ahead).min() * ahead


def build(sex):
    """Points, quads, zones; then what the bend needs: the points of the leg, the ankle joint and the direction across the foot."""
    at, faces, zone, rows, joints = leg(sex)
    with open(os.path.join(HERE, "foot.json")) as fh:
        foot = json.load(fh)["C"]
    p, port = np.array(foot["points"]), foot["port"]
    if sex == "female":
        p = woman(p)
    p = accents(p, foot)
    long, aside, ahead, heel = stand(sex)
    new = np.c_[heel + long * (p[:, :1] * aside + p[:, 1:2] * ahead), long * (p[:, 2] - p[:, 2].min())]
    # the port becomes the ankle ring of the leg, and what hangs from it follows, less and less down to the instep
    ring = rows["ankle"]
    both = np.r_[new, at[ring]]
    order = match(port, list(range(len(new), len(both))), both)
    move = both[order] - new[port]
    fade = (new[:, 2] / new[port][:, 2].mean() - .5).clip(0, .5) * 2
    near = np.linalg.norm(new[:, None, :2] - new[port][None, :, :2], axis=2)
    pull = 1 / (near + .02 * long) ** 3
    new = new + (pull @ move / pull.sum(1, keepdims=True)) * fade[:, None]
    # one mesh: the points of the foot after those of the leg, its port left out
    rest = [i for i in range(len(new)) if i not in port]
    again = {i: len(at) + n for n, i in enumerate(rest)}
    again |= {i: ring[j - len(new)] for i, j in zip(port, order)}
    points = np.r_[at, new[rest]]
    faces = faces + [[again[i] for i in f] for f in foot["faces"]]
    zone = zone + ["foot"] * len(foot["faces"])
    faces = outwards(points, faces)
    zone = ["seam" if set(f) & set(ring) else z for f, z in zip(faces, zone)]
    return points, faces, zone, len(at), joints[2], np.r_[aside, 0.]


def leg_foot(sex):
    return build(sex)[:3]


def main():
    sex, out = sys.argv[sys.argv.index("--") + 1:][:2]
    at, faces, zone, base, ankle, across = build(sex)
    twist, aspect = quality(at, faces)
    seam = np.array(zone) == "seam"
    print(f"LEGFOOT {sex}: {sum(len(f) - 2 for f in faces)} triangles, {sum(len(f) != 4 for f in faces)} faces not quads, {seam.sum()} quads at the seam, "
          f"twist {twist[seam].max():.0f}°, {(twist[seam] > 35).sum()} over 35°, aspect {aspect[seam].max():.1f}")
    # weights of rule P5: the ring of the seam stays with the leg, the ankle ring of the foot goes half way, the rest all the way
    share = np.zeros(len(at))
    share[base:] = 1
    share[base:base + 12] = .5          # the ankle ring: the first points of the foot after its port
    poses = {"straight": at}
    for name, degrees in BENDS.items():
        m = np.array(Matrix.Rotation(np.radians(degrees), 3, list(across)))
        poses[name] = at + share[:, None] * ((at - ankle) @ m.T + ankle - at)
    for name, p in poses.items():
        t = quality(p, faces)[0]
        folded = [(zone[i], [round(float(v), 3) for v in at[faces[i]].mean(0)]) for i in np.where(t > 90)[0]]
        print(f"   {name}: {len(folded)} quads folded on themselves, worst twist {t.max():.0f}° ({zone[t.argmax()]})", *folded)
    with open(out, "w") as f:
        json.dump(dict(points=at.tolist(), faces=faces, zone=zone, poses={k: v.tolist() for k, v in poses.items()}), f)


if __name__ == "__main__":
    main()
