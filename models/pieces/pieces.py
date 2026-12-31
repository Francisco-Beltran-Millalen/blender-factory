#!/usr/bin/env python3
"""The pieces of the body: what there is, how to make it and whether it keeps the standard (docs/methods/standard.md). From models/:

    python3 pieces/pieces.py list                                          the table of the pieces
    python3 pieces/pieces.py build <piece|all> [male|female|both] [--out folder]   writes work/pieces/<piece>_<sex>.json; all: the body too
    python3 pieces/pieces.py check <piece|all>                             the rules, one line each, with the place of every defect
    python3 pieces/pieces.py show  <piece|body> [--out png]                both sexes from four sides, wire, flat and smooth
    python3 pieces/pieces.py job <module> <name> [...]                   long jobs: foot fit, hand fit, head marks and fit, limb study

Plain python3: it starts Blender itself. No file of a character is opened, but by `job head marks` and `job head fit`, which only read.
"""
import argparse
import importlib
import json
import os
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from piece import MODELS, PIECES, VENDOR, WHOLE, face_pieces, missing

WORK = os.path.join(MODELS, "work", "pieces")
SEXES = ("male", "female")
JOBS = 3                        # Blender runs at the same time, at most
MOST = 8                        # defects of one kind told in a line, unless --all
RULES = ("S1", "S2", "S3", "S4", "S5", "S6", "S7", "S8", "S10", "S12")


# ---------------------------------------------------------------- inside Blender

def worker(order):
    """Builds pieces of one sex in one run, so that each is made once; renders; or runs a job."""
    with open(order) as f:
        o = json.load(f)
    if "job" in o:
        module, name, args = o["job"]
        jobs = getattr(importlib.import_module(module), "JOBS", {})
        if name not in jobs:
            sys.exit(f"{module} has no job {name}: {', '.join(jobs) or 'none'}")
        jobs[name](*args)
    elif "render" in o:
        import view
        view.render(o["render"], o["png"])
    else:
        sex = o["sex"]
        for name in o["pieces"]:
            module = importlib.import_module("whole" if name == WHOLE else PIECES[name]["module"])
            piece = module.build(sex)
            with open(os.path.join(o["out"], f"{name}_{sex}.json"), "w") as f:
                json.dump(piece.file(), f)
            if o["poses"] and name != WHOLE:
                with open(os.path.join(o["out"], f"{name}_{sex}.poses.json"), "w") as f:
                    json.dump(piece.posed(module.poses(piece)), f)
            print(f"BUILT {name} {sex}", flush=True)


# ---------------------------------------------------------------- outside

def blender(order, quiet=True):
    """One Blender run. Gives its output; on failure the reason."""
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f:
        json.dump(order, f)
    try:
        r = subprocess.run(["blender", "-b", "--factory-startup", "--python-exit-code", "1", "--python", os.path.abspath(__file__), "--",
                            "worker", f.name],
                           capture_output=True, text=True)
    finally:
        os.unlink(f.name)
    out = r.stdout + r.stderr
    if r.returncode:
        lines = [x for x in out.splitlines() if x.strip() and not x.startswith(("Blender ", "BUILT "))]
        sys.exit("Blender failed:\n" + "\n".join(lines[-14:]))
    return out


def together(orders, jobs):
    with ThreadPoolExecutor(max(1, min(jobs, JOBS))) as pool:
        return list(pool.map(blender, orders))


def needed(names):
    """Stops with the message of S12 when a file that no piece can do without is not there."""
    lost = [missing(k) for k, v in VENDOR.items() if not v.get("optional") and set(names) & {*v["pieces"], WHOLE} and missing(k)]
    if lost:
        sys.exit("S12 " + "; ".join(lost))


def cmd_list(a):
    rows = [("piece", "module", "joined to", "ports", "quads", "sexes", "test poses")]
    rows += [(n, e["module"] + ".py", " ".join(e["joined"]), " ".join(f"{k}:{v}" for k, v in e["ports"].items()), str(e["quads"]),
              " ".join(e["sexes"]), str(len(e["tests"]))) for n, e in PIECES.items()]
    wide = [max(len(r[i]) for r in rows) for i in range(len(rows[0]))]
    for r in rows:
        print("  ".join(c.ljust(w) for c, w in zip(r, wide)).rstrip())


def names_of(word):
    return [*PIECES] if word == "all" else [word]


def cmd_build(a):
    out = os.path.abspath(a.out or WORK)
    os.makedirs(out, exist_ok=True)
    names = names_of(a.piece) + ([WHOLE] if a.piece == "all" else [])
    needed(names)
    sexes = SEXES if a.sex == "both" else (a.sex,)
    together([dict(sex=s, pieces=names, out=out, poses=True) for s in sexes], a.jobs)
    for s in sexes:
        for n in names:
            with open(os.path.join(out, f"{n}_{s}.json")) as f:
                d = json.load(f)
            print(f"{os.path.join(out, f'{n}_{s}.json')}: {len(d['points'])} points, {len(d['faces'])} quads in the half")


def load(folder, name):
    path = os.path.join(folder, name)
    if not os.path.exists(path):
        return {}
    with open(path) as f:
        return json.load(f)


def told(defects, accept, every):
    """What is left of the defects of one rule, and those that pieces.toml accepts."""
    left = [x for x in defects if x not in accept]
    shown = left if every else left[:MOST]
    more = f"; and {len(left) - len(shown)} more (--all)" if len(left) > len(shown) else ""
    known = f"; accepted: {len(defects) - len(left)}" if len(defects) > len(left) else ""
    return len(left), f"{len(left)}: " * (len(left) > 1) + "; ".join(shown) + more + known if left else known[2:]


def checked(name, runs):
    """The defects of one piece by rule, and a line of numbers. runs: two folders with what two Blender runs built."""
    import rules
    first, second = runs
    found, numbers, built = {r: [] for r in RULES}, [], {}
    entry = PIECES.get(name)
    sexes = entry["sexes"] if entry else SEXES
    if entry:
        found["S1"] += rules.table(name)
        found["S2"] += rules.commands()
        found["S12"] += rules.third_party(name)
    for sex in sexes:
        d = load(first, f"{name}_{sex}.json")
        say = lambda rule, bad: found[rule].extend(f"{sex}: {x}" for x in bad)
        wrong = rules.form(d)
        say("S3", wrong)
        if wrong:
            continue
        built[sex] = d
        say("S1", rules.built(d))
        say("S4", rules.space(d))
        say("S5", rules.surface(d))
        say("S6", rules.openings(d))
        if second:
            say("S8", rules.repeat(d, load(second, f"{name}_{sex}.json")))
        if entry and entry["tests"]:
            poses = load(first, f"{name}_{sex}.poses.json")
            say("S10", rules.bends(d, poses, entry["tests"], entry.get("stretch")))
        numbers.append(f"{sex} {measured(d)}")
    if len(built) == 2 and entry:
        found["S7"] += rules.sexes(built["male"], built["female"], entry.get("own"))
    if entry and not entry["tests"] and not entry.get("no_poses"):
        found["S10"].append("no test poses, and pieces.toml does not say why (no_poses)")
    return found, numbers


def measured(d):
    """Numbers that are no rule: size, shape of the quads, poles."""
    import numpy as np

    import rules
    from mesh import around, edges_of, quality
    own = [f for f, o in zip(d["faces"], face_pieces(d)) if d["piece"] in (o, WHOLE)]
    p = np.array(d["points"])
    twist, aspect = quality(p, own)
    rim = {i for e, k in edges_of(d["faces"]).items() if len(k) == 1 for i in e}
    near = around(d["faces"])
    poles = [len(near[i]) for i in {i for f in own for i in f} - rim]
    quads = 2 * len(own) if d["piece"] == WHOLE else rules.own_quads(d)
    return (f"{quads} quads, twist {twist.max():.0f}° ({(twist > 35).sum()} over 35°), aspect {aspect.max():.1f}, "
            f"poles 3: {poles.count(3)}, 5: {poles.count(5)}")


def cmd_check(a):
    names = names_of(a.piece)
    needed(names)
    whole = [WHOLE] if a.piece == "all" else []
    with tempfile.TemporaryDirectory() as folder:
        runs = [os.path.join(folder, n) for n in ("first", "second")]
        for r in runs:
            os.makedirs(r)
        together([dict(sex=s, pieces=names + (whole if r == runs[0] else []), out=r, poses=r == runs[0]) for r in runs
                  for s in SEXES], a.jobs)
        errors = 0
        for name in names + whole:
            found, numbers = checked(name, runs if name != WHOLE else (runs[0], None))
            entry = PIECES.get(name, {})
            skipped = set() if entry else {"S1", "S2", "S7", "S8", "S10",
                                           "S12"}      # the body is not an entry: its pieces are tested one by one
            for rule in RULES:
                if rule in skipped:
                    continue
                count, text = told(found[rule], entry.get("accept", []), a.all)
                errors += count
                word = "FAIL" if count else "none" if rule == "S10" and not entry["tests"] else "ok"
                if word == "none":
                    text = f"no test pose: {entry['no_poses']}"
                print(f"{name:7} {rule:4}{word:5}{text}".rstrip())
            print(f"{name:7} --  {' | '.join(numbers)}")
    print(f"{errors} defects" if errors else "all rules kept")
    sys.exit(bool(errors))


def cmd_show(a):
    needed([a.piece])
    os.makedirs(WORK, exist_ok=True)
    out = os.path.abspath(a.out or os.path.join(WORK, a.piece + ".png"))
    with tempfile.TemporaryDirectory() as folder:
        together([dict(sex=s, pieces=[a.piece], out=folder, poses=False) for s in SEXES], a.jobs)
        blender(dict(render=[os.path.join(folder, f"{a.piece}_{s}.json") for s in SEXES], png=out))
    print(out)


def cmd_job(a):
    args = [os.path.abspath(x) if x.endswith(".json") else x for x in a.args]
    out = blender(dict(job=[a.module, a.name, args]))
    print("\n".join(x for x in out.splitlines() if not x.startswith(("Blender ", "BUILT ")) and x.strip()))


def main():
    if "--" in sys.argv and sys.argv[sys.argv.index("--") + 1] == "worker":
        return worker(sys.argv[-1])
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    s = p.add_subparsers(dest="cmd", required=True)
    s.add_parser("list")
    for cmd, choices in (("build", ["all", *PIECES]), ("check", ["all", *PIECES]), ("show", [*PIECES, WHOLE])):
        q = s.add_parser(cmd)
        q.add_argument("piece", choices=choices, metavar="piece")
        q.add_argument("--jobs", type=int, default=JOBS, help="Blender runs at the same time, at most 3")
        if cmd == "build":
            q.add_argument("sex", nargs="?", default="both", choices=[*SEXES, "both"])
        if cmd == "check":
            q.add_argument("--all", action="store_true", help="every defect, not the first ones")
        else:
            q.add_argument("--out")
    q = s.add_parser("job")
    q.add_argument("module")
    q.add_argument("name")
    q.add_argument("args", nargs="*")
    a = p.parse_args()
    globals()["cmd_" + a.cmd](a)


if __name__ == "__main__":
    main()
