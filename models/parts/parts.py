#!/usr/bin/env python3
"""The parts of every character: what is approved, what is wrong and what comes next. Method: docs/methods/parts.md. From models/:

    python3 parts/parts.py status [character]            table of parts, and the next one to work on
    python3 parts/parts.py check  <character>            measures every part and says where each defect is
    python3 parts/parts.py sheet  <character> <part>     picture of the part, straight and bent, beside its references
    python3 parts/parts.py approve <character> <part>    only after the user says yes; refuses with errors, or if a part before it is not approved
    python3 parts/parts.py references                    every reference has to be in references/README.md
"""
import argparse
import datetime
import json
import os
import subprocess
import sys
import tempfile
import tomllib
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
MODELS = os.path.dirname(HERE)
APPROVED = os.environ.get("APPROVED", os.path.join(HERE, "approved.json"))      # another file, for the tests
WORK = os.path.join(MODELS, "work", "parts")


def table(name):
    with open(os.path.join(HERE, name + ".toml"), "rb") as fh:
        return tomllib.load(fh)


CHARACTERS, PARTS = table("characters"), table("parts")
PARTS.pop("limits")


def approvals():
    if not os.path.exists(APPROVED):
        return {}
    with open(APPROVED, encoding="utf-8") as fh:
        return json.load(fh)


def measure(name, *more):
    """Blender reads the character and answers; the file is never saved."""
    with tempfile.TemporaryDirectory() as folder:
        out = os.path.join(folder, "out.json")
        r = subprocess.run(["blender", "-b", "--factory-startup", "--python-exit-code", "1", "--python", os.path.join(HERE, "measure.py"), "--", name, out, *more],
                           capture_output=True, text=True)
        if r.returncode or not os.path.exists(out):
            sys.exit(f"{name}: Blender failed\n" + "\n".join((r.stdout + r.stderr).splitlines()[-8:]))
        with open(out, encoding="utf-8") as fh:
            found = json.load(fh)
    keep = CHARACTERS[name].get("accept", {})
    for part, s in found.items():
        s["errors"] = [e for e in s["errors"] if e not in keep.get(part, [])]
    return found


def state(name, part, found, given):
    if part not in found:
        return "-"
    kept = given.get(name, {}).get(part)
    if not kept:
        return "errors" if found[part]["errors"] else "pending"
    return "approved" if kept["stamp"] == found[part]["stamp"] else "CHANGED"


def following(name, found, given):
    """The first part in the order that is not approved and whose previous parts are."""
    for part, p in PARTS.items():
        if part in found and state(name, part, found, given) != "approved" and all(state(name, a, found, given) in ("approved", "-") for a in p["after"]):
            return part


def cmd_status(a):
    names, given = [a.character] if a.character else list(CHARACTERS), approvals()
    with ThreadPoolExecutor(2) as pool:
        for name, found in zip(names, pool.map(measure, names)):
            print(f"\n{name}  ({CHARACTERS[name]['file']}, {sum(s['triangles'] for s in found.values())} triangles in the half)")
            for part in PARTS:
                if part in found:
                    s = found[part]
                    print(f"  {part:9} {state(name, part, found, given):9} {'; '.join(s['errors'] + s['warnings'])}")
            print("  next:", following(name, found, given) or "nothing, all approved")


def cmd_check(a):
    found, bad = measure(a.character), False
    for part in (p for p in PARTS if p in found):
        s = found[part]
        print(f"{part}: {s['triangles']} triangles, {s['quads']} quads" + (f", bent 90° keeps {s['bend']['volume']:.0%}, loops {s['bend']['outer']} outside and {s['bend']['inner']} inside" if "bend" in s else ""))
        for e in s["errors"]:
            print("   ERROR  ", e)
        for w in s["warnings"]:
            print("   warning", w)
        for kind in ("flat", "folded", "crossed"):
            if s[kind]:
                print(f"      {kind}, object and face:", s[kind][:8], "..." if len(s[kind]) > 8 else "")
        bad |= bool(s["errors"])
    sys.exit(bad)


def cmd_sheet(a):
    with tempfile.TemporaryDirectory() as folder:
        found = measure(a.character, a.part, folder)
        if a.part not in found:
            sys.exit(f"{a.character} has no {a.part}")
        views = [os.path.join(folder, v + ".png") for v in ("front", "quarter", "side", "back", "bent")]
        refs = [os.path.join(MODELS, "references", r) for r in PARTS[a.part]["references"]]
        missing = [r for r in refs if not os.path.exists(r)]
        os.makedirs(WORK, exist_ok=True)
        out = os.path.join(WORK, f"{a.character}_{a.part}.png")
        tiles = [v for v in views if os.path.exists(v)] + [r + "[0]" for r in refs if r not in missing]
        subprocess.run(["magick", "montage", *tiles, "-resize", "640x640", "-tile", "4x", "-geometry", "640x640+4+4", "-background", "#808080", out], check=True)
    for r in missing:
        print("not in this copy:", os.path.relpath(r, MODELS))
    print(out)


def cmd_approve(a):
    found, given = measure(a.character), approvals()
    if a.part not in found:
        sys.exit(f"{a.character} has no {a.part}")
    before = [p for p in PARTS[a.part]["after"] if state(a.character, p, found, given) not in ("approved", "-")]
    if before:
        sys.exit(f"approve first: {', '.join(before)}")
    if found[a.part]["errors"]:
        sys.exit(f"{a.part}: {'; '.join(found[a.part]['errors'])}")
    given.setdefault(a.character, {})[a.part] = {"stamp": found[a.part]["stamp"], "date": str(datetime.date.today()), "note": a.note}
    with open(APPROVED, "w", encoding="utf-8") as fh:
        json.dump(given, fh, indent=1, ensure_ascii=False, sort_keys=True)
        fh.write("\n")
    print(f"{a.character} {a.part}: approved.", *(["Still open: " + "; ".join(found[a.part]["warnings"])] if found[a.part]["warnings"] else []))


def cmd_references(a):
    root = os.path.join(MODELS, "references")
    with open(os.path.join(root, "README.md"), encoding="utf-8") as fh:
        index = fh.read()
    # a folder named in the index covers what is inside it
    lost = []
    for folder, _, files in os.walk(root):
        for f in files:
            path = os.path.relpath(os.path.join(folder, f), root)
            pieces = path.split(os.sep)
            if path != "README.md" and f"`{path}`" not in index and not any(f"`{'/'.join(pieces[:i])}/`" in index for i in range(1, len(pieces))):
                lost.append(path)
    wrong = [f"{part}: {r}" for part, p in PARTS.items() for r in p["references"] if f"`{r}`" not in index]
    for x in lost:
        print("not in the index:", x)
    for x in wrong:
        print("parts.toml uses one that the index does not explain:", x)
    if not lost and not wrong:
        print("every reference is in the index")
    sys.exit(bool(lost or wrong))


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    s = p.add_subparsers(dest="cmd", required=True)
    who = dict(choices=list(CHARACTERS), metavar="character")
    part = dict(choices=list(PARTS), metavar="part")
    s.add_parser("status").add_argument("character", nargs="?", **who)
    s.add_parser("check").add_argument("character", **who)
    for cmd in ("sheet", "approve"):
        q = s.add_parser(cmd)
        q.add_argument("character", **who)
        q.add_argument("part", **part)
        if cmd == "approve":
            q.add_argument("--note", default="", help="what the user said")
    s.add_parser("references")
    a = p.parse_args()
    globals()["cmd_" + a.cmd](a)


if __name__ == "__main__":
    main()
