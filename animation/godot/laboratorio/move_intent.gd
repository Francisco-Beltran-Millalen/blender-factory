class_name MoveIntent
extends RefCounted

enum Gait { WALK, JOG, RUN }

var direction: Vector3
var gait: Gait
var lock_on: bool
var guard: bool = false
var shield: bool = false
var jump: bool = false
var roll: bool = false


func _init(direction_value: Vector3 = Vector3.ZERO, gait_value: Gait = Gait.JOG, lock_on_value: bool = false) -> void:
	var flat_direction := Vector3(direction_value.x, 0.0, direction_value.z)
	direction = flat_direction.normalized()
	gait = gait_value
	lock_on = lock_on_value
