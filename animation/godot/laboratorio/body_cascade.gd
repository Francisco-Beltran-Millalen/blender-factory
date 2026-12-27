class_name BodyCascade
extends SkeletonModifier3D

const UP := Vector3.UP
const FORWARD := Vector3.BACK

@export var bones: PackedStringArray = ["Spine", "Chest", "Neck", "Head"]
@export var yaw_shares: PackedFloat32Array = [0.15, 0.25, 0.25, 0.35]
@export var yaw_rates: PackedFloat32Array = [5.0, 8.0, 14.0, 22.0]
@export var lean_shares: PackedFloat32Array = [0.45, 0.4, 0.15, 0.0]
@export var lean_rate: float = 6.0
@export var max_yaw_deg: float = 75.0
@export var max_lean_deg: float = 16.0

var target_yaw: float = 0.0
var target_lean: float = 0.0

var _indices: PackedInt32Array = []
var _yaw: PackedFloat32Array = []
var _lean: float = 0.0


func _process_modification_with_delta(delta: float) -> void:
	var skeleton := get_skeleton()
	if skeleton == null:
		return
	if _indices.size() != bones.size():
		_bind(skeleton)
	var limit := deg_to_rad(max_yaw_deg)
	var wanted := clampf(target_yaw, -limit, limit)
	var lean_limit := deg_to_rad(max_lean_deg)
	_lean = lerpf(_lean, clampf(target_lean, -lean_limit, lean_limit), 1.0 - exp(-lean_rate * delta))
	for i in _indices.size():
		var bone := _indices[i]
		if bone < 0:
			continue
		_yaw[i] = lerpf(_yaw[i], wanted * yaw_shares[i], 1.0 - exp(-yaw_rates[i] * delta))
		var inverse := skeleton.get_bone_global_pose(bone).basis.get_rotation_quaternion().inverse()
		var turn := Quaternion((inverse * UP).normalized(), _yaw[i])
		var lean := Quaternion((inverse * FORWARD).normalized(), -_lean * lean_shares[i])
		skeleton.set_bone_pose_rotation(bone, skeleton.get_bone_pose_rotation(bone) * turn * lean)


func _bind(skeleton: Skeleton3D) -> void:
	_indices.clear()
	_yaw.clear()
	for bone_name in bones:
		_indices.append(skeleton.find_bone(bone_name))
		_yaw.append(0.0)
