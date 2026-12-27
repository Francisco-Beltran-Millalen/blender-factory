class_name Banco
extends Node3D

## Banco de pruebas de animación: un personaje exportado desde Blender corre
## sobre un piso a cuadros de 1 m, con la misma mezcla de marchas que el juego.
## Carga `res://personajes/<nombre>/<nombre>.glb` y su `<nombre>_locomotion.json`.
##
## Cámaras: 1 tercera persona (como un juego 3D), 2 isométrica, y tres fijas
## para juzgar la animación: 3 perfil, 4 frente, 5 atrás.
## En 1 y 2, WASD mueve respecto a la cámara y el personaje gira hacia donde va;
## arrastrar el ratón orbita y la rueda acerca. En las fijas, W avanza y A/D giran.
## C mantenida camina, Shift corre, Espacio cámara lenta, N siguiente personaje.

@export var character: String = "goblin"
@export var acceleration: float = 6.0
@export var deceleration: float = 8.0
## Giro del personaje hacia la dirección pedida (cámaras libres).
@export var facing_degrees_per_second: float = 540.0
## Giro con A/D en las cámaras fijas.
@export var turn_degrees_per_second: float = 120.0
@export var slow_motion_scale: float = 0.25
@export var look_height: float = 0.75
@export var orbit_radians_per_pixel: float = 0.006
## Giro en redondo: velocidad mínima y cuánto hay que desviarse de la dirección que se lleva.
@export var pivot_min_speed: float = 1.8
@export var pivot_min_degrees: float = 135.0

enum View { THIRD_PERSON, ISOMETRIC, SIDE, FRONT, BACK }

const CHARACTERS_DIR: String = "res://personajes"
const VIEW_NAMES: Array[String] = ["tercera persona", "isométrica", "perfil", "frente", "atrás"]
## Cámaras fijas: posición respecto al personaje (adelante es -Z, derecha +X).
const FIXED_OFFSETS: Dictionary = {
	View.SIDE: Vector3(4.5, 0.9, 0.0),
	View.FRONT: Vector3(0.0, 0.9, -5.0),
	View.BACK: Vector3(0.0, 1.4, 5.0),
}
const ISOMETRIC_PITCH: float = -0.6155      # 35,26°: el ángulo de la proyección isométrica
const ISOMETRIC_DISTANCE: float = 40.0
const FLOOR_SHADER: String = """
shader_type spatial;
varying vec3 world_position;
void vertex() {
	world_position = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
}
void fragment() {
	vec2 cell = floor(world_position.xz);
	float odd = mod(cell.x + cell.y, 2.0);
	ALBEDO = mix(vec3(0.30, 0.32, 0.30), vec3(0.42, 0.44, 0.42), odd);
	ROUGHNESS = 0.95;
}
"""

var _walker: Node3D
var _camera: Camera3D
var _floor: MeshInstance3D
var _hud: Label
var _animator: LocomotionAnimator
var _gaits: GaitTable
var _speed: float = 0.0
var _view: View = View.THIRD_PERSON
var _orbit_yaw: float = 0.0
var _orbit_pitch: float = -0.30
var _orbit_distance: float = 5.0
var _isometric_yaw: float = PI / 4.0
var _isometric_size: float = 6.0
var _slow_motion: bool = false
var _locked: bool = false
var _move_direction: Vector3 = Vector3.FORWARD
var _pivot: Dictionary = {}
var _pivot_time: float = 0.0
var _pivot_yaw: float = 0.0
var _pivot_side: float = 0.0
var _pivot_axis: Vector3 = Vector3.FORWARD
var _pivot_scale: float = 1.0
var _pivot_entry_speed: float = 0.0
var _problem: String = ""

func _ready() -> void:
	_build_stage()
	_load_character(character)

func _build_stage() -> void:
	var sky := Environment.new()
	sky.background_mode = Environment.BG_COLOR
	sky.background_color = Color(0.55, 0.62, 0.70)
	sky.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	sky.ambient_light_color = Color(0.75, 0.78, 0.85)
	sky.ambient_light_energy = 0.6
	var world := WorldEnvironment.new()
	world.environment = sky
	add_child(world)

	var sun := DirectionalLight3D.new()
	sun.rotation_degrees = Vector3(-50.0, -35.0, 0.0)
	sun.shadow_enabled = true
	add_child(sun)

	var shader := Shader.new()
	shader.code = FLOOR_SHADER
	var material := ShaderMaterial.new()
	material.shader = shader
	var plane := PlaneMesh.new()
	plane.size = Vector2(400.0, 400.0)
	plane.material = material
	_floor = MeshInstance3D.new()
	_floor.mesh = plane
	add_child(_floor)

	_camera = Camera3D.new()
	_camera.fov = 50.0
	_camera.far = 400.0
	add_child(_camera)

	var layer := CanvasLayer.new()
	add_child(layer)
	_hud = Label.new()
	_hud.position = Vector2(16.0, 12.0)
	_hud.add_theme_font_size_override("font_size", 18)
	_hud.add_theme_color_override("font_outline_color", Color.BLACK)
	_hud.add_theme_constant_override("outline_size", 6)
	layer.add_child(_hud)

func _character_names() -> PackedStringArray:
	var names: PackedStringArray = DirAccess.get_directories_at(CHARACTERS_DIR)
	names.sort()
	return names

func _load_character(character_name: String) -> void:
	if _walker != null:
		_walker.queue_free()
	_walker = null
	_animator = null
	_gaits = null
	_speed = 0.0
	_pivot = {}
	_problem = ""
	character = character_name

	# La escena del personaje ya trae el modelo, su AnimationTree (con el árbol hecho en el editor)
	# y el LocomotionAnimator. La crea `herramientas/crear_personaje.gd` la primera vez.
	var scene_file: String = "%s/%s/%s.tscn" % [CHARACTERS_DIR, character_name, character_name]
	var scene := load(scene_file) as PackedScene if ResourceLoader.exists(scene_file) else null
	if scene == null:
		_problem = "Falta %s. Crearla con: godot --headless --path godot -s herramientas/crear_personaje.gd" % scene_file
		return
	_walker = scene.instantiate() as Node3D
	add_child(_walker)
	_animator = _walker.get_node_or_null("LocomotionAnimator") as LocomotionAnimator
	_gaits = _animator.get_gaits() if _animator != null else null
	if _gaits == null or _gaits.size() == 0:
		_problem = "%s no tiene un LocomotionAnimator con marchas" % scene_file
		_animator = null
		return

func _is_free_view() -> bool:
	return _view == View.THIRD_PERSON or _view == View.ISOMETRIC

func _unhandled_input(event: InputEvent) -> void:
	var motion := event as InputEventMouseMotion
	if motion != null and motion.button_mask != 0:
		if _view == View.THIRD_PERSON:
			_orbit_yaw -= motion.relative.x * orbit_radians_per_pixel
			_orbit_pitch = clampf(_orbit_pitch - motion.relative.y * orbit_radians_per_pixel, -1.45, 0.10)
		elif _view == View.ISOMETRIC:
			_isometric_yaw -= motion.relative.x * orbit_radians_per_pixel
		return
	var button := event as InputEventMouseButton
	if button != null and button.pressed:
		var zoom: float = 1.0
		if button.button_index == MOUSE_BUTTON_WHEEL_UP:
			zoom = 0.9
		elif button.button_index == MOUSE_BUTTON_WHEEL_DOWN:
			zoom = 1.1
		if _view == View.ISOMETRIC:
			_isometric_size = clampf(_isometric_size * zoom, 2.0, 30.0)
		else:
			_orbit_distance = clampf(_orbit_distance * zoom, 1.5, 25.0)
		return
	var key := event as InputEventKey
	if key == null or not key.pressed or key.echo:
		return
	match key.physical_keycode:
		KEY_1, KEY_2, KEY_3, KEY_4, KEY_5:
			_view = (key.physical_keycode - KEY_1) as View
		KEY_SPACE:
			_slow_motion = not _slow_motion
			Engine.time_scale = slow_motion_scale if _slow_motion else 1.0
		KEY_F:
			_locked = not _locked
		KEY_N:
			var names: PackedStringArray = _character_names()
			if names.size() > 1:
				_load_character(names[(names.find(character) + 1) % names.size()])

func _wanted_gait() -> int:
	if Input.is_physical_key_pressed(KEY_SHIFT):
		return _gaits.size() - 1
	if Input.is_physical_key_pressed(KEY_C):
		return 0
	return mini(1, _gaits.size() - 1)

func _axis(negative: Key, positive: Key) -> float:
	return float(Input.is_physical_key_pressed(positive)) - float(Input.is_physical_key_pressed(negative))

func _camera_yaw() -> float:
	return _orbit_yaw if _view == View.THIRD_PERSON else _isometric_yaw

## Hacia dónde se pide ir, en el mundo (cero = nada). En las cámaras fijas W es "adelante del personaje".
func _wanted_direction() -> Vector3:
	if not _is_free_view():
		return -_walker.basis.z if Input.is_physical_key_pressed(KEY_W) else Vector3.ZERO
	var stick := Vector3(_axis(KEY_A, KEY_D), 0.0, _axis(KEY_W, KEY_S))
	if stick.is_zero_approx():
		return Vector3.ZERO
	return Basis(Vector3.UP, _camera_yaw()) * stick.normalized()

## Un vector del mundo visto desde el personaje: x a la derecha, y adelante.
func _to_local(world: Vector3) -> Vector2:
	return Vector2(world.dot(_walker.basis.x), world.dot(-_walker.basis.z))

## Velocidad a la que se quiere ir en esa dirección (vista desde el cuerpo): de frente la de la
## marcha pedida; hacia atrás y de lado, la de esos ciclos.
func _target_speed(local: Vector2, wanted: int) -> float:
	var weights: Vector2 = local / (absf(local.x) + absf(local.y))
	var forward: float = _gaits.get_speed(wanted)
	var back: Dictionary = _gaits.get_direction("back")
	var side: Dictionary = _gaits.get_direction("left")
	return maxf(weights.y, 0.0) * forward \
		+ maxf(-weights.y, 0.0) * (back["speed_m_s"] as float if not back.is_empty() else forward) \
		+ absf(weights.x) * (side["speed_m_s"] as float if not side.is_empty() else forward)

## El cuerpo avanza en el mismo cuadro en que avanza la animación (no en el de
## física): si fueran relojes distintos, el pie apoyado temblaría sobre el piso.
func _advance(delta: float) -> void:
	if not _pivot.is_empty():
		_advance_pivot(delta)
		return
	var wanted: int = _wanted_gait()
	var direction: Vector3 = _wanted_direction()
	var has_input: bool = not direction.is_zero_approx()
	var locked: bool = _locked and _is_free_view()
	if not _is_free_view():
		_walker.rotate_y(-deg_to_rad(turn_degrees_per_second) * _axis(KEY_A, KEY_D) * delta)
	elif locked:
		# Orientación fija: el cuerpo mira hacia donde mira la cámara y camina hacia cualquier lado.
		_walker.rotation.y = rotate_toward(_walker.rotation.y, _camera_yaw(), deg_to_rad(facing_degrees_per_second) * delta)
	elif has_input:
		var wanted_yaw: float = atan2(-direction.x, -direction.z)
		if _try_pivot(wanted_yaw):
			if _pivot.has("waiting"):
				# Espera a que pise el pie siguiente: sigue derecho un instante más.
				_pivot = {}
				_walker.position += -_walker.basis.z * _speed * delta
				_animator.tick(delta, Vector2(0.0, _speed), Vector2(0.0, 1.0), wanted)
			else:
				_advance_pivot(delta)
			return
		_walker.rotation.y = rotate_toward(_walker.rotation.y, wanted_yaw, deg_to_rad(facing_degrees_per_second) * delta)

	if locked:
		# Aquí la velocidad es un vector: cambiar de lado frena y vuelve a acelerar, no salta.
		var wanted_velocity: Vector3 = direction * _target_speed(_to_local(direction), wanted) if has_input else Vector3.ZERO
		var velocity: Vector3 = (_move_direction * _speed).move_toward(wanted_velocity, acceleration * delta)
		_speed = velocity.length()
		if _speed > 0.001:
			_move_direction = velocity / _speed
	else:
		_move_direction = -_walker.basis.z
		var target: float = _gaits.get_speed(wanted) if has_input else 0.0
		if _animator.holds_speed():
			target = _speed                # la frenada espera a que pise el pie siguiente
		var braking: float = _animator.get_stop_deceleration()
		if braking <= 0.0:
			braking = deceleration
		_speed = move_toward(_speed, target, (acceleration if target > _speed else braking) * delta)
	_walker.position += _move_direction * _speed * delta
	_animator.tick(delta, _to_local(_move_direction) * _speed, _to_local(direction), wanted)

## Pedir la dirección contraria yendo rápido no gira sobre el eje: frena sobre un pie, da la vuelta y sale.
func _try_pivot(wanted_yaw: float) -> bool:
	if _speed < pivot_min_speed or absf(angle_difference(_walker.rotation.y, wanted_yaw)) < deg_to_rad(pivot_min_degrees):
		return false
	_pivot = _animator.start_pivot(_speed)
	if _pivot.is_empty():
		return false
	if _pivot.has("waiting"):
		return true
	# Puede entrar al clip ya avanzado (el pie se apoyó hace un momento): el perfil parte de ese instante.
	_pivot_time = _pivot["start_seconds"]
	_pivot_side = 0.0
	_pivot_yaw = _walker.rotation.y
	_pivot_axis = -_walker.basis.z
	_pivot_scale = _speed / (_pivot["gait_speed_m_s"] as float)
	_pivot_entry_speed = _speed / (1.0 - _pivot_time / (_pivot["brake_seconds"] as float))
	return true

## Mueve y gira el cuerpo con el mismo perfil con que se hizo la animación del giro.
func _advance_pivot(delta: float) -> void:
	_pivot_time += delta
	var brake: float = _pivot["brake_seconds"]
	var total: float = _pivot["seconds"]
	var turn: float = smoothstep(_pivot["turn_start_seconds"] as float, _pivot["turn_end_seconds"] as float, _pivot_time)
	_walker.rotation.y = _pivot_yaw + (_pivot["turn_sign"] as float) * PI * turn
	# Mientras gira, el cuerpo se corre hacia el pie de freno (el lado contrario al giro): así ese pie
	# no tiene que cruzarse para quedar de su lado al salir.
	var side: float = (_pivot.get("side_shift_m", 0.0) as float) * turn
	var right := Vector3(-_pivot_axis.z, 0.0, _pivot_axis.x)
	_walker.position += right * (_pivot["side_sign"] as float) * (side - _pivot_side)
	_pivot_side = side
	var along: float                                   # velocidad sobre la dirección en que venía
	if _pivot_time < brake:
		along = _pivot_entry_speed * (1.0 - _pivot_time / brake)
	else:
		along = -(_pivot["exit_speed_m_s"] as float) * _pivot_scale * (_pivot_time - brake) / (total - brake)
	_walker.position += _pivot_axis * along * delta
	_speed = absf(along)
	_animator.tick(delta, Vector2(0.0, _speed), Vector2(0.0, 1.0), _wanted_gait())
	if _pivot_time >= total:
		_walker.rotation.y = wrapf(_pivot_yaw + (_pivot["turn_sign"] as float) * PI, -PI, PI)
		_move_direction = -_walker.basis.z
		_pivot = {}

func _place_camera() -> void:
	var target: Vector3 = _walker.global_position + Vector3(0.0, look_height, 0.0)
	match _view:
		View.THIRD_PERSON:
			_camera.projection = Camera3D.PROJECTION_PERSPECTIVE
			var arm: Vector3 = Basis.from_euler(Vector3(_orbit_pitch, _orbit_yaw, 0.0)) * Vector3(0.0, 0.0, _orbit_distance)
			_camera.global_position = target + arm
			_camera.global_position.y = maxf(_camera.global_position.y, 0.15)
		View.ISOMETRIC:
			_camera.projection = Camera3D.PROJECTION_ORTHOGONAL
			_camera.size = _isometric_size
			_camera.global_position = target + Basis.from_euler(Vector3(ISOMETRIC_PITCH, _isometric_yaw, 0.0)) * Vector3(0.0, 0.0, ISOMETRIC_DISTANCE)
		_:
			_camera.projection = Camera3D.PROJECTION_PERSPECTIVE
			var offset: Vector3 = FIXED_OFFSETS[_view]
			_camera.global_position = _walker.global_transform * (offset * (_orbit_distance / 5.0))
	_camera.look_at(target)

func _process(delta: float) -> void:
	if _walker == null or _animator == null:
		_hud.text = _problem
		return
	_advance(delta)
	# El piso se dibuja por posición en el mundo: seguir al personaje no mueve los cuadros.
	_floor.position = Vector3(_walker.position.x, 0.0, _walker.position.z)
	_place_camera()
	_hud.text = _hud_text()

func _hud_text() -> String:
	var state: String = "marcha"
	match _animator.get_transition():
		LocomotionAnimator.Transition.STARTING:
			state = "arranque (%s)" % _animator.get_transition_clip()
		LocomotionAnimator.Transition.STOPPING:
			state = "frenada (%s)" % _animator.get_transition_clip()
		LocomotionAnimator.Transition.PIVOTING:
			state = "giro en redondo (%s)" % _animator.get_transition_clip()
		_:
			if _animator.get_moving_amount() < 0.05:
				state = "reposo"
	var gait_speeds: PackedStringArray = []
	for i: int in _gaits.size():
		gait_speeds.append("%s %.1f" % [_gaits.get_animation(i), _gaits.get_speed(i)])
	var move_help: String = "WASD mover · arrastrar el ratón orbita · rueda acerca" if _is_free_view() \
		else "W avanzar · A/D girar · rueda acerca"
	return "\n".join(PackedStringArray([
		"%s   (marchas en m/s: %s)" % [character, ", ".join(gait_speeds)],
		"velocidad %.2f m/s   %d pasos/min   zancada %.2f m" % [
			_speed, roundi(_animator.get_cycles_per_second() * 120.0) if _speed > 0.05 else 0, _gaits.stride_at(_speed)],
		"estado: %s   fase del ciclo %.2f" % [state, _animator.get_cycle_phase()],
		"cámara: %s%s%s" % [VIEW_NAMES[_view], "   ORIENTACIÓN FIJA" if _locked and _is_free_view() else "",
			"   CÁMARA LENTA x%.2f" % slow_motion_scale if _slow_motion else ""],
		"",
		"%s · C caminar · Shift correr" % move_help,
		"F orientación fija (camina de lado y hacia atrás) · Espacio cámara lenta · N siguiente personaje",
		"1 tercera persona · 2 isométrica · 3 perfil · 4 frente · 5 atrás",
	]))
