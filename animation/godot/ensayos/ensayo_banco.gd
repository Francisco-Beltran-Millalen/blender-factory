extends SceneTree

# Ensayo sin pantalla del banco: aprieta teclas, y mide el estado del animador, el mayor salto de
# pose entre cuadros y cuánto resbala el pie apoyado (velocidad en el mundo del pie más bajo).

var banco: Banco
var skel: Skeleton3D
var animator: LocomotionAnimator
var walker: Node3D
var ankle_rest := 0.0
const BONES: Array[String] = ["LeftFoot", "RightFoot", "LeftHand", "RightHand", "Head", "Hips"]

func _initialize() -> void:
	banco = (load("res://escenas/banco.tscn") as PackedScene).instantiate() as Banco
	root.add_child(banco)
	current_scene = banco
	_run()

func _key(code: Key, pressed: bool) -> void:
	var ev := InputEventKey.new()
	ev.keycode = code
	ev.physical_keycode = code
	ev.pressed = pressed
	Input.parse_input_event(ev)

func _local_pose() -> Array:
	var out := []
	var inv := walker.global_transform.affine_inverse()
	for b: String in BONES:
		out.append(inv * (skel.global_transform * skel.get_bone_global_pose(skel.find_bone(b))).origin)
	return out

func _foot(b: String) -> Vector3:
	return (skel.global_transform * skel.get_bone_global_pose(skel.find_bone(b))).origin

func _watch(label: String, seconds: float, measure_slip: bool = false, whole: bool = false) -> void:
	var t := 0.0
	var start_position := walker.position
	var prev := _local_pose()
	var prev_feet := [_foot("LeftToes"), _foot("RightToes")]
	var worst := 0.0
	var worst_bone := ""
	var seq := ""
	var last_state := -1
	var slip_sum := 0.0
	var slip_n := 0
	var dt := 1.0 / 60.0
	while t < seconds:
		await process_frame
		dt = maxf(root.get_process_delta_time(), 0.0001)
		t += dt
		var now := _local_pose()
		for i in BONES.size():
			var v: float = ((now[i] as Vector3) - (prev[i] as Vector3)).length() / dt
			if v > worst:
				worst = v
				worst_bone = BONES[i]
		var feet := [_foot("LeftToes"), _foot("RightToes")]
		if measure_slip and (whole or t > seconds * 0.5):
			# pie plano en el suelo = tobillo a su altura de reposo (medida en el reposo inicial)
			for k in 2:
				# base de los dedos a su altura de reposo = pie apoyado (plano o girando sobre la punta)
				if absf((feet[k] as Vector3).y - ankle_rest) < 0.003 and absf((prev_feet[k] as Vector3).y - ankle_rest) < 0.003:
					var d: Vector3 = (feet[k] as Vector3) - (prev_feet[k] as Vector3)
					slip_sum += Vector2(d.x, d.z).length() / dt
					slip_n += 1
		var st: int = animator.get_transition()
		if st != last_state:
			seq += "%s@%.2fs " % [["NONE", "STARTING", "STOPPING", "PIVOTING"][st], t]
			if st != 0:
				seq += "(%s) " % animator.get_transition_clip()
			last_state = st
		prev = now
		prev_feet = feet
	var slip := ""
	if slip_n > 0:
		slip = " | pie plano se mueve %.2f m/s en el suelo (%d muestras)" % [slip_sum / slip_n, slip_n]
	print("%-28s vel=%.2f avanzó %.2f m rumbo %.0f° | %s| pico de hueso %.1f m/s (%s)%s" % [
		label, banco._speed, (walker.position - start_position).length(), rad_to_deg(walker.rotation.y), seq, worst, worst_bone, slip])

func _run() -> void:
	for i in 30:
		await physics_frame
	walker = banco._walker
	animator = banco._animator
	if walker == null or animator == null:
		print("FALLO: ", banco._problem)
		quit(1)
		return
	skel = walker.find_child("Skeleton3D", true, false)
	print("animaciones: ", (walker.find_child("AnimationPlayer", true, false) as AnimationPlayer).get_animation_list())
	await _watch("reposo", 1.0)
	ankle_rest = _foot("LeftToes").y
	print("parámetros del árbol: ", banco._animator._tree.get("parameters/direction/forward/blend_position"), " ", banco._animator._tree.get("parameters/direction/blend_position"))
	_key(KEY_W, true)
	await _watch("W: trote", 3.0, true)
	_key(KEY_W, false)
	await _watch("suelta: frena", 2.0, true, true)
	_key(KEY_C, true)
	_key(KEY_W, true)
	await _watch("C+W: caminar", 3.0, true)
	_key(KEY_W, false)
	await _watch("suelta: frena", 2.0, true, true)
	_key(KEY_C, false)
	_key(KEY_SHIFT, true)
	_key(KEY_W, true)
	await _watch("Shift+W: correr", 3.0, true)
	_key(KEY_W, false)
	await _watch("suelta: frena", 2.0, true, true)
	# giro en redondo: corriendo hacia adelante, pedir de golpe la dirección contraria
	_key(KEY_W, true)
	await _watch("Shift+W: correr", 2.0)
	_key(KEY_W, false)
	_key(KEY_S, true)
	await _watch("cambia a S: giro en redondo", 1.2, true, true)
	await _watch("sigue corriendo de vuelta", 1.5, true)
	_key(KEY_S, false)
	_key(KEY_SHIFT, false)
	await _watch("suelta: frena", 2.0)
	_key(KEY_W, true)
	await _watch("W: trote", 2.0)
	_key(KEY_W, false)
	_key(KEY_S, true)
	await _watch("cambia a S: giro trotando", 1.2, true, true)
	_key(KEY_S, false)
	await _watch("suelta: frena", 2.0)
	# orientación fija: de lado y hacia atrás sin girar el cuerpo
	_key(KEY_F, true)
	_key(KEY_F, false)
	await _watch("F: orientación fija", 1.0)
	_key(KEY_A, true)
	await _watch("A: paso lateral izquierdo", 2.5, true)
	_key(KEY_A, false)
	_key(KEY_D, true)
	await _watch("D: paso lateral derecho", 2.5, true)
	_key(KEY_D, false)
	_key(KEY_S, true)
	await _watch("S: hacia atrás", 2.5, true)
	_key(KEY_S, false)
	await _watch("suelta", 1.0)
	_key(KEY_F, true)
	_key(KEY_F, false)
	_key(KEY_2, true)
	_key(KEY_2, false)
	_key(KEY_SPACE, true)
	_key(KEY_SPACE, false)
	await process_frame
	await process_frame
	print("vista=", banco._view, " cámara lenta=", banco._slow_motion, " time_scale=", Engine.time_scale)
	print(banco._hud.text)
	quit()
