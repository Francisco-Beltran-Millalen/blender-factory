class_name LongswordFighter
extends CharacterBody3D

const BODY := "personajes/humano/modelo/barbarian.glb"
const SWORD := "personajes/humano/modelo/longsword.glb"
const CLIPS := "espada/work/atomicas/humano_longsword.glb"
const MOVES := "espada/work/atomicas/longsword_moves.json"

var moves: LongswordMoves
var tree: AnimationTree
var player: AnimationPlayer
var skeleton: Skeleton3D
var waiting: String = ""

var _playback: AnimationNodeStateMachinePlayback


static func problem() -> String:
	for file: String in [BODY, SWORD, CLIPS, MOVES]:
		if not FileAccess.file_exists(workshop().path_join(file)):
			return "missing " + file
	return ""


static func workshop() -> String:
	return ProjectSettings.globalize_path("res://").path_join("..").simplify_path()


func _ready() -> void:
	moves = LongswordMoves.from_json(workshop().path_join(MOVES))
	var model := BarbarianModel.open(workshop().path_join(BODY))
	var source := BarbarianModel.open(workshop().path_join(CLIPS))
	var library := BarbarianModel.player_of(source).get_animation_library(&"")
	BarbarianModel.tidy(library)
	skeleton = BarbarianModel.skeleton_of(model)
	BarbarianModel.mount_sword(skeleton, BarbarianModel.skeleton_of(source), BarbarianModel.open(workshop().path_join(SWORD)))
	source.free()
	add_child(model)
	player = AnimationPlayer.new()
	model.add_child(player)
	player.add_animation_library(&"", library)
	tree = AnimationTree.new()
	add_child(tree)
	tree.root_node = tree.get_path_to(model)
	tree.anim_player = tree.get_path_to(player)
	tree.tree_root = LongswordTree.build(moves)
	tree.root_motion_track = NodePath(String(model.get_path_to(skeleton)) + ":Root")
	tree.callback_mode_process = AnimationMixer.ANIMATION_CALLBACK_MODE_PROCESS_MANUAL
	tree.active = true
	_playback = tree.get(LongswordTree.PLAYBACK)
	_playback.start(LongswordMoves.guard_state(moves.guards[0]))
	tree.advance(0.0)


func state() -> StringName:
	return _playback.get_current_node()


func attack(move: String) -> void:
	waiting = move


func guard(to: String) -> void:
	for from in moves.guards:
		if state() == LongswordMoves.guard_state(from) and from != to:
			_playback.travel(LongswordMoves.switch_state(from, to))


func step(seconds: float) -> void:
	if waiting != "" and _free_for(waiting):
		_playback.travel(StringName(waiting + LongswordMoves.TELEGRAPH))
		waiting = ""
	tree.advance(seconds)
	global_position += global_basis * tree.get_root_motion_position()


func _physics_process(delta: float) -> void:
	step(delta)


func _free_for(move: String) -> bool:
	var current := String(state())
	if current.ends_with(LongswordMoves.RECOVERY):
		return moves.move_of(state()) != move
	return current.trim_prefix("guard-") in moves.guards
