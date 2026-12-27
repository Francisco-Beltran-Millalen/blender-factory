class_name BlendPreview
extends Node

const DIAGONAL := sqrt(0.5)
const DIAGONAL_POINTS: Dictionary[StringName, Vector2] = {
	&"jog-forward-left": Vector2(-DIAGONAL, DIAGONAL),
	&"jog-forward-right": Vector2(DIAGONAL, DIAGONAL),
	&"jog-back-left": Vector2(-DIAGONAL, -DIAGONAL),
	&"jog-back-right": Vector2(DIAGONAL, -DIAGONAL),
}
const LEGS_POSITION := &"parameters/legs/blend_position"
const UPPER_AMOUNT := &"parameters/upper/blend_amount"
const STILL_AMOUNT := &"parameters/still/blend_amount"
const LAYERS: Array[StringName] = [&"upper", &"still"]
const SEEK_REQUEST := "parameters/%s_seek/seek_request"
const STILL_RADIUS := 0.05
const SPINE_SHARE := 0.5
const HIPS := &"Hips"
const SPINE := &"Spine"
const CHEST := &"Chest"

var tree: AnimationTree
var points: Dictionary[StringName, Vector2] = {}
var skeleton: Skeleton3D
var sword: StringName = &""
var sword_time: float = 0.0

var _swords: Array[AnimationNodeAnimation] = []
var _at: Vector2 = Vector2.ZERO


static func present(names: PackedStringArray) -> Dictionary[StringName, Vector2]:
	var all := LocomotionTree.STRAFE_POINTS.merged(DIAGONAL_POINTS)
	var found: Dictionary[StringName, Vector2] = {}
	for clip: StringName in all:
		if names.has(clip):
			found[clip] = all[clip]
	return found


static func still_at(at: Vector2) -> float:
	return clampf(1.0 - at.length() / STILL_RADIUS, 0.0, 1.0)


static func carried(hips: Transform3D, clip_hips: Transform3D, clip_spine: Transform3D, clip_chest: Transform3D) -> Array[Transform3D]:
	var full := (hips.basis.inverse() * clip_hips.basis * clip_spine.basis).get_rotation_quaternion()
	var spine_turn := clip_spine.basis.get_rotation_quaternion().slerp(full, SPINE_SHARE)
	var chest_turn := spine_turn.inverse() * full * clip_chest.basis.get_rotation_quaternion()
	return [Transform3D(Basis(spine_turn), clip_spine.origin), Transform3D(Basis(chest_turn), clip_chest.origin)]


func build(player: AnimationPlayer) -> void:
	points = present(player.get_animation_list())
	skeleton = player.get_parent().get_node(NodePath(LocomotionTree.SKELETON.trim_suffix(":")))
	var root := AnimationNodeBlendTree.new()
	root.add_node(&"legs", _legs())
	root.add_node(&"upper", LocomotionTree.filtered(LocomotionTree.UPPER_BONES))
	root.add_node(&"still", AnimationNodeBlend2.new())
	root.connect_node(&"upper", 0, &"legs")
	root.connect_node(&"still", 0, &"upper")
	for layer in LAYERS:
		root.connect_node(layer, 1, _add_sword(root, layer))
	root.connect_node(&"output", 0, &"still")
	tree = AnimationTree.new()
	player.get_parent().add_child(tree)
	tree.anim_player = tree.get_path_to(player)
	tree.tree_root = root
	tree.root_motion_track = player.root_motion_track
	tree.root_motion_local = player.root_motion_local
	tree.callback_mode_process = AnimationMixer.ANIMATION_CALLBACK_MODE_PROCESS_MANUAL
	tree.active = false


func _legs() -> AnimationNodeBlendSpace2D:
	var space := AnimationNodeBlendSpace2D.new()
	space.sync = true
	for clip: StringName in points:
		var node := AnimationNodeAnimation.new()
		node.animation = clip
		space.add_blend_point(node, points[clip], -1, clip)
	return space


func _add_sword(root: AnimationNodeBlendTree, layer: StringName) -> StringName:
	var clip := AnimationNodeAnimation.new()
	clip.animation = LocomotionTree.LOCK_GAIT
	_swords.append(clip)
	var node := StringName(layer + "_sword")
	var seek := StringName(layer + "_seek")
	root.add_node(node, clip)
	root.add_node(seek, AnimationNodeTimeSeek.new())
	root.connect_node(seek, 0, node)
	return seek


func show_at(on: bool, at: Vector2) -> void:
	tree.active = on
	point(at)


func point(at: Vector2) -> void:
	_at = at
	tree.set(LEGS_POSITION, at)


func hold_sword(clip: StringName, time: float) -> void:
	sword = clip
	sword_time = time
	var shown := clip != &""
	tree.set(UPPER_AMOUNT, 1.0 if shown else 0.0)
	tree.set(STILL_AMOUNT, still_at(_at) if shown else 0.0)
	if not shown:
		return
	for index in LAYERS.size():
		_swords[index].animation = clip
		tree.set(StringName(SEEK_REQUEST % LAYERS[index]), time)


func cycle_seconds() -> float:
	return tree.get_animation(LocomotionTree.LOCK_GAIT).length


func advance(seconds: float) -> void:
	tree.advance(seconds)
	if sword != &"":
		_carry_torso()


func _carry_torso() -> void:
	var animation := tree.get_animation(sword)
	var hips := skeleton.get_bone_pose(skeleton.find_bone(HIPS))
	var torso := carried(hips, _clip_pose(animation, HIPS), _clip_pose(animation, SPINE), _clip_pose(animation, CHEST))
	skeleton.set_bone_pose(skeleton.find_bone(SPINE), torso[0])
	skeleton.set_bone_pose(skeleton.find_bone(CHEST), torso[1])


func _clip_pose(animation: Animation, bone: StringName) -> Transform3D:
	var rest := skeleton.get_bone_rest(skeleton.find_bone(bone))
	var path := NodePath(LocomotionTree.SKELETON + bone)
	var turn := animation.find_track(path, Animation.TYPE_ROTATION_3D)
	var place := animation.find_track(path, Animation.TYPE_POSITION_3D)
	var basis := Basis(animation.rotation_track_interpolate(turn, sword_time)) if turn >= 0 else rest.basis
	var origin := animation.position_track_interpolate(place, sword_time) if place >= 0 else rest.origin
	return Transform3D(basis, origin)


func moved() -> Vector3:
	return tree.get_root_motion_position()


func turned() -> Quaternion:
	return tree.get_root_motion_rotation()
