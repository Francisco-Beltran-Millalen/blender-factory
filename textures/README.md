# textures

The hand-painted method of World of Warcraft's artists, run by script in Blender.
**Start with [docs/method.md](docs/method.md)**: nine steps, each with its value and its source.
It reads the models of `models/` and `animation/` and never writes to them.

```
python -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/python run.py goblin              # uv maps compose blend check render
.venv/bin/python run.py goblin compose      # one stage; after a change of colour this is enough
```

## Workflow

`recipe` → `uv` → `maps` → `compose` → `blend` → `check` → `render` → `export` → `godot`

| Stage | Steps of the method | Does | Writes |
|---|---|---|---|
| `uv` | 0 | seams, unwrap, packing | `work/<recipe>/maps/uv.npz` |
| `maps` | 2, 3 | bakes and measures | `work/<recipe>/maps/`, sheets in `boards/` |
| `compose` | 1, 4 to 8 | the picture, layer by layer | `out/<recipe>/*.png` |
| `blend` | | the model with UVs and materials | `out/<recipe>/<recipe>.blend` |
| `check` | 9 | the rules that can be measured | PASS or FAIL |
| `render` | 9 | fixed views: `render face pbr light:dark` | `work/<recipe>/renders/` |
| `steps` | all | one column per step | `work/<recipe>/boards/<recipe>_method.png` |
| `export` | | glTF per profile, rigged if the recipe has `[rig]` | `out/<recipe>/*.glb` |
| `godot` | 9 | every profile under three lights, after `export` | `work/<recipe>/boards/<recipe>_godot_*.png` |
| `paint open`, `paint keep` | 8 | hand paint in Blender, and back | `paint/<recipe>/` |
| `transfer` | 8 | hand paint to new UVs | `paint/<recipe>/` |

- **New model:** write `recipes/<name>.toml`. `orc_female.toml` is a modular character with clothes, `goblin.toml` a body in one piece painted from a palette. Every material of the model needs a line in `[zones]`.
- **New look:** change `materials.toml` for all, or give the value in the zone's line for one model.
- **The model changed:** run `uv maps`. If there is hand paint, `transfer` before `compose`.
- **Look at it moving:** `godot --path godot`; P profile, L light, C clip.

## Folders

| Path | Holds | In git |
|---|---|---|
| `docs/` | `method.md`, the rules; `references.md`, the sources | yes |
| `recipes/` | one file per model; `weapons.toml` is only the small case of the tests | yes |
| `materials.toml` | smart materials shared by every recipe | yes |
| `paint/<recipe>/` | hand paint, the only pictures that cannot be made again | yes |
| `run.py` | the one command | yes |
| `stages/` | one file per stage, with its name; `maps` has three: `maps_bake`, `maps_measure`, `maps_sheet` | yes |
| `lib/` | what stages share: `common` (paths, recipes), `scene` (reading models), `colour`, `noise`, `paint_layers` | yes |
| `tests/` | `hand_paint.py`, `same_twice.py` | yes |
| `godot/` | the lab | yes |
| `work/<recipe>/` | `maps/ steps/ renders/ godot/ boards/ paint/`: made again at any time | no |
| `out/<recipe>/` | results | no |

## Names

| What | Pattern | Example |
|---|---|---|
| Files and folders | English, `snake_case`, no dates or version numbers | `orc_female` |
| Recipe | the character; the same name in `work/`, `out/` and `paint/` | `goblin.toml` |
| Result | `<recipe>_<set>_<what>.png`, `<recipe>_<profile>.glb` | `goblin_body_normal.png` |
| Set | `body`, `gear` | |
| Profile | `unlit`, `painted`, `pbr` | |
