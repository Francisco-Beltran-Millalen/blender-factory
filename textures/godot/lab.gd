extends Node3D

const PROFILES: Array[String] = ["unlit", "painted", "pbr"]
const LIGHTS: Array[String] = ["front", "back", "dark"]
const OUT: String = "res://../out"
const WORK: String = "res://../work"
const TARGET: Vector3 = Vector3(0.0, 0.95, 0.0)

var recipe: String = "orc_female"
var profile: int = 1
var light: int = 0
var clip: int = 0
var turn: float = 0.5
var tilt: float = 0.1
var distance: float = 4.3
var model: Node3D
var player: AnimationPlayer
var clips: PackedStringArray = []
var lamps: Node3D
var camera: Camera3D
var environment: Environment
var label: Label


func _ready() -> void:
	var arguments: PackedStringArray = OS.get_cmdline_user_args()
	for argument: String in arguments:
		if argument.begins_with("recipe="):
			recipe = argument.trim_prefix("recipe=")
	build_stage()
	if arguments.has("shots"):
		await take_shots()
		get_tree().quit()
		return
	show_model()
	set_light()


func build_stage() -> void:
	environment = Environment.new()
	environment.background_mode = Environment.BG_COLOR
	environment.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	environment.tonemap_mode = Environment.TONE_MAPPER_LINEAR
	var sky: Sky = Sky.new()
	var sky_material: ProceduralSkyMaterial = ProceduralSkyMaterial.new()
	sky_material.sky_top_color = Color(0.45, 0.5, 0.58)
	sky_material.sky_horizon_color = Color(0.7, 0.68, 0.64)
	sky_material.ground_bottom_color = Color(0.12, 0.11, 0.1)
	sky_material.ground_horizon_color = Color(0.4, 0.38, 0.35)
	sky.sky_material = sky_material
	environment.sky = sky
	environment.reflected_light_source = Environment.REFLECTION_SOURCE_SKY
	var world: WorldEnvironment = WorldEnvironment.new()
	world.environment = environment
	add_child(world)
	var floor_mesh: MeshInstance3D = MeshInstance3D.new()
	var plane: PlaneMesh = PlaneMesh.new()
	plane.size = Vector2(40.0, 40.0)
	var floor_material: StandardMaterial3D = StandardMaterial3D.new()
	floor_material.albedo_color = Color(0.36, 0.36, 0.36)
	floor_material.roughness = 0.9
	plane.material = floor_material
	floor_mesh.mesh = plane
	add_child(floor_mesh)
	camera = Camera3D.new()
	camera.fov = 32.0
	add_child(camera)
	lamps = Node3D.new()
	add_child(lamps)
	label = Label.new()
	label.position = Vector2(16.0, 12.0)
	add_child(label)
	place_camera()


func place_camera() -> void:
	var offset: Vector3 = Vector3(sin(turn) * cos(tilt), sin(tilt), cos(turn) * cos(tilt)) * distance
	camera.look_at_from_position(TARGET + offset, TARGET)


func show_model() -> void:
	var moment: float = 0.0
	if player != null and player.is_playing():
		moment = player.current_animation_position
	if model != null:
		model.queue_free()
	player = null
	var path: String = ProjectSettings.globalize_path("%s/%s/%s_%s.glb" % [OUT, recipe, recipe, PROFILES[profile]])
	var document: GLTFDocument = GLTFDocument.new()
	var state: GLTFState = GLTFState.new()
	var error: Error = document.append_from_file(path, state)
	assert(error == OK, "Cannot read %s" % path)
	model = document.generate_scene(state) as Node3D
	add_child(model)
	for node: Node in model.find_children("*", "AnimationPlayer", true, false):
		player = node as AnimationPlayer
	if player != null:
		clips = player.get_animation_list()
		for animation_name: String in clips:
			player.get_animation(animation_name).loop_mode = Animation.LOOP_LINEAR
		player.play(clips[clip % clips.size()])
		player.seek(moment, true)
	refresh_label()


func add_lamp(energy: float, at: Vector3, color: Color, reach: float) -> void:
	var lamp: SpotLight3D = SpotLight3D.new()
	lamp.light_energy = energy
	lamp.light_color = color
	lamp.spot_range = reach
	lamp.spot_angle = 40.0
	lamp.spot_attenuation = 0.6
	lamp.shadow_enabled = true
	lamp.light_size = 0.2
	lamps.add_child(lamp)
	lamp.look_at_from_position(at, Vector3(0.0, 1.0, 0.0))


func set_light() -> void:
	for lamp: Node in lamps.get_children():
		lamp.free()
	match LIGHTS[light]:
		"front":
			set_ambient(Color(0.34, 0.35, 0.38), 0.75)
			add_lamp(7.0, Vector3(0.6, 2.8, 3.8), Color(1.0, 0.93, 0.84), 9.0)
		"back":
			set_ambient(Color(0.2, 0.22, 0.27), 0.6)
			add_lamp(14.0, Vector3(-1.6, 2.9, -3.0), Color(1.0, 0.9, 0.75), 9.0)
		"dark":
			set_ambient(Color(0.05, 0.06, 0.1), 0.6)
			add_lamp(3.0, Vector3(2.4, 2.0, 1.8), Color(1.0, 0.5, 0.2), 6.0)
			add_lamp(2.5, Vector3(-2.6, 2.6, -1.6), Color(0.35, 0.5, 1.0), 6.0)
	refresh_label()


func set_ambient(color: Color, energy: float) -> void:
	environment.background_color = color
	environment.ambient_light_color = color
	environment.ambient_light_energy = energy * 2.0
	environment.background_energy_multiplier = 1.0


func refresh_label() -> void:
	var clip_name: String = clips[clip % clips.size()] if clips.size() > 0 else "-"
	label.text = "%s   P profile: %s   L light: %s   C clip: %s   drag to turn, wheel to zoom" % [recipe, PROFILES[profile], LIGHTS[light], clip_name]


func _unhandled_input(event: InputEvent) -> void:
	if event is InputEventMouseMotion and (event as InputEventMouseMotion).button_mask & MOUSE_BUTTON_MASK_LEFT:
		var motion: InputEventMouseMotion = event as InputEventMouseMotion
		turn -= motion.relative.x * 0.01
		tilt = clampf(tilt + motion.relative.y * 0.01, -0.3, 1.3)
		place_camera()
	elif event is InputEventMouseButton and event.is_pressed():
		var button: InputEventMouseButton = event as InputEventMouseButton
		if button.button_index == MOUSE_BUTTON_WHEEL_UP:
			distance = maxf(distance * 0.92, 0.6)
		elif button.button_index == MOUSE_BUTTON_WHEEL_DOWN:
			distance = minf(distance * 1.08, 14.0)
		place_camera()
	elif event is InputEventKey and event.is_pressed() and not event.is_echo():
		match (event as InputEventKey).physical_keycode:
			KEY_P:
				profile = (profile + 1) % PROFILES.size()
				show_model()
			KEY_L:
				light = (light + 1) % LIGHTS.size()
				set_light()
			KEY_C:
				clip += 1
				show_model()


func take_shots() -> void:
	label.visible = false
	get_window().size = Vector2i(480, 720)
	camera.fov = 30.0
	for index: int in PROFILES.size():
		profile = index
		for clip_name: String in ["idle-loop", "run-forward-loop"]:
			show_model()
			if clips.has(clip_name):
				player.play(clip_name)
				player.seek(0.18, true)
				player.pause()
			elif clip_name != "idle-loop":
				continue
			for light_index: int in LIGHTS.size():
				light = light_index
				set_light()
				for frame: int in 6:
					await get_tree().process_frame
				await RenderingServer.frame_post_draw
				var name_parts: Array[String] = [recipe, PROFILES[index], LIGHTS[light_index], clip_name]
				var picture: Image = get_viewport().get_texture().get_image()
				picture.save_png(ProjectSettings.globalize_path("%s/%s/godot/%s_%s_%s_%s.png" % ([WORK, recipe] + name_parts)))
	report_materials()


func report_materials() -> void:
	for node: Node in model.find_children("*", "MeshInstance3D", true, false):
		var surface: BaseMaterial3D = (node as MeshInstance3D).get_active_material(0) as BaseMaterial3D
		print("GODOT ", surface.resource_name, " normal ", surface.normal_enabled, " roughness ", surface.roughness_texture != null, " metal ", surface.metallic_texture != null, " ao ", surface.ao_enabled)
		break
