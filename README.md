# blender-factory

Low-poly fantasy characters and their animations, made in Blender with scripts, measured rules and hand sculpting. For games, free to use.

![Goblin, dwarf, female orc, hobgoblin and orc at true size](docs/images/races.webp)

| Jump to the side | Run | Walk |
|---|---|---|
| ![](animation/personajes/orca/biblioteca/jump/preview/jump-left.webp) | ![](animation/personajes/orca/biblioteca/locomotion/preview/run-forward-loop.webp) | ![](animation/personajes/orca/biblioteca/locomotion/preview/walk-forward-loop.webp) |

![Female orc from four sides](docs/images/female-orc.webp)

## What you can use today

| Asset | Where | State |
|---|---|---|
| Female orc, one mesh or cut in modules | `models/races/orc_female.blend`, `orc_female_modular.blend` | sculpted, rigged in `animation/personajes/orca/` |
| 64 clips: walk, jog, run and jump in 8 directions | `animation/personajes/orca/biblioteca/` (glb, fbx, bvh; open `index.html`) | 40 clean, 24 to tune |
| Goblin | `models/goblin/goblin.blend` | base mesh approved |
| Orc, dwarf, hobgoblin, tiefling | `models/races/` | work in progress |
| Longsword, parkour, magic and more, goblin and human | `animation/personajes/*/export/` | playable |

## Help wanted

We want better `.blend` files. Two ways to help, in English or Spanish:

- **Critique.** Open an issue with a screenshot and say what looks wrong: mesh, proportions, silhouette or movement. Blunt is fine.
- **Contribute.** Read [CONTRIBUTING.md](CONTRIBUTING.md), pick one of these and say so in an issue:

| Area | Needed |
|---|---|
| Modelling | tiefling horns, hair and tail; bare male orc, dwarf and hobgoblin; a second armour set for the modular orc |
| Topology | shoulder with the arm raised; groin with the leg raised |
| Texture | hand paint on the female orc and the goblin |
| Rig | corrective shapes; fingers on the goblin; hair and loincloth physics |
| Animation | backward run and moving jumps of the orc (the manifest marks them in `issues`) |

## How it is organised

| Part | What | Language | Start here |
|---|---|---|---|
| `models/` | Low-poly body parts built by scripts, step by checked step (leg, pelvis, torso, arm) | English | `models/README.md`, then `models/docs/methods/README.md` |
| `animation/` | Character animation: generator, control rig, Universal Animation Library retargeting, export to Godot, and the Godot movement lab | Spanish | `animation/CLAUDE.md`, then `animation/PLAYBOOK.md` |
| `textures/` | Stylised PBR textures by recipe: UVs, maps, smart materials, hand paint, export | English | `textures/README.md`, then `textures/docs/method.md` |

`animation/` was the `animacion-personajes` repo until 2026-12-17.

## Requirements

- Blender 5.x on `PATH` (`blender`).
- Godot 4.7 on `PATH` (`godot`) for the movement lab.
- Python 3 with `models/requirements.txt` (`python3 -m venv models/.venv`).
- `animation/referencias/` holds third-party references; it is not in git (see
  `animation/referencias/README.md` for where each one comes from).

## Shareable animations

`animation/personajes/orca/biblioteca/` holds the female orc's 64 clips as skeleton-only glb, fbx and bvh; open its `index.html`.
The goblin's and the human's libraries are not in git: `animation/generador/biblioteca.sh goblin` (or `humano`) makes them again.

## How a game uses the workshop

1. A character lives in `animation/personajes/<name>/` with its `.blend`.
2. Export it (from `animation/`):
   `blender -b personajes/<name>/<blend> --python generador/export_godot.py`.
   This writes `personajes/<name>/export/<name>.glb` and
   `<name>_locomotion.json`. A character that holds a weapon (an object
   parented to the rig with `filo_desde_y` and `filo_hasta_y`) also gets
   `<name>_blades.json`: the edge, base and tip, in every frame of the clips
   matching `clips_con_filo` in `personaje.json`, in Godot's axes.
   Clips made by later generators (the jog diagonals, the two-handed sword)
   exist only after running them first, in the same Blender call:
   `blender -b personajes/goblin/goblin_v14.blend --python generador/locomotion.py --python generador/locomotion.py --python generador/retarget_ual.py --python generador/diagonales.py --python generador/espada_2h.py --python generador/export_godot.py`.
3. The exporter copies the files to every folder listed in
   `personajes/<name>/export_targets.json`. A game that wants the character
   adds its own folder there (absolute path, or relative to `animation/`).
   An entry `{"carpeta": <folder>, "fuera": [<patterns>]}` gets its own glb
   without the clips matching the patterns (`climb-*`, `jump-*`...).
4. The game keeps only the copy and the clips it uses. Experiments stay in the
   movement lab (`animation/godot/laboratorio/`), never in a game.

Never push secrets or third-party assets whose licence does not allow it.

## License

Code: [MIT](LICENSE). Models, animations and images: [CC0 1.0](LICENSE-ASSETS.md), no credit required. Third-party parts and their licenses are listed there.
