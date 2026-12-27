class_name PlayerInput
extends Node

signal intent_read(intent: MoveIntent)

const RADIANS_PER_PIXEL: float = 0.006
const ZOOM_IN_FACTOR: float = 0.9
const ZOOM_OUT_FACTOR: float = 1.1

@export var camera: OrbitCamera

var mouse_captured: bool = false
var locked: bool = false


func _init() -> void:
	process_physics_priority = -1


func _physics_process(_delta: float) -> void:
	var forward_axis: float = Input.get_axis("move_back", "move_forward")
	var right_axis: float = Input.get_axis("move_left", "move_right")
	var walk_held: bool = Input.is_action_pressed("walk")
	var run_held: bool = Input.is_action_pressed("run")
	var intent := intent_from(forward_axis, right_axis, walk_held, run_held, camera.yaw, locked)
	intent.guard = Input.is_action_pressed("guard")
	intent.shield = Input.is_action_pressed("shield")
	intent.jump = Input.is_action_just_pressed("jump")
	intent.roll = Input.is_action_just_pressed("roll")
	intent_read.emit(intent)


func _unhandled_input(event: InputEvent) -> void:
	if event.is_action_pressed("lock_on"):
		locked = not locked
		return
	if event.is_action_pressed("ui_cancel"):
		release_mouse()
		return
	var motion: InputEventMouseMotion = event as InputEventMouseMotion
	if motion != null:
		orbit_with(motion)
		return
	var button: InputEventMouseButton = event as InputEventMouseButton
	if button != null and button.pressed:
		press_button(button.button_index)


static func intent_from(
	forward_axis: float, right_axis: float, walk_held: bool, run_held: bool, camera_yaw: float,
	lock_on: bool = false
) -> MoveIntent:
	var stick: Vector3 = Vector3(right_axis, 0.0, -forward_axis)
	var direction: Vector3 = Basis(Vector3.UP, camera_yaw) * stick
	return MoveIntent.new(direction, gait_from(walk_held, run_held), lock_on)


static func gait_from(walk_held: bool, run_held: bool) -> MoveIntent.Gait:
	if run_held:
		return MoveIntent.Gait.RUN
	if walk_held:
		return MoveIntent.Gait.WALK
	return MoveIntent.Gait.JOG


func capture_mouse() -> void:
	mouse_captured = true
	Input.mouse_mode = Input.MOUSE_MODE_CAPTURED


func release_mouse() -> void:
	mouse_captured = false
	Input.mouse_mode = Input.MOUSE_MODE_VISIBLE


func orbit_with(motion: InputEventMouseMotion) -> void:
	if not mouse_captured:
		return
	camera.orbit(-motion.relative.x * RADIANS_PER_PIXEL, -motion.relative.y * RADIANS_PER_PIXEL)


func press_button(button_index: MouseButton) -> void:
	if button_index == MOUSE_BUTTON_WHEEL_UP:
		camera.zoom(ZOOM_IN_FACTOR)
	elif button_index == MOUSE_BUTTON_WHEEL_DOWN:
		camera.zoom(ZOOM_OUT_FACTOR)
	elif button_index == MOUSE_BUTTON_LEFT and not mouse_captured:
		capture_mouse()
