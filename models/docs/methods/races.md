# Races

Meshes only, no poses. Judge every model bare: gear hides defects [O].

| Model | Topology from | Height | Status |
|---|---|---|---|
| Goblin | sculpted by hand, `goblin/goblin.blend` | 1.25 m | approved base |
| Hobgoblin, orc, dwarf | goblin + one level on the body | 1.80, 2.25, 1.32 m | verdict pending |
| Female orc | built from nothing | 1.95 m | approved, modular |
| Tiefling | the female orc's mesh | 1.75 m | sculpted head; horns, hair and tail are old |

## 1. Goblin → race (`races/make_race.py`)

    blender -b goblin/goblin.blend --python races/make_race.py -- orc work/orc.blend
    blender -b races/orc.blend --python races/check.py -- orc
    blender -b races/orc.blend --python races/sheet.py -- orc.png          # eight views
    blender -b --python races/lineup.py -- work/lineup.png                 # every race at true size

`make_race.py` refuses to write over a file: `races/<race>.blend` may hold hand work.

Needs MPFB data in `work/vendor/mpfb`. A race is a table in `races/races.toml`:

| # | Stage | Keys |
|---|---|---|
| 1 | MakeHuman body with the race's build, in the goblin's rest directions | `targets`, `wide`, `length`, `arms_out` |
| 2 | Goblin carried bone by bone to that skeleton | hand, foot and head sizes |
| 3 | Settle on the surface, keep the edge flow | `relax` |
| 4 | Style: muscle bellies, square sections | `bulk`, `box` |
| 5 | Face: 100 landmark pairs, then the surface | `face_points.json`, `human_face` |
| 6 | Hand moves | `sculpt`, `body` |
| 7 | Eye back in one piece; relax crossing faces to zero | `untangle` |
| 8 | Ears, tusks, horns, tail, beard | `races/parts.py` |
| 9 | Optional head graft from `base/body_v2.blend`, sewn at the neck | `races/head.py`, `head_graft` |
| 10 | Muscle: one more quad level on the body, edges slid to the muscle lines | `muscle.py`, `muscle` |
| 11 | `--dressed` only: gear and long hair | `gear.py`, `outfit.py`, `gear`, `cloths`, `parting` |

| Id | Rule |
|---|---|
| R1 | Race identity comes from `bulk` and silhouette, not from the anatomy underneath |
| R2 | Smooth first, exaggerate after |
| R3 | Eyelids and eyeball move together with one affine map |
| R4 | Count crossing faces on both halves, across the seam |
| R5 | A face far from the goblin's needs a grafted head: its frown and muzzle are in the edge flow |
| R6 | Loose pieces have their own clean outline; never cut them from the skin's faces |
| R7 | Measure sections along edges, not only at vertices |
| R8 | One more quad level, never decimation: decimating loses joint rings and numbering |
| R9 | A drawn line lies on the real edge of the muscle (3 cm off flattened a chest) |
| R10 | Relief = anatomical skin - its softened copy; weaker on shortened limbs |
| R11 | Feminine face, by effect: planes without folds, V jaw, thin neck, larger eyes, inner brow raised, closed lips |

Orc and dwarf keep the goblin's vertex numbers and weights. A grafted head has no UVs.

| Race | Reads by |
|---|---|
| Hobgoblin | goblin face and ears, red-brown skin, smaller head, trained arms |
| Orc | low head, short skull, jaw wider than the skull, tusks, huge forearms, short legs |
| Dwarf | barrel trunk, short legs, big head, hands and boots, bulbous nose, plaited beard |

## 2. Female orc (`races/orc_female.blend`, sculpted by hand)

Sheet: `races/references/female-orc-turnaround.png`, 1.75 units per pixel, 1421 units from floor to hair. Edge order: Markus Art's timelapse (`races/references/README.md`).
Compare after every change: `races/orc_female_compare.py`.
Its first build is `archive/characters/orc_female.py`: do not run it, the file has been sculpted since (R80).

**Build:** torso (10 columns per half, 13 rows) → shoulder and arm (8 faces out of a hole) → legs (12) → goblin hands and feet (`archive/characters/goblin_ends.py`) → head → hair → clothes.

**Parts:** `Torso`, `Bust`, `Arms`, `Legs`, `Feet`, `Face`, `Mask`, `Eyes`, `Tusks`, `Ears`. Prefix `OrcFemale`.

| Token (half widths, units) | Value |
|---|---|
| shoulders with arms / bust / waist | 211 / 124 / 92 |
| thighs / calves | 200 / 214 |
| cheekbone / jaw / chin | 58 / 53 / 21 |
| feet out; hands and feet against the goblin's | 14°; × 1.55 and × 1.85 |

| Id | Rule |
|---|---|
| R20 | Place every torso point; one ellipse per row gives a barrel |
| R21 | Neighbour parts share cut points. Move an edge point on both sides; joining is a merge by distance |
| R22 | Compute normals on the whole body before cutting |
| R23 | An open seam closes towards the side moved by hand; the two rows behind follow by 0.5 and 0.2 |
| R24 | Mirror uses the torso as mirror object. Object origins count: add the matrix in scripts |

**Trunk**

| Id | Rule |
|---|---|
| R30 | Bust = dome of 3 rings from 12 points on the ribs, closed by a 3 × 3 grid; long slope above, full below; top ring is an arc |
| R31 | Collar bone = shadow at the foot of the neck, not relief. Neck upright and dark, chest light, one crisp edge between them |
| R32 | Neckline is one slope from collar bone to bust, no step at the rim; the breastbone comes forward |
| R33 | Trapezius to shoulder is one falling line. Deltoid: 5 rings, widest a hand below the top |
| R34 | Judge this zone lit from above with shadows, not in wireframe or flat light |

**Joints**

| Id | Rule |
|---|---|
| R40 | Knee and elbow: hinge merge (`body.md` B12) on rows of 12 and 10. Put the united point where the outline bends |
| R41 | Kneecap = 3 middle columns, forward, narrower below; side columns stand back |
| R42 | Pelvis: the belly ends in a wedge; the leg seam runs along the groin at 45° and behind along the lower edge of the seat |
| R43 | One strip per side from belly to cleft, starting and ending in a one-quad kite. Three lines at the groin: belly edge, crease, thigh root |
| R44 | Crotch floor has its own width and 2 extra rows. Bend test: leg 75°, legs open 35°, nothing crosses; stretch ≤ 2.75 |

**Head**

| Id | Rule |
|---|---|
| R50 | Lids rest on a sphere fitted through their inner edge; the ball is slightly smaller; the iris is a flat disc facing front (≤ 5° out) |
| R51 | Ball centre towards the inner side of the opening; the upper lid covers the top of the iris |
| R52 | Brow = closed wedge with its edges under the skin; it rides on the skin when the skin moves |
| R53 | Jaw wide down to the mouth, then a straight cut to the chin; chin behind the lips. The neck ring lies inside the bone, so the jaw throws a shadow |
| R54 | Jaw angle: one point line on the curve and one right behind it, 4 to 6 units in |
| R55 | Neck has 3 loops; the base of the skull sits higher behind than the jaw in front |
| R56 | Ears out and back; mouth thin, in skin colour; tusks thick at the root |

**Clothes** (`races/orc_female_clothes.py`, 3 s; replaces the collection `Clothes`, never the body; check: `orc_female_clothes_check.py`)

| Id | Rule |
|---|---|
| R60 | Cloth point = angle, height, distance, tautness (1 bridges hollows, 0 follows the form) |
| R61 | Layers: wraps 9, small belts 14, sash 15, loincloth 20, belt 21 |
| R62 | Every edge has thickness or turns in under the skin; lower edges throw a shadow |
| R63 | Fur = smooth roll + one full row of uneven locks + a few loose ones |
| R64 | Loincloth: two overlapping panels hanging from the furthest point, notches at very different heights |
| R65 | A layer shares its columns with the layer below |

Differs from the sheet: arms 4° more open; shallower neckline and covered hips. Pending: UVs, painted texture.

## 3. Tiefling (`archive/characters/tiefling_body.py`, `archive/characters/tiefling_assemble.py`)

Sheet: `races/references/tiefling-turnaround.png`, 2.016 mm per pixel. Only points move; edges stay the orc's.

    # at commit 08e8b7f, scripts in races/
    blender -b races/versions/orc_female_2026-12-26_base.blend --python archive/characters/tiefling_body.py -- body.blend
    blender -b races/versions/tiefling_2026-12-26_v4.blend --python archive/characters/tiefling_assemble.py -- body.blend out.blend
    blender -b out.blend --python races/parts_check.py -- Tiefling

Stages: read the sheet → match sections by height → place head points → one smooth radial map for the rest → hands and feet by size and turn → eyes.
These commands give the head from before the hand sculpt; `archive/characters/tiefling_head_fit.py` carries the sculpt (`races/studies/`).

| Token | Value |
|---|---|
| shoulders / waist / hips, half width | 191 / 84 / 194 mm |
| neck, half width | 35 mm |
| chin | 9 mm |
| eye | 40 × 22 mm, slit pupil |

| Id | Rule |
|---|---|
| R70 | Hips wider than shoulders; the orc is the opposite |
| R71 | Shoulder needs 3 heights (top, corner, widest), or it reads as a hanger |
| R72 | Chest = one slope from collar bone to tip |
| R73 | V face, low and short jaw angle, tiny pointed nose, chin behind the lips |
| R74 | Brow low at the nose, highest at 2/3, thin at the end; ear top edge almost level |

Pending: horns, hair, tail, clothes, UVs. Knee loops brought in and approved on 2026-12-30.

## 4. Modular cut (`races/modular.py`)

    blender -b races/orc_female.blend --python races/modular.py -- races/orc_female_modular.blend
    blender -b races/orc_female_modular.blend --python races/modular_check.py -- races/orc_female.blend

| Collection | Modules |
|---|---|
| `OrcF_Body` | Head, Chest, Hips; L/R UpperArm, LowerArm, Hand, UpperLeg, LowerLeg, Foot |
| `OrcF_Features` | Hair, Eyes, Brows, Ears, Tusks |
| `OrcF_Gear` | Chest, Waist, Tabard, Earrings; L/R Armband, Bracer, Boot |

| Id | Rule |
|---|---|
| R80 | The sculpted file is the source. Never edit modules by hand: sculpt, then cut again |
| R81 | A cut is a closed edge loop, named in `RACE` by a point near its middle |
| R82 | Port counts: neck 18, waist 18, shoulder 10, elbow 10, wrist 10, hip 14, knee 12, ankle 12 |
| R83 | Skin the whole body first, cut after: seam weights must be equal |
| R84 | Modules keep the character's origin and scale; `_L` is +X |
| R85 | Cut under gear; a joint belongs whole to the upper piece, which reaches into the garment |
| R86 | `covers_<module>` on a garment says how much of the module it hides |

Rig and weights: `animation/rig/montar_raza.py`. Pending: one material atlas, a second set to swap.

## References

Videos and sheets: `races/references/README.md`. Tiefling: https://www.youtube.com/watch?v=_HDAzEveC34; face features after https://www.engadget.com/2014/04/09/blizz-shows-off-wows-actual-female-draenei-revamp/. Looked at, not copied.
