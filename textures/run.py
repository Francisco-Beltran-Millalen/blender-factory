"""Runs the stages of one recipe.   .venv/bin/python run.py <recipe> [stage ...]   Without stages: DEFAULT."""
import os
import subprocess
import sys
import time

ROOT = os.path.dirname(os.path.abspath(__file__))
STAGES = {                               # stage: its files, in order, and who runs them
    "uv": [("blender", "uv")],
    "maps": [("blender", "maps_bake"), ("python", "maps_measure"), ("python", "maps_sheet")],
    "compose": [("python", "compose")],
    "blend": [("blender", "blend")],
    "check": [("python", "check")],
    "render": [("blender", "render")],
    "steps": [],
    "export": [("blender", "export")],
    "godot": [],
    "paint": [("blender", "paint")],
    "transfer": [("python", "transfer")],
}
DEFAULT = ("uv", "maps", "compose", "blend", "check", "render")


def command(kind, module, args):
    path = os.path.join(ROOT, "stages", module + ".py")
    return ([sys.executable, path] if kind == "python" else ["blender", "-b", "--factory-startup", "--python-exit-code", "1", "--python", path, "--"]) + args


def run(module, jobs):
    """Runs the commands of one stage side by side."""
    t = time.time()
    env = {**os.environ, "OPENBLAS_NUM_THREADS": "4"}
    ps = [subprocess.Popen(j, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env=env) for j in jobs]
    bad = False
    for p in ps:
        text = p.communicate()[0]
        bad |= p.returncode != 0
        for line in text.splitlines():
            if line[:1].isupper() and line.split()[0].isupper() or p.returncode and line.strip():
                print(line)
    print(f"-- {module} {time.time() - t:.0f} s", flush=True)
    if bad:
        sys.exit(f"{module} failed")


if __name__ == "__main__":
    sys.path.insert(0, os.path.join(ROOT, "lib"))
    import common
    name, stages = sys.argv[1], [a for a in sys.argv[2:] if a in STAGES] or DEFAULT
    extra = [a for a in sys.argv[2:] if a not in STAGES]
    for s in stages:
        if s == "steps":                                                   # the method, one picture per step
            run("compose steps", [command("python", "compose", [name, t, "steps"]) for t in common.recipe(name)["sets"]])
            run("render steps", [command("blender", "render", [name, "steps"])])
            run("boards", [command("python", "boards", [name])])
            continue
        if s == "godot":                                                   # the exported model in the engine, off screen
            common.work(name, "godot")
            run("godot", [["xvfb-run", "-a", "-s", "-screen 0 1280x960x24", "godot", "--path", os.path.join(ROOT, "godot"), "--", "shots", "recipe=" + name]])
            run("boards", [command("python", "boards", [name])])
            continue
        for kind, module in STAGES[s]:
            split = module in ("maps_measure", "compose") and not extra        # one process per set
            run(module, [command(kind, module, [name, *extra, t]) for t in common.recipe(name)["sets"]] if split else [command(kind, module, [name] + extra)])
