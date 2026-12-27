extends GutTest

const GOBLIN := "res://laboratorio/goblin/goblin.glb"
const BLADES := "res://laboratorio/goblin/goblin_blades.json"
const HANDOVER_BONES: Array[StringName] = [&"RightHand", &"LeftHand", &"LeftFoot", &"RightFoot", &"Hips"]
const NEAR_M := 0.01

var _goblin: Node3D
var _player: AnimationPlayer
var _skeleton: Skeleton3D
var _combat: CombatSequences


func before_all() -> void:
	_goblin = (load(GOBLIN) as PackedScene).instantiate()
	add_child(_goblin)
	_player = _goblin.find_children("*", "AnimationPlayer", true, false)[0]
	_skeleton = _goblin.find_children("*", "Skeleton3D", true, false)[0]
	_combat = CombatSequences.new(_player)


func after_all() -> void:
	_goblin.free()


func _start(segment: ClipSequence.Segment) -> float:
	return segment.from_seconds


func _end(segment: ClipSequence.Segment) -> float:
	return segment.from_seconds + segment.duration(_player.get_animation(segment.clip).length)


func _bone(clip: StringName, time: float, bone: StringName) -> Vector3:
	_player.play(clip)
	_player.seek(time, true)
	return _skeleton.get_bone_global_pose(_skeleton.find_bone(bone)).origin


func _hands_over(from: ClipSequence.Segment, to: ClipSequence.Segment, bones: Array[StringName]) -> void:
	for bone in bones:
		var out := _bone(from.clip, _end(from), bone)
		var into := _bone(to.clip, _start(to), bone)
		assert_almost_eq(out.distance_to(into), 0.0, NEAR_M, "%s -> %s, %s" % [from.clip, to.clip, bone])


func test_each_attack_goes_from_guard_through_its_phases_back_to_guard() -> void:
	var sequences := _combat.attacks()
	assert_eq(sequences.size(), CombatSequences.ATTACK_DIRECTIONS.size())
	for sequence in sequences:
		var attack := StringName(sequence.name.get_slice(":", 0))
		var clips: Array[StringName] = []
		for segment in sequence.segments:
			clips.append(segment.clip)
		assert_eq(clips, [ClipNames.GUARD, attack, ClipNames.hold(attack), attack, attack] as Array[StringName])


func test_the_phases_of_an_attack_tile_its_one_clip_in_order() -> void:
	for sequence in _combat.attacks():
		var windup := sequence.segments[1]
		var release := sequence.segments[3]
		var recover := sequence.segments[4]
		assert_eq(_start(windup), 0.0, String(windup.clip))
		assert_almost_eq(_end(windup), _start(release), 0.0001, String(windup.clip))
		assert_almost_eq(_end(release), _start(recover), 0.0001, String(windup.clip))
		assert_almost_eq(_end(recover), _player.get_animation(recover.clip).length, 0.0001, String(windup.clip))


func test_every_combat_sequence_plays_clips_of_the_exported_goblin() -> void:
	for sequence in _combat.all(FileAccess.get_file_as_string(BLADES)):
		for segment in sequence.segments:
			assert_true(_player.has_animation(segment.clip), String(segment.clip))


func test_a_bounce_starts_where_its_release_meets_the_block() -> void:
	var contacts := _combat.contact_seconds(FileAccess.get_file_as_string(BLADES))
	assert_eq(contacts.size(), CombatSequences.ATTACK_DIRECTIONS.size())
	for direction: String in contacts:
		var release := _combat.phase(ClipNames.attack(direction), ClipNames.RELEASE)
		assert_between(contacts[direction], release.from_seconds, release.until_seconds, direction)
	assert_eq(_combat.bounces(contacts).size(), contacts.size())


func test_the_chain_goes_through_every_attack_without_the_guard() -> void:
	var clips := _combat.chain().segments.map(func(segment: ClipSequence.Segment) -> StringName: return segment.clip)
	assert_false(clips.has(ClipNames.GUARD))
	for direction in CombatSequences.ATTACK_DIRECTIONS:
		assert_true(clips.has(ClipNames.attack(direction)), direction)


func test_each_attack_hands_over_from_its_windup_to_its_hold_and_release_and_returns_to_its_start() -> void:
	var right_hand: Array[StringName] = [&"RightHand"]
	for sequence in _combat.attacks():
		var windup := sequence.segments[1]
		var hold := sequence.segments[2]
		var release := sequence.segments[3]
		var recover := sequence.segments[4]
		var raised := _bone(windup.clip, _end(windup), &"RightHand")
		assert_gt(raised.distance_to(_bone(windup.clip, _start(windup), &"RightHand")), 0.1, String(windup.clip))
		_hands_over(windup, hold, right_hand)
		_hands_over(recover, windup, right_hand)
		assert_eq(_end(windup), _start(release), String(windup.clip))


func test_the_chained_attacks_hand_over_from_each_part_to_the_next() -> void:
	var segments := _combat.chain().segments
	for index in range(1, segments.size()):
		_hands_over(segments[index - 1], segments[index], HANDOVER_BONES)


func test_every_kit_attack_starts_and_ends_on_its_guard_and_plays_its_phases_in_order() -> void:
	var kits := _combat.kits(_player.get_animation_list())
	assert_false(kits.is_empty())
	for sequence in kits:
		assert_eq(sequence.segments[-1].clip, sequence.segments[0].clip, sequence.name)
		var attack := StringName(sequence.name.get_slice(":", 0))
		var phases: Array[ClipSequence.Segment] = []
		var of_attack := func(segment: ClipSequence.Segment) -> bool: return segment.clip == attack
		phases.assign(sequence.segments.filter(of_attack))
		assert_gt(phases.size(), 1, sequence.name)
		for index in range(1, phases.size()):
			var previous_end := phases[index - 1].until_seconds
			assert_almost_eq(phases[index].from_seconds, previous_end, 0.001, sequence.name)
