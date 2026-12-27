class_name GroundVelocity
extends RefCounted

var tuning: LabTuning
var clips: GaitClips
var _shifting: bool = false
var _last_gait: StringName = &""


func _init(lab_tuning: LabTuning, gait_clips: GaitClips) -> void:
	tuning = lab_tuning
	clips = gait_clips


func next(velocity: Vector3, wanted: Vector3, gait: StringName, locked: bool, delta: float) -> Vector3:
	var speed := velocity.length()
	var wanted_speed := wanted.length()
	_track_shift(speed, wanted_speed, gait, locked)
	var rate := _rate(velocity, wanted)
	if locked or wanted_speed < 0.01 or not turning_along(velocity, wanted):
		return velocity.move_toward(wanted, rate * delta)
	var angle := (velocity / speed).signed_angle_to(wanted / wanted_speed, Vector3.UP)
	var limit := minf(turn_limit(speed, delta), tuning.grip_m_s2 / speed * delta)
	var heading := (velocity / speed).rotated(Vector3.UP, clampf(angle, -limit, limit))
	return heading * move_toward(speed, wanted_speed, rate * delta)


func skidding(velocity: Vector3, wanted: Vector3, forward: Vector3, locked: bool) -> bool:
	var speed := velocity.length()
	if speed - wanted.length() > tuning.brake_skid_m_s:
		return true
	if locked or speed < speed_of(GaitClips.JOG):
		return false
	return absf(forward.signed_angle_to(velocity, Vector3.UP)) > deg_to_rad(tuning.slide_skid_deg)


func turning_along(velocity: Vector3, toward: Vector3) -> bool:
	if velocity.length() < 0.1 or toward.length() < 0.01:
		return false
	return absf(velocity.signed_angle_to(toward, Vector3.UP)) <= deg_to_rad(tuning.skid_angle_deg)


func turn_limit(speed: float, delta: float) -> float:
	var rate := lerpf(tuning.start_turn_rate_deg_s, tuning.turn_rate_deg_s, smoothstep(0.0, speed_of(GaitClips.JOG), speed))
	return deg_to_rad(rate) * delta


func speed_of(gait: StringName) -> float:
	return clips.speed_m_s.get(gait, 0.0)


func _rate(velocity: Vector3, wanted: Vector3) -> float:
	var speed := velocity.length()
	var wanted_speed := wanted.length()
	if wanted_speed < 0.01 or velocity.dot(wanted) < 0.0:
		return tuning.ground_decel_m_s2
	if _shifting:
		return tuning.gait_change_m_s2
	if wanted_speed <= speed:
		return tuning.ground_decel_m_s2
	return tuning.ground_accel_m_s2 * (1.0 - tuning.accel_ease * speed / wanted_speed)


func _track_shift(speed: float, wanted_speed: float, gait: StringName, locked: bool) -> void:
	if gait != _last_gait and _last_gait != &"" and gait != &"" and speed >= tuning.start_max_speed_m_s:
		_shifting = true
	if absf(wanted_speed - speed) < 0.01 or gait == &"" or locked:
		_shifting = false
	_last_gait = gait
