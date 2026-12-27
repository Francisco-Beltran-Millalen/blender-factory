extends SceneTree

const TICK := 1.0 / 60.0
const WALL_FACE_X := 38.0
const WALL_TOP_Y := 3.0
const START_GAP_M := 1.5
const MAX_GRAB_S := 1.2
const MIN_CLIMB_SHARE := 0.8
const MAX_TOP_S := 6.0
const MAX_TOE_JUMP_M := 0.15
const TOWARD := Vector3.RIGHT
const RISE_FROM_S := 0.2


class Case:
	var label: String
	var hold_s: float
	var then: Vector3
	var jump: bool

	func _init(label_value: String, hold: float, then_value: Vector3, jump_value: bool = false) -> void:
		label = label_value
		hold_s = hold
		then = then_value
		jump = jump_value


var cases: Array[Case] = [
	Case.new("climb to the top", 4.5, Vector3.ZERO),
	Case.new("climb then come down", 1.2, -TOWARD),
	Case.new("climb then jump off", 1.5, Vector3.ZERO, true),
]
const CASE_S := 9.0
const REST_S := 0.5

var _lab: LabHarness
var _started: bool = false
var _case: int = 0
var _time: float = -REST_S
var _grabbed_at: float = -1.0
var _topped_at: float = -1.0
var _rise_start_y: float = 0.0
var _rise_speed: float = 0.0
var _peak: float = 0.0
var _toe_jump: float = 0.0
var _jump_state: String = ""
var _last_toes: Array[Vector3] = []
var _modes: PackedStringArray = []
var _failures: PackedStringArray = []


func _initialize() -> void:
	_lab = LabHarness.new(self)


func _physics_process(_delta: float) -> bool:
	if not _started:
		if not _lab.ready():
			return false
		_started = true
		var align := _lab.body.skeleton.get_node_or_null("FootAlign") as SkeletonModifier3D
		align.modification_processed.connect(_on_shown)
		_place()
	if _case >= cases.size():
		for failure in _failures:
			print("FAIL ", failure)
		print("CLIMB TRIAL ", "PASS" if _failures.is_empty() else "FAIL (%d)" % _failures.size())
		quit(1 if not _failures.is_empty() else 0)
		return false
	var case := cases[_case]
	var direction := Vector3.ZERO
	if _time >= 0.0:
		direction = TOWARD if _time < case.hold_s else case.then
	var intent := MoveIntent.new(direction, MoveIntent.Gait.WALK, false)
	intent.jump = case.jump and _time >= case.hold_s and _time < case.hold_s + TICK
	_lab.broker.drive(intent)
	_measure(case)
	_time += TICK
	if _time >= CASE_S:
		_report(case)
		_case += 1
		_place()
	return false


func _place() -> void:
	_time = -REST_S
	_grabbed_at = -1.0
	_topped_at = -1.0
	_rise_speed = 0.0
	_peak = 0.0
	_toe_jump = 0.0
	_jump_state = ""
	_modes = []
	_lab.body.global_position = Vector3(WALL_FACE_X - START_GAP_M, 0.0, 0.0)
	_lab.body.rotation.y = -PI / 2.0
	_lab.body.velocity = Vector3.ZERO


func _measure(case: Case) -> void:
	var mode: String = LocomotionState.Mode.keys()[_lab.broker.state.mode]
	if _modes.is_empty() or _modes[-1] != mode:
		_modes.append(mode)
	if _time < 0.0:
		return
	var y := _lab.body.global_position.y
	_peak = maxf(_peak, y)
	var climbing := _lab.broker.state.mode == LocomotionState.Mode.CLIMB
	if climbing and _grabbed_at < 0.0:
		_grabbed_at = _time
	if climbing and _time - _grabbed_at <= RISE_FROM_S:
		_rise_start_y = y
	if climbing and _time < case.hold_s and _time - _grabbed_at > RISE_FROM_S:
		_rise_speed = (y - _rise_start_y) / (_time - _grabbed_at - RISE_FROM_S)
	if _topped_at < 0.0 and y > WALL_TOP_Y - 0.05 and _lab.broker.state.mode == LocomotionState.Mode.GROUND and _lab.body.is_on_floor():
		_topped_at = _time


func _report(case: Case) -> void:
	var end := _lab.body.global_position
	print("CLIMB %-22s grabbed %.2f s  rise %.2f m/s  peak %.2f m  topped %.2f s  ends at (%.2f, %.2f)  toe jump %.1f cm (at %s)  modes %s" % [
		case.label, _grabbed_at, _rise_speed, _peak, _topped_at, end.x, end.y, _toe_jump * 100.0, _jump_state, " > ".join(_modes)])
	if _grabbed_at < 0.0 or _grabbed_at > MAX_GRAB_S:
		_failures.append("%s grabs the wall after %.2f s, over %.1f s" % [case.label, _grabbed_at, MAX_GRAB_S])
		return
	if _rise_speed < MIN_CLIMB_SHARE * _lab.body.tuning.climb_up_m_s:
		_failures.append("%s rises %.2f m/s, under %.0f%% of the climb speed" % [case.label, _rise_speed, MIN_CLIMB_SHARE * 100.0])
	var grounded := _lab.broker.state.mode == LocomotionState.Mode.GROUND and _lab.body.is_on_floor()
	var to_top := case.then == Vector3.ZERO and not case.jump
	if to_top and (_topped_at < 0.0 or _topped_at > MAX_TOP_S or end.x < WALL_FACE_X or not grounded):
		_failures.append("%s does not stand on top of the wall within %.0f s" % [case.label, MAX_TOP_S])
	if not to_top and (not grounded or end.y > 0.05):
		_failures.append("%s does not end standing on the floor" % case.label)
	if _toe_jump > MAX_TOE_JUMP_M:
		_failures.append("%s: a toe jumps %.1f cm in one tick at %s" % [case.label, _toe_jump * 100.0, _jump_state])


func _on_shown() -> void:
	var sk := _lab.body.skeleton
	var inverse := _lab.body.global_transform.affine_inverse()
	var toes: Array[Vector3] = []
	for bone in FootPlacement.TOES:
		toes.append(inverse * (sk.global_transform * sk.get_bone_global_pose(sk.find_bone(bone)).origin))
	if _last_toes.size() == toes.size() and _time > TICK:
		for i in toes.size():
			var jump := toes[i].distance_to(_last_toes[i])
			if jump > _toe_jump:
				_toe_jump = jump
				_jump_state = "%s %.2f s" % [_lab.body.playback().get_current_node(), _time]
	_last_toes = toes
