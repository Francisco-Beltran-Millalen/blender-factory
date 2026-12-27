extends GutTest

const NEAR := 0.01


func _clip(keys: Dictionary[float, Vector3], turns: Dictionary[float, float] = {}) -> Animation:
	var animation := Animation.new()
	var track := animation.add_track(Animation.TYPE_POSITION_3D)
	animation.track_set_path(track, RootMotionBody.ROOT_TRACK)
	for seconds: float in keys:
		animation.position_track_insert_key(track, seconds, keys[seconds])
	if not turns.is_empty():
		var rotation := animation.add_track(Animation.TYPE_ROTATION_3D)
		animation.track_set_path(rotation, RootMotionBody.ROOT_TRACK)
		for seconds: float in turns:
			animation.rotation_track_insert_key(rotation, seconds, Quaternion(Vector3.UP, turns[seconds]))
	animation.length = keys.keys().max()
	return animation


func test_a_steady_clip_travels_its_length_and_maps_distance_back_to_time() -> void:
	var path := ClipPath.measure(_clip({0.0: Vector3.ZERO, 1.0: Vector3(0, 0, 2)}), RootMotionBody.ROOT_TRACK, Basis.IDENTITY)
	assert_almost_eq(path.total(), 2.0, NEAR)
	assert_almost_eq(path.time_at(0.5), 0.25, NEAR)
	assert_almost_eq(path.traveled_at(0.25), 0.5, NEAR)
	assert_almost_eq(path.speed_at(0.5), 2.0, NEAR)


func test_height_does_not_count_as_travel() -> void:
	var path := ClipPath.measure(_clip({0.0: Vector3.ZERO, 1.0: Vector3(1, 3, 0)}), RootMotionBody.ROOT_TRACK, Basis.IDENTITY)
	assert_almost_eq(path.total(), 1.0, NEAR)


func test_a_clip_that_stops_early_reaches_its_full_distance_at_the_stop() -> void:
	var path := ClipPath.measure(_clip({0.0: Vector3.ZERO, 0.5: Vector3(1, 0, 0), 1.0: Vector3(1, 0, 0)}), RootMotionBody.ROOT_TRACK, Basis.IDENTITY)
	assert_almost_eq(path.time_at(path.total()), 0.5, NEAR)
	assert_almost_eq(path.speed_at(0.75), 0.0, NEAR)


func test_the_model_scale_scales_the_distance() -> void:
	var path := ClipPath.measure(_clip({0.0: Vector3.ZERO, 1.0: Vector3(1, 0, 0)}), RootMotionBody.ROOT_TRACK, Basis.from_scale(Vector3.ONE * 0.5))
	assert_almost_eq(path.total(), 0.5, NEAR)


func test_the_root_turn_accumulates_past_half_a_turn() -> void:
	var turns: Dictionary[float, float] = {0.0: 0.0, 0.5: PI / 2.0, 1.0: PI}
	var path := ClipPath.measure(_clip({0.0: Vector3.ZERO, 1.0: Vector3.ZERO}, turns), RootMotionBody.ROOT_TRACK, Basis.IDENTITY)
	assert_almost_eq(path.yaw_at(0.5), PI / 2.0, NEAR)
	assert_almost_eq(path.yaw_at(1.0), PI, NEAR)
