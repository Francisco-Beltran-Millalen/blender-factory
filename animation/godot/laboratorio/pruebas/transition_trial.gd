extends SceneTree

const TICK := 1.0 / 60.0
const LIMITS: Dictionary[String, float] = {
	"idle": 0.03, "walk-start": 0.04, "move-walk": 0.04, "walk-stop": 0.07, "walk-stop-r": 0.07,
	"jog-start": 0.1, "move-jog": 0.03, "jog-stop": 0.05, "jog-stop-r": 0.05,
	"run-start": 0.15, "move-run": 0.1, "run-stop": 0.03, "run-stop-r": 0.03,
	"run-pivot": 0.02, "jog-pivot": 0.02, "jog-turn": 0.02,
}

var plan: Array = [
	[1.0, Vector3.ZERO, MoveIntent.Gait.WALK], [2.0, Vector3.FORWARD, MoveIntent.Gait.WALK], [2.0, Vector3.ZERO, MoveIntent.Gait.WALK],
	[2.0, Vector3.FORWARD, MoveIntent.Gait.JOG], [2.0, Vector3.ZERO, MoveIntent.Gait.JOG],
	[2.0, Vector3.FORWARD, MoveIntent.Gait.RUN], [2.0, Vector3.ZERO, MoveIntent.Gait.RUN],
	[2.0, Vector3.FORWARD, MoveIntent.Gait.RUN], [1.5, Vector3.BACK, MoveIntent.Gait.RUN], [2.0, Vector3.ZERO, MoveIntent.Gait.RUN],
	[2.0, Vector3.FORWARD, MoveIntent.Gait.JOG], [1.5, Vector3.BACK, MoveIntent.Gait.JOG], [2.0, Vector3.ZERO, MoveIntent.Gait.JOG],
]
var _lab: LabHarness
var _i: int = 0
var _t: float = 0.0
var _worst: Dictionary = {}
var _ticks: Dictionary = {}


func _initialize() -> void:
	_lab = LabHarness.new(self)


func _physics_process(_delta: float) -> bool:
	if _i >= plan.size():
		var failures: PackedStringArray = []
		for state: String in _worst:
			var over: int = _ticks.get(state, 0)
			var worst: float = _worst[state]
			print("LOCK %-14s worst %.3f m  ticks over 5 cm %d" % [state, worst, over])
			if LIMITS.has(state) and worst > LIMITS[state]:
				failures.append("%s holds a foot %.3f m from the clip, over %.2f" % [state, worst, LIMITS[state]])
		for failure in failures:
			print("FAIL ", failure)
		print("TRANSITION TRIAL ", "PASS" if failures.is_empty() else "FAIL (%d)" % failures.size())
		quit(1 if not failures.is_empty() else 0)
		return false
	var step: Array = plan[_i]
	var gait: MoveIntent.Gait = step[2]
	var direction: Vector3 = step[1]
	_lab.broker.drive(MoveIntent.new(direction, gait, false))
	if _lab.ready():
		_lab.trace(TICK)
		var state := String(_lab.driver.state)
		if state == "move":
			state = "move-%s" % _lab.driver.current_gait()
		var lock := _lab.worst_lock()
		var was: float = _worst.get(state, 0.0)
		_worst[state] = maxf(was, lock)
		if lock > 0.05:
			var n: int = _ticks.get(state, 0)
			_ticks[state] = n + 1
	_t += TICK
	var seconds: float = step[0]
	if _t >= seconds:
		_i += 1
		_t = 0.0
	return false
