# Pieces

Rules of the generic body pieces of `pieces/`. A piece is one region of the body with no character in it. Contract of every piece: [standard.md](standard.md).
Characters and their approvals: [parts.md](parts.md). Commands from `models/`.

    python3 pieces/pieces.py list
    python3 pieces/pieces.py build <piece|all> [male|female|both]
    python3 pieces/pieces.py check <piece|all>
    python3 pieces/pieces.py show <piece|body>
    python3 pieces/pieces.py job <module> <name> [...]     # foot fit, head marks, head fit, limb study

`pieces.toml` has one entry per piece: its module, ports, budget of quads and test poses. `build` writes `work/pieces/<piece>_<sex>.json`.
`body` is every piece in one mesh. Shared code: `pieces.py`, `piece.py`, `rules.py`, `mesh.py`, `skin.py`, `body.py` (the reference bodies), `view.py`, `whole.py`.

**Read §1 and the section of your piece.** Nothing else is needed.

| § | Piece | Rules | Code in `pieces/` | Numbers in `pieces/` | Measures |
|---|---|---|---|---|---|
| 1 | all | P12, P13, P15, P20, P30, P31, P32 | `fit.py` | | |
| 2 | `leg`, `arm` | P21 | `limb.py`, `leg.py`, `arm.py` | `limbs.toml` `[leg]`, `[arm]` | §2 |
| 3 | `foot`, `hand` | P14, P22, P29, P39 to P41 | `foot.py`, `leg_foot.py`, `hand.py`, `flow.py` | `foot.json`, `limbs.toml` `[hand]` | §4 |
| 5 | `pelvis` | P17, P18, P19 | `pelvis.py` | `limbs.toml` `[pelvis]` | |
| 6 | `belly` | P23, P24, P25 | `belly.py` | `limbs.toml` `[belly]` | |
| 7 | `chest` | P26, P27, P28, P33 | `chest.py`, `chest_pose.py`, `chest_bend.py` | `limbs.toml` `[chest]` | [chest.md](chest.md) |
| 8 | `head` (neck included) | P34 to P38, P42 | `head.py`, `head_bend.py` | `limbs.toml` `[head]`, `head.json` | [neck.md](neck.md), [face.md](face.md) |

## 1. All pieces

| Id | Rule | Check |
|---|---|---|
| P12 | A part is not another character's part stretched. It gets a plan of loops from a professional mesh and is fitted to a real one | `pieces/fit.py`, eye |
| P13 | Polygon count: fit the same plan at rising counts and stop where the error stops falling (§4, table of levels) | `pieces.py job foot fit <out.json>` |
| P15 | A part is a piece: a plan of loops with no character in it, right once and then moved to any body. Columns run along the crest of a muscle or the groove between two; muscles are data with one strength for all. Standard density: 12 columns in the leg, 10 in the arm; a denser level keeps every loop of the lighter one. Moving the loops of a finished character was tried and rejected (2026-12-30) | `pieces/limbs.toml`, `pieces/limb.py`, eye |
| P20 | Man and woman: the same loops, their own forms. In him the forms are muscles with grooves between them; in her they are the pads of fat over them, wide and without grooves: outer thigh, inner thigh, inside, below and behind the knee, back of the arm. The woman is never the man with weaker muscles | `[leg.male]`, `[leg.female]`, `[arm.male]`, `[arm.female]` in `pieces/limbs.toml`; `references/anatomy/` |
| P30 | To lower the count of a good mesh, close whole strips of quads; the flow and the poles stay. Never draw a new grid over the shape | `pieces/chest.py`, `closed()` |
| P31 | Show a piece with smooth shading beside the reference, as a game shows it, and flat to judge the planes. Split each quad on its better diagonal | `pieces.py show <piece>` (`work/pieces/<piece>.png`) |
| P32 | Two pieces that meet lie on the same skin: the forms of both shape both, or a step shows at the border. The rows have the same spacing on each side of it | `trunk()` in `pieces/belly.py` |

## 2. Leg and arm

| Id | Rule | Check |
|---|---|---|
| P21 | The girth of each sex is checked against people, not only against the reference body: table below | ANSUR II |

### Man and woman, measured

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

Pieces, 2026-12-30: leg 128, 280 and 472 triangles at three densities, arm 112, 236 and 280; the user likes the leg at 12 columns.

## 3. Foot and hand

| Id | Rule | Check |
|---|---|---|
| P14 | Foot: the leg's ring of 12 splits at the instep, 3 edges to the forefoot, 9 to the heel; the forefoot is a ring of 12 whose 5 top edges are the toes; one 5-edge pole on each side, and poles of 6 only between the toes (topology.md T10) | `pieces/foot.py`, eye |
| P22 | Foot: one piece for both sexes. Over its own length her foot differs by 4 % or less (heel wider, ankle bone lower) | `pieces/foot.py` with `female`; ANSUR II |
| P29 | Leg and foot join ring on ring, 12 on 12, without an extra band; ankle 40 down and 20 up without folds | `pieces.py check foot` (S10), `pieces/leg_foot.py` |
| P39 | Test of the hand: fist, half closed, wrist 60 down and 50 up: no quad folded. The four knuckles turn as one hinge, so the skin between two fingers goes with both | `pieces.py check hand` (S10) |
| P40 | The hand keeps the flow of the reference hand (P30) with fingers of six sides or more, and has the shape of each sex. Loops of our own between the fingers folded (`archive/hand-plan/`) | `flow()` in `pieces/hand.py`, `reduced()` in `pieces/flow.py` |
| P41 | A pole of six left by closing strips goes by turning one edge beside it; between two fingers it stays, as a turn there leaves slivers on the knuckles. Edges on a shared border count for both pieces | `relieved()` in `pieces/flow.py` |

`parts/foot_attach.py` puts the foot on a character (§4).

## 4. Foot: the least that is enough

Distance from the flat faces to "Foot - Realistic" (Human Base Meshes, CC0), over the length of the foot. Measured on 2026-12-30, before the accents.

| Level | Triangles | Mean | Worst 5 % |
|---|---|---|---|
| A | 194 | 0.37 % | 0.97 % |
| B, ring at the ankle bones | 218 | 0.33 % | 0.91 % |
| **C**, one more ring in the forefoot, toes with a joint | **282** | **0.26 %** | **0.71 %** |
| D | 370 | 0.24 % | 0.65 % |

Then `parts/foot_attach.py` welds it to the leg and says two things louder than in a person [p]: ankle bones +0.016 of the length, toes × 1.25 in height. On the tiefling and the female orc, approved on 2026-12-30.

## 5. Pelvis

| Id | Rule | Check |
|---|---|---|
| P17 | Pelvis: a strip goes from the belly between the legs to the cleft; one 5-pole at each side of it, front and back; the loops of the leg end at the crease and do not climb to the hip; three loops where the leg folds; the rows of the buttock meet at the side of the hip and open towards the middle. 24 columns, 16 round the root of the leg, brought to 12 in the thigh by two 3-to-1 reductions away from the fold | `pieces/pelvis.py`, `references/topology/pelvis/` |
| P18 | Man and woman have their own rows in the pelvis, with the same number of loops so that the leg, the torso and the clothes fit both. Him: level, flanks nearly straight, fold of the buttock short and flat. Her: tilted forward, waist higher at the back, fold long and curved | `[pelvis.male]`, `[pelvis.female]` in `pieces/limbs.toml` |
| P19 | Before showing a pelvis: straight, leg 75° forward and 35° open, no face folded on itself | `pieces.py check pelvis` (S10), `pieces/pelvis.py` |

The whole body is joined by `pieces/whole.py`. A first draft of the torso in one piece was rejected on 2026-12-30: it had no pelvis and no hips, only a band from belly to thigh.

## 6. Belly

| Id | Rule | Check |
|---|---|---|
| P23 | The torso is two pieces, belly and rib cage, each done with its own references. The last row of the belly runs nearly level, a little under the fold of the chest, which has its own row. It does not follow the arch of the ribs: that crushed one row under the chest muscle and left the flank with four rows beside tall quads | `pieces/belly.py`, `[belly]` in `pieces/limbs.toml` |
| P24 | Belly: a plain grid on the 24 columns of the pelvis, no poles. Line 0 between the two straight muscles, line 3 on their outer edge. Four steps from waist to ribs, wide apart in front and close at the side. The furrow of the middle is above the navel only; the navel is left to the texture | `references/topology/torso/polycount-nL-grid-against-muscle-loops.png`, `references/anatomy/gray392-abdomen-lines.png` |
| P25 | Before showing a belly: spine 45° forward, 25° back, 30° to each side, 35° twisted both ways, no face folded on itself | `pieces.py check belly` (S10), `pieces/belly.py` |

## 7. Chest (rib cage and shoulders)

| Id | Rule | Check |
|---|---|---|
| P26 | Rib cage and shoulders: rows are rings round the neck that pass over the shoulder; columns run from the neck down the trunk and out along the arm, as in a raglan sleeve. Four columns of the flank go up through the armpit into the inside of the arm. Poles of 5 at both ends of the armpit folds and two more on the flank; none on the floor of the armpit. A horizontal grid with a hole for the arm was rejected on 2026-12-30 | `pieces/chest.py`, `references/topology/armpit/ours-hbm-male-armpit-loops.png` |
| P27 | The man has no patch on the chest muscle: the flow alone draws it. The woman has one ring of quads set into the flow round the breast, outer corners poles of 5, inner corners poles of 3, and a net of 3 x 3 inside | `references/topology/chest/quaternius-ubc-man-loops.png`, `quaternius-ubc-woman-loops.png` |
| P28 | Test of the shoulder: arm to the side 90, up 150, forward 90, back 40, down and across: no quad folded, no edge over 4 times its length. The skin gives from the upper belly to the upper arm; the collar bone takes a third of the turn over 60. The arm turns whole only from well outside the joint: closer in, the shoulder is pointed when the arm goes forward; further out, it sinks when the arm goes up | `pieces.py check chest` (S10), `pieces/chest_pose.py`, `weights` in `[chest.male]` and `[chest.female]` |
| P33 | Test of the joint: spine 60 forward, 30 back, 35 to each side, 45 twisted both ways, with belly and chest joined: no quad folded. The whole armpit follows the rib cage, with no part of the turn left in it | `pieces.py check chest` (S10), `pieces/chest_bend.py` |

## 8. Head and neck

| Id | Rule | Check |
|---|---|---|
| P34 | Closing strips on the head: each edge has a wanted length by place (features, face, skull, neck) and the least needed strip goes first. The first ring round the eye, the lip and the columns of the chest are never closed. The opening of the eye keeps 10 points | `flow()` in `pieces/head.py` |
| P35 | A line of edges lies on the edge of the brow, from the middle outwards; what is round it makes room. Brow points moved one by one cross and fold | `brow()` |
| P42 | One loop of edges lies on the edge of the jaw: from the chin along its row, one turn at the corner of the jaw, up to the lobe. A line that turns more often cuts the rows and leaves points like stars. The neck goes in under it and behind it (`tuck`): from the jaw to the neck at least 0.04 of the height of the head, or the head reads as one tube with the neck (orc 0.046, goblin 0.11, a real woman 0.022) | `jaw()`, `tucked()`; line `jaw` (S7) |
| P36 | Style is a move between the same places on two heads: 50 places on a person, on the orc and on the goblin; the share is a number per sex. The loops do not change | `[head.<sex>]`, `pieces/head.json` |
| P37 | The same loops, laid on the orc and on the goblin, must still read as orc and goblin | `pieces.py job head fit <out.json>`, eye |
| P38 | Test of the head on its chest: 60 of turn, 40 of nod and of look up, 30 of tilt, and eight expressions lent by GNM: no quad folded | `pieces.py check head` (S10), `pieces/head_bend.py` |
