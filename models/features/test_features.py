#!/usr/bin/env python3
"""Every variant, built from nothing on man and woman: V1 to V10, the same faces on both, and the sets (V11). From anywhere:

    python3 features/test_features.py [kind ... | set]"""
import json
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import features
from feature import KINDS, SETS

kinds = sys.argv[1:] or [*KINDS, "set"]
features.heads(False, ("head", "body"))
bad = 0
with tempfile.TemporaryDirectory() as folder:
    if "set" in kinds:
        kinds.remove("set")
        for name, sex, _, defects in features.blender(dict(sets=[(n, s) for n in SETS for s in SETS[n]["sexes"]], out=folder)):
            for d in defects:
                print(f"FAIL  set {name} {sex}: {d}")
                bad += 1
        print(f"sets: {', '.join(SETS)}")
    for kind in kinds:
        table = KINDS[kind]
        found = features.blender(dict(what=[(kind, v) for v in table["variant"]], sexes=features.SEXES, out=folder, check=True))
        for _, variant, sex, n, defects in found:
            for d in defects:
                print(f"FAIL  {kind} {variant} {sex}: {d}")
                bad += 1
        for variant in table["variant"]:
            man, woman = (json.load(open(os.path.join(folder, f"{kind}_{variant}_{s}.json"))) for s in features.SEXES)
            if table["attach"] == "port" and man["faces"] != woman["faces"]:
                print(f"FAIL  {kind} {variant}: man and woman have other faces")
                bad += 1
        print(f"{kind}: {len(found)} built")
sys.exit(bool(bad))
