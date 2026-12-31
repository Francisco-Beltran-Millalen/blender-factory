"""What a feature is (docs/methods/features.md), the table of the kinds, and the body that carries it."""
import glob
import json
import os
import sys
import tomllib

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
MODELS = os.path.dirname(HERE)
sys.path.append(os.path.join(MODELS, "pieces"))
from piece import face_pieces
KINDS = {}
for _path in sorted(glob.glob(os.path.join(HERE, "*.toml"))):
    with open(_path, "rb") as fh:
        KINDS[os.path.splitext(os.path.basename(_path))[0]] = tomllib.load(fh)


SETS = {}                       # features that go together on one head: features/sets/<name>.toml
for _path in sorted(glob.glob(os.path.join(HERE, "sets", "*.toml"))):
    with open(_path, "rb") as fh:
        SETS[os.path.splitext(os.path.basename(_path))[0]] = tomllib.load(fh)


class Host:
    """A file of a piece (work/pieces/head_<sex>.json) as a feature sees it. Heights of the body, front -y, left half."""

    def __init__(self, path):
        with open(path) as f:
            d = json.load(f)
        self.sex, self.points, self.faces, self.zone = d["sex"], np.array(d["points"], float), d["faces"], d["zone"]
        self.ports, self.lines, self.landmarks = d["ports"], d["lines"], {k: np.array(v) for k, v in d["landmarks"].items()}
        self.owner = face_pieces(d)        # per face, the piece it belongs to
        self._tree = None

    def replaced(self, table):
        """The faces whose place a port feature takes: those of the zone `zone`, or of the piece `replaces` of the body."""
        zone, piece = table.get("zone"), table.get("replaces")
        return {k for k in range(len(self.faces)) if self.zone[k] == zone or self.owner[k] == piece}

    def moved(self, points):
        """The same body after a `shape`: its landmarks go with the skin round them."""
        new = object.__new__(Host)
        new.__dict__ = self.__dict__ | dict(points=np.asarray(points, float), _tree=None)
        step, new.landmarks = new.points - self.points, {}
        for name, at in self.landmarks.items():
            far = np.linalg.norm(self.points - at, axis=1)
            near = np.argsort(far)[:4]
            share = 1 / (far[near] + 1e-6)
            new.landmarks[name] = at + share @ step[near] / share.sum()
        return new

    @property
    def tree(self):
        """The skin of both halves, to look for the nearest place or to send a ray."""
        if self._tree is None:
            from mathutils.bvhtree import BVHTree
            n = len(self.points)
            both = np.r_[self.points, self.points * [-1, 1, 1]]
            self._tree = BVHTree.FromPolygons([tuple(p) for p in both], self.faces + [[i + n for i in f[::-1]] for f in self.faces])
        return self._tree

    def skin(self, p):
        """The nearest place of the skin, its normal, and how far p is out of it (negative: under it)."""
        from mathutils import Vector
        q, n, _, _ = self.tree.find_nearest(Vector(p))
        q, n = np.array(q), np.array(n)
        return q, n, float((np.asarray(p) - q) @ n)

    def ring(self, name):
        """The points of a line or a port, in order."""
        return self.points[(self.lines | self.ports)[name]]


class Feature:
    """points: heights of the body, on the host, left side. zone: one name per face; `tip` may have triangles.
    For `shape`: all the points of the host, moved, with its faces and zones (`reshaped`).

    root: the points that meet the body, in order; for `port`, as many as the ring and in its order.
    uv: per face, one (u, v) per corner. middle: it stands on the middle line and has no twin on the right.
    texture: a png with alpha, beside the .toml or in work/. normals: one per point, where the shading is not that of the faces.
    line (set after, not an argument): points of the centre line from root to tip, for the bones of a rig."""

    def __init__(self, points, faces, zone, root=(), uv=None, middle=False, texture=None, normals=None):
        self.points, self.faces, self.zone, self.root = np.asarray(points, float), [list(map(int, f)) for f in faces], list(zone), list(map(int, root))
        self.uv, self.middle, self.texture, self.normals = uv, middle, texture, normals
        self.line = None

    def file(self, kind, variant, sex):
        line = {} if self.line is None else {"line": np.asarray(self.line).tolist()}
        return dict(feature=kind, variant=variant, sex=sex, standard=1, points=self.points.tolist(), faces=self.faces, zone=self.zone, root=self.root,
                    uv=self.uv, middle=self.middle, texture=self.texture, normals=self.normals) | line


def reshaped(host, points):
    """What `build` of a `shape` gives back."""
    return Feature(points, host.faces, host.zone)


def smooth_step(t):
    t = np.clip(t, 0, 1)
    return t * t * (3 - 2 * t)


def swept(centres, across, up, radii, sections, cap="tip"):
    """A tube: a ring of points round every centre. across, up: unit vectors of each ring; radii: (rings, 2);
    sections: (points, 2), the outline of the ring over its radius. Closed at the end with a point (`tip`) or left open.

    Gives points, faces (out), zones and the first ring."""
    rings, n = len(centres), len(sections)
    p = np.concatenate([c + r[0] * sections[:, :1] * a + r[1] * sections[:, 1:] * u for c, a, u, r in zip(centres, across, up, radii)])
    faces = [[k * n + i, k * n + (i + 1) % n, (k + 1) * n + (i + 1) % n, (k + 1) * n + i] for k in range(rings - 1) for i in range(n)]
    zone = ["side"] * len(faces)
    if cap == "tip":
        last = (rings - 1) * n
        p = np.r_[p, p[last:].mean(0)[None] + (centres[-1] - centres[-2]) * .5]
        faces += [[last + i, last + (i + 1) % n, len(p) - 1] for i in range(n)]
        zone += ["tip"] * n
    q = p[faces[0]]
    if np.cross(q[1] - q[0], q[2] - q[0]) @ (q.mean(0) - centres[0]) < 0:
        faces = [f[::-1] for f in faces]
    return p, faces, zone, list(range(n))


def frames(line):
    """Tangent, and two directions across it that do not twist along the line."""
    t = np.gradient(line, axis=0)
    t /= np.linalg.norm(t, axis=1, keepdims=True)
    a = np.cross(t[0], [0, 0, 1] if abs(t[0][2]) < .9 else [0, 1, 0])
    out = []
    for v in t:
        a = a - (a @ v) * v
        a = a / np.linalg.norm(a)
        out.append(a)
    out = np.array(out)
    return t, out, np.cross(t, out)
