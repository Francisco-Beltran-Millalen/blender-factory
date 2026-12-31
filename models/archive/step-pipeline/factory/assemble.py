import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from factory.run import unfinished_requirements

PARTS = ["generic-leg", "generic-pelvis", "generic-torso", "generic-arm", "generic-foot"]


def main():
    missing = unfinished_requirements({"requires": PARTS})
    if missing:
        print(f"REFUSED assemble: parts not finished: {missing}")
        return 1
    out_dir = ROOT / "work" / "generic-body"
    out_dir.mkdir(parents=True, exist_ok=True)
    command = ["blender", "-b", "--factory-startup", "--python-exit-code", "1", "--python", str(ROOT / "blender" / "assemble.py"), "--", str(out_dir)] + PARTS
    process = subprocess.run(command, capture_output=True, text=True)
    if process.returncode != 0:
        print(process.stdout[-3000:])
        print(process.stderr[-3000:])
        return 1
    summary = json.loads((out_dir / "summary.json").read_text())
    print(f"ASSEMBLED {out_dir / 'generic-body.blend'}: {summary['triangles_with_mirror']} triangles with mirror")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
