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

## Torso, `topology/torso/`

From http://wiki.polycount.com/wiki/BodyTopology; each picture belongs to its author.

| File | Teaches | Rule |
|---|---|---|
| `topology/torso/Topo_torso-williamson.jpg` | Female and male torso by zones: loops round each breast, a band under the chest muscles, an oval round the belly, a V to the groin | P10 |
| `topology/torso/Topo_body-hippydrome.jpg` | Whole body without head: loops round shoulder and hip, fan at the buttock | P10 |
| `topology/torso/Topo_body-BenMathis.jpg` | Man, front and back, shape beside its mesh | P10 |
| `topology/torso/JesseSosa_BloodRayne2.jpg` | Game woman, low poly: how few lines draw waist and hips | P10 |
| `topology/torso/JesseSosa_SpyHunter.jpg` | Game man, low poly, clothed | |
| `topology/torso/JesseSosa_AeonFlux1.jpg` | One body under nine clothes | gear.md |
| `topology/torso/Topo_StreetCop1_MashruMishu.jpg` | Clothes with folds, 6,000 triangles or so | gear.md |
| `topology/torso/Topo_altair-buxheli.jpg` | A whole character in 667 triangles: the texture does the rest | |

## Shoulder, `topology/shoulder/`

From http://wiki.polycount.com/wiki/ShoulderTopology.

| File | Teaches | Rule |
|---|---|---|
| `topology/shoulder/BenMathis_shoulder_deform.jpg` | The fewer polygons, the closer to a bent tube; muscle loops need more bones | P11 |
| `topology/shoulder/PiorOberson_shoulder-compare.jpg` | The two ways side by side: muscle outline (1), bent tube (2) | P11 |
| `topology/shoulder/Claydough_FrontShoulderLoops.JPG` | A mix of both on a goblin-like body, front | P11 |
| `topology/shoulder/Claydough_FrontShoulderLoopsClavUp.JPG` | The same with the arm up: the collar bone turns too | P11 |
| `topology/shoulder/Claydough_BackShoulderLoops.JPG` | The same, back | P11 |
| `topology/shoulder/Claydough_BackShoulderLoopsClavUp.JPG` | The same, back, arm up | P11 |
| `topology/shoulder/Topo_Buzzy-ogre.jpg` | Ogre: chest, back and shoulder of a very big body | P11 |
| `topology/shoulder/Topo_shoulder-hippydrome.gif` | Bands that pass under the arm and over the shoulder | P11 |
| `topology/shoulder/Topo_shoulder-williamson.png` | Shoulder by zones | P11 |

## Face, `topology/face/`

From http://wiki.polycount.com/wiki/FaceTopology, except the first.

| File | Teaches | Rule |
|---|---|---|
| `topology/face/face-guide.jpg` | Loops round eye and mouth, 5-poles on forehead and between the brows. **Careful:** it looks generated; its "triangle" and "n-gon" labels point at places that are neither. Use only for the eye and nose loops | face.md F1, F2 |
| `topology/face/Bunk_minimum_1.jpg` | The fewest polygons that still move a whole face | face.md §1 |
| `topology/face/Bunk_poly_regions.jpg` | Which loop draws which form: brow, eye, nose to mouth, jaw | face.md F3 |
| `topology/face/TomCrazyfoolParker_topology_breakdown.jpg` | The same by colour, on a game head | face.md F3 |
| `topology/face/Nazar_Noschenko_topology.jpg` | The same on a stylised woman | face.md F3 |
| `topology/face/Ex_head_wireframe.gif` | Four low-poly heads, an ear and an eye | face.md §3 |
| `topology/face/Topo_larking-eye.jpg` | An eye step by step | face.md §3 Eye |
| `topology/face/Topo_larking-mouth.jpg` | A mouth step by step | face.md §3 Lips |
| `topology/face/Topo_larking-nose.jpg` | A nose step by step | face.md §3 Nose |
| `topology/face/Topo_samurai-spina.jpg` | Head, neck and collar bones, shape beside its mesh | face.md §3 Chin and neck |

## Loop count, `topology/reduction/`

Our own drawings of the patterns: `../docs/diagrams/reductions.svg`. Rules T: `../docs/methods/topology.md`.
Third-party pictures, each its author's; the Polycount wiki page is http://wiki.polycount.com/wiki/Subdivision_Surface_Modeling.

| File | Teaches | Rule |
|---|---|---|
| `topology/reduction/topologyguides-reduction-flows.png` | 2 to 1, 4 to 1, 3 to 1, 4 to 2, 5 to 3, flat; the first two keep triangles or n-gons. https://topologyguides.com/loop-reduction | T3, T4 |
| `topology/reduction/topologyguides-reduction-subdivided.png` | The same subdivided: how much each pattern bends the grid | T3 |
| `topology/reduction/PeterSatera-quad-reductions.jpg` | The same on one sheet, with 3 to 2 (a triangle, one loop out of the side) and two ways for 2 to 1 that use the sides. Polycount wiki, Subdivision Surface Modeling | T4 |
| `topology/reduction/pixelandpoly-step-down.png` | The patterns side by side on one strip, before and after subdivision. From the same wiki page | T3, T4 |
| `topology/reduction/PedroAmaro-moving-poles.png` | A lone pole moves only by adding or removing edges; a 3 and 5 pair moves freely. From the same wiki page | T11 |
| `topology/reduction/topologyguides-move-3-pole.png` | A 3-pole moved step by step. https://topologyguides.com/manipulating-edge-poles | T11 |
| `topology/reduction/topologyguides-move-5-pole.png` | The same for a 5-pole | T11 |
| `topology/reduction/topologyguides-pole-off-the-corner.png` | A 5-pole pushed out of the root of a fin, to where nothing bends. https://topologyguides.com/modeling-for-animation | T1, T9 |
| `topology/reduction/EricChadwick-ridge-valley.gif` | One quad cut both ways: a ridge or a valley. http://wiki.polycount.com/wiki/Polygon_Count | T8 |

## Legs, knee and hip, `topology/legs/`

From forum posts, each picture by its poster: **only to look at**. None of these is a measured or approved plan.

| File | Teaches | Rule |
|---|---|---|
| `topology/legs/blenderartists-knee-ring-round-kneecap.jpg` | Drawn over a low-poly knee: a closed loop round the kneecap. https://blenderartists.org/t/how-do-i-fix-this-knee-topology/1653202 | T15, T16 |
| `topology/legs/blenderartists-knee-u-loop-from-thigh.jpg` | The other way: a U from the thigh that turns under the kneecap; more loops above the knee than below. Same thread | T3, T15 |
| `topology/legs/blenderartists-knee-cap-lowpoly-two.png` | Two low-poly knees with a kneecap, shaded: a few faces against a denser game one. https://blenderartists.org/t/how-do-i-get-this-knee-topology-to-match-the-topology-on-the-right/1653317 | T17 |
| `topology/legs/blenderartists-game-legs-wire.jpg` | Legs of a game base mesh: plain tube, with loops that dip in a chevron under the kneecap; ankle and toes. Thread 1653202 | P4, T12, T15 |
| `topology/legs/blenderartists-knee-bent-mid-bone.png` | A plain tube bent hard with a helper bone at half the angle: round outside, deep fold inside. Thread 1653202 | P4, P5 |
| `topology/legs/polycount-hip-arched-loops.png` | Hips and groin: arches that follow the groin crease, and where their poles fall. https://forums.polycount.com/t/human-character-topology-question-female-hip/176973 | T9, T16 |
| `topology/legs/polycount-hip-metahuman-grid.png` | The simpler way, shown there as MetaHuman: an almost plain grid, few poles beside the groin. Same thread | T9, T12 |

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

Each has a `.blend` beside the original, made with the extensions `autodesk_3ds_format` and `io_scene_max` of extensions.blender.org.

| Folder | What | Mesh |
|---|---|---|
| `meshes/man/` | nude man, arms open | triangles, dense |
| `meshes/women/` | nude woman, arms open | triangles, dense |
| `meshes/dragon/` | four legs and two wings: the only body plan here with wings | 48,000 triangles |
| `meshes/creature/` | goblin-like creature with wraps on arms and legs | **the useful one:** an orc soldier in 17,000 quads, with its armour |
| `meshes/chair/` | chair | triangles |
| `meshes/cupboard/` | cupboard | triangles |

`warcraft_rumble_alliance_huntress/`: printable figure, for how the style exaggerates shapes. Not to be copied.

## Free to use, not only to look at

| Where | What |
|---|---|
| `../work/vendor/hbm/` | Human Base Meshes 1.4.1, Blender Studio, CC0, https://www.blender.org/download/demo-files/: man and woman, realistic and stylised; hands, feet, heads, jaws; **a whole skeleton**. Our ruler for bones and muscles |
| `../work/vendor/mpfb/` | MakeHuman targets, CC0 |
| `../work/gnm/` | GNM Head, Apache 2.0: 253 sliders of real heads. Studied, not used yet: `../docs/methods/face.md` §5 |

## Ours, in git

| Path | What |
|---|---|
| `anthropometry/ansur2-ratios.json` | measured proportions, `body.md` §4 |

## Pelvis, `topology/pelvis/`

Topology: https://polycount.com/discussion/221096/help-face-loops-for-the-hips and https://polycount.com/discussion/comment/2771315.
Man and woman: https://anatomy4sculptors.com/blog/butt-bones-and-body-proportions/. Each picture belongs to its author.

| File | Teaches | Rule |
|---|---|---|
| `topology/pelvis/polycount-JosephBramlett-hip-front-back.png` | Mesh for a game engine: rows arch round the crotch, front and back the same way; one pole on each side of the groin | P17 |
| `topology/pelvis/polycount-JosephBramlett-hip-zones.png` | The same by zones: the loops of the leg end where the crotch meets the leg, they do not climb to the hip | P17 |
| `topology/pelvis/polycount-Quasar-game-hip.jpg` | Finished game character, back and front: crease line from hip bone to crotch, own line under the buttock | P17 |
| `topology/pelvis/polycount-Quasar-buttock-pivot.jpg` | The rows of the buttock meet at the side of the hip, as round a pivot, and open towards the middle: it stretches when the leg goes forward | P17 |
| `topology/pelvis/polycount-leg-loops-follow-hip.png` | Loops of the leg that follow the slant of the hip | P17 |
| `topology/pelvis/a4s-tilt-female-male.jpg` | Tilt of the pelvis from the side: about 29 degrees in her, 15 in him, read off the picture | P18 |
| `topology/pelvis/a4s-outline-female-male.jpg` | Fold of the buttock: long, curved and low in her, short and level in him; his flanks nearly straight | P18 |
| `topology/pelvis/a4s-basic-shapes-female-male.jpg` | Three blocks: her pelvis is the widest one, his is as wide as the thighs | P18 |
| `topology/pelvis/a4s-landmarks-back-female-male.jpg` | Dimples of the back, trochanter, hollow at the side of his buttock | P18 |
| `topology/pelvis/a4s-landmarks-front-male-female.jpg` | Front point of the hip bone | P18 |
| `topology/pelvis/a4s-cross-sections.png` | The seat is narrower than the hips; the section is a trapeze | P18 |

## Man and woman, `anatomy/`

https://anatomy4sculptors.com/blog/butt-anatomy-muscles-and-fat/. Each picture belongs to its author. Measures: ANSUR II, https://www.openlab.psu.edu/ansur2/.

| File | Teaches | Rule |
|---|---|---|
| `anatomy/a4s-fat-scan-female-male.png` | Scan: where fat lies in each; hers on hip, thigh and back of the arm | P20 |
| `anatomy/a4s-fat-pads-female-male.png` | Pads that cover her muscles, muscles that show in him | P20 |
| `anatomy/a4s-fat-pads-female-back.png` | Pads of the inner thigh and behind the knee | P20 |
| `anatomy/a4s-fat-pads-female-side.png` | Pad of the outer thigh, from the point of the hip to the middle of the thigh; pads round the knee | P20 |
| `anatomy/a4s-buttock-male.jpg` | His buttock: flat side, hollow behind the hip point | P18 |

## Belly, `topology/torso/` and `anatomy/`

| File | Source | Teaches | Rule |
|---|---|---|---|
| `topology/torso/polycount-nL-grid-against-muscle-loops.png` | https://polycount.com/discussion/146865/chest-and-stomach-topology | Loops round every muscle against a plain grid whose rows arch towards the ribs. The answers prefer the grid for games | P24 |
| `topology/torso/polycount-JWIndie-navel-lowpoly-torso.png` | https://polycount.com/discussion/207956/mesh-topology | A navel in few polygons, for when one is wanted. Work in progress | P24 |
| `topology/torso/polycount-AudCavalier-female-belly-grid.png` | https://polycount.com/discussion/233340/human-character-topology-question-female-hip | Woman: rings level at the waist, dipping to the groin lower down | P24 |
| `topology/torso/polycount-AudCavalier-female-belly-side-poles.png` | same | Second try, a band round the hip bone with poles at its corners | P24 |
| `topology/torso/polycount-Tevin-female-front-wire.png` | https://polycount.com/discussion/205898/first-female-model-critique | How few columns draw a waist. Work in progress | P24 |
| `topology/torso/polycount-EricChadwick-male-torso-front-back.jpg` | https://polycount.com/discussion/152881/normals-issue-on-the-six-pack-of-my-character | Rows that arch under the chest, close columns along the spine | P24 |
| `anatomy/a4s-waist-height-female-male.png` | https://anatomy4sculptors.com/blog/butt-bones-and-body-proportions/ | Her waist is higher than his. A drawing, not a measure | P23 |
| `anatomy/a4s-lower-back-female-male.png` | https://anatomy4sculptors.com/blog/butt-anatomy-muscles-and-fat/ | Furrow of the spine, columns beside it, dimples | P24 |
| `anatomy/a4s-flank-pad-male.jpg` | same | The roll over his hip bone | P24 |
| `anatomy/gray392-abdomen-lines.png` | https://commons.wikimedia.org/wiki/File:Gray392.png, public domain | Middle line, outer edge of the straight muscle, muscle of the flank | P24 |
| `anatomy/gray112-costal-arch.png` | https://commons.wikimedia.org/wiki/File:Gray112.png, public domain | Lower edge of the ribs | P23 |

Measured by others: gap between the straight muscles 3 mm at the breast bone, 17 to 25 mm down to the navel, 0 half way from navel to pubis (CT, 329 adults, https://pmc.ncbi.nlm.nih.gov/articles/PMC9012734/). Curve of the lower back 46° in women, 39° in men (2497 people, https://pmc.ncbi.nlm.nih.gov/articles/PMC11711162/).

## Rib cage, `topology/chest/` and `anatomy/`

Measures in `../docs/methods/chest.md`.

| File | Source | Teaches |
|---|---|---|
| `topology/chest/polycount-carvuliero-breast-grid-and-rings.jpg` | https://polycount.com/t/137817 | Round loops of the breast inside a grid, poles on the four diagonals |
| `topology/chest/polycount-crazyfool-torso-paintover-female.jpg` | https://polycount.com/t/74927 | Loops of breast and armpit, places without poles |
| `topology/chest/polycount-shoulders-thread-chest-armpit-wire.jpg`, `...-armpit-arm-up.jpg` | https://polycount.com/t/11596 | Chest, collar and armpit in few polygons; the same with the arm raised |
| `topology/chest/polycount-cgarena-big-male-chest-back.jpg` | https://polycount.com/t/114008 | Big male chest and back in quads |
| `topology/chest/hbm-blenderstudio-wire-female.png`, `-male.png` | our render of the Human Base Meshes, CC0 | Flow at neck, shoulder and armpit |
| `anatomy/hbm-blenderstudio-ribcage-scapula-clavicle.png` | our render, CC0 | The bones the piece is measured on |
| `anatomy/scirep-bastir2020-ribcage-female-male-adult.png`, `...-overlaid-adult.png` | https://pmc.ncbi.nlm.nih.gov/articles/PMC7329879/ | Her cage is smaller and narrower below |
| `topology/chest/quaternius-ubc-{man,woman}-{wire,loops}.png`, `quaternius-ubc-both-arm-up-and-down.png` | https://quaternius.itch.io/universal-base-characters, CC0, our render | **Best one.** Rigged game bodies of 10,000 triangles: no patch on the man, a ring round the breast on the woman, and the armpit with the arm up and down |
| `topology/chest/plan-over-quaternius-{man,woman}.png` | our drawing over it | A plan with a square arm joint; not the one built |
| `topology/chest/makehuman-{male1591,female1605}-loops.png` | https://files2.makehumancommunity.org/asset_packs/makehuman_system_assets/makehuman_system_assets_cc0.zip, CC0, our render | The same areas in 3,000 triangles |

## Armpit, `topology/armpit/`

| File | Source | Teaches |
|---|---|---|
| `topology/armpit/ours-hbm-{male,female}-armpit-loops.png` | our render of the Human Base Meshes, CC0 | **Followed in P26:** which loops go through the armpit, and its poles |
| `topology/armpit/polycount-tellme-grid-socket-{front,back,arm-forward-shaded}.png` | https://polycount.com/discussion/173901 | A game woman with a grid at the shoulder, and the dent it makes with the arm forward |
| `topology/armpit/blenderartists-Krisnack-{armpit-collapse,shoulder-rotated}-wire.jpg` | https://blenderartists.org/t/437336 | An armpit that fails |

## Neck, `topology/neck/` and `anatomy/`

For the next piece, `../docs/methods/neck.md`.

| File | Source | Teaches |
|---|---|---|
| `topology/neck/blenderartists-Luggen-head-neck-muscle-loops.jpg` | https://blenderartists.org/t/1485323 | Bands of slanting muscle, throat and trapezius, front, side and back |
| `topology/neck/blenderartists-Borbus-torso-collar-neck-wire.png` | https://blenderartists.org/t/1462192 | Collar bone, top of the shoulder and base of the neck |
| `topology/neck/polycount-XSI-female-head-neck-lowpoly.jpg` | http://wiki.polycount.com/wiki/FaceTopology | Neck in few polygons, columns leaning under the ear |
| `anatomy/gray1210-neck-slanting-muscle-side.png` | https://commons.wikimedia.org/wiki/File:Gray1210.png | Slanting muscle and edge of the trapezius |
| `anatomy/gray409-trapezius-back.png` | https://commons.wikimedia.org/wiki/File:Gray409.png | Outline of the trapezius |
| `anatomy/a4s-collarbone-relief-by-muscle.png`, `a4s-collarbone-angle-female.png` | https://anatomy4sculptors.com/blog/shoulder-bony-landmarks/ | How much the collar bone shows, and its angle |

## Ears, `topology/ear/`

Third-party pictures: to look at only. Sketchfab thumbnails from sketchfab.com/3d-models/none-<id>; Warcraft pictures from warcraft.wiki.gg (art © Blizzard); Dota 2 render from the Steam CDN (© Valve).

| File | Teaches | Rule |
|---|---|---|
| `topology/ear/Flow_human_ear_coded_andycuccaro.jpg` | The flow of an ear by colour, dense and low: rim, groove, ridge, bowl, tragus, lobe. andycuccaro, CC BY, id 2f7bdb1d9dd245d59044fa8aac464671 | features.md E2 |
| `topology/ear/Count_ladder_31_to_1532_tris_polyone.jpg` | One ear at 31, 117, 382 and 1,532 triangles: at 117 the rim and the bowl already read. polyone, CC BY, id ce8b558ea69f495d9d4d7cd6d2636943 | features.md E2 |
| `topology/ear/LOD_human_ear_grigoriyarx.jpg` | The same human ear flat shaded, smooth and dense: which planes carry the form. grigoriyarx, CC BY, id be6ea066c26f41b7bdd90c7f92fdb0d0 | features.md E2 |
| `topology/ear/Stylised_goblin_ears_ForevereQ.jpg` | Thick rim, one deep bowl, small forms only at the base, the far half a clean blade. ForevereQ, no licence given, id ddc79678cd164c758c67bc3024680db9 | features.md E3, E4 |
| `topology/ear/Warcraft_blood_elf_male_head.jpg` | Elf: up and back, narrow, about as long as the head is tall, rim along both edges. File:Model updates - blood elf male.jpg | features.md E4 |
| `topology/ear/Warcraft_night_elf_female.jpg` | Very long elf, almost straight, far out to the sides. File:Model updates - night elf female 5.jpg | features.md E4 |
| `topology/ear/Warcraft_troll_male_heads.jpg` | Troll: broad leaf, widest at a third to a half, thick raised rim all round, deep hollow. File:Model updates - troll male 1.jpg | features.md E3, E4 |
| `topology/ear/Warcraft_goblin_male_heads.jpg` | Goblin: very big, wide at the base, out and up, top edge nearly straight, lower edge full then hollow. File:Model updates - goblin male 1.jpg | features.md E4 |
| `topology/ear/Warcraft_orc_male.jpg` | Orc: short, thick, upright, broad lobe, deep bowl. File:Model updates - orc male 1.jpg | features.md E4 |
| `topology/ear/Dota2_troll_warlord.png` | Dota 2 pointed ear: a short thick blade, few planes, read by its outline. dota_react/heroes/renders/troll_warlord.png | features.md E4 |

## Horns, `topology/horn/`

Dota 2 renders © Valve (cdn.cloudflare.steamstatic.com/apps/dota2/videos/dota_react/heroes/renders/<hero>.png), Warcraft pictures
© Blizzard (warcraft.wiki.gg/images/<file name on the wiki>), photos from Wikimedia Commons with their licence in the row.
"Head" = head height, crown to chin. Measures are by eye on the picture.

| File | Teaches | Rule |
|---|---|---|
| `topology/horn/dota2-doom_bringer-render.png` | Demon horns: bulb at the root about 0.35 head wide, concave taper, S curve out, up, tips flaring; 1.3 to 1.5 heads long. © Valve | features.md H1 to H4 |
| `topology/horn/dota2-terrorblade-render.png` | Long upright horns from the forehead, 1.5 to 2 heads, thick low third, slight S. © Valve | features.md H1 to H4 |
| `topology/horn/dota2-magnataur-render.png` | One horn on the middle line: very thick, curves up and back, few planes; mammoth tusks curve down and out. © Valve | features.md H1 to H4 |
| `topology/horn/wow-satyr-legion-model-showcase.jpg` | Long ridged horns: segments that step, roots close on the forehead, V from the front, tips bent out. Art Ariel Fain, © Blizzard | features.md H1 to H4 |
| `topology/horn/wow-tauren-male-model-update-4.jpg` | Bull horns: from the side of the skull, out, forward and up; root about 0.3 head thick, dark sharp tip. © Blizzard | features.md H1 to H4 |
| `topology/horn/real-bighorn-ram-head.jpg` | Ram curl in side view: about 330 degrees round a centre beside the ear, root very thick, fine cross ridges. Emőke Dénes, CC BY-SA 4.0 | features.md H1 to H4 |
| `topology/horn/real-bighorn-skull.jpg` | The same from above and front: the curl widens outward, the tip turns out. CanyonlandsNPS, public domain | features.md H1 to H4 |
| `topology/horn/real-kudu-male-head.jpg` | Open spiral of two and a half turns, oval section, ridge along one side. Hans Hillewaert, CC BY-SA 4.0 | features.md H1 to H4 |

## Tusks, `topology/tusk/`

| File | Teaches | Rule |
|---|---|---|
| `topology/tusk/wow-orc-male-model-update-1.jpg` | Lower jaw tusks, thick, just inside the mouth corner, up and a little out, to the height of the nostrils. © Blizzard | features.md H5 |
| `topology/tusk/wow-orc-male-model-update-2.jpg` | The same at game distance: they read as two pale wedges. © Blizzard | features.md H5 |
| `topology/tusk/wow-orc-female-model-update-1.jpg` | Small tusks from the lower lip, up to the upper lip. © Blizzard | features.md H5 |
| `topology/tusk/wow-troll-male-model-update-1.jpg` | Troll tusk styles: thick at the root, out and forward then up and in, about one head long. © Blizzard | features.md H5 |
| `topology/tusk/wow-troll-male-skull-tusks.png` | Troll tusks with the mouth open: root inside the jaw, one plain bend, few sides. © Blizzard | features.md H5 |
| `topology/tusk/wow-troll-female-model-update-1.jpg` | Female troll: short tusks at the mouth corners, same shape for every style of face. © Blizzard | features.md H5 |
| `topology/tusk/real-warthog-head.jpg` | A crescent out to the side and up, thick base. Hans Hillewaert, CC BY-SA 4.0 | features.md H5 |

## Hair cards, `topology/hair/`

Third-party pictures, not in git. Wiki pictures: http://wiki.polycount.com/wiki/HairTechnique (wiki text CC BY-SA; each picture belongs to
its author). 80.lv and Blizzard pictures: all rights with their authors, to look at only.

| File | Teaches | Rule |
|---|---|---|
| `topology/hair/wow_long-hair_female_colours.jpg` | Warcraft long hair: mass down to about 2 head heights under the crown, 4 to 6 big pointed locks a side, one thin wavy lock at the face, one painted picture tinted in 8 colours. https://worldofwarcraft.blizzard.com/en-us/news/23737989 (Blizzard) | features.md C4, C8 |
| `topology/hair/wow_long-hair_male_side.jpg` | From the side: swept back from a high front, flows behind the ear, ends in separate points; dark root, colour shift to the tip. Same page (Blizzard) | features.md C3, C4 |
| `topology/hair/80lv_stylised_chunks_painted-values.jpg` | Stylised hair as big chunks, 3 values, dark roots to pale ends. https://80.lv/articles/stylized-character-breakdown-sculpting-in-zbrush-anisotropic-hair (Leti M. Vila) | features.md C8 |
| `topology/hair/80lv_stylised_blockout_cap-to-braids.jpg` | Build order: skull cap, main locks, braids, detail. Same article (Leti M. Vila) | features.md C3 |
| `topology/hair/80lv_stylised_solid-hair_uv-20k.jpg` | Stylised bust of 20.4k triangles with solid hair clumps, about 30 UV islands painted dark to light; no alpha. https://80.lv/articles/hand-painted-stylized-fantasy-cat-girl-with-grumpy-expression-in-3d/ (Pavel Drabkin) | features.md C2 |
| `topology/hair/80lv_atlas_dense-to-sparse.jpg` | Atlas: strips side by side, root at the top, 5 densities from full to single hairs, plus a few short ones. https://80.lv/articles/designing-a-real-time-traditional-chinese-hairstyle-in-blender (Natalie Jerabek) | features.md C8 |
| `topology/hair/80lv_card-profiles_x-v-slant.jpg` | Cross sections of cards: flat for dense, crossed or V for sparse. Same article | features.md C2 |
| `topology/hair/80lv_scalp-cap.jpg` | A scalp cap under the cards, with a parting and a soft hairline. Same article | features.md C1 |
| `topology/hair/80lv_cards-wire_three-views.jpg` | Realistic card hair, 46k triangles: what the upper end looks like; long cards of 2 to 3 columns. Same article | features.md V6 |
| `topology/hair/pc_ffx-yuna-wires.jpg` | PS2 bob: few large triangles, the strand picture does the work (Square Enix) | features.md V6 |
| `topology/hair/pc_ffx-yuna-tex.jpg` | Its atlas and alpha: full at the root, comb of points at the tip (Square Enix) | features.md C8 |
| `topology/hair/pc_uncharted2-chloe-wires.jpg` | Wide curved cards, 3 to 4 quads across and about 10 along, laid in layers that cross; a tied tail (Rich Diamant) | features.md C3 |
| `topology/hair/pc_udk-gow2-wire.jpg` | Short hair as many small flat cards overlapped along the jaw, from a handful of shapes (Epic Games) | features.md C4 |
| `topology/hair/pc_varga-long.jpg` | A few large triangles as cards give a whole long mane (Paul Tosca) | features.md V6 |

## Noses, `topology/nose/`

Third-party pictures: to look at only. Warcraft pictures from warcraft.wiki.gg (art © Blizzard), File:Model updates - <race> <sex> <n>.jpg; Dota 2 renders from the Steam CDN (© Valve).

| File | Teaches | Rule |
|---|---|---|
| `topology/nose/Warcraft_goblin_male_heads.jpg` | Goblin: long, hooked, a bulb at the tip, wider at the wings than a person's. File:Model updates - goblin male 1.jpg | features.md A3 |
| `topology/nose/Warcraft_troll_male_heads.jpg` | Troll: very long and broad, hangs over the upper lip, the side view is the race. File:Model updates - troll male 1.jpg | features.md A3 |
| `topology/nose/Warcraft_dwarf_male.jpg` | A big human nose: strong bridge, round heavy tip. File:Model updates - dwarf male 1.jpg | features.md A3 |
| `topology/nose/Dota2_troll_warlord.png` | Hooked nose of few planes under a heavy brow. dota_react/heroes/renders/troll_warlord.png | features.md A3 |
| `topology/nose/Dota2_alchemist.png` | Short, broad, flat nose over a wide jaw, the wings as two big planes. dota_react/heroes/renders/alchemist.png | features.md A3 |

## Mouths, `topology/mouth/`

Third-party pictures: to look at only. Sketchfab thumbnail from sketchfab.com/3d-models/none-<id>; Warcraft pictures from warcraft.wiki.gg (art © Blizzard); Dota 2 render from the Steam CDN (© Valve).

| File | Teaches | Rule |
|---|---|---|
| `topology/mouth/Warcraft_orc_male.jpg` | Orc: mouth over half the head wide, lower jaw ahead and as wide as the face, tusks from the corners of the lower lip. File:Model updates - orc male 1.jpg | features.md A5 |
| `topology/mouth/Warcraft_orc_male_open_mouth.jpg` | The same from three quarters: the thick lower lip is a shelf of its own. File:Model updates - orc male 3.jpg | features.md A5 |
| `topology/mouth/Warcraft_orc_female.jpg` | A milder orc jaw on a woman: the same signs, smaller. File:Model updates - orc female 1.jpg | features.md A5 |
| `topology/mouth/Dota2_ogre_magi.png` | Huge jaw of a few big planes, readable far away. dota_react/heroes/renders/ogre_magi.png | features.md A5 |
| `topology/mouth/Topology_stylized_male_head_1ooooJ0Y.jpg` | Rings round the mouth, the loop from nose to chin that lets the mouth widen. 1ooooJ0Y, CC BY, id da1a8157821d4be2a956d427d437c1e1 | features.md A4 |

## Eyes, `topology/eyes/`

Third-party pictures: to look at only. Sketchfab thumbnail from sketchfab.com/3d-models/none-<id>; Warcraft pictures from warcraft.wiki.gg (art © Blizzard); Dota 2 renders from the Steam CDN (© Valve).

| File | Teaches | Rule |
|---|---|---|
| `topology/eyes/Warcraft_blood_elf_female.jpg` | Elf: long almond eye, outer corner raised, thin brow that runs out and up. File:Model updates - blood elf female 1.jpg | features.md A6, A7 |
| `topology/eyes/Dota2_drow_ranger.png` | Long narrow eyes under straight slanted brows. dota_react/heroes/renders/drow_ranger.png | features.md A6, A7 |
| `topology/eyes/Dota2_enchantress.png` | Large eyes, light brow, high above them. dota_react/heroes/renders/enchantress.png | features.md A6, A7 |
| `topology/eyes/Topology_old_man_head_son30031996.jpg` | Heavy brow as a row of faces of its own over a ringed eye. son30031996, CC BY, id 504b5a560bce4add8dd0c46966e62660 | features.md A6 |

## Tails, `topology/tail/`

Third-party pictures: to look at only. Sketchfab thumbnails from sketchfab.com/3d-models/none-<id>; Warcraft pictures from warcraft.wiki.gg (art © Blizzard); photos from Wikimedia Commons and Flickr under the licence named.

| File | Teaches | Rule |
|---|---|---|
| `topology/tail/Warcraft_draenei_female_tail.jpg` | Short and thick: 0.30 of the height, root 0.055 across, tapers in a line to a point, leaves 45 degrees down and then hangs. File:Model updates - draenei female 1.jpg | features.md T3, T4 |
| `topology/tail/Komodo_dragon_walking_side.jpg` | A lizard tail: as long as snout to hips, root as thick as the body at the hips, half as thick at a third. Danadi Sutjianto, CC BY-SA 4.0, File:KomodoDragon JayWalking.jpg | features.md T3, T4 |
| `topology/tail/Spade_tail_EDplus.jpg` | The spade: a flat head with two barbs that point back, on a thin shaft. "Devils Tail" by EDplus, Sketchfab Standard licence, id d2f6e6b712454485858e1a86e88833a1 | features.md T4 |
| `topology/tail/Rat_tail_specimen_Nufkin.jpg` | Long, very thin, ringed all the way, thins evenly. Nufkin, CC BY-SA 2.0, flickr.com/photos/37996591129@N01/113810223 | features.md T4 |
| `topology/tail/Lowpoly_puma_NHMLA.jpg` | A cat tail at low polygon count: even rings along a thin tube, the curve carried by few loops. NHMLA, CC BY-NC-SA, id 127d1e97f983440e8f9c15d19e5b868e | features.md T2 |

## Feet of races, `topology/foot_fantasy/`

Third-party pictures: to look at only. Warcraft pictures from warcraft.wiki.gg (art © Blizzard); Dota 2 render from the Steam CDN (© Valve).

| File | Teaches | Rule |
|---|---|---|
| `topology/foot_fantasy/Warcraft_draenei_male_hooves.jpg` | Hoof 1.4 times as wide as the shank, height 0.65 of its width, a notch in front up to two thirds. File:Model updates - draenei male 1.jpg | features.md F3, F4 |
| `topology/foot_fantasy/Warcraft_satyr_hooves.jpg` | Two separate wedges, about 15 degrees apart. Art by Ariel Fain, © Blizzard, File:Satyr legion model showcase.jpg | features.md F3 |
| `topology/foot_fantasy/Warcraft_tauren_Stonehoof.jpg` | A heavy block half as high as wide under a skirt of hair a little wider than the hoof. File:WR Stonehoof Tauren showcase by Bryan Bedford.jpg | features.md F4 |
| `topology/foot_fantasy/Roe_deer_cloven_hoof.jpg` | A real cloven hoof: two pointed claws with a narrow cleft that opens to the tip. Joachim Bäcker, public domain, File:Capreolus capreolus cloven hoof.jpg | features.md F3 |
| `topology/foot_fantasy/Warcraft_worgen_paws.jpg` | Paw twice as wide as the shank, toes 0.35 to 0.4 of the foot, a claw half a toe long. File:Model updates - worgen male 2.jpg | features.md F4 |
| `topology/foot_fantasy/Warcraft_vulpera_paws.jpg` | Four short round toes, a paw a third longer than wide. File:Vulpera (playable).jpg | features.md F4 |
| `topology/foot_fantasy/Dota2_doom_bringer.png` | Big feet and claws as a silhouette at game distance, a spur behind. cdn.cloudflare.steamstatic.com, dota_react/heroes/renders/doom_bringer.png | features.md F4 |
| `topology/foot_fantasy/Lizardman_three_toes_bumstrum.jpg` | Three long toes 25 to 30 degrees apart, each a tube with its claw. bumstrum, CC BY, id a710eb3eaeab4200a2ff83abc9b0c4db | features.md F4 |

## Ponytails, plaits, crests and beards, `topology/hair/`

Third-party pictures: to look at only.

| File | Teaches | Rule |
|---|---|---|
| `topology/hair/wow_troll_ponytail-tie.png` | Ponytail: hair combed flat to a high knot, a wrapped leather tie, a tail of big pointed locks, long loose locks at the face. https://news.blizzard.com/en-us/world-of-warcraft/24038517 (Blizzard) | features.md C9, C10 |
| `topology/hair/wow_troll_crest-solid.png` | A troll crest is one solid mass with a jagged, backward edge, as wide as a third of the head; no sky through it. Same page (Blizzard) | features.md C9, C10 |
| `topology/hair/wow_braids_topknot_crest.png` | Plaits as thick solid ropes with metal rings, a topknot, a crest with bare sides, chunky beards. https://news.blizzard.com/en-us/world-of-warcraft/24104276/ (Blizzard) | features.md C9, C10 |
| `topology/hair/wow_beards_braided-rings.png` | Dwarf beards reach the belt: a broad bib, 2 to 3 plaits, rings at both ends, a tuft under the last one; side plaits start at the moustache. Same page (Blizzard) | features.md C9, C10 |
| `topology/hair/wow_beard_dwarf-long.jpg` | The same from a game model: moustache into two plaits, a crossed plait in the middle down to the thighs. https://www.wowhead.com/news/warlords-of-draenor-modelviewer-images-and-video-of-new-character-models-234778 (Blizzard) | features.md C9, C10 |
| `topology/hair/wow_topknot_back.jpg` | Topknots and long tails from behind: the hair goes into the knot with no ridge at the hairline. https://worldofwarcraft.blizzard.com/en-us/news/23737989 (Blizzard) | features.md C9, C10 |
| `topology/hair/wow_braids_back.jpg` | One thick plait down the back with a tie at each end. Same page (Blizzard) | features.md C9, C10 |
| `topology/hair/wow_dreads_back.jpg` | Matted hair from behind: many ropes, separate pointed ends, beads. Same page (Blizzard) | features.md C9, C10 |
| `topology/hair/80lv_dreads_cards.jpg` | Realistic dreads: each rope reads by itself, thick at the top, thin ragged tip. https://80.lv/articles/creating-long-dreadlocks-in-maya-marmoset-toolbag (Guellor Maweja) | features.md C9, C10 |
