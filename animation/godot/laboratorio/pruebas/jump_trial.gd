extends SceneTree

const TICK := 1.0 / 60.0
const MAX_LIFTOFF_S := 0.22
const HEIGHT_SHARE := 0.15
const MAX_SETTLE_S := 0.8
const KEPT_SPEED_SHARE := 0.9
const MAX_RESUME_S := 0.25
const MIN_AIR_TURN_M_S := 3.0
const MAX_TOE_JUMP_M := 0.15
const MAX_RUN_TOE_JUMP_M := 0.18
const LANDING_WINDOW_S := 0.2
const AIRBORNE_M := 0.02
const STILL_M_S := 0.05


class Case:
	var label: String
	var run_up_s: float
	var gait: MoveIntent.Gait
	var air_direction: Vector3
	var drop_m: float
	var takeoff: String

	func _init(label_value: String, run_up: float, gait_value: MoveIntent.Gait, air: Vector3, drop: float, takeoff_clip: String) -> void:
		takeoff = takeoff_clip
		label = label_value
		run_up_s = run_up
		gait = gait_value
		air_direction = air
		drop_m = drop


var cases: Array[Case] = [
	Case.new("standing jump", 0.0, MoveIntent.Gait.JOG, Vector3.ZERO, 0.0, String(LocomotionTree.TAKEOFF)),
	Case.new("running jump", 2.0, MoveIntent.Gait.RUN, Vector3.FORWARD, 0.0, "run-jump"),
	Case.new("jog jump", 2.0, MoveIntent.Gait.JOG, Vector3.FORWARD, 0.0, "jog-jump"),
	Case.new("jog jump turned back", 2.0, MoveIntent.Gait.JOG, Vector3.BACK, 0.0, "jog-jump"),
	Case.new("fall from a ledge", 0.0, MoveIntent.Gait.JOG, Vector3.ZERO, 1.5, String(LocomotionTree.AIR)),
]
const AFTER_S := 2.5
const REST_S := 0.5

var _lab: LabHarness
var _started: bool = false
var _case: int = 0
var _time: float = -1.0
var _floor_y: float = 0.0
var _pressed_at: float = -1.0
var _left_at: float = -1.0
var _landed_at: float = -1.0
var _settled_at: float = -1.0
var _resumed_at: float = -1.0
var _peak: float = 0.0
var _takeoff_speed: float = 0.0
var _air_low: float = INF
var _toe_jump: float = 0.0
var _jump_state: String = ""
var _last_toes: Array[Vector3] = []
var _states: PackedStringArray = []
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
		print("JUMP TRIAL ", "PASS" if _failures.is_empty() else "FAIL (%d)" % _failures.size())
		quit(1 if not _failures.is_empty() else 0)
		return false
	var case := cases[_case]
	if _time < 0.0:
		_lab.broker.drive(MoveIntent.new(Vector3.ZERO, case.gait, false))
		_time += TICK
		return false
	var running := _time < case.run_up_s
	var direction := Vector3.FORWARD if running else (case.air_direction if _pressed_at >= 0.0 else Vector3.ZERO)
	var intent := MoveIntent.new(direction, case.gait, false)
	intent.jump = case.drop_m == 0.0 and _pressed_at < 0.0 and not running and _time >= case.run_up_s
	if intent.jump or (case.drop_m > 0.0 and _pressed_at < 0.0):
		if case.drop_m > 0.0:
			_lab.body.global_position.y += case.drop_m
		_pressed_at = _time
		_takeoff_speed = _lab.body.planar_speed()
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
	_left_at = -1.0
	_landed_at = -1.0
	_settled_at = -1.0
	_resumed_at = -1.0
	_peak = 0.0
	_air_low = INF
	_toe_jump = 0.0
	_jump_state = ""
	_states = []
	_floor_y = 0.0


func _measure(case: Case) -> void:
	var state := String(_lab.driver.state) if _lab.broker.state.mode == LocomotionState.Mode.GROUND else String(_lab.body.playback().get_current_node())
	if _states.is_empty() or _states[-1] != state:
		_states.append(state)
	if _pressed_at < 0.0:
		return
	var height := _lab.body.global_position.y - _floor_y
	var on_floor := _lab.body.is_on_floor()
	if _left_at < 0.0 and height > AIRBORNE_M:
		_left_at = _time
	if _left_at >= 0.0 and _landed_at < 0.0:
		_peak = maxf(_peak, height)
		_air_low = minf(_air_low, Vector3(_lab.body.velocity.x, 0.0, _lab.body.velocity.z).dot(Vector3.FORWARD))
		if on_floor and _time > _left_at + TICK:
			_landed_at = _time
	if _landed_at < 0.0:
		return
	var speed := _lab.body.planar_speed()
	if case.air_direction == Vector3.ZERO:
		if speed < STILL_M_S and _settled_at < 0.0:
			_settled_at = _time
		elif speed >= STILL_M_S:
			_settled_at = -1.0
	elif _resumed_at < 0.0 and speed >= 0.5 * _lab.body.clips.speed_m_s.get(GaitClips.GAITS[int(case.gait)], 0.0):
		_resumed_at = _time


func _report(case: Case) -> void:
	var expected := _lab.body.tuning.jump_height_m
	print("JUMP %-22s left the floor %.3f s after the press  peak %.2f m  landed %.2f s  settled %.2f s  resumed %.2f s  air low %.2f m/s  toe jump %.1f cm (at %s)  states %s" % [
		case.label, _left_at - _pressed_at, _peak, _landed_at - _pressed_at, _settled_at - _landed_at, _resumed_at - _landed_at,
		_air_low, _toe_jump * 100.0, _jump_state, " > ".join(_states)])
	var took_off := false
	for state in _states:
		took_off = took_off or state.begins_with(case.takeoff)
	if not took_off:
		_failures.append("%s never plays %s" % [case.label, case.takeoff])
	if _landed_at < 0.0:
		_failures.append("%s never lands" % case.label)
		return
	if case.drop_m == 0.0:
		if _left_at - _pressed_at > MAX_LIFTOFF_S:
			_failures.append("%s leaves the floor %.3f s after the press, over %.2f s" % [case.label, _left_at - _pressed_at, MAX_LIFTOFF_S])
		if absf(_peak - expected) > HEIGHT_SHARE * expected:
			_failures.append("%s peaks at %.2f m, not %.2f m" % [case.label, _peak, expected])
	if case.air_direction == Vector3.ZERO and (_settled_at < 0.0 or _settled_at - _landed_at > MAX_SETTLE_S):
		_failures.append("%s does not stand still within %.1f s of landing" % [case.label, MAX_SETTLE_S])
	if case.air_direction == Vector3.FORWARD:
		if _air_low < KEPT_SPEED_SHARE * _takeoff_speed:
			_failures.append("%s drops to %.2f m/s in the air from %.2f m/s" % [case.label, _air_low, _takeoff_speed])
		if _resumed_at < 0.0 or _resumed_at - _landed_at > MAX_RESUME_S:
			_failures.append("%s does not get back to half speed within %.2f s of landing" % [case.label, MAX_RESUME_S])
	if case.air_direction == Vector3.BACK and _takeoff_speed - _air_low < MIN_AIR_TURN_M_S:
		_failures.append("%s only slows %.2f m/s in the air toward the pressed side" % [case.label, _takeoff_speed - _air_low])
	if _toe_jump > (MAX_RUN_TOE_JUMP_M if case.takeoff == "run-jump" else MAX_TOE_JUMP_M):
		_failures.append("%s: a toe jumps %.1f cm in one tick at %s" % [case.label, _toe_jump * 100.0, _jump_state])


func _on_shown() -> void:
	var sk := _lab.body.skeleton
	var inverse := _lab.body.global_transform.affine_inverse()
	var toes: Array[Vector3] = []
	for bone in FootPlacement.TOES:
		toes.append(inverse * (sk.global_transform * sk.get_bone_global_pose(sk.find_bone(bone)).origin))
	var after_landing := _landed_at >= 0.0 and _time - _landed_at > LANDING_WINDOW_S
	if _last_toes.size() == toes.size() and _pressed_at >= 0.0 and not after_landing:
		for i in toes.size():
			var jump := toes[i].distance_to(_last_toes[i])
			if jump > _toe_jump:
				_toe_jump = jump
				_jump_state = "%s %.2f s" % [_lab.body.playback().get_current_node(), _time - _pressed_at]
	_last_toes = toes
