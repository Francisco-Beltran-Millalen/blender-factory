class_name ViewerTimeline
extends ViewerPanel

signal scrubbed(seconds: float)

enum Contact { UNKNOWN, AIR, DOWN, SCUFF }

const HEIGHT := 70.0
const MARGIN := 16.0
const BAR_HEIGHT := 24.0
const LANE_HEIGHT := 8.0
const LANE_GAP := 3.0
const TEXT_INSET := 4.0
const FOOT_COLORS: Array[Color] = [Color(0.25, 0.55, 1.0), Color(1.0, 0.65, 0.15)]
const SCUFF_COLOR := Color(1.0, 0.1, 0.1)
const AIR_COLOR := Color(0.35, 0.37, 0.4, 0.6)
const CONTACT_COLORS: Dictionary[Contact, Color] = {Contact.AIR: AIR_COLOR, Contact.SCUFF: SCUFF_COLOR}
const SEGMENT_COLORS: Array[Color] = [Color(0.28, 0.31, 0.36), Color(0.24, 0.27, 0.31)]
const EDGE_COLOR := Color(0.55, 0.58, 0.62)
const HEAD_COLOR := Color(1.0, 1.0, 1.0)

var names: PackedStringArray = []
var durations: PackedFloat32Array = []
var position_seconds: float = 0.0

var _contacts: Array[PackedByteArray] = [PackedByteArray(), PackedByteArray()]


static func total_of(lengths: PackedFloat32Array) -> float:
	var total := 0.0
	for length in lengths:
		total += length
	return total


static func start_of(lengths: PackedFloat32Array, index: int) -> float:
	var start := 0.0
	for before in index:
		start += lengths[before]
	return start


static func segment_at(lengths: PackedFloat32Array, seconds: float) -> int:
	var start := 0.0
	for index in lengths.size():
		start += lengths[index]
		if seconds < start:
			return index
	return lengths.size() - 1


func _process(_delta: float) -> void:
	var screen := get_viewport_rect().size
	position = Vector2(0.0, screen.y - HEIGHT)
	size = Vector2(screen.x, HEIGHT)


func lay_out(segment_names: PackedStringArray, segment_lengths: PackedFloat32Array) -> void:
	names = segment_names
	durations = segment_lengths
	position_seconds = 0.0
	clear_contacts()


func clear_contacts() -> void:
	var frames := roundi(total_of(durations) * ClipViewer.CLIP_FPS) + 1
	for foot in _contacts.size():
		_contacts[foot] = PackedByteArray()
		_contacts[foot].resize(frames)
	queue_redraw()


func show_time(seconds: float) -> void:
	position_seconds = seconds
	queue_redraw()


func record(foot: int, contact: Contact) -> void:
	var lane := _contacts[foot]
	if lane.is_empty():
		return
	lane[clampi(roundi(position_seconds * ClipViewer.CLIP_FPS), 0, lane.size() - 1)] = contact


func contact_at(foot: int, frame: int) -> Contact:
	return _contacts[foot][frame] as Contact


func seconds_at(x: float) -> float:
	var width := maxf(size.x - 2.0 * MARGIN, 1.0)
	return clampf((x - MARGIN) / width, 0.0, 1.0) * total_of(durations)


func _pointed(at: Vector2) -> void:
	scrubbed.emit(seconds_at(at.x))


func _x_of(seconds: float) -> float:
	var total := total_of(durations)
	return MARGIN + (size.x - 2.0 * MARGIN) * (seconds / total if total > 0.0 else 0.0)


func _draw() -> void:
	draw_rect(Rect2(Vector2.ZERO, size), BACK_COLOR)
	var font := get_theme_default_font()
	var start := 0.0
	for index in durations.size():
		var left := _x_of(start)
		start += durations[index]
		var right := _x_of(start)
		draw_rect(Rect2(left, MARGIN / 2.0, right - left, BAR_HEIGHT), SEGMENT_COLORS[index % SEGMENT_COLORS.size()])
		draw_line(Vector2(left, MARGIN / 2.0), Vector2(left, MARGIN / 2.0 + BAR_HEIGHT), EDGE_COLOR)
		var text_at := Vector2(left + TEXT_INSET, MARGIN / 2.0 + BAR_HEIGHT - TEXT_INSET * 2.0)
		draw_string(font, text_at, names[index], HORIZONTAL_ALIGNMENT_LEFT, right - left - TEXT_INSET, FONT_SIZE, TEXT_COLOR)
	_draw_lanes()
	var head := _x_of(position_seconds)
	draw_line(Vector2(head, 0.0), Vector2(head, size.y), HEAD_COLOR, 2.0)


func _draw_lanes() -> void:
	var frames := _contacts[0].size()
	if frames == 0:
		return
	var step := (size.x - 2.0 * MARGIN) / frames
	for foot in _contacts.size():
		var top := MARGIN / 2.0 + BAR_HEIGHT + LANE_GAP + foot * (LANE_HEIGHT + LANE_GAP)
		for frame in frames:
			var contact := contact_at(foot, frame)
			if contact != Contact.UNKNOWN:
				draw_rect(Rect2(MARGIN + frame * step, top, ceilf(step), LANE_HEIGHT), color_of(contact, foot))


static func color_of(contact: Contact, foot: int) -> Color:
	return FOOT_COLORS[foot] if contact == Contact.DOWN else CONTACT_COLORS[contact]
