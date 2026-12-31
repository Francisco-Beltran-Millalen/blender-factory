import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "blender"))

import bpy

import body_checks
import body_steps
import foot_checks
import foot_steps
import kit
import leg_checks
import leg_mesh
import leg_render
import leg_steps
import render
from factory.pipeline import step_by_id, steps_for

ACTIONS = {**body_steps.ACTIONS, **foot_steps.ACTIONS}
CHECKS = {**body_checks.CHECKS, **foot_checks.CHECKS}


def parse():
    argv = sys.argv[sys.argv.index("--") + 1 :]
    parser = argparse.ArgumentParser()
    parser.add_argument("--case", required=True)
    parser.add_argument("--work", required=True)
    parser.add_argument("--step", required=True)
    return parser.parse_args(argv)


def run_leg(ctx, step, work, results):
    ref = json.loads((work / "reference.json").read_text())
    ctx["ref"] = ref
    leg_steps.ACTIONS[step["action"]](ctx, step)
    blend_path = save(work, step)
    checks = leg_checks.CHECKS[step["check"]](ctx, step)
    obj = leg_mesh.leg_object()
    if obj is not None:
        leg_mesh.export_mesh(obj, results / f"{step['id']}.mesh.json")
        knee = leg_mesh.ring_target(ref, "knee")
        leg_render.render_views(renders_dir(work), step["id"], (knee["cx"], knee["cy"], knee["z"]))
    return checks, blend_path


def focus(ctx):
    rings = ctx["body"]["rings"]
    part = ctx["case"]["part"]
    if part == "pelvis":
        return rings["leg_loop"][7], 0.3
    if part == "foot":
        return rings["midfoot"][2], 0.4
    if part == "torso":
        points = rings["armpit"]
        return [sum(point[k] for point in points) / len(points) for k in range(3)], 0.3
    points = rings["elbow"]
    return [sum(point[k] for point in points) / len(points) for k in range(3)], 0.2


def run_body(ctx, step, work, results):
    ctx["body"] = json.loads((work / "body.json").read_text())
    ctx["body_case"] = json.loads((ROOT / "cases" / f"{ctx['case']['body']}.json").read_text())
    ACTIONS[step["action"]](ctx, step)
    blend_path = save(work, step)
    checks = CHECKS[step["check"]](ctx, step)
    obj = body_steps.part_object(ctx["case"])
    if obj is not None:
        kit.export_mesh(obj, results / f"{step['id']}.mesh.json")
        point, scale = focus(ctx)
        render.render_views(renders_dir(work), step["id"], obj, point, scale)
    return checks, blend_path


def save(work, step):
    snapshots = work / "steps"
    snapshots.mkdir(exist_ok=True)
    blend_path = snapshots / f"{step['id']}_{step['name']}.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(blend_path))
    return blend_path


def renders_dir(work):
    path = work / "renders"
    path.mkdir(exist_ok=True)
    return path


def main():
    args = parse()
    case = json.loads(Path(args.case).read_text())
    work = Path(args.work)
    ctx = {"case": case, "work": work, "root": ROOT}
    step = step_by_id(steps_for(case), args.step)
    results = work / "results"
    results.mkdir(exist_ok=True)
    runner = run_leg if case.get("part", "leg") == "leg" else run_body
    checks, blend_path = runner(ctx, step, work, results)
    payload = {"id": step["id"], "passed": all(check["passed"] for check in checks), "checks": checks, "blend": str(blend_path)}
    (results / f"{step['id']}.json").write_text(json.dumps(payload, indent=1))


main()
