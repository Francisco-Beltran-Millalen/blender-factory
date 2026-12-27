class_name ViewerPanel
extends Control

const BACK_COLOR := Color(0.2, 0.22, 0.25, 0.92)
const TEXT_COLOR := Color(0.86, 0.88, 0.9)
const FONT_SIZE := 12


static func held_at(event: InputEvent) -> bool:
	var button := event as InputEventMouseButton
	var motion := event as InputEventMouseMotion
	var pressed := button != null and button.pressed and button.button_index == MOUSE_BUTTON_LEFT
	return pressed or (motion != null and (motion.button_mask & MOUSE_BUTTON_MASK_LEFT) != 0)


func _ready() -> void:
	mouse_filter = Control.MOUSE_FILTER_STOP


func _gui_input(event: InputEvent) -> void:
	if held_at(event):
		_pointed((event as InputEventMouse).position)
		accept_event()


func _pointed(_at: Vector2) -> void:
	pass
