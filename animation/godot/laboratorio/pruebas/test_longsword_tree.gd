extends GutTest

const FRAME := 1.0 / 60.0
const LAST_FRAME := 400
const SEAM_M := 0.05
const TRAVEL_M := 0.03
const BONES: Array[String] = ["Hips", "Chest", "Head", "LeftFoot", "RightFoot"]

var fighter: LongswordFighter


func before_each() -> void:
	if LongswordFighter.problem() != "":
		return
	fighter = LongswordFighter.new()
	add_child_autofree(fighter)
	fighter.set_physics_process(false)


func test_each_attack_is_three_states_and_ends_in_its_guard() -> void:
	if _missing():
		return
	for move in fighter.moves.names():
		_take(fighter.moves.starts[move])
		fighter.attack(move)
		var seen := _run()
		assert_eq(seen, [move + "-telegraph", move + "-strike", move + "-recovery", "guard-" + fighter.moves.ends[move]] as Array[String], move)


func test_the_body_travels_what_the_clips_say() -> void:
	if _missing():
		return
	for move in fighter.moves.names():
		var expected := 0.0
		for piece: String in ["-telegraph", "-strike", "-recovery"]:
			expected += _root_travel(fighter.player.get_animation(LongswordMoves.clip(move + piece)))
		_take(fighter.moves.starts[move])
		var from := fighter.global_position
		fighter.attack(move)
		_run()
		assert_almost_eq((fighter.global_position - from).z, expected, TRAVEL_M, move)


func test_no_bone_jumps_when_the_state_changes() -> void:
	if _missing():
		return
	for move in fighter.moves.names():
		_take(fighter.moves.starts[move])
		fighter.attack(move)
		var before := _places()
		var last_step: Array[Vector3] = []
		for frame in LAST_FRAME:
			var state := fighter.state()
			fighter.step(FRAME)
			var now := _places()
			var moved: Array[Vector3] = []
			for index in now.size():
				moved.append(now[index] - before[index])
			if state != fighter.state() and not last_step.is_empty():
				for index in moved.size():
					assert_lt(moved[index].distance_to(last_step[index]), SEAM_M, "%s into %s: %s" % [state, fighter.state(), BONES[index]])
			last_step = moved
			before = now
			if String(fighter.state()).trim_prefix("guard-") in fighter.moves.guards and frame > 10:
				break


func test_an_attack_asked_during_another_skips_the_rest_of_its_recovery() -> void:
	if _missing():
		return
	_take("right")
	fighter.attack("slash-right")
	fighter.step(FRAME)
	fighter.attack("slash-left")
	var seen := _run()
	assert_eq(seen.slice(0, 7), ["slash-right-telegraph", "slash-right-strike", "slash-right-recovery", "slash-left-telegraph", "slash-left-strike", "slash-left-recovery", "guard-right"] as Array[String])


func test_every_guard_reaches_the_others() -> void:
	if _missing():
		return
	for from in fighter.moves.guards:
		for to in fighter.moves.guards:
			if from != to:
				_take(from)
				fighter.guard(to)
				assert_eq(_run(), ["guard-%s-to-%s" % [from, to], "guard-" + to] as Array[String])


func _missing() -> bool:
	if LongswordFighter.problem() != "":
		pending(LongswordFighter.problem())
		return true
	return false


func _take(guard: String) -> void:
	var playback: AnimationNodeStateMachinePlayback = fighter.tree.get(LongswordTree.PLAYBACK)
	playback.start(LongswordMoves.guard_state(guard))
	fighter.step(FRAME)


func _run() -> Array[String]:
	var seen: Array[String] = []
	for frame in LAST_FRAME:
		fighter.step(FRAME)
		var now := String(fighter.state())
		if seen.is_empty() or seen[-1] != now:
			seen.append(now)
		if now.trim_prefix("guard-") in fighter.moves.guards and seen.size() > 1:
			break
	return seen


func _places() -> Array[Vector3]:
	var found: Array[Vector3] = []
	for bone in BONES:
		found.append(fighter.skeleton.global_transform * fighter.skeleton.get_bone_global_pose(fighter.skeleton.find_bone(bone)).origin)
	return found


func _root_travel(animation: Animation) -> float:
	for track in animation.get_track_count():
		if animation.track_get_type(track) == Animation.TYPE_POSITION_3D and String(animation.track_get_path(track)).ends_with(":Root"):
			return animation.position_track_interpolate(track, animation.length).z - animation.position_track_interpolate(track, 0.0).z
	return 0.0
