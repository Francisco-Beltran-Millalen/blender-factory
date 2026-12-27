class_name ClipCategory
extends RefCounted

const SWING := "swing"
const COMBAT := "combat"
const SWORD_AND_SHIELD := "sword and shield"
const BOW := "bow"
const LOCOMOTION := "locomotion"
const JUMPS := "jumps"
const CLIMB := "climb"
const ORDER: Array[String] = [SWING, COMBAT, SWORD_AND_SHIELD, BOW, LOCOMOTION, JUMPS, CLIMB]
const WITH_SWORD: Array[String] = [SWING, COMBAT]
const KITS: Dictionary[String, String] = {"1h": SWORD_AND_SHIELD, "bow": BOW}
const WEAPONS: Dictionary[String, Array] = {
	SWING: ["Espada2H"],
	COMBAT: ["Espada2H"],
	SWORD_AND_SHIELD: ["Espada1H", "Escudo"],
	BOW: ["Arco"],
}
const ATTACK_PREFIXES: Array[String] = ["2h-swing", "2h-thrust"]
const FIRST_CLIPS: Array[String] = [
	"2h-swing-right", "2h-swing-left", "2h-swing-up", "2h-thrust", "2h-guard",
	"1h-guard", "1h-swing-right", "1h-swing-up", "1h-thrust", "1h-block-shield",
	"bow-guard", "bow-shoot",
	"jog-pivot", "jog-pivot-r", "run-pivot", "run-pivot-r", "jog-turn", "jog-turn-r",
	"walk", "jog", "jog-forward-left", "jog-forward-right", "run", "jog-back", "jog-back-left", "jog-back-right",
	"strafe-left", "strafe-center", "strafe-right", "idle",
	"jump-start-ual", "jump-air-ual", "jump-land-ual", "roll",
	"climb-idle", "climb-up", "climb-down", "climb-left", "climb-right", "climb-top",
]
const COMBAT_NAMES: Array[String] = ["guard", "shield"]
const SINGLE := "single clips"
const COMPOSED := "composed"


static func other_kind(kind: String) -> String:
	return COMPOSED if kind == SINGLE else SINGLE


static func of(entry: String) -> String:
	var kit := entry.get_slice("-", 0)
	if KITS.has(kit):
		return KITS[kit]
	if ATTACK_PREFIXES.any(func(prefix: String) -> bool: return entry.begins_with(prefix)):
		return SWING
	if entry.begins_with("2h") or COMBAT_NAMES.has(entry):
		return COMBAT
	if entry.begins_with("climb"):
		return CLIMB
	if entry.contains("jump") or entry.begins_with("roll"):
		return JUMPS
	return LOCOMOTION


static func weapons_shown(category: String) -> Array:
	return WEAPONS.get(category, [])


static func all_weapons() -> Array[String]:
	var names: Array[String] = []
	for shown: Array in WEAPONS.values():
		for weapon: String in shown:
			if not names.has(weapon):
				names.append(weapon)
	return names


static func step(current: String, by: int, order: Array[String] = ORDER) -> String:
	return order[posmod(order.find(current) + by, order.size())]


static func ordered_clips(names: PackedStringArray) -> PackedStringArray:
	var ordered := PackedStringArray()
	for clip: String in FIRST_CLIPS:
		if names.has(clip):
			ordered.append(clip)
	for clip: String in names:
		if not ordered.has(clip):
			ordered.append(clip)
	return ordered
