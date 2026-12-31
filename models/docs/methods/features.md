# Features

Parts that come in variants and make a race: ears, horns, tusks, tails, hair, noses, mouths, eyes, hands, feet. They go on the pieces of [standard.md](standard.md).
Command: `python3 features/features.py list | build | check | show <kind> [variant]`. Several on one head: `check set` and `show set [name]`, from `features/sets/<name>.toml` (`sexes`, `colour` of hair and beard if not that of the variant, and one variant per kind under `[features]`). Checked rules are run by `check`; [eye] is judged in the picture of `show`.

## 1. The three ways to attach

| `attach` | How | For |
|---|---|---|
| `port` | Its root ring takes the place of the faces of a zone of the body and is welded to the ring round them: same number of points, same places | ear, hand, foot |
| `seat` | A mesh of its own whose root goes under the skin. Not welded: it may be swapped, and it moves with one bone or a few | horn, tusk, tail, hair |
| `shape` | No new faces: points of the head move, and the skin follows | nose, mouth, eyes |

A kind sits on the head unless its `.toml` says `host = "body"`; a set is built on the body when one of its features needs it. A port takes the place of a `zone`, or of a whole piece: `replaces = "foot"`. `line` in the file of a feature is its centre line, for the bones of a rig.

## 2. Rules

| Id | Rule | Check |
|---|---|---|
| V1 | One file per kind, `features/<kind>.toml`: how it attaches, its budget and its variants. One module per kind, `features/<kind>.py`, with `build(variant, host)`. A variant is numbers in the `.toml`, never code of its own | `check` |
| V2 | A variant fits both sexes with no edit: sizes are over the head or the ring it sits on, never metres | `check` |
| V3 | `port`: the root ring is the ring of the body, point on point. `seat`: every point of the open edge of the root lies under the skin | `check` |
| V4 | Quads. Triangles only in the zone `tip` | `check` |
| V5 | No edge with more than two faces, no loose point, no quad folded over 90 degrees, no face through another whichever way the quads are cut, faces out: along a port they run against the faces of the body beside them. A module may add rules of its own with `rules(feature, variant, host)`. Cards of hair (`cards = true`) may have open edges | `check` |
| V6 | The number of triangles of the whole feature, both sides, is under `triangles` of its kind | `check` |
| V7 | The same input gives the same output | `check` |
| V10 | `shape`: same points and faces as the head, only moved (`reshaped(host, points)`). Nothing moves from the throat down, the middle line stays on the middle, no new fold or crossing | `check` |
| V11 | In a set the shapes go first and the rest is built on the head they leave (`Host.moved`). No feature goes through another; cards of hair may | `check set` |
| V8 | The form is read as a silhouette first: big, simple, slightly too large; thick where it begins, few planes, one clear bend. In the line of Warcraft and Dota 2 | [eye] |
| V9 | Every kind names its references, with what was measured on them, in the comment at the top of its `.toml` | [eye] |

## 3. Per kind

Sizes are over the height of the head, crown to chin, unless said otherwise.

### Ears (`ear`, port of 10)

| Id | Rule | Check |
|---|---|---|
| E1 | Pointed ears share one topology: the ten points of the port are stations; rings stalk, back edge, rim, lip, groove, ridge, bowl; a cap of four quads | V3, V5 |
| E2 | The human ear is a real one with strips closed (pieces.md P30); a band of quads takes its 14 sides down to the 10 of the port. Drawn from numbers it did not read as an ear | `features/ear_human.py` |
| E3 | A thick rim all round but on the cheek, one hollow that catches shadow, small forms only near the root | [eye] |
| E4 | The race is in the outline: elf narrow, up and back; troll a broad leaf; goblin very big, wide at the base; orc short, thick, upright | [eye] |

### Horns and tusks (`horn`, `tusk`, seats)

| Id | Rule | Check |
|---|---|---|
| H1 | A tube that follows a list of directions [out, back, up]. The root is a landmark, or two angles seen from inside the skull | `horn.py` |
| H2 | Root 0.3 to 0.45 of the head, thick for long and thin fast at the end; never a plain cone | [eye] |
| H3 | It leaves the skin square, then bends into its path; past the root its axis stays `clear` radii off the skin | V5, [eye] |
| H4 | 6 or 7 sides; the rings go where the line bends | V6 |
| H5 | A tusk comes out behind the lower lip, `at` of the way to the corner of the mouth. The root must be hidden by the lip | [eye] |

### Nose, mouth, eyes (`nose`, `mouth`, `eyes`, shapes)

| Id | Rule | Check |
|---|---|---|
| A1 | A shape is handles on points of the head; the rest follows over the edges of the mesh, not through space, so it lands the same after another shape | `shape.py` |
| A2 | Noses move by landmarks and the points round the wing; the rim of the nostril widens with the wing | `nose.py`, V5 |
| A3 | The race of a nose reads from the side: goblin long and hooked, troll long, broad and hanging, orc short and flat, snout with a flat end | [eye] |
| A4 | The width of a mouth is a stretch that never passes itself; both lips move alike, so it stays shut | `mouth.py`, V5 |
| A5 | The race of a mouth is in the jaw: orc wide with a heavy lower lip ahead, goblin wide and thin with a small chin, troll long, brute square, fine narrow | [eye] |
| A6 | The opening of the eye and its lids move as one affine map, so lids never cross | `eyes.py`, V5 |
| A7 | Brows never rise towards the middle: `frown` and `lift` are never negative. A brow that does looks sad | `eyes.py` |

### Tails (`tail`, a seat on the body)

| Id | Rule | Check |
|---|---|---|
| T1 | The two rings of the root lie under the skin; past it nothing enters the body or goes under the floor | `tail.py` |
| T2 | At least 10 segments on the centre line, the longest at most 1.15 of the shortest: 6 to 10 bones bend it. The first step moves with the hips | `tail.py` |
| T3 | The root is at the sacrum above the cleft, thick, spread on the skin, and leaves along the line of the spine | [eye] |
| T4 | The race is in the outline: demon with a spade, lizard thick, lion with a tuft, draenei short and thick, rat ringed | [eye] |

### Feet (`hoof`, `claw`, port `ankle`, in place of the foot)

| Id | Rule | Check |
|---|---|---|
| F1 | Nothing under the floor; the sole lies flat on it with 8 points or more | `hoof.py` |
| F2 | The two feet do not go through each other, and neighbour faces look to the same side | `hoof.py` |
| F3 | A cloven hoof has two claws and a cleft that shows from the front; hair hangs over it | [eye] |
| F4 | Wider than the shank and a bit too large; toes apart down to the web, each with a claw | [eye] |

### Hair and beards (`hair`, `beard`, seats of cards)

Hair cards: strips of polygons with a picture of locks that has holes, layered over a cap on the skull.

| Id | Rule | Check |
|---|---|---|
| C1 | A cap cast on the skull lies under the cards and ends at the hairline of the `.toml`. No skin shows through from above | [eye] |
| C2 | A card is 2 quads across with its middle raised; the picture runs from root (top) to tip | [eye] |
| C3 | Layers from the inside out: under (wide, dense, low), mass, sides, top (narrower, lifted), locks at the face, strays | [eye] |
| C4 | A variant is bands of guides: root, place where the hair leaves the skull, free length. Places in degrees, lengths over the head | V1, V2 |
| C5 | A card leaves the body a whole row at a time; moved point by point its quads fold | V5 |
| C6 | Hair that stands (mohawk, tail at a knot) has root and leaving at the same place | [eye] |
| C7 | The normals are 80 % those of a smooth body inside the hair and 20 % those of the card, and go with the mesh to the game. With the normals of the faces the hair looks like a mosaic | `normals` in the file |
| C9 | Hair that is pulled is one combed sheet from the hairline into the knot (`knot` of the cap), not cards: cards make a roll over the forehead. A crest is closed and solid (`fin`), a plait or a rope is a `tube`, a tail is a `bundle`; `ties` hold them | [eye] |
| C10 | Big solid locks with broad points; thin tips and see-through ends look poor from afar | [eye] |
| C8 | The picture is painted by `hair_strands.py`: strips from full to single hairs, dark root, band of shine, colour carried under the clear pixels | [eye] |

In Godot (not tried yet): alpha scissor near 0.4, both sides drawn, alpha antialiasing with MSAA, roughness near 0.7. To test: whether the back faces keep these normals.
