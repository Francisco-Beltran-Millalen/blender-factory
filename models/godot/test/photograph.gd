extends SceneTree


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	var target := OS.get_cmdline_user_args()[0]
	root.unfocusable = true
	var scene := (load("res://test/wardrobe.tscn") as PackedScene).instantiate()
	root.add_child(scene)
	for f: int in 50:
		await process_frame
	await RenderingServer.frame_post_draw
	root.get_texture().get_image().save_png(target)
	quit()
