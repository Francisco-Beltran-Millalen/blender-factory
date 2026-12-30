"""Rib cage and shoulders as a piece: from the edge of the ribs to the base of the neck, on the belly, with the arm on it. No character is touched.

    blender -b --factory-startup --python-exit-code 1 --python parts/chest.py -- <male|female> <out.json>

The flow comes from the reference mesh: whole strips of its quads are closed until the count is ours ([chest] in limbs.toml). Man and woman
have the same loops, each on the own skin. Writes one half with arm, belly, pelvis and leg; the other half is its mirror.
"""
import json
import os
import sys

import numpy as np
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import arm as arms
from belly import belly, trunk
from body import limb, match, muscled, real_body, swell, tree_of
from fit import outwards
from limb import LIMBS, STRENGTH, quality

# points of the reference mesh, the same in both sexes: poles where the arm begins, in front and behind; pole of the flank; a place inside the chest
ARM_FRONT, ARM_BACK, FLANK, INSIDE = 8246, 8339, 8498, 7519
PIT = .831                              # the ring at the base of the neck, height in front
ARM_ZONES = ("upper arm", "elbow", "ring", "cap", "forearm")
key = lambda a, b: (min(a, b), max(a, b))


class Mesh:
    """Quads with what is needed to walk along their loops."""

    def __init__(self, p, faces):
        self.p, self.faces, self.near, self.of, self.at = p, faces, {}, {}, {}
        for k, f in enumerate(faces):
            for i in range(4):
                self.near.setdefault(f[i], set()).update((f[i - 1], f[(i + 1) % 4]))
                self.at.setdefault(f[i], set()).add(k)
                self.of.setdefault(key(f[i - 1], f[i]), []).append(k)

    def middle(self, i):
        return abs(self.p[i][0]) < .0008

    def walk(self, a, b, stop=lambda i: False):
        """Straight on from a over b, until a pole, a border or the start."""
        path = [a, b]
        while len(path) < 200 and not stop(b) and len(self.near[b]) == 4:
            beside = {i for k in self.at[a] & self.at[b] for i in self.faces[k]}
            on = [i for i in self.near[b] if i not in beside]
            if len(on) != 1:
                break
            a, b = b, on[0]
            path.append(b)
            if b == path[0]:
                break
        return path

    def beside(self, path, towards):
        """The next loop beside a loop, on the side of a place."""
        out = []
        for a, b in zip(path, path[1:]):
            f = self.faces[min(self.of[key(a, b)], key=lambda k: np.linalg.norm(self.p[self.faces[k]].mean(0) - towards))]
            i = f.index(a)
            out.append(f[i - 1] if f[(i + 1) % 4] == b else f[(i + 1) % 4])
        return out + [next(i for i in f if i not in (a, b, out[-1]))]


def region(m):
    """The faces between belly, neck and arm, and the three loops that bound them."""
    p = m.p
    ways = sorted((w for w in (m.walk(ARM_FRONT, i) for i in m.near[ARM_FRONT]) if w[-1] == ARM_BACK), key=len)
    ring = ways[1] + ways[0][::-1][1:]
    for _ in range(2):
        ring = m.beside(ring, p[ring].mean(0) + [.05, 0, -.08])
    ways = [w for w in (m.walk(FLANK, i, m.middle) for i in m.near[FLANK]) if m.middle(w[-1])]
    low = m.beside(ways[0][::-1] + ways[1][1:], np.array([.04, 0, .3]))
    if p[low[0]][1] > p[low[-1]][1]:
        low = low[::-1]                         # from the front to the back
    pit = min((i for i in m.near if m.middle(i) and p[i][1] < 0), key=lambda i: abs(p[i][2] - PIT))
    neck = m.walk(pit, next(i for i in m.near[pit] if not m.middle(i)), m.middle)
    wall = {key(a, b) for loop in (ring, low, neck) for a, b in zip(loop, loop[1:])}
    seed = next(iter(m.at[INSIDE]))
    got, todo = {seed}, [seed]
    while todo:
        f = m.faces[todo.pop()]
        new = {k for i in range(4) if key(f[i - 1], f[i]) not in wall for k in m.of[key(f[i - 1], f[i])]} - got
        got |= new
        todo += new
    return Mesh(p, [m.faces[k] for k in sorted(got)]), dict(arm=ring, belly=low, neck=neck)


def strips(m, loops):
    """Every strip of quads of the region: where it begins, where it ends, its edges and faces."""
    sides = {key(a, b): name for name, loop in loops.items() for a, b in zip(loop, loop[1:])}
    side = lambda e: sides.get(e, "breast bone" if m.p[e[0]][1] < 0 else "spine")
    seen, out = set(), []
    for e in sorted(m.of, key=lambda e: len(m.of[e])):
        if e in seen:
            continue
        edges, faces, closed, k = [e], [], len(m.of[e]) == 2, m.of[e][0]
        while True:
            faces.append(k)
            f = m.faces[k]
            e2 = key(*[i for i in f if i not in edges[-1]])
            if e2 == e:
                break
            edges.append(e2)
            on = [n for n in m.of[e2] if n != k]
            if not on:
                break
            k = on[0]
        seen |= set(edges)
        out.append(dict(ends=("arm ring",) * 2 if closed else (side(edges[0]), side(edges[-1])), edges=edges, faces=faces))
    return out


def chosen(m, all_strips, d):
    """The strips that stay, by the numbers in limbs.toml."""
    keep = []

    def pick(a, b, where, places):
        for place in places:
            of = [s for s in all_strips if set(s["ends"]) == {a, b} and s not in keep]
            end = lambda s: m.p[list(s["edges"][0 if s["ends"][0] == a else -1])].mean(0) * 1000
            keep.append(min(of, key=lambda s: abs(where(end(s)) - place)))
    arm = m.p[[i for s in all_strips for n, e in ((0, 0), (1, -1)) if s["ends"][n] == "arm" for i in s["edges"][e]]].mean(0) * 1000
    pick("belly", "arm", lambda p: p[1], d["flank"])
    pick("belly", "neck", lambda p: p[0] if p[1] < 0 else -999, d["front"])
    pick("belly", "neck", lambda p: p[0] if p[1] > 0 else -999, d["back"])
    pick("breast bone", "arm", lambda p: p[2], d["under"])
    pick("arm", "neck", lambda p: np.degrees(np.arctan2(p[1] - arm[1], p[2] - arm[2])), d["sleeve"])
    pick("spine", "neck", lambda p: p[2], d["fold"])
    pick("breast bone", "spine", lambda p: p[2], d["rings"])
    pick("arm ring", "arm ring", lambda p: 0, [0])
    return keep


def closed(m, all_strips, keep):
    """The quads where two strips that stay cross, and the points of the reference that became one, for each point."""
    parent = {i: i for i in m.near}

    def root(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i
    for s in all_strips:
        if s not in keep:
            for a, b in s["edges"]:
                parent[root(a)] = root(b)
    times = {}
    for s in keep:
        for k in s["faces"]:
            times[k] = times.get(k, 0) + 1
    quads = [[root(i) for i in m.faces[k]] for k, n in times.items() if n == 2]
    names = {r: n for n, r in enumerate(sorted({i for q in quads for i in q}))}
    groups = [[] for _ in names]
    for i in m.near:
        if root(i) in names:
            groups[names[root(i)]].append(i)
    return [[names[i] for i in q] for q in quads], groups, lambda loop: list(dict.fromkeys(names[root(i)] for i in loop))


def spread(at, quads, onto, still, middle, times):
    """The points evenly spread on the skin; those of `middle` stay on the middle line."""
    near = {}
    for q in quads:
        for i in range(4):
            near.setdefault(q[i], set()).update((q[i - 1], q[(i + 1) % 4]))
    for _ in range(times):
        old = at.copy()
        for i in set(near) - still:
            beside = [j for j in near[i] if i not in middle or j in middle]
            at[i] = onto((old[i] + old[beside].mean(0)) / 2) * ([0, 1, 1] if i in middle else [1, 1, 1])
    return at


def breast(at, quads, tree, spec):
    """A ring of quads set into the flow round the breast, and the net inside it drawn to its round outline.

    Gives the points, the quads and the points that have their place."""
    (x, z, wide, high, inner), (left, right, bottom, top) = spec["outline"], spec["quads"]
    mid = at[np.array(quads)].mean(1)
    inside = [k for k in range(len(quads)) if left < mid[k, 0] < right and bottom < mid[k, 2] < top and mid[k, 1] < -.03]
    edge = {}
    for k in inside:
        for i in range(4):
            a, b = quads[k][i - 1], quads[k][i]
            if edge.pop((b, a), None) is None:
                edge[a, b] = k
    on = dict(edge.keys())
    border = [next(iter(on))]
    while on.get(border[-1]) is not None and len(border) <= len(on):
        border.append(on[border[-1]])
        if border[-1] == border[0]:
            break
    border = border[:-1]
    count = {i: sum(i in quads[k] for k in inside) for i in border}
    corners = [n for n, i in enumerate(border) if count[i] == 1]
    if len(border) != len(on) or len(corners) != 4:
        sys.exit(f"the breast takes {len(inside)} quads with {len(corners)} corners: 4 needed")
    # corners on the diagonals, the rest evenly between them, on the ellipse of the outline
    flat = lambda i: np.arctan2((at[i][2] - z) / high, (at[i][0] - x) / wide)
    border = border[corners[0]:] + border[:corners[0]]
    corners = [c - corners[0] for c in corners] + [len(border)]
    first = np.round((flat(border[0]) - np.pi / 4) / (np.pi / 2)) * np.pi / 2 + np.pi / 4
    way = np.sign(sum(np.sin(flat(b) - flat(a)) for a, b in zip(border, border[1:] + border[:1])))
    angle = np.concatenate([first + way * np.pi / 2 * (n + np.arange(b - a) / (b - a)) for n, (a, b) in enumerate(zip(corners, corners[1:]))])
    front = lambda u, v: np.array(tree.ray_cast(Vector((u, -5, v)), Vector((0, 1, 0)))[0])
    at, twin = list(at), {}
    for i, a in zip(border, angle):
        at[i] = front(x + wide * np.cos(a), z + high * np.sin(a))
        twin[i] = len(at)
        at.append(front(x + inner * wide * np.cos(a), z + inner * high * np.sin(a)))
    quads = [[twin.get(i, i) for i in q] if k in inside else q for k, q in enumerate(quads)]
    quads += [[a, b, twin[b], twin[a]] for a, b in zip(border, border[1:] + border[:1])]
    near = {}
    for k in inside:
        for i in range(4):
            near.setdefault(quads[k][i], set()).update((quads[k][i - 1], quads[k][(i + 1) % 4]))
    net = [i for i in near if i not in twin.values()]
    for _ in range(40):
        for i in net:
            at[i] = np.mean([at[j] for j in near[i]], 0)
    for i in net:
        at[i] = front(at[i][0], at[i][2])
    return np.array(at), quads, inside + list(range(len(quads) - len(border), len(quads))), set(border) | set(twin.values()) | set(net)


def chest(sex):
    """Everything below, and the chest with the arm: points, quads, zones, the points of the arm, those that never follow it, the neck."""
    d = LIMBS["chest"]
    plan_body, plan_faces = real_body("female")
    half = [f for f in plan_faces if len(f) == 4 and plan_body[f][:, 0].min() > -.0014]
    m, loops = region(Mesh(plan_body / plan_body[:, 2].max(), half))
    every = strips(m, loops)
    quads, groups, short = closed(m, every, chosen(m, every, d))
    body, body_faces = real_body(sex)
    tall = body[:, 2].max()
    body = body / tall
    tree = tree_of(muscled(body * tall, body_faces, tall, STRENGTH, trunk(sex)) / tall, body_faces)
    onto = lambda p: np.array(tree.find_nearest(Vector(p))[0])
    p = []
    for g in groups:
        inner = [i for i in g if m.middle(i)]
        p.append(onto(body[inner or g].mean(0)) * ([0, 1, 1] if inner else [1, 1, 1]))
    p = np.array(p)
    ring, low, neck = short(loops["arm"]), short(loops["belly"]), short(loops["neck"])
    # on the belly and on the arm
    at, faces, zone, rows, _ = belly(sex)
    below = len(at)
    arm, arm_quads, arm_zone, root = limb("arm", sex, STRENGTH)
    arm = arm / tall
    root = match(ring, [len(p) + i for i in root], np.r_[p, arm])
    if len(low) != 13 or len(ring) != 10:
        sys.exit(f"{len(low)} points on the belly, {len(ring)} round the arm: 13 and 10 needed")
    same = {a: b for a, b in zip(low, rows[-1])} | {a: below + b for a, b in zip(ring, root)}
    all_points = np.r_[at, p, arm]
    now = lambda i: same.get(i, below + i)
    new = [[now(i) for i in q] for q in quads]
    zone = zone + ["hole" if set(q) & set(ring) else "chest" for q in quads] + arm_zone
    at_faces, arm_faces = faces, [[below + len(p) + i for i in f] for f in arm_quads]
    faces = at_faces + new + arm_faces
    still = {same[i] for i in low} | {now(i) for i in neck} | {i for f in arm_faces for i in f} - {same[i] for i in ring}       # the ring of the arm moves too: the floor of the armpit was crushed against it
    middle = {below + n for n, g in enumerate(groups) if any(m.middle(i) for i in g)} | {i for i in rows[-1] if abs(at[i][0]) < 1e-6}
    all_points = spread(all_points, new + arm_faces, onto, still, middle, d["relax"])
    if "breast" in d[sex]:
        all_points, ringed, soft, placed = breast(all_points, new, tree, d[sex]["breast"])
        all_points = spread(all_points, ringed + arm_faces, onto, still | placed, middle, d["relax"])
        start = len(at_faces)
        faces = at_faces + ringed + arm_faces
        zone = zone[:start] + ["breast" if k in soft else "hole" if set(q) & {same[i] for i in ring} else "chest" for k, q in enumerate(ringed)] + arm_zone
        new = ringed
    used = sorted({i for f in faces for i in f})
    again = {i: n for n, i in enumerate(used)}
    faces = outwards(all_points[used], [[again[i] for i in f] for f in faces])
    limb_points = [again[below + len(p) + i] for i in range(len(arm))]
    free = np.zeros(len(used))
    free[[again[i] for i in {i for q in new for i in q} - still - {same[i] for i in ring}]] = 1
    free[[again[now(i)] for i in neck]] = .3
    at = swell(all_points[used], faces, tree, free)
    return at, faces, zone, limb_points, below, [again[now(i)] for i in neck]


def follows(at, faces, zone, below, joints, d):
    """The points that turn whole with the arm. The border is slanted: `top` along the arm on the shoulder, `pit` further out on the armpit."""
    limb = {i for f, z in zip(faces, zone) if z in ARM_ZONES and at[f][:, 2].min() > .42 and at[f][:, 0].min() > .085 for i in f}
    limb |= {i for i in range(below, len(at)) if at[i, 0] > .1}
    along = (joints[1] - joints[0]) / np.linalg.norm(joints[1] - joints[0])
    up = np.array([1, 0, 0]) - along[0] * along
    up /= np.linalg.norm(up)
    out = []
    for i in sorted(limb):
        t = (at[i] - joints[0]) @ along
        round_ = at[i] - joints[0] - t * along
        high = (1 + round_ @ up / max(np.linalg.norm(round_), 1e-9)) / 2
        if t > d["pit"] + (d["top"] - d["pit"]) * high:
            out.append(i)
    return out


def main():
    sex, out = sys.argv[sys.argv.index("--") + 1:][:2]
    at, faces, zone, arm, below, neck = chest(sex)
    mine = np.isin(zone, ("chest", "breast", "hole"))
    twist, aspect = quality(at, faces)
    near, edge = {}, {}
    for f in faces:
        for i in range(4):
            near.setdefault(f[i], set()).update((f[i - 1], f[(i + 1) % 4]))
            edge[key(f[i - 1], f[i])] = edge.get(key(f[i - 1], f[i]), 0) + 1
    border = {i for e, n in edge.items() if n == 1 for i in e}
    poles = [(len(near[i]), np.round(at[i], 3).tolist()) for i in range(below, len(at)) if i not in border and i not in arm and len(near[i]) != 4]
    print(f"CHEST {sex}: {2 * mine.sum()} quads in the whole, neck of {2 * len(neck) - 2}, twist {twist[mine].max():.0f}°, {(twist[mine] > 35).sum()} over 35° in the half, "
          f"aspect {aspect[mine].max():.1f}, more than two faces on an edge: {sum(n > 2 for n in edge.values())}")
    print("   poles in the half:", *poles)
    for i in np.where(mine & (twist > 35))[0]:
        print(f"   {zone[i]} {twist[i]:.0f}° at", np.round(at[faces[i]].mean(0), 3))
    joints = arms.real_arm(sex)[2] / real_body(sex)[0][:, 2].max()
    d = LIMBS["chest"][sex]["weights"]
    fixed = follows(at, faces, zone, below, joints, d)
    with open(out, "w") as f:
        json.dump(dict(points=at.tolist(), faces=faces, zone=zone, arm=fixed, below=below, still=list(range(below - 13 * d["give"])), neck=neck, reach=d["forward"], joints=joints.tolist()), f)


if __name__ == "__main__":
    main()
