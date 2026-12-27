extends GutTest

const GAIT_TABLE := "res://laboratorio/goblin/goblin_locomotion.json"


func _sequences() -> Array[ClipSequence]:
	return ClipSequence.for_gaits(GaitClips.from_json(GAIT_TABLE))


func _named(label: String) -> ClipSequence:
	for sequence in _sequences():
		if sequence.name == label:
			return sequence
	return null


func test_a_start_runs_into_the_loop_and_ends_in_the_stop_of_the_foot_that_just_planted() -> void:
	var clips: Array[StringName] = []
	for segment in _named("run: start, loop, run-stop").segments:
		clips.append(segment.clip)
	assert_eq(clips, [&"run-start", &"run", &"run-stop"] as Array[StringName])


func test_the_loop_after_a_pivot_starts_where_the_pivot_hands_over() -> void:
	var clips := GaitClips.from_json(GAIT_TABLE)
	var after: ClipSequence.Segment = _named("jog: loop, pivot, loop").segments[2]
	assert_almost_eq(after.from_seconds, clips.exit_seconds(&"jog", &"jog-pivot"), 0.0001)


func test_only_gaits_with_a_pivot_get_a_pivot_sequence() -> void:
	assert_null(_named("walk: loop, pivot, loop"))


func test_a_segment_cut_short_lasts_until_its_end() -> void:
	assert_almost_eq(ClipSequence.Segment.new(&"2h-swing-right", 0.0, 1, 0.15).duration(0.22), 0.15, 0.0001)


func test_a_looping_segment_lasts_its_plays_and_a_single_one_what_is_left_of_it() -> void:
	assert_almost_eq(ClipSequence.Segment.new(&"jog", 0.2, 2).duration(0.5), 1.0, 0.0001)
	assert_almost_eq(ClipSequence.Segment.new(&"jog-stop", 0.2, 1).duration(0.5), 0.3, 0.0001)
