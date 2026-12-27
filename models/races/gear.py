"""Heavy gear for the broad races: few pieces, thick and larger than life, each with a rim that catches the light.
Everything is measured on the body (`outfit.Body`); sizes in body heights, hair and beard in heads. The table is `[race.gear]`."""
import numpy as np

import outfit
from outfit import Body, Waist, belt, boot, hang, join3, reach, sleeve, way
from parts import add, curve, jaw_shell, shell, tube


def unit(v):
    v = np.array(v, float)
    return v / np.linalg.norm(v)


def band(outer, inner, closed):
    """Rings of points, outside and inside, made solid. `closed`: the first ring is a lid."""
    n, rows = len(outer[0]), len(outer)
    verts = [p for r in outer for p in r] + [p for r in inner for p in r]
    off, faces = n * rows, []
    for k in range(rows - 1):
        for s in range(n):
            q = [k * n + s, k * n + (s + 1) % n, (k + 1) * n + (s + 1) % n, (k + 1) * n + s]
            faces += [q, [i + off for i in q[::-1]]]
    last = (rows - 1) * n
    faces += [[last + s, last + (s + 1) % n, last + (s + 1) % n + off, last + s + off] for s in range(n)]
    if closed:
        faces += [list(range(n))[::-1], [i + off for i in range(n)]]
    else:
        faces += [[(s + 1) % n, s, s + off, (s + 1) % n + off] for s in range(n)]
    return verts, faces


def spike(root, way_, long, thick, bend=(0, 0, 0)):
    path = curve([root, root + unit(way_) * long * 0.55, root + unit(way_) * long + np.array(bend) * long], 4)
    w = thick * np.array([1, 0.85, 0.5, 0])
    return tube(path, w, w, 5, (0.1, -1, 0.1))


def plaque(at, out, up, outline, deep, bevel=0.78):
    """A flat piece with a bevelled front. `outline`: points (across, up)."""
    out, up = unit(out), unit(up)
    side = np.cross(up, out)
    flat = lambda k, z: [at + side * x * k + up * y * k + out * z for x, y in outline]
    n = len(outline)
    v = flat(1, -deep) + flat(1, deep * 0.4) + flat(bevel, deep)
    f = [list(range(n))[::-1], list(range(2 * n, 3 * n))]
    for a in (0, n):
        f += [[a + i, a + (i + 1) % n, a + n + (i + 1) % n, a + n + i] for i in range(n)]
    return v, f


def pauldrons(b, g, mats):
    """A dome over the deltoid, as far out as the arm reaches in every direction, with a thick rim and, for some, spikes."""
    h, c = b.h, b.bones["LeftUpperArm"]
    near = b.near(0.5, "LeftUpperArm", "LeftShoulder")
    near = near[np.linalg.norm(near - c, axis=1) < g.get("near", 0.16) * h]
    axis = unit(g["axis"])
    x = unit(np.cross((0, 1, 0), axis))
    y = np.cross(axis, x)
    look = lambda a, s: np.cos(a) * axis + np.sin(a) * (np.cos(s) * x + np.sin(s) * y)
    sides = 10

    def ring(deg, margin):
        dirs = [look(np.radians(deg), 2 * np.pi * (s + 0.5) / sides) for s in range(sides)]
        return [c + d * (reach(near, c, d) + margin * h) for d in dirs]
    for k, (name, mat, rows, thick, closed) in enumerate(g["plates"]):
        outer = [ring(d, m) for d, m in rows]
        add(f"Pauldron{name}", *band(outer, [ring(d, m - thick) for d, m in rows], closed), mats[mat])
    spikes = [spike(c + look(np.radians(a), np.radians(s)) * (reach(near, c, look(np.radians(a), np.radians(s))) + 0.0 * h), look(np.radians(a), np.radians(s)), long * h, thick * h, (0, 0, 0.25))
              for a, s, long, thick in g.get("spikes", [])]
    if spikes:
        add("PauldronSpikes", *join3(*spikes), mats["tusk"])


def rest_on(b, path, thick):
    """Beard and braids lie on the chest: each point stays in front of the skin behind it."""
    trunk = b.points("Neck", "Chest", "Spine", "Hips")
    out = path.copy()
    for i, q in enumerate(out):
        near = trunk[(np.abs(trunk[:, 2] - q[2]) < 0.05 * b.h) & (np.abs(trunk[:, 0] - q[0]) < 0.07 * b.h)]
        if len(near):
            q[1] = min(q[1], near[:, 1].min() - thick[i])
    return out


def braid(path, wide, knots):
    """A plait: a tube that swells and narrows once per knot."""
    fine = curve(path, knots * 2 + 2)
    k = np.arange(len(fine))
    w = wide * np.where(k % 2, 1.0, 0.68) * (1 - 0.35 * k / k[-1])
    w[-1] = 0
    return fine, w


def ring_on(path, w, at, wide, long):
    """A metal ring round a tube, at a place along it (0-1)."""
    i = at * (len(path) - 1)
    c = np.array([np.interp(i, range(len(path)), path[:, k]) for k in range(3)])
    j = min(int(i), len(path) - 2)
    d = unit(path[j + 1] - path[j])
    size = np.interp(i, range(len(w)), w) * wide
    return tube(np.array([c - d * long, c - d * long * 0.5, c + d * long * 0.5, c + d * long]), size * np.array([0.92, 1.12, 1.12, 0.92]), size * np.array([0.92, 1.12, 1.12, 0.92]), 8, (0, -1, 0.01), tip=False)


def full_beard(made, r, mats, b):
    """Wide locks from ear to ear, a second layer in front, a big moustache and plaits with rings."""
    p, u, g = made["p"], made["unit"], r["full_beard"]
    chin, hair, gold = p[33], [jaw_shell(made)], []
    for l in g["locks"]:
        path = chin + u * curve(l["path"], 7)
        k = np.linspace(0, 1, 7)
        shape = np.interp(k, [0, 0.25, 0.55, 0.8, 1], [0.75, 1.0, 0.95, 0.62, 0])
        deep = u * l["deep"] * shape
        path = rest_on(b, path, deep * 0.9 + 0.004 * b.h)
        hair.append(tube(path, u * l["wide"] * shape, deep, 6, (l.get("turn", 0), -1, 0)))
    for l in g["braids"]:
        path, w = braid(chin + u * np.array(l["path"]), u * l["wide"], l["knots"])
        path = rest_on(b, path, w + 0.02 * b.h)
        hair.append(tube(path, w, w * 0.8, 6, (0, -1, 0)))
        gold += [ring_on(path, w, at, 1.12, 0.045 * u) for at in l["rings"]]
    lip = p[28] * 0.4 + p[482] * 0.6
    m = lip * [0, 1, 1] + u * curve(g["moustache"], 8)
    w = u * g["moustache_wide"] * np.array([0.7, 1.0, 1.15, 1.15, 1.0, 0.8, 0.5, 0])
    v, f = tube(m, w, w * 0.8, 6, (0, -1, 0))
    for c in v[:6]:
        c[0] = 0
    hair.append((v, f))
    add("Beard", *join3(*hair), mats["hair"])
    if gold:
        add("BeardRings", *join3(*gold), mats["gold"])


def topknot(made, r, mats):
    """A tail of hair that leaves the crown through a ring and falls behind."""
    g, u, p = r["topknot"], made["unit"], made["p"]
    path = p[39] * [0, 1, 1] + u * curve(g["path"], 9)
    w = u * g["wide"] * np.array([0.75, 0.6, 0.95, 1.2, 1.25, 1.1, 0.85, 0.5, 0])
    add("Topknot", *tube(path, w, w * 0.85, 6, (0, -1, 0.3)), mats["hair"])
    add("TopknotRing", *ring_on(path, w, 0.12, 1.25, 0.05 * u), mats["gold"])


def strap(b, g, mats):
    """A leather band across the chest, from one shoulder to the other side of the waist, thrown at the skin from outside."""
    from mathutils import Vector
    from mathutils.bvhtree import BVHTree
    n, h = len(b.p), b.h
    faces = b.made["faces"]
    arms = b.weight("LeftUpperArm", "LeftLowerArm", "LeftHand")
    own = [f for f in faces if arms[f].max() < 0.6]
    tree = BVHTree.FromPolygons([Vector(v) for v in b.full], own + [[i + n for i in f[::-1]] for f in own])
    c = np.array(g["centre"]) * h
    tilt = np.radians(g["tilt"])
    a1, a2 = np.array([np.cos(tilt), 0, np.sin(tilt)]), np.array([0, -1.0, 0])
    up = np.cross(a1, a2)
    if up[2] < 0:
        up = -up
    outer, inner = [], []
    for k in (-1, -0.6, 0.6, 1):
        o, i_ = [], []
        for t in np.linspace(0, 2 * np.pi, 24, endpoint=False):
            d = np.cos(t) * a1 + np.sin(t) * a2
            at = c + up * k * g["wide"] * h
            hit = tree.ray_cast(Vector(at + d * h), Vector(-d))[0]
            r = (np.array(hit) - at) @ d if hit else 0.1 * h
            o.append(r)
            i_.append((at, d))
        o = np.maximum.reduce([np.array(o), 0.5 * (np.roll(o, 1) + np.roll(o, -1))])      # a strap is taut over a hollow
        m = 0.007 if abs(k) == 1 else 0.012
        outer.append([at + d * (r + m * h) for r, (at, d) in zip(o, i_)])
        inner.append([at + d * (r - 0.008 * h) for r, (at, d) in zip(o, i_)])
    add("Strap", *band(outer, inner, False), mats[g["mat"]], mirror=False)


def wear(made, r, mats):
    g, b = r["gear"], Body(made)
    p0, h = b.p0, b.h
    arm, hand = b.weight("LeftUpperArm", "LeftLowerArm"), b.weight("LeftHand")
    for s in g.get("shells", []):
        lo, hi = s["z"]
        add(s["name"], *shell(b.p, made["faces"], lambda f: lo < p0[f, 2].mean() < hi and arm[f].mean() < s.get("arm", 0.3) and hand[f].max() < 0.1,
                              s["thick"] * h, 0.004 * h), mats[s["mat"]])
    for s in g.get("sleeves", []):
        add(s["name"], *sleeve(b, "Left" + s["bone"], "Left" + s["end"], s["rings"], s.get("sides", 8), s.get("tips")), mats[s["mat"]])
    if g.get("boots"):
        add("Boots", *boot(b, *g["boots"]), mats["boots"])
    w = Waist(b, r["belt"])
    dip = g.get("dip", 0.01)
    for name, mat, rows in g["belts"]:
        belt(w, mats[mat], name, rows, dip)
    front = w.c + way(0) * (w.out(0) + g["buckle_out"] * h) + [0, 0, w.z - dip * h]
    for name, mat, outline, deep, fwd in g["buckle"]:
        both = [[x * h, y * h] for x, y in outline]
        add(name, *plaque(front + way(0) * fwd * h, (0, -1, 0), (0, 0, 1), both, deep * h), mats[mat], mirror=False)
    if g.get("belt_tusks"):
        x, z, long, thick = g["belt_tusks"]
        add("BeltTusks", *spike(front + np.array([x, -0.008, z]) * h, (0.9, -0.25, -0.1), long * h, thick * h, (0.1, 0, 0.6)), mats["tusk"])
    if g.get("cloths"):
        hang(w, g["cloths"], mats)
    if g.get("pauldrons"):
        pauldrons(b, g["pauldrons"], mats)
    if g.get("strap"):
        strap(b, g["strap"], mats)
    if g.get("bracer_spikes"):
        a, e = b.bones["LeftLowerArm"], b.bones["LeftHand"]
        d = unit(e - a)
        out = unit(np.cross(d, (0, 1, 0)) * (1 if np.cross(d, (0, 1, 0))[0] > 0 else -1))
        near = b.near(0.5, "LeftLowerArm")
        items = []
        for t, long, thick in g["bracer_spikes"]:
            c = a + (e - a) * t
            ring = near[np.abs((near - c) @ d) < 0.04 * h]
            items.append(spike(c + out * reach(ring, c, out), out, long * h, thick * h, d * -0.3))
        add("BracerSpikes", *join3(*items), mats["tusk"])
    if r.get("topknot"):
        topknot(made, r, mats)
