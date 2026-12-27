@tool
extends EditorPlugin

var _importer: ClothImport


func _enter_tree() -> void:
	_importer = ClothImport.new()
	add_scene_post_import_plugin(_importer)


func _exit_tree() -> void:
	remove_scene_post_import_plugin(_importer)
	_importer = null
