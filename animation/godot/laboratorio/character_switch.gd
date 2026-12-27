class_name CharacterSwitch
extends OptionButton

const TITLES: Array[String] = ["Barbarian · longsword clips", "Goblin · clips", "Goblin · move around"]
const PATHS: Array[String] = [
	"res://laboratorio/barbarian_viewer.tscn", "res://laboratorio/clip_viewer.tscn", "res://laboratorio/lab.tscn",
]
const KEY := KEY_P
const WIDTH := 300.0
const TOP := 12.0


static func add_to(scene: Node) -> CharacterSwitch:
	var layer := CanvasLayer.new()
	scene.add_child(layer)
	var made := CharacterSwitch.new()
	layer.add_child(made)
	made.show_current(scene.scene_file_path)
	return made


static func after(path: String) -> String:
	return PATHS[(PATHS.find(path) + 1) % PATHS.size()]


func _ready() -> void:
	focus_mode = Control.FOCUS_NONE
	tooltip_text = "P: next character"
	for title: String in TITLES:
		add_item(title)
	item_selected.connect(func(index: int) -> void: open(PATHS[index]))


func _process(_delta: float) -> void:
	size.x = WIDTH
	position = Vector2(get_viewport_rect().size.x - ViewerList.WIDTH - WIDTH - 2.0 * ViewerList.MARGIN, TOP)


func _unhandled_key_input(event: InputEvent) -> void:
	var key := event as InputEventKey
	if key.pressed and not key.echo and key.physical_keycode == KEY:
		open(after(PATHS[selected]))


func show_current(path: String) -> void:
	select(maxi(PATHS.find(path), 0))


func open(path: String) -> void:
	Input.mouse_mode = Input.MOUSE_MODE_VISIBLE
	get_tree().change_scene_to_file(path)
