extends SceneTree

## Crea, para cada personaje de `res://personajes/`, lo que le falte de:
##   <nombre>_arbol.tres  el árbol de animación (se edita en el editor del AnimationTree)
##   <nombre>.tscn        la escena del personaje: modelo + AnimationTree + LocomotionAnimator
##
##   godot --headless --path godot -s herramientas/crear_personaje.gd
##   godot --headless --path godot -s herramientas/crear_personaje.gd -- --rehacer goblin
##
## Es sólo el punto de partida. Lo que ya existe NO se pisa (puede tener
## ajustes hechos a mano en el editor), salvo que se pida con `--rehacer`.
## Hace falta que el .glb ya esté importado (abrir el proyecto en el editor).

const CHARACTERS_DIR: String = "res://personajes"

func _initialize() -> void:
	var arguments: PackedStringArray = OS.get_cmdline_user_args()
	var redo: PackedStringArray = []
	var i: int = arguments.find("--rehacer")
	if i >= 0:
		redo = arguments.slice(i + 1)
	for character: String in DirAccess.get_directories_at(CHARACTERS_DIR):
		_create(character, character in redo)
	quit()

func _create(character: String, redo: bool) -> void:
	var folder: String = "%s/%s" % [CHARACTERS_DIR, character]
	var model := load("%s/%s.glb" % [folder, character]) as PackedScene
	var table := load("%s/%s_locomotion.json" % [folder, character]) as JSON
	if model == null or table == null:
		print("%s: falta el .glb o el _locomotion.json; no se crea nada" % character)
		return
	var tree_file: String = "%s/%s_arbol.tres" % [folder, character]
	var scene_file: String = "%s/%s.tscn" % [folder, character]

	var instance := model.instantiate() as Node3D
	var player := instance.find_child("AnimationPlayer", true, false) as AnimationPlayer
	if redo or not ResourceLoader.exists(tree_file):
		var error: Error = ResourceSaver.save(_build_tree(GaitTable.new(table.data as Dictionary), player), tree_file)
		print("%s: árbol %s (%s)" % [character, tree_file, error_string(error)])
	else:
		print("%s: el árbol ya existe, no se toca" % character)

	if redo or not ResourceLoader.exists(scene_file):
		var scene_root := Node3D.new()
		scene_root.name = character.capitalize().replace(" ", "")
		instance.name = "Modelo"
		instance.rotation.y = PI          # Blender exporta mirando a +Z; en el juego adelante es -Z
		scene_root.add_child(instance)
		instance.owner = scene_root
		var tree := AnimationTree.new()
		tree.name = "AnimationTree"
		scene_root.add_child(tree)
		tree.owner = scene_root
		tree.root_node = tree.get_path_to(instance)
		tree.anim_player = tree.get_path_to(player)
		tree.tree_root = load(tree_file) as AnimationNodeBlendTree
		var animator := LocomotionAnimator.new()
		animator.name = "LocomotionAnimator"
		animator.gait_table = table
		scene_root.add_child(animator)
		animator.owner = scene_root
		var packed := PackedScene.new()
		packed.pack(scene_root)
		var error: Error = ResourceSaver.save(packed, scene_file)
		print("%s: escena %s (%s)" % [character, scene_file, error_string(error)])
		scene_root.free()
	else:
		instance.free()
		print("%s: la escena ya existe, no se toca" % character)

func _cycle(animation: StringName) -> AnimationNodeAnimation:
	# Todos los ciclos estirados a 1 s: así comparten fase y los pies de dos
	# marchas mezcladas pisan juntos. La duración real la da el nodo `cadence`.
	var node := AnimationNodeAnimation.new()
	node.animation = animation
	node.use_custom_timeline = true
	node.timeline_length = 1.0
	node.stretch_time_scale = true
	node.loop_mode = Animation.LOOP_LINEAR
	return node

## transition (OneShot) <- moving (Blend2: idle | cadence <- seek <- direction)
##                      <- transition_seek <- transition_clip
## direction (BlendSpace2D): forward = BlendSpace1D de las marchas por velocidad; back, left, right.
func _build_tree(gaits: GaitTable, player: AnimationPlayer) -> AnimationNodeBlendTree:
	var idle := AnimationNodeAnimation.new()
	idle.animation = &"idle"

	var locomotion := AnimationNodeBlendSpace1D.new()
	locomotion.min_space = 0.0
	locomotion.max_space = gaits.get_fastest_speed()
	locomotion.sync = true
	for i: int in gaits.size():
		locomotion.add_blend_point(_cycle(gaits.get_animation(i)), gaits.get_speed(i), -1, gaits.get_animation(i))

	# Dirección del movimiento respecto al cuerpo: x a la derecha, y adelante.
	var direction := AnimationNodeBlendSpace2D.new()
	direction.min_space = Vector2(-1.0, -1.0)
	direction.max_space = Vector2(1.0, 1.0)
	direction.sync = true
	direction.add_blend_point(locomotion, Vector2(0.0, 1.0), -1, &"forward")
	for entry: Array in [["back", Vector2(0.0, -1.0)], ["left", Vector2(-1.0, 0.0)], ["right", Vector2(1.0, 0.0)]]:
		var cycle: Dictionary = gaits.get_direction(entry[0] as String)
		if not cycle.is_empty() and player != null and player.has_animation(cycle["loop"] as String):
			direction.add_blend_point(_cycle(StringName(cycle["loop"] as String)), entry[1] as Vector2, -1, StringName(entry[0] as String))

	var shot := AnimationNodeOneShot.new()
	shot.fadein_time = 0.1
	shot.fadeout_time = 0.15
	# sync: la marcha sigue avanzando aunque se esté en reposo, así su fase no se pierde.
	var moving := AnimationNodeBlend2.new()
	moving.sync = true

	var blend_tree := AnimationNodeBlendTree.new()
	blend_tree.add_node(&"direction", direction, Vector2(-760.0, 120.0))
	blend_tree.add_node(&"seek", AnimationNodeTimeSeek.new(), Vector2(-540.0, 120.0))
	blend_tree.add_node(&"cadence", AnimationNodeTimeScale.new(), Vector2(-340.0, 120.0))
	blend_tree.add_node(&"idle", idle, Vector2(-340.0, -60.0))
	blend_tree.add_node(&"moving", moving, Vector2(-120.0, 20.0))
	blend_tree.add_node(&"transition_clip", AnimationNodeAnimation.new(), Vector2(-540.0, 320.0))
	blend_tree.add_node(&"transition_seek", AnimationNodeTimeSeek.new(), Vector2(-340.0, 320.0))
	blend_tree.add_node(&"transition", shot, Vector2(100.0, 120.0))
	blend_tree.set_node_position(&"output", Vector2(340.0, 120.0))
	blend_tree.connect_node(&"transition_seek", 0, &"transition_clip")
	blend_tree.connect_node(&"seek", 0, &"direction")
	blend_tree.connect_node(&"cadence", 0, &"seek")
	blend_tree.connect_node(&"moving", 0, &"idle")
	blend_tree.connect_node(&"moving", 1, &"cadence")
	blend_tree.connect_node(&"transition", 0, &"moving")
	blend_tree.connect_node(&"transition", 1, &"transition_seek")
	blend_tree.connect_node(&"output", 0, &"transition")
	return blend_tree
