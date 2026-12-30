"""Two runs from nothing give the same pictures, byte by byte.   .venv/bin/python tests/same_twice.py [recipe]"""
import hashlib
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
name = sys.argv[1] if len(sys.argv) > 1 else "weapons"


def pictures():
    d = os.path.join(ROOT, "out", name)
    out = {}
    for f in sorted(os.listdir(d)):
        if f.endswith(".png"):
            with open(os.path.join(d, f), "rb") as fh:
                out[f] = hashlib.sha256(fh.read()).hexdigest()
    return out


runs = []
for _ in range(2):
    subprocess.run([sys.executable, os.path.join(ROOT, "run.py"), name, "uv", "maps", "compose"], check=True, capture_output=True)
    runs.append(pictures())
other = [f for f in runs[0] if runs[0][f] != runs[1].get(f)]
print("TEST same pictures twice:", len(runs[0]), "files", "PASS" if not other else f"FAIL {other}")
sys.exit(bool(other))
