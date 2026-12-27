extends SceneTree

const TICK := 1.0 / 60.0
const LEAD_S := 2.0
const AFTER_S := 1.5
const SETTLED_M_S := 0.05
const MIN_SHIFT_S := 0.25
const MAX_SHIFT_S := 0.8
const MIN_SLIDE_DEG := 10.0
const MAX_SLIDE_DEG := 60.0
const CLEAR_GROUND := Vector3(40.0, 0.0, -40.0)

var cases: Array = [
	["run to jog", MoveIntent.Gait.RUN, MoveIntent.Gait.JOG, 0.0],
	["jog to walk", MoveIntent.Gait.JOG, MoveIntent.Gait.WALK, 0.0],
	["walk to jog", MoveIntent.Gait.WALK, MoveIntent.Gait.JOG, 0.0],
	["jog to run", MoveIntent.Gait.JOG, MoveIntent.Gait.RUN, 0.0],
	["run turn 90", MoveIntent.Gait.RUN, MoveIntent.Gait.RUN, 90.0],
]

var _lab: LabHarness
var _case: int = 0
var _time: float = -1.0
var _forward: Vector3 = Vector3.ZERO
var _settled_at: float = -1.0
var _slide_deg: float = 0.0
var _failures: PackedStringArray = []


func _initialize() -> void:
	_lab = LabHarness.new(self)


func _physics_process(_delta: float) -> bool:
	if not _lab.ready():
		return false
	_lab.trace(TICK)
	if _case >= cases.size():
		for failure in _failures:
			print("FAIL ", failure)
		print("FEEL TRIAL ", "PASS" if _failures.is_empty() else "FAIL (%d)" % _failures.size())
		quit(1 if not _failures.is_empty() else 0)
		return false
	var entry: Array = cases[_case]
	var turn_deg: float = entry[3]
	var lead_gait: MoveIntent.Gait = entry[1]
	if _time < 0.0:
		if _time == -1.0:
			_lab.body.global_position = CLEAR_GROUND
		_lab.broker.drive(MoveIntent.new(Vector3.ZERO, lead_gait, false))
	else:
		if _forward == Vector3.ZERO:
			var facing := -_lab.body.global_basis.z
			_forward = Vector3(facing.x, 0.0, facing.z).normalized()
		var after := _time >= LEAD_S
		var direction := _forward.rotated(Vector3.UP, deg_to_rad(-turn_deg)) if after else _forward
		var shift_gait: MoveIntent.Gait = entry[2]
		var gait := shift_gait if after else lead_gait
		_lab.broker.drive(MoveIntent.new(direction, gait, false))
		if after:
			_watch(gait)
	_time += TICK
	if _time >= LEAD_S + AFTER_S:
		_report(entry)
		_case += 1
		_time = -1.0
		_forward = Vector3.ZERO
	return false


func _watch(gait: MoveIntent.Gait) -> void:
	var velocity := _lab.driver.velocity
	var target: float = _lab.body.clips.speed_m_s.get(GaitClips.GAITS[int(gait)], 0.0)
	if _settled_at < 0.0 and absf(velocity.length() - target) < SETTLED_M_S:
		_settled_at = _time - LEAD_S
	if velocity.length() > 1.0:
		var facing := -_lab.body.global_basis.z
		_slide_deg = maxf(_slide_deg, rad_to_deg(absf(facing.signed_angle_to(velocity, Vector3.UP))))


func _report(entry: Array) -> void:
	var label: String = entry[0]
	var turn_deg: float = entry[3]
	print("FEEL %-12s settles in %.2f s  slides %.1f deg" % [label, _settled_at, _slide_deg])
	if turn_deg == 0.0 and (_settled_at < MIN_SHIFT_S or _settled_at > MAX_SHIFT_S):
		_failures.append("%s changes speed in %.2f s, outside %.2f-%.2f s" % [label, _settled_at, MIN_SHIFT_S, MAX_SHIFT_S])
	if turn_deg != 0.0 and (_slide_deg < MIN_SLIDE_DEG or _slide_deg > MAX_SLIDE_DEG):
		_failures.append("%s slides %.1f degrees, outside %.0f-%.0f" % [label, _slide_deg, MIN_SLIDE_DEG, MAX_SLIDE_DEG])
	_settled_at = -1.0
	_slide_deg = 0.0
