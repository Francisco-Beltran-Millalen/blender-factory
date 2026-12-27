# Gear, cloth and export

Status: draft. Any accessory on any upright two-legged model.

## 1. Data model

| File | Holds |
|---|---|
| `accessories.toml` | recipes in body coordinates, outfits, `[cloth]` tuning |
| `bodies.toml` | models: file, limb of each part, joints |
| `research/prototypes/accessories.py` | engine: cut, offset, repair, check, draw |

    A="blender -b --factory-startup --python research/prototypes/accessories.py --"   # from models/
    $A races                       # dress every race, 10 s
    $A goblin-v14 wizard           # one outfit, or pieces: hood,belt,axe
    $A races rig                   # skeleton, weights, cloth chains, glb: 14 s
    python3 research/prototypes/accessories_all.py    # every accessory on every model, checks only, 5 s

Output: `work/proto/dressed_<model>.blend`, `dr_<model>_*.png`. The model's file is read-only.

## 2. Recipe

| Key | Meaning |
|---|---|
| `on` | skin covered: limb and range, e.g. arm 1.25 to 1.85 = anybody's forearm |
| `off` | distance to the skin, mm. Also the layer order |
| `hem`, `cuff`, `points`, `skirt`, `hang` | edge finish |
| `color` | flat colour |

Held things: list of rings along an axis, origin in the grip, +Y to the tip, `edge` = cutting part.
New model: joints (hip, knee, ankle, shoulder, elbow, wrist, neck, head) and part mapping by `groups`, `attribute` or `nearest`. It must stand upright, face -Y and be symmetric.

## 3. Rules

| Id | Rule |
|---|---|
| G1 | Address skin by limb and position along it, never by vertex |
| G2 | Cut where the recipe says; a cut close to a ring uses the ring |
| G3 | Offsets shrink in proportion where room is short, so the layer order holds |
| G4 | Remove hidden skin from the dressed character |
| G5 | Clothes copy the weights of the skin they were cut from; rigid things use one weight |
| G6 | Everything that hangs shares one set of chains. Skirt: 8 chains of 2 bones, 3 below the knee. Hair: 5 chains |
| G7 | Spring first, then the leg: `skirt_follow.gd` opens each chain at least as much as the leg needs |
| G8 | Springs sway with the pose, not with world travel |
| G9 | The skirt closes slower than it opens (`fall_speed`) |
| G10 | The exported skeleton uses Godot's names. Rigify is for hand animation and is never exported |

**Checks:** no folded quad, no 3-face edge, no centre gap, no skin through cloth, no cloth beyond its offset, no layer crossing, legs inside skirts, hair over clothes.

## 4. Runtime cloth

Spring bones (`SpringBoneSimulator3D`), not `SoftBody3D` (rubbery on low poly, costly) nor a baked simulation (does not react).

| Leg outside the skirt | No springs | Springs and follow |
|---|---|---|
| tunic, walk | 9 to 12 % | 0.1 % |
| tunic, run | 18 to 23 % | 2.6 to 3.6 % |
| robe, run | not measured | 3.1 to 4.7 % |

Limit 5 %. Tune in `[cloth]`, or in the nodes `SkirtSprings`, `SkirtFollow`, `HairSprings`.

    godot --headless --path godot --import      # the add-on places the springs
    godot --path godot                          # keys 1 to 8 change the clip
    godot --headless --fixed-fps 60 --path godot -s test/record_cloth.gd -- <folder> human    # then cloth_check.py
    blender -b --factory-startup --python research/prototypes/rigify.py -- human              # Rigify control rig

**Use in a game:** copy `godot/addons/cloth_springs`, enable it, copy `<name>.glb` with its `<name>_cloth.json`, import.

## 5. Limits

- Two-legged, symmetric bodies. No tail, wings, cape, backpack, quiver or shield.
- The robe shows the calf at full back stretch. Held things and arms can cross the skirt.
- Held things scale with the wearer's height, not with the hand. No finger bones here.
- Automatic weights, no correctives at shoulder and hip.
- Cape prototype: `research/prototypes/cape.py` (baked Blender cloth, to look at only).

Sources: https://polycount.com/discussion/201547/using-shape-keys-in-a-modular-character-setup-to-handle-different-body-types, https://forums.unrealengine.com/t/best-workflow-for-a-clothing-swap-system-in-ue5-blender-auto-rig-pro/2763194.
