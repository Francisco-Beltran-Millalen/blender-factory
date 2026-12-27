class_name RollMotor
extends BaseMotor

const WEIGHT := 10

var rolling: bool = false
var elapsed: float = 0.0
var heading: Vector3 = Vector3.FORWARD


func propose(ground: GroundService, intent: MoveIntent) -> Array[TransitionProposal]:
	if rolling or (intent.roll and ground.on_floor):
		return [TransitionProposal.new(LocomotionState.Mode.ROLL, TransitionProposal.Priority.PLAYER_REQUESTED, WEIGHT, &"roll")]
	return []


func activate() -> void:
	rolling = true
	elapsed = 0.0
	heading = -body.global_transform.basis.z
	body.set_clip_rate(1.0)
	body.playback().travel(LocomotionTree.ROLL)


func deactivate() -> void:
	rolling = false


func tick(delta: float, intent: MoveIntent) -> void:
	if elapsed == 0.0 and intent.direction != Vector3.ZERO:
		heading = intent.direction.normalized()
		body.rotation.y = atan2(-heading.x, -heading.z)
	elapsed += delta * body.clip_seconds_per_second()
	var speed := body.clip_path(LocomotionTree.ROLL).speed_at(elapsed) * body.clip_seconds_per_second()
	body.drive(delta, heading * speed, 0.0)
	if elapsed >= body.tuning.roll_recovered_s:
		rolling = false
