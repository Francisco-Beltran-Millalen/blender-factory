extends SceneTree

const TICK := 1.0 / 60.0
const FIRST_LIFT_M := 0.02
const MAX_FIRST_LIFT_S := 0.11
const MAX_SETTLE_S := 0.6
const MAX_JOG_STOP_S := 0.5
const JOG_STOP_CASES: Array[String] = ["jog hold", "jog lock on release"]
const SETTLED_LOCK_M := 0.03
const SETTLED_SPEED_M_S := 0.05
const MAX_REST_LEAN_DEG := 8.0
const STOPPED_M_S := 0.05
const MAX_BODY_STOP_S: Dictionary[MoveIntent.Gait, float] = {MoveIntent.Gait.WALK: 0.1, MoveIntent.Gait.JOG: 0.17, MoveIntent.Gait.RUN: 0.25}
const MAX_COAST_M: Dictionary[MoveIntent.Gait, float] = {MoveIntent.Gait.WALK: 0.05, MoveIntent.Gait.JOG: 0.3, MoveIntent.Gait.RUN: 0.7}

var cases: Array = [
	["walk tap 0.15", MoveIntent.Gait.WALK, 0.15],
	["walk tap 0.3", MoveIntent.Gait.WALK, 0.3],
	["jog tap 0.15", MoveIntent.Gait.JOG, 0.15],
	["jog tap 0.3", MoveIntent.Gait.JOG, 0.3],
	["run tap 0.15", MoveIntent.Gait.RUN, 0.15],
	["run tap 0.3", MoveIntent.Gait.RUN, 0.3],
	["walk hold", MoveIntent.Gait.WALK, 2.0],
	["jog hold", MoveIntent.Gait.JOG, 2.0],
	["run hold", MoveIntent.Gait.RUN, 2.0],
	["jog lock on release", MoveIntent.Gait.JOG, 2.0, true],
]
const REST_S := 1.5

var _lab: LabHarness
var _started: bool = false
var _case: int = 0
var _time: float = 0.0
var _start: Vector3
var _first_lift: float = -1.0
var _settled_at: float = -1.0
var _max_lean: float = 0.0
var _released_at: Vector3
var _stopped_at: float = -1.0
var _distances: Dictionary = {}
var _failures: PackedStringArray = []


func _initialize() -> void:
	_lab = LabHarness.new(self)


func _physics_process(_delta: float) -> bool:
	if not _started:
		if not _lab.ready():
			return false
		_started = true
		_time = -1.0
	_lab.trace(TICK)
	if _case >= cases.size():
		_finish()
		return false
	var entry: Array = cases[_case]
	var gait: MoveIntent.Gait = entry[1]
	var press: float = entry[2]
	if _time < 0.0:
		_lab.broker.drive(MoveIntent.new(Vector3.ZERO, gait, false))
		_time += TICK
		if _time >= 0.0:
			_begin()
		return false
	var pressing := _time < press
	var lock_on_release: bool = entry.size() > 3 and entry[3]
	_lab.broker.drive(MoveIntent.new(Vector3(0.0, 0.0, -1.0) if pressing else Vector3.ZERO, gait, lock_on_release and not pressing))
	_measure(pressing)
	_time += TICK
	if _time >= press + REST_S:
		_report(entry)
		_case += 1
		_time = -1.0
	return false


func _begin() -> void:
	_start = _lab.body.global_position
	_first_lift = -1.0
	_settled_at = -1.0
	_stopped_at = -1.0
	_max_lean = 0.0


func _measure(pressing: bool) -> void:
	if pressing:
		_released_at = _lab.body.global_position
	elif _stopped_at < 0.0 and _lab.body.planar_speed() < STOPPED_M_S:
		_stopped_at = _time
	var feet := _lab.body.feet
	var lift := maxf(feet.height_above_rest(FootContacts.Foot.LEFT), feet.height_above_rest(FootContacts.Foot.RIGHT))
	if _first_lift < 0.0 and lift > FIRST_LIFT_M:
		_first_lift = _time
	_max_lean = maxf(_max_lean, _lab.lean_deg())
	var still := _lab.body.planar_speed() < SETTLED_SPEED_M_S and _lab.worst_lock() < SETTLED_LOCK_M and lift < FIRST_LIFT_M
	if pressing or not still:
		_settled_at = -1.0
	elif _settled_at < 0.0:
		_settled_at = _time


func _report(entry: Array) -> void:
	var label: String = entry[0]
	var press: float = entry[2]
	var at := _lab.body.global_position
	var moved := Vector2(at.x - _start.x, at.z - _start.z).length()
	_distances[label] = moved
	var settle := _settled_at - press if _settled_at >= 0.0 else INF
	var body_stop := _stopped_at - press if _stopped_at >= 0.0 else INF
	var coast := Vector2(at.x - _released_at.x, at.z - _released_at.z).length()
	var rest_lean := _lab.lean_deg()
	print("BEHAVIOR %-14s first lift %.3f s  moved %.2f m  coast %.2f m  body stops %.2f s  feet settle %.2f s after release  lean max %.1f end %.1f deg" % [
		label, _first_lift, moved, coast, body_stop, settle, _max_lean, rest_lean])
	if _first_lift < 0.0 or _first_lift > MAX_FIRST_LIFT_S:
		_failures.append("%s lifts its first foot after %.3f s" % [label, _first_lift])
	var gait: MoveIntent.Gait = entry[1]
	if body_stop > MAX_BODY_STOP_S[gait]:
		_failures.append("%s: the body takes %.2f s to stop after release" % [label, body_stop])
	if coast > MAX_COAST_M[gait]:
		_failures.append("%s: the body coasts %.2f m after release" % [label, coast])
	if settle > (MAX_JOG_STOP_S if JOG_STOP_CASES.has(label) else MAX_SETTLE_S):
		_failures.append("%s takes %.2f s to stand still with its feet in place" % [label, settle])
	if rest_lean > MAX_REST_LEAN_DEG:
		_failures.append("%s rests leaning %.1f degrees" % [label, rest_lean])


func _finish() -> void:
	for gait: String in ["walk", "jog", "run"]:
		var short: float = _distances.get("%s tap 0.15" % gait, 0.0)
		var long: float = _distances.get("%s tap 0.3" % gait, 0.0)
		if short >= long:
			_failures.append("%s: a 0.15 s tap moves %.2f m, not less than a 0.3 s tap (%.2f m)" % [gait, short, long])
	for failure in _failures:
		print("FAIL ", failure)
	print("BEHAVIOR TRIAL ", "PASS" if _failures.is_empty() else "FAIL (%d)" % _failures.size())
	quit(1 if not _failures.is_empty() else 0)
