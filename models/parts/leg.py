"""The left leg of the reference body, and the line of its bones. Used by limb.py and body.py.

Body: Blender Studio's Human Base Meshes, CC0.
"""
import os
import sys

import bpy
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
BUNDLE = os.path.join(HERE, "../work/vendor/hbm/x/human-base-meshes-bundle-v1.4.1/human_base_meshes_bundle.blend")


def real_leg(sex, kind="realistic"):
    """Points and quads of the left leg, and its joints: hip, knee, ankle."""
    names = [f"GEO-body_{sex}_{kind}"] + [f"GEO-skeletion.leg_{b}.L" for b in ("femur", "tibula")] + ["GEO-skeletion.skull"]
    with bpy.data.libraries.load(BUNDLE) as (there, to):
        to.objects = [n if n in there.objects else sys.exit(f"{n} is not in the bundle: {[o for o in there.objects if 'leg' in o]}") for n in names]
    at = [np.array([o.matrix_basis @ v.co for v in o.data.vertices]) for o in to.objects]
    body, femur, tibia, skull = at
    faces = [list(f.vertices) for f in to.objects[0].data.polygons]
    body[:, 0] -= (body[:, 0].min() + body[:, 0].max()) / 2
    body[:, 2] -= body[:, 2].min()
    size = body[:, 2].max()
    tall = skull[:, 2].max()
    # heights of the joints from the skeleton; the place across, from the flesh at that height
    ankle, knee, hip = .05 * size, (femur[:, 2].min() + tibia[:, 2].max()) / 2 / tall * size, (femur[:, 2].max() - .025) / tall * size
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


class Line:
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
