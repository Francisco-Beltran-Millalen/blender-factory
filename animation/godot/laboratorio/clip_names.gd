class_name ClipNames
extends RefCounted

const WEAPON := "2h"
const ATTACKS: Dictionary[String, String] = {
	"right": "swing-right", "left": "swing-left", "up": "swing-up", "thrust": "thrust",
}
const BLOCK_SIDES: Array[String] = ["up", "right", "left", "thrust"]
const WINDUP := &"windup"
const RELEASE := &"release"
const RECOVER := &"recover"
const HOLD := "hold"
const GUARD := &"2h-guard"


static func clip(parts: Array[String]) -> StringName:
	return StringName("-".join(PackedStringArray([WEAPON] + parts)))


static func attack(direction: String) -> StringName:
	return clip([ATTACKS[direction]])


static func block(side: String) -> StringName:
	return clip(["block", side])


static func hold(action: StringName) -> StringName:
	return StringName("%s-%s" % [action, HOLD])


static func chain(from: String, to: String) -> StringName:
	return clip([ATTACKS[from], "chain", to])


static func bounce(direction: String) -> StringName:
	return clip([ATTACKS[direction], "bounce"])
