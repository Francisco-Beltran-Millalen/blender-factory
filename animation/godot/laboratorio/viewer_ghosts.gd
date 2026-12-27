class_name ViewerGhosts
extends Node3D

const FRAME_OFFSETS: Array[int] = [-10, -5, 5, 10]
const ROOT_BONE := "Root"
const BEFORE_COLOR := Color(0.3, 0.6, 1.0, 0.16)
const AFTER_COLOR := Color(1.0, 0.6, 0.2, 0.16)

var _models: Array[Node3D] = []
var _players: Array[AnimationPlayer] = []


func build(model: Node3D) -> void:
	for offset in FRAME_OFFSETS:
		var ghost := model.duplicate() as Node3D
		add_child(ghost)
		var player: AnimationPlayer = ghost.find_children("*", "AnimationPlayer", true, false)[0]
		player.callback_mode_process = AnimationMixer.ANIMATION_CALLBACK_MODE_PROCESS_MANUAL
		player.root_motion_track = NodePath()
		_tint(ghost, BEFORE_COLOR if offset < 0 else AFTER_COLOR)
		_models.append(ghost)
		_players.append(player)
	visible = false


func toggle() -> void:
	visible = not visible


func show_pose(clip: StringName, seconds: float, body: Transform3D) -> void:
	if not visible:
		return
	var animation := _players[0].get_animation(clip)
	var start := body * root_at(animation, seconds).affine_inverse()
	var cycle := cycle_of(animation)
	for index in FRAME_OFFSETS.size():
		var wanted := seconds + FRAME_OFFSETS[index] / ClipViewer.CLIP_FPS
		var lap := laps(animation, wanted)
		var step := cycle if lap > 0 else cycle.affine_inverse()
		var drift := Transform3D.IDENTITY
		for _lap in absi(lap):
			drift *= step
		_models[index].global_transform = start * drift
		_players[index].play(clip)
		_players[index].seek(wrapped_time(animation, wanted), true)


static func laps(animation: Animation, seconds: float) -> int:
	if animation.loop_mode == Animation.LOOP_NONE or animation.length <= 0.0:
		return 0
	return floori(seconds / animation.length)


static func wrapped_time(animation: Animation, seconds: float) -> float:
	if animation.loop_mode == Animation.LOOP_NONE:
		return clampf(seconds, 0.0, animation.length)
	return seconds - laps(animation, seconds) * animation.length


static func root_at(animation: Animation, seconds: float) -> Transform3D:
	var moved := _root_track(animation, Animation.TYPE_POSITION_3D)
	var turned := _root_track(animation, Animation.TYPE_ROTATION_3D)
	var origin := animation.position_track_interpolate(moved, seconds) if moved >= 0 else Vector3.ZERO
	var turn := animation.rotation_track_interpolate(turned, seconds) if turned >= 0 else Quaternion.IDENTITY
	return Transform3D(Basis(turn), origin)


static func _root_track(animation: Animation, type: Animation.TrackType) -> int:
	for track in animation.get_track_count():
		if animation.track_get_type(track) == type and animation.track_get_path(track).get_concatenated_subnames() == ROOT_BONE:
			return track
	return -1


static func cycle_of(animation: Animation) -> Transform3D:
	return root_at(animation, animation.length) * root_at(animation, 0.0).affine_inverse()


func _tint(ghost: Node3D, color: Color) -> void:
	var paint := StandardMaterial3D.new()
	paint.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	paint.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	paint.albedo_color = color
	for mesh: MeshInstance3D in ghost.find_children("*", "MeshInstance3D", true, false):
		mesh.material_override = paint
		mesh.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
