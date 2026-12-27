class_name FootLock
extends RefCounted

enum Phase { SWING, PLANTED, SKID, SETTLE }

var offset: Vector3 = Vector3.ZERO
var anchor: Vector3 = Vector3.ZERO

var _planted: bool = false
var _skidding: bool = false
var _skidded: bool = false
var _swing_from: Vector3 = Vector3.ZERO
var _swing_elapsed: float = 0.0
var _swing_seconds: float
var _settle_from: Vector3 = Vector3.ZERO
var _settle_elapsed: float = -1.0


func _init(tuning: LabTuning) -> void:
	_swing_seconds = tuning.foot_swing_initial_s


func phase() -> Phase:
	if settling():
		return Phase.SETTLE
	if _skidding:
		return Phase.SKID
	return Phase.PLANTED if _planted else Phase.SWING


func describe() -> String:
	var name: String = Phase.keys()[phase()]
	return "%s %.1f cm" % [name.to_lower(), offset.length() * 100.0]


func settling() -> bool:
	return _settle_elapsed >= 0.0


func update(toe: Vector3, down: bool, skid: bool, still_seconds: float, other: FootLock, tuning: LabTuning, delta: float) -> void:
	_skidding = down and (_skidding or skid)
	_skidded = _skidded or _skidding
	var flat := Vector3(toe.x, 0.0, toe.z)
	if not down or _skidding:
		_swing(tuning, delta)
		return
	if not _planted:
		_land(flat, tuning)
	if _settle(flat, still_seconds, other, tuning, delta):
		return
	var pull := anchor - flat
	if pull.length() > tuning.foot_lock_max_m:
		pull = pull.limit_length(tuning.foot_lock_max_m)
		anchor = flat + pull
	offset = pull


func lift(tuning: LabTuning) -> float:
	if not settling():
		return 0.0
	return tuning.settle_lift_m * sin(PI * clampf(_settle_elapsed / tuning.settle_step_s, 0.0, 1.0))


func turn(rotation: Basis, origin: Vector3, last_origin: Vector3) -> void:
	anchor = origin + rotation * (anchor - last_origin) - (origin - last_origin)


func _swing(tuning: LabTuning, delta: float) -> void:
	_settle_elapsed = -1.0
	if _planted:
		_planted = false
		_swing_from = offset
		_swing_elapsed = 0.0
	_swing_elapsed += delta
	var progress := clampf(_swing_elapsed / maxf(_swing_seconds, tuning.foot_swing_min_s), 0.0, 1.0)
	offset = _swing_from * (1.0 - smoothstep(0.0, 1.0, progress))


func _land(flat: Vector3, tuning: LabTuning) -> void:
	var learn := not _skidded and _swing_elapsed >= tuning.foot_swing_min_s and _swing_elapsed <= tuning.foot_swing_max_s
	if learn:
		_swing_seconds = tuning.foot_swing_share * _swing_elapsed
	_skidded = false
	anchor = flat + offset
	_planted = true


func _settle(flat: Vector3, still_seconds: float, other: FootLock, tuning: LabTuning, delta: float) -> bool:
	if not settling():
		var stuck := offset.length() > tuning.settle_lock_m and offset.length() >= other.offset.length()
		if not stuck or still_seconds < tuning.settle_delay_s or other.settling():
			return false
		_settle_from = offset
		_settle_elapsed = 0.0
	_settle_elapsed += delta
	var progress := clampf(_settle_elapsed / tuning.settle_step_s, 0.0, 1.0)
	offset = _settle_from * (1.0 - smoothstep(0.0, 1.0, progress))
	anchor = flat + offset
	if progress >= 1.0:
		_settle_elapsed = -1.0
	return true
