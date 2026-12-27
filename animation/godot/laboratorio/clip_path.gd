class_name ClipPath
extends RefCounted

const SAMPLE_S := 1.0 / 120.0

var times: PackedFloat32Array = []
var traveled: PackedFloat32Array = []
var yaws: PackedFloat32Array = []


static func measure(animation: Animation, track_path: NodePath, basis: Basis) -> ClipPath:
	var path := ClipPath.new()
	var position_track := animation.find_track(track_path, Animation.TYPE_POSITION_3D) if animation != null else -1
	if position_track < 0:
		push_error("no root track '%s' to measure" % track_path)
		path.times.append(0.0)
		path.traveled.append(0.0)
		path.yaws.append(0.0)
		return path
	var rotation_track := animation.find_track(track_path, Animation.TYPE_ROTATION_3D)
	var model_turn := basis.get_rotation_quaternion()
	var samples := ceili(animation.length / SAMPLE_S)
	var previous_point := Vector3.ZERO
	var previous_rotation := Quaternion.IDENTITY
	var sum := 0.0
	var turned := 0.0
	for i in samples + 1:
		var at := minf(i * SAMPLE_S, animation.length)
		var point := basis * animation.position_track_interpolate(position_track, at)
		point.y = 0.0
		var rotation := animation.rotation_track_interpolate(rotation_track, at) if rotation_track >= 0 else Quaternion.IDENTITY
		if i > 0:
			sum += point.distance_to(previous_point)
			var step := model_turn * (previous_rotation.inverse() * rotation) * model_turn.inverse()
			turned += Basis(step).get_euler().y
		path.times.append(at)
		path.traveled.append(sum)
		path.yaws.append(turned)
		previous_point = point
		previous_rotation = rotation
	return path


func total() -> float:
	return traveled[-1]


func traveled_at(seconds: float) -> float:
	return _sample(traveled, seconds)


func yaw_at(seconds: float) -> float:
	return _sample(yaws, seconds)


func speed_at(seconds: float) -> float:
	var i := clampi(floori(seconds / SAMPLE_S), 0, times.size() - 2)
	if i < 0:
		return 0.0
	return (traveled[i + 1] - traveled[i]) / maxf(times[i + 1] - times[i], 0.0001)


func time_at(distance: float) -> float:
	var i := traveled.bsearch(distance, true)
	if i <= 0:
		return times[0]
	if i >= traveled.size():
		return times[-1]
	var share := (distance - traveled[i - 1]) / (traveled[i] - traveled[i - 1])
	return lerpf(times[i - 1], times[i], share)


func _sample(values: PackedFloat32Array, seconds: float) -> float:
	var i := clampi(floori(seconds / SAMPLE_S), 0, times.size() - 1)
	if i >= times.size() - 1:
		return values[-1]
	var share := clampf((seconds - times[i]) / maxf(times[i + 1] - times[i], 0.0001), 0.0, 1.0)
	return lerpf(values[i], values[i + 1], share)
