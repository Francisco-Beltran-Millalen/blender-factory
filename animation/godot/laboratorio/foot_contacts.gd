class_name FootContacts
extends RefCounted

enum Foot { NONE, LEFT, RIGHT }

const SIDES: Array[Foot] = [Foot.LEFT, Foot.RIGHT]

var last_planted: Foot = Foot.NONE
var seconds_since_plant: float = INF

var _skeleton: Skeleton3D
var _left: int
var _right: int
var _left_rest_height: float
var _right_rest_height: float
var _left_down: bool = true
var _right_down: bool = true
var _planted_this_tick: Foot = Foot.NONE


func _init(skeleton: Skeleton3D) -> void:
	_skeleton = skeleton
	_left = skeleton.find_bone(FootPlacement.TOES[0])
	_right = skeleton.find_bone(FootPlacement.TOES[1])
	_left_rest_height = skeleton.get_bone_global_rest(_left).origin.y
	_right_rest_height = skeleton.get_bone_global_rest(_right).origin.y


func update(delta: float, plant_height_m: float) -> void:
	seconds_since_plant += delta
	_planted_this_tick = Foot.NONE
	var left_down := _height(_left) < _left_rest_height + plant_height_m
	var right_down := _height(_right) < _right_rest_height + plant_height_m
	if left_down and not _left_down:
		_plant(Foot.LEFT)
	if right_down and not _right_down:
		_plant(Foot.RIGHT)
	_left_down = left_down
	_right_down = right_down


func describe_last() -> String:
	var name: String = Foot.keys()[last_planted]
	return name.to_lower()


func planted_this_tick() -> Foot:
	return _planted_this_tick


func is_down(foot: Foot) -> bool:
	if foot == Foot.LEFT:
		return _left_down
	if foot == Foot.RIGHT:
		return _right_down
	return false


func height_above_rest(foot: Foot) -> float:
	if foot == Foot.LEFT:
		return _height(_left) - _left_rest_height
	return _height(_right) - _right_rest_height


func toe_position(foot: Foot) -> Vector3:
	var bone := _left if foot == Foot.LEFT else _right
	return _skeleton.global_transform * _skeleton.get_bone_global_pose(bone).origin


func _plant(foot: Foot) -> void:
	last_planted = foot
	seconds_since_plant = 0.0
	_planted_this_tick = foot


func _height(bone: int) -> float:
	return _skeleton.get_bone_global_pose(bone).origin.y
