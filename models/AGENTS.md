# models/

Low-poly fantasy bodies and characters, built in Blender by scripts and by hand. No poses or animation here.
Three things live here: **pieces** (`pieces/`, generic body regions), **features** (`features/`, the variants that make a race: ears, horns, faces, hair, tails, feet) and **characters** (`goblin/`, `races/`, checked by `parts/`).
Run every command from `models/`. Blender 5.x must be on `PATH`.

## Commands

| Command | Does |
|---|---|
| `python3 pieces/pieces.py list` | what pieces exist, with their ports and budgets (`pieces/pieces.toml`) |
| `python3 pieces/pieces.py build <piece\|all> [male\|female\|both]` | writes `work/pieces/<piece>_<sex>.json` |
| `python3 pieces/pieces.py check <piece\|all>` | tests them against [the standard](docs/methods/standard.md) |
| `python3 pieces/pieces.py show <piece\|body>` | writes `work/pieces/<piece>.png`: both sexes, four sides, wire, flat, smooth |
| `python3 features/features.py list` | what features and sets exist (`features/<kind>.toml`, `features/sets/`) |
| `python3 features/features.py check \| show <kind\|set> [variant]` | tests them against [their rules](docs/methods/features.md); writes `work/features/<kind>.png` |
| `python3 parts/parts.py status [character]` | what is approved in a character, what comes next |

## Read for your task

| Task | Read | Check with |
|---|---|---|
| Change a piece | `docs/methods/standard.md`, then `docs/methods/pieces.md`: §1 and your piece | `python3 pieces/pieces.py check <piece>` |
| New variant or kind of feature (ear, horn, tusk, nose...) | `docs/methods/features.md` | `python3 features/test_features.py` |
| New piece | `docs/methods/standard.md` §2 to §4, `docs/methods/topology.md` | `python3 pieces/pieces.py check all` |
| Loops, poles, triangles | `docs/methods/topology.md` | the check of the piece or character |
| Work on a part of a character | `docs/methods/parts.md` | `python3 parts/parts.py check <character>` |
| Races, female orc, tiefling, modular cut | `docs/methods/races.md` | `blender -b races/<race>.blend --python races/check.py -- <race>` |
| Head, face, hand | `docs/methods/face.md`, `neck.md` | as above |
| Clothes, gear, hair, cloth | `docs/methods/gear.md` | `python3 gear/accessories_all.py` |
| Proportions, and how `base/body.blend` was made | `docs/methods/body.md` | `python3 surface/make.py` |
| What a reference teaches | `references/README.md` | `python3 parts/parts.py references` |

## Loop

1. **References** first: a picture or a mesh, in `references/`, with a line in `references/README.md`.
2. **Measure** them: landmarks, sections, count of loops.
3. **Build.** Take the flow from a professional mesh and lower its count (P30).
4. **Check.** Errors to zero.
5. **Show** the pictures to the user.
6. **The user approves.** Only then start the next piece or part.
7. **Commit** when the user asks. What the user corrected becomes a rule with an id.

## Hard rules

- **Never save over a character `.blend`** (`goblin/`, `races/`): they are sculpted by hand. Work on a copy.
- `races/modular.py`, `parts/hinge.py`, `parts/foot_attach.py` and the clothes scripts write to the path you give them: give one under `work/`.
- `archive/` is not used and is no example to follow.
- `base/body.blend` is edited by hand only.
- Never model a shape from memory. No reference, no shape.
- Third-party files stay out of git: `work/vendor/`, and the third-party folders of `references/`.
- Generated files go to `work/`, which is not in git.
- Style: stylised fantasy, in the line of Warcraft and modern Dota 2. Nearest examples here: `goblin/goblin.blend` and `races/orc_female.blend`. Realistic meshes are for topology only.
- Judge the bare body. Clothes hide defects.
- Numbers of a body live in `.toml` files, not in code (S9).

`check` exits 1 when there is a defect. Today `check all` is clean: a defect after your change is yours.

## A picture must show

- The piece beside its reference.
- Both sexes.
- Smooth shading, as a game shows it, and flat shading to judge the planes (P31).
- Straight and bent. For a character: front, side and back as well.

## When a check fails

1. Read the message: rule id, sex, zone and place. `--all` lists every defect. `S` ids are in `standard.md`; the test poses are named in `pieces.toml`.
2. Fix the cause: the number in the `.toml`, or the code. Do not move points by hand in a generated file.
3. A missing third-party file: the message says which one, where to get it and where to put it.
4. Never loosen a test or a budget, or add an `accept` entry (`pieces/pieces.toml`, `parts/characters.toml`), unless the user says so.
5. A warning that stays needs a written reason.
6. A defect that passes every check: add a rule with a check.

## Definition of done

| Condition | Verify |
|---|---|
| The piece builds, both sexes | `python3 pieces/pieces.py build <piece> both` exits 0 |
| No defect in any piece | `python3 pieces/pieces.py check all` exits 0 |
| Pictures exist and were given to the user | `python3 pieces/pieces.py show <piece>` |
| If the code of `pieces/` changed | `python3 pieces/test_pieces.py` exits 0 |
| If `parts/` changed | `python3 parts/test_parts.py && python3 parts/test_bend.py && python3 parts/test_topology.py && python3 parts/parts.py references` exits 0 |
| No character file changed, no generated or third-party file added | `git status --short`: no `.blend`, nothing from `work/` or third-party folders |
| New rule or reference is written down | it has an id in `docs/methods/`, or a line in `references/README.md` |
| The user approved what is seen | their answer, not a check |
