class_name FallMotor
extends BaseMotor

var falling_s: float = 0.0


func propose(ground: GroundService, _intent: MoveIntent) -> Array[TransitionProposal]:
	if ground.on_floor:
		return []
	return [TransitionProposal.new(LocomotionState.Mode.FALL, TransitionProposal.Priority.DEFAULT, 0, &"fall")]


func activate() -> void:
	falling_s = 0.0


func tick(delta: float, intent: MoveIntent) -> void:
	var shown := falling_s >= body.tuning.fall_pose_delay_s
	falling_s += delta
	if not shown and falling_s >= body.tuning.fall_pose_delay_s:
		body.playback().travel(LocomotionTree.AIR)
	body.air_step(delta, intent)
