class_name OrbitCamera
extends Node3D

const DEFAULT_PITCH: float = -0.30

@export var target: Node3D
@export var distance: float = 5.0
@export var min_distance: float = 1.5
@export var max_distance: float = 25.0
@export var look_height: float = 0.75
@export var min_pitch: float = -1.45
@export var max_pitch: float = 0.10
@export var lowest_camera_height: float = 0.15
@export var field_of_view: float = 50.0

var yaw: float = 0.0
var pitch: float = DEFAULT_PITCH

var _camera: Camera3D


func _ready() -> void:
	_camera = Camera3D.new()
	_camera.fov = field_of_view
	add_child(_camera)


func _physics_process(_delta: float) -> void:
	place()


func orbit(yaw_delta: float, pitch_delta: float) -> void:
	yaw += yaw_delta
	pitch = clampf(pitch + pitch_delta, min_pitch, max_pitch)


func zoom(factor: float) -> void:
	distance = clampf(distance * factor, min_distance, max_distance)


func place() -> void:
	if target == null:
		return
	var center: Vector3 = target.global_position + Vector3(0.0, look_height, 0.0)
	var arm: Vector3 = Basis.from_euler(Vector3(pitch, yaw, 0.0)) * Vector3(0.0, 0.0, distance)
	var camera_position: Vector3 = center + arm
	camera_position.y = maxf(camera_position.y, lowest_camera_height)
	_camera.global_position = camera_position
	_camera.look_at(center)
