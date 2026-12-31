class_name LongswordLab
extends Node3D

const GUARD_KEYS: Dictionary[Key, String] = {KEY_Q: "left", KEY_W: "high", KEY_E: "right"}

@export var fighter: LongswordFighter
@export var camera: Camera3D
@export var label: Label
@export var camera_offset: Vector3 = Vector3(2.9, 0.9, 3.4)
@export var look_height: float = 0.95


func _process(_delta: float) -> void:
	var at := fighter.global_position
	camera.global_position = at + camera_offset
	camera.look_at(at + Vector3.UP * look_height)
	var lines: Array[String] = [String(fighter.state()), ""]
	var names := fighter.moves.names()
	for index in names.size():
		lines.append("%d  %s" % [index + 1, names[index]])
	lines.append("Q W E  guard left, high, right")
	lines.append("0  back to the centre")
	label.text = "\n".join(lines)


func _unhandled_key_input(event: InputEvent) -> void:
	var key := event as InputEventKey
	if key == null or not key.pressed or key.echo:
		return
	var index := key.physical_keycode - KEY_1
	if index >= 0 and index < fighter.moves.names().size():
		fighter.attack(fighter.moves.names()[index])
	elif GUARD_KEYS.has(key.physical_keycode):
		fighter.guard(GUARD_KEYS[key.physical_keycode])
	elif key.physical_keycode == KEY_0:
		fighter.global_position = Vector3.ZERO
