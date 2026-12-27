class_name StancePreview
extends Node

enum Foot { LEFT, RIGHT }

const POINTS: Dictionary[StringName, Vector2] = {
	&"2h-stance-center": Vector2.ZERO,
	&"2h-stance-left": Vector2(-1.0, 0.0),
	&"2h-stance-right": Vector2(1.0, 0.0),
	&"2h-stance-up": Vector2(0.0, 1.0),
	&"2h-stance-down": Vector2(0.0, -1.0),
	&"2h-stance-up-left": Vector2(-1.0, 1.0),
	&"2h-stance-up-right": Vector2(1.0, 1.0),
	&"2h-stance-down-left": Vector2(-1.0, -1.0),
	&"2h-stance-down-right": Vector2(1.0, -1.0),
}
const FEET: Dictionary[Foot, StringName] = {Foot.LEFT: &"2h-feet-left", Foot.RIGHT: &"2h-feet-right"}
const STEPS_INTO: Dictionary[Foot, StringName] = {
	Foot.LEFT: &"2h-feet-right-to-left", Foot.RIGHT: &"2h-feet-left-to-right",
}
const CENTER := &"2h-stance-center"
const SWITCH_X := -0.5
const SWITCH_MARGIN := 0.1
const PER_PIXEL := 1.0 / 250.0
const STANCE_POSITION := &"parameters/stance/blend_position"
const FEET_SEEK := &"parameters/feet_seek/seek_request"

var tree: AnimationTree
var skeleton: Skeleton3D
var at: Vector2 = Vector2.ZERO
var foot: Foot = Foot.LEFT
var stepping: bool = false
var feet_clip: StringName = FEET[Foot.LEFT]
var feet_time: float = 0.0

var _feet: AnimationNodeAnimation
var _stance_hips: Transform3D = Transform3D.IDENTITY
var _grip: GripIK = GripIK.new()


static func wanted_foot(current: Foot, x: float) -> Foot:
	if x < SWITCH_X - SWITCH_MARGIN:
		return Foot.RIGHT
	if x > SWITCH_X + SWITCH_MARGIN:
		return Foot.LEFT
	return current


static func dragged_to(from: Vector2, relative: Vector2) -> Vector2:
	return (from + Vector2(relative.x, -relative.y) * PER_PIXEL).clamp(-Vector2.ONE, Vector2.ONE)


func build(player: AnimationPlayer) -> void:
	skeleton = player.get_parent().get_node(NodePath(LocomotionTree.SKELETON.trim_suffix(":")))
	_feet = AnimationNodeAnimation.new()
	_feet.animation = feet_clip
	var stance := AnimationNodeBlendSpace2D.new()
	stance.sync = true
	for clip: StringName in POINTS:
		var node := AnimationNodeAnimation.new()
		node.animation = clip
		stance.add_blend_point(node, POINTS[clip], -1, clip)
	var root := AnimationNodeBlendTree.new()
	root.add_node(&"feet", _feet)
	root.add_node(&"feet_seek", AnimationNodeTimeSeek.new())
	root.add_node(&"stance", stance)
	root.add_node(&"upper", LocomotionTree.filtered(LocomotionTree.UPPER_BONES))
	root.connect_node(&"feet_seek", 0, &"feet")
	root.connect_node(&"upper", 0, &"feet_seek")
	root.connect_node(&"upper", 1, &"stance")
	root.connect_node(&"output", 0, &"upper")
	tree = AnimationTree.new()
	player.get_parent().add_child(tree)
	tree.anim_player = tree.get_path_to(player)
	tree.tree_root = root
	tree.callback_mode_process = AnimationMixer.ANIMATION_CALLBACK_MODE_PROCESS_MANUAL
	tree.set(&"parameters/upper/blend_amount", 1.0)
	_stance_hips = _clip_hips(tree.get_animation(CENTER))
	tree.advance(0.0)
	_grip.measure(skeleton)


func _clip_hips(animation: Animation) -> Transform3D:
	var bone := skeleton.find_bone(BlendPreview.HIPS)
	var track := animation.find_track(NodePath(LocomotionTree.SKELETON + BlendPreview.HIPS), Animation.TYPE_ROTATION_3D)
	var rest := skeleton.get_bone_rest(bone)
	return Transform3D(Basis(animation.rotation_track_interpolate(track, 0.0)), rest.origin) if track >= 0 else rest


func point(to: Vector2) -> void:
	at = to.clamp(-Vector2.ONE, Vector2.ONE)
	tree.set(STANCE_POSITION, at)


func drag(relative: Vector2) -> void:
	point(dragged_to(at, relative))


func advance(seconds: float) -> void:
	feet_time += seconds
	var length := tree.get_animation(feet_clip).length
	if stepping and feet_time >= length:
		stepping = false
		_play_feet(FEET[foot], feet_time - length)
	if not stepping:
		var wanted := wanted_foot(foot, at.x)
		if wanted != foot:
			foot = wanted
			stepping = true
			_play_feet(STEPS_INTO[wanted], 0.0)
		else:
			feet_time = fposmod(feet_time, tree.get_animation(feet_clip).length)
	tree.set(FEET_SEEK, feet_time)
	tree.advance(seconds)
	_carry_torso()
	_grip.hold(skeleton)


func _play_feet(clip: StringName, time: float) -> void:
	feet_clip = clip
	feet_time = time
	_feet.animation = clip


func _carry_torso() -> void:
	var spine := skeleton.find_bone(BlendPreview.SPINE)
	var chest := skeleton.find_bone(BlendPreview.CHEST)
	var hips := skeleton.get_bone_pose(skeleton.find_bone(BlendPreview.HIPS))
	var torso := BlendPreview.carried(hips, _stance_hips, skeleton.get_bone_pose(spine), skeleton.get_bone_pose(chest))
	skeleton.set_bone_pose(spine, torso[0])
	skeleton.set_bone_pose(chest, torso[1])
