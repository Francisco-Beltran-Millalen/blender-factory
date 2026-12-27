@tool
class_name SkirtFollow
extends SkeletonModifier3D

const SAMPLES := 6
const FIRST_SAMPLE := 0.3
const REACH := 1.15
const CIRCLE := 8
const CARRY := 0.5

@export var roots: PackedStringArray = []
@export var ends: PackedStringArray = []
@export var tips: PackedFloat32Array = []
@export var leg_bones: PackedStringArray = []
@export var leg_radii: PackedFloat32Array = []
@export var leg_lengths: PackedFloat32Array = []
@export var holder: String = "Hips"
@export_range(0.0, 180.0, 1.0, "radians_as_degrees") var widest: float = deg_to_rad(115.0)
@export_range(0.0, 1080.0, 1.0, "radians_as_degrees") var fall_speed: float = deg_to_rad(240.0)

var _chains: Array[PackedInt32Array] = []
var _slack: Array[PackedFloat32Array] = []
var _floor: Array[PackedFloat32Array] = []


func _process_modification_with_delta(delta: float) -> void:
	var skeleton := get_skeleton()
	if _chains.size() != roots.size():
		_find_chains(skeleton)
	var hips := skeleton.find_bone(holder)
	var hips_rest := skeleton.get_bone_global_rest(hips)
	var to_pose := skeleton.get_bone_global_pose(hips) * hips_rest.affine_inverse()
	var to_rest := to_pose.affine_inverse()
	var legs := _leg_points(skeleton, func(bone: int) -> Transform3D: return to_rest * skeleton.get_bone_global_pose(bone))
	for c: int in _chains.size():
		_open_chain(skeleton, c, legs, to_pose, hips_rest.origin, delta)


func _find_chains(skeleton: Skeleton3D) -> void:
	_chains.clear()
	_slack.clear()
	_floor.clear()
	for c: int in roots.size():
		var chain := PackedInt32Array()
		var bone := skeleton.find_bone(ends[c])
		var root := skeleton.find_bone(roots[c])
		while bone != root:
			chain.insert(0, bone)
			bone = skeleton.get_bone_parent(bone)
		chain.insert(0, root)
		_chains.append(chain)
	var center := skeleton.get_bone_global_rest(skeleton.find_bone(holder)).origin
	var legs := _leg_points(skeleton, skeleton.get_bone_global_rest)
	for c: int in _chains.size():
		var slack := PackedFloat32Array()
		for k: int in _chains[c].size():
			var rest := skeleton.get_bone_global_rest(_chains[c][k])
			var out := _outwards(skeleton, c, center)
			slack.append(maxf(0.0, _needed(rest.origin, center, out, _length(skeleton, c, k), legs) - _angle(rest.basis.y, out)))
		_slack.append(slack)
		var lowest := slack.duplicate()
		lowest.fill(-PI)
		_floor.append(lowest)


func _leg_points(skeleton: Skeleton3D, pose_of: Callable) -> Array[Vector4]:
	var points: Array[Vector4] = []
	for i: int in leg_bones.size():
		var pose: Transform3D = pose_of.call(skeleton.find_bone(leg_bones[i]))
		for s: int in SAMPLES:
			var at := lerpf(FIRST_SAMPLE if i % 2 == 0 else 0.0, 1.0, s / float(SAMPLES - 1))
			var point := pose * Vector3(0.0, leg_lengths[i] * at, 0.0)
			points.append(Vector4(point.x, point.y, point.z, leg_radii[i]))
	return points


func _outwards(skeleton: Skeleton3D, c: int, center: Vector3) -> Vector3:
	var offset := skeleton.get_bone_global_rest(_chains[c][0]).origin - center
	return Vector3(offset.x, 0.0, offset.z).normalized()


func _length(skeleton: Skeleton3D, c: int, k: int) -> float:
	if k == _chains[c].size() - 1:
		return tips[c]
	return skeleton.get_bone_rest(_chains[c][k + 1]).origin.length()


static func _angle(direction: Vector3, out: Vector3) -> float:
	return atan2(direction.dot(out), -direction.y)


func _needed(from: Vector3, center: Vector3, out: Vector3, length: float, legs: Array[Vector4]) -> float:
	var across := out.cross(Vector3.UP)
	var angle := -PI
	for leg: Vector4 in legs:
		var offset := Vector3(leg.x, leg.y, leg.z) - from
		var reach := maxf(0.0, (Vector3(leg.x, leg.y, leg.z) - center).dot(out))
		var sector := maxf(0.001, reach * tan(PI / CIRCLE))
		var across_leg := absf(offset.dot(across))
		var aside := maxf(0.0, across_leg - sector)
		if aside >= leg.w:
			continue
		var radius := sqrt(leg.w * leg.w - aside * aside)
		var chord := reach * (1.0 / cos(PI / CIRCLE) ** 2 - 1.0) * minf(1.0, across_leg / sector)
		var away := offset.dot(out) + chord
		var distance := Vector2(away, offset.y).length()
		if distance > length * REACH + radius or distance < 0.001:
			continue
		angle = maxf(angle, atan2(away, -offset.y) + asin(minf(1.0, radius / distance)))
	return angle


func _open_chain(skeleton: Skeleton3D, c: int, legs: Array[Vector4], to_pose: Transform3D, center: Vector3, delta: float) -> void:
	var out := _outwards(skeleton, c, center)
	var across := out.cross(Vector3.UP).normalized()
	var to_rest := to_pose.affine_inverse()
	var swayed: Array[Basis] = []
	for bone: int in _chains[c]:
		swayed.append((to_rest * skeleton.get_bone_global_pose(bone)).basis)
	var from := skeleton.get_bone_global_rest(_chains[c][0]).origin
	var carried := 0.0
	for k: int in _chains[c].size():
		var length := _length(skeleton, c, k)
		var basis := Basis(across, carried * CARRY) * swayed[k]
		var needed := minf(widest, _needed(from, center, out, length, legs) - _slack[c][k])
		_floor[c][k] = maxf(needed, _floor[c][k] - fall_speed * delta)
		var missing := maxf(0.0, _floor[c][k] - _angle(basis.y, out))
		basis = Basis(across, missing) * basis
		carried = carried * CARRY + missing
		skeleton.set_bone_global_pose(_chains[c][k], to_pose * Transform3D(basis, from))
		from += basis.y * length
