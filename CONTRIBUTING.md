# Contributing

Issues and pull requests in English or Spanish. / Puedes escribir en español o en inglés.

## With an AI model

Point it at [AGENTS.md](AGENTS.md). For `models/`, [models/AGENTS.md](models/AGENTS.md) says what to read and how to check the work. The same rules apply to people and to models.

## Critique

One problem per issue: file, screenshot, what looks wrong, and a reference if you have one.

## Changing a `.blend`

Git cannot merge two versions of a `.blend`, so:

1. **Claim it first.** Say in an issue which file you will edit; one person per file.
2. **One `.blend` per pull request**, with a before and after screenshot from the front, the side and the back.
3. **Blender 5.x**, Mirror X where the model has it, -Y forward, metres, relative paths (`File > External Data > Make All Paths Relative`).
4. **Bare model first.** Clothes hide defects.
5. **Do not edit generated files** by hand: `orc_female_modular.blend` comes from `orc_female.blend`, and everything under `biblioteca/` from its script.
6. Run the checks of the part you touched:

       (cd models && python3 pieces/pieces.py check all)
       (cd models && python3 features/test_features.py)
       (cd models && python3 parts/parts.py check orc)
       blender -b models/races/orc.blend --python models/races/check.py -- orc
       python3 animation/generador/revisar_cuerpo.py <file.glb>

## Rules

- Models: `models/docs/methods/` (a new piece: `standard.md`). Animation: `animation/PLAYBOOK.md` (Spanish). Cite the rule id in the pull request (`R40`, `M23`).
- Style is stylised low poly: silhouette and light planes before detail.

## Rights

Only send work that is yours or CC0, and name the source. No ripped game models and no commercial packs, not even retargeted.
By contributing you agree to license code under MIT and assets under CC0.
