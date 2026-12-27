extends GutTest

const VIEWER := "res://laboratorio/barbarian_viewer.tscn"
const NEAR_M := 0.35


func test_every_entry_finds_its_category() -> void:
	assert_eq(BarbarianCategory.of("longsword/guard-pass-right"), BarbarianCategory.FOOTWORK)
	assert_eq(BarbarianCategory.of("footwork: right, left"), BarbarianCategory.FOOTWORK)
	assert_eq(BarbarianCategory.of("longsword/rise-left-lead-right"), BarbarianCategory.STRIKES)
	assert_eq(BarbarianCategory.of("longsword/block-up-hold"), BarbarianCategory.DEFENCE)
	assert_eq(BarbarianCategory.of("jog-back"), BarbarianCategory.LOCOMOTION)
	assert_eq(BarbarianCategory.of("extra/getup-front"), BarbarianCategory.OTHER)


func test_each_step_starts_on_the_foot_the_last_one_left_ahead() -> void:
	for title: String in LongswordSequences.STEPS:
		var clips: Array = LongswordSequences.STEPS[title]
		for index in range(1, clips.size()):
			var before: String = clips[index - 1]
			var lead := LongswordSequences.starts_right(before)
			if before.begins_with("guard-pass") or before.begins_with("guard-switch"):
				lead = not lead
			elif not before.begins_with("guard"):
				lead = before == "slash-right"
			var next: String = clips[index]
			assert_eq(LongswordSequences.starts_right(next), lead, "%s: %s after %s" % [title, next, before])


func test_the_switch_goes_round_every_scene() -> void:
	var path := CharacterSwitch.PATHS[0]
	for step in CharacterSwitch.PATHS.size():
		assert_true(ResourceLoader.exists(path), path)
		path = CharacterSwitch.after(path)
	assert_eq(path, CharacterSwitch.PATHS[0])


func test_the_viewer_plays_every_sequence_and_keeps_its_ghosts_close() -> void:
	var assets := ProjectSettings.globalize_path("res://").path_join("../../../combat-godot/assets").simplify_path()
	if BarbarianModel.problem(assets) != "":
		pending(BarbarianModel.problem(assets))
		return
	var viewer: BarbarianViewer = (load(VIEWER) as PackedScene).instantiate()
	add_child_autofree(viewer)
	assert_eq(viewer.all_sequences.size(), LongswordSequences.STEPS.size() + LongswordSequences.CHAINS.size())
	viewer.show_category(BarbarianCategory.FOOTWORK)
	viewer.ghosts.toggle()
	viewer.play(0)
	viewer.scrub(0.7)
	viewer.advance(0.0)
	viewer.ghosts.show_pose(viewer.current_clip(), viewer.player.current_animation_position, viewer.model.global_transform)
	var body := _hips(viewer.model)
	for ghost in viewer.ghosts.get_children():
		assert_lt(body.distance_to(_hips(ghost)), NEAR_M)


func _hips(node: Node) -> Vector3:
	var skeleton := BarbarianModel.skeleton_of(node)
	return skeleton.global_transform * skeleton.get_bone_global_pose(skeleton.find_bone("Hips")).origin
