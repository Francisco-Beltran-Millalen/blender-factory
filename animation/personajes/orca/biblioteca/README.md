# Female orc animation library

64 skeleton-only humanoid clips in 2 categories, for prototypes and retargeting. CC0.

Open `index.html` in a browser to see every clip moving, filter and search.

| Category | Clips | What it has |
|---|---|---|
| [`jump/`](jump) | 39 | Jumps in eight directions, standing, jogging and running. The height is not in the bones: see `jump_height_m`. |
| [`locomotion/`](locomotion) | 25 | Idle, and walk, jog and run in eight directions, always facing forward. Feminine bearing: the hips lead. |

## Use

- **All the clips of a category at once**: `<category>/<category>.glb`. In Godot, set it to import as *Animation Library*.
- **One clip**: `<category>/glb/`, `fbx/` or `bvh/`. Each category folder can be shared by itself.
- **Retargeting**: bone names follow Godot's `SkeletonProfileHumanoid`; Unity's Humanoid maps them too.

## Conventions

- 60 fps, metres. In glTF the character faces +Z.
- `-loop`: the clip cycles and its last frame equals the first, except where `issues` has `loop_seam`. Godot removes the suffix and turns the loop on.
- `-r`: same direction, taking off from the other foot.
- `Weapon`, only in categories with `weapon_bone`: the sword, child of `RightHand`. It stretches, turns or flies on its own; attach the mesh to it.
- `Root` carries the travel when `root_motion` is true; `Hips` hangs from it.
- `jump_height_m`: the bones do not rise with the jump, so the game must lift the character: a parabola of that height between the
  `takeoff` and `land` markers.

## `manifest.json`

One entry per clip: `category`, `group`, `description`, `frames`, `seconds`, `loop`, `mirror_of`, `root_motion`, `travel_m`,
`turn_degrees`, `speed_m_s` (loops that travel), `markers` (frame numbers), `obstacles`, `origin`, `issues` and `files`.

`issues` counts what the workshop's body check found: `joint_range`, `speed`, `strike_order`; `loop_seam` is the jump, in degrees. A clip with issues plays fine in
a prototype, but is worth tuning before showing it. 40 of 64 clips have none.

## Sources and licenses

- `workshop` (64 clips): Generated or keyed in this workshop. CC0 1.0.
- `ual` (0 clips): Retargeted from Quaternius' Universal Animation Library (1 and 2), CC0 1.0.
- `workshop+ual` (0 clips): Generated in this workshop around a section taken from the Universal Animation Library, CC0 1.0.
- Some timings and angles of the gait clips were measured on third-party reference animations. No keyframe of
  those files is included.
