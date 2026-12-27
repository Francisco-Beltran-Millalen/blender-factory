extends SceneTree

const TICK := 1.0 / 60.0
const ARRIVED_SHARE := 0.5
const SETTLED_TICKS := 20

const MAX_TOE_JUMP_M := 0.15
const MAX_HIPS_JUMP_DEG := 8.0
const MIN_MASH_GAIN_M_S := 3.0

var phases: Array = [
	["lock settle", 1.0, 0.0, true, MoveIntent.Gait.JOG, INF],
	["strafe left", 1.5, -1.0, true, MoveIntent.Gait.JOG, 0.15],
	["strafe right", 1.5, 1.0, true, MoveIntent.Gait.JOG, 0.15],
	["strafe left again", 1.5, -1.0, true, MoveIntent.Gait.JOG, 0.15],
	["mash right 1", 0.15, 1.0, true, MoveIntent.Gait.JOG, INF],
	["mash left 1", 0.15, -1.0, true, MoveIntent.Gait.JOG, INF],
	["mash right 2", 0.15, 1.0, true, MoveIntent.Gait.JOG, INF],
	["mash left 2", 0.15, -1.0, true, MoveIntent.Gait.JOG, INF],
	["mash right 3", 0.15, 1.0, true, MoveIntent.Gait.JOG, INF],
	["mash left 3", 0.15, -1.0, true, MoveIntent.Gait.JOG, INF],
	["unlock rest", 1.5, 0.0, false, MoveIntent.Gait.JOG, INF],
	["jog left", 2.0, -1.0, false, MoveIntent.Gait.JOG, 0.25],
	["jog right", 2.0, 1.0, false, MoveIntent.Gait.JOG, 0.45],
	["jog left again", 2.0, -1.0, false, MoveIntent.Gait.JOG, 0.45],
	["jog flick right", 0.2, 1.0, false, MoveIntent.Gait.JOG, INF],
	["jog left after flick", 2.0, -1.0, false, MoveIntent.Gait.JOG, 0.45],
	["run rest", 1.5, 0.0, false, MoveIntent.Gait.RUN, INF],
	["run left", 2.0, -1.0, false, MoveIntent.Gait.RUN, 0.25],
	["run right", 2.0, 1.0, false, MoveIntent.Gait.RUN, 0.6],
]

var _lab: LabHarness
var _watching: bool = false
var _index: int = 0
var _time: float = 0.0
var _side: Vector3 = Vector3.RIGHT
var _alongs: PackedFloat64Array = []
var _slowest: float = INF
var _top_speed: float = 0.0
var _toe_jump: float = 0.0
var _jump_at: String = ""
var _hips_jump: float = 0.0
var _last_toes: Array[Vector3] = []
var _last_hips: Basis = Basis.IDENTITY
var _states: PackedStringArray = []
var _failures: PackedStringArray = []


func _initialize() -> void:
	_lab = LabHarness.new(self)


func _physics_process(_delta: float) -> bool:
	if not _watching:
		if not _lab.ready():
			return false
		_watching = true
		var align := _lab.body.skeleton.get_node_or_null("FootAlign") as SkeletonModifier3D
		align.modification_processed.connect(_on_shown)
	_lab.trace(TICK)
	if _index >= phases.size():
		for failure in _failures:
			print("FAIL ", failure)
		print("REVERSAL TRIAL ", "PASS" if _failures.is_empty() else "FAIL (%d)" % _failures.size())
		quit(1 if not _failures.is_empty() else 0)
		return false
	var phase: Array = phases[_index]
	var heading: float = phase[2]
	var locked: bool = phase[3]
	var gait: MoveIntent.Gait = phase[4]
	if _index == 1 and _time == 0.0:
		var forward := -_lab.body.global_basis.z
		_side = Vector3(forward.x, 0.0, forward.z).normalized().cross(Vector3.UP)
	var side := _side if locked else Vector3.RIGHT
	_lab.broker.drive(MoveIntent.new(side * heading, gait, locked))
	_measure(side * heading)
	_time += TICK
	if _time >= phase[1]:
		_report(phase)
		_index += 1
		_time = 0.0
	return false


func _measure(wanted: Vector3) -> void:
	var state := String(_lab.driver.state)
	if _states.is_empty() or _states[-1] != state:
		_states.append(state)
	if wanted == Vector3.ZERO:
		return
	var velocity := _lab.body.last_root_step / TICK
	var along := velocity.dot(wanted)
	_top_speed = maxf(_top_speed, along)
	_slowest = minf(_slowest, velocity.length())
	_alongs.append(along)


func _arrived_at() -> float:
	if _alongs.size() < SETTLED_TICKS:
		return -1.0
	var settled := 0.0
	for along in _alongs.slice(-SETTLED_TICKS):
		settled += along / SETTLED_TICKS
	for i in _alongs.size():
		if _alongs[i] > ARRIVED_SHARE * settled:
			return i * TICK
	return -1.0


func _on_shown() -> void:
	var sk := _lab.body.skeleton
	var inverse := _lab.body.global_transform.affine_inverse()
	var toes: Array[Vector3] = []
	for bone in FootPlacement.TOES:
		toes.append(inverse * (sk.global_transform * sk.get_bone_global_pose(sk.find_bone(bone)).origin))
	var hips := sk.get_bone_global_pose(sk.find_bone(FootPlacement.HIPS)).basis.orthonormalized()
	if _last_toes.size() == toes.size():
		for i in toes.size():
			var jump := toes[i].distance_to(_last_toes[i])
			if jump > _toe_jump:
				_toe_jump = jump
				_jump_at = "%s %.3f" % [_lab.driver.state, _lab.body.playback().get_current_play_position()]
		_hips_jump = maxf(_hips_jump, rad_to_deg(_last_hips.get_rotation_quaternion().angle_to(hips.get_rotation_quaternion())))
	_last_toes = toes
	_last_hips = hips


func _report(phase: Array) -> void:
	print("REVERSAL %-18s reached half speed after %5.2f s  slowest %.2f m/s  top %.2f m/s  toe jump %.1f cm/tick (at %s)  hips jump %.1f deg/tick  states %s" % [
		phase[0], _arrived_at(), _slowest if _slowest != INF else 0.0, _top_speed, _toe_jump * 100.0, _jump_at, _hips_jump, " > ".join(_states)])
	var label: String = phase[0]
	var max_response: float = phase[5]
	var response := _arrived_at()
	if max_response < INF and (response < 0.0 or response > max_response):
		_failures.append("%s reaches half its speed after %.2f s, over %.2f s" % [label, response, max_response])
	if label.begins_with("mash") and _alongs[-1] - _alongs[0] < MIN_MASH_GAIN_M_S:
		_failures.append("%s: the body gains only %.2f m/s toward the pressed side" % [label, _alongs[-1] - _alongs[0]])
	if _toe_jump > MAX_TOE_JUMP_M:
		_failures.append("%s: a toe jumps %.1f cm in one tick at %s" % [label, _toe_jump * 100.0, _jump_at])
	if _hips_jump > MAX_HIPS_JUMP_DEG:
		_failures.append("%s: the hips turn %.1f degrees in one tick" % [label, _hips_jump])
	_alongs = []
	_slowest = INF
	_top_speed = 0.0
	_toe_jump = 0.0
	_hips_jump = 0.0
	_states = []
