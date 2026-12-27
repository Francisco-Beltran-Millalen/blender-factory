class_name LocomotionState
extends RefCounted

signal changed(old_mode: Mode, new_mode: Mode)

enum Mode { GROUND, FALL, JUMP, CLIMB, ROLL }

var mode: Mode = Mode.FALL


func write(new_mode: Mode) -> void:
	if new_mode == mode:
		return
	var old_mode := mode
	mode = new_mode
	changed.emit(old_mode, new_mode)
