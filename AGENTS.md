# blender-factory

The Blender workshop for several games. This file is for any agent or person. Read it, then the guide of the part you work on.

| Part | What | Language of docs and comments | Guide |
|---|---|---|---|
| `models/` | Low-poly characters and body pieces, built by checked steps | English | `models/AGENTS.md` |
| `animation/` | Generator, rig and export | Spanish | `animation/CLAUDE.md` (for every agent, despite its name), then `animation/PLAYBOOK.md` |
| `textures/` | UVs, maps and stylised textures by recipe | English | `textures/README.md`, then `textures/docs/method.md` |

`README.md` says what can be used today. `CONTRIBUTING.md` says how to send a change.

## Rules for every part

- Each part keeps its own language for docs and comments. GDScript is English, typed and without comments.
- Movement and clips are tried in the Godot workshop, the sibling repo `godot-vfx-sfx`, which receives the files of `export/`. No Godot project for animation here.
- Games receive exported files only (`export_targets.json`). Never edit a game repo from here unless asked.
- Not in git: `animation/referencias/`, `models/work/`, `models/.venv/`, `textures/work/`, `textures/out/`, `textures/.venv/`.
- The repo is public: no personal paths, names or emails in any file, `.blend` included. `.githooks/privado.py` refuses home folders; turn the hooks on once per clone with `git config core.hooksPath .githooks`.
- Never push secrets, or third-party assets whose licence does not allow it.
- Rule ids are per file (`animation/PLAYBOOK.md` and `models/docs/methods/` both have `P1`). Name the file when both could be meant.
