class_name GaitClips
extends RefCounted

const WALK: StringName = &"walk"
const JOG: StringName = &"jog"
const RUN: StringName = &"run"
const GAITS: Array[StringName] = [WALK, JOG, RUN]
const RIGHT_FOOT_SUFFIX := "-r"
const MIRROR_PHASE_SHIFT := 0.5
const JUMP_LATEST_ENTRY := 0.4
const TURNING_KINDS: Array[String] = ["pivot", "turn", "jump"]

var cycle_seconds: Dictionary[StringName, float] = {}
var has_pivot: Dictionary[StringName, bool] = {}
var has_jump: Dictionary[StringName, bool] = {}
var jump_takeoff_seconds: Dictionary[StringName, float] = {}
var speed_m_s: Dictionary[StringName, float] = {}
var side_speed_m_s: float = 1.0
var _exit_phase: Dictionary[StringName, float] = {}
var _brake_seconds: Dictionary[StringName, float] = {}
var _jump_takeoff_phase: Dictionary[StringName, float] = {}


static func from_json(path: String) -> GaitClips:
	var clips := GaitClips.new()
	var text := FileAccess.get_file_as_string(path)
	var parsed: Variant = JSON.parse_string(text)
	if not parsed is Dictionary:
		push_error("gait table '%s' is not a JSON object" % path)
		return clips
	var data: Dictionary = parsed
	var gaits: Dictionary = data.get("gaits", {})
	for gait in GAITS:
		var entry: Dictionary = gaits.get(String(gait), {})
		var cycle: float = entry.get("cycle_seconds", 1.0)
		clips.cycle_seconds[gait] = cycle
		var speed: float = entry.get("speed_m_s", 0.0)
		clips.speed_m_s[gait] = speed
		clips.has_pivot[gait] = entry.has("pivot")
		clips.has_jump[gait] = entry.has("jump")
		var jump: Dictionary = entry.get("jump", {})
		var takeoff: float = jump.get("takeoff_seconds", 0.0)
		clips.jump_takeoff_seconds[gait] = takeoff
		var takeoff_phase: float = jump.get("takeoff_phase", 0.0)
		clips._jump_takeoff_phase[gait] = takeoff_phase
		for kind in TURNING_KINDS:
			var turning: Dictionary = entry.get(kind, {})
			var exit_phase: float = turning.get("exit_phase", 0.0)
			var brake: float = turning.get("brake_seconds", 0.0)
			clips._exit_phase[_footed(gait, kind, false)] = exit_phase
			clips._brake_seconds[_footed(gait, kind, false)] = brake
	var directions: Dictionary = data.get("directions", {})
	var left: Dictionary = directions.get("left", {})
	var side: float = left.get("speed_m_s", 1.0)
	clips.side_speed_m_s = side
	return clips


static func start_of(gait: StringName) -> StringName:
	return StringName("%s-start" % gait)


static func stop_of(gait: StringName, right_foot: bool) -> StringName:
	return _footed(gait, "stop", right_foot)


static func pivot_of(gait: StringName, right_foot: bool) -> StringName:
	return _footed(gait, "pivot", right_foot)


static func turn_of(gait: StringName, right_foot: bool) -> StringName:
	return _footed(gait, "turn", right_foot)


static func jump_of(gait: StringName, right_foot: bool) -> StringName:
	return _footed(gait, "jump", right_foot)


static func gait_of(state: StringName) -> StringName:
	return StringName(String(state).get_slice("-", 0))


static func is_right_foot(state: StringName) -> bool:
	return String(state).ends_with(RIGHT_FOOT_SUFFIX)


static func blend_position_of(gait: StringName) -> float:
	return float(GAITS.find(gait))


static func _footed(gait: StringName, kind: String, right_foot: bool) -> StringName:
	return StringName("%s-%s%s" % [gait, kind, RIGHT_FOOT_SUFFIX if right_foot else ""])


func exit_seconds(gait: StringName, state: StringName) -> float:
	var phase: float = _exit_phase.get(_left_footed(state), 0.0) + (MIRROR_PHASE_SHIFT if is_right_foot(state) else 0.0)
	return fposmod(phase, 1.0) * cycle_seconds.get(gait, 1.0)


func jump_entry(gait: StringName, loop_seconds: float) -> Dictionary:
	var cycle: float = cycle_seconds.get(gait, 1.0)
	var run_in: float = jump_takeoff_seconds.get(gait, 0.0) / cycle
	var start: float = _jump_takeoff_phase.get(gait, 0.0) - run_in
	var phase := fposmod(loop_seconds / cycle, 1.0)
	var latest := run_in * JUMP_LATEST_ENTRY
	var best_miss := INF
	var entry := {}
	for right_foot: bool in [false, true]:
		var into := fposmod(phase - start - (MIRROR_PHASE_SHIFT if right_foot else 0.0), 1.0)
		var at := into if into <= latest else 0.0
		var miss := 0.0 if into <= latest else 1.0 - into
		if miss < best_miss:
			best_miss = miss
			entry = {"clip": jump_of(gait, right_foot), "seconds": at * cycle}
	return entry


func brake_seconds(state: StringName) -> float:
	return _brake_seconds.get(_left_footed(state), 0.0)


static func _left_footed(state: StringName) -> StringName:
	return StringName(String(state).trim_suffix(RIGHT_FOOT_SUFFIX))
