class_name BarbarianModel
extends RefCounted

const FPS := 60.0
const LOOP_SUFFIX := "-loop"
const SWORD_LIBRARY := "longsword"
const LIBRARIES: Dictionary[String, String] = {
	SWORD_LIBRARY: "characters/barbarian/barbarian_longsword.glb",
	"extra": "characters/barbarian/barbarian_extra.glb",
}
const BODY := "characters/barbarian/barbarian.glb"
const SWORD := "weapons/longsword.glb"
const MARKERS := "characters/barbarian/barbarian_longsword_markers.json"
const GRIP_BONE := "Weapon"
const HAND_BONE := "RightHand"


static func problem(assets: String) -> String:
	for file: String in [BODY, SWORD, MARKERS] + LIBRARIES.values():
		if not FileAccess.file_exists(assets.path_join(file)):
			return "missing " + assets.path_join(file)
	return ""


static func build(assets: String) -> Node3D:
	var body := _open(assets.path_join(BODY))
	var player := player_of(body)
	_tidy(player.get_animation_library(&""))
	for title: String in LIBRARIES:
		var source := _open(assets.path_join(LIBRARIES[title]))
		var library := player_of(source).get_animation_library(&"")
		_tidy(library)
		if title == SWORD_LIBRARY:
			_mount_sword(skeleton_of(body), skeleton_of(source), _open(assets.path_join(SWORD)))
		player.add_animation_library(StringName(title), library)
		source.free()
	return body


static func player_of(node: Node) -> AnimationPlayer:
	return node.find_children("*", "AnimationPlayer", true, false)[0]


static func skeleton_of(node: Node) -> Skeleton3D:
	return node.find_children("*", "Skeleton3D", true, false)[0]


static func recover_seconds(assets: String) -> Dictionary[StringName, float]:
	var found: Dictionary[StringName, float] = {}
	var table: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(assets.path_join(MARKERS)))
	var clips: Dictionary = table["clips"]
	for clip: String in clips:
		var markers: Dictionary = clips[clip]
		if markers.has("recover"):
			var frame: float = markers["recover"]
			found[StringName(SWORD_LIBRARY + "/" + clip)] = frame / FPS
	return found


static func _open(path: String) -> Node3D:
	var document := GLTFDocument.new()
	var state := GLTFState.new()
	if document.append_from_file(path, state) != OK:
		push_error("cannot read " + path)
	return document.generate_scene(state, FPS) as Node3D


static func _tidy(library: AnimationLibrary) -> void:
	for title: StringName in library.get_animation_list():
		if not String(title).ends_with(LOOP_SUFFIX):
			continue
		library.get_animation(title).loop_mode = Animation.LOOP_LINEAR
		library.rename_animation(title, StringName(String(title).trim_suffix(LOOP_SUFFIX)))


static func _mount_sword(skeleton: Skeleton3D, source: Skeleton3D, sword: Node3D) -> void:
	var grip := skeleton.add_bone(GRIP_BONE)
	skeleton.set_bone_parent(grip, skeleton.find_bone(HAND_BONE))
	skeleton.set_bone_rest(grip, source.get_bone_rest(source.find_bone(GRIP_BONE)))
	skeleton.reset_bone_pose(grip)
	var hand := BoneAttachment3D.new()
	hand.bone_name = GRIP_BONE
	skeleton.add_child(hand)
	hand.add_child(sword)
