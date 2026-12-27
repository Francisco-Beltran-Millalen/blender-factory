class_name RootMotionBody
extends CharacterBody3D

const ROOT_TRACK := NodePath(LocomotionTree.SKELETON + "Root")
const GRAVITY_SETTING := "physics/3d/default_gravity"

@export var model: Node3D
@export var tuning: LabTuning
@export var cascade: BodyCascade
@export var tree_root: AnimationRootNode
@export_file("*.json") var gait_table_path: String = "res://laboratorio/goblin/goblin_locomotion.json"
@export_file("*.json") var blend_table_path: String = "res://laboratorio/goblin/blend_table.json"

var tree: AnimationTree
var feet: FootContacts
var clips: GaitClips
var blend_table: BlendTable
var last_root_step: Vector3 = Vector3.ZERO
var braking: bool = false
var skeleton: Skeleton3D
var player: AnimationPlayer
var placement: FootPlacement

var _gravity: float = ProjectSettings.get_setting(GRAVITY_SETTING)
var _clip_rate: float = 1.0
var _paths: Dictionary[StringName, ClipPath] = {}


func _ready() -> void:
	clips = GaitClips.from_json(gait_table_path)
	blend_table = BlendTable.from_json(blend_table_path)
	player = model.find_children("*", "AnimationPlayer", true, false)[0]
	skeleton = model.find_children("*", "Skeleton3D", true, false)[0]
	tree = AnimationTree.new()
	tree.name = "AnimationTree"
	add_child(tree)
	tree.root_node = tree.get_path_to(model)
	tree.anim_player = tree.get_path_to(player)
	tree.tree_root = tree_root if tree_root != null else LocomotionTree.build_layers(clips, tuning)
	tree.root_motion_track = ROOT_TRACK
	tree.root_motion_local = true
	tree.callback_mode_process = AnimationMixer.ANIMATION_CALLBACK_MODE_PROCESS_MANUAL
	tree.active = true
	tree.set(LocomotionTree.PACE, tuning.pace_scale())
	skeleton.modifier_callback_mode_process = Skeleton3D.MODIFIER_CALLBACK_MODE_PROCESS_MANUAL
	feet = FootContacts.new(skeleton)
	ProceduralRig.attach(self)


func set_pace(pace: float) -> void:
	tuning.locomotion_pace = maxf(pace, tuning.locomotion_pace_step)
	tree.set(LocomotionTree.PACE, tuning.pace_scale() * _clip_rate)


func set_clip_rate(rate: float) -> void:
	if rate == _clip_rate:
		return
	_clip_rate = rate
	tree.set(LocomotionTree.PACE, tuning.pace_scale() * _clip_rate)


func clip_seconds_per_second() -> float:
	return tuning.locomotion_rate() * _clip_rate


func gravity() -> float:
	return _gravity


func playback() -> AnimationNodeStateMachinePlayback:
	return tree.get(LocomotionTree.PLAYBACK)


func locomotion_kind() -> LocomotionTree.Kind:
	var current := playback()
	return LocomotionTree.kind_of(current.get_current_node()) if current != null else LocomotionTree.Kind.OTHER


func seek(state: StringName, seconds: float) -> void:
	tree.set(LocomotionTree.seek_request(state), seconds)


func step(delta: float, steer_yaw: float) -> void:
	_animate(delta)
	var model_turn := model.transform.basis.get_rotation_quaternion()
	var clip_turn := model_turn * tree.get_root_motion_rotation() * model_turn.inverse()
	quaternion = (quaternion * clip_turn * Quaternion(Vector3.UP, steer_yaw)).normalized()
	var planar := quaternion * (model.transform.basis * tree.get_root_motion_position())
	planar.y = 0.0
	_move_on_floor(planar / delta, delta)


func drive(delta: float, planar_velocity: Vector3, steer_yaw: float) -> void:
	_animate(delta)
	quaternion = (quaternion * Quaternion(Vector3.UP, steer_yaw)).normalized()
	_move_on_floor(planar_velocity, delta)


func clip_path(clip: StringName) -> ClipPath:
	if not _paths.has(clip):
		_paths[clip] = ClipPath.measure(player.get_animation(clip), ROOT_TRACK, model.transform.basis)
	return _paths[clip]


func _move_on_floor(planar_velocity: Vector3, delta: float) -> void:
	last_root_step = planar_velocity * delta
	velocity = Vector3(planar_velocity.x, velocity.y - _gravity * delta, planar_velocity.z)
	if is_on_floor():
		var normal := get_floor_normal()
		velocity.y = -(normal.x * planar_velocity.x + normal.z * planar_velocity.z) / normal.y
	move_and_slide()
	skeleton.advance(delta)


func air_step(delta: float, intent: MoveIntent, gravity_scale: float = 1.0) -> void:
	_animate(delta)
	var planar := Vector3(velocity.x, 0.0, velocity.z)
	if intent.direction != Vector3.ZERO:
		var gait_speed: float = clips.speed_m_s.get(GaitClips.GAITS[int(intent.gait)], 0.0)
		planar = planar.move_toward(intent.direction * maxf(gait_speed, planar.length()), tuning.air_accel_m_s2 * delta)
	if planar.length() > 0.1:
		var gap := wrapf(atan2(-planar.x, -planar.z) - rotation.y, -PI, PI)
		var limit := deg_to_rad(tuning.air_turn_rate_deg_s) * delta
		rotation.y += clampf(gap, -limit, limit)
	velocity = Vector3(planar.x, velocity.y - _gravity * gravity_scale * delta, planar.z)
	last_root_step = Vector3(velocity.x, 0.0, velocity.z) * delta
	move_and_slide()
	skeleton.advance(delta)


func climb_step(delta: float) -> void:
	_animate(delta)
	last_root_step = velocity * delta
	move_and_slide()
	skeleton.advance(delta)


func _animate(delta: float) -> void:
	tree.advance(delta * tuning.animation_speed)
	feet.update(delta, tuning.plant_height_m)


func facing_yaw() -> float:
	return rotation.y


func planar_speed() -> float:
	return last_root_step.length() / maxf(get_physics_process_delta_time(), 0.0001)
