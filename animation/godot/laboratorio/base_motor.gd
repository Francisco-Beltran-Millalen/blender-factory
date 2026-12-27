class_name BaseMotor
extends Node

@export var mode: LocomotionState.Mode = LocomotionState.Mode.GROUND
@export var body: RootMotionBody


func propose(_ground: GroundService, _intent: MoveIntent) -> Array[TransitionProposal]:
	return []


func tick(_delta: float, _intent: MoveIntent) -> void:
	pass


func activate() -> void:
	pass


func deactivate() -> void:
	pass
