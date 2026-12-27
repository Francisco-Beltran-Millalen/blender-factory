class_name BarbarianViewer
extends ClipViewer

@export var assets_from_project: String = "../../../combat-godot/assets"

var _assets: String


func _prepare_model() -> void:
	category = BarbarianCategory.FOOTWORK
	_assets = ProjectSettings.globalize_path("res://").path_join(assets_from_project).simplify_path()
	assert(BarbarianModel.problem(_assets) == "", BarbarianModel.problem(_assets))
	var goblin := model
	model = BarbarianModel.build(_assets)
	model.transform = goblin.transform
	walker.remove_child(goblin)
	goblin.free()
	walker.add_child(model)


func _root_track() -> NodePath:
	return NodePath(String(model.get_path_to(BarbarianModel.skeleton_of(model))) + ":Root")


func _compose() -> Array[ClipSequence]:
	return LongswordSequences.all(BarbarianModel.recover_seconds(_assets))


func categories() -> Array[String]:
	return BarbarianCategory.ORDER


func _category_of(entry: String) -> String:
	return BarbarianCategory.of(entry)


func _build_blend() -> void:
	pass


func _show_weapons() -> void:
	pass


func clip_rate() -> float:
	return 1.0
