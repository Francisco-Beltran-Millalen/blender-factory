extends SceneTree

const TICK := 1.0 / 60.0
const CONTACT_M := 0.003
const MAX_RESPONSE_MS := 100.0
const MAX_HEADING_DEG := 2.0
const MAX_LOOP_SLIDE := 0.35
const MAX_LOCK_FACING_DEG := 15.0
const MAX_TRAVEL_DEG := 25.0
const DUMMY_OFFSET := Vector3(0, 0, -6)
const DUMMY_PARKED := Vector3(0, 0, 100)


class Step:
	var label: String
	var seconds: float
	var direction: Vector3
	var gait: MoveIntent.Gait
	var lock: bool
	var guard: bool = false
	var shield: bool = false

	func _init(label_value: String, seconds_value: float, direction_value: Vector3, gait_value: MoveIntent.Gait, lock_value: bool = false) -> void:
		label = label_value
		seconds = seconds_value
		direction = direction_value
		gait = gait_value
		lock = lock_value

	func layered(guard_value: bool, shield_value: bool) -> Step:
		guard = guard_value
		shield = shield_value
		return self


class Tally:
	var slide: float = 0.0
	var samples: int = 0
	var peak: float = 0.0
	var speed: float = 0.0
	var ticks: int = 0


var steps: Array[Step] = [
	Step.new("idle", 0.5, Vector3.ZERO, MoveIntent.Gait.JOG),
	Step.new("jog", 3.0, Vector3.FORWARD, MoveIntent.Gait.JOG),
	Step.new("jog release", 1.5, Vector3.ZERO, MoveIntent.Gait.JOG),
	Step.new("run", 2.5, Vector3.FORWARD, MoveIntent.Gait.RUN),
	Step.new("run reverse", 2.0, Vector3.BACK, MoveIntent.Gait.RUN),
	Step.new("run release", 1.5, Vector3.ZERO, MoveIntent.Gait.RUN),
	Step.new("walk left", 3.0, Vector3.LEFT, MoveIntent.Gait.WALK),
	Step.new("walk release", 1.5, Vector3.ZERO, MoveIntent.Gait.WALK),
	Step.new("lock", 1.0, Vector3.ZERO, MoveIntent.Gait.WALK, true),
	Step.new("lock N", 1.5, Vector3(0, 0, -1), MoveIntent.Gait.WALK, true),
	Step.new("lock NE", 1.5, Vector3(1, 0, -1), MoveIntent.Gait.WALK, true),
	Step.new("lock E", 1.5, Vector3(1, 0, 0), MoveIntent.Gait.WALK, true),
	Step.new("lock SE", 1.5, Vector3(1, 0, 1), MoveIntent.Gait.WALK, true),
	Step.new("lock S", 1.5, Vector3(0, 0, 1), MoveIntent.Gait.WALK, true),
	Step.new("lock SW", 1.5, Vector3(-1, 0, 1), MoveIntent.Gait.WALK, true),
	Step.new("lock W", 1.5, Vector3(-1, 0, 0), MoveIntent.Gait.WALK, true),
	Step.new("lock NW", 1.5, Vector3(-1, 0, -1), MoveIntent.Gait.WALK, true),
	Step.new("unlock", 1.5, Vector3.ZERO, MoveIntent.Gait.WALK),
	Step.new("run bare", 2.0, Vector3.FORWARD, MoveIntent.Gait.RUN),
	Step.new("run guard", 2.0, Vector3.FORWARD, MoveIntent.Gait.RUN).layered(true, false),
	Step.new("walk shield", 2.0, Vector3.FORWARD, MoveIntent.Gait.WALK).layered(false, true),
]

var _driver: LocomotionDriver
var _broker: MovementBroker
var _body: RootMotionBody
var _step_index: int = 0
var _step_time: float = 0.0
var _ticks_in_step: int = 0
var _moved_in_step: bool = false
var _previous_toes: Dictionary[int, Vector3] = {}
var _shown_toes: Dictionary[int, Vector3] = {}
var _tallies: Dictionary[String, Tally] = {}
var _spikes: int = 0
var _states: PackedStringArray = []
var _failures: PackedStringArray = []
var _dummy: Node3D
var _step_start: Vector3 = Vector3.ZERO
var _wobble: Dictionary[String, Vector2] = {}
var _step_label: String = ""
var _modes: PackedStringArray = []


func _initialize() -> void:
	var harness := LabHarness.new(self)
	_broker = harness.broker
	_driver = harness.driver
	_body = harness.body
	_dummy = harness.lab.get_node("Dummy")
	_body.cascade.modification_processed.connect(_on_pose)
	_broker.state.changed.connect(_on_mode)


func _physics_process(_delta: float) -> bool:
	var align := _body.skeleton.get_node_or_null("FootAlign") as SkeletonModifier3D if _body.skeleton != null else null
	if align != null and not align.modification_processed.is_connected(_on_feet_shown):
		align.modification_processed.connect(_on_feet_shown)
	if _step_index >= steps.size():
		_report()
		quit(1 if not _failures.is_empty() else 0)
		return false
	var step := steps[_step_index]
	if _ticks_in_step == 0:
		_step_start = _body.global_position
		if step.lock and step.direction == Vector3.ZERO:
			_dummy.global_position = _body.global_position + DUMMY_OFFSET
		elif not step.lock:
			_dummy.global_position = _body.global_position + DUMMY_PARKED
	var intent := MoveIntent.new(step.direction, step.gait, step.lock)
	intent.guard = step.guard
	intent.shield = step.shield
	_step_label = step.label
	_broker.drive(intent)
	_measure(step)
	_step_time += TICK
	_ticks_in_step += 1
	if _step_time >= step.seconds:
		_close(step)
		_step_index += 1
		_step_time = 0.0
		_ticks_in_step = 0
		_moved_in_step = false
	return false


func _measure(step: Step) -> void:
	if _body.feet == null:
		return
	var state := String(_driver.state)
	if _states.is_empty() or _states[-1] != state:
		_states.append(state)
	var tally: Tally = _tallies.get(_family(state), Tally.new())
	var speed := _body.planar_speed()
	tally.speed += speed
	tally.ticks += 1
	if _body.last_root_step.length() > 1.5 * _top_speed() * _body.tuning.locomotion_rate() * TICK:
		_spikes += 1
	if not _moved_in_step and step.direction != Vector3.ZERO and speed > 0.1:
		_moved_in_step = true
		var response_ms := _ticks_in_step * TICK * 1000.0
		print("RESPONSE %-12s first motion after %d ticks (%.0f ms)" % [step.label, _ticks_in_step, response_ms])
		_gate(response_ms <= MAX_RESPONSE_MS, "%s responds in %.0f ms, over %.0f" % [step.label, response_ms, MAX_RESPONSE_MS])
	for foot: FootContacts.Foot in [FootContacts.Foot.LEFT, FootContacts.Foot.RIGHT]:
		var toe: Vector3 = _shown_toes.get(foot, _body.feet.toe_position(foot))
		var down := _body.feet.height_above_rest(foot) < CONTACT_M
		if down and _previous_toes.has(foot):
			var previous: Vector3 = _previous_toes[foot]
			var slide := Vector2(toe.x - previous.x, toe.z - previous.z).length() / TICK
			tally.slide += slide
			tally.samples += 1
			tally.peak = maxf(tally.peak, slide)
		if down:
			_previous_toes[foot] = toe
		else:
			_previous_toes.erase(foot)
	_tallies[_family(state)] = tally


func _family(state: String) -> String:
	if _body.braking:
		return "brake"
	if state == String(LocomotionTree.MOVE):
		return "move-%s" % _driver.current_gait()
	return state


func _close(step: Step) -> void:
	var forward := -_body.global_transform.basis.z
	print("STEP %-12s ends in %-12s at (%.2f, %.2f) facing (%.2f, %.2f)" % [
		step.label, _driver.state, _body.global_position.x, _body.global_position.z, forward.x, forward.z
	])
	if step.lock:
		var to_dummy := _dummy.global_position - _body.global_position
		to_dummy.y = 0.0
		var facing := rad_to_deg(forward.angle_to(to_dummy))
		_gate(facing < MAX_LOCK_FACING_DEG, "%s faces %.1f degrees away from the dummy" % [step.label, facing])
		if step.direction != Vector3.ZERO:
			var travel := _body.global_position - _step_start
			travel.y = 0.0
			var off := rad_to_deg(travel.angle_to(step.direction))
			print("TRAVEL %-12s %.2f m, %.1f degrees off" % [step.label, travel.length(), off])
			_gate(off < MAX_TRAVEL_DEG, "%s travels %.1f degrees off the asked direction" % [step.label, off])
	elif step.direction != Vector3.ZERO:
		var heading := rad_to_deg(forward.angle_to(step.direction))
		_gate(heading < MAX_HEADING_DEG, "%s ends %.1f degrees off the asked direction" % [step.label, heading])


func _gate(passed: bool, message: String) -> void:
	if not passed:
		_failures.append(message)


func _report() -> void:
	print("STATES ", " > ".join(_states))
	for family: String in _tallies:
		var tally: Tally = _tallies[family]
		print("SLIDE %-12s body %.2f m/s  planted foot mean %.3f peak %.3f m/s (%d samples)" % [
			family, tally.speed / maxf(tally.ticks, 1), tally.slide / maxf(tally.samples, 1), tally.peak, tally.samples
		])
	print("SPIKES %d ticks with a root step over 1.5 x %.1f m/s" % [_spikes, _top_speed() * _body.tuning.locomotion_rate()])
	_gate(_spikes == 0, "%d root motion spikes" % _spikes)
	for family: String in _tallies:
		var tally: Tally = _tallies[family]
		var mean := tally.slide / maxf(tally.samples, 1)
		if family.begins_with("move-") or family == String(LocomotionTree.STRAFE):
			_gate(mean <= MAX_LOOP_SLIDE, "%s planted foot slides %.3f m/s, over %.2f" % [family, mean, MAX_LOOP_SLIDE])
	print("MODES ", " ".join(_modes))
	for label: String in _wobble:
		var span: Vector2 = _wobble[label]
		print("WOBBLE %-12s chest against hips %.1f to %.1f degrees (span %.1f)" % [label, span.x, span.y, span.y - span.x])
	for failure in _failures:
		print("FAIL ", failure)
	print("TRIAL ", "PASS" if _failures.is_empty() else "FAIL (%d)" % _failures.size())


func _on_feet_shown() -> void:
	for foot: FootContacts.Foot in [FootContacts.Foot.LEFT, FootContacts.Foot.RIGHT]:
		_shown_toes[foot] = _body.feet.toe_position(foot)


func _on_pose() -> void:
	var skeleton := _body.skeleton
	if skeleton == null or not _step_label.begins_with("run "):
		return
	var chest := skeleton.get_bone_global_pose(skeleton.find_bone("Chest")).basis.get_euler().y
	var hips := skeleton.get_bone_global_pose(skeleton.find_bone("Hips")).basis.get_euler().y
	var yaw := rad_to_deg(chest - hips)
	var span: Vector2 = _wobble.get(_step_label, Vector2(INF, -INF))
	_wobble[_step_label] = Vector2(minf(span.x, yaw), maxf(span.y, yaw))


func _on_mode(old_mode: LocomotionState.Mode, new_mode: LocomotionState.Mode) -> void:
	_modes.append("%s>%s" % [LocomotionState.Mode.keys()[old_mode], LocomotionState.Mode.keys()[new_mode]])


func _top_speed() -> float:
	return _body.clips.speed_m_s.values().max()
