# References

## Method

| Id | Source | Who | What we take |
|---|---|---|---|
| [N] | [Stylized Character Art](https://80.lv/articles/004adk-talking-about-stylized-character-art) | Natacha Nielsen, character artist on World of Warcraft | the order of the layers: occlusion multiplied, up channel in soft light, vertical gradient multiplied, base colour, grey layer on top to check; 3 or 4 colours; focal point; presented unlit |
| [V] | [Character Art Guide](https://help.steampowered.com/en/faqs/view/0688-7692-4D5A-1935) and [Color Texture Light Baking](https://help.steampowered.com/en/faqs/view/60E5-5E13-712C-5315) | Valve, Dota 2 | occlusion at 80 %; darker feet, lighter head; no pure white, black or full channels; saturation in small areas; areas of rest; final adjustment of gradient and saturation |
| [M] | [Mastering the Stylized Art](https://80.lv/articles/matt-mcdaid-mastering-the-stylized-art) | Matt McDaid, senior artist at Blizzard | readability first; join small details into fewer, larger ones |
| [D] | [Crafting a WoW Diorama](https://80.lv/articles/002mrs-crafting-a-wow-diorama-textures-painting-lighting) | Thais Del Rey, environment artist, fan work | what each map is for; light from the top with some front; grey composition coloured by a gradient map; hue shift |
| [S] | [Stylized Character Workflow](https://80.lv/articles/001agt-stylized-character-art-workflow-from-blockout-to-render) | author of "Sacrifice", fan work | ID map; gradient map per island; mirrored objects share UVs |
| [Q] | [Hand-Painted Texture Guide](https://80.lv/articles/001agt-hand-painted-texture-guide-from-vsquad) | VSQUAD studio | the same by generators and masks: occlusion, light, cavities, edges, gradient |
| [P] | [Texture Coordinates](http://wiki.polycount.com/wiki/Texture_Coordinates), [Normal map](http://wiki.polycount.com/wiki/Normal_map) | Polycount wiki | unwrap, padding, mirroring, normal maps |

Blizzard publishes no technical guide of its own. [N] and [M] are its artists speaking of their own way of working; the percentages are Valve's or ours.

## Images

| Path | What | Use | Licence |
|---|---|---|---|
| `generated/uv_body_{male,female}_stylized.png` | UV tiles of Blender Studio stylized bodies | seam placement, islands per body part, mirrored layout | CC0 |
| `generated/uv_*Realistic*.png`, `uv_head_*.png`, `uv_*Stylized*.png` | heads, hands, feet | face and hand unwraps | CC0 |
| `generated/normal_body_*_10xx.png` | multires normals, one image per UDIM tile | what a baked sculpt normal looks like (realistic anatomy) | CC0 |
| `generated/normal_head_*.png` | heads | eyelid, nostril, ear detail | CC0 |
| `generated/normal_Hand-Realistic_1001.png` | one multires level | counter-example: it mostly records facets | CC0 |
| `polycount/Example-uv-layouts.jpg` | finished game atlases | packing and island size; look only | third-party game art, do not redistribute |
| `polycount/Skankerzero_*_p{1,2}of4.png` | unwrap walkthrough, low-poly character | texture count, island priority | page is CC BY-SA, author Jesse Sosa |
| `polycount/Uv-straightening.png` | straightened islands | UV rule | CC BY-SA |
| `polycount/Normal*.{jpg,png}`, `Tangentseams.jpg`, `FloatingGeo.jpg`, `Epic_Mirroring*` | normal map pitfalls | mirroring, seams, floaters, blending | CC BY-SA page; some images from third parties |

Regenerate `generated/`: download
`https://download.blender.org/demo/asset-bundles/human-base-meshes/human-base-meshes-bundle-v1.4.1.zip` (CC0), then

    blender -b --factory-startup --disable-autoexec <bundle>.blend --python textures/work/refs/refs.py -- <out>

The base meshes use many UDIM tiles. Our game characters should not: they need one or two atlases.

## UV method

From the Polycount wiki (http://wiki.polycount.com/wiki/Texture_Coordinates):
- Readable islands: upright, grouped by body part, panels horizontal or vertical.
- Enough padding to downsample cleanly. Straight shell borders reduce artifacts and waste.
- Manual seams beat automatic packing. Check with a numbered checker: stretch, size, reversed islands.

Proposed steps [p]:
1. Count texture sets first (body with face, gear).
2. Seams along inner arm, inner leg, sides of torso, hairline, under jaw, sole, palm edge, cloth borders and module ports.
3. Unwrap, straighten limbs and belts, keep face and hands as large islands.
4. Set texel density; scale up face and eyes.
5. Mirror what is symmetric; keep asymmetric parts unique.
6. Pack with padding, then check.

## Normal map method

From the Polycount wiki (http://wiki.polycount.com/wiki/Normal_map):
- Tangent space: split UVs at every hard edge.
- Triangulate before mirroring. The flat colour is (128,128,255); 127 leaves a mirror seam.
- A baked normal beats one converted from painted colour. Bake large and mid forms, add fine painted detail.
- Combine with Reoriented Normal Mapping, then renormalise. Never bake AO into the normal map.
- Painting on a baked normal is lost on every re-bake: keep it as its own layer.

Ways to make one, in order of preference [p]:

| # | Method | For |
|---|---|---|
| 1 | Multires sculpt on a copy of the low mesh, bake from multires | face, muscles, heavy folds |
| 2 | Separate high object, selected to active with a cage, parts exploded | buckles, rivets, stitches, floaters |
| 3 | Bevel node baked to normal | soft edges on hard surfaces without a sculpt |
| 4 | Painted height converted to normal, combined with RNM | seams, grain, scratches |

To verify before writing rules: the game must use the triangulation and tangents of the bake (MikkTSpace); Blender and Godot both use +Y (OpenGL) normals, so no green flip is expected.

## Not obtained

The two Theseus theses, the Blender Studio UV guide and the blender.org demo page refused automated download. No hand-painted character with a ready-made normal map under CC0 was confirmed; candidate: https://opengameart.org/content/basic-char-textured-animated
