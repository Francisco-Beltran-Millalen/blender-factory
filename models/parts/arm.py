"""The left arm of the reference body, and the line of its bones. Used by limb.py and body.py.

Body: Blender Studio's Human Base Meshes, CC0. Height along the arm: 0 shoulder, 1 elbow, 2 wrist, along the bones.
"""
import math
import os
import sys

import bpy
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from leg import BUNDLE

WRIST = 1.65, 1.95              # the forearm turns between these heights [p]
ARMPIT = {"female": ((1.0, 1.4), (.158, .150)), "male": ((1.15, 1.24, 1.4), (.186, .178, .155))}      # heights, and across, on the two bodies
FRONT = np.array([0., -1, 0])


def unit(v):
    return v / np.linalg.norm(v, axis=-1, keepdims=True)


class Line:
    """The line of the bones, and the two directions across it: to the front (of the body) and to the outside."""

    def __init__(self, joints, turn=0.):
        self.shoulder, self.elbow, self.wrist = (np.array(j, float) for j in joints)
        self.upper, self.fore = unit(self.elbow - self.shoulder), unit(self.wrist - self.elbow)
        self.turn = turn            # radians by which the forearm has to be turned at the wrist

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

    def angle(self, t):
        return self.turn * np.clip((np.asarray(t) - 1) / (WRIST[1] - 1), 0, 1)

    def place(self, p):
        """Height, then how far to the front and to the outside of the bones."""
        low, high = np.full(len(p), -1.5), np.full(len(p), 3.5)
        for _ in range(30):
            t = (low + high) / 2
            at, axis, front, outer = self.frame(t)
            beyond = ((p - at) * axis).sum(1) > 0
            low, high = np.where(beyond, t, low), np.where(beyond, high, t)
        off = p - at
        x, y, a = (off * front).sum(1), (off * outer).sum(1), self.angle(t)
        return t, np.c_[x * np.cos(a) - y * np.sin(a), x * np.sin(a) + y * np.cos(a)]

    def back(self, t, off):
        """The inverse of place, for points that are already turned."""
        at, _, front, outer = self.frame(t)
        return at + front * off[:, :1] + outer * off[:, 1:]

    def bearing(self, t, v):
        """Angle of a direction round the arm: 0 front, 90° outside."""
        _, _, front, outer = self.frame(t)
        return math.atan2(float(v @ outer[0]), float(v @ front[0]))


def real_arm(sex):
    """Points and quads of the left arm, and its joints: shoulder, elbow, wrist."""
    names = [f"GEO-body_{sex}_realistic", "GEO-skeletion.skull"] + [f"GEO-skeletion.arm_{b}.L" for b in ("humerus", "radius", "ulna")]
    with bpy.data.libraries.load(BUNDLE) as (there, to):
        to.objects = [n if n in there.objects else sys.exit(f"{n} is not in the bundle: {[o for o in there.objects if 'arm' in o]}") for n in names]
    body, skull, humerus, radius, ulna = (np.array([o.matrix_basis @ v.co for v in o.data.vertices]) for o in to.objects)
    faces = [list(f.vertices) for f in to.objects[0].data.polygons]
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
    near = neighbours(faces, len(body))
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


def neighbours(faces, n):
    near = [set() for _ in range(n)]
    for f in faces:
        for i in range(len(f)):
            near[f[i]].add(f[i - 1])
            near[f[i - 1]].add(f[i])
    return near
