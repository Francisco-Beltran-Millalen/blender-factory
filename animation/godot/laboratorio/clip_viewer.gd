class_name ClipViewer
extends Node3D

const SPEEDS: Array[float] = [1.0, 0.5, 0.25, 0.1, 0.05]
const ACTION_CLIPS: Array[StringName] = [LocomotionTree.GUARD_CLIP, LocomotionTree.SHIELD_CLIP]
const CLIP_FPS: float = 60.0
const LEASH_M: float = 12.0
const BLEND_NAME := "blend space"

@export var walker: Node3D
@export var model: Node3D
@export var input: ViewerInput
@export var marks: SoleMarks
@export var hud: Label
@export var tuning: LabTuning
@export_file("*.json") var gait_table_path: String = "res://laboratorio/goblin/goblin_locomotion.json"
@export_file("*.json") var blades_path: String = "res://laboratorio/goblin/goblin_blades.json"

var player: AnimationPlayer
var clips: PackedStringArray = []
var sequences: Array[ClipSequence] = []
var category: String = ClipCategory.SWING
var kind: String = ClipCategory.COMPOSED
var all_clips: PackedStringArray = []
var all_sequences: Array[ClipSequence] = []
var clip_index: int = 0
var speed_index: int = 0
var paused: bool = false
var blending: bool = false
var timeline: ViewerTimeline
var ghosts: ViewerGhosts
var blend: BlendPreview
var pad: BlendPad
var tracer: FootTracer
var list: ViewerList

var _last_position: float = 0.0
var _segment: int = 0
var _segment_left: float = 0.0
var blend_time: float = 0.0


func _ready() -> void:
	_prepare_model()
	player = model.find_children("*", "AnimationPlayer", true, false)[0]
	player.callback_mode_process = AnimationMixer.ANIMATION_CALLBACK_MODE_PROCESS_MANUAL
	player.root_motion_track = _root_track()
	player.root_motion_local = true
	all_clips = ClipCategory.ordered_clips(player.get_animation_list())
	all_sequences = _compose().filter(_playable)
	_build_tools()
	input.clip_stepped.connect(step_clip)
	input.category_stepped.connect(step_category)
	input.kind_toggled.connect(toggle_kind)
	input.ghosts_toggled.connect(ghosts.toggle)
	input.blend_toggled.connect(toggle_blend)
	input.speed_stepped.connect(step_speed)
	input.pause_toggled.connect(toggle_pause)
	input.frame_stepped.connect(step_frame)
	input.marks_cleared.connect(restart)
	input.reload_requested.connect(reload)
	show_first(category)


func _prepare_model() -> void:
	pass


func _root_track() -> NodePath:
	return RootMotionBody.ROOT_TRACK


func _compose() -> Array[ClipSequence]:
	var combat := CombatSequences.new(player)
	var found := combat.all(FileAccess.get_file_as_string(blades_path))
	found.append_array(combat.kits(all_clips))
	found.append_array(ClipSequence.for_gaits(GaitClips.from_json(gait_table_path)))
	found.append(ClipSequence.jump())
	return found


func categories() -> Array[String]:
	return ClipCategory.ORDER


func _category_of(entry: String) -> String:
	return ClipCategory.of(entry)


func _build_blend() -> void:
	blend = BlendPreview.new()
	add_child(blend)
	blend.build(player)
	pad = BlendPad.new()
	add_child(pad)
	pad.points = blend.points
	pad.moved.connect(blend.point)


func reload() -> void:
	get_tree().reload_current_scene()


func _build_tools() -> void:
	CharacterSwitch.add_to(self)
	timeline = ViewerTimeline.new()
	add_child(timeline)
	timeline.scrubbed.connect(scrub)
	tracer = FootTracer.make(Sole.from_model(model), marks, timeline)
	ghosts = ViewerGhosts.new()
	add_child(ghosts)
	ghosts.build(model)
	list = ViewerList.new()
	add_child(list)
	list.picked.connect(play)
	_build_blend()


func show_first(wanted: String) -> void:
	if has_entries(wanted):
		show_category(wanted)
	else:
		step_category(1)


func show_category(shown: String) -> void:
	category = shown
	sequences = _sequences_in(shown)
	clips = _clips_in(shown)
	_show_weapons()
	list.fill(entry_names())
	play(0)


func _show_weapons() -> void:
	var shown := ClipCategory.weapons_shown(category)
	for weapon in ClipCategory.all_weapons():
		var node := model.find_child(weapon, true, false) as Node3D
		if node != null:
			node.visible = shown.has(weapon)


func step_category(step: int) -> void:
	var shown := category
	var order := categories()
	for _tried in order.size():
		shown = ClipCategory.step(shown, step, order)
		if has_entries(shown):
			break
	show_category(shown)


func toggle_kind() -> void:
	kind = ClipCategory.other_kind(kind)
	show_first(category)


func has_entries(shown: String) -> bool:
	return not _sequences_in(shown).is_empty() or not _clips_in(shown).is_empty()


func _sequences_in(shown: String) -> Array[ClipSequence]:
	if kind != ClipCategory.COMPOSED:
		return []
	return all_sequences.filter(func(sequence: ClipSequence) -> bool: return _category_of(sequence.name) == shown)


func _clips_in(shown: String) -> PackedStringArray:
	if kind != ClipCategory.SINGLE:
		return PackedStringArray()
	return PackedStringArray(Array(all_clips).filter(func(clip: String) -> bool: return _category_of(clip) == shown))


func _physics_process(delta: float) -> void:
	if not paused:
		advance(delta * clip_rate() * SPEEDS[speed_index])
	if not blending:
		ghosts.show_pose(current_clip(), player.current_animation_position, model.global_transform)
	hud.text = ViewerReport.of(self)


func _playable(sequence: ClipSequence) -> bool:
	return sequence.segments.all(func(segment: ClipSequence.Segment) -> bool: return player.has_animation(segment.clip))


func entries() -> int:
	return sequences.size() + clips.size()


func entry_names() -> PackedStringArray:
	var names := PackedStringArray()
	for sequence in sequences:
		names.append(sequence.name)
	names.append_array(clips)
	return names


func current_sequence() -> ClipSequence:
	return sequences[clip_index] if clip_index < sequences.size() else null


func current_clip() -> StringName:
	var playing := current_sequence()
	if playing != null:
		return playing.segments[_segment].clip
	return StringName(clips[clip_index - sequences.size()])


func play(index: int) -> void:
	clip_index = posmod(index, entries())
	blend_time = 0.0
	list.show_entry(clip_index)
	if not blending:
		_start_entry()
	_lay_out_timeline()
	restart()
	if blending:
		_advance_blend(0.0)


func _start_entry() -> void:
	if current_sequence() != null:
		_enter_segment(0)
	else:
		player.play(current_clip())
		player.advance(0.0)


func _entry_segments() -> Array[ClipSequence.Segment]:
	var playing := current_sequence()
	if playing != null:
		return playing.segments
	return [ClipSequence.Segment.new(current_clip(), 0.0, 1)]


func sword_shown() -> bool:
	return ClipCategory.WITH_SWORD.has(category)


func _lay_out_timeline() -> void:
	if blending and not sword_shown():
		timeline.lay_out([BLEND_NAME], [blend.cycle_seconds()])
		return
	var names := PackedStringArray()
	var lengths := PackedFloat32Array()
	for segment in _entry_segments():
		names.append(segment.clip)
		lengths.append(segment.duration(player.get_animation(segment.clip).length))
	timeline.lay_out(names, lengths)


func elapsed() -> float:
	if blending:
		return blend_time
	if current_sequence() == null:
		return player.current_animation_position
	var start := ViewerTimeline.start_of(timeline.durations, _segment)
	return start + timeline.durations[_segment] - _segment_left


func _enter_segment(index: int) -> void:
	var segments := current_sequence().segments
	_segment = posmod(index, segments.size())
	var segment := segments[_segment]
	player.play(segment.clip)
	player.seek(segment.from_seconds, true)
	_segment_left = segment.duration(player.current_animation_length)
	_last_position = player.current_animation_position


func restart() -> void:
	walker.position = Vector3.ZERO
	walker.quaternion = Quaternion.IDENTITY
	marks.clear()
	timeline.clear_contacts()
	tracer.reset()
	_last_position = 0.0 if blending else player.current_animation_position


func step_clip(step: int) -> void:
	play(clip_index + step)


func step_speed(step: int) -> void:
	speed_index = clampi(speed_index + step, 0, SPEEDS.size() - 1)


func toggle_pause() -> void:
	paused = not paused


func toggle_blend() -> void:
	if blend == null:
		return
	blending = not blending
	blend.show_at(blending, pad.blend)
	pad.visible = blending
	play(clip_index)
	if blending:
		player.stop()


func step_frame(step: int) -> void:
	paused = true
	if step > 0:
		advance(1.0 / CLIP_FPS)
		return
	scrub(fposmod(elapsed() - 1.0 / CLIP_FPS, ViewerTimeline.total_of(timeline.durations)))


func scrub(seconds: float) -> void:
	paused = true
	if blending:
		blend_time = seconds
		_advance_blend(0.0)
		timeline.show_time(blend_time)
		return
	var playing := current_sequence()
	if playing == null:
		player.seek(seconds, true)
	else:
		var index := ViewerTimeline.segment_at(timeline.durations, seconds)
		var into := seconds - ViewerTimeline.start_of(timeline.durations, index)
		_enter_segment(index)
		player.seek(playing.segments[index].from_seconds + into, true)
		_segment_left = timeline.durations[index] - into
	_last_position = player.current_animation_position
	tracer.forget_last()
	timeline.show_time(elapsed())


func advance(clip_seconds: float) -> void:
	if blending:
		_advance_blend(clip_seconds)
		return
	if current_sequence() == null:
		_advance_clip(clip_seconds)
		return
	var step := minf(clip_seconds, _segment_left)
	_advance_clip(step)
	_segment_left -= step
	if _segment_left <= 0.0:
		_enter_segment(_segment + 1)
		if clip_seconds > step:
			_advance_clip(clip_seconds - step)
			_segment_left -= clip_seconds - step


func _advance_blend(clip_seconds: float) -> void:
	blend_time = fposmod(blend_time + clip_seconds, ViewerTimeline.total_of(timeline.durations))
	_hold_sword()
	blend.advance(clip_seconds)
	if _move_walker(blend.turned(), blend.moved()):
		timeline.show_time(blend_time)
		tracer.trace(clip_seconds / clip_rate())


func _hold_sword() -> void:
	if not sword_shown():
		blend.hold_sword(&"", 0.0)
		return
	var index := ViewerTimeline.segment_at(timeline.durations, blend_time)
	var segment := _entry_segments()[index]
	var into := blend_time - ViewerTimeline.start_of(timeline.durations, index)
	blend.hold_sword(segment.clip, segment.clip_time(into, player.get_animation(segment.clip).length))


func _advance_clip(clip_seconds: float) -> void:
	if not player.is_playing():
		player.play(current_clip())
		player.seek(0.0, true)
	player.advance(clip_seconds)
	if not _move_walker(player.get_root_motion_rotation(), player.get_root_motion_position()):
		return
	var clip_time := player.current_animation_position
	if clip_time < _last_position:
		tracer.new_cycle()
	_last_position = clip_time
	timeline.show_time(elapsed())
	tracer.trace(clip_seconds / clip_rate())


func _move_walker(turned_by: Quaternion, offset: Vector3) -> bool:
	var model_turn := model.transform.basis.get_rotation_quaternion()
	var turn := model_turn * turned_by * model_turn.inverse()
	walker.quaternion = (walker.quaternion * turn).normalized()
	walker.position += walker.quaternion * (model.transform.basis * offset)
	if walker.position.length() > LEASH_M:
		restart()
		return false
	return true


func clip_rate() -> float:
	if not blending and ACTION_CLIPS.has(current_clip()):
		return tuning.animation_speed
	return tuning.locomotion_rate()
