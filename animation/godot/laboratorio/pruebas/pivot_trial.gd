extends SceneTree

const TICK := 1.0 / 60.0
const REST_S := 1.0
const AFTER_S := 1.2
const MAX_SIDEWAYS_M := 0.35
const CLEAR_GROUND := Vector3(-40.0, 0.0, 40.0)
const MAX_TOE_JUMP_M := 0.15
const MAX_HIPS_JUMP_DEG := 8.0

var cases: Array = [
	["jog reverse", MoveIntent.Gait.JOG, 2.0, 0, 180.0, true],
	["jog reverse gap 2", MoveIntent.Gait.JOG, 2.0, 2, 180.0, true],
	["jog reverse gap 5", MoveIntent.Gait.JOG, 2.0, 5, 180.0, true],
	["jog reverse gap 10", MoveIntent.Gait.JOG, 2.0, 10, 180.0, true],
	["jog reverse gap 20", MoveIntent.Gait.JOG, 2.0, 20, 180.0, true],
	["jog start reverse 0.1", MoveIntent.Gait.JOG, 0.1, 0, 180.0, false],
	["jog start reverse 0.25", MoveIntent.Gait.JOG, 0.25, 0, 180.0, false],
	["jog start reverse 0.4", MoveIntent.Gait.JOG, 0.4, 0, 180.0, false],
	["jog reverse 150", MoveIntent.Gait.JOG, 2.0, 3, 150.0, true],
	["run reverse", MoveIntent.Gait.RUN, 2.0, 0, 180.0, true],
	["run reverse gap 5", MoveIntent.Gait.RUN, 2.0, 5, 180.0, true],
	["run reverse gap 10", MoveIntent.Gait.RUN, 2.0, 10, 180.0, true],
	["walk reverse", MoveIntent.Gait.WALK, 2.0, 0, 180.0, false],
]

var _lab: LabHarness
var _case: int = 0
var _time: float = -REST_S
var _forward: Vector3 = Vector3.ZERO
var _origin: Vector3 = Vector3.ZERO
var _sideways: float = 0.0
var _overshoot: float = 0.0
var _states: PackedStringArray = []
var _failures: PackedStringArray = []
var _watching: bool = false
var _turning: bool = false
var _toe_jump: float = 0.0
var _jump_at: String = ""
var _hips_jump: float = 0.0
var _last_toes: Array[Vector3] = []
var _last_hips: Basis = Basis.IDENTITY


func _initialize() -> void:
	_lab = LabHarness.new(self)


func _physics_process(_delta: float) -> bool:
	if not _lab.ready():
		return false
	if not _watching:
		_watching = true
		var align := _lab.body.skeleton.get_node_or_null("FootAlign") as SkeletonModifier3D
		align.modification_processed.connect(_on_shown)
	_lab.trace(TICK)
	if _case >= cases.size():
		for failure in _failures:
			print("FAIL ", failure)
		print("PIVOT TRIAL ", "PASS" if _failures.is_empty() else "FAIL (%d)" % _failures.size())
		quit(1 if not _failures.is_empty() else 0)
		return false
	var entry: Array = cases[_case]
	var gait: MoveIntent.Gait = entry[1]
	var lead: float = entry[2]
	var gap_ticks: int = entry[3]
	var turn_deg: float = entry[4]
	var gap_s := gap_ticks * TICK
	var turn := deg_to_rad(turn_deg)
	if _time < 0.0:
		_turning = false
		if _time == -REST_S:
			_lab.body.global_position = CLEAR_GROUND
		_lab.broker.drive(MoveIntent.new(Vector3.ZERO, gait, false))
	else:
		if _forward == Vector3.ZERO:
			var facing := -_lab.body.global_basis.z
			_forward = Vector3(facing.x, 0.0, facing.z).normalized()
		var wanted := _forward
		if _time >= lead + gap_s:
			wanted = _forward.rotated(Vector3.UP, turn)
		elif _time >= lead:
			wanted = Vector3.ZERO
		_lab.broker.drive(MoveIntent.new(wanted, gait, false))
		_turning = _time >= lead
		if _turning:
			_watch(_forward.rotated(Vector3.UP, turn))
		else:
			_origin = _lab.body.global_position
	_time += TICK
	if _time >= lead + gap_s + AFTER_S:
		_report(entry)
		_case += 1
		_time = -REST_S
		_forward = Vector3.ZERO
	return false


func _watch(wanted: Vector3) -> void:
	var state := String(_lab.driver.state)
	if _states.is_empty() or _states[-1] != state:
		_states.append(state)
	var offset := _lab.body.global_position - _origin
	offset.y = 0.0
	_sideways = maxf(_sideways, absf(offset.dot(wanted.cross(Vector3.UP))))
	_overshoot = maxf(_overshoot, offset.dot(_forward))


func _on_shown() -> void:
	var sk := _lab.body.skeleton
	var inverse := _lab.body.global_transform.affine_inverse()
	var toes: Array[Vector3] = []
	for bone in FootPlacement.TOES:
		toes.append(inverse * (sk.global_transform * sk.get_bone_global_pose(sk.find_bone(bone)).origin))
	var hips := sk.get_bone_global_pose(sk.find_bone(FootPlacement.HIPS)).basis.orthonormalized()
	if _turning and _last_toes.size() == toes.size():
		for i in toes.size():
			var jump := toes[i].distance_to(_last_toes[i])
			if jump > _toe_jump:
				_toe_jump = jump
				_jump_at = "%s %.3f" % [_lab.driver.state, _lab.body.playback().get_current_play_position()]
		_hips_jump = maxf(_hips_jump, rad_to_deg(_last_hips.get_rotation_quaternion().angle_to(hips.get_rotation_quaternion())))
	_last_toes = toes
	_last_hips = hips


func _report(entry: Array) -> void:
	var label: String = entry[0]
	print("PIVOT %-22s sideways %.2f m  overshoot %.2f m  toe jump %.1f cm (at %s)  hips jump %.1f deg  states %s" % [
		label, _sideways, _overshoot, _toe_jump * 100.0, _jump_at, _hips_jump, " > ".join(_states)])
	if _sideways > MAX_SIDEWAYS_M:
		_failures.append("%s swings %.2f m sideways instead of turning in place" % [label, _sideways])
	if _toe_jump > MAX_TOE_JUMP_M:
		_failures.append("%s: a toe jumps %.1f cm in one tick at %s" % [label, _toe_jump * 100.0, _jump_at])
	if _hips_jump > MAX_HIPS_JUMP_DEG:
		_failures.append("%s: the hips turn %.1f degrees in one tick" % [label, _hips_jump])
	var must_pivot: bool = entry[5]
	if must_pivot and not Array(_states).any(func(state: String) -> bool: return state.contains("-pivot")):
		_failures.append("%s reverses without a pivot: %s" % [label, " > ".join(_states)])
	_toe_jump = 0.0
	_hips_jump = 0.0
	_sideways = 0.0
	_overshoot = 0.0
	_states = []
