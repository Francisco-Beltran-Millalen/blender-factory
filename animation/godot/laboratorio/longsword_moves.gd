class_name LongswordMoves
extends RefCounted

const PREFIX := "longsword-"
const TELEGRAPH := "-telegraph"
const STRIKE := "-strike"
const RECOVERY := "-recovery"

var guards: Array[String] = []
var starts: Dictionary[String, String] = {}
var ends: Dictionary[String, String] = {}


static func from_json(path: String) -> LongswordMoves:
	var table: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(path))
	var found := LongswordMoves.new()
	found.guards.assign(table["guards"] as Array)
	var moves: Dictionary = table["moves"]
	for move: String in moves:
		var entry: Dictionary = moves[move]
		found.starts[move] = entry["from"]
		found.ends[move] = entry["to"]
	return found


static func clip(piece: String) -> StringName:
	return StringName(PREFIX + piece)


static func guard_state(guard: String) -> StringName:
	return StringName("guard-" + guard)


static func switch_state(from: String, to: String) -> StringName:
	return StringName("guard-%s-to-%s" % [from, to])


func names() -> Array[String]:
	return starts.keys()


func move_of(state: StringName) -> String:
	for move in starts:
		if state in [StringName(move + TELEGRAPH), StringName(move + STRIKE), StringName(move + RECOVERY)]:
			return move
	return ""
