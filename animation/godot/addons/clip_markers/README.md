# clip_markers

glTF carries no animation markers. The workshop's exporter writes them beside the glb, in
`<name>_markers.json`:

```json
{"fps": 60, "clips": {"2h-swing-right": {"windup": 0, "release": 23, "recover": 37}}}
```

Frames count from the clip's first frame. This import script adds each one to its `Animation` as a
Godot marker, so the editor's animation panel shows the phases and
`AnimationPlayer.play_section_with_markers` can play one of them.

## Use

Select the glb in the FileSystem dock, open the Import dock, set **Import Script** to
`res://addons/clip_markers/clip_markers_import.gd` and press **Reimport**. The setting is kept in
the glb's `.import` file.

The exporter copies this folder into the `addons/` of every Godot project it exports to, so the
workshop's copy is the only one to edit.

## Clip names

Sword clips follow one grammar, `2h-<action>[-<direction>][-<part>][-loop]`: an attack or a block
is one clip with a marker per phase (`windup`, `release`, `recover`), its hold is the looping
`<action>-hold-loop`, a chain is `<attack>-chain-<direction>` and a bounce `<attack>-bounce`. The
workshop's `generador/espada_2h_nombres.py` is the source of the grammar.
