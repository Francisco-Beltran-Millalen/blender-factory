# Methods

Specification format. One file per domain, no history.

| File | Domain |
|---|---|
| [standard.md](standard.md) | **Contract of every piece:** terms, rules, file format, how to add one |
| [features.md](features.md) | Ears, horns, tusks, faces, hair, tails, feet and the other variants that make a race |
| [pieces.md](pieces.md) | Rules of the generic body pieces, by piece |
| [parts.md](parts.md) | Characters: order of the parts, approval, bend test |
| [chest.md](chest.md) | Measures of the rib cage |
| [neck.md](neck.md) | Measures of the neck |
| [topology.md](topology.md) | Loop reduction, poles, triangles, density |
| [body.md](body.md) | Topology, proportions, leg, foot, pelvis, torso, arm |
| [face.md](face.md) | Head, face parts, hand |
| [races.md](races.md) | Races from the goblin, female orc, tiefling, modular cut |
| [gear.md](gear.md) | Accessories, cloth bones, export to Godot |

**Notation**

| Mark | Meaning |
|---|---|
| `S1`, `P1`, `B1`, `F1`, `R1`, `G1`, `T1` | Rule id. Cite it in code and in pull requests. `animation/PLAYBOOK.md` has its own `P` and `G` ids: name the file when both could be meant |
| **must** / **never** | Hard constraint. Breaking it makes the part invalid |
| [p] | Proposal: our value, no source |
| [O] | Style decision of the project |
| Port | Ring shared by two parts: same count, same positions. In a piece: an open ring that another piece is joined to ([standard.md](standard.md)) |
| n-ring, n-pole | Closed loop of n vertices; vertex with n edges |
| Status | `approved`, `draft`, `rejected` |

**Writing a rule:** one constraint per line, with its value and unit, and the check that enforces it. If a defect passes the checks, add a rule.
