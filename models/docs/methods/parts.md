# Parts

How a character is made: part by part, each one shown and approved before the next. Commands from `models/`.

## 1. Loop per part

1. `parts/parts.py status <character>` says which part is next.
2. Open its references (`parts/parts.toml`) and read its rules. Write down what the part has to do before modelling it.
3. Model it on a copy, on the border of the part before it.
4. `parts/parts.py check <character>` and `parts/topology.py`: errors to zero; explain each warning that stays.
5. `parts/parts.py sheet <character> <part>`: look at it straight and bent, beside its references.
6. The user judges. Only then `parts/parts.py approve <character> <part> --note "..."`.
7. What the user corrects becomes a rule here or in the file of its domain.

| Id | Rule | Check |
|---|---|---|
| P1 | One part at a time, in the order of `parts/parts.toml`; a part is never approved before the ones it grows from | `parts.py approve` refuses |
| P2 | An approval belongs to one shape: if the mesh changes, the part shows `CHANGED` and is judged again | stamp in `parts/approved.json` |
| P3 | A character has one file, the one in `parts/characters.toml` | eye |
| P4 | Knee and elbow: three loops on the side that stretches, two on the side that folds, all **within one radius of the joint**. Copying the loops of a thicker limb leaves them too far apart: `parts/hinge.py` slides them in | `parts.py check` |
| P5 | Weights: all of the upper bone on the upper loop, half on the middle one, all of the lower bone on the lower one | the bend test uses them |
| P6 | Finger bones run near the back of the finger, not through its middle | eye |
| P7 | Hard surfaces: a round part has its own ring and the flat part takes the difference; triangles are fine where nothing bends and the face is flat; an edge is as sharp as its support loops are close | eye |
| P8 | Measure and look. A number that contradicts the picture means that one of the two is wrong: find out which | eye |
| P9 | Where the bones show, over the height H: outer ankle 0.044 H and towards the back; inner ankle higher, 0.053 H, and further forward; ulna on the back of the wrist, little-finger side; the leg is narrowest at 0.07 H. Tried and rejected on 2026-12-30: a raised square on the face, and sliding the nearest point over the bone. The foot needs its own loops round the ankle first | eye |
| P10 | Loops of the trunk follow the muscles, not the floor. Level rings one above the other read as bands | eye, §3 |
| P11 | Shoulder: with our polygons, closer to a bent tube than to the muscle outline; the collar bone turns when the arm goes up | eye |
| P12 | A part is not another character's part stretched. It gets a plan of loops from a professional mesh and is fitted to a real one | `parts/fit.py`, eye |
| P13 | Polygon count: fit the same plan at rising counts and stop where the error stops falling (§1.1) | `parts/foot.py` |
| P14 | Foot: the leg's ring of 12 splits at the instep, 3 edges to the forefoot, 9 to the heel; the forefoot is a ring of 12 whose 5 top edges are the toes; one 5-edge pole on each side, and poles of 6 only between the toes (topology.md T10) | `parts/foot.py`, eye |
| P15 | A part is a piece: a plan of loops with no character in it, right once and then moved to any body. Columns run along the crest of a muscle or the groove between two; muscles are data with one strength for all. Standard density: 12 columns in the leg, 10 in the arm; a denser level keeps every loop of the lighter one. Moving the loops of a finished character was tried and rejected (2026-12-30) | `parts/limbs.toml`, `parts/limb.py`, eye |
| P16 | Before showing a part: `parts/topology.py <character> <part>` without errors, and a reason for each warning | `parts/topology.py` |
| P17 | Pelvis: a strip goes from the belly between the legs to the cleft; one 5-pole at each side of it, front and back; the loops of the leg end at the crease and do not climb to the hip; three loops where the leg folds; the rows of the buttock meet at the side of the hip and open towards the middle. 24 columns, 16 round the root of the leg, brought to 12 in the thigh by two 3-to-1 reductions away from the fold | `parts/pelvis.py`, `references/topology/pelvis/` |
| P18 | Man and woman have their own rows in the pelvis, with the same number of loops so that the leg, the torso and the clothes fit both. Him: level, flanks nearly straight, fold of the buttock short and flat. Her: tilted forward, waist higher at the back, fold long and curved | `[pelvis.male]`, `[pelvis.female]` in `parts/limbs.toml` |
| P19 | Before showing a pelvis: straight, leg 75° forward and 35° open, no face folded on itself | `parts/pelvis.py` prints it |
| P20 | Man and woman: the same loops, their own forms. In him the forms are muscles with grooves between them; in her they are the pads of fat over them, wide and without grooves: outer thigh, inner thigh, inside, below and behind the knee, back of the arm. The woman is never the man with weaker muscles | `[leg.male]`, `[leg.female]`, `[arm.male]`, `[arm.female]` in `parts/limbs.toml`; `references/anatomy/` |
| P21 | The girth of each sex is checked against people, not only against the reference body: table below | ANSUR II |
| P22 | Foot and hand: one piece for both. Over its own length her foot differs by 4 % or less (heel wider, ankle bone lower), her hand is 4 to 5 % narrower with the same palm | `parts/foot.py`, `parts/hand.py` with `female`; ANSUR II |
| P23 | The torso is two pieces, belly and rib cage, each done with its own references. The last row of the belly runs nearly level, a little under the fold of the chest, which has its own row. It does not follow the arch of the ribs: that crushed one row under the chest muscle and left the flank with four rows beside tall quads | `parts/belly.py`, `[belly]` in `parts/limbs.toml` |
| P24 | Belly: a plain grid on the 24 columns of the pelvis, no poles. Line 0 between the two straight muscles, line 3 on their outer edge. Four steps from waist to ribs, wide apart in front and close at the side. The furrow of the middle is above the navel only; the navel is left to the texture | `references/topology/torso/polycount-nL-grid-against-muscle-loops.png`, `references/anatomy/gray392-abdomen-lines.png` |
| P25 | Before showing a belly: spine 45° forward, 25° back, 30° to each side, 35° twisted both ways, no face folded on itself | `parts/belly.py` prints it |
| P26 | Rib cage and shoulders: rows are rings round the neck that pass over the shoulder; columns run from the neck down the trunk and out along the arm, as in a raglan sleeve. Four columns of the flank go up through the armpit into the inside of the arm. Poles of 5 at both ends of the armpit folds and two more on the flank; none on the floor of the armpit. A horizontal grid with a hole for the arm was rejected on 2026-12-30 | `parts/chest.py`, `references/topology/armpit/ours-hbm-male-armpit-loops.png` |
| P27 | The man has no patch on the chest muscle: the flow alone draws it. The woman has one ring of quads set into the flow round the breast, outer corners poles of 5, inner corners poles of 3, and a net of 3 x 3 inside | `references/topology/chest/quaternius-ubc-man-loops.png`, `quaternius-ubc-woman-loops.png` |
| P28 | Test of the shoulder: arm to the side 90, up 150, forward 90, back 40, down and across: no quad folded, no edge over 4 times its length. The skin gives from the upper belly to the upper arm; the collar bone takes a third of the turn over 60. The arm turns whole only from well outside the joint: closer in, the shoulder is pointed when the arm goes forward; further out, it sinks when the arm goes up | `parts/chest_pose.py`, `weights` in `[chest.male]` and `[chest.female]` |
| P29 | Leg and foot join ring on ring, 12 on 12, without an extra band; ankle 40 down and 20 up without folds | `parts/leg_foot.py` |
| P30 | To lower the count of a good mesh, close whole strips of quads; the flow and the poles stay. Never draw a new grid over the shape | `parts/chest.py`, `closed()` |
| P31 | Show a piece with smooth shading beside the reference, as a game shows it, and flat to judge the planes. Split each quad on its better diagonal | `work/parts/chest_male.png` |
| P32 | Two pieces that meet lie on the same skin: the forms of both shape both, or a step shows at the border. The rows have the same spacing on each side of it | `trunk()` in `parts/belly.py` |
| P33 | Test of the joint: spine 60 forward, 30 back, 35 to each side, 45 twisted both ways, with belly and chest joined: no quad folded. The whole armpit follows the rib cage, with no part of the turn left in it | `parts/chest_bend.py` |
| P34 | Closing strips on the head: each edge has a wanted length by place (features, face, skull, neck) and the least needed strip goes first. The first ring round the eye, the lip and the columns of the chest are never closed. The opening of the eye keeps 10 points | `flow()` in `parts/head.py` |
| P35 | A line of edges lies on the edge of the brow, from the middle outwards; what is round it makes room. Brow points moved one by one cross and fold | `brow()` |
| P36 | Style is a move between the same places on two heads: 50 places on a person, on the orc and on the goblin; the share is a number per sex. The loops do not change | `[head.<sex>]`, `parts/head.json` |
| P37 | The same loops, laid on the orc and on the goblin, must still read as orc and goblin | `head.py -- fit` |
| P38 | Test of the head on its chest: 60 of turn, 40 of nod and of look up, 30 of tilt, and eight expressions lent by GNM: no quad folded | `parts/head_bend.py` |

### 1.0 Man and woman, measured

Circumference over stature, ANSUR II, people of normal weight (1061 men, 936 women). "Body": the reference body as it comes, over people. "Piece": with the girth and forms of `limbs.toml`.

| | Men | Women | Women / men | Body, him | Body, her | Piece, him | Piece, her |
|---|---|---|---|---|---|---|---|
| Thigh | 0.319 | 0.355 | 1.11 | 1.14 | 0.94 | 1.16 | 0.96 |
| Above the knee | 0.215 | 0.233 | 1.09 | 1.05 | 0.92 | 1.08 | 1.00 |
| Calf | 0.207 | 0.220 | 1.06 | 1.02 | 0.91 | 1.12 | 1.00 |
| Ankle | 0.125 | 0.129 | 1.04 | 0.99 | 0.93 | 0.99 | 0.98 |
| Biceps, flexed | 0.184 | 0.175 | 0.95 | 1.13 | 0.88 | 1.19 | 0.96 |
| Forearm, flexed | 0.165 | 0.156 | 0.94 | 1.01 | 0.89 | 1.07 | 0.98 |
| Wrist | 0.097 | 0.093 | 0.96 | 1.08 | 1.02 | 1.08 | 1.02 |

The reference man is an athlete and the reference woman is thin: taken as they come they hide that a woman's leg is the thicker one. She is brought to people; he is left athletic on purpose.

### 1.1 The least that is enough

Distance from the flat faces to "Foot - Realistic" (Human Base Meshes, CC0), over the length of the foot. Measured on 2026-12-30, before the accents.

| Level | Triangles | Mean | Worst 5 % |
|---|---|---|---|
| A | 194 | 0.37 % | 0.97 % |
| B, ring at the ankle bones | 218 | 0.33 % | 0.91 % |
| **C**, one more ring in the forefoot, toes with a joint | **282** | **0.26 %** | **0.71 %** |
| D | 370 | 0.24 % | 0.65 % |

Then `parts/foot_attach.py` welds it to the leg and says two things louder than in a person [p]: ankle bones +0.016 of the length, toes × 1.25 in height. On the tiefling and the female orc, approved on 2026-12-30.

Pieces, 2026-12-30: leg 128, 280 and 472 triangles at three densities, arm 112, 236 and 280; the user likes the leg at 12 columns.
`parts/body.py` joins them to a torso as a draft: **rejected**, it has no pelvis and no hips, only a band from belly to thigh. The pelvis is now its own piece, `parts/pelvis.py` (P17 to P19), waiting for approval.

## 2. The bend test (`parts/bend.py`)

Bends a knee or elbow without a rig, with the weights of P5, and compares the cut through the joint with the one of a perfect mitre.
It is the median of five angles, 70° to 110°. Differences under 10 points say nothing [p].

| Joint | Section left |
|---|---|
| Three loops in front, two behind | 82 % |
| Two full loops | 63 % |
| Two that merge into one | 30 % |
| Goblin and female orc, approved | 73 to 77 % |
| Tiefling, knee: loops of the orc on a thinner leg | 52 % |
| The same knee with `hinge.py` at 0.5, approved 2026-12-30 | 74 % |

Limit: 65 % [p]. `parts/test_bend.py` fails if the test stops telling good joints from bad ones.
It does not cover shoulder, hip, wrist or fingers.

## 3. Muscles: what ours lack

Compared on 2026-12-30 with the CC0 man and woman, same light and views. In order of how much each one shows:

| Zone | In the body | In ours |
|---|---|---|
| Back | wedge from the armpits to the waist, groove of the spine, shoulder blades | level bands (hobgoblin, tiefling, female orc) |
| Chest, man | two plates with a lower edge that climbs to the armpit | one band (hobgoblin) |
| Calf | the outer belly is higher, the inner one lower and fuller | both at one height and too sharp (hobgoblin); almost a tube (tiefling) |
| Thigh | the outer line is long, the inner one bulges above the knee | a tube (tiefling, female orc) |
| Forearm | thick below the elbow, flat at the wrist | nearly a tube (tiefling) |
| Belly | oval down to the navel and a V to the groin | bands |

**Man and woman** share the muscles and their places. In her: shoulders and chest smaller, softer edges, pelvis wider than the ribs, and the calf's difference in height is kept.
Work order: calf and thigh, back, chest and belly, forearm. Points move first; a loop is added only where P10 cannot be met without it.

## 4. A new character

Add it to `parts/characters.toml` (file, what belongs to each part, hinges). A new reference goes in its folder and in `references/README.md`.

    python3 parts/test_bend.py && python3 parts/test_parts.py && python3 parts/parts.py references

## Sources

- The process, the references per part and the approval before going on: DRVEngine, "Tripo AI vs Opus 5.6", https://www.youtube.com/watch?v=u-ptlhet5g4 (9:47 to 12:23). The author gave 72 references and approved head, hair, hands, arms, legs and feet one by one.
- From the same video (8:24): numbers besides screenshots, because a picture hides depth. There it was a distance field; here, the checks and the bend test.
- Joints: Polycount wiki, `references/README.md`.
