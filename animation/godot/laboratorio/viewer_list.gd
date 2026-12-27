class_name ViewerList
extends ItemList

signal picked(index: int)

const WIDTH := 300.0
const MARGIN := 16.0
const FONT_SIZE := 13


func _ready() -> void:
	focus_mode = Control.FOCUS_NONE
	add_theme_font_size_override("font_size", FONT_SIZE)
	item_selected.connect(picked.emit)


func _process(_delta: float) -> void:
	var screen := get_viewport_rect().size
	position = Vector2(screen.x - WIDTH - MARGIN, MARGIN)
	size = Vector2(WIDTH, screen.y - ViewerTimeline.HEIGHT - 2.0 * MARGIN)


func fill(names: PackedStringArray) -> void:
	clear()
	for title in names:
		add_item(title)


func show_entry(index: int) -> void:
	select(index)
	ensure_current_is_visible()
