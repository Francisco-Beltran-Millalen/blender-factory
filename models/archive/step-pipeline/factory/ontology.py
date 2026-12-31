import json
import math
import sys
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from factory.pipeline import steps_for

OPERATIONS = {"tube", "turn", "join", "branch", "pierce"}
TOUCH = 0.001


def case_of(name):
    return json.loads((ROOT / "cases" / f"{name}.json").read_text())


def final_mesh(name):
    path = ROOT / "work" / name / "results" / f"{steps_for(case_of(name))[-1]['id']}.mesh.json"
    return json.loads(path.read_text()) if path.exists() else None


def border(mesh):
    count = {}
    for face in mesh["faces"]:
        for a, b in zip(face, face[1:] + face[:1]):
            key = (min(a, b), max(a, b))
            count[key] = count.get(key, 0) + 1
    return [mesh["verts"][index] for index in {index for edge, used in count.items() if used == 1 for index in edge}]


def shared(first, second):
    return sum(1 for a in border(first) if any(math.dist(a, b) <= TOUCH for b in border(second)))


def check():
    parts = tomllib.loads((ROOT / "ontology.toml").read_text())
    races = tomllib.loads((ROOT / "races.toml").read_text())
    built = {name: part for name, part in parts.items() if part["state"] == "built"}
    meshes = {name: final_mesh(part["case"]) for name, part in built.items()}
    out = []
    for name, part in parts.items():
        out.append((part["operation"] in OPERATIONS, f"{name}: operation {part['operation']}, {part['state']}"))
    for name, part in built.items():
        case = case_of(part["case"])
        rings = case.get("rings", case.get("rings_bottom_to_top"))
        out.append((rings == part["landmarks"], f"{name}: one ring per landmark, {len(part['landmarks'])}"))
        for hinge in part["hinges"]:
            inner = part["landmarks"][1:-1]
            out.append((hinge in inner, f"{name}: hinge {hinge} has a loop on each side"))
        for neighbour, count in part["ports"].items():
            if neighbour not in built:
                continue
            other = built[neighbour]["ports"].get(name)
            real = shared(meshes[name], meshes[neighbour]) if meshes[name] and meshes[neighbour] else None
            out.append((count == other == real, f"{name}-{neighbour}: declared {count}, the neighbour says {other}, the meshes share {real}"))
    human = meshes["foot"]
    baseline = {part: set(values) for part, values in races["human"].items()}
    for race, values in races.items():
        out.append(({part: set(numbers) for part, numbers in values.items()} == baseline, f"{race}: same parameters as human"))
        mesh = final_mesh("generic-foot" if race == "human" else f"foot-{race}")
        out.append((mesh is not None and human is not None and mesh["faces"] == human["faces"], f"{race}: foot topology identical to human"))
    return out


def main():
    results = check()
    for passed, text in results:
        print(f"{'ok ' if passed else 'BAD'} {text}")
    return 0 if all(passed for passed, _ in results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
