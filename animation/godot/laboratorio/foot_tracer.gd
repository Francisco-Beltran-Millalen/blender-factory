class_name FootTracer
extends RefCounted

const CONTACT_M: float = 0.01
const SCUFF_M_S: float = 0.3
const PATH_COLOR := Color(0.85, 0.85, 0.85)
const FOOT_NAMES: Array[String] = ["left", "right"]
const FLOOR_LIFT := 0.002
const PATH_MARK_SIZE := 0.4
const SCUFF_MARK_SIZE := 1.2

var feet: Array[FootReading] = []

var _sole: Sole
var _marks: SoleMarks
var _timeline: ViewerTimeline
var _previous: Array[PackedVector3Array] = []


class FootReading:
	var height_m: float = 0.0
	var speed_m_s: float = 0.0
	var down: bool = false
	var scuff_m: float = 0.0
	var last_cycle_scuff_m: float = 0.0


static func make(sole: Sole, marks: SoleMarks, timeline: ViewerTimeline) -> FootTracer:
	var tracer := FootTracer.new()
	tracer._sole = sole
	tracer._marks = marks
	tracer._timeline = timeline
	tracer.reset()
	return tracer


static func contact_of(reading: FootReading) -> ViewerTimeline.Contact:
	if not reading.down:
		return ViewerTimeline.Contact.AIR
	return ViewerTimeline.Contact.SCUFF if reading.speed_m_s > SCUFF_M_S else ViewerTimeline.Contact.DOWN


func reset() -> void:
	feet = [FootReading.new(), FootReading.new()]
	forget_last()


func forget_last() -> void:
	_previous = [PackedVector3Array(), PackedVector3Array()]


func new_cycle() -> void:
	for reading in feet:
		reading.last_cycle_scuff_m = reading.scuff_m
		reading.scuff_m = 0.0


func trace(game_seconds: float) -> void:
	for foot: int in feet.size():
		var points: Array = _sole.of(foot)
		var now := PackedVector3Array()
		var reading := feet[foot]
		var lowest := INF
		var lowest_at := Vector3.ZERO
		var moving := 0.0
		var touching := 0
		for index: int in points.size():
			var point: Sole.Point = points[index]
			var at := _sole.world(point)
			now.append(at)
			var height := at.y - point.rest_height
			if height < lowest:
				lowest = height
				lowest_at = at
			if height < CONTACT_M and _previous[foot].size() == points.size() and game_seconds > 0.0:
				var before := _previous[foot][index]
				if before.y - point.rest_height >= CONTACT_M:
					continue
				moving += Vector2(at.x - before.x, at.z - before.z).length() / game_seconds
				touching += 1
		reading.height_m = lowest
		reading.down = lowest < CONTACT_M
		reading.speed_m_s = moving / touching if touching > 0 else 0.0
		if reading.speed_m_s > SCUFF_M_S:
			reading.scuff_m += reading.speed_m_s * game_seconds
		_previous[foot] = now
		var contact := contact_of(reading)
		_timeline.record(foot, contact)
		_mark(foot, contact, lowest_at)


func lines() -> PackedStringArray:
	var shown := PackedStringArray()
	for foot: int in feet.size():
		var reading := feet[foot]
		shown.append("%-5s  %s  %4.1f cm  %.2f m/s   scuff last cycle %.1f cm" % [
			FOOT_NAMES[foot], "DOWN" if reading.down else "air ", reading.height_m * 100.0,
			reading.speed_m_s, reading.last_cycle_scuff_m * 100.0,
		])
	return shown


func _mark(foot: int, contact: ViewerTimeline.Contact, at: Vector3) -> void:
	var floor_at := Vector3(at.x, FLOOR_LIFT, at.z)
	match contact:
		ViewerTimeline.Contact.AIR:
			_marks.mark(at, PATH_COLOR, PATH_MARK_SIZE)
		ViewerTimeline.Contact.SCUFF:
			_marks.mark(floor_at, ViewerTimeline.SCUFF_COLOR, SCUFF_MARK_SIZE)
		_:
			_marks.mark(floor_at, ViewerTimeline.FOOT_COLORS[foot])
