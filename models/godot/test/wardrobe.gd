extends Node3D

const SPACING := 1.3

@export var clip: StringName = &"walk"


func _ready() -> void:
	var names := Wardrobe.characters()
	var camera := $Camera as Camera3D
	camera.position.z = maxf(3.5, names.size() * SPACING * 0.62)
	for i: int in names.size():
		var body := Wardrobe.spawn(self, names[i], clip)
		body.position.x = (i - (names.size() - 1) * 0.5) * SPACING


func _unhandled_key_input(event: InputEvent) -> void:
	var key := event as InputEventKey
	if not key.pressed or key.echo:
		return
	var index := key.keycode - KEY_1
	for node: Node in find_children("*", "AnimationPlayer", true, false):
		var player := node as AnimationPlayer
		var clips := player.get_animation_list()
		if index >= 0 and index < clips.size():
			player.play(clips[index], 0.2)
