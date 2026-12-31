"""The rules of docs/methods/standard.md that a machine can check, over the files of the pieces. numpy only, no Blender.

Every rule gives a list of defects, each one a text that says what and where; an empty list is a pass."""
import os
import re
import subprocess

import numpy as np

from mesh import edges_of, key, quality
from piece import FORMAT, HERE, KEYS, MODELS, PIECES, VENDOR, WHOLE, face_pieces, missing

MIDDLE = 1e-4                   # off the middle by less than this was meant to be on it
HEIGHTS = (-.01, 1.05)          # floor and crown, with the room that a form may need
LENGTH = (.9, 1.2)              # longest side of a piece in its own place: 1, and the piece of the port beyond it
SAME = 1e-6                     # S8


def place(d, ids):
    x, y, z = np.mean([d["points"][i] for i in ids], 0)
    return f"({x:.3f} {y:.3f} {z:.3f})"


def at_face(d, k):
    return f"{d['zone'][k]} {place(d, d['faces'][k])}"


def form(d):
    """S3: the keys and types of section 3."""
    if sorted(d) != sorted(KEYS):
        return [f"keys are {sorted(d)}, not {sorted(KEYS)}"]
    bad = []
    if not (isinstance(d["piece"], str) and d["sex"] in ("male", "female") and d["standard"] == FORMAT):
        bad.append(f"piece, sex or standard wrong: {d['piece']!r}, {d['sex']!r}, {d['standard']!r}")
    p = np.array(d["points"], float) if all(len(q) == 3 for q in d["points"]) else None
    if p is None or not len(p) or not np.isfinite(p).all():
        return bad + ["points: three finite numbers per point needed"]
    number = lambda i: isinstance(i, int) and 0 <= i < len(p)
    bad += [f"face {k} has a number that is no point: {f}" for k, f in enumerate(d["faces"]) if not all(map(number, f))]
    if len(d["zone"]) != len(d["faces"]) or not all(isinstance(z, str) for z in d["zone"]):
        bad.append(f"{len(d['zone'])} zones for {len(d['faces'])} faces")
    for kind in ("ports", "lines"):
        bad += [f"{kind} {name} has a number that is no point" for name, ids in d[kind].items() if not all(map(number, ids))]
    bad += [f"landmark {name} is not x, y, z" for name, v in d["landmarks"].items() if len(v) != 3 or not np.isfinite(v).all()]
    bad += [f"includes {name}: {start} is no point" for name, start in d["includes"].items() if not number(start)]
    return bad


def on_middle(d):
    """For each point, whether it lies on the middle line; a piece in its own place has none."""
    own = PIECES.get(d["piece"], {}).get("space") == "own"
    return np.zeros(len(d["points"]), bool) if own else np.array(d["points"], float)[:, 0] == 0


def space(d):
    """S4: the left half, heights of the body, the middle line at x = 0 exactly; a piece in its own place has its own length as 1."""
    p, bad = np.array(d["points"], float), []
    if PIECES.get(d["piece"], {}).get("space") == "own":
        long = np.ptp(p, axis=0).max()
        return [] if LENGTH[0] <= long <= LENGTH[1] else [f"its longest side is {long:.3f}: its own length has to be 1"]
    left = np.where(p[:, 0] <= -MIDDLE)[0]
    if len(left):
        worst = left[p[left, 0].argmin()]
        bad.append(f"{len(left)} points right of the middle, the furthest {place(d, [worst])}")
    bad += [f"off the middle by a hair: x = {p[i, 0]:.1e} {place(d, [i])}"
            for i in np.where((p[:, 0] != 0) & (np.abs(p[:, 0]) < MIDDLE))[0]]
    out = np.where((p[:, 2] < HEIGHTS[0]) | (p[:, 2] > HEIGHTS[1]))[0]
    if len(out):
        bad.append(f"{len(out)} points under the floor or over the crown, one {place(d, [out[0]])}")
    return bad


def excused(d, pieces=PIECES):
    """The zones of a file in which a pole of six is no defect: those of its piece and of the pieces in it."""
    return {z for name in (d["piece"], *d["includes"]) for z in pieces.get(name, {}).get("poles_of_six", [])}


def surface(d, sixes=None):
    """S5: only quads, sound edges, points and poles, normals out. sixes: zones in which a pole of six is no defect."""
    p, faces, bad = np.array(d["points"], float), d["faces"], []
    sixes = excused(d) if sixes is None else sixes
    mid = on_middle(d)
    bad += [f"not a quad: {at_face(d, k)}" for k, f in enumerate(faces) if len(f) != 4 or len(set(f)) != 4]
    edges = edges_of(faces)
    bad += [f"edge with {len(ks)} faces {place(d, e)}" for e, ks in edges.items() if len(ks) > 2]
    used = {i for f in faces for i in f}
    bad += [f"loose point {place(d, [i])}" for i in range(len(p)) if i not in used]
    seen = {}
    for k, f in enumerate(faces):
        if seen.setdefault(tuple(sorted(f)), k) != k:
            bad.append(f"two faces on the same points: {at_face(d, k)}")
    middle = lambda e: mid[e[0]] and mid[e[1]]
    degree, on, border = {}, {}, set()
    for e, ks in edges.items():
        for i in e:
            degree[i] = degree.get(i, 0) + 1
            on[i] = on.get(i, 0) + middle(e)
        if len(ks) == 1 and not middle(e):
            border.update(e)
    for i, n in degree.items():
        # on the middle line the mirrored edges count too; the edges of a border are not a pole
        v = 2 * n - on[i] if mid[i] else n
        if v > 5 and i not in border:
            around = [z for f, z in zip(faces, d["zone"]) if i in f]
            if v > 6 or 2 * sum(z in sixes for z in around) <= len(around):
                bad.append(f"pole of {v}: {around[0]} {place(d, [i])}")
    way = {}
    for k, f in enumerate(faces):
        for a, b in zip(f, f[1:] + f[:1]):
            other = way.setdefault((a, b), k)
            if other != k and len(edges[key(a, b)]) == 2:
                bad.append(f"two faces turned opposite ways: {at_face(d, k)}")
    if not bad:
        bad += [f"normals in: the part with {at_face(d, island[0])}" for island in islands(faces, edges)
                if volume(p, mid, faces, island, edges) < 0]
    return bad


def islands(faces, edges):
    """The faces that hang together by their edges."""
    seen, out = set(), []
    for start in range(len(faces)):
        if start in seen:
            continue
        seen.add(start)
        island = [start]
        for k in island:
            f = faces[k]
            for a, b in zip(f, f[1:] + f[:1]):
                new = [n for n in edges[key(a, b)] if n not in seen]
                seen.update(new)
                island += new
        out.append(island)
    return out


def volume(p, mid, faces, island, edges):
    """Six times the volume inside, with every opening closed by a fan from its middle; the mirror closes what lies on the middle."""
    part = [faces[k] for k in island]
    used = sorted({i for f in part for i in f})
    origin = p[used].mean(0)
    if mid[used].any():
        origin[0] = 0
    q = p - origin
    total = sum(q[f[0]] @ np.cross(q[f[i]], q[f[i + 1]]) for f in part for i in range(1, len(f) - 1))
    open_edges = {a: b for f in part for a, b in zip(f, f[1:] + f[:1]) if len(edges[key(a, b)]) == 1 and not (mid[a] and mid[b])}
    for chain in chains(open_edges):
        # each opening by itself, from its own middle; the middle of half an opening lies on the middle line
        centre = q[chain].mean(0)
        if mid[chain[0]] or mid[chain[-1]]:
            centre[0] = 0
        total += sum(centre @ np.cross(q[b], q[a]) for a, b in zip(chain, chain[1:]))
    return total


def chains(after):
    """Directed edges as runs of points; a ring ends where it began."""
    after, out = dict(after), []
    while after:
        ends = set(after.values())
        i = next((a for a in after if a not in ends), next(iter(after)))
        chain = [i]
        while i in after:
            i = after.pop(i)
            chain.append(i)
        out.append(chain)
    return out


def openings(d):
    """S6: every open edge belongs to a port or lies on the middle line."""
    mid, allowed = on_middle(d), set()
    for ids in d["ports"].values():
        ring = not (mid[ids[0]] and mid[ids[-1]])        # a half ring ends on the middle line at both sides
        allowed |= {key(a, b) for a, b in zip(ids, ids[1:] + ids[:1] if ring else ids[1:])}
    return [f"open edge outside the ports: {at_face(d, ks[0])}, edge {place(d, e)}" for e, ks in edges_of(d["faces"]).items()
            if len(ks) == 1 and e not in allowed and not (mid[e[0]] and mid[e[1]])]


def named(d):
    """Each point by the piece it comes from and its number there: the same for both sexes, whatever one adds at the end of a piece."""
    blocks = [(0, d["piece"])] + sorted((start, name) for name, start in d["includes"].items())
    return [(name, i - start) for (start, name), (end, _) in zip(blocks, blocks[1:] + [(len(d["points"]), None)])
            for i in range(start, end)]


def sexes(male, female, own=None):
    """S7: both sexes have the same faces and zones in the piece itself, but for the zones one sex has as its own; same ports and lines.

    own: sex: zones. A face that one sex lacks is right when its points are all on the faces of the other sex's own zones."""
    own, both = own or {}, dict(male=male, female=female)
    name = {sex: named(d) for sex, d in both.items()}
    faces, taken = {}, {}
    for sex, d in both.items():
        mine = [k for k, o in enumerate(face_pieces(d)) if o == d["piece"]]
        special = [k for k in mine if d["zone"][k] in own.get(sex, [])]
        taken[sex] = {name[sex][i] for k in special for i in d["faces"][k]}
        faces[sex] = {tuple(name[sex][i] for i in d["faces"][k]): k for k in mine if k not in special}
    bad = []
    for sex, other in (("male", "female"), ("female", "male")):
        lone = [k for f, k in faces[sex].items() if f not in faces[other] and not set(f) <= taken[other]]
        if lone:
            bad.append(f"{len(lone)} faces only in the {sex}, the first {at_face(both[sex], lone[0])}")
    differ = [(k, faces["female"][f]) for f, k in faces["male"].items() if f in faces["female"]
              and male["zone"][k] != female["zone"][faces["female"][f]]]
    if differ:
        bad.append(f"{len(differ)} zones differ, the first: male {at_face(male, differ[0][0])}, female {at_face(female, differ[0][1])}")
    # the ports of the pieces below, and not of this one, are theirs to keep
    theirs = {p for n in male["includes"] for p in PIECES.get(n, {}).get("ports", {})} - set(PIECES.get(male["piece"], {}).get("ports", {}))
    for what, skip in (("ports", theirs), ("lines", set())):
        said = {sex: {k: [name[sex][i] for i in v] for k, v in d[what].items() if k not in skip} for sex, d in both.items()}
        differ = sorted(k for k in said["male"].keys() | said["female"].keys() if said["male"].get(k) != said["female"].get(k))
        if differ:
            bad.append(f"{what} differ: {', '.join(differ)}")
    return bad


def repeat(first, second):
    """S8: two runs give the same file."""
    bad = []
    if len(first["points"]) != len(second["points"]):
        return [f"{len(first['points'])} points, then {len(second['points'])}"]
    gap = np.abs(np.array(first["points"]) - np.array(second["points"])).max()
    if gap > SAME:
        bad.append(f"points move by {gap:.1e} from one run to the next")
    bad += [f"{what} differ from one run to the next" for what in ("faces", "zone", "ports", "lines", "includes")
            if first[what] != second[what]]
    for name, v in first["landmarks"].items():
        if name not in second["landmarks"] or np.abs(np.subtract(v, second["landmarks"][name])).max() > SAME:
            bad.append(f"landmark {name} differs from one run to the next")
    return bad


def bends(d, poses, tests, stretch=None):
    """S10: in no test pose a quad folds over 90 degrees; with `stretch`, no edge over that many times its length."""
    at, faces, bad = np.array(d["points"], float), d["faces"], []
    edge = lambda p: np.array([[np.linalg.norm(p[f[i]] - p[f[i - 1]]) for i in range(4)] for f in faces])
    rest = edge(at) if stretch else None
    for name in tests:
        if name not in poses:
            bad.append(f"no pose `{name}`")
            continue
        p = np.array(poses[name], float)
        twist = quality(p, faces)[0]
        bad += [f"{name}: quad {k} folded {twist[k]:.1f}°, {at_face(d, k)}" for k in np.where(twist > 90)[0]]
        if stretch:
            times = (edge(p) / np.maximum(rest, 1e-12)).max(1)
            bad += [f"{name}: edge {times[k]:.1f} times as long, {at_face(d, k)}" for k in np.where(times > stretch)[0]]
    return bad


def own_quads(d):
    """Quads of the piece itself in a whole body, both sides."""
    return 2 * sum(o == d["piece"] for o in face_pieces(d))


def table(name, pieces=PIECES):
    """S1, the entry of a piece: complete, its module there, and each piece it is joined to sharing a port with it."""
    entry = pieces[name]
    lost = [k for k in ("module", "joined", "ports", "quads", "sexes", "tests") if k not in entry]
    if lost:
        return [f"pieces.toml has no {', '.join(lost)}"]
    bad = [] if os.path.exists(os.path.join(HERE, entry["module"] + ".py")) else [f"no file {entry['module']}.py"]
    for other in entry["joined"]:
        if other not in pieces:
            bad.append(f"joined to {other}, which is not a piece")
        elif name not in pieces[other]["joined"]:
            bad.append(f"joined to {other}, which does not say so")
        else:
            shared = entry["ports"].keys() & pieces[other]["ports"].keys()
            if not shared:
                bad.append(f"joined to {other} and no port in common")
            bad += [f"port {port}: {entry['ports'][port]} points here, {pieces[other]['ports'][port]} in {other}" for port in shared
                    if entry["ports"][port] != pieces[other]["ports"][port]]
    return bad


def built(d, pieces=PIECES):
    """S1, what was built against its entry: name, ports and counts, budget of quads."""
    name = d["piece"]
    if name == WHOLE:
        entry = dict(ports={})
    else:
        entry = pieces[name]
    bad = [f"no port {port} in the file" for port in entry["ports"] if port not in d["ports"]]
    for port, ids in d["ports"].items():
        owners = [entry] if port in entry["ports"] else [pieces[n] for n in d["includes"] if port in pieces[n]["ports"]]
        if not owners:
            bad.append(f"port {port} is in no entry of pieces.toml")
        bad += [f"port {port}: {len(ids)} points, {o['ports'][port]} in pieces.toml" for o in owners[:1] if len(ids) != o["ports"][port]]
    if name != WHOLE and own_quads(d) > entry["quads"]:
        bad.append(f"{own_quads(d)} quads in the whole body, budget {entry['quads']}")
    return bad


def commands(pieces=PIECES, folder=HERE):
    """S2: every piece is made by `build(sex)` of its module, and nothing in pieces/ but pieces.py is run by hand."""
    bad = []
    for name in sorted(f for f in os.listdir(folder) if f.endswith(".py")):
        with open(os.path.join(folder, name), encoding="utf-8") as fh:
            source = fh.read()
        if name not in ("pieces.py", "test_pieces.py") and re.search(r"^if __name__ ==", source, re.M):
            bad.append(f"{name} has a command line of its own")
        bad += [f"{name} has no build(sex) for {p}" for p, e in pieces.items() if e["module"] + ".py" == name
                and not re.search(r"^def build\(sex\)", source, re.M)]
    return bad


def third_party(name):
    """S12: the files of others that the piece reads are in work/, there, and not in git."""
    bad = []
    for kind, v in VENDOR.items():
        if name not in v["pieces"]:
            continue
        bad += [f"{f} is not under work/" for f in v["files"] if not f.startswith("work/")]
        if missing(kind):
            bad.append(missing(kind))
        git = subprocess.run(["git", "-C", MODELS, "ls-files", "--", "work", *v["files"]], capture_output=True, text=True)
        bad += [f"in git: {f}" for f in git.stdout.split()]
    return bad
