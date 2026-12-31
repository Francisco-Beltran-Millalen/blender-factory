# Topology

Where edges, poles and triangles go in a game mesh, and how to change the number of loops. Commands from `models/`.

A **loop** here is one column of faces: "3 to 1" is three edges on one border of the change and one on the other.

## 1. Patterns

![The patterns](../diagrams/reductions.svg)

Drawn and checked by `docs/diagrams/reductions.py`: faces, poles, border edges and where each loop ends.

| Change | Triangles | Poles | Use |
|---|---|---|---|
| 2 to 1 | 1 | one 5 | cheap game option |
| 3 to 1, 4 to 2, 5 to 3 | 0 | two 3, two 5 | the normal way: the outer loops turn back |
| 3 to 2 | 1 | one 5 | odd change, where a triangle may be |
| 3 to 2 | 0 | one 3, one 5 | odd change, when one loop can leave by a side |
| 1 to 3 to 1 | 0 | four 3, four 5 | more faces in one place only |

## 2. Rules

| Id | Rule | Reason | Check | Source |
|---|---|---|---|---|
| T1 | A change of loop count goes where the surface is flat, does not bend, or is little seen | A pole or triangle there neither creases nor shows | eye, sheet bent | [poles][tg-poles], [animation][tg-anim] |
| T2 | No change of count inside the bend of a joint. One exception: the hinge merge (`parts.md` P4, `body.md` B12), with its poles on the sides. "Never" otherwise is [p] | Poles are best kept away from what deforms; the sides of a hinge move least [p] | `parts/parts.py check` (loops, bend) | [Polycount Topology][pc-topo], [Limb Topology][pc-limb] |
| T3 | To lose two loops, turn them back: 3 to 1, 4 to 2, 5 to 3. All quads | The flow stays and the grid is barely bent | `reductions.py` for the pattern; eye on a mesh | [loop reduction][tg-red] |
| T4 | A patch of quads has an even number of border edges. So 2 to 1 and 3 to 2 need a triangle, or one loop more out of a side | 4 × quads = 2 × inner edges + border edges | `reductions.py` | counting |
| T5 | Round a closed tube, rings of n and m points join with quads only when n + m is even | The same count: a tube has no sides. 12 to 10 works, 12 to 9 needs an odd number of triangles | counting before modelling | counting |
| T6 | Triangles may be where the surface is flat, still or hidden, and where an approved joint plan has them (knee, elbow, armpit). Elsewhere quads | Low poly takes triangles if every edge has a reason; quads keep loops to select and weight | eye; `parts/parts.py sheet` | [Polycount Topology][pc-topo], [Polygon Count][pc-count] |
| T7 | N-gons: never ([p] as an absolute) | The engine cuts them as it likes; more points, less likely flat | `parts/parts.py check` warns; step checks (B6) | [Polygon Count][pc-count], [animation][tg-anim] |
| T8 | Look at which way a bent quad is cut; where it matters, cut it by hand before export | The two diagonals give a ridge or a valley | `parts/topology.py` (`warp`); eye, in the engine [p] | [Polygon Count][pc-count] |
| T9 | A pole goes on flat or little curved, little seen places; never on a corner or a crest | A pole pinches, most where the surface turns (as seen with subdivision) | eye | [poles][tg-poles], [Polycount Topology][pc-topo] |
| T10 | A pole has 3 or 5 edges. 6 only on the side of a knee or elbow, as in our approved plans, and between two toes or fingers that share a wall, where taking it away costs triangles in the ball of the foot or the knuckles [p]. **The source calls 6 or more bad practice, tolerable on flat places** | More edges, more pinching | `parts/topology.py` (`pole6`, `crotch`) | [poles][tg-poles] |
| T11 | Move a 3-pole and 5-pole pair together; a lone pole moves only by adding or removing edges | A pair moves without changing the number of edges around it | eye | [poles][tg-poles], Amaro's sheet in `references/topology/reduction/` |
| T12 | More faces where the surface curves or bends, fewer where it is straight and still | Polygons are spent on shape and motion | eye; `parts/parts.py` triangle counts | [Polycount Topology][pc-topo], [animation][tg-anim] |
| T13 | Inside one zone, neighbouring faces are of like size [p] | A jump in size shows in the shading and stretches unevenly [p] | `parts/topology.py` (`density`) | [p]; [animation][tg-anim] calls even density a virtue and varied density useful |
| T14 | Quads close to square, longer only along a straight, still stretch [p] | A long quad becomes two thin triangles (T18) | `parts/topology.py` (`aspect`) | [p] |
| T15 | Joint loops run round the axis the joint turns on, tilted as the crease is (`body.md` B11); knee and elbow by `parts.md` P4 and P5 | Faces stay flat when bent | `parts/parts.py check`, bend test | [animation][tg-anim] |
| T16 | Where it deforms, edges follow the muscles (`parts.md` P10), and the loops go on past the joint into the still surface around an insertion | Points move along the muscle; weights have room to fade | eye | [animation][tg-anim] |
| T17 | A polygon that changes neither the outline nor the bend goes (`body.md` B9) | The outline is what reads | sheet: straight views | [Polycount Topology][pc-topo] |
| T18 | No slivers: avoid long, thin and very small triangles; fewer far away (LOD) | The GPU shades blocks of 2 × 2 pixels; the smaller or thinner the triangle, the more is wasted | `parts/topology.py` (`sliver`) | [pixel costs][uao], [counting quads][hill] |
| T19 | No inner or never seen faces, doubled faces, T-vertices, gaps or floating points | They cost, and break shading and weights | `parts/parts.py check`: shared edges, empty and crossing faces; rest by eye | [Polycount Topology][pc-topo] |
| T20 | Count the cost in triangles and vertices, not faces | UV seams, hard edges and materials split vertices | `parts/measure.py` counts triangles | [Polygon Count][pc-count] |

## Sources

Pictures: `references/README.md`, Loop count and Legs.

[tg-red]: https://topologyguides.com/loop-reduction
[tg-poles]: https://topologyguides.com/manipulating-edge-poles
[tg-anim]: https://topologyguides.com/modeling-for-animation
[pc-topo]: http://wiki.polycount.com/wiki/Topology
[pc-limb]: http://wiki.polycount.com/wiki/Limb_Topology
[pc-count]: http://wiki.polycount.com/wiki/Polygon_Count
[uao]: https://unrealartoptimization.github.io/book/pipelines/pixel/
[hill]: https://blog.selfshadow.com/2012/11/12/counting-quads/

Links only, not read: the sites refused automated access.

- https://cgcookie.com/community/18712-optimal-edge-loop-reduction
- https://blender.stackexchange.com
