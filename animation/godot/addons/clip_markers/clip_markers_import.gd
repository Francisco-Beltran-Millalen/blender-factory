@tool
extends EditorScenePostImport

const TABLE_SUFFIX := "_markers.json"


func _post_import(scene: Node) -> Object:
	var table_path := get_source_file().get_basename() + TABLE_SUFFIX
	if not FileAccess.file_exists(table_path):
		return scene
	var table: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(table_path))
	var fps: float = table["fps"]
	var clips: Dictionary = table["clips"]
	for node in scene.find_children("*", "AnimationPlayer", true, false):
		var player := node as AnimationPlayer
		for clip in player.get_animation_list():
			if clips.has(String(clip)):
				_mark(player.get_animation(clip), clips[String(clip)], fps)
	return scene


static func _mark(animation: Animation, markers: Dictionary, fps: float) -> void:
	for marker: String in markers:
		var frame: float = markers[marker]
		animation.add_marker(StringName(marker), frame / fps)
