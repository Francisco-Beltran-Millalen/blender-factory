class_name Wardrobe
extends RefCounted

const FOLDER := "res://characters/"


static func characters() -> PackedStringArray:
	var names := PackedStringArray()
	for file: String in DirAccess.get_files_at(FOLDER):
		if file.ends_with(".glb"):
			names.append(file.get_basename())
	return names


static func spawn(parent: Node, name: String, clip: StringName) -> Node3D:
	var packed: PackedScene = load(FOLDER + name + ".glb")
	var body := packed.instantiate() as Node3D
	parent.add_child(body)
	var player := body.find_children("*", "AnimationPlayer", true, false)[0] as AnimationPlayer
	player.play(clip)
	return body
