extends SceneTree

const SETTLE_LOOPS := 2

var _root: Node3D


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	var folder := OS.get_cmdline_user_args()[0]
	var wanted := OS.get_cmdline_user_args().slice(1)
	_root = Node3D.new()
	root.add_child(_root)
	for name: String in wanted if not wanted.is_empty() else Wardrobe.characters():
		await _record(name, folder)
	quit()


func _record(name: String, folder: String) -> void:
	var clips: Dictionary = {}
	var body := Wardrobe.spawn(_root, name, &"idle")
	var player := body.find_children("*", "AnimationPlayer", true, false)[0] as AnimationPlayer
	var skeleton := body.find_children("*", "Skeleton3D", true, false)[0] as Skeleton3D
	player.root_motion_track = NodePath(str(player.get_node(player.root_node).get_path_to(skeleton)) + ":Root")
	player.callback_mode_process = AnimationMixer.ANIMATION_CALLBACK_MODE_PROCESS_MANUAL
	print(name, " springs ", skeleton.find_children("*", "SpringBoneSimulator3D", true, false).size())
	for clip: StringName in player.get_animation_list():
		var animation := player.get_animation(clip)
		var frames := int(roundf(animation.length * 60.0))
		var looping := animation.loop_mode != Animation.LOOP_NONE
		player.play(clip)
		body.transform = Transform3D.IDENTITY
		var rows: Array[Dictionary] = []
		for f: int in frames * (SETTLE_LOOPS + 1) if looping else frames:
			await process_frame
			player.advance(1.0 / 60.0)
			var turn := player.get_root_motion_rotation()
			body.transform *= Transform3D(Basis(turn), player.get_root_motion_position())
			await skeleton.skeleton_updated
			if (not looping or f >= frames * SETTLE_LOOPS) and f % 2 == 0:
				rows.append(_pose(skeleton))
		clips[clip] = rows
	var file := FileAccess.open(folder.path_join(name + "_motion.json"), FileAccess.WRITE)
	file.store_string(JSON.stringify(clips))
	file.close()
	body.queue_free()
	await process_frame


func _pose(skeleton: Skeleton3D) -> Dictionary:
	var pose := {}
	for b: int in skeleton.get_bone_count():
		var t := skeleton.get_bone_global_pose(b)
		pose[skeleton.get_bone_name(b)] = [t.basis.x.x, t.basis.y.x, t.basis.z.x, t.origin.x, t.basis.x.y, t.basis.y.y, t.basis.z.y, t.origin.y, t.basis.x.z, t.basis.y.z, t.basis.z.z, t.origin.z]
	return pose
