"""A piece and its file (docs/methods/standard.md, section 3), and the table of pieces.toml. No Blender, no numpy needed to read it."""
import os
import sys
import tomllib

HERE = os.path.dirname(os.path.abspath(__file__))
MODELS = os.path.dirname(HERE)
sys.path.append(os.path.join(MODELS, "parts"))      # for bend.py, which the checks of characters use too
FORMAT = 1
KEYS = ("piece", "sex", "standard", "points", "faces", "zone", "ports", "lines", "landmarks", "includes")
WHOLE = "body"                  # the file with every piece that can be joined; not a piece of its own
with open(os.path.join(HERE, "pieces.toml"), "rb") as fh:
    _table = tomllib.load(fh)
PIECES, VENDOR = _table["piece"], _table["vendor"]
ORDER = tuple(PIECES)


def missing(kind):
    """The message for third-party files that are not there, or None."""
    lost = [f for f in VENDOR[kind]["files"] if not os.path.exists(os.path.join(MODELS, f))]
    return f"{', '.join(lost)} missing: get {VENDOR[kind]['get']}" if lost else None


class Piece:
    """A mesh with what the standard asks of it, in the order in which it was made.

    owner: for every point, the piece it comes from. data: what the test poses need; it is not written."""

    def __init__(self, name, sex, points, faces, zone, owner, ports, lines=None, landmarks=None, data=None):
        self.name, self.sex, self.points, self.faces, self.zone, self.owner = name, sex, points, faces, zone, list(owner)
        self.ports, self.lines, self.landmarks, self.data = ports, lines or {}, landmarks or {}, data or {}
        if not len(points) == len(self.owner) or len(faces) != len(zone):
            raise ValueError(f"{name}: {len(points)} points with {len(self.owner)} owners, {len(faces)} faces with {len(zone)} zones")

    def order(self):
        """The points as the file has them: its own first, then those of each piece below it, in the order of pieces.toml."""
        rank = {n: k + 1 for k, n in enumerate(ORDER)} | {self.name: 0}
        return sorted(range(len(self.owner)), key=lambda i: rank[self.owner[i]])

    def file(self):
        order = self.order()
        new = {old: n for n, old in enumerate(order)}
        includes = {}
        for n, i in enumerate(order):
            if self.owner[i] != self.name:
                includes.setdefault(self.owner[i], n)
        renamed = lambda of: {k: [new[i] for i in v] for k, v in of.items()}
        return dict(piece=self.name, sex=self.sex, standard=FORMAT, points=rounded(self.points, order),
                    faces=[[new[i] for i in f] for f in self.faces],
                    zone=list(self.zone), ports=renamed(self.ports), lines=renamed(self.lines),
                    landmarks={k: [float(x) for x in v] for k, v in self.landmarks.items()}, includes=includes)

    def posed(self, poses):
        """Test poses, with their points in the order of the file."""
        order = self.order()
        return {name: rounded(p, order) for name, p in poses.items()}


def rounded(points, order):
    return [[float(x) for x in points[i]] for i in order]


def face_pieces(d):
    """The piece each face of a file belongs to: of the pieces its points come from, the one that is joined last."""
    blocks = [(0, d["piece"])] + sorted((start, name) for name, start in d["includes"].items())
    of = [name for (start, name), (end, _) in zip(blocks, blocks[1:] + [(len(d["points"]), None)]) for _ in range(start, end)]
    rank = {n: k for k, n in enumerate(ORDER)}
    return [max((of[i] for i in f), key=rank.__getitem__) for f in d["faces"]]
