# Archive

Nothing here is used, and nothing outside may import it or read it. Kept to look up how something was made. Do not follow it as an example.
The scripts lost their paths when they moved: to run one, check out commit `08e8b7f`, where all of them were in place.

| Folder | What it was | Used now |
|---|---|---|
| `step-pipeline/` | Leg, foot, pelvis, torso and arm in numbered steps with a ledger: `factory/` (runner), `blender/` (actions and checks), `cases/` (one job each), `ontology.toml` and `races.toml` (topology and race multipliers), `torso_figures.py` | `pieces/` |
| `hand-plan/` | Hand with loops of our own fitted to a real one: quads folded between the fingers, not joined to the arm | `pieces/hand.py` |
| `characters/orc_female*.py`, `goblin_ends.*` | First build of the female orc, before she was sculpted by hand | `races/orc_female.blend` |
| `characters/tiefling_*.py` | How the tiefling came from the orc's mesh, and how its head sculpt was fitted | `races/tiefling.blend` |
| `characters/gnm_study.py` | First look at the GNM head | `pieces/head_bend.py` |
| `characters/makehuman_races.py`, `discarded_v15.py` | Tries that were not kept | |

`step-pipeline/races.toml` has the only written multipliers of foot and shoulder per race: read it before giving a race its own proportions.
