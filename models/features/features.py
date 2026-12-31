#!/usr/bin/env python3
"""The variants that make a race: what there is, how to make it, whether it keeps the rules (docs/methods/features.md). From models/:

    python3 features/features.py list
    python3 features/features.py build <kind|all> [variant]          writes work/features/<kind>_<variant>_<sex>.json
    python3 features/features.py check <kind|all> [variant]
    python3 features/features.py show  <kind> [variant] [--out png] [--sex male|female]   one row per variant, on the head
    python3 features/features.py check | show set [name]             several features on one head: features/sets/<name>.toml

Plain python3: it starts Blender itself, and builds the head or the body with pieces/pieces.py when it is missing or older than the pieces (--fresh: again).
"""
import argparse
import importlib
import json
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from feature import KINDS, MODELS, SETS, Host

WORK = os.path.join(MODELS, "work", "features")
SEXES = ("male", "female")
NEEDED = ("attach", "triangles", "variant")


def host_of(kind):
    """What carries a kind: its `host`, the head unless it says `body`."""
    return KINDS[kind].get("host", "head")


def host_path(sex, host="head"):
    return os.path.join(MODELS, "work", "pieces", f"{host}_{sex}.json")


def set_host(name):
    """A set is built on the body when one of its features needs it; the body has the head in it."""
    return "body" if any(host_of(k) == "body" for k in SETS[name]["features"]) else "head"


# ---------------------------------------------------------------- inside Blender

def tree_of(p, faces):
    from mathutils.bvhtree import BVHTree
    return BVHTree.FromPolygons([tuple(q) for q in p], faces)


def crossings(p, faces):
    """Pairs of faces that go through each other, with the quads cut on the diagonal that is worse: an engine may take either."""
    worst = 0
    for cut in (faces, [f[1:] + f[:1] for f in faces]):
        tree = tree_of(p, cut)
        worst = max(worst, sum(x < y and not set(faces[x]) & set(faces[y]) for x, y in tree.overlap(tree)))
    return worst


def shape_defects(f, again, host):
    """V10: the head with its points moved is still the same mesh, fast at the neck, and no worse."""
    import numpy as np
    from mesh import quality
    p, old, bad = f.points, host.points, []
    if len(p) != len(old) or f.faces != host.faces:
        return ["V10 a shape moves the points of the head: same points, same faces"]
    if not np.array_equal(p, again.points):
        bad.append("V7 two builds differ")
    step = np.linalg.norm(p - old, axis=1)
    if step.max() < 1e-5:
        bad.append("V10 nothing moves")
    if step[old[:, 2] < host.landmarks["throat"][2]].max() > 1e-9 or step[host.ports["neck"]].max() > 1e-9:
        bad.append("V10 it moves the neck or what is under it")
    middle = np.abs(old[:, 0]) < 1e-9
    if np.abs(p[middle, 0]).max() > 1e-9 or p[~middle, 0].min() <= 0:
        bad.append("V10 a point leaves the middle line or goes over it")
    quads = [q for q in f.faces if len(q) == 4]
    was, now = quality(old, quads)[0], quality(p, quads)[0]
    bad += [f"V5 quad folded {now[k]:.0f}° at {p[quads[k]].mean(0).round(3)}" for k in np.where((now > 90) & (was <= 90))[0]][:4]
    more = crossings(p, f.faces) - crossings(old, f.faces)
    if more > 0:
        bad.append(f"V5 {more} more pairs of faces go through each other")
    return bad


def clashes(made):
    """V11: two features of a set do not go through each other; cards of hair may."""
    solid = [(k, tree_of(f.points, f.faces)) for k, f in made if KINDS[k]["attach"] != "shape" and not KINDS[k].get("cards")]
    return [f"V11 {a} goes through {b}" for n, (a, s) in enumerate(solid) for b, t in solid[n + 1:] if s.overlap(t)]


def set_built(name, sex, out):
    """The features of a set, the shapes first, each on the head that the one before left. Gives the defects."""
    host, made, bad = Host(host_path(sex, set_host(name))), [], []
    for kind, variant in sorted(SETS[name]["features"].items(), key=lambda x: KINDS[x[0]]["attach"] != "shape"):
        module, numbers = importlib.import_module(kind), KINDS[kind]["variant"][variant]
        if "colour" in numbers:                 # hair and beard of one race have one colour
            numbers = numbers | {"colour": SETS[name].get("colour", numbers["colour"])}
        f = module.build(numbers, host)
        bad += [f"{kind} {variant}: {b}" for b in defects(kind, f, module.build(numbers, host), host, numbers)]
        made.append((kind, f))
        with open(os.path.join(out, f"{name}_{sex}_{len(made)}.json"), "w") as fh:
            json.dump(f.file(kind, variant, sex), fh)
        if KINDS[kind]["attach"] == "shape":
            host = host.moved(f.points)
    return bad + clashes(made), len(made)


def defects(kind, f, again, host, numbers=None):
    """V2 to V7 for one variant on one body; a module may add its own rules with `rules(feature, variant, host)`."""
    import numpy as np
    from mesh import borders, edges_of, quality
    table, bad = KINDS[kind], []
    p, faces = f.points, f.faces
    if not np.isfinite(p).all():
        return ["V5 a point is not a number"]
    if table["attach"] == "shape":
        return shape_defects(f, again, host)
    if not np.array_equal(p, again.points) or faces != again.faces:
        bad.append("V7 two builds differ")
    bad += [f"V4 {z}: a face of {len(q)} points" for q, z in zip(faces, f.zone) if len(q) != 4 and not (z == "tip" and len(q) == 3)][:4]
    edges = edges_of(faces)
    bad += [f"V5 edge with {len(k)} faces at {p[list(e)].mean(0).round(3)}" for e, k in edges.items() if len(k) > 2][:4]
    loose = set(range(len(p))) - {i for q in faces for i in q} - (set(f.root) if table["attach"] == "port" else set())
    if loose:
        bad.append(f"V5 {len(loose)} loose points")
    quads = [q for q in faces if len(q) == 4]
    twist = quality(p, quads)[0] if quads else np.zeros(1)
    bad += [f"V5 quad folded {twist[k]:.0f}° at {p[quads[k]].mean(0).round(3)}" for k in np.where(twist > 90)[0]][:4]
    bad += getattr(importlib.import_module(kind), "rules", lambda *a: [])(f, numbers, host)
    triangles = sum(len(q) - 2 for q in faces) * (1 if f.middle else 2)
    if triangles > table["triangles"]:
        bad.append(f"V6 {triangles} triangles, budget {table['triangles']}")
    if table["attach"] == "port":
        ring = host.ring(table["port"])
        if len(f.root) != len(ring) or np.abs(p[f.root] - ring).max() > 1e-6:
            bad.append(f"V3 the root is not the ring {table['port']} of the body")
        sides = {(q[i - 1], q[i]) for q in faces for i in range(len(q))}
        along = list(zip(f.root, f.root[1:] + f.root[:1]))
        # the feature runs along each side of the port the other way than the face of the body that stays beside it, or it is inside out
        ids, gone = (host.lines | host.ports)[table["port"]], host.replaced(table)
        stays = {(q[i - 1], q[i]) for k, q in enumerate(host.faces) if k not in gone for i in range(len(q))}
        ends = zip(ids, ids[1:] + ids[:1])
        wrong = any(((y, x) if (a, b) in stays else (x, y)) not in sides for (x, y), (a, b) in zip(along, ends))
        if wrong:
            bad.append("V5 the faces go round the port the wrong way")
        if crossings(p, faces):
            bad.append(f"V5 {crossings(p, faces)} pairs of faces go through each other")
    elif not table.get("cards"):
        rim = {i for loop in borders(faces) for i in loop}
        out = [i for i in rim if host.skin(p[i])[2] > 0]
        if out:
            bad.append(f"V3 {len(out)} points of the open edge are out of the skin, by {max(host.skin(p[i])[2] for i in out) * 1000:.1f} thousandths")
        if crossings(p, faces):
            bad.append(f"V5 {crossings(p, faces)} pairs of faces go through each other")
        if not f.middle and any(q[0] < 0 and host.skin(q)[2] > 0 for q in p):
            bad.append("V5 it goes through its twin")
    if not table.get("cards") and table["attach"] == "seat":
        q = [p[x] for x in faces]
        inside = sum(np.dot(a[0], np.cross(a[i], a[i + 1])) for a in (x - p.mean(0) for x in q) for i in range(1, len(a) - 1))
        if inside < 0:
            bad.append("V5 normals in")
    return bad


def worker(order):
    with open(order) as f:
        o = json.load(f)
    if "render" in o:
        import show
        return show.render(o["render"], o["png"])
    for name, sex in o.get("sets", []):
        bad, n = set_built(name, sex, o["out"])
        print("FEATURE " + json.dumps([name, sex, n, bad]), flush=True)
    if "sets" in o:
        return None
    for sex in o["sexes"]:
        hosts = {name: Host(host_path(sex, name)) for name in {host_of(k) for k, _ in o["what"]}}
        for kind, variant in o["what"]:
            module, table, host = importlib.import_module(kind), KINDS[kind], hosts[host_of(kind)]
            f = module.build(table["variant"][variant], host)
            bad = defects(kind, f, module.build(table["variant"][variant], host), host, table["variant"][variant]) if o["check"] else []
            with open(os.path.join(o["out"], f"{kind}_{variant}_{sex}.json"), "w") as fh:
                json.dump(f.file(kind, variant, sex), fh)
            n = sum(len(q) - 2 for q in f.faces) * (1 if f.middle else 2)
            print("FEATURE " + json.dumps([kind, variant, sex, n, bad]), flush=True)


# ---------------------------------------------------------------- outside

def blender(order):
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f:
        json.dump(order, f)
    try:
        r = subprocess.run(["blender", "-b", "--factory-startup", "--python-exit-code", "1", "--python", os.path.abspath(__file__), "--", "worker", f.name],
                           capture_output=True, text=True)
    finally:
        os.unlink(f.name)
    if r.returncode:
        sys.exit("Blender failed:\n" + "\n".join((r.stdout + r.stderr).splitlines()[-16:]))
    return [json.loads(x[8:]) for x in r.stdout.splitlines() if x.startswith("FEATURE ")]


def heads(fresh, hosts=("head",)):
    """Builds the hosts that are missing, or older than the library of pieces."""
    folder = os.path.join(MODELS, "pieces")
    changed = max(os.path.getmtime(os.path.join(folder, f)) for f in os.listdir(folder) if f.endswith((".py", ".toml", ".json")))
    for host in sorted(set(hosts)):
        if fresh or any(not os.path.exists(p) or os.path.getmtime(p) < changed for p in (host_path(s, host) for s in SEXES)):
            piece = "all" if host == "body" else host
            subprocess.run([sys.executable, os.path.join(folder, "pieces.py"), "build", piece], check=True, stdout=subprocess.DEVNULL)


def chosen(a):
    kinds = [*KINDS] if a.kind == "all" else [a.kind]
    for k in kinds:
        lost = [n for n in NEEDED if n not in KINDS[k]]
        if lost:
            sys.exit(f"V1 features/{k}.toml has no {', '.join(lost)}")
    what = [(k, v) for k in kinds for v in KINDS[k]["variant"] if a.variant in (None, v)]
    return what or sys.exit(f"no variant {a.variant}: {', '.join(v for k in kinds for v in KINDS[k]['variant'])}")


def made(a, out, check, sexes=SEXES):
    os.makedirs(out, exist_ok=True)
    what = chosen(a)
    heads(a.fresh, [host_of(k) for k, _ in what])
    return blender(dict(what=what, sexes=sexes, out=out, check=check))


def cmd_list(a):
    for kind, t in KINDS.items():
        print(f"{kind:8} {t['attach']:6} up to {t['triangles']} triangles: {', '.join(t['variant'])}")
    print(f"sets: {', '.join(SETS)}")


def cmd_build(a):
    for kind, variant, sex, n, _ in made(a, WORK, False):
        print(f"{os.path.join(WORK, f'{kind}_{variant}_{sex}.json')}: {n} triangles")


def sets_made(a, out):
    names = [n for n in SETS if a.variant in (None, n)] or sys.exit(f"no set {a.variant}: {', '.join(SETS)}")
    heads(a.fresh, [set_host(n) for n in names])
    return blender(dict(sets=[(n, s) for n in names for s in SETS[n]["sexes"] if getattr(a, "sex", None) in (None, s)], out=out))


def cmd_check(a):
    if a.kind == "set":
        with tempfile.TemporaryDirectory() as folder:
            found = sets_made(a, folder)
        for name, sex, n, bad in found:
            print(f"{'FAIL' if bad else 'ok':5}set {name} {sex}: {n} features" + "".join(f"\n       {b}" for b in bad))
        sys.exit(any(b for *_, b in found))
    with tempfile.TemporaryDirectory() as folder:
        found = made(a, folder, True)
    for kind, variant, sex, n, bad in found:
        print(f"{'FAIL' if bad else 'ok':5}{kind} {variant} {sex}: {n} triangles" + "".join(f"\n       {b}" for b in bad))
    sys.exit(any(b for *_, b in found))


def cmd_show(a):
    out = os.path.abspath(a.out or os.path.join(WORK, a.kind + (f"_{a.variant}" if a.variant else "") + ".png"))
    if a.kind == "set":
        with tempfile.TemporaryDirectory() as folder:
            found = sets_made(a, folder)
            os.makedirs(os.path.dirname(out), exist_ok=True)
            blender(dict(render=[(host_path(s, set_host(name)), *(os.path.join(folder, f"{name}_{s}_{k + 1}.json") for k in range(n))) for name, s, n, _ in found], png=out))
        return print(out)
    with tempfile.TemporaryDirectory() as folder:
        found = made(a, folder, False, (a.sex,) if a.sex else SEXES)
        rows = [(host_path(s, host_of(k)), os.path.join(folder, f"{k}_{v}_{s}.json")) for k, v, s, *_ in found]
        if not a.sex:                       # every variant once, man and woman by turns
            names = list(dict.fromkeys((k, v) for k, v, *_ in found))
            rows = [(host_path(SEXES[n % 2], host_of(k)), os.path.join(folder, f"{k}_{v}_{SEXES[n % 2]}.json")) for n, (k, v) in enumerate(names)]
        os.makedirs(os.path.dirname(out), exist_ok=True)
        blender(dict(render=rows, png=out))
    print(out)


def main():
    if "--" in sys.argv and sys.argv[sys.argv.index("--") + 1] == "worker":
        return worker(sys.argv[-1])
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    s = p.add_subparsers(dest="cmd", required=True)
    s.add_parser("list")
    for cmd in ("build", "check", "show"):
        q = s.add_parser(cmd)
        q.add_argument("kind", choices=[*KINDS] + ["all"] * (cmd != "show") + ["set"] * (cmd != "build"))
        q.add_argument("variant", nargs="?")
        q.add_argument("--fresh", action="store_true")
        if cmd == "show":
            q.add_argument("--out")
            q.add_argument("--sex", choices=SEXES)
    a = p.parse_args()
    globals()["cmd_" + a.cmd](a)


if __name__ == "__main__":
    main()
