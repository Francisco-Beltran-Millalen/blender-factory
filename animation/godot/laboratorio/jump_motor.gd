class_name JumpMotor
extends BaseMotor

const WEIGHT := 10

var airborne: bool = false
var launched: bool = false
var seconds: float = 0.0
var takeoff_s: float = 0.0


func propose(ground: GroundService, intent: MoveIntent) -> Array[TransitionProposal]:
	if airborne or (intent.jump and ground.on_floor):
		return [TransitionProposal.new(LocomotionState.Mode.JUMP, TransitionProposal.Priority.PLAYER_REQUESTED, WEIGHT, &"jump")]
	return []


func activate() -> void:
	airborne = true
	launched = false
	seconds = 0.0
	var gait := leap_gait()
	takeoff_s = body.tuning.jump_takeoff_s
	var playback := body.playback()
	if gait == &"":
		playback.travel(LocomotionTree.TAKEOFF)
		return
	takeoff_s = body.clips.jump_takeoff_seconds.get(gait, takeoff_s)
	if playback.get_current_node() != LocomotionTree.MOVE:
		playback.travel(GaitClips.jump_of(gait, body.feet.last_planted == FootContacts.Foot.RIGHT))
		return
	var entry := body.clips.jump_entry(gait, playback.get_current_play_position())
	var clip: StringName = entry["clip"]
	var into: float = entry["seconds"]
	takeoff_s -= into
	playback.travel(clip)
	body.seek(clip, into)


func deactivate() -> void:
	airborne = false


func tick(delta: float, intent: MoveIntent) -> void:
	seconds += delta
	if not launched and seconds >= takeoff_s:
		body.velocity.y = sqrt(2.0 * body.gravity() * body.tuning.jump_gravity_scale * body.tuning.jump_height_m)
		launched = true
	elif launched and seconds >= takeoff_s + body.tuning.min_air_s and body.is_on_floor():
		airborne = false
	body.air_step(delta, intent, body.tuning.jump_gravity_scale)


func leap_gait() -> StringName:
	var speed := body.planar_speed()
	var gait := &""
	if speed >= _between(GaitClips.JOG, GaitClips.RUN):
		gait = GaitClips.RUN
	elif speed >= _between(GaitClips.WALK, GaitClips.JOG):
		gait = GaitClips.JOG
	return gait if body.clips.has_jump.get(gait, false) else &""


func _between(slower: StringName, faster: StringName) -> float:
	return (body.clips.speed_m_s.get(slower, 0.0) + body.clips.speed_m_s.get(faster, 0.0)) * 0.5
