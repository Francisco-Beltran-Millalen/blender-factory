class_name ViewerInput
extends Node

signal clip_stepped(step: int)
signal category_stepped(step: int)
signal kind_toggled
signal ghosts_toggled
signal blend_toggled
signal speed_stepped(step: int)
signal pause_toggled
signal frame_stepped(step: int)
signal marks_cleared
signal reload_requested
signal dragged(relative: Vector2)

const RADIANS_PER_PIXEL: float = 0.006
const ZOOM_IN_FACTOR: float = 0.9
const ZOOM_OUT_FACTOR: float = 1.1
const REPEATING_KEYS: Array[Key] = [KEY_RIGHT, KEY_LEFT]

@export var camera: OrbitCamera

var mouse_captured: bool = false

var _key_actions: Dictionary[Key, Callable] = {}
var _button_actions: Dictionary[MouseButton, Callable] = {}


func _ready() -> void:
	_key_actions = {
		KEY_RIGHT: frame_stepped.emit.bind(1),
		KEY_LEFT: frame_stepped.emit.bind(-1),
		KEY_X: clip_stepped.emit.bind(1),
		KEY_Z: clip_stepped.emit.bind(-1),
		KEY_E: category_stepped.emit.bind(1),
		KEY_Q: category_stepped.emit.bind(-1),
		KEY_C: kind_toggled.emit,
		KEY_G: ghosts_toggled.emit,
		KEY_B: blend_toggled.emit,
		KEY_UP: speed_stepped.emit.bind(-1),
		KEY_DOWN: speed_stepped.emit.bind(1),
		KEY_SPACE: pause_toggled.emit,
		KEY_R: marks_cleared.emit,
		KEY_F5: reload_requested.emit,
		KEY_ESCAPE: release_mouse,
	}
	_button_actions = {
		MOUSE_BUTTON_WHEEL_UP: camera.zoom.bind(ZOOM_IN_FACTOR),
		MOUSE_BUTTON_WHEEL_DOWN: camera.zoom.bind(ZOOM_OUT_FACTOR),
		MOUSE_BUTTON_LEFT: capture_mouse,
	}


func _unhandled_input(event: InputEvent) -> void:
	var key := event as InputEventKey
	if key != null and key.pressed:
		press_key(key.physical_keycode, key.echo)
		return
	var motion := event as InputEventMouseMotion
	if motion != null and (motion.button_mask & MOUSE_BUTTON_MASK_RIGHT) != 0:
		dragged.emit(motion.relative)
		return
	if motion != null and mouse_captured:
		camera.orbit(-motion.relative.x * RADIANS_PER_PIXEL, -motion.relative.y * RADIANS_PER_PIXEL)
		return
	var button := event as InputEventMouseButton
	if button != null and button.pressed:
		press_button(button.button_index)


func press_key(code: Key, echo: bool) -> void:
	if echo and not REPEATING_KEYS.has(code):
		return
	var action: Callable = _key_actions.get(code, Callable())
	if action.is_valid():
		action.call()


func press_button(button_index: MouseButton) -> void:
	var action: Callable = _button_actions.get(button_index, Callable())
	if action.is_valid():
		action.call()


func capture_mouse() -> void:
	mouse_captured = true
	Input.mouse_mode = Input.MOUSE_MODE_CAPTURED


func release_mouse() -> void:
	mouse_captured = false
	Input.mouse_mode = Input.MOUSE_MODE_VISIBLE
