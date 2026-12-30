# models

Low-poly models built in Blender by scripts, one checked step at a time. No poses here.

| Need | Read |
|---|---|
| What is approved and what comes next | `python3 parts/parts.py status` |
| How a character is made, part by part | `docs/methods/parts.md` |
| What each reference teaches | `references/README.md` |
| Rules, values and commands per domain | `docs/methods/README.md` |
| Characters: goblin, orcs, dwarf, tiefling, hobgoblin | `docs/methods/races.md` |
| Body parts and proportions | `docs/methods/body.md` |

## The base, `base/body.blend`

Five objects, one mesh. Each object shows one shape key: `human` (the basis), `dwarf`, `elf`, `orc`, `goblin`.
- Move vertices on `human`: every race follows.
- Move vertices on another race: only that race changes.
- Add geometry on any: every race gets it. Leave Edit Mode before moving vertices again; done in the same visit, the move stays in the human.
- No script overwrites this file. `save_base.py` refuses if it exists.

Every part has a Mirror X modifier. The parts meet at shared rings, so joining them is a merge by distance.

## Layout

| Path | What |
|---|---|
| `parts/` | The characters (`characters.toml`), the order of the parts (`parts.toml`), approvals, checks and the bend test. |
| `cases/<name>.json` | One modelling job. `generic-body.json` holds the measured values and every [proposal] for the generic parts. |
| `ontology.toml` | What every race shares: operation, landmarks, hinges and ports of each part. |
| `races.toml` | Numbers that make a race of the generic body, over the human baseline. Not `races/races.toml`, the recipes of `make_race.py`. |
| `factory/ontology.py` | Checks the finished meshes against the ontology. |
| `factory/foot_spec.py`, `blender/foot_*.py` | The foot: spec, actions and checks. |
| `references/` | By subject, with an index: joints, face, hard surfaces, whole meshes, proportions. Third-party files are not in git. |
| `factory/pipeline.py` | The ordered step lists, one per part. Single source for the runner and Blender. |
| `factory/reference_sheet.py` | Leg R00. Reads the sheet, checks it, and writes landmark heights and silhouette profiles. |
| `factory/body_spec.py` | R00 for the generic parts. Computes every ring vertex from ANSUR II, the goblin and the finished leg. |
| `factory/run.py` | Runner and ledger. Refuses a step whose predecessors have not passed, whose required parts are unfinished, or whose required parts changed since its R00. |
| `factory/assemble.py` | Joins the finished parts into `work/generic-body/generic-body.blend` and renders them. |
| `factory/preview.py` | Overlays the leg mesh on the reference crops. |
| `blender/leg_*.py` | Leg actions, checks and renders. |
| `blender/body_steps.py`, `body_checks.py` | Actions and checks for the pelvis, torso and arm. |
| `blender/kit.py`, `render.py` | Shared bmesh helpers and review renders. |
| `blender/run_step.py` | Runs one step inside headless Blender: action, snapshot, check, export, render. |
| `docs/methods/` | Specifications: tokens, rules with id, checks. |
| `races/`, `goblin/` | The characters and the scripts that make them. `versions/` holds earlier sculpts. |
| `research/` | Source material: analyses and the ANSUR II script. |
| `base/body.blend` | The approved body, edited by hand. |
| `gear/` | Clothes, hair and held things for any model: recipes (`accessories.toml`), models (`bodies.toml`) and their engine (`docs/methods/gear.md`). |
| `godot/` | Test project: the dressed characters moving, and the `cloth_springs` add-on (`docs/methods/gear.md`). |
| `surface/` | The build that made `base/`: `make.py`, its checks, and the limits in `humanoid.toml` and `face.toml`. |
| `work/<case>/` | Generated, git-ignored: `ledger.json`, `steps/*.blend`, `results/*.json`, `renders/*.png`. |

## Usage

```
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/python factory/run.py all
for part in pelvis torso arm; do .venv/bin/python factory/run.py all --case cases/generic-$part.json; done
.venv/bin/python factory/assemble.py
.venv/bin/python factory/run.py status --case cases/generic-torso.json
```

Running a step clears the ledger from that step onward, so every later step must pass again.
