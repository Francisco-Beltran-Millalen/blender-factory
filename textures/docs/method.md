# Hand-painted texture method

How a World of Warcraft character artist builds a texture [N], with Valve's published numbers [V], run by script.
See it on a model: `run.py orc_female steps` → `work/orc_female/boards/orc_female_method.png`, one column per step.

Sources in brackets: [references.md](references.md). **[p]** = our value, no source.

## Steps

| # | Do | Value | Source | Where |
|---|---|---|---|---|
| 0 | **Unwrap.** Seams where they are seen least, mirrored parts share texels, face larger | rules U | [N] [S] [P] | `uv` |
| 1 | **Flat colour** per material (ID map). 3 or 4 hues, one of them neutral | recipe `[zones]` | [N] [S] | recipe |
| 2 | **Occlusion**, wide and narrow together, multiplied | 80 % at most [V]; 0.25 m and 0.07 m [p] | [N] [V] | `maps` |
| 3 | **Light from above**, a little from the front: the up channel of the normals | direction (0, −0.62, 0.72) [p] | [N] [D] | `[light] dir` |
| 4 | **Vertical gradient**, light head to dark feet, multiplied | 25 % [p] | [N] [V] | `[light] gradient` |
| 5 | **Underpainting**: 2 × 3 × 4 in grey. It must already read as the character | 5 values with soft borders [p] | [V] [D] | `compose` |
| 6 | **Gradient map**: grey becomes shadow, half shadow, base, light. The hue turns with the value: warm light and cool shadow, or the reverse | `shadow`, `light` in `materials.toml` | [D] [S] | `compose` |
| 7 | **Materials**, big to small: colour variation, cavities, worn edges, one kind of large detail (stitches, strands, scratches) | layers in `materials.toml` | [D] [M] [Q] | `compose` |
| 8 | **Focal point**: lighter, more contrast, more saturated on the face; rest everywhere else. Then the final gradient | `[[marks]]`, hand paint; `final_gradient` 18 % [p] | [N] [V] | recipe, `paint/` |
| 9 | **Check in grey**, without light, then in the game under several lights | rules A | [N] [V] | `check`, `godot/` |

Go back to the step that fails. If step 5 does not read, no colour will save it.

## A. The picture (`check`)

| Id | Rule | Value | Source |
|---|---|---|---|
| A1 | No pure white, black or channel at its end | ≤ 0.2 % of texels | [V] |
| A2 | The figure gains lightness from feet to head | > 0.03 (OKLab, mean of its materials) | [V] |
| A3 | The focal point has a wider range of values than the rest | 5 % to 95 % of `focal` | [N] [V] |
| A4 | Few hue families | ≤ 4 over 5 % of the surface | [N] |
| A5 | Detail gathers where it matters. What is too small to see in the game is noise: join four small nails into two | eye | [V] [M] |
| A6 | Large areas keep their detail close in value to what is behind | eye | [V] |
| A7 | Range of lightness, 2 % to 98 % of the texels (`C1`) | > 0.25, inside 0.10 to 0.97 [p] | |

## U. UVs (`uv`, `check`)

| Id | Rule | Value |
|---|---|---|
| U1 | UVs inside the square | 0..1 |
| U2 | No overlap but mirrored parts and copies | ≤ 0.01 % of texels |
| U3 | Stretch by face, 90 % of the area of a visible chart | ≤ 1.45 |
| U4 | Space between charts | 10 texels at 2048, ≥ 4 measured |
| U5 | Coverage | ≥ 0.35 |
| U6 | Limbs, hands, feet and paired gear are mirrored; head and torso never | twin within 4 mm |
| U7 | Density in proportion to 1 | head 2, eyes 4, hand 1.3, hair 0.75, hidden 0.4 |
| U8 | The sole is a chart of its own | `flat` |

## M. Maps and files (`check`)

| Id | Rule | Value |
|---|---|---|
| M1 | Colour is sRGB; normal and ORM are linear | normal +Y, MikkTSpace; R occlusion, G roughness, B metal |
| M2 | Pictures newer than their maps | |
| M3 | Normals of length 1, facing out | ±0.03 |
| M4 | Mean slope of the normal map | 0.5° to 20° |
| M5 | Roughness | ≥ 0.08 |
| S1 | Colour step between modules, same material | ≤ 0.075 (OKLab), 95 % |
| P1 | Hand paint is never written by `compose`. On other UVs it stops the run; `transfer` carries it | within 2 cm |

## Profiles

| Token | Is | Use |
|---|---|---|
| `unlit` | the picture alone, how WoW artists present hand-painted work [N] | judge the painting; mobile |
| `painted` | 55 % lit, 45 % by itself [p] | the game, default |
| `pbr` | painted light at 55 % [p], normal and ORM | strong lights and reflections |
