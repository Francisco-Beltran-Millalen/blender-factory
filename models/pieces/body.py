"""The reference bodies of Blender Studio's Human Base Meshes (CC0), the lines of their bones, and what pieces do on their skin."""
import os
import sys

import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fit import nearest, spread, triangles
from mesh import around, memo
from piece import MODELS, VENDOR, missing

BUNDLE = os.path.join(MODELS, VENDOR["hbm"]["files"][0])
ARMPIT = {"female": ((1.0, 1.4), (.158, .150)), "male": ((1.15, 1.24, 1.4), (.186, .178, .155))}      # heights, and across, on the two bodies
FRONT = np.array([0., -1, 0])
ROUNDS = 10


def objects(*names):
    """Objects of the bundle, by name."""
    if missing("hbm"):
        sys.exit(missing("hbm"))
    with bpy.data.libraries.load(BUNDLE) as (there, to):
        to.objects = [n if n in there.objects else sys.exit(f"{n} is not in {BUNDLE}: get {VENDOR['hbm']['get']}") for n in names]
    return to.objects


def points_of(ob):
    return np.array([ob.matrix_basis @ v.co for v in ob.data.vertices])


def faces_of(ob):
    return [list(f.vertices) for f in ob.data.polygons]


@memo
def real_body(sex):
    ob = objects(f"GEO-body_{sex}_realistic")[0]
    p = points_of(ob)
    p[:, 0] -= (p[:, 0].min() + p[:, 0].max()) / 2
    p[:, 2] -= p[:, 2].min()
    return p, faces_of(ob)


def tall(sex):
    """Height of the reference body, the unit of the pieces."""
    return real_body(sex)[0][:, 2].max()


@memo
def real_leg(sex, kind="realistic"):
    """Points and quads of the left leg, and its joints: hip, knee, ankle."""
    found = objects(f"GEO-body_{sex}_{kind}", *(f"GEO-skeletion.leg_{b}.L" for b in ("femur", "tibula")), "GEO-skeletion.skull")
    body, femur, tibia, skull = (points_of(o) for o in found)
    faces = faces_of(found[0])
    body[:, 0] -= (body[:, 0].min() + body[:, 0].max()) / 2
    body[:, 2] -= body[:, 2].min()
    size = body[:, 2].max()
    high = skull[:, 2].max()
    # heights of the joints from the skeleton; the place across, from the flesh at that height
    ankle, knee, hip = .05 * size, (femur[:, 2].min() + tibia[:, 2].max()) / 2 / high * size, (femur[:, 2].max() - .025) / high * size
    ok = (body[:, 0] > -.002) & (body[:, 2] < .64 * size) & (body[:, 0] < .20 * size + 0 * body[:, 0])
    faces = [f for f in faces if ok[f].all()]
    # what is connected to the foot: the hands stay out
    parent = list(range(len(body)))
    def root(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]; i = parent[i]
        return i
    for f in faces:
        for i in f[1:]:
            parent[root(i)] = root(f[0])
    foot = root(int(np.where(ok & (body[:, 2] < .03 * size))[0][0]))
    faces = [f for f in faces if root(f[0]) == foot]
    used = sorted({i for f in faces for i in f})
    again = {i: k for k, i in enumerate(used)}
    body, faces = body[used], [[again[i] for i in f] for f in faces]
    joints = []
    for z in (hip, knee, ankle):
        near = body[abs(body[:, 2] - min(z, .46 * size)) < .008 * size]
        joints.append(((near[:, 0].min() + near[:, 0].max()) / 2, (near[:, 1].min() + near[:, 1].max()) / 2, z))
    return body, faces, np.array(joints)


@memo
def real_arm(sex):
    """Points and quads of the left arm, and its joints: shoulder, elbow, wrist."""
    found = objects(f"GEO-body_{sex}_realistic", "GEO-skeletion.skull",
                    *(f"GEO-skeletion.arm_{b}.L" for b in ("humerus", "radius", "ulna")))
    body, skull, humerus, radius, ulna = (points_of(o) for o in found)
    faces = faces_of(found[0])
    body[:, 0] -= (body[:, 0].min() + body[:, 0].max()) / 2
    body[:, 2] -= body[:, 2].min()
    size = body[:, 2].max()
    scale = size / skull[:, 2].max()

    def ends(bone):
        """The upper and the lower end of a bone."""
        bone = bone * scale
        axis = np.linalg.svd(bone - bone.mean(0))[2][0]
        h = (bone - bone.mean(0)) @ (-axis if axis[2] > 0 else axis)
        return [bone[h < h.min() + .08 * np.ptp(h)].mean(0), bone[h > h.max() - .08 * np.ptp(h)].mean(0)]
    heights = ends(humerus)[0][2], ends(humerus)[1][2], (ends(radius)[1][2] + ends(ulna)[1][2]) / 2
    # the arm is what lies outside a line down the armpit and hangs together with the hand
    ok = body[:, 0] > np.interp(body[:, 2], *ARMPIT[sex])
    faces = [f for f in faces if ok[f].all()]
    near = around(faces)
    seen, todo = set(), [max((i for f in faces for i in f), key=lambda i: body[i, 0])]
    while todo:
        i = todo.pop()
        if i not in seen:
            seen.add(i)
            todo += near[i]
    faces = [f for f in faces if f[0] in seen]
    used = sorted(seen)
    again = {i: n for n, i in enumerate(used)}
    body, faces = body[used], [[again[i] for i in f] for f in faces]

    # the skeleton of the bundle stands in another pose: from it only the heights, the place across from the flesh at that height
    def middle(z):
        cut = body[abs(body[:, 2] - z) < .02]
        return np.r_[(cut[:, :2].min(0) + cut[:, :2].max(0)) / 2, z]
    elbow, wrist = middle(heights[1]), middle(heights[2])
    shoulder = elbow + (middle(.7 * heights[0] + .3 * heights[1]) - elbow) / .7
    return body, faces, np.array([shoulder, elbow, wrist])


def unit(v):
    return v / np.linalg.norm(v, axis=-1, keepdims=True)


class LegLine:
    """The line of the bones: height along it (0 ankle, 1 knee, 2 hip), and directions across it."""

    def __init__(self, joints):
        self.hip, self.knee, self.ankle = (np.array(j, float) for j in joints)

    def place(self, p):
        """Height, then how far to the front and to the outside of the bones."""
        z = p[:, 2]
        low, high = (z - self.ankle[2]) / (self.knee[2] - self.ankle[2]), 1 + (z - self.knee[2]) / (self.hip[2] - self.knee[2])
        t = np.where(z < self.knee[2], low, high)
        off = p - self.at(t)
        return t, np.c_[-off[:, 1], off[:, 0]]

    def at(self, t):
        t = np.asarray(t)[:, None]
        return np.where(t < 1, self.ankle + (self.knee - self.ankle) * t, self.knee + (self.hip - self.knee) * (t - 1))

    def back(self, t, off):
        p = self.at(t)
        return p + np.c_[off[:, 1], -off[:, 0], 0 * t]


class ArmLine:
    """The line of the bones (0 shoulder, 1 elbow, 2 wrist), and the two directions across it: front (of the body) and outside."""

    def __init__(self, joints):
        self.shoulder, self.elbow, self.wrist = (np.array(j, float) for j in joints)
        self.upper, self.fore = unit(self.elbow - self.shoulder), unit(self.wrist - self.elbow)

    def frame(self, t):
        """Point of the line, axis, front and outside at each height. The axis turns gently over the elbow."""
        t = np.atleast_1d(np.asarray(t, float))[:, None]
        at = np.where(t < 1, self.shoulder + (self.elbow - self.shoulder) * t, self.elbow + (self.wrist - self.elbow) * (t - 1))
        w = np.clip((t - .8) / .4, 0, 1)
        axis = unit(self.upper * (1 - w) + self.fore * w)
        front = unit(FRONT - (axis @ FRONT)[:, None] * axis)
        outer = np.cross(front, axis)
        outer *= np.sign(outer[:, :1])
        return at, axis, front, outer

    def place(self, p):
        """Height, then how far to the front and to the outside of the bones."""
        low, high = np.full(len(p), -1.5), np.full(len(p), 3.5)
        for _ in range(30):
            t = (low + high) / 2
            at, axis, front, outer = self.frame(t)
            beyond = ((p - at) * axis).sum(1) > 0
            low, high = np.where(beyond, t, low), np.where(beyond, high, t)
        off = p - at
        return t, np.c_[(off * front).sum(1), (off * outer).sum(1)]

    def back(self, t, off):
        """The inverse of place."""
        at, _, front, outer = self.frame(t)
        return at + front * off[:, :1] + outer * off[:, 1:]


def tree_of(points, faces):
    return BVHTree.FromPolygons([Vector(p) for p in points], faces)


def muscled(points, faces, size, strength, table):
    """The reference with the forms of the trunk on it. table: name, side, across, height, half width, half height, how far out."""
    tris = triangles(faces)
    normal = np.zeros_like(points)
    n = np.cross(points[tris[:, 1]] - points[tris[:, 0]], points[tris[:, 2]] - points[tris[:, 0]])
    for c in range(3):
        np.add.at(normal, tris[:, c], n)
    normal /= np.linalg.norm(normal, axis=1, keepdims=True) + 1e-12
    p, out = points / size, 0
    for _, side, x, z, wide, high, far in table:
        out = out + far * np.exp(-.5 * ((abs(p[:, 0]) - x) / wide) ** 2 - .5 * ((p[:, 2] - z) / high) ** 2) * np.clip(.5 + 2 * side * normal[:, 1], 0, 1)
    return points + normal * (strength * size * out)[:, None]


def swell(at, faces, tree, free, rounds=ROUNDS):
    """The points of `free` go out along the normal until the flat faces hold the volume of the reference. The middle line stays in the middle."""
    tris, rng = triangles(faces), np.random.default_rng(3)
    middle = abs(at[:, 0]) < 1e-6
    for _ in range(rounds):
        s, pick, w = spread(at, tris, 9000, rng)
        near = nearest(tree, s)[0]
        a, b, c = (at[tris[pick][:, i]] for i in range(3))
        n = np.cross(b - a, c - a)
        n /= np.linalg.norm(n, axis=1, keepdims=True) + 1e-12
        gap = ((near - s) * n).sum(1).clip(-.02, .02)
        push, total = np.zeros_like(at), np.zeros(len(at)) + 1e-9
        for i in range(3):
            np.add.at(push, tris[pick][:, i], n * (gap * w[:, i])[:, None])
            np.add.at(total, tris[pick][:, i], w[:, i])
        step = .6 * push / total[:, None]
        step[middle, 0] = 0
        at = at + step * free[:, None]
    return at


def match(a, b, at):
    """The loop b turned so that it runs beside a."""
    best = min(((sum(np.linalg.norm(at[x] - at[y]) for x, y in zip(a, c)), c) for d in (b, b[::-1]) for c in (d[i:] + d[:i] for i in range(len(b)))), key=lambda v: v[0])
    return best[1]
