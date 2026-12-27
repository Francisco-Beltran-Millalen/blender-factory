class_name LongswordSequences
extends RefCounted

const PREFIX := "longsword/"
const LEAD_RIGHT := "-lead-right"
const REST_SECONDS := 0.35
const STEPS: Dictionary[String, Array] = {
	"right, left": ["guard-pass-right", "guard-pass-left-lead-right"],
	"around to the right": ["guard-pass-right", "guard-step-right-lead-right", "guard-step-right-lead-right"],
	"around to the left": ["guard-step-left", "guard-step-left", "guard-step-left"],
	"forward": ["guard-pass-forward", "guard-pass-forward-lead-right", "guard-pass-forward", "guard-pass-forward-lead-right"],
	"back": ["guard-pass-back", "guard-pass-back-lead-right", "guard-pass-back", "guard-pass-back-lead-right"],
	"zigzag": ["guard-pass-forward-right", "guard-pass-forward-left-lead-right", "guard-pass-back-right", "guard-pass-back-left-lead-right"],
	"careful, there and back": ["guard-step-forward", "guard-step-forward", "guard-step-back", "guard-step-back"],
	"switch in place": ["guard-switch", "guard-switch-lead-right"],
	"step right, then light": ["guard-pass-right", "slash-left-lead-right"],
	"step right, then heavy": ["guard-pass-right", "rise-left-lead-right"],
	"strike, step left, strike": ["slash-right", "guard-pass-left-lead-right", "slash-right"],
	"in and out": ["guard-pass-forward", "slash-left-lead-right", "guard-pass-back", "guard-pass-back-lead-right"],
}
const CHAINS: Dictionary[String, Array] = {
	"L L L L L": ["slash-right", "slash-left", "thrust-right", "thrust-over", "thrust-left"],
	"H H H H": ["rise-right", "rise-left", "rise-right-back", "rise-left-back"],
	"L H": ["slash-right", "slash-right-to-rise"],
	"L L H": ["slash-right", "slash-left", "slash-left-to-rise"],
	"L L L H": ["slash-right", "slash-left", "thrust-right", "thrust-right-to-lunge"],
	"H L": ["rise-right", "rise-right-to-slash"],
	"H H L": ["rise-right", "rise-left", "rise-left-to-slash"],
	"H H H L": ["rise-right", "rise-left", "rise-right-back", "rise-right-back-to-slash"],
}


static func all(recovers: Dictionary[StringName, float]) -> Array[ClipSequence]:
	var found: Array[ClipSequence] = []
	for title: String in STEPS:
		found.append(_dance(BarbarianCategory.FOOTWORK + ": " + title, STEPS[title]))
	for title: String in CHAINS:
		found.append(_chain(BarbarianCategory.STRIKES + ": " + title, CHAINS[title], recovers))
	return found


static func starts_right(clip: String) -> bool:
	return clip.ends_with(LEAD_RIGHT)


static func _dance(title: String, clips: Array) -> ClipSequence:
	var parts: Array[ClipSequence.Segment] = []
	for clip: String in clips:
		parts.append(ClipSequence.Segment.new(StringName(PREFIX + "guard" + (LEAD_RIGHT if starts_right(clip) else "")), 0.0, 1, REST_SECONDS))
		parts.append(ClipSequence.Segment.new(StringName(PREFIX + clip), 0.0, 1))
	return ClipSequence.make(title, parts)


static func _chain(title: String, clips: Array, recovers: Dictionary[StringName, float]) -> ClipSequence:
	var parts: Array[ClipSequence.Segment] = []
	for index in clips.size():
		var clip := StringName(PREFIX + str(clips[index]))
		var until: float = recovers.get(clip, ClipSequence.TO_THE_END) if index < clips.size() - 1 else ClipSequence.TO_THE_END
		parts.append(ClipSequence.Segment.new(clip, 0.0, 1, until))
	return ClipSequence.make(title, parts)
