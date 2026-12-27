class_name BarbarianCategory
extends RefCounted

const FOOTWORK := "footwork"
const STRIKES := "strikes"
const DEFENCE := "defence"
const STANCES := "stances"
const LOCOMOTION := "locomotion"
const OTHER := "other"
const ORDER: Array[String] = [FOOTWORK, STRIKES, DEFENCE, STANCES, LOCOMOTION, OTHER]
const PREFIXES: Dictionary[String, Array] = {
	FOOTWORK: ["footwork:", "guard", "step"],
	STRIKES: ["strikes:", "slash", "rise", "thrust", "counter", "2h-air"],
	DEFENCE: ["block", "parry", "bounce", "2h"],
	STANCES: ["stance", "carry"],
	LOCOMOTION: ["idle", "walk", "jog", "run", "strafe", "jump", "roll"],
}


static func of(entry: String) -> String:
	var bare := entry.get_slice("/", entry.get_slice_count("/") - 1)
	for category: String in PREFIXES:
		if PREFIXES[category].any(func(prefix: String) -> bool: return bare.begins_with(prefix)):
			return category
	return OTHER
