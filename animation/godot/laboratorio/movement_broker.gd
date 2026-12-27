class_name MovementBroker
extends Node

@export var body: RootMotionBody
@export var layers: ActionLayers

var state: LocomotionState = LocomotionState.new()
var ground: GroundService = GroundService.new()
var intent: MoveIntent = MoveIntent.new()
var motors: Dictionary[LocomotionState.Mode, BaseMotor] = {}

var _forced: Array[TransitionProposal] = []


func _ready() -> void:
	for child in get_children():
		var motor := child as BaseMotor
		if motor != null:
			motors[motor.mode] = motor


func drive(new_intent: MoveIntent) -> void:
	intent = new_intent


func force(proposal: TransitionProposal) -> void:
	if proposal.priority == TransitionProposal.Priority.FORCED:
		_forced.append(proposal)


func _physics_process(delta: float) -> void:
	ground.read(body)
	step(delta)


func step(delta: float) -> void:
	if layers != null:
		layers.tick(delta, intent)
	var best: TransitionProposal = null
	for proposal in _forced:
		if motors.has(proposal.target) and proposal.beats(best):
			best = proposal
	_forced.clear()
	for motor: BaseMotor in motors.values():
		for proposal in motor.propose(ground, intent):
			if motors.has(proposal.target) and proposal.beats(best):
				best = proposal
	var wanted := best.target if best != null else LocomotionState.Mode.FALL
	if wanted != state.mode:
		if motors.has(state.mode):
			motors[state.mode].deactivate()
		state.write(wanted)
		if motors.has(wanted):
			motors[wanted].activate()
	if motors.has(state.mode):
		motors[state.mode].tick(delta, intent)


func active_motor() -> BaseMotor:
	return motors.get(state.mode, null)
