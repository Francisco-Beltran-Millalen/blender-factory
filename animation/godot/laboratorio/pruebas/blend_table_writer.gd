extends SceneTree

const OUTPUT := "res://laboratorio/goblin/blend_table.json"
const TICK := 1.0 / 60.0
const STEPS := 8
const WARM_TICKS := 30
const MEASURE_TICKS := 120

var _body: RootMotionBody
var _index: int = 0
var _tick: int = 0
var _start: Vector3 = Vector3.ZERO
var _points: Array[Dictionary] = []


func _initialize() -> void:
	var harness := LabHarness.new(self)
	harness.lab.get_node("Hud").queue_free()
	harness.lab.remove_child(harness.broker)
	harness.broker.queue_free()
	_body = harness.body


func _physics_process(_delta: float) -> bool:
	if _tick == 0:
		_body.playback().start(LocomotionTree.MOVE)
	var position := 2.0 * _index / STEPS
	_body.tree.set(LocomotionTree.MOVE_BLEND, position)
	_body.step(TICK, 0.0)
	_tick += 1
	if _tick == WARM_TICKS:
		_start = _body.global_position
	if _tick == WARM_TICKS + MEASURE_TICKS:
		var travelled := Vector2(_body.global_position.x - _start.x, _body.global_position.z - _start.z).length()
		var speed := travelled / (MEASURE_TICKS * TICK) / _body.tuning.locomotion_rate()
		_points.append({"position": position, "speed_m_s": snappedf(speed, 0.001)})
		print("BLEND %.2f -> %.3f m/s" % [position, speed])
		_index += 1
		_tick = 1
	if _index > STEPS:
		var text := JSON.stringify({"animation_speed": 1.0, "measured_by": "tests/movement_lab/blend_table_writer.gd", "points": _points}, " ")
		var file := FileAccess.open(OUTPUT, FileAccess.WRITE)
		file.store_string(text + "\n")
		file.close()
		print("WROTE ", OUTPUT)
		return true
	return false
