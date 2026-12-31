# models

Low-poly bodies and characters built in Blender by scripts and by hand, one checked step at a time. No poses here.
An AI agent or a new contributor starts at [AGENTS.md](AGENTS.md).

| Need | Read |
|---|---|
| What pieces exist | `python3 pieces/pieces.py list` |
| Contract of a piece | [docs/methods/standard.md](docs/methods/standard.md) |
| Features that make a race | `python3 features/features.py list`, [docs/methods/features.md](docs/methods/features.md) |
| Rules of each piece | [docs/methods/pieces.md](docs/methods/pieces.md) |
| What is approved in a character and what comes next | `python3 parts/parts.py status` |
| How a character is made, part by part | [docs/methods/parts.md](docs/methods/parts.md) |
| What each reference teaches | `references/README.md` |
| Rules, values and commands per domain | [docs/methods/README.md](docs/methods/README.md) |
| Characters: goblin, orcs, dwarf, tiefling, hobgoblin | [docs/methods/races.md](docs/methods/races.md) |

## Commands

    python3 pieces/pieces.py list
    python3 pieces/pieces.py build <piece|all> [male|female|both]
    python3 pieces/pieces.py check <piece|all>
    python3 pieces/pieces.py show <piece|body>
    python3 pieces/pieces.py job <module> <name> [...]     # long jobs of one piece: fits, head marks, limb study

    python3 parts/parts.py status [character]
    python3 parts/parts.py check <character>
    python3 parts/parts.py sheet <character> <part>
    python3 parts/parts.py approve <character> <part> --note "..."   # only after the user approves

## Layout

| Path | What |
|---|---|
| `features/` | Variants that make a race, on those pieces: one `.toml` of numbers and one module per kind; `sets/` puts several on one head. |
| `pieces/` | The library of generic body pieces: `pieces.toml` (one entry per piece), `pieces.py` (the command), their code and numbers. |
| `parts/` | Checks and approvals of finished characters: `characters.toml`, `parts.toml`, `approved.json`, the bend and topology tests. |
| `races/`, `goblin/` | The characters and the scripts that make them. `versions/` holds earlier sculpts. |
| `base/body.blend` | The approved body, edited by hand. |
| `gear/` | Clothes, hair and held things for any model: recipes (`accessories.toml`), models (`bodies.toml`) and their engine (`docs/methods/gear.md`). |
| `godot/` | Test project: the dressed characters moving, and the `cloth_springs` add-on (`docs/methods/gear.md`). |
| `references/` | By subject, with an index: joints, face, hard surfaces, whole meshes, proportions. Third-party files are not in git. |
| `docs/methods/` | Specifications: tokens, rules with id, checks. |
| `docs/diagrams/` | The loop reduction patterns and the script that draws them. |
| `research/` | Source material: analyses and the ANSUR II script. |
| `surface/` | The build that made `base/`: `make.py`, its checks, and the limits in `humanoid.toml` and `face.toml`. |
| `archive/` | Not used. How earlier versions were made. |
| `work/` | Generated, git-ignored. |

## The base, `base/body.blend`

Five objects, one mesh. Each object shows one shape key: `human` (the basis), `dwarf`, `elf`, `orc`, `goblin`.
- Move vertices on `human`: every race follows.
- Move vertices on another race: only that race changes.
- Add geometry on any: every race gets it. Leave Edit Mode before moving vertices again; done in the same visit, the move stays in the human.
- No script overwrites this file. `save_base.py` refuses if it exists.

Every part has a Mirror X modifier. The parts meet at shared rings, so joining them is a merge by distance.
