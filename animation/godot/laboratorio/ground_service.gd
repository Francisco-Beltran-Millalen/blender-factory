class_name GroundService
extends RefCounted

var on_floor: bool = false
var floor_normal: Vector3 = Vector3.UP


func read(body: CharacterBody3D) -> void:
	on_floor = body.is_on_floor()
	floor_normal = body.get_floor_normal() if on_floor else Vector3.UP
