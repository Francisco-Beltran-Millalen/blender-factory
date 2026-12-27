extends GutTest

const SAVED := "res://laboratorio/goblin/goblin_locomotion_tree.tres"
const GAIT_TABLE := "res://laboratorio/goblin/goblin_locomotion.json"
const TUNING := "res://laboratorio/lab_tuning.tres"


func _links(machine: AnimationNodeStateMachine) -> PackedStringArray:
	var links: PackedStringArray = []
	for i in machine.get_transition_count():
		links.append("%s>%s" % [machine.get_transition_from(i), machine.get_transition_to(i)])
	links.sort()
	return links


func test_the_saved_tree_has_the_states_and_links_the_code_builds() -> void:
	var layers: AnimationNodeBlendTree = load(SAVED)
	var saved := layers.get_node(&"locomotion") as AnimationNodeStateMachine
	var tuning: LabTuning = load(TUNING)
	var built := LocomotionTree.build(GaitClips.from_json(GAIT_TABLE), tuning)
	assert_eq(_links(saved), _links(built), "regenerate it with src/movement_lab/locomotion_tree_writer.gd")


func test_move_and_pivot_states_can_seek() -> void:
	var layers: AnimationNodeBlendTree = load(SAVED)
	var saved := layers.get_node(&"locomotion") as AnimationNodeStateMachine
	for state: StringName in [LocomotionTree.MOVE, &"jog-pivot-r"]:
		var node := saved.get_node(state) as AnimationNodeBlendTree
		assert_not_null(node, "%s is a blend tree" % state)
		if node != null:
			assert_true(node.get_node(&"seek") is AnimationNodeTimeSeek, "%s has a seek node" % state)


func test_guard_covers_the_spine_up_and_shield_only_the_left_arm() -> void:
	var layers: AnimationNodeBlendTree = load(SAVED)
	var guard := layers.get_node(&"guard") as AnimationNodeBlend2
	var shield := layers.get_node(&"shield") as AnimationNodeBlend2
	assert_true(guard.filter_enabled and shield.filter_enabled)
	for bone in LocomotionTree.UPPER_BONES:
		assert_true(guard.is_path_filtered(NodePath(LocomotionTree.SKELETON + bone)), "guard filters %s" % bone)
	for bone: String in ["Hips", "Root", "LeftUpperLeg", "RightFoot"]:
		assert_false(guard.is_path_filtered(NodePath(LocomotionTree.SKELETON + bone)), "guard leaves %s to locomotion" % bone)
	for bone: String in ["RightHand", "Chest", "Head"]:
		assert_false(shield.is_path_filtered(NodePath(LocomotionTree.SKELETON + bone)), "shield leaves %s alone" % bone)
	for bone in LocomotionTree.SHIELD_BONES:
		assert_true(shield.is_path_filtered(NodePath(LocomotionTree.SKELETON + bone)), "shield filters %s" % bone)


func test_entering_a_start_always_plays_it_from_the_beginning() -> void:
	var layers: AnimationNodeBlendTree = load(SAVED)
	var machine := layers.get_node(&"locomotion") as AnimationNodeStateMachine
	for i in machine.get_transition_count():
		if String(machine.get_transition_to(i)).ends_with("-start"):
			assert_true(machine.get_transition(i).reset, "%s to %s resets" % [machine.get_transition_from(i), machine.get_transition_to(i)])
