extends SceneTree

const TICK := 1.0 / 60.0
const SETTLE_S := 1.5
const WALK_S := 2.4
const MEASURE_AFTER_S := 0.6
const MAX_TOE_ERROR_M := 0.01
const SLIDE_MARGIN_M_S := 0.05
const MIN_SAMPLES := 15
const TOES := FootPlacement.TOES
const FEET: Array[FootContacts.Foot] = [FootContacts.Foot.LEFT, FootContacts.Foot.RIGHT]


class Run:
	var label: String
	var start: Vector3
	var direction: Vector3
	var gait: MoveIntent.Gait
	var baseline: String
	var seconds: float = WALK_S
	var error_sum: float = 0.0
	var error_peak: float = 0.0
	var slide_sum: float = 0.0
	var samples: int = 0
	var drop_peak: float = 0.0

	func _init(label_value: String, start_value: Vector3, direction_value: Vector3, gait_value: MoveIntent.Gait, baseline_value: String = "") -> void:
		label = label_value
		start = start_value
		direction = direction_value
		gait = gait_value
		baseline = baseline_value

	func lasting(seconds_value: float) -> Run:
		seconds = seconds_value
		return self

	func mean_error() -> float:
		return error_sum / maxi(samples, 1)

	func mean_slide() -> float:
		return slide_sum / maxi(samples, 1)


var runs: Array[Run] = [
	Run.new("flat walk", Vector3(-6, 0.2, 6), Vector3.FORWARD, MoveIntent.Gait.WALK),
	Run.new("flat run", Vector3(-6, 0.2, 6), Vector3.FORWARD, MoveIntent.Gait.RUN).lasting(1.3),
	Run.new("ramp up", Vector3(6, 1.2, -8.6), Vector3.BACK, MoveIntent.Gait.WALK, "flat walk"),
	Run.new("ramp down", Vector3(6, 2.2, -3.2), Vector3.FORWARD, MoveIntent.Gait.WALK, "flat walk"),
	Run.new("ramp across", Vector3(4.4, 1.8, -6.0), Vector3.RIGHT, MoveIntent.Gait.WALK, "flat walk"),
	Run.new("ramp run up", Vector3(6, 1.2, -9.6), Vector3.BACK, MoveIntent.Gait.RUN, "flat run").lasting(1.3),
]

var _broker: MovementBroker
var _body: RootMotionBody
var _ray: RayCast3D
var _run_index: int = 0
var _time: float = 0.0
var _previous: Dictionary[int, Vector3] = {}
var _failures: PackedStringArray = []


func _initialize() -> void:
	var harness := LabHarness.new(self)
	_broker = harness.broker
	_body = harness.body
	_ray = RayCast3D.new()
	_ray.enabled = false
	_ray.top_level = true
	harness.lab.add_child(_ray)
	_ray.add_exception(_body)
	_place(runs[0])


func _physics_process(_delta: float) -> bool:
	var limit: SkeletonModifier3D = _body.skeleton.get_node("AngularLimit")
	if not limit.modification_processed.is_connected(_on_final_pose):
		limit.modification_processed.connect(_on_final_pose)
	if _run_index >= runs.size():
		_report()
		quit(1 if not _failures.is_empty() else 0)
		return false
	var run := runs[_run_index]
	var walking := _time >= SETTLE_S
	_broker.drive(MoveIntent.new(run.direction if walking else Vector3.ZERO, run.gait, false))
	_time += TICK
	if _time >= SETTLE_S + run.seconds:
		_run_index += 1
		if _run_index < runs.size():
			_place(runs[_run_index])
	return false


func _place(run: Run) -> void:
	_body.global_position = run.start
	_body.velocity = Vector3.ZERO
	_body.rotation.y = atan2(-run.direction.x, -run.direction.z)
	_time = 0.0
	_previous.clear()


func _on_final_pose() -> void:
	if _run_index >= runs.size() or _time < SETTLE_S + MEASURE_AFTER_S:
		return
	var run := runs[_run_index]
	var skeleton := _body.skeleton
	var placement: FootPlacement = skeleton.get_node("FootPlacement")
	run.drop_peak = minf(run.drop_peak, placement.hips_drop)
	for i in TOES.size():
		var bone := skeleton.find_bone(TOES[i])
		var toe := skeleton.global_transform * skeleton.get_bone_global_pose(bone).origin
		var rest_height := (skeleton.global_transform.basis * skeleton.get_bone_global_rest(bone).origin).y
		var down := _body.feet.is_down(FEET[i])
		if down and _previous.has(i):
			var floor_y := _floor_under(toe)
			var error := absf(toe.y - floor_y - rest_height)
			var moved := toe - _previous[i]
			run.error_sum += error
			run.error_peak = maxf(run.error_peak, error)
			run.slide_sum += Vector2(moved.x, moved.z).length() / TICK
			run.samples += 1
		if down:
			_previous[i] = toe
		else:
			_previous.erase(i)


func _floor_under(point: Vector3) -> float:
	_ray.global_position = point + Vector3.UP * 0.5
	_ray.target_position = Vector3.DOWN * 1.5
	_ray.force_raycast_update()
	return _ray.get_collision_point().y if _ray.is_colliding() else point.y


func _report() -> void:
	var by_label: Dictionary[String, Run] = {}
	for run in runs:
		by_label[run.label] = run
		print("RAMP %-12s toe error mean %.4f peak %.4f m  planted slide %.3f m/s  hips drop %.3f m  (%d samples)" % [
			run.label, run.mean_error(), run.error_peak, run.mean_slide(), run.drop_peak, run.samples])
		_gate(run.samples >= MIN_SAMPLES,"%s measured only %d planted samples" % [run.label, run.samples])
		_gate(run.mean_error() <= MAX_TOE_ERROR_M, "%s planted toe is %.4f m off the floor on average, over %.2f" % [run.label, run.mean_error(), MAX_TOE_ERROR_M])
	for run in runs:
		if run.baseline.is_empty():
			continue
		var flat := by_label[run.baseline]
		_gate(run.mean_slide() <= flat.mean_slide() + SLIDE_MARGIN_M_S, "%s slides %.3f m/s, flat %.3f" % [run.label, run.mean_slide(), flat.mean_slide()])
	for failure in _failures:
		print("FAIL ", failure)
	print("RAMP TRIAL PASS" if _failures.is_empty() else "RAMP TRIAL FAIL (%d)" % _failures.size())


func _gate(ok: bool, message: String) -> void:
	if not ok:
		_failures.append(message)
