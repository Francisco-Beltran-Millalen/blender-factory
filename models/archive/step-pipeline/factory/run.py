import argparse
import datetime
import hashlib
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from factory import preview
from factory.pipeline import previous_step, step_by_id, steps_for


def paths(case_path):
    case = json.loads(case_path.read_text())
    work = ROOT / "work" / case["name"]
    work.mkdir(parents=True, exist_ok=True)
    return case, work


def load_ledger(work):
    path = work / "ledger.json"
    return json.loads(path.read_text()) if path.exists() else {"steps": {}}


def save_ledger(work, ledger):
    (work / "ledger.json").write_text(json.dumps(ledger, indent=1))


def final_mesh_digest(name):
    required = json.loads((ROOT / "cases" / f"{name}.json").read_text())
    path = ROOT / "work" / name / "results" / f"{steps_for(required)[-1]['id']}.mesh.json"
    return hashlib.sha256(path.read_bytes()).hexdigest() if path.exists() else None


def unfinished_requirements(case):
    missing = []
    for name in case.get("requires", []):
        required = json.loads((ROOT / "cases" / f"{name}.json").read_text())
        ledger = load_ledger(ROOT / "work" / name)
        if stale_requirements(required, ledger) or any(not ledger["steps"].get(step["id"], {}).get("passed") for step in steps_for(required)):
            missing.append(name)
    return missing


def inputs_digest(case):
    paths = [ROOT / "cases" / f"{case['name']}.json"]
    if "body" in case:
        body = json.loads((ROOT / "cases" / f"{case['body']}.json").read_text())
        paths += [ROOT / "cases" / f"{case['body']}.json", ROOT / body["ratios"]]
    if "race" in case:
        paths += [ROOT / "ontology.toml", ROOT / "races.toml", ROOT / "cases" / "foot-shape.json"]
    paths += sorted((ROOT / "factory").glob("*.py")) + sorted((ROOT / "blender").glob("*.py"))
    digest = hashlib.sha256()
    for path in paths:
        digest.update(path.read_bytes())
    return digest.hexdigest()


def stale_requirements(case, ledger):
    recorded = ledger.get("requires", {})
    stale = [name for name in case.get("requires", []) if name in recorded and recorded[name] != final_mesh_digest(name)]
    if "inputs" in ledger and ledger["inputs"] != inputs_digest(case):
        stale.append("inputs (code, case or data)")
    return stale


def blocked_by(steps, ledger, step_id):
    for step in steps:
        if step["id"] == step_id:
            return None
        if not ledger["steps"].get(step["id"], {}).get("passed"):
            return step["id"]
    return None


def invalidate_from(steps, ledger, step_id):
    ids = [step["id"] for step in steps]
    for later in ids[ids.index(step_id) :]:
        ledger["steps"].pop(later, None)


def run_step(case_path, step_id):
    case, work = paths(case_path)
    steps = steps_for(case)
    missing = unfinished_requirements(case)
    if missing:
        print(f"REFUSED {step_id}: required parts not finished: {missing}")
        return False
    ledger = load_ledger(work)
    stale = stale_requirements(case, ledger)
    if stale and step_id != steps[0]["id"]:
        print(f"REFUSED {step_id}: required parts changed since {steps[0]['id']}: {stale}; run {steps[0]['id']} again")
        return False
    blocker = blocked_by(steps, ledger, step_id)
    if blocker:
        print(f"REFUSED {step_id}: step {blocker} has not passed")
        return False
    invalidate_from(steps, ledger, step_id)
    save_ledger(work, ledger)
    step = step_by_id(steps, step_id)
    result_path = work / "results" / f"{step_id}.json"
    result_path.unlink(missing_ok=True)
    if step["runner"] == "python":
        command = [sys.executable, str(ROOT / "factory" / f"{step['script']}.py"), str(case_path), str(work)]
    else:
        prev = previous_step(steps, step_id)
        command = ["blender", "-b", "--factory-startup"]
        if prev and prev["runner"] == "blender":
            command.append(str(work / "steps" / f"{prev['id']}_{prev['name']}.blend"))
        command += ["--python-exit-code", "1", "--python", str(ROOT / "blender" / "run_step.py"), "--", "--case", str(case_path), "--work", str(work), "--step", step_id]
    process = subprocess.run(command, capture_output=True, text=True)
    if not result_path.exists():
        print(f"ERROR {step_id}: no result written")
        print(process.stdout[-3000:])
        print(process.stderr[-3000:])
        return False
    outcome = json.loads(result_path.read_text())
    if (work / "results" / f"{step_id}.mesh.json").exists() and (work / "reference.json").exists():
        preview.render(work, step_id, f"{step_id} {step['name']}")
    ledger["steps"][step_id] = {"passed": outcome["passed"], "at": datetime.datetime.now().isoformat(timespec="seconds"), "checks": outcome["checks"]}
    if step_id == steps[0]["id"]:
        ledger["requires"] = {name: final_mesh_digest(name) for name in case.get("requires", [])}
        ledger["inputs"] = inputs_digest(case)
    save_ledger(work, ledger)
    print(f"{'PASS' if outcome['passed'] else 'FAIL'} {step_id} {step['name']}")
    for check in outcome["checks"]:
        print(f"   {'ok ' if check['passed'] else 'BAD'} {check['name']}: {check['detail']}")
    return outcome["passed"]


def next_step(case, steps, ledger):
    if stale_requirements(case, ledger):
        return steps[0]["id"]
    for step in steps:
        if not ledger["steps"].get(step["id"], {}).get("passed"):
            return step["id"]
    return None


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=["status", "next", "run", "all"])
    parser.add_argument("step", nargs="?")
    parser.add_argument("--case", default=str(ROOT / "cases" / "generic-leg.json"))
    args = parser.parse_args()
    case_path = Path(args.case).resolve()
    case, work = paths(case_path)
    steps = steps_for(case)
    if args.command == "status":
        ledger = load_ledger(work)
        for step in steps:
            entry = ledger["steps"].get(step["id"])
            state = "-" if entry is None else ("PASS" if entry["passed"] else "FAIL")
            print(f"{step['id']} {state:4} {step['name']}")
        for name in stale_requirements(case, ledger):
            print(f"STALE: {name} changed since {steps[0]['id']}")
        return 0
    if args.command == "run":
        return 0 if run_step(case_path, args.step) else 1
    if args.command == "next":
        step_id = next_step(case, steps, load_ledger(work))
        return 0 if step_id is None or run_step(case_path, step_id) else 1
    while True:
        step_id = next_step(case, steps, load_ledger(work))
        if step_id is None:
            print(f"ALL STEPS PASSED {case['name']}")
            return 0
        if not run_step(case_path, step_id):
            return 1


if __name__ == "__main__":
    raise SystemExit(main())
