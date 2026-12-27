class_name ClipSequence
extends RefCounted

const LOOP_PLAYS := 2
const TO_THE_END := -1.0

var name: String
var segments: Array[Segment] = []


class Segment:
	var clip: StringName
	var from_seconds: float
	var plays: int
	var until_seconds: float

	func _init(segment_clip: StringName, start_seconds: float, times: int, end_seconds: float = TO_THE_END) -> void:
		clip = segment_clip
		from_seconds = start_seconds
		plays = times
		until_seconds = end_seconds

	func duration(length: float) -> float:
		if until_seconds >= 0.0:
			return until_seconds - from_seconds
		return length * plays if plays > 1 else length - from_seconds

	func clip_time(into: float, length: float) -> float:
		var time := from_seconds + into
		return time if time <= length else fposmod(time, length)


static func for_gaits(clips: GaitClips) -> Array[ClipSequence]:
	var sequences: Array[ClipSequence] = []
	for gait in GaitClips.GAITS:
		var stop := GaitClips.stop_of(gait, false)
		sequences.append(make("%s: start, loop, %s" % [gait, stop], [
			Segment.new(GaitClips.start_of(gait), 0.0, 1),
			Segment.new(gait, 0.0, LOOP_PLAYS),
			Segment.new(stop, 0.0, 1),
		]))
		if clips.has_pivot.get(gait, false):
			var pivot := GaitClips.pivot_of(gait, false)
			sequences.append(make("%s: loop, pivot, loop" % gait, [
				Segment.new(gait, 0.0, LOOP_PLAYS),
				Segment.new(pivot, 0.0, 1),
				Segment.new(gait, clips.exit_seconds(gait, pivot), LOOP_PLAYS),
			]))
		if clips.has_jump.get(gait, false):
			var leap := GaitClips.jump_of(gait, false)
			sequences.append(make("%s: loop, jump, loop" % gait, [
				Segment.new(gait, 0.0, LOOP_PLAYS),
				Segment.new(leap, 0.0, 1),
				Segment.new(gait, clips.exit_seconds(gait, leap), LOOP_PLAYS),
			]))
		var turn := GaitClips.turn_of(gait, false)
		sequences.append(make("%s: idle, turn, loop" % gait, [
			Segment.new(LocomotionTree.IDLE, 0.0, 1),
			Segment.new(turn, 0.0, 1),
			Segment.new(gait, clips.exit_seconds(gait, turn), LOOP_PLAYS),
		]))
	return sequences


static func jump() -> ClipSequence:
	return make("jump: start, air, land", [
		Segment.new(LocomotionTree.TAKEOFF, 0.0, 1),
		Segment.new(LocomotionTree.AIR, 0.0, 1),
		Segment.new(LocomotionTree.LAND, 0.0, 1),
	])


static func make(label: String, parts: Array[Segment]) -> ClipSequence:
	var sequence := ClipSequence.new()
	sequence.name = label
	sequence.segments = parts
	return sequence
