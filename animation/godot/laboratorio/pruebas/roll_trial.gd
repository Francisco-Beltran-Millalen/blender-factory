extends SceneTree

const TICK := 1.0 / 60.0
const RUN_UP_S := 1.5
const AFTER_S := 2.2
const REST_S := 0.5
const MAX_ENTRY_S := 0.05
const TRAVEL_SHARE := 0.15
const MIN_HEADING_DOT := 0.97
const MAX_RESUME_S := 0.4
const STILL_M_S := 0.05
const MAX_SETTLE_S := 1.0
const MAX_TOE_JUMP_M := 0.17


class Case:
	var label: String
	var gait: MoveIntent.Gait
	var run_up: Vector3
	var roll_toward: Vector3
	var keep_moving: bool

	func _init(label_value: String, gait_value: MoveIntent.Gait, run: Vector3, toward: Vector3, keep: bool) -> void:
		label = label_value
		gait = gait_value
		run_up = run
		roll_toward = toward
		keep_moving = keep


var cases: Array[Case] = [
	Case.new("standing roll", MoveIntent.Gait.JOG, Vector3.ZERO, Vector3.ZERO, false),
	Case.new("jog roll ahead", MoveIntent.Gait.JOG, Vector3.FORWARD, Vector3.FORWARD, true),
	Case.new("run roll to the side", MoveIntent.Gait.RUN, Vector3.FORWARD, Vector3.RIGHT, true),
]

var _lab: LabHarness
var _started: bool = false
var _case: int = 0
var _time: float = -1.0
var _pressed_at: float = -1.0
var _entered_at: float = -1.0
var _recovered_at: float = -1.0
var _resumed_at: float = -1.0
var _settled_at: float = -1.0
var _start: Vector3 = Vector3.ZERO
var _travel: Vector3 = Vector3.ZERO
var _expected_heading: Vector3 = Vector3.FORWARD
var _toe_jump: float = 0.0
var _jump_state: String = ""
var _last_toes: Array[Vector3] = []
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
		_begin()
	if _case >= cases.size():
		for failure in _failures:
			print("FAIL ", failure)
		print("ROLL TRIAL ", "PASS" if _failures.is_empty() else "FAIL (%d)" % _failures.size())
		quit(1 if not _failures.is_empty() else 0)
		return false
	var case := cases[_case]
	var run_up_s := RUN_UP_S if case.run_up != Vector3.ZERO else 0.0
	var direction := Vector3.ZERO
	if _time < run_up_s:
		direction = case.run_up
	elif _pressed_at < 0.0:
		direction = case.roll_toward
	elif case.keep_moving:
		direction = case.roll_toward
	var intent := MoveIntent.new(direction, case.gait, false)
	if _time >= run_up_s and _pressed_at < 0.0 and _time >= 0.0:
		intent.roll = true
		_pressed_at = _time
		_start = _lab.body.global_position
		_expected_heading = case.roll_toward if case.roll_toward != Vector3.ZERO else -_lab.body.global_transform.basis.z
	_lab.broker.drive(intent)
	_measure(case)
	_time += TICK
	if _pressed_at >= 0.0 and _time >= _pressed_at + AFTER_S:
		_report(case)
		_case += 1
		_begin()
	return false


func _begin() -> void:
	_time = -REST_S
	_pressed_at = -1.0
	_entered_at = -1.0
	_recovered_at = -1.0
	_resumed_at = -1.0
	_settled_at = -1.0
	_toe_jump = 0.0
	_jump_state = ""


func _on_shown() -> void:
	var sk := _lab.body.skeleton
	var inverse := _lab.body.global_transform.affine_inverse()
	var toes: Array[Vector3] = []
	for bone in FootPlacement.TOES:
		toes.append(inverse * (sk.global_transform * sk.get_bone_global_pose(sk.find_bone(bone)).origin))
	if _last_toes.size() == toes.size() and _recovered_at >= 0.0:
		for i in toes.size():
			var jump := toes[i].distance_to(_last_toes[i])
			if jump > _toe_jump:
				_toe_jump = jump
				_jump_state = "%s %.2f s" % [_lab.body.playback().get_current_node(), _time - _pressed_at]
	_last_toes = toes


func _measure(case: Case) -> void:
	if _pressed_at < 0.0:
		return
	var rolling := _lab.broker.state.mode == LocomotionState.Mode.ROLL
	if rolling and _entered_at < 0.0 and _lab.body.locomotion_kind() == LocomotionTree.Kind.ROLL:
		_entered_at = _time
	if _entered_at >= 0.0 and _recovered_at < 0.0 and not rolling:
		_recovered_at = _time
		_travel = _lab.body.global_position - _start
		_travel.y = 0.0
	if _recovered_at < 0.0:
		return
	var speed := _lab.body.planar_speed()
	if case.keep_moving:
		if _resumed_at < 0.0 and speed >= 0.5 * _lab.body.clips.speed_m_s.get(GaitClips.GAITS[int(case.gait)], 0.0):
			_resumed_at = _time
	elif speed < STILL_M_S and _settled_at < 0.0:
		_settled_at = _time
	elif speed >= STILL_M_S:
		_settled_at = -1.0


func _report(case: Case) -> void:
	var clip_travel := _lab.body.clip_path(LocomotionTree.ROLL).traveled_at(_lab.body.tuning.roll_recovered_s)
	var heading_dot := _travel.normalized().dot(_expected_heading) if _travel.length() > 0.01 else 0.0
	print("ROLL %-22s entered %.3f s after the press  recovered %.2f s  travel %.2f m (clip %.2f m)  heading dot %.3f  resumed %.2f s  settled %.2f s  toe jump after %.1f cm (at %s)" % [
		case.label, _entered_at - _pressed_at, _recovered_at - _pressed_at, _travel.length(), clip_travel, heading_dot,
		_resumed_at - _recovered_at, _settled_at - _recovered_at, _toe_jump * 100.0, _jump_state])
	if _toe_jump > MAX_TOE_JUMP_M:
		_failures.append("%s: a toe jumps %.1f cm in one tick at %s" % [case.label, _toe_jump * 100.0, _jump_state])
	if _entered_at < 0.0 or _entered_at - _pressed_at > MAX_ENTRY_S:
		_failures.append("%s does not enter the roll within %.2f s" % [case.label, MAX_ENTRY_S])
		return
	if _recovered_at < 0.0:
		_failures.append("%s never recovers from the roll" % case.label)
		return
	if absf(_travel.length() - clip_travel) > TRAVEL_SHARE * clip_travel:
		_failures.append("%s travels %.2f m, not the clip's %.2f m" % [case.label, _travel.length(), clip_travel])
	if heading_dot < MIN_HEADING_DOT:
		_failures.append("%s rolls off the asked heading (dot %.3f)" % [case.label, heading_dot])
	if case.keep_moving and (_resumed_at < 0.0 or _resumed_at - _recovered_at > MAX_RESUME_S):
		_failures.append("%s does not get back to half speed within %.2f s of recovering" % [case.label, MAX_RESUME_S])
	if not case.keep_moving and (_settled_at < 0.0 or _settled_at - _recovered_at > MAX_SETTLE_S):
		_failures.append("%s does not stand still within %.1f s of recovering" % [case.label, MAX_SETTLE_S])
