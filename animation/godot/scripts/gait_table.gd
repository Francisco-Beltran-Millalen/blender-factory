class_name GaitTable
extends RefCounted

## Las marchas de un personaje ordenadas por velocidad: qué animación es cada
## una, a qué velocidad fue hecha y cuánto avanza por ciclo. Sale del JSON que
## exporta Blender junto al modelo (`generador/export_godot.py`).

var _names: Array[StringName] = []
var _speeds: Array[float] = []
var _strides: Array[float] = []
var _starts: Array[StringName] = []
var _stops: Array[StringName] = []
var _mirrored_stops: Array[StringName] = []
var _stop_brake_seconds: Array[float] = []
var _pivots: Array[Dictionary] = []
var _directions: Dictionary = {}

func _init(data: Dictionary) -> void:
	_directions = data.get("directions", {}) as Dictionary
	var gaits: Array = (data.get("gaits", {}) as Dictionary).values()
	gaits.sort_custom(func(a: Dictionary, b: Dictionary) -> bool: return a["speed_m_s"] < b["speed_m_s"])
	for gait: Dictionary in gaits:
		_names.append(StringName(gait["loop"] as String))
		_speeds.append(gait["speed_m_s"] as float)
		_strides.append(gait["stride_m"] as float)
		_starts.append(StringName(gait.get("start", "") as String))
		_stops.append(StringName(gait.get("stop", "") as String))
		_mirrored_stops.append(StringName(gait.get("stop_mirrored", gait.get("stop", "")) as String))
		_stop_brake_seconds.append(gait.get("stop_brake_seconds", 0.0) as float)
		_pivots.append(gait.get("pivot", {}) as Dictionary)

func size() -> int:
	return _names.size()

## Segundos que tarda en quedar quieto el cuerpo en la frenada de esa marcha
## (frenando parejo). 0 si la tabla no lo trae.
func get_stop_brake_seconds(index: int) -> float:
	return _stop_brake_seconds[index]

## Giro en redondo de esa marcha: clips y tiempos, o {} si no tiene.
func get_pivot(index: int) -> Dictionary:
	return _pivots[index]

## Ciclo para moverse sin girar el cuerpo: "back", "left" o "right". Trae
## `loop`, `stride_m` y `speed_m_s`, o {} si la tabla no lo tiene.
func get_direction(direction: String) -> Dictionary:
	return _directions.get(direction, {}) as Dictionary

func get_animation(index: int) -> StringName:
	return _names[index]

## Clip que lleva del reposo al cuadro 0 del ciclo de esa marcha ("" si no hay).
func get_start(index: int) -> StringName:
	return _starts[index]

## Clip que lleva del ciclo al reposo. El normal sale de la fase 0 (pie
## izquierdo adelante); el espejo, de la fase 0,5 (pie derecho adelante).
func get_stop(index: int, mirrored: bool) -> StringName:
	return _mirrored_stops[index] if mirrored else _stops[index]

## La marcha cuya velocidad queda más cerca de `speed`.
func nearest_index(speed: float) -> int:
	var best: int = 0
	for i: int in range(1, _speeds.size()):
		if absf(_speeds[i] - speed) < absf(_speeds[best] - speed):
			best = i
	return best

func get_speed(index: int) -> float:
	return _speeds[index]

## Velocidad con que fue animada esa marcha, o -1 si la tabla no la tiene.
func get_speed_of(animation: StringName) -> float:
	var index: int = _names.find(animation)
	return _speeds[index] if index >= 0 else -1.0

func get_slowest_speed() -> float:
	return _speeds[0] if not _speeds.is_empty() else 0.0

func get_fastest_speed() -> float:
	return _speeds[-1] if not _speeds.is_empty() else 0.0

## Metros por ciclo a esa velocidad: lineal entre marchas vecinas, igual que
## mezcla las poses el BlendSpace1D. Fuera del rango vale la marcha del extremo.
func stride_at(speed: float) -> float:
	if _strides.is_empty():
		return 1.0
	if speed <= _speeds[0]:
		return _strides[0]
	for i: int in range(1, _speeds.size()):
		if speed <= _speeds[i]:
			var weight: float = inverse_lerp(_speeds[i - 1], _speeds[i], speed)
			return lerpf(_strides[i - 1], _strides[i], weight)
	return _strides[-1]

## Ciclos por segundo con los que los pies no resbalan a esa velocidad.
func cycles_per_second(speed: float) -> float:
	return speed / stride_at(speed)
