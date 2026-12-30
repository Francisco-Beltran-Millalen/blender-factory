"""Shared by the Blender stages and the numpy stages: paths, recipes, hashes."""
import fnmatch
import hashlib
import json
import os
import tomllib

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
REPO = os.path.dirname(ROOT)


def recipe(name):
    with open(os.path.join(ROOT, "recipes", name + ".toml"), "rb") as fh:
        r = tomllib.load(fh)
    r["name"] = name
    return r


def materials():
    with open(os.path.join(ROOT, "materials.toml"), "rb") as fh:
        return tomllib.load(fh)


def folder(kind, name):
    d = os.path.join(ROOT, kind, name)
    os.makedirs(d, exist_ok=True)
    return d


def work(name, kind, file=None):
    """work/<recipe>/<kind>/: maps, steps, renders, godot, boards or paint."""
    assert kind in ("maps", "steps", "renders", "godot", "boards", "paint"), kind
    d = folder("work", os.path.join(name, kind))
    return os.path.join(d, file) if file else d


def digest(*arrays):
    h = hashlib.sha256()
    for a in arrays:
        h.update(a.tobytes() if hasattr(a, "tobytes") else json.dumps(a, sort_keys=True).encode())
    return h.hexdigest()[:16]


def match(name, patterns):
    return any(fnmatch.fnmatch(name, p) for p in patterns)


def lookup(table, name, default):
    """Value of the first pattern that fits the name."""
    return next((v for p, v in table.items() if fnmatch.fnmatch(name, p)), default)
