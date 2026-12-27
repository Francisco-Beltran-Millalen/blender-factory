extends GutTest


class StubMotor:
	extends BaseMotor

	var offers: Array[TransitionProposal] = []
	var ticks: int = 0
	var activations: int = 0
	var deactivations: int = 0

	func propose(_ground: GroundService, _intent: MoveIntent) -> Array[TransitionProposal]:
		return offers

	func tick(_delta: float, _intent: MoveIntent) -> void:
		ticks += 1

	func activate() -> void:
		activations += 1

	func deactivate() -> void:
		deactivations += 1


var _broker: MovementBroker
var _ground_motor: StubMotor
var _fall_motor: StubMotor


func before_each() -> void:
	_broker = MovementBroker.new()
	_ground_motor = StubMotor.new()
	_ground_motor.mode = LocomotionState.Mode.GROUND
	_fall_motor = StubMotor.new()
	_fall_motor.mode = LocomotionState.Mode.FALL
	_broker.add_child(_ground_motor)
	_broker.add_child(_fall_motor)
	_broker._ready()


func after_each() -> void:
	_broker.free()


func _offer(mode: LocomotionState.Mode, priority: TransitionProposal.Priority, weight: int = 0) -> TransitionProposal:
	return TransitionProposal.new(mode, priority, weight)


func test_a_higher_priority_beats_a_lower_one() -> void:
	var player := _offer(LocomotionState.Mode.GROUND, TransitionProposal.Priority.PLAYER_REQUESTED)
	var fallback := _offer(LocomotionState.Mode.FALL, TransitionProposal.Priority.DEFAULT, 99)
	assert_true(player.beats(fallback))
	assert_false(fallback.beats(player))


func test_equal_priorities_are_settled_by_weight() -> void:
	var heavy := _offer(LocomotionState.Mode.GROUND, TransitionProposal.Priority.OPPORTUNISTIC, 2)
	var light := _offer(LocomotionState.Mode.FALL, TransitionProposal.Priority.OPPORTUNISTIC, 1)
	assert_true(heavy.beats(light))
	assert_false(light.beats(heavy))


func test_any_proposal_beats_none() -> void:
	assert_true(_offer(LocomotionState.Mode.FALL, TransitionProposal.Priority.DEFAULT).beats(null))


func test_the_broker_activates_the_best_motor_and_ticks_only_it() -> void:
	_ground_motor.offers = [_offer(LocomotionState.Mode.GROUND, TransitionProposal.Priority.PLAYER_REQUESTED)]
	_fall_motor.offers = [_offer(LocomotionState.Mode.FALL, TransitionProposal.Priority.DEFAULT)]
	_broker.step(1.0 / 60.0)
	assert_eq(_broker.state.mode, LocomotionState.Mode.GROUND)
	assert_eq(_ground_motor.ticks, 1)
	assert_eq(_fall_motor.ticks, 0)
	assert_eq(_ground_motor.activations, 1)


func test_with_no_proposal_the_broker_falls() -> void:
	_broker.state.write(LocomotionState.Mode.GROUND)
	_broker.step(1.0 / 60.0)
	assert_eq(_broker.state.mode, LocomotionState.Mode.FALL)
	assert_eq(_ground_motor.deactivations, 1)
	assert_eq(_fall_motor.activations, 1)
	assert_eq(_fall_motor.ticks, 1)


func test_a_forced_proposal_wins_for_one_tick() -> void:
	_ground_motor.offers = [_offer(LocomotionState.Mode.GROUND, TransitionProposal.Priority.OPPORTUNISTIC, 50)]
	_broker.force(_offer(LocomotionState.Mode.FALL, TransitionProposal.Priority.FORCED))
	_broker.step(1.0 / 60.0)
	assert_eq(_broker.state.mode, LocomotionState.Mode.FALL)
	_broker.step(1.0 / 60.0)
	assert_eq(_broker.state.mode, LocomotionState.Mode.GROUND)


func test_force_ignores_proposals_that_are_not_forced() -> void:
	_ground_motor.offers = [_offer(LocomotionState.Mode.GROUND, TransitionProposal.Priority.PLAYER_REQUESTED)]
	_broker.force(_offer(LocomotionState.Mode.FALL, TransitionProposal.Priority.OPPORTUNISTIC, 99))
	_broker.step(1.0 / 60.0)
	assert_eq(_broker.state.mode, LocomotionState.Mode.GROUND)


func test_the_state_announces_each_change_once() -> void:
	watch_signals(_broker.state)
	_ground_motor.offers = [_offer(LocomotionState.Mode.GROUND, TransitionProposal.Priority.PLAYER_REQUESTED)]
	_broker.step(1.0 / 60.0)
	_broker.step(1.0 / 60.0)
	assert_signal_emit_count(_broker.state, "changed", 1)
