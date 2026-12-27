class_name LocomotionTree
extends RefCounted

enum Kind { IDLE, START, MOVE, STOP, PIVOT, STRAFE, TAKEOFF, AIR, LAND, CLIMB, CLIMB_TOP, ROLL, LEAP, OTHER }

const IDLE: StringName = &"idle"
const MOVE: StringName = &"move"
const STRAFE: StringName = &"strafe"
const TAKEOFF: StringName = &"jump-start-ual"
const AIR: StringName = &"jump-air-ual"
const LAND: StringName = &"jump-land-ual"
const ROLL: StringName = &"roll"
const CLIMB: StringName = &"climb"
const CLIMB_TOP: StringName = &"climb-top"
const CLIMB_BLEND: StringName = &"parameters/locomotion/climb/blend_position"
const CLIMB_POINTS: Dictionary[StringName, Vector2] = {
	&"climb-idle": Vector2.ZERO, &"climb-up": Vector2(0, 1), &"climb-down": Vector2(0, -1),
	&"climb-left": Vector2(-1, 0), &"climb-right": Vector2(1, 0),
}
const MOVE_BLEND: StringName = &"parameters/locomotion/move/source/blend_position"
const STRAFE_BLEND: StringName = &"parameters/locomotion/strafe/source/blend_position"
const LOCK_GAIT: StringName = GaitClips.JOG
const STRAFE_POINTS: Dictionary[StringName, Vector2] = {
	LOCK_GAIT: Vector2(0, 1), &"jog-back": Vector2(0, -1), &"strafe-left": Vector2(-1, 0), &"strafe-right": Vector2(1, 0),
	&"strafe-center": Vector2.ZERO,
}
const GUARD_CLIP: StringName = &"guard"
const SHIELD_CLIP: StringName = &"shield"
const PLAYBACK: StringName = &"parameters/locomotion/playback"
const PACE: StringName = &"parameters/pace/scale"
const GUARD_AMOUNT: StringName = &"parameters/guard/blend_amount"
const SHIELD_AMOUNT: StringName = &"parameters/shield/blend_amount"
const SKELETON := "GoblinRig/Skeleton3D:"
const UPPER_BONES: Array[String] = [
	"Spine", "Chest", "Neck", "Head", "LeftShoulder", "LeftUpperArm", "LeftLowerArm", "LeftHand",
	"RightShoulder", "RightUpperArm", "RightLowerArm", "RightHand",
]
const SHIELD_BONES: Array[String] = ["LeftShoulder", "LeftUpperArm", "LeftLowerArm", "LeftHand"]


static var _kinds: Dictionary[StringName, Kind] = {}


static func kind_of(state: StringName) -> Kind:
	if _kinds.is_empty():
		_kinds = {
			IDLE: Kind.IDLE, MOVE: Kind.MOVE, STRAFE: Kind.STRAFE, TAKEOFF: Kind.TAKEOFF, AIR: Kind.AIR, LAND: Kind.LAND,
			CLIMB: Kind.CLIMB, CLIMB_TOP: Kind.CLIMB_TOP, ROLL: Kind.ROLL,
		}
		for gait in GaitClips.GAITS:
			_kinds[GaitClips.start_of(gait)] = Kind.START
			for right_foot: bool in [false, true]:
				_kinds[GaitClips.stop_of(gait, right_foot)] = Kind.STOP
				_kinds[GaitClips.pivot_of(gait, right_foot)] = Kind.PIVOT
				_kinds[GaitClips.turn_of(gait, right_foot)] = Kind.PIVOT
				_kinds[GaitClips.jump_of(gait, right_foot)] = Kind.LEAP
	return _kinds.get(state, Kind.OTHER)


static func build(clips: GaitClips, tuning: LabTuning) -> AnimationNodeStateMachine:
	var machine := AnimationNodeStateMachine.new()
	machine.add_node(IDLE, _clip(IDLE))
	machine.add_node(MOVE, _seekable(_move_space()))
	machine.add_node(STRAFE, _seekable(_strafe_space()))
	_link(machine, &"Start", IDLE, 0.0, true)
	_link(machine, IDLE, MOVE, tuning.start_xfade_s, false)
	_link(machine, MOVE, IDLE, tuning.cancel_xfade_s, false)
	var starts: Array[StringName] = []
	var stops: Array[StringName] = []
	for gait in GaitClips.GAITS:
		starts.append(GaitClips.start_of(gait))
		for right_foot: bool in [false, true]:
			stops.append(GaitClips.stop_of(gait, right_foot))
	for start in starts:
		machine.add_node(start, _seekable(_clip(start)))
	for stop in stops:
		machine.add_node(stop, _seekable(_clip(stop)))
		_link_at_end(machine, stop, IDLE, 0.0)
	_link_each(machine, [IDLE] + stops, starts, tuning.start_xfade_s, true)
	_link_each(machine, starts, [MOVE], tuning.loop_entry_xfade_s, true)
	_link_each(machine, [MOVE] + starts, stops, tuning.stop_xfade_s, true)
	_link_each(machine, starts, [IDLE], tuning.cancel_xfade_s, false)
	_link_each(machine, stops, [MOVE], tuning.cancel_xfade_s, false)
	_link_each(machine, [IDLE, MOVE] + starts + stops, [STRAFE], tuning.strafe_xfade_s, false)
	_link_each(machine, [STRAFE], [IDLE, MOVE], tuning.strafe_xfade_s, false)
	for gait in GaitClips.GAITS:
		for right_foot: bool in [false, true]:
			var turn := GaitClips.turn_of(gait, right_foot)
			machine.add_node(turn, _seekable(_clip(turn)))
			_link_each(machine, [IDLE] + starts + stops, [turn], tuning.pivot_xfade_s, true)
			if clips.has_pivot.get(gait, false):
				var pivot := GaitClips.pivot_of(gait, right_foot)
				machine.add_node(pivot, _seekable(_clip(pivot)))
				_link_each(machine, [MOVE] + starts + stops, [pivot], tuning.pivot_xfade_s, true)
	for node in machine.get_node_list():
		if kind_of(node) == Kind.PIVOT:
			_link(machine, node, MOVE, tuning.pivot_xfade_s, true)
			_link(machine, node, IDLE, tuning.cancel_xfade_s, false)
	_add_jump(machine, clips, tuning)
	_add_climb(machine, tuning)
	_add_roll(machine, tuning)
	_link_each(machine, [LAND, CLIMB_TOP], starts, tuning.start_xfade_s, true)
	_link_each(machine, [ROLL], starts, tuning.settle_xfade_s, true)
	return machine


static func _add_roll(machine: AnimationNodeStateMachine, tuning: LabTuning) -> void:
	var grounded: Array[StringName] = []
	for node in machine.get_node_list():
		if node != &"Start" and node != &"End" and not kind_of(node) in [Kind.TAKEOFF, Kind.AIR, Kind.CLIMB, Kind.LEAP]:
			grounded.append(node)
	machine.add_node(ROLL, _clip(ROLL))
	for node in grounded:
		_link(machine, node, ROLL, tuning.roll_xfade_s, true)
	_link_at_end(machine, ROLL, IDLE, tuning.settle_xfade_s)
	_link(machine, ROLL, MOVE, tuning.settle_xfade_s, false)
	_link(machine, ROLL, STRAFE, tuning.settle_xfade_s, false)
	_link(machine, ROLL, TAKEOFF, tuning.takeoff_xfade_s, true)
	_link(machine, ROLL, AIR, tuning.fall_xfade_s, false)


static func _link_each(machine: AnimationNodeStateMachine, froms: Array, tos: Array, xfade: float, reset: bool) -> void:
	for from: StringName in froms:
		for to: StringName in tos:
			_link(machine, from, to, xfade, reset)


static func _add_climb(machine: AnimationNodeStateMachine, tuning: LabTuning) -> void:
	var space := AnimationNodeBlendSpace2D.new()
	space.sync_mode = AnimationNodeBlendSpace2D.SYNC_MODE_CYCLIC_MUTABLE
	for clip: StringName in CLIMB_POINTS:
		space.add_blend_point(_clip(clip), CLIMB_POINTS[clip], -1, clip)
	var onto: Array[StringName] = []
	for node in machine.get_node_list():
		if node != &"Start" and node != &"End":
			onto.append(node)
	machine.add_node(CLIMB, space)
	machine.add_node(CLIMB_TOP, _clip(CLIMB_TOP))
	for node in onto:
		_link(machine, node, CLIMB, tuning.climb_xfade_s, false)
	_link(machine, CLIMB, AIR, tuning.fall_xfade_s, false)
	_link(machine, CLIMB, CLIMB_TOP, tuning.climb_xfade_s, true)
	_link_at_end(machine, CLIMB_TOP, IDLE, tuning.cancel_xfade_s)
	for to: StringName in [IDLE, LAND, MOVE, STRAFE]:
		_link(machine, CLIMB, to, tuning.cancel_xfade_s, false)
	_link(machine, CLIMB_TOP, TAKEOFF, tuning.takeoff_xfade_s, true)
	for to: StringName in [MOVE, STRAFE]:
		_link(machine, CLIMB_TOP, to, tuning.cancel_xfade_s, false)


static func _add_jump(machine: AnimationNodeStateMachine, clips: GaitClips, tuning: LabTuning) -> void:
	var grounded: Array[StringName] = []
	for node in machine.get_node_list():
		if node != &"Start" and node != &"End":
			grounded.append(node)
	machine.add_node(TAKEOFF, _clip(TAKEOFF))
	machine.add_node(AIR, _clip(AIR))
	machine.add_node(LAND, _clip(LAND))
	grounded.append(LAND)
	for node in grounded:
		_link(machine, node, TAKEOFF, tuning.takeoff_xfade_s, true)
		_link(machine, node, AIR, tuning.fall_xfade_s, false)
	_link_at_end(machine, TAKEOFF, AIR, tuning.takeoff_xfade_s)
	_link_at_end(machine, LAND, IDLE, tuning.settle_xfade_s)
	for from: StringName in [TAKEOFF, AIR]:
		_link(machine, from, LAND, tuning.land_xfade_s, true)
		_link(machine, from, MOVE, tuning.land_xfade_s, false)
		_link(machine, from, STRAFE, tuning.land_xfade_s, false)
	_link(machine, LAND, MOVE, tuning.cancel_xfade_s, false)
	_link(machine, LAND, STRAFE, tuning.cancel_xfade_s, false)
	for gait in GaitClips.GAITS:
		if not clips.has_jump.get(gait, false):
			continue
		for right_foot: bool in [false, true]:
			var leap := GaitClips.jump_of(gait, right_foot)
			machine.add_node(leap, _seekable(_clip(leap)))
			for node in grounded:
				_link(machine, node, leap, tuning.takeoff_xfade_s, true)
			_link(machine, leap, LAND, tuning.land_xfade_s, true)
			_link(machine, leap, MOVE, tuning.leap_land_xfade_s, false)
			_link(machine, leap, STRAFE, tuning.land_xfade_s, false)


static func _clip(animation: StringName) -> AnimationNodeAnimation:
	var node := AnimationNodeAnimation.new()
	node.animation = animation
	return node


static func _strafe_space() -> AnimationNodeBlendSpace2D:
	var space := AnimationNodeBlendSpace2D.new()
	space.sync_mode = AnimationNodeBlendSpace2D.SYNC_MODE_CYCLIC_MUTABLE
	for clip: StringName in STRAFE_POINTS:
		space.add_blend_point(_clip(clip), STRAFE_POINTS[clip], -1, clip)
	return space


static func _move_space() -> AnimationNodeBlendSpace1D:
	var space := AnimationNodeBlendSpace1D.new()
	space.min_space = 0.0
	space.max_space = float(GaitClips.GAITS.size() - 1)
	space.sync_mode = AnimationNodeBlendSpace1D.SYNC_MODE_CYCLIC_MUTABLE
	for gait in GaitClips.GAITS:
		space.add_blend_point(_clip(gait), GaitClips.blend_position_of(gait), -1, gait)
	return space


static func _link(machine: AnimationNodeStateMachine, from: StringName, to: StringName, xfade: float, reset: bool) -> void:
	var transition := AnimationNodeStateMachineTransition.new()
	transition.xfade_time = xfade
	transition.reset = reset
	transition.switch_mode = AnimationNodeStateMachineTransition.SWITCH_MODE_IMMEDIATE
	transition.advance_mode = (
		AnimationNodeStateMachineTransition.ADVANCE_MODE_AUTO if from == &"Start"
		else AnimationNodeStateMachineTransition.ADVANCE_MODE_ENABLED
	)
	machine.add_transition(from, to, transition)


static func _link_at_end(machine: AnimationNodeStateMachine, from: StringName, to: StringName, xfade: float) -> void:
	var transition := AnimationNodeStateMachineTransition.new()
	transition.xfade_time = xfade
	transition.reset = true
	transition.switch_mode = AnimationNodeStateMachineTransition.SWITCH_MODE_AT_END
	transition.advance_mode = AnimationNodeStateMachineTransition.ADVANCE_MODE_AUTO
	machine.add_transition(from, to, transition)


static func seek_request(state: StringName) -> StringName:
	return StringName("parameters/locomotion/%s/seek/seek_request" % state)


static func _seekable(source: AnimationRootNode) -> AnimationNodeBlendTree:
	var tree := AnimationNodeBlendTree.new()
	var seek := AnimationNodeTimeSeek.new()
	seek.explicit_elapse = false
	tree.add_node(&"source", source, Vector2(0, 0))
	tree.add_node(&"seek", seek, Vector2(200, 0))
	tree.connect_node(&"seek", 0, &"source")
	tree.connect_node(&"output", 0, &"seek")
	return tree


static func build_layers(clips: GaitClips, tuning: LabTuning) -> AnimationNodeBlendTree:
	var layers := AnimationNodeBlendTree.new()
	layers.add_node(&"locomotion", build(clips, tuning), Vector2(0, 0))
	layers.add_node(&"pace", AnimationNodeTimeScale.new(), Vector2(125, 0))
	layers.connect_node(&"pace", 0, &"locomotion")
	layers.add_node(&"guard_pose", _clip(GUARD_CLIP), Vector2(0, 200))
	layers.add_node(&"guard", filtered(UPPER_BONES), Vector2(250, 0))
	layers.add_node(&"shield_pose", _clip(SHIELD_CLIP), Vector2(250, 200))
	layers.add_node(&"shield", filtered(SHIELD_BONES), Vector2(500, 0))
	layers.connect_node(&"guard", 0, &"pace")
	layers.connect_node(&"guard", 1, &"guard_pose")
	layers.connect_node(&"shield", 0, &"guard")
	layers.connect_node(&"shield", 1, &"shield_pose")
	layers.connect_node(&"output", 0, &"shield")
	return layers


static func filtered(bones: Array[String]) -> AnimationNodeBlend2:
	var blend := AnimationNodeBlend2.new()
	blend.filter_enabled = true
	for bone in bones:
		blend.set_filter_path(NodePath(SKELETON + bone), true)
	return blend
