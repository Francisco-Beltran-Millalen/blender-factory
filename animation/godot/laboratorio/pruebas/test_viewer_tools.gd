extends GutTest

const NEAR := 0.0001
const LENGTHS: Array[float] = [0.5, 1.0, 0.25]


func _lengths() -> PackedFloat32Array:
	return PackedFloat32Array(LENGTHS)


func test_the_timeline_finds_the_segment_and_its_start_for_any_second() -> void:
	var lengths := _lengths()
	assert_almost_eq(ViewerTimeline.total_of(lengths), 1.75, NEAR)
	assert_almost_eq(ViewerTimeline.start_of(lengths, 2), 1.5, NEAR)
	assert_eq(ViewerTimeline.segment_at(lengths, 0.0), 0)
	assert_eq(ViewerTimeline.segment_at(lengths, 0.5), 1)
	assert_eq(ViewerTimeline.segment_at(lengths, 1.6), 2)
	assert_eq(ViewerTimeline.segment_at(lengths, 9.0), 2)


func test_the_timeline_keeps_each_foots_contact_at_the_frame_it_happened() -> void:
	var timeline: ViewerTimeline = autofree(ViewerTimeline.new())
	timeline.lay_out(PackedStringArray(["a", "b", "c"]), _lengths())
	timeline.show_time(0.5)
	timeline.record(0, ViewerTimeline.Contact.DOWN)
	timeline.record(1, ViewerTimeline.Contact.SCUFF)
	assert_eq(timeline.contact_at(0, 30), ViewerTimeline.Contact.DOWN)
	assert_eq(timeline.contact_at(1, 30), ViewerTimeline.Contact.SCUFF)
	assert_eq(timeline.contact_at(0, 31), ViewerTimeline.Contact.UNKNOWN)
	timeline.clear_contacts()
	assert_eq(timeline.contact_at(0, 30), ViewerTimeline.Contact.UNKNOWN)


func test_a_planted_foot_takes_its_colour_and_the_rest_the_contacts() -> void:
	assert_eq(ViewerTimeline.color_of(ViewerTimeline.Contact.DOWN, 1), ViewerTimeline.FOOT_COLORS[1])
	assert_eq(ViewerTimeline.color_of(ViewerTimeline.Contact.SCUFF, 0), ViewerTimeline.SCUFF_COLOR)
	assert_eq(ViewerTimeline.color_of(ViewerTimeline.Contact.AIR, 0), ViewerTimeline.AIR_COLOR)


func test_single_clips_and_composed_sequences_are_the_two_kinds() -> void:
	assert_eq(ClipCategory.other_kind(ClipCategory.SINGLE), ClipCategory.COMPOSED)
	assert_eq(ClipCategory.other_kind(ClipCategory.COMPOSED), ClipCategory.SINGLE)


func test_the_pad_maps_its_corners_and_centre_to_the_blend_space() -> void:
	assert_eq(BlendPad.to_blend(Vector2.ZERO), Vector2(-1.0, 1.0))
	assert_eq(BlendPad.to_blend(Vector2(BlendPad.SIDE, BlendPad.SIDE)), Vector2(1.0, -1.0))
	assert_eq(BlendPad.to_blend(Vector2(BlendPad.SIDE, BlendPad.SIDE) / 2.0), Vector2.ZERO)
	for blend: Vector2 in [Vector2(0.3, -0.7), Vector2(-1.0, 1.0), Vector2.ZERO]:
		assert_almost_eq(BlendPad.to_blend(BlendPad.to_pad(blend)).distance_to(blend), 0.0, NEAR, str(blend))


func test_the_blend_space_has_every_gait_and_diagonal_the_goblin_has() -> void:
	var names := PackedStringArray(["jog", "jog-back", "strafe-left", "jog-forward-left", "walk"])
	var points := BlendPreview.present(names)
	assert_eq(points.keys(), [&"jog", &"jog-back", &"strafe-left", &"jog-forward-left"])
	assert_almost_eq(points[&"jog-forward-left"].length(), 1.0, NEAR)


func test_the_sword_takes_the_whole_body_only_when_the_legs_stand_still() -> void:
	assert_eq(BlendPreview.still_at(Vector2.ZERO), 1.0)
	assert_eq(BlendPreview.still_at(Vector2(0.0, 1.0)), 0.0)
	assert_gt(BlendPreview.still_at(Vector2(0.01, 0.0)), BlendPreview.still_at(Vector2(0.03, 0.0)))


func test_the_torso_keeps_the_swords_aim_whatever_way_the_legs_turn_the_hips() -> void:
	var clip_hips := Transform3D(Basis(Vector3.UP, 0.1), Vector3(0.0, 0.9, 0.0))
	var clip_spine := Transform3D(Basis(Vector3.RIGHT, 0.2), Vector3(0.0, 0.1, 0.0))
	var clip_chest := Transform3D(Basis(Vector3.UP, -0.3), Vector3(0.0, 0.2, 0.0))
	var aim := (clip_hips * clip_spine * clip_chest).basis
	var same := BlendPreview.carried(clip_hips, clip_hips, clip_spine, clip_chest)
	assert_true(same[0].is_equal_approx(clip_spine))
	assert_true(same[1].is_equal_approx(clip_chest))
	var hips := Transform3D(Basis(Vector3.UP, 0.7), Vector3(0.05, 0.85, 0.0))
	var turned := BlendPreview.carried(hips, clip_hips, clip_spine, clip_chest)
	assert_true((hips * turned[0] * turned[1]).basis.is_equal_approx(aim))
	assert_false(turned[0].basis.is_equal_approx(clip_spine.basis))
	assert_false(turned[1].basis.is_equal_approx(clip_chest.basis))


func test_a_segment_reads_its_clip_from_where_it_starts_and_wraps_a_loop() -> void:
	var once := ClipSequence.Segment.new(&"2h-swing-right", 0.1, 1)
	assert_almost_eq(once.clip_time(0.2, 0.5), 0.3, NEAR)
	var looped := ClipSequence.Segment.new(&"2h-swing-right-hold", 0.0, 3)
	assert_almost_eq(looped.clip_time(1.25, 0.5), 0.25, NEAR)


func test_the_sword_over_the_legs_moves_only_the_upper_body() -> void:
	var upper := LocomotionTree.filtered(LocomotionTree.UPPER_BONES)
	assert_true(upper.is_path_filtered(NodePath(LocomotionTree.SKELETON + "Chest")))
	assert_false(upper.is_path_filtered(NodePath(LocomotionTree.SKELETON + "Hips")))
	assert_false(upper.is_path_filtered(NodePath(LocomotionTree.SKELETON + "LeftUpperLeg")))


func test_the_feet_switch_only_past_the_middle_of_the_left_and_keep_their_side_near_it() -> void:
	var left := StancePreview.Foot.LEFT
	var right := StancePreview.Foot.RIGHT
	assert_eq(StancePreview.wanted_foot(left, 0.0), left)
	assert_eq(StancePreview.wanted_foot(left, -1.0), right)
	assert_eq(StancePreview.wanted_foot(right, 0.0), left)
	assert_eq(StancePreview.wanted_foot(left, StancePreview.SWITCH_X), left)
	assert_eq(StancePreview.wanted_foot(right, StancePreview.SWITCH_X), right)
	assert_eq(StancePreview.wanted_foot(right, 1.0), left)


func test_dragging_the_mouse_moves_the_sword_its_way_and_stops_at_the_edge() -> void:
	assert_lt(StancePreview.dragged_to(Vector2.ZERO, Vector2(-10.0, 0.0)).x, 0.0)
	assert_gt(StancePreview.dragged_to(Vector2.ZERO, Vector2(0.0, -10.0)).y, 0.0)
	assert_eq(StancePreview.dragged_to(Vector2(0.9, -0.9), Vector2(1.0e4, 1.0e4)), Vector2(1.0, -1.0))


func test_the_elbow_keeps_both_bone_lengths_and_bends_toward_the_hint() -> void:
	var shoulder := Vector3(0.0, 1.0, 0.0)
	var wrist := Vector3(0.3, 1.0, 0.0)
	var bend := GripIK.elbow(shoulder, wrist, 0.2, 0.2, Vector3(0.1, 0.5, 0.0))
	assert_almost_eq(bend.distance_to(shoulder), 0.2, 0.001)
	assert_almost_eq(bend.distance_to(wrist), 0.2, 0.001)
	assert_lt(bend.y, shoulder.y)


func test_only_a_hand_out_of_reach_falls_short() -> void:
	assert_eq(GripIK.shortfall(Vector3.ZERO, Vector3(0.3, 0.0, 0.0), 0.4), Vector3.ZERO)
	assert_almost_eq(GripIK.shortfall(Vector3.ZERO, Vector3(0.5, 0.0, 0.0), 0.4).x, 0.1, NEAR)


func test_both_hands_stay_on_the_handle_between_two_stances() -> void:
	var goblin: Node3D = autofree((load("res://laboratorio/goblin/goblin.glb") as PackedScene).instantiate())
	add_child(goblin)
	var player: AnimationPlayer = goblin.find_children("*", "AnimationPlayer", true, false)[0]
	var stance: StancePreview = autofree(StancePreview.new())
	add_child(stance)
	stance.build(player)
	var skeleton := stance.skeleton
	var right := skeleton.find_bone(&"RightHand")
	var left := skeleton.find_bone(&"LeftHand")
	var grip := skeleton.get_bone_global_pose(right).affine_inverse() * skeleton.get_bone_global_pose(left).origin
	stance.point(Vector2(-0.5, 0.5))
	stance.advance(0.5)
	var now := skeleton.get_bone_global_pose(right).affine_inverse() * skeleton.get_bone_global_pose(left).origin
	assert_almost_eq(now.distance_to(grip), 0.0, 0.002)


func test_every_stance_point_and_foot_clip_is_in_the_exported_goblin() -> void:
	var goblin: Node = (load("res://laboratorio/goblin/goblin.glb") as PackedScene).instantiate()
	var player: AnimationPlayer = goblin.find_children("*", "AnimationPlayer", true, false)[0]
	for clip: StringName in StancePreview.POINTS.keys() + StancePreview.FEET.values() + StancePreview.STEPS_INTO.values():
		assert_true(player.has_animation(clip), String(clip))
	goblin.free()


func test_a_ghost_past_the_end_of_a_loop_wraps_and_one_of_a_clip_stops() -> void:
	var looped := Animation.new()
	looped.length = 1.0
	looped.loop_mode = Animation.LOOP_LINEAR
	assert_almost_eq(ViewerGhosts.wrapped_time(looped, 1.25), 0.25, NEAR)
	assert_almost_eq(ViewerGhosts.wrapped_time(looped, -0.25), 0.75, NEAR)
	assert_eq(ViewerGhosts.laps(looped, 1.25), 1)
	assert_eq(ViewerGhosts.laps(looped, -0.25), -1)
	assert_eq(ViewerGhosts.laps(looped, 0.5), 0)
	var once := Animation.new()
	once.length = 1.0
	assert_almost_eq(ViewerGhosts.wrapped_time(once, 1.25), 1.0, NEAR)
	assert_almost_eq(ViewerGhosts.wrapped_time(once, -0.25), 0.0, NEAR)
	assert_eq(ViewerGhosts.laps(once, 1.25), 0)
