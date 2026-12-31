class_name LongswordTree
extends RefCounted

const PLAYBACK := &"parameters/playback"
const CHAIN_SECONDS := 0.1
const OTHER_GUARD_SECONDS := 0.15


static func build(moves: LongswordMoves) -> AnimationNodeStateMachine:
	var machine := AnimationNodeStateMachine.new()
	for guard in moves.guards:
		_add(machine, LongswordMoves.guard_state(guard))
	for from in moves.guards:
		for to in moves.guards:
			if from == to:
				continue
			var step := LongswordMoves.switch_state(from, to)
			_add(machine, step)
			_connect(machine, LongswordMoves.guard_state(from), step, 0.0, false)
			_connect(machine, step, LongswordMoves.guard_state(to), 0.0, true)
	for move in moves.names():
		for piece: String in [LongswordMoves.TELEGRAPH, LongswordMoves.STRIKE, LongswordMoves.RECOVERY]:
			_add(machine, StringName(move + piece))
	for move in moves.names():
		var telegraph := StringName(move + LongswordMoves.TELEGRAPH)
		var strike := StringName(move + LongswordMoves.STRIKE)
		var recovery := StringName(move + LongswordMoves.RECOVERY)
		_connect(machine, telegraph, strike, 0.0, true)
		_connect(machine, strike, recovery, 0.0, true)
		_connect(machine, recovery, LongswordMoves.guard_state(moves.ends[move]), 0.0, true)
		for guard in moves.guards:
			var seconds := 0.0 if guard == moves.starts[move] else OTHER_GUARD_SECONDS
			_connect(machine, LongswordMoves.guard_state(guard), telegraph, seconds, false)
		for before in moves.names():
			if before != move:
				_connect(machine, StringName(before + LongswordMoves.RECOVERY), telegraph, CHAIN_SECONDS, false)
	return machine


static func _add(machine: AnimationNodeStateMachine, state: StringName) -> void:
	var node := AnimationNodeAnimation.new()
	node.animation = LongswordMoves.clip(state)
	machine.add_node(state, node)


static func _connect(machine: AnimationNodeStateMachine, from: StringName, to: StringName, seconds: float, at_end: bool) -> void:
	var transition := AnimationNodeStateMachineTransition.new()
	transition.xfade_time = seconds
	if at_end:
		transition.switch_mode = AnimationNodeStateMachineTransition.SWITCH_MODE_AT_END
		transition.advance_mode = AnimationNodeStateMachineTransition.ADVANCE_MODE_AUTO
	machine.add_transition(from, to, transition)
