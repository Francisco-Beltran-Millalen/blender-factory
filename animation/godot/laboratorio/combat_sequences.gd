class_name CombatSequences
extends RefCounted

const ATTACK_DIRECTIONS: Array[String] = ["right", "left", "up", "thrust"]
const CHAIN: Array[String] = ["right", "left", "up", "thrust", "right"]
const WEAPON := "Espada2H"
const HOLD_PLAYS := 2

var _player: AnimationPlayer


func _init(player: AnimationPlayer) -> void:
	_player = player


func all(blades_json: String) -> Array[ClipSequence]:
	var sequences := attacks()
	sequences.append(chain())
	sequences.append_array(blocks())
	sequences.append_array(bounces(contact_seconds(blades_json)))
	return sequences


func phase(clip: StringName, marker: StringName) -> ClipSequence.Segment:
	var animation := _player.get_animation(clip)
	var start := animation.get_marker_time(marker)
	var next := animation.get_next_marker(start)
	var end := animation.length if next == &"" else animation.get_marker_time(next)
	return ClipSequence.Segment.new(clip, start, 1, end)


func whole(clip: StringName, plays: int = 1) -> ClipSequence.Segment:
	return ClipSequence.Segment.new(clip, 0.0, plays)


func attacks() -> Array[ClipSequence]:
	var sequences: Array[ClipSequence] = []
	for direction in ATTACK_DIRECTIONS:
		var attack := ClipNames.attack(direction)
		sequences.append(ClipSequence.make("%s: guard, windup, hold, release, recover" % attack, [
			whole(ClipNames.GUARD),
			phase(attack, ClipNames.WINDUP),
			whole(ClipNames.hold(attack), HOLD_PLAYS),
			phase(attack, ClipNames.RELEASE),
			phase(attack, ClipNames.RECOVER),
		]))
	return sequences


func chain() -> ClipSequence:
	var first := ClipNames.attack(CHAIN[0])
	var parts: Array[ClipSequence.Segment] = [phase(first, ClipNames.WINDUP), phase(first, ClipNames.RELEASE)]
	for index in range(1, CHAIN.size()):
		parts.append(whole(ClipNames.chain(CHAIN[index - 1], CHAIN[index])))
		parts.append(phase(ClipNames.attack(CHAIN[index]), ClipNames.RELEASE))
	parts.append(phase(ClipNames.attack(CHAIN[-1]), ClipNames.RECOVER))
	return ClipSequence.make("%s chain: %s" % [ClipNames.clip(["swing"]), ", ".join(CHAIN)], parts)


func blocks() -> Array[ClipSequence]:
	var sequences: Array[ClipSequence] = []
	for side in ClipNames.BLOCK_SIDES:
		var block := ClipNames.block(side)
		sequences.append(ClipSequence.make("%s: guard, windup, hold, recover, guard" % block, [
			whole(ClipNames.GUARD),
			phase(block, ClipNames.WINDUP),
			whole(ClipNames.hold(block)),
			phase(block, ClipNames.RECOVER),
			whole(ClipNames.GUARD),
		]))
	return sequences


func kits(names: PackedStringArray) -> Array[ClipSequence]:
	var sequences: Array[ClipSequence] = []
	for name in names:
		var kit := name.get_slice("-", 0)
		var guard := StringName("%s-guard" % kit)
		var attack := _player.get_animation(name).has_marker(ClipNames.WINDUP)
		if ClipCategory.KITS.has(kit) and names.has(guard) and attack:
			sequences.append(_through_phases(StringName(name), guard, names))
	return sequences


func _through_phases(clip: StringName, guard: StringName, names: PackedStringArray) -> ClipSequence:
	var hold := ClipNames.hold(clip)
	var labels := PackedStringArray(["guard"])
	var parts: Array[ClipSequence.Segment] = [whole(guard)]
	for marker: StringName in _player.get_animation(clip).get_marker_names():
		labels.append(marker)
		parts.append(phase(clip, marker))
		if marker == ClipNames.WINDUP and names.has(hold):
			labels.append(ClipNames.HOLD)
			parts.append(whole(hold, HOLD_PLAYS))
	labels.append("guard")
	parts.append(whole(guard))
	return ClipSequence.make("%s: %s" % [clip, ", ".join(labels)], parts)


func bounces(contacts: Dictionary[String, float]) -> Array[ClipSequence]:
	var sequences: Array[ClipSequence] = []
	for direction: String in contacts:
		var attack := ClipNames.attack(direction)
		var release := phase(attack, ClipNames.RELEASE)
		sequences.append(ClipSequence.make("%s: windup, release until blocked, bounce, guard" % attack, [
			phase(attack, ClipNames.WINDUP),
			ClipSequence.Segment.new(attack, release.from_seconds, 1, contacts[direction]),
			whole(ClipNames.bounce(direction)),
			whole(ClipNames.GUARD),
		]))
	return sequences


func contact_seconds(blades_json: String) -> Dictionary[String, float]:
	var contacts: Dictionary[String, float] = {}
	var data: Variant = JSON.parse_string(blades_json)
	if not data is Dictionary:
		return contacts
	var root: Dictionary = data
	var fps: float = root["fps"]
	var clips: Dictionary = root["clips"]
	for direction in ATTACK_DIRECTIONS:
		var attack := ClipNames.attack(direction)
		var bounce := ClipNames.bounce(direction)
		if not clips.has(String(attack)) or not clips.has(String(bounce)):
			continue
		var release := phase(attack, ClipNames.RELEASE)
		var start := _tip(clips, bounce, 0)
		var nearest := roundi(release.from_seconds * fps)
		for frame in range(nearest, roundi(release.until_seconds * fps) + 1):
			if _tip(clips, attack, frame).distance_to(start) < _tip(clips, attack, nearest).distance_to(start):
				nearest = frame
		contacts[direction] = nearest / fps
	return contacts


static func _tip(clips: Dictionary, clip: StringName, frame: int) -> Vector3:
	var row: Array = (clips[String(clip)] as Dictionary)[WEAPON]["tip"][frame]
	var x: float = row[0]
	var y: float = row[1]
	var z: float = row[2]
	return Vector3(x, y, z)
