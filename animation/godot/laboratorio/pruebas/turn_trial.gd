extends SceneTree

const TICK := 1.0 / 60.0
const MAX_REST_LEAN_DEG := 8.0
const MAX_REST_LOCK_M := 0.05

var phases: Array = [
	["walk straight", 2.0, 0.0, 0.0, MoveIntent.Gait.WALK],
	["release 0", 2.0, 0.0, -1.0, MoveIntent.Gait.WALK],
	["walk", 1.5, 0.0, 0.0, MoveIntent.Gait.WALK],
	["walk orbit 180", 2.0, 180.0, 0.0, MoveIntent.Gait.WALK],
	["walk orbit 360", 1.5, 360.0, 0.0, MoveIntent.Gait.WALK],
	["release", 2.0, 0.0, -1.0, MoveIntent.Gait.WALK],
	["walk snaps", 3.0, 0.0, 90.0, MoveIntent.Gait.WALK],
	["release 2", 2.0, 0.0, -1.0, MoveIntent.Gait.WALK],
	["jog orbit 180", 2.0, 180.0, 0.0, MoveIntent.Gait.JOG],
	["release 3", 2.0, 0.0, -1.0, MoveIntent.Gait.JOG],
	["walk tap", 0.25, 0.0, 0.0, MoveIntent.Gait.WALK],
	["release walk tap", 2.0, 0.0, -1.0, MoveIntent.Gait.WALK],
	["jog tap", 0.3, 0.0, 0.0, MoveIntent.Gait.JOG],
	["release jog tap", 2.0, 0.0, -1.0, MoveIntent.Gait.JOG],
	["run tap", 0.25, 90.0, 0.0, MoveIntent.Gait.RUN],
	["release run tap", 2.0, 0.0, -1.0, MoveIntent.Gait.RUN],
]

var _lab: LabHarness
var _watching: bool = false
var _index: int = 0
var _time: float = 0.0
var _yaw: float = 0.0
var _snap_clock: float = 0.0
var _stats: Dictionary = {}
var _failures: PackedStringArray = []


func _initialize() -> void:
	_lab = LabHarness.new(self)


func _physics_process(_delta: float) -> bool:
	if not _watching and _lab.ready():
		_watching = true
		var align := _lab.body.skeleton.get_node_or_null("FootAlign") as SkeletonModifier3D
		align.modification_processed.connect(_on_shown)
	if _watching:
		_lab.trace(TICK)
	if _index >= phases.size():
		for failure in _failures:
			print("FAIL ", failure)
		print("TURN TRIAL ", "PASS" if _failures.is_empty() else "FAIL (%d)" % _failures.size())
		quit(1 if not _failures.is_empty() else 0)
		return false
	var phase: Array = phases[_index]
	var orbit: float = phase[2]
	var snap: float = phase[3]
	var gait: MoveIntent.Gait = phase[4]
	_yaw += deg_to_rad(orbit) * TICK
	if snap > 0.0:
		_snap_clock += TICK
		if _snap_clock >= 0.6:
			_snap_clock = 0.0
			_yaw += deg_to_rad(snap)
	var direction := Vector3(-sin(_yaw), 0.0, -cos(_yaw)) if snap >= 0.0 else Vector3.ZERO
	_lab.broker.drive(MoveIntent.new(direction, gait, false))
	_time += TICK
	if _time >= phase[1]:
		var s: Dictionary = _stats.get(phase[0], {})
		print("TURN %-15s lock max %.3f m  crossed ticks %d (worst %.3f m)  lean max %.1f deg  end lean %.1f deg  end lock %.3f %.3f  state %s" % [
			phase[0], s.get("lock", 0.0), s.get("crossed", 0), s.get("cross", 0.0), s.get("lean", 0.0), s.get("last_lean", 0.0),
			_lab.placement().foot_locks[0].offset.length(), _lab.placement().foot_locks[1].offset.length(), _lab.driver.state])
		var crossed: int = s.get("crossed", 0)
		if crossed > 0:
			_failures.append("%s crosses the feet for %d ticks" % [phase[0], crossed])
		if snap < 0.0:
			var rest_lean: float = s.get("last_lean", 0.0)
			var rest_lock := _lab.worst_lock()
			if rest_lean > MAX_REST_LEAN_DEG:
				_failures.append("%s rests leaning %.1f degrees over the feet" % [phase[0], rest_lean])
			if rest_lock > MAX_REST_LOCK_M:
				_failures.append("%s rests with a foot held %.3f m from the clip" % [phase[0], rest_lock])
		_index += 1
		_time = 0.0
	return false


func _on_shown() -> void:
	if _index >= phases.size():
		return
	var lean := _lab.lean_deg()
	var name: String = phases[_index][0]
	var s: Dictionary = _stats.get(name, {"lock": 0.0, "crossed": 0, "cross": 0.0, "lean": 0.0})
	var lock_was: float = s["lock"]
	var lean_was: float = s["lean"]
	s["lock"] = maxf(lock_was, _lab.worst_lock())
	var cross := _lab.feet_cross_m()
	if cross > 0.0:
		s["crossed"] += 1
		var cross_was: float = s["cross"]
		s["cross"] = maxf(cross_was, cross)
	s["lean"] = maxf(lean_was, lean)
	s["last_lean"] = lean
	_stats[name] = s
