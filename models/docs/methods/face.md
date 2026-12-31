# Face and hand

Status: draft. Scope: the earlier build (`surface/`) and the faces of characters; the pieces `head` and `hand` follow [pieces.md](pieces.md), with other ring counts.
Ranges and rules: `surface/face.toml`. Connections: Blender Studio head, CC0 (`head_topology.json`); positions are ours.

## 1. Build order

| # | Part | Grows from | Constraint |
|---|---|---|---|
| 1 | lips | **seed** | ring; mouth corner = one quad |
| 2 | mouth ring | lips | closed before anything touches it |
| 3 | nose | mouth ring | 5-pole beside the nostril: one loop goes over the nose, one round the mouth |
| 4 | cheek, chin | mouth ring, nose | few faces |
| 5 | jaw | cheek, chin | one loop under the chin and up the side |
| 6 | eye | **seed** | 10-point opening, extruded outwards |
| 7 | eye weld | eye, cheek, nose | only when both sides are closed |
| 8 | brow | eye, bridge | closes the loop over the nose |
| 9 | skull | brow, cheek | density drops |
| 10 | ear | skull | built apart, sewn on |
| 11 | throat | jaw, skull | ring shared with the neck: 9 edges per half against 8, one triangle at the nape |

| Id | Rule |
|---|---|
| F1 | Only mouth and eye may start alone; every other face shares an edge with a built face (`low_poly_head.py` stops) |
| F2 | Poles on cheekbone and temple, never on a mouth corner or an eyelid |
| F3 | Every volume has a ring that draws it. No ring, no volume |
| F4 | Add detail with loop cuts and insets: quads stay quads |
| F5 | A ring is placed as one curve, never vertex by vertex |
| F6 | Out of range in every race → fix `BASE` in `fit_low_poly.py`; in one race → fix `FACES` |

## 2. Tokens

| Token | Value |
|---|---|
| Eye line | half of the head, crown to chin |
| Ear | top between eye and brow; bottom at the base of the nose |
| Middle third / lower third | 0.65 to 1.00 |
| Eye spacing / eye width | 1.0 to 1.5 |
| Nose width / eye spacing | 1.15 |
| Nose width / length; projection / length | 0.85; 0.63 |
| Septum to lip | 105° |
| Mouth width / nose width | 1.5 |
| Upper lip / lower lip | 0.65 |
| Cupid's bow, peak to peak / mouth | 0.30 |
| Lip, hollow, chin | 129° male, 132° female |
| Face line against the line under the chin | 100° male, 97° female |
| Eye tilt, outer corner up | 5° male, 7° female |
| Ear width / length; lobe / length; lean | 0.48; 0.38 to 0.40; 15° |

Place with canons, judge with measurements: "three equal thirds" is false in 9 of 10 people.

## 3. Components

### Lips: border → volume → contact line
- Border: 7 points per half. The middle dips; the peak is beside it.
- Volume ring: low on the upper lip, high on the lower lip. Without it both lips make a V; too far from the line, the mouth looks open.
- Contact line: deepest and shared. The inner corner follows the border, not the skin.
- Groove under the nose < 1 mm. Hollow under the lower lip, or the lip looks painted on.

### Nose: bridge → tip ring → septum → wings → nostrils
- Bridge and side are different planes: one vertical cut per side.
- Tip in 3 heights, foremost point. The septum hangs lower than the wings. The wing ends in a crease.
- Nostril: 1 face, inset and pushed up; pull the inset away from the middle to keep the septum.
- The nose loops go down to the mouth, not out to the cheek.

### Cheek and jaw
- Smile loop: nostril → mouth → under the lip. Mask loop: brow → cheekbone → jaw → chin = turn from front plane to side plane.
- Slide the inner vertices on the skin until the faces are even. Long uneven faces draw a star.

### Chin and neck
- Rows: hollow → foremost point → lower front → underside → jaw line → plane under the jaw → throat ring.
- The jaw line always climbs, hard edge, up to the lobe of the ear (pieces.md P42). The plane under the jaw is almost level; spare loops end there.
- Throat ring lowest at the throat, climbs to the nape. Neck: 2 more rings, leaning forward.
- Take the 3 front throat vertices from the outer skin: inner rays stop in the mouth.

### Eye: socket (10) → fold → opening (10) → lid edge, inwards twice
- The ball is separate, round and rigid: scale it, never deform it.
- The upper lid covers the top of the iris.
- Stylised variant (rejected on the goblin, kept as an option): iris inset in 3 rings of 12 (1, 0.80, 0.42; pupil 2.6 mm deep), dark top and bright bottom, floating 3.4 mm highlight, dark limbus, upper lid edge black and lower dark red, lid gap 1.6 to 2.4 mm.

### Ear: rim → lip → groove → ridge → concha
- 5 rings × 10 stations: 0 helix root, 1 to 3 top, 4 back, 5 and 6 low back, 7 lobe, 8 lobe at the cheek, 9 tragus.
- Skull hole of 8 (3 front, 5 behind, under the ear); one quad becomes three behind.
- Tragus = station 9 of ring 3, pulled out. At 6 to 8 the rings lie flat.
- Pointed ear: same rings; rim vertex 3 **is** the tip.

### Hand
1. Wrist of 8 edges, in the hand's axes. Palm 8 → 10: the new edge leaves a square opening (thumb) and four columns (fingers).
2. Knuckle row, web row, then each finger: 4-side tube, one ring per joint, neighbours share the web edge, section centred on the flesh.
3. Thumb last; all its turn is at the root, thickness capped. On export, cut the root quad on its better diagonal.

Not made: teeth, mouth bag, beard. The mouth is closed.

## 4. Loop per part

name volumes → measure landmarks on the ruler → build → compare (`face_sheet.py`) → check (`face_rules.py`) → a defect that only the eye finds becomes a rule.

    python3 surface/make.py            # build, rules, mesh, silhouettes, pictures: 45 s
    python3 surface/make.py orc ids    # close-ups with vertex numbers
    python3 surface/make.py --accept   # approved: new baseline

- **Surface fit** (`surface_fit.py`; Hoppe, *Mesh Optimization*, 1993): moves vertices ≤ 7 mm so that faces, not vertices, lie on the skin. Hand-placed parts are locked. Only skin seen from outside counts.
- Silhouette similarity between races warns, it does not fail.
- No automatic remeshers: races must share one topology.

## 5. GNM Head: ruler and lender of expressions, not a style

Used in `pieces/head_bend.py`: 20 places that both heads have take each point of ours to that head, and the move of the expression comes back. The form of our faces comes from the orc and the goblin.

Statistical head from 3D scans (https://github.com/google/GNM, Apache 2.0): 253 identity and 383 expression sliders, `mean + Σ slider × basis`. Local copy in `work/gnm/`; study file: `archive/characters/gnm_study.py`.

| Ratio (240 generated heads) | Women | Men | Tiefling |
|---|---|---|---|
| eye width / face | 0.18 | 0.18 | 0.22 |
| eye opening / width | 0.28 | 0.27 | 0.46 |
| between eyes / face | 0.25 | 0.25 | 0.36 |
| nose width / face | 0.23 | 0.24 | 0.16 |
| mouth width / face | 0.35 | 0.36 | 0.28 |
| eyes to nose / eyes to chin | 0.42 | 0.42 | 0.47 |
| eyes to mouth / eyes to chin | 0.62 | 0.61 | 0.65 |

Reading: style lives in the widths; heights stay human. These ratios do not separate women from men.
Never use it to replace the ranges of `surface/face.toml`. The importer's optional skin texture is CC BY-NC-SA: not for a game.

## Sources

Order: https://jimovelmen.com/tech_resource/HeadStepby/cap56_3dface.pdf. Poles, ear: https://cada-edu.com/guides/face-topology-for-games-edge-loops-poles-and-low-poly-heads, https://vsquad.art/blog/modeling-guide-to-achieving-good-face-topology. Lips and nose: https://techshelps.github.io/3dsmax_t/WSf742dab041063133-62b9306f112a19e40dd-7fc9.htm (nose: `-7fca.htm`). Loops under the jaw: https://courses.cs.washington.edu/courses/cse458/25au/content/projects/project2. Ear anatomy: https://design.tutsplus.com/tutorials/how-to-draw-ears--cms-31011. Stylised eye: https://creativebloq.com/how-to/sculpt-convincing-eyes-in-zbrush, https://80.lv/articles/see-how-you-can-make-stylized-eyes-using-zbrush-in-this-tutorial, https://gamedeveloper.com/design/the-science-of-eyeballs-in-y2k.
Measurements (pmc.ncbi.nlm.nih.gov/articles/): thirds, eyes, nose PMC4369102; eyelids PMC10371930, PMC3730197, PMC3482776; nose PMC9449246; lips PMC10825920; ear PMC12148551, PMC12032520; chin PMC4598381.
