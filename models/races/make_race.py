"""Builds a race from the hand-sculpted goblin. The goblin gives the topology, hands, feet, UVs and weights; a MakeHuman body (CC0)
only says where the surface is; `races.toml` says how the race differs.

    blender -b goblin/goblin.blend --python races/make_race.py -- orc [out.blend]      (from models/)

Steps: 1 body of the race, in the goblin's rest pose. 2 goblin carried bone by bone to that skeleton. 3 body settled on the surface,
keeping the edge flow (Laplacian). 4 face: landmarks (`face_points.json`), then surface, mixed with the goblin's own face. 5 `sculpt`
moves from the recipe. 6 ears, tusks and the parts of `parts.py`.
"""
import gzip
import json
import math
import os
import sys
import tomllib

import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.dont_write_bytecode = True
DATA = os.path.join(HERE, "..", "work", "vendor", "mpfb", "repo", "src", "mpfb", "data")
RIG = os.path.join(HERE, "goblin_bones.json")
SIDES = ("Left", "Right")
BALL = list(range(550, 587))      # the goblin's eyeball


# ---------------------------------------------------------------- the body of the race
def read_base():
    verts, faces, groups, name = [], [], {}, ""
    for line in open(os.path.join(DATA, "3dobjs", "base.obj")):
        if line.startswith("v "):
            verts.append([float(t) for t in line.split()[1:4]])
        elif line.startswith("g "):
            name = line.split()[1]
        elif line.startswith("f "):
            ids = [int(t.split("/")[0]) - 1 for t in line.split()[1:]]
            if name == "body":
                faces.append(ids)
            elif name.startswith("joint"):
                groups.setdefault(name[6:], set()).update(ids)
    return np.array(verts), faces, {k: sorted(v) for k, v in groups.items()}


def add_target(v, name, weight):
    with gzip.open(os.path.join(DATA, "targets", name + ".target.gz"), "rt") as fh:
        for line in fh:
            p = line.split()
            if len(p) == 4 and p[0].isdigit():
                v[int(p[0])] += weight * np.array([float(t) for t in p[1:]])


def race_body(recipe):
    base, faces, joints = read_base()
    v = base.copy()
    for name, weight in recipe["targets"].items():
        for side in ("l-", "r-") if "*" in name else ("",):
            add_target(v, name.replace("*", side), weight)
    v = np.stack([v[:, 0], -v[:, 2], v[:, 1]], 1) * 0.1 * np.array(recipe.get("wide", (1, 1, 1)))
    return v, faces, {k: v[ids].mean(0) for k, ids in joints.items()}


MH_BONES = {"pelvis": "Hips", "spine_01": "Spine", "spine_02": "Spine", "spine_03": "Chest", "neck_01": "Neck", "head": "Head"}
for _s, _l in zip(SIDES, "lr"):
    MH_BONES.update({f"clavicle_{_l}": _s + "Shoulder", f"upperarm_{_l}": _s + "UpperArm", f"lowerarm_{_l}": _s + "LowerArm", f"hand_{_l}": _s + "Hand",
                     f"thigh_{_l}": _s + "UpperLeg", f"calf_{_l}": _s + "LowerLeg", f"foot_{_l}": _s + "Foot", f"ball_{_l}": _s + "Toes"})


def mh_weights(count):
    table = json.load(open(os.path.join(DATA, "rigs", "standard", "weights.game_engine.json")))["weights"]
    names = sorted(set(MH_BONES.values()))
    w = np.zeros((count, len(names)))
    for bone, pairs in table.items():
        if bone == "Root":
            continue
        ours = MH_BONES.get(bone) or ("LeftHand" if bone.endswith("_l") else "RightHand")
        for i, x in pairs:
            w[i, names.index(ours)] += x
    return names, w / np.maximum(w.sum(1, keepdims=True), 1e-9)


def turn(a, b):
    """The smallest rotation that takes direction a to direction b."""
    return np.array(Vector(a).rotation_difference(Vector(b)).to_matrix())


def tilt(direction, out, side):
    """`direction` opened `out` degrees away from the body, in the frontal plane."""
    c, s = math.cos(math.radians(out)), math.sin(math.radians(out)) * side
    x, y, z = direction
    return np.array([x * c - z * s, y, x * s + z * c])


def pose_like_goblin(v, joints, bones, recipe):
    """Limbs of the body turned to the goblin's rest directions. Returns the vertices, the skeleton and the main bone of each vertex."""
    names, w = mh_weights(len(v))
    j = {}
    for s, l, sign in (("Left", "l", 1), ("Right", "r", -1)):
        if joints[l + "-shoulder"][0] * sign < 0:
            raise SystemExit("sides swapped")
        j.update({s + "UpperArm": joints[l + "-shoulder"], s + "LowerArm": joints[l + "-elbow"], s + "Hand": joints[l + "-hand"],
                  s + "UpperLeg": joints[l + "-upper-leg"], s + "LowerLeg": joints[l + "-knee"], s + "Foot": joints[l + "-ankle"], s + "Toes": joints[l + "-foot-1"]})
    motion = {n: (np.eye(3), np.zeros(3)) for n in names}      # x -> R x + t
    out = dict(j)
    for s, sign in zip(SIDES, (1, -1)):
        for chain, open_by in ((("UpperArm", "LowerArm", "Hand"), recipe.get("arms_out", 0)), (("UpperLeg", "LowerLeg", "Foot"), recipe.get("legs_out", 0))):
            at = j[s + chain[0]].copy()
            for a, b in zip(chain, chain[1:]):
                p, q = j[s + a], j[s + b]
                want = tilt(np.subtract(bones[s + b][0], bones[s + a][0]), open_by, sign)
                d = (q - p) / np.linalg.norm(q - p)
                r = turn(q - p, want) @ (np.eye(3) + (recipe.get("length", {}).get(a, 1) - 1) * np.outer(d, d))
                motion[s + a] = (r, at - r @ p)
                out[s + a] = at.copy()
                at = r @ (q - p) + at
            end = s + chain[2]
            out[end] = at.copy()
            if chain[2] == "Foot":
                motion[end] = motion[s + "Toes"] = (np.eye(3), at - j[end])
                out[s + "Toes"] = j[s + "Toes"] + at - j[end]
            else:
                r = turn(d, want)
                motion[end] = (r, at - r @ j[end])
    posed = np.zeros_like(v)
    for k, n in enumerate(names):
        r, t = motion[n]
        posed += w[:, k:k + 1] * (v @ r.T + t)
    lost = w.sum(1) < 0.5
    posed[lost] = v[lost]
    out.update(Hips=joints["pelvis"], Spine=joints["spine-3"], Chest=joints["spine-2"], Neck=joints["neck"], Head=joints["head"])
    return posed, out, np.array(names)[w.argmax(1)]


# ---------------------------------------------------------------- the goblin
FOLD = (("ShoulderHalf", "UpperArm"), ("ArmpitFix", "Chest"), ("HipFixThigh", "UpperLeg"), ("HipFixHip", "Hips"), ("HipFixSpine", "Spine"))


def goblin_weights(ob, bones):
    names = [b for b in bones]
    w = np.zeros((len(ob.data.vertices), len(names)))
    label = [g.name for g in ob.vertex_groups]
    for v in ob.data.vertices:
        for g in v.groups:
            n = label[g.group]
            for part, whole in FOLD:
                if part in n:
                    n = whole if whole in ("Chest", "Hips", "Spine") else n[:n.index(part)] + whole
                    break
            if "Ear" in n:
                n = "Head"
            if n in names:
                w[v.index, names.index(n)] += g.weight
    return names, w / np.maximum(w.sum(1, keepdims=True), 1e-9)


NEXT = {"Hips": "Spine", "Spine": "Chest", "Chest": "Neck", "Neck": "Head"}
for _s in SIDES:
    NEXT.update({_s + "UpperArm": _s + "LowerArm", _s + "LowerArm": _s + "Hand", _s + "UpperLeg": _s + "LowerLeg", _s + "LowerLeg": _s + "Foot", _s + "Foot": _s + "Toes"})


def axis_radius(points, a, b):
    d = (b - a) / np.linalg.norm(b - a)
    t = (points - a) @ d
    keep = (t > 0.15 * np.linalg.norm(b - a)) & (t < 0.85 * np.linalg.norm(b - a))
    r = points - a - t[:, None] * d
    return np.median(np.linalg.norm(r[keep], axis=1)) if keep.any() else 1.0


def carry(p, w, names, bones, race, body, body_bone, recipe, head):
    """Each vertex follows its bones: along the bone by its new length, across it by the new thickness."""
    main = np.array(names)[w.argmax(1)]
    result = np.zeros_like(p)
    foot = recipe.get("foot", 1.0) * np.linalg.norm(race["LeftToes"] - race["LeftFoot"]) / np.linalg.norm(bones["LeftToes"][0] - bones["LeftFoot"][0])
    fore = np.linalg.norm(race["LeftHand"] - race["LeftLowerArm"]) / np.linalg.norm(bones["LeftHand"][0] - bones["LeftLowerArm"][0])
    for k, n in enumerate(names):
        if not w[:, k].any():
            continue
        a = bones[n][0]
        if n == "Head":
            moved = (p - head[0]) * head[1] + head[2]
        elif n.endswith(("Hand", "Foot", "Toes")):
            s = foot if not n.endswith("Hand") else recipe.get("hand", 1.0) * fore
            if n.endswith("Toes"):
                n = n[:-4] + "Foot"
                a = bones[n][0]
            moved = (p - a) * s * (np.array(recipe.get("foot_shape", (1, 1, 1))) if n.endswith("Foot") else np.array(recipe.get("hand_shape", (1, 1, 1)))) + race[n]
        elif n.endswith("Shoulder"):
            c = n.replace("Shoulder", "UpperArm")
            s = np.linalg.norm(race[c] - race["Neck"]) / np.linalg.norm(bones[c][0] - bones["Neck"][0])
            moved = (p - bones[c][0]) * s + race[c]
        else:
            b, a2, b2 = bones[NEXT[n]][0], race[n], race[NEXT[n]]
            d, d2 = (b - a) / np.linalg.norm(b - a), (b2 - a2) / np.linalg.norm(b2 - a2)
            r = turn(d, d2)
            t = (p - a) @ d
            thick = axis_radius(body[body_bone == n], a2, b2) / max(axis_radius(p[main == n], a, b), 1e-6)
            across = p - a - t[:, None] * d
            moved = a2 + (t * np.linalg.norm(b2 - a2) / np.linalg.norm(b - a))[:, None] * d2 + (across @ r.T) * thick
        result += w[:, k:k + 1] * moved
    return result


# ---------------------------------------------------------------- fitting
def laplacian(count, faces):
    m = np.zeros((count, count))
    for f in faces:
        for a, b in zip(f, f[1:] + f[:1]):
            m[a, b] = m[b, a] = 1
    return np.diag(m.sum(1)) - m


def settle(p, lap, pull, targets, seam):
    """Least squares: keep the shape of the neighbourhood, go to the targets as hard as `pull` says, stay on the seam."""
    a = lap.T @ lap + np.diag(pull)
    out = np.empty_like(p)
    for c in range(3):
        m, b = a.copy(), lap.T @ (lap @ p[:, c]) + pull * targets[:, c]
        if c == 0:
            m[np.diag_indices_from(m)] += np.where(seam, 1e6, 0)
            b[seam] = 0
        out[:, c] = np.linalg.solve(m, b)
    out[seam, 0] = 0
    return out


def normals(p, faces):
    n = np.zeros_like(p)
    for f in faces:
        k = np.cross(p[f[2]] - p[f[0]], p[f[-1]] - p[f[1]])
        n[f] += k
    return n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)


def surface(body, faces, keep):
    faces = [f for f in faces if all(keep[i] for i in f)]
    return BVHTree.FromPolygons([Vector(v) for v in body], faces)


def closest(tree, p, n, reach):
    """Nearest point of the surface that looks the same way."""
    best = None
    for hit, normal, _, dist in tree.find_nearest_range(Vector(p), reach):
        if normal.dot(Vector(n)) > 0.35 and (best is None or dist < best[1]):
            best = (np.array(hit), dist)
    return best[0] if best else None


def spline(source, target):
    """Thin plate map in space through the pairs."""
    n = len(source)
    k = np.linalg.norm(source[:, None] - source[None], axis=2) + 1e-4 * np.eye(n)
    side = np.hstack([np.ones((n, 1)), source])
    m = np.block([[k, side], [side.T, np.zeros((4, 4))]])
    c = np.linalg.solve(m, np.vstack([target, np.zeros((4, 3))]))
    return lambda p: np.linalg.norm(p[:, None] - source[None], axis=2) @ c[:n] + np.hstack([np.ones((len(p), 1)), p]) @ c[n:]


def relax(p, lap, weight, turns, seam):
    """Rounds off corners and keeps the volume (Taubin): a step towards the middle of the neighbours, a slightly longer one back."""
    step = lap / np.diag(lap)[:, None]
    for _ in range(turns):
        p = p - weight[:, None] * (step @ p)
        p[seam, 0] = 0
        p = p + 0.86 * weight[:, None] * (step @ p)
        p[seam, 0] = 0
    return p


def crossings(p, faces):
    """Pairs of faces that cut each other, the mirrored half included."""
    n, m = len(p), len(faces)
    other = [i if abs(p[i, 0]) < 1e-6 else i + n for i in range(n)]
    both = faces + [[other[i] for i in f[::-1]] for f in faces]
    tree = BVHTree.FromPolygons([Vector(v) for v in np.vstack([p, p * [-1, 1, 1]])], both)
    return [(a % m, b % m) for a, b in tree.overlap(tree) if a < b and not set(both[a]) & set(both[b])]


def untangle(p, lap, faces, seam, fixed, turns=60):
    """Where faces go through each other (a thick arm in the ribs, a short neck in the jaw) only those faces are relaxed until none do."""
    step = lap / np.diag(lap)[:, None]
    near = lap != 0
    for turn_ in range(turns):
        pairs = crossings(p, faces)
        if not pairs:
            break
        zone = np.zeros(len(p))
        zone[[i for pair in pairs for f in pair for i in faces[f]]] = 1
        if turn_ > 15:
            zone = np.maximum(zone, 0.5 * (near @ zone > 0))
        zone[fixed] = 0
        p = p - 0.35 * zone[:, None] * (step @ p)
        p[seam, 0] = 0
    print("RACE untangled in", turn_, "turns, left", len(crossings(p, faces)))
    return p


def smooth(x):
    x = np.clip(x, 0, 1)
    return x * x * (3 - 2 * x)


def sculpt(p, moves, height):
    """`at` a point, `r` radii and `move` in heads; `grow` scales about the point. Mirrored by itself: only the left half exists."""
    for m in moves:
        at, r = np.array(m["at"], float), np.array(m["r"], float)
        fall = np.exp(-(((p - at) / r) ** 2).sum(1) * 1.5)[:, None]
        if "grow" in m:
            p = p + fall * (p - at) * (np.array(m["grow"], float) - 1)
        if "move" in m:
            p = p + fall * np.array(m["move"], float)
    return p


def exaggerate(p, w, names, race, recipe):
    """Style on top of anatomy. `bulk`: per bone, a list of [place along it 0-1, reach, times wider, times deeper].
    `box`: per bone, 0 keeps the round section and 1 makes it square."""
    bulk, box = recipe.get("bulk", {}), recipe.get("box", {})
    out = np.zeros_like(p)
    for k, n in enumerate(names):
        short = n.replace("Left", "").replace("Right", "")
        if n not in NEXT or (short not in bulk and short not in box):
            out += w[:, k:k + 1] * p
            continue
        a, b = race[n] * 1.0, race[NEXT[n]] * 1.0
        d = (b - a) / np.linalg.norm(b - a)
        side = np.array([1.0, 0, 0]) - d[0] * d
        side /= np.linalg.norm(side)
        deep = np.cross(d, side)
        r = p - a
        t, x, y = r @ d, r @ side, r @ deep
        u = t / np.linalg.norm(b - a)
        mine = w[:, k] > 0.5
        mid = np.median(y[mine]) if short in ("Hips", "Spine", "Chest") else 0.0
        y = y - mid
        sx = sy = 1.0
        for at, reach, wide, thick in bulk.get(short, []):
            bell = np.exp(-(((u - at) / reach) ** 2))
            sx, sy = sx + (wide - 1) * bell, sy + (thick - 1) * bell
        x, y = x * sx, y * sy
        if short in box and mine.any():
            ex, ey = x / np.percentile(np.abs(x[mine]), 90), y / np.percentile(np.abs(y[mine]), 90)
            square = np.maximum((np.abs(ex) ** 6 + np.abs(ey) ** 6) ** (1 / 6), 1e-6)
            f = 1 + box[short] * (np.hypot(ex, ey) / square - 1)
            x, y = x * f, y * f
        out += w[:, k:k + 1] * (a + t[:, None] * d + x[:, None] * side + (y + mid)[:, None] * deep)
    return out


# ---------------------------------------------------------------- everything together
def build(name):
    recipe = tomllib.load(open(os.path.join(HERE, "races.toml"), "rb"))[name]
    bones = {k: np.array(v) for k, v in json.load(open(RIG)).items()}
    ob = bpy.data.objects["Goblin"]
    p0 = np.array([ob.matrix_world @ v.co for v in ob.data.vertices])
    faces = [list(f.vertices) for f in ob.data.polygons]
    seam = np.abs(p0[:, 0]) < 1e-4
    names, w = goblin_weights(ob, bones)
    raw, mh_faces, joints = race_body(recipe)
    body, race, body_bone = pose_like_goblin(raw, joints, bones, recipe)

    pairs = {int(a): b for a, b in json.load(open(os.path.join(HERE, "face_points.json"))).items()}
    g_ids, m_ids = np.array(list(pairs)), np.array(list(pairs.values()))
    chin, crown = 34, 39
    size = (body[pairs[44], 2] - body[pairs[chin], 2]) / (p0[crown, 2] - p0[chin, 2])
    head_scale = recipe.get("head", 1.0)
    pivot_g, pivot_m = bones["Head"][0], race["Head"]
    # the goblin's head put on the race's neck
    own_centre = p0[[chin, crown, 49, 815]].mean(0)
    mh_centre = body[[pairs[chin], pairs[44], pairs[49], pairs[815]]].mean(0)
    head = (own_centre, size * np.array(recipe.get("goblin_head_shape", (1, 1, 1))), mh_centre)
    p = carry(p0, w, names, bones, race, body, body_bone, recipe, head)

    lap = laplacian(len(p), faces)
    k = {n: i for i, n in enumerate(names)}
    head_w, hand_w = w[:, k["Head"]], w[:, k["LeftHand"]]
    foot_w = w[:, k["LeftFoot"]] + w[:, k["LeftToes"]]
    arm = w[:, [k["LeftUpperArm"], k["LeftLowerArm"], k["LeftHand"]]].sum(1)
    leg = w[:, [k["LeftUpperLeg"], k["LeftLowerLeg"]]].sum(1) + foot_w
    free = smooth(1 - 1.6 * np.maximum.reduce([hand_w, foot_w, head_w]))
    used = np.zeros(len(body), bool)
    used[[i for f in mh_faces for i in f]] = True
    is_arm = np.char.find(body_bone, "Arm") >= 0
    is_leg = np.char.find(body_bone, "Leg") >= 0
    left = body[:, 0] > -0.002
    not_hand = np.char.find(body_bone, "Hand") < 0
    trees = dict(arm=surface(body, mh_faces, left & not_hand & (is_arm | (np.char.find(body_bone, "Shoulder") >= 0) | (body_bone == "Chest"))),
                 leg=surface(body, mh_faces, left & (is_leg | (body_bone == "Hips") | (np.char.find(body_bone, "Foot") >= 0))),
                 trunk=surface(body, mh_faces, (body[:, 0] > -0.03) & not_hand & (np.char.find(body_bone, "LowerArm") < 0) & (np.char.find(body_bone, "LowerLeg") < 0)))
    where = np.where(arm > 0.6, "arm", np.where(leg > 0.6, "leg", "trunk"))
    reach = 0.12
    for grip in (0.05, 0.15, 0.4, 1.0, 2.0, 2.0):
        n = normals(p, faces)
        target, pull = p.copy(), np.zeros(len(p))
        for i in range(len(p)):
            if free[i] > 0.02:
                hit = closest(trees[where[i]], p[i], n[i], reach)
                if hit is not None:
                    target[i], pull[i] = hit, grip * free[i]
        pull += (1 - free) * 4
        p = settle(p, lap, pull, target, seam)

    settled = p.copy()
    span = np.linalg.norm(race["LeftLowerArm"] - race["LeftUpperArm"])
    joint = np.exp(-(np.linalg.norm(p - race["LeftUpperArm"], axis=1) / (0.62 * span)) ** 2)
    waist = np.minimum(1, w[:, k["Spine"]] + 0.7 * w[:, k["Chest"]] + 0.6 * w[:, k["Hips"]] + w[:, k["Neck"]])
    p = relax(p, lap, 0.5 * free * np.maximum.reduce([joint, 0.7 * waist, np.full(len(p), 0.12)]), recipe.get("relax", 5), seam)
    p = exaggerate(p, w, names, race, recipe)
    p[seam, 0] = 0
    p = relax(p, lap, 0.5 * free * np.maximum(joint, waist), recipe.get("relax_after", 2), seam)      # the steps between one bone's bulk and the next

    # face: the race's human face with the goblin's edges, mixed with the goblin's own
    human = recipe.get("human_face", 0.5)
    src, dst = p0[g_ids], body[m_ids]
    off = np.abs(src[:, 0]) > 1e-4
    dst[~off, 0] = 0
    flip = np.array([-1, 1, 1])
    warp = spline(np.vstack([src, src[off] * flip]), np.vstack([dst, dst[off] * flip]))
    zone = head_w > 0.02
    f = p.copy()
    f[zone] = warp(p0[zone])
    head_tree = surface(body, mh_faces, (body_bone == "Head") | (body_bone == "Neck"))
    skin = smooth((np.linalg.norm(p0 - p0[[828, 825]].mean(0), axis=1) - 0.045) / 0.02) * smooth((np.linalg.norm((p0 - p0[866]) * [1, .6, 1], axis=1) - 0.02) / 0.012)
    skin *= smooth((np.linalg.norm((p0 - p0[30]) * [.35, .6, 1], axis=1) - 0.012) / 0.01)
    for grip in (0.2, 0.6, 1.0):
        n = normals(f, faces)
        target, pull = f.copy(), np.where(zone, 0.0, 50.0)
        pull += np.where(zone, (1 - skin) * 6, 0)
        for i in np.nonzero(zone & (skin > 0.05))[0]:
            hit = closest(head_tree, f[i], n[i], 0.03)
            if hit is not None:
                target[i], pull[i] = hit, pull[i] + grip * skin[i]
            else:
                pull[i] += 0.05
        f = settle(f, lap, pull, target, seam)
    mixed = p * (1 - human) + f * human
    mask = smooth(head_w * 1.25)[:, None]
    p = p * (1 - mask) + mixed * mask

    # head size about the top of the neck, then the recipe's own moves, in units of the head
    base = race["Head"] * [0, 1, 1]
    p = p + mask * (p - base) * (head_scale - 1)
    neck = smooth((w[:, k["Neck"]] + head_w + 0.35 * w[:, k["LeftShoulder"]]) * 1.0)[:, None]
    tall = p[crown, 2] - p[34, 2]
    p = p + neck * np.array(recipe.get("head_to", (0, 0, 0))) * tall       # forward and down for the hunched ones
    p = relax(p, lap, 0.5 * w[:, k["Neck"]], 4, seam)
    unit = (p[crown, 2] - p[chin, 2])
    origin = np.array([0, p[815, 1], (p[809, 2])])
    q = (p - origin) / unit
    q = sculpt(q, recipe.get("sculpt", []), unit)
    q[seam, 0] = 0
    p = q * unit + origin

    scale = recipe["height"] / (p[:, 2].max() - p[:, 2].min())
    floor = p[:, 2].min()
    fit = lambda x: (x - [0, 0, floor]) * scale
    q = sculpt(fit(p) / recipe["height"], recipe.get("body", []), 1) * recipe["height"]
    q[seam, 0] = 0
    p = q / scale + [0, 0, floor]
    if recipe.get("face_relax"):          # the goblin's wrinkles go; eyes, lips and nostrils stay
        for _ in range(recipe["face_relax"]):
            p = p - (0.4 * skin * zone)[:, None] * (lap / np.diag(lap)[:, None] @ p)
            p[seam, 0] = 0
    # the eye travels in one piece, lids and ball, so they keep fitting each other as the goblin's do
    eye = np.linalg.norm((p0 - p0[BALL].mean(0)) * [1, 0.7, 1.5], axis=1)
    core = eye < 0.044
    full = np.hstack([p0, np.ones((len(p0), 1))])
    fit_eye = np.linalg.lstsq(full[core], p[core], rcond=None)[0]
    hold = smooth((0.062 - eye) / 0.018)[:, None]
    p = p * (1 - hold) + (full @ fit_eye) * hold
    p[seam, 0] = 0
    p = untangle(p, lap, faces, seam, core)
    out = dict(name=name, recipe=recipe, p=fit(p), p0=p0, faces=faces, w=w, names=names, unit=unit * scale, origin=fit(origin), bones={a: fit(b) for a, b in race.items()}, mask=mask)
    ob.data.vertices.foreach_set("co", np.array([ob.matrix_world.inverted() @ Vector(v) for v in out["p"]]).ravel())
    away = lambda q, near: smooth((np.linalg.norm(p0 - q, axis=1) - near) / 0.014)
    few = head_w * away(p0[BALL].mean(0), 0.046) * away(p0[30], 0.035) * away(p0[376], 0.030) * away(p0[866], 0.028)       # scalp, cheeks, jaw: what may be softened
    out.update(scale=scale, trees=[trees["trunk"], trees["arm"], trees["leg"]])
    for label, kind, field, values in (("settled", "FLOAT_VECTOR", "vector", settled.ravel()), ("free", "FLOAT", "value", free), ("few", "FLOAT", "value", few),
                                       ("where", "INT", "value", np.select([where == "arm", where == "leg"], [1, 2], 0))):
        ob.data.attributes.new(label, kind, "POINT").data.foreach_set(field, values)
    # what hangs from the head follows its map: goblin head space -> race head space
    ids = np.nonzero(head_w > 0.9)[0][::3]
    out["ride"] = spline(np.vstack([p0[ids], p0[ids] * flip]) + 1e-5, np.vstack([out["p"][ids], out["p"][ids] * flip]))
    return ob, out


def main():
    args = [a for a in sys.argv[sys.argv.index("--") + 1:] if a != "--dressed"]
    name = args[0]
    ob, made = build(name)
    import parts
    parts.finish(ob, made)
    path = os.path.abspath(args[1] if len(args) > 1 else os.path.join(HERE, name + ".blend"))
    if os.path.exists(path):        # a race file may have been sculpted by hand since
        sys.exit(f"{path} exists: give another path, or move it away yourself")
    bpy.ops.wm.save_as_mainfile(filepath=path)
    print("RACE", name, "saved", path)


if __name__ == "__main__":
    main()
