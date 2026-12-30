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
| P15 | Muscles go on the character's own silhouette: a real leg is carried to its bones and to its thickness at every height, and only says how the flesh lies round the bone. Copying the thickness of a person too was tried and rejected: it took the calf and the thigh of the sheet away. Hip and ankle keep their shape, knee loops keep their height (trial, verdict pending) | `parts/leg.py`, `parts/leg_replace.py`, eye |
| P16 | Before showing a part: `parts/topology.py <character> <part>` without errors, and a reason for each warning | `parts/topology.py` |

### 1.1 The least that is enough

Distance from the flat faces to "Foot - Realistic" (Human Base Meshes, CC0), over the length of the foot. Measured on 2026-12-30, before the accents.

| Level | Triangles | Mean | Worst 5 % |
|---|---|---|---|
| A | 194 | 0.37 % | 0.97 % |
| B, ring at the ankle bones | 218 | 0.33 % | 0.91 % |
| **C**, one more ring in the forefoot, toes with a joint | **282** | **0.26 %** | **0.71 %** |
| D | 370 | 0.24 % | 0.65 % |

Then `parts/foot_attach.py` welds it to the leg and says two things louder than in a person [p]: ankle bones +0.016 of the length, toes × 1.25 in height. On the tiefling and the female orc, approved on 2026-12-30.

Legs, trial of 2026-12-30: the 328 triangles of the tiefling were enough (0.15 % off); one or two more rings gained 0.02 to 0.03 points each on the first goal. The hobgoblin wore the goblin's leg stretched, and the orc and the dwarf the same one subdivided: with the new leg and foot they go from 362 to 614, 884 to 814 and 884 to 814, without triangle faces.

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
