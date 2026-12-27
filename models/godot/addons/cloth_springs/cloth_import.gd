@tool
class_name ClothImport
extends EditorScenePostImportPlugin

var _source: String = ""


func _get_plugin_name() -> String:
	return "Cloth springs"


func _get_import_options(path: String) -> void:
	_source = path


func _post_process(scene: Node) -> void:
	var table: Dictionary = ClothSprings.read(_source)
	if table.is_empty():
		return
	for node: Node in scene.find_children("*", "Skeleton3D", true, false):
		ClothSprings.attach(node as Skeleton3D, table, scene)
