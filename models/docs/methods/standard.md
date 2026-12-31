# Standard of a piece

What every piece of `pieces/` obeys, so that any person or any AI can make, replace or combine one without reading the code of the others.
Checked by `python3 pieces/pieces.py check`. A rule without a check is marked [eye].

## 1. Terms

| Term | Meaning |
|---|---|
| Piece | One region of the body as a mesh: `pelvis`, `belly`, `chest`, `head`, `leg`, `arm`, `foot`, `hand` |
| Sex | `male` or `female`. Same ports and lines, and the same faces outside the zones that the piece declares as `own` of one sex |
| Port | An open ring that another piece is joined to. Its count of points is fixed |
| Zone | Name of the region of a face, for materials, weights and checks |
| Landmark | A named place on the body (`chin`, `eye inside`), on the finished form |
| Feature | A piece that comes in variants and goes on a port: ear, nose, mouth, eyes, hair, hand, foot, tail, tusk |

## 2. Rules

| Id | Rule | Check |
|---|---|---|
| S1 | One entry per piece in `pieces/pieces.toml`: what makes it, what it is joined to, its ports, its budget of quads and its tests. Nothing else lists the pieces | `check` |
| S2 | One command for all: `python3 pieces/pieces.py list / build / check / show`. Never a script that has to be known by heart. Rare jobs of one piece: `job <module> <name>` | `check` |
| S3 | One file format, section 3, for every piece | `check` |
| S4 | Space: heights of the body (1 = floor to crown), front is -y, up is +z, the left half (+x). Points on the middle line have x = 0 exactly. A piece that is fitted apart (`space = "own"` in `pieces.toml`: foot) has its own length as 1 and is put on the body where its port goes | `check` |
| S5 | Only quads. No edge with more than two faces, no loose point, no two faces on the same points, normals out. No pole of more than five, except the zones in `poles_of_six` of `pieces.toml` (between two toes or fingers, P14 and P41) | `check` |
| S6 | Every open edge belongs to a port or lies on the middle line | `check` |
| S7 | Both sexes have the same faces and zones, counting only the piece itself and not what is below it. The one difference allowed is a zone declared `own` (the breast, P27) | `check` |
| S8 | The same input gives the same output, to 1e-6. No clock, no random number without a seed | `check` |
| S9 | Numbers that somebody may want to change live in a `.toml`, with a comment that says what they do. Code has no measure of a body | [eye] |
| S10 | A piece bends in its test poses with no quad folded over 90 degrees. A piece without poses says why in `pieces.toml` | `check` |
| S11 | A piece never reads or writes a `.blend` of a character, except the command that says so | [eye] |
| S12 | Third-party meshes are read from `work/` and never copied to git; when they are missing the message says which one, and where to get it | `check` |

## 3. File of a piece

JSON, written by `build`. Lists are indexed by point or by face.

| Key | Content |
|---|---|
| `piece`, `sex`, `standard` | Name, `male` or `female`, and the version of this format: 1 |
| `points` | `[x, y, z]` per point |
| `faces` | four numbers of points per face, counter-clockwise from outside |
| `zone` | one name per face |
| `ports` | name: points in order round the ring; a half ring goes from front to back |
| `lines` | name: points of a line that matters (`brow`, `upper lip`) |
| `landmarks` | name: `[x, y, z]` |
| `includes` | the pieces below it that are already joined in the file, with the number of their first point. The piece's own points come first |

Next to it, `<piece>_<sex>.poses.json`: name of the pose: `points`, in the same order.

Keys of an entry in `pieces.toml`:

| Key | Content |
|---|---|
| `module`, `joined`, `ports`, `quads`, `sexes`, `tests` | code, neighbours, points per ring, budget of the whole body, sexes, poses that must exist |
| `no_poses` | why there is no pose |
| `stretch` | longest an edge may get in a pose, over its length |
| `level` | density of the plan that is used |
| `space`, `show` | `"own"`: fitted apart (S4); how to stand it up for the picture |
| `own`, `poles_of_six` | zones of one sex (S7); zones where a pole of six is right (S5) |
| `accept` | a known defect, the exact text of `check`, with the reason. Only the user adds one |
| `[vendor.*]` | third-party files, and where to get them (S12) |

## 4. A new piece or a new form

1. References first, in `references/`, with their line in the index. Never a shape from memory.
2. Measure them: landmarks, sections, count of loops.
3. Take the flow from a professional mesh and lower its count (P30). Never draw a new grid over a shape. Where a plain grid is the flow of the reference (belly, P24), its rows and columns are measured there.
4. Entry in `pieces.toml`, `build`, `check`.
5. `show` beside the reference, both sexes, flat and smooth. The user approves; only then the next one.
