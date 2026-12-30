# Methods

Specification format. One file per domain, no history.

| File | Domain |
|---|---|
| [parts.md](parts.md) | **Start here:** order of the parts, approval, bend test |
| [chest.md](chest.md) | Measures of the rib cage |
| [neck.md](neck.md) | Measures and proposal for the neck, the next piece |
| [topology.md](topology.md) | Loop reduction, poles, triangles, density |
| [body.md](body.md) | Topology, proportions, leg, foot, pelvis, torso, arm |
| [face.md](face.md) | Head, face parts, hand |
| [races.md](races.md) | Races from the goblin, female orc, tiefling, modular cut |
| [gear.md](gear.md) | Accessories, cloth bones, export to Godot |

**Notation**

| Mark | Meaning |
|---|---|
| `P1`, `B1`, `F1`, `R1`, `G1` | Rule id. Cite it in code and in pull requests |
| **must** / **never** | Hard constraint. Breaking it makes the part invalid |
| [p] | Proposal: our value, no source |
| [O] | Style decision of the project |
| Port | Ring shared by two parts: same count, same positions |
| n-ring, n-pole | Closed loop of n vertices; vertex with n edges |
| Status | `approved`, `draft`, `rejected` |

**Writing a rule:** one constraint per line, with its value and unit, and the check that enforces it. If a defect passes the checks, add a rule.
