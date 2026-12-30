# References

What each one teaches and where the rule is. Third-party files stay out of git: look at them, never copy a mesh or a picture into a model.
`parts/parts.toml` says which ones to look at for each part. Check: `python3 parts/parts.py references`.
Sheets of our characters and the videos: `../races/references/README.md`.

## Joints and limbs, `topology/limbs/`

From the Polycount wiki, http://wiki.polycount.com/wiki/Limb_Topology (CC BY-SA; each picture belongs to its author).

| File | Teaches | Rule |
|---|---|---|
| `topology/limbs/BenMathis_limb_deformations.gif` | Three loops in front that merge into two behind keep the volume with the fewest polygons; two that merge into one collapse it. Weights 100, 50, 0 | P4, P5 |
| `topology/limbs/JeongSeongHwa_swordmaster_leg_types.gif` | The two ways to build the back of a knee | P4 |
| `topology/limbs/JeongSeongHwa_swordmaster_leg_compress.gif` | The same two, bent: A keeps the calf, B pinches it | P4 |
| `topology/limbs/JeongSeongHwa_swordmaster_joints.gif` | Whole body, elbows and knees marked; density of each zone | P4 |
| `topology/limbs/JeongSeongHwa_swordmaster_leg.gif` | Leg from eight sides | P4 |
| `topology/limbs/JeongSeongHwa_swordmaster_arm.gif` | Arm from eight sides, deltoid included | P4 |
| `topology/limbs/JonathanRush_ex2.jpg` | A diamond on the elbow keeps the corner; plain loops lose it | P4 |
| `topology/limbs/RobSanta_joint_modeling_for_deformation.jpg` | The same with fewer triangles | P4 |
| `topology/limbs/JKMakowka_joint_deformation.gif` | Weights around a joint with one shared point per side | P5 |
| `topology/limbs/Topo_arm-hippydrome.jpg` | Dense arm and armpit: loops run round the shoulder | body.md §5 Torso |
| `topology/limbs/Topo_foot-williamson.jpg` | Foot by zones: ankle, instep and heel are three crossing bands; poles at the toes and the ankle bone | body.md §5 Foot |
| `topology/limbs/Hands_BryanCavett.jpg` | Hand of 381 triangles from five sides | face.md §3 Hand |
| `topology/limbs/Hands_NeoGod.jpg` | The cheapest hand: 4-side fingers, flat palm | face.md §3 Hand |
| `topology/limbs/Dur_hand_wire.jpg` | Where the palm turns into fingers and thumb | face.md §3 Hand |
| `topology/limbs/Dur_hand_normalmapped.jpg` | The same with its normal map: detail is texture, not polygons | face.md §3 Hand |
| `topology/limbs/Dur_hand_zbrush.jpg` | Its sculpt | |
| `topology/limbs/BenMathis_ex_hi_hand_wire.jpg` | Dense hand, relaxed | |
| `topology/limbs/BenMathis_ex_lo_hand_wire.jpg` | Low-poly hand, open and as a fist | face.md §3 Hand |
| `topology/limbs/Hands_BenMathis_nrmlmapped.jpg` | The same with its normal map | |
| `topology/limbs/Leviathan_handrig.gif` | Finger bones run near the back of the finger, not through its middle | P6 |

`topology/limbs/saved-page/` is what the browser saved with them.

## Face, `topology/face/`

| File | Teaches | Rule |
|---|---|---|
| `topology/face/face-guide.jpg` | Loops round eye and mouth, 5-poles on forehead and between the brows. **Careful:** it looks generated; its "triangle" and "n-gon" labels point at places that are neither. Use only for the eye and nose loops | face.md F1, F2 |

## Hard surfaces, `topology/hard-surface/`

For weapons, buckles and armour. All of them are for subdivision or for baking a normal map; the first idea serves low poly too.

| File | Teaches | Rule |
|---|---|---|
| `topology/hard-surface/support-loops.png` | An edge is as sharp as its support loops are close | P7 |
| `topology/hard-surface/nut.png` | A round hollow in a hexagon: the round part has its own ring and the flat part takes the difference. By EarthQuake, Polycount | P7 |
| `topology/hard-surface/pipe-joint.png` | Two tubes meet: the small one takes its sides from the columns of the large one. By Blaizer, Polycount | P7 |
| `topology/hard-surface/holes-in-cylinder.png` | Holes near each other: each has its ring, and triangles are fine where the surface is flat. By EarthQuake, Polycount | P7 |

## Whole meshes, `meshes/`

Dense models from 2006 without a licence inside. **Source unknown: only to look at.** Each folder has the original archive, the file and its picture.

| Folder | What | Opens in Blender |
|---|---|---|
| `meshes/man/` | nude man, arms open | no: `.3DS`, needs an extension |
| `meshes/women/` | nude woman, arms open | no: `.3DS` |
| `meshes/dragon/` | four legs and two wings: the only body plan here with wings | no: `.3DS` |
| `meshes/creature/` | goblin-like creature with wraps on arms and legs | no: `.max` |
| `meshes/chair/` | chair | no: `.max` |
| `meshes/cupboard/` | cupboard | no: `.max` |

`warcraft_rumble_alliance_huntress/`: printable figure, for how the style exaggerates shapes. Not to be copied.

## Ours, in git

| Path | What |
|---|---|
| `anthropometry/ansur2-ratios.json` | measured proportions, `body.md` §4 |
| `generic-leg/sheet-chatgpt-v1.png` | sheet of the generic leg |
