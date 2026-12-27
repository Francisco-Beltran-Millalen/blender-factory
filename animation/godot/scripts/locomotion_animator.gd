class_name LocomotionAnimator
extends Node

## Elige y mezcla las animaciones de marcha según la velocidad del personaje, y
## dispara arranque, frenada y giro en redondo. Nació como copia del animador
## de Whispers of Freedom, sin su pila de movimiento: quien lo usa llama a
## `tick()` una vez por cuadro, en el mismo reloj en que avanza el
## AnimationTree (por defecto, el de dibujo).
##
## El árbol NO se arma aquí: es un recurso (`<nombre>_arbol.tres`) que se abre
## y se ajusta en el editor del AnimationTree. Este script sólo le pasa
## valores (velocidad, dirección, cadencia) y dispara los clips de transición.
## Para eso espera estos nombres de nodo en el árbol: `direction` (con el
## punto `forward`), `seek`, `cadence`, `moving`, `transition`,
## `transition_seek` y `transition_clip`. Los crea `herramientas/crear_personaje.gd`.
##
## Los ciclos van estirados a 1 s para que compartan fase; la duración real la
## repone la cadencia = velocidad / zancada.

## Tabla de marchas que exporta Blender junto al modelo (`<nombre>_locomotion.json`).
@export var gait_table: JSON
@export var tree_path: NodePath = ^"../AnimationTree"
@export var blend_seconds: float = 0.2
## Bajo esta fracción de la marcha más lenta los pasos no se siguen frenando.
@export_range(0.0, 1.0) var slowest_cadence_fraction: float = 0.5
@export var play_starts_and_stops: bool = true
## Soltar por debajo de esta fracción de la marcha más lenta no frena: ya está casi quieto.
@export_range(0.0, 1.0) var stop_speed_fraction: float = 0.6
## Qué tan de frente hay que ir (1 = justo adelante) para que haya arranque y frenada.
@export_range(0.0, 1.0) var forward_dot: float = 0.9
## Qué tan rápido pasa la mezcla de una dirección a otra (1 = de adelante a un lado en 1 s).
@export var direction_change_per_second: float = 8.0
## Hasta qué parte del ciclo después de apoyar un pie se entra a la frenada o al giro de ese pie.
@export_range(0.0, 0.5) var late_entry_phase: float = 0.25
## Giro en redondo: hasta qué parte del ciclo después de apoyar un pie se gira sobre ese pie
## (más tarde se usa el que viene bajando).
@export_range(0.0, 0.5) var pivot_recent_step_phase: float = 0.1
## Cuadros que tarda en verse un salto de fase pedido al árbol (medido: 2).
@export var seek_latency_frames: float = 2.0

enum Transition { NONE, STARTING, STOPPING, PIVOTING }

const MOVING_SPEED: float = 0.1

const _IDLE: StringName = &"idle"
const _DIRECTION: StringName = &"direction"
const _SEEK: StringName = &"seek"
const _CADENCE: StringName = &"cadence"
const _MOVING: StringName = &"moving"
const _CLIP: StringName = &"transition_clip"
const _CLIP_SEEK: StringName = &"transition_seek"
const _PARAM_CLIP_SEEK: StringName = &"parameters/transition_seek/seek_request"
const _SHOT: StringName = &"transition"
const _PARAM_DIRECTION: StringName = &"parameters/direction/blend_position"
const _FORWARD: StringName = &"forward"
## La mezcla de marchas es el punto "forward" del espacio de direcciones.
const _PARAM_SPEED: StringName = &"parameters/direction/forward/blend_position"
const _PARAM_SEEK: StringName = &"parameters/seek/seek_request"
const _PARAM_CADENCE: StringName = &"parameters/cadence/scale"
const _PARAM_MOVING: StringName = &"parameters/moving/blend_amount"
const _PARAM_SHOT: StringName = &"parameters/transition/request"

var _tree: AnimationTree
var _gaits: GaitTable
var _player: AnimationPlayer
var _clip_node: AnimationNodeAnimation
var _moving_amount: float = 0.0
var _cycle_phase: float = 0.0
var _cadence: float = 0.0
var _direction: Vector2 = Vector2(0.0, 1.0)
var _transition: Transition = Transition.NONE
var _clip_left: float = 0.0
var _had_input: bool = false
var _stop_deceleration: float = 0.0
var _stop_pending: bool = false
var _handover_phase: float = 0.0
var _fade_out: float = 0.15

func _ready() -> void:
	var tree := get_node_or_null(tree_path) as AnimationTree
	if tree == null or gait_table == null:
		push_warning("LocomotionAnimator: falta el AnimationTree o la tabla de marchas; el personaje no se va a animar")
		return
	setup(tree, GaitTable.new(gait_table.data as Dictionary))

## `tree` ya tiene que estar en la escena, con `root_node`, `anim_player` y su árbol (`tree_root`) puestos.
func setup(tree: AnimationTree, gaits: GaitTable) -> void:
	var root := tree.tree_root as AnimationNodeBlendTree
	if root == null or not root.has_node(_CLIP) or not root.has_node(_SHOT):
		push_warning("LocomotionAnimator: el árbol no tiene los nodos '%s' y '%s'" % [_CLIP, _SHOT])
		return
	_tree = tree
	_gaits = gaits
	_player = tree.get_node_or_null(tree.anim_player) as AnimationPlayer
	_clip_node = root.get_node(_CLIP) as AnimationNodeAnimation
	# El fundido de salida se ajusta en el nodo del árbol; aquí sólo se lee para saber cuándo empalmar.
	_fade_out = (root.get_node(_SHOT) as AnimationNodeOneShot).fadeout_time
	_tree.active = true

func get_gaits() -> GaitTable:
	return _gaits

func get_moving_amount() -> float:
	return _moving_amount

func get_transition() -> Transition:
	return _transition

## Clip de arranque, frenada o giro que está sonando ("" si no hay ninguno).
func get_transition_clip() -> StringName:
	return _clip_node.animation if _transition != Transition.NONE else &""

func get_cycles_per_second() -> float:
	return _cadence

func get_cycle_phase() -> float:
	return _cycle_phase

## Mientras suena una frenada: cuánto tiene que frenar el cuerpo (m/s²) para
## quedar quieto justo donde la animación clava los pies. 0 si no hay frenada.
func get_stop_deceleration() -> float:
	return _stop_deceleration if _transition == Transition.STOPPING else 0.0

## Metros por ciclo yendo a `speed` en esa dirección: reparte entre la marcha
## de frente y los ciclos hacia atrás y de lado igual que los mezcla el árbol.
func _stride(speed: float) -> float:
	var forward: float = _gaits.stride_at(speed)
	var size: float = absf(_direction.x) + absf(_direction.y)
	if size < 0.05:
		return forward
	var weights: Vector2 = _direction / size
	var total: float = maxf(weights.y, 0.0) * forward
	var back: Dictionary = _gaits.get_direction("back")
	var side: Dictionary = _gaits.get_direction("left" if weights.x < 0.0 else "right")
	total += maxf(-weights.y, 0.0) * (back["stride_m"] as float if not back.is_empty() else forward)
	total += absf(weights.x) * (side["stride_m"] as float if not side.is_empty() else forward)
	return total

## `velocity`: velocidad horizontal real vista desde el cuerpo (x a la derecha, y adelante).
## `input`: hacia dónde se pide ir, en el mismo marco (cero = no se pide nada).
## `wanted_gait`: índice de la marcha pedida (0 = la más lenta); elige el arranque.
func tick(delta: float, velocity: Vector2, input: Vector2, wanted_gait: int) -> void:
	if _tree == null:
		return
	var speed: float = velocity.length()
	if speed > MOVING_SPEED:
		# La dirección cambia de a poco: un cambio de golpe (de izquierda a derecha) saltaría de una pose a otra.
		# Al invertirse pasa por el centro, que es una mezcla pareja de las direcciones: sirve de puente.
		var wanted: Vector2 = velocity / (absf(velocity.x) + absf(velocity.y))
		_direction = _direction.move_toward(wanted, direction_change_per_second * delta)
	var cadence_speed: float = maxf(speed, _gaits.get_slowest_speed() * slowest_cadence_fraction)
	_cadence = cadence_speed / _stride(cadence_speed)
	_cycle_phase = fposmod(_cycle_phase + _cadence * delta, 1.0)

	var has_input: bool = not input.is_zero_approx()
	# Arranque y frenada existen sólo de frente; de lado y hacia atrás basta la mezcla.
	var forward_input: bool = has_input and input.normalized().y >= forward_dot
	var forward_motion: bool = speed > MOVING_SPEED and velocity.y / speed >= forward_dot
	if play_starts_and_stops:
		_update_transition(has_input, forward_input, forward_motion, speed, wanted_gait, delta)
	_had_input = has_input

	# Durante el arranque la marcha ya corre por debajo, para que al terminar el clip esté en su sitio.
	var wants_moving: bool = speed > MOVING_SPEED or _transition == Transition.STARTING or _transition == Transition.PIVOTING
	_moving_amount = move_toward(_moving_amount, 1.0 if wants_moving else 0.0, delta / maxf(blend_seconds, 0.001))
	_tree.set(_PARAM_DIRECTION, _direction)
	_tree.set(_PARAM_SPEED, speed)
	_tree.set(_PARAM_CADENCE, _cadence)
	_tree.set(_PARAM_MOVING, _moving_amount)

## Empieza un giro en redondo si la marcha que corresponde a `speed` lo tiene.
## Devuelve sus tiempos (los de la tabla) más `turn_sign` (+1 gira a la
## izquierda, -1 a la derecha), `gait_speed_m_s` y `start_seconds`; {} si no
## hay giro; {"waiting": true} si hay que esperar a que pise el pie siguiente
## (volver a llamar en el próximo cuadro, sin girar ni frenar entretanto).
## Quien llama mueve y gira el cuerpo con ese perfil mientras dure.
func start_pivot(speed: float) -> Dictionary:
	if _tree == null or _transition == Transition.PIVOTING:
		return {}
	var index: int = _gaits.nearest_index(speed)
	var pivot: Dictionary = _gaits.get_pivot(index)
	if pivot.is_empty():
		return {}
	# Se gira sobre el pie que acaba de tocar el suelo; si ya pasó un rato desde que pisó, sobre el que
	# viene bajando, que se clava antes de tiempo. No se espera: el giro sale en el acto.
	# El clip normal es el del pie izquierdo (fase 0): gira hacia `turn_sign` de la tabla y el cuerpo
	# se corre a la izquierda. El espejo, todo al revés.
	var since_landing: float = fposmod(_cycle_phase, 0.5)
	var right_landed: bool = _cycle_phase >= 0.5
	var mirrored: bool = right_landed if since_landing <= pivot_recent_step_phase else not right_landed
	var clip := StringName((pivot["clip_mirrored"] if mirrored else pivot["clip"]) as String)
	if not _fire(clip, Transition.PIVOTING):
		return {}
	_handover_phase = fposmod(pivot.get("exit_phase", 0.0) as float + (0.5 if mirrored else 0.0), 1.0)
	var info: Dictionary = pivot.duplicate()
	var table_sign: float = pivot.get("turn_sign", 1.0) as float
	info["turn_sign"] = -table_sign if mirrored else table_sign
	info["side_sign"] = 1.0 if mirrored else -1.0        # +1 = hacia la derecha del rumbo que traía
	info["gait_speed_m_s"] = _gaits.get_speed(index)
	info["start_seconds"] = 0.0
	return info

## Con qué clip entrar a una frenada o un giro, y desde qué segundo. Los clips
## salen del instante en que un pie acaba de apoyarse (fase 0 el izquierdo,
## 0,5 el derecho). Si ese pie se apoyó hace poco, se entra al clip ya
## avanzado ese tiempo; si falta poco para que pise el otro, se entra al clip
## del otro pie desde el principio.
func _entry() -> Dictionary:
	var since_landing: float = fposmod(_cycle_phase, 0.5)
	return {
		# Más tarde que esto hay que esperar a que pise el otro pie: entrar antes hace resbalar el pie que aún va en el aire.
		"ready": since_landing <= late_entry_phase,
		"mirrored": _cycle_phase >= 0.5,
		"seconds": since_landing / maxf(_cadence, 0.001),
	}

## La frenada espera a que pise el pie siguiente: mientras tanto el cuerpo sigue a la velocidad que llevaba.
func holds_speed() -> bool:
	return _stop_pending

func _update_transition(has_input: bool, forward_input: bool, forward_motion: bool, speed: float, wanted_gait: int, delta: float) -> void:
	match _transition:
		Transition.NONE:
			if forward_input and not _had_input and _moving_amount < 0.05:
				_handover_phase = 0.0
				_fire(_gaits.get_start(clampi(wanted_gait, 0, _gaits.size() - 1)), Transition.STARTING)
			elif _had_input and not has_input and forward_motion and speed > _gaits.get_slowest_speed() * stop_speed_fraction:
				_stop_pending = true
			if has_input or speed <= MOVING_SPEED:
				_stop_pending = false
			if _stop_pending:
				# La frenada sale del pie izquierdo adelante (fase 0) o, en espejo, del derecho (fase 0,5).
				var entry: Dictionary = _entry()
				var index: int = _gaits.nearest_index(speed)
				if entry["ready"] as bool:
					_stop_pending = false
					if _fire(_gaits.get_stop(index, entry["mirrored"] as bool), Transition.STOPPING, entry["seconds"] as float):
						var brake_seconds: float = _gaits.get_stop_brake_seconds(index) - (entry["seconds"] as float)
						_stop_deceleration = speed / brake_seconds if brake_seconds > 0.05 else 0.0
		Transition.STARTING, Transition.PIVOTING:
			_clip_left -= delta
			if _transition == Transition.STARTING and not has_input:
				_cancel()
			elif _clip_left <= _fade_out:
				# El clip termina en una fase conocida del ciclo (0 el arranque): la marcha de abajo tiene que llegar ahí con él.
				# Se corrige en cada cuadro del fundido, porque la cadencia cambia mientras acelera.
				# Lo pedido aquí se ve `seek_latency_frames` cuadros después; sin adelantarlo, la marcha
				# queda atrasada y el pie recién apoyado se arrastra hacia adelante al terminar el clip.
				_cycle_phase = fposmod(_handover_phase + (seek_latency_frames * delta - _clip_left) * _cadence, 1.0)
				_tree.set(_PARAM_SEEK, _cycle_phase)
				if _clip_left <= 0.0:
					_transition = Transition.NONE
		Transition.STOPPING:
			_clip_left -= delta
			if has_input:
				_cancel()
			elif _clip_left <= 0.0:
				_transition = Transition.NONE

func _fire(animation: StringName, kind: Transition, from_seconds: float = 0.0) -> bool:
	if _player == null or animation == &"" or not _player.has_animation(animation):
		return false
	_clip_node.animation = animation
	_clip_left = _player.get_animation(animation).length - from_seconds
	_transition = kind
	_tree.set(_PARAM_SHOT, AnimationNodeOneShot.ONE_SHOT_REQUEST_FIRE)
	_tree.set(_PARAM_CLIP_SEEK, from_seconds)
	return true

func _cancel() -> void:
	_tree.set(_PARAM_SHOT, AnimationNodeOneShot.ONE_SHOT_REQUEST_FADE_OUT)
	_transition = Transition.NONE
