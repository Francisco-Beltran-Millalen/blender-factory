# Body

Frame: z = 0 at the ankle ring, X outward, -Y forward, metres. One half plus Mirror X with Clipping.
Status: leg, pelvis, torso v2 and arm pass their checks; foot approved; torso figures and surface-first are drafts.
Scope: the earlier build, now in the archive except `surface/` (`archive/step-pipeline/factory/`, `surface/`). The pieces of `pieces/` follow [pieces.md](pieces.md), with other ring counts; `B` rules that other files cite still hold.

## 1. Layers

| Layer | File | Per race |
|---|---|---|
| Topology: operation, landmarks, hinges, ports | `archive/step-pipeline/ontology.toml` | fixed |
| Human baseline | `references/anthropometry/ansur2-ratios.json` | fixed |
| Race multipliers | `archive/step-pipeline/races.toml` | varies |
| Values without a source | `archive/step-pipeline/cases/*.json` → `proposals` | varies |
| Limits: 16 rules, 11 proportions | `surface/humanoid.toml` | fixed |

The goblin mesh is a source for topology, never for the shape of another race.

## 2. Operations

| Operation | Parts | Decide |
|---|---|---|
| tube | leg, arm, finger, neck | one ring per landmark |
| turn | foot | where the ring splits, what closes the opening |
| join | shoulder, hip | which faces open; three loops fanning from the inside of the joint |
| branch | hand | how the ring's vertices are shared among the fingers |
| pierce | head | openings first, then how their loops meet |

## 3. Global rules

| Id | Rule | Check |
|---|---|---|
| B1 | Order: mass → planes → loops → features [p] | eye |
| B2 | One ring per landmark; no ring without a landmark | `archive/step-pipeline/factory/ontology.py` |
| B3 | A hinge has 3 loops: pivot, above, below | `archive/step-pipeline/factory/ontology.py` |
| B4 | Ports match the neighbour's real mesh with a 0 mm gap | `archive/step-pipeline/factory/ontology.py`, step checks |
| B5 | Poles only where a tube turns, joins or branches, and at knee and elbow (B12) | step checks |
| B6 | All quads, none folded, manifold | step checks |
| B7 | A part takes its scale from its port [p] | `archive/step-pipeline/factory/foot_spec.py` |
| B8 | A race changes numbers, not topology [p]. Other topology = another body plan | `archive/step-pipeline/factory/ontology.py` |
| B9 | Geometry only for silhouette or deformation | triangle budget |
| B10 | Front view sets X, side view sets Y only | silhouettes |
| B11 | Rings tilt with the anatomy: calf up at the back, mid thigh down on the inside, groin along the crease | step checks |
| B12 | **Hinge merge.** Loops at 1/3 of the way to the neighbouring rings, and within one radius of the joint (`parts.md` P4). On each side merge the 3 side vertices at centre, then dissolve the edge of each triangle pair | valences, §5 |
| B13 | Shape beats girth: report a girth gap, never square the section to close it | report |
| B14 | Judge a joint moving: rotate about the pivot and count folded faces | pose test |

## 4. Proportions

- **Data:** ANSUR II, normal BMI only (18.5 to 25): 1061 men, 936 women. Ratio to stature per subject, mean per sex, mean of both sexes.
- **Stature:** leg crotch height / (`crotchheight` - `lateralmalleolusheight`) = 1.458 m.
- **Height:** z = (ratio - `lateralmalleolusheight`) × stature.
- **Polygon compensation:** 10-side half rings keep breadth (vertices at ±18° scaled by 1/cos 18°); arm rings and neck base keep perimeter = girth; waist and chest use a superellipse fitted to breadth, depth and girth.
- **Neutral spine:** sacral slope 38.8°, lumbar lordosis 55.3°, thoracic kyphosis 47.0°, cervical lordosis 17.7°, damping 0.6; rings tilt by half the local angle.
- **Known gap:** the leg comes from a drawn sheet. Its knee implies 1.577 m and its crotch 1.458 m (8.1 %; limit 10 % [p]).

## 5. Parts

| Part | Sides | Rings, in build order | Hinge signature | Triangles |
|---|---|---|---|---|
| Leg | 8 | ankle, lower shin, calf, below knee, knee, above knee, mid thigh, groin | knee `[3,3,3,3,4,4,6,6]`, loops of 6 | about 140 |
| Foot | 8 | ankle, heel, midfoot, ball, toes | ball: 3 loops | 72 |
| Pelvis | 10 | waist, hip, leg loop, leg port | none | 36 per half |
| Torso | 10 | waist, 10th rib, chest, axilla, shoulder, neck base, neck top | shoulder: 3 loops | 80 per half |
| Arm | 6 | armpit, biceps, above elbow, elbow, below elbow, forearm, wrist | elbow `[3,3,3,3,6,6]`, loops of 4 | 88 |

Build order: leg → pelvis → torso → arm. Steps and their checks: `archive/step-pipeline/factory/pipeline.py`.

### Leg
- Build bottom-up from the ankle. Exclude foot, glutes and hip junction.
- Input: front and side sheet with equal heights (±2 px), or the run stops.
- Groin ring: tilted plane, inner vertex at the crotch and ≤ 15 mm from the mirror plane, outer vertex at the upper thigh.
- The kneecap is the foremost point of the three knee rings; the 6-poles sit on the sides.
- Tolerance: ring width and depth ±6 %; silhouette IoU ≥ 0.85 in both views.

### Foot
- The ankle ring splits. Back half → ground = heel. Front half + heel edge + one sole vertex = new 8-ring that advances.
- Cost: exactly two 5-poles, medial and lateral on the ankle ring.
- Length, breadth, heel breadth and ball position from ANSUR; thickness solved from the ball girth.
- Breadth × 1.40 (follows the leg's ankle); length and thickness take half of that factor [p].
- Ridge on the medial side, big toe foremost, flat sole [p]. 50 to 90 triangles.

### Pelvis
- The leg loop is not flat: front rises 45° from the crotch, side wraps the trochanter (widest), back drops to the gluteal fold.
- Port arithmetic: 8 = 5 (half ring) + 3 (seam: fold → cleft → crotch).
- Bands are wider outside than inside. The buttock peaks on the hip ring; the fold vertices go back so that no beak forms.
- Breadth, depth and girth within 5 % of ANSUR.
- [p] `min_band_ratio` 0.015, `hip_ring_mix` 0.5, `buttock_spread` 0.6, `gluteal_fold_back` 0.4.

### Torso (v2, in the pipeline)
- Shoulder = 3 loops (deltoid cap, deltoid, arm port): close at the armpit, wide over the deltoid.
- No shelf: from acromion to biceps the outline never turns back more than 15° nor bends more than 45° at one vertex.
- Rib ring rises to the sternum. Shoulder line follows the trapezius, highest at the acromion. Neck base tilts from the suprasternal notch to C7.
- Lumbar back in front of thoracic back. 60 to 140 triangles per half.
- [p] values: `archive/step-pipeline/cases/generic-body.json`.

### Arm
- Axis 16.3° from vertical, 0.008 × stature behind the body centre [p].
- One lateral and one medial vertex on the joint line. The olecranon is the backmost elbow point, +0.006 × stature [p].
- Wrist wide front to back, flatness 0.65 [p]. Elbow radius = 0.85 × mean of biceps and forearm radii [p].
- Ring positions [p]: biceps 0.45 from armpit to elbow; above elbow 0.3 of the upper arm before it; below elbow 0.15 and forearm 0.35 of the forearm.
- Independent check: wrist height within 5 % of ANSUR (measured 1.6 %).

## 6. Torso figures (draft, replaces torso v2 when approved)

Reason: v2 is one 10-side tube; the neck sat 49 mm behind the acromion, the limb counts did not add up, and girth squared the chest.

| Figure | Kind | Definition |
|---|---|---|
| Rib cage | rigid | egg, narrow on top, top leans back |
| Pelvis | rigid | bowl, tilted the opposite way |
| Abdomen | soft | bridge between both; holds the narrowest ring |
| Shoulder girdle | mobile | yoke on top of the rib cage; the arm hangs from it |
| Clavicles | girdle | two bars, pit of the neck → acromion [O] |
| Shoulder and hip balls | joint | spheres of 51 and 74 mm radius [p]: volume and pivot at once [O] |
| Neck | mobile | cylinder out of the girdle, 15° forward [p] |

| Id | Relation |
|---|---|
| B20 | One plumb line: shoulder joint and neck base centre on it, neck top in front, rib cage and buttock behind [p] |
| B21 | Neck base spans the pit of the neck (low, front) and C7 (high, back); breadth solved from girth |
| B22 | The trapezius is its own ring between shoulder line and neck |
| B23 | Port arithmetic: limbs 8, torso 16. 16 = 2 legs × 7 + 2 centre. Arm opening = 2 columns × 2 rows = 8 border vertices |
| B24 | Columns 0 to 8: sternum, beside the sternum, nipple line, front fold, side, back fold, scapula, spinal muscles, spine |
| B25 | Front rows sag towards the sternum and run into the deltoid |
| B26 | The mesh around a shoulder or hip lies on its ball; the limb axis passes through the centre |
| B27 | The clavicle is a ridge between two hollows. For the female orc, R31 replaces this rule |

Prototype: `archive/step-pipeline/torso_figures.py`, 568 triangles (torso, pelvis, neck), no folds at rest. Arm raised 65° sideways and 75° forward: none. Leg raised 60°: 4 folds at the groin.
Pending: ANSUR ratios instead of millimetres, races, elbow loops, pipeline steps, checks for B20 to B27.

## 7. Surface-first (draft)

Shape from a free body, topology from ours. The dense body is a ruler and never ships [O].

1. Surface: MakeHuman base and morph targets (MPFB2, CC0), in `work/vendor/`. A race is a list of targets and weights.
2. Fit the low-poly template to the human **once**; bind every vertex to a triangle; races move the template with identical topology.
3. Cast each ring from the axis of its figure to the surface. Find the armpit: it is where a sideways ray enters the arm.
4. At a bent joint the rings turn gradually from bone to bone. Pelvis rows follow the leg's top ring.

Code: `surface/fit_low_poly.py`. Result: 1224 triangles without head and hands, mean distance 6 to 9 mm, 95 % within 16 mm; one fold per side under the buttock in dwarf and orc.
Pending: race recipes, hinge merges, pipeline steps, rest pose against the animation rig.

## 8. Pipeline contract

- A step is refused until its predecessors and the required parts have passed.
- R00 stores the sha256 of its inputs and of the required meshes; any change → `STALE` until R00 runs again.
- `archive/step-pipeline/factory/assemble.py` needs the four parts finished and fresh.
- Checks compare a mesh with its own spec: they find a broken step, not a wrong spec. Look at the render too.

## Sources

| Used for | Source |
|---|---|
| Proportions | ANSUR II, Gordon et al. 2014, https://www.openlab.psu.edu/ansur2/ |
| Cylinder, hinge merge, half and mirror | Markus Art, YouTube `7SIY64ryWeI` (2:30, 16:31, 19:04 to 20:30) |
| Rings per landmark | https://design.tutsplus.com/tutorials/creating-a-low-poly-ninja-game-character-using-blender-part-1--cg-16132, https://www.onlinedesignteacher.com/2019/01/low-poly-character-modelling-part-2.html |
| Edge flow, budget | https://80.lv/articles/topology-for-game-and-game-based-characters, https://design.tutsplus.com/articles/game-character-creation-series-kila-chapter-2-low-resolution-modeling--cg-25788 |
| Torso, pelvis, shoulder, spine | `research/sources/web-torso-pelvis-shoulder-2026-11-27.md` |
| Plumb line: a convention, not a health standard | https://pmc.ncbi.nlm.nih.gov/articles/PMC11492508 |
| Topology signatures | `goblin_v12.blend`, measured 2026-11-27 |
| Free bodies | https://github.com/makehumancommunity/mpfb2, https://www.blender.org/download/demo-files/ |
