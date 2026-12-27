class_name BlendPad
extends ViewerPanel

signal moved(blend: Vector2)

const SIDE := 200.0
const MARGIN := 16.0
const DOT_RADIUS := 4.0
const HANDLE_RADIUS := 7.0
const LABEL_OFFSET := Vector2(6.0, -4.0)
const AXIS_COLOR := Color(0.4, 0.43, 0.47)
const POINT_COLOR := Color(0.75, 0.78, 0.82)
const HANDLE_COLOR := Color(1.0, 0.85, 0.3)

var points: Dictionary[StringName, Vector2] = {}
var blend: Vector2 = Vector2.ZERO


static func to_blend(at: Vector2) -> Vector2:
	return Vector2(at.x / SIDE * 2.0 - 1.0, 1.0 - at.y / SIDE * 2.0).clamp(-Vector2.ONE, Vector2.ONE)


static func to_pad(at: Vector2) -> Vector2:
	return Vector2((at.x + 1.0) / 2.0 * SIDE, (1.0 - at.y) / 2.0 * SIDE)


func _ready() -> void:
	super()
	visible = false


func _process(_delta: float) -> void:
	var screen := get_viewport_rect().size
	position = Vector2(screen.x - SIDE - MARGIN, screen.y - ViewerTimeline.HEIGHT - SIDE - MARGIN)
	size = Vector2(SIDE, SIDE)


func _pointed(at: Vector2) -> void:
	blend = to_blend(at)
	moved.emit(blend)
	queue_redraw()


func _draw() -> void:
	draw_rect(Rect2(Vector2.ZERO, size), BACK_COLOR)
	draw_line(Vector2(SIDE / 2.0, 0.0), Vector2(SIDE / 2.0, SIDE), AXIS_COLOR)
	draw_line(Vector2(0.0, SIDE / 2.0), Vector2(SIDE, SIDE / 2.0), AXIS_COLOR)
	var font := get_theme_default_font()
	for clip: StringName in points:
		var at := to_pad(points[clip])
		draw_circle(at, DOT_RADIUS, POINT_COLOR)
		draw_string(font, at + LABEL_OFFSET, String(clip), HORIZONTAL_ALIGNMENT_LEFT, -1, FONT_SIZE, TEXT_COLOR)
	draw_circle(to_pad(blend), HANDLE_RADIUS, HANDLE_COLOR)
