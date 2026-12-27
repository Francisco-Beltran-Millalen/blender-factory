class_name TransitionProposal
extends RefCounted

enum Priority { DEFAULT, PLAYER_REQUESTED, OPPORTUNISTIC, FORCED }

var target: LocomotionState.Mode
var priority: Priority
var weight: int
var source: StringName


func _init(target_mode: LocomotionState.Mode, priority_value: Priority = Priority.DEFAULT, weight_value: int = 0, source_name: StringName = &"") -> void:
	target = target_mode
	priority = priority_value
	weight = weight_value
	source = source_name


func beats(other: TransitionProposal) -> bool:
	if other == null:
		return true
	if priority != other.priority:
		return priority > other.priority
	return weight > other.weight
