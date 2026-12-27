class_name ActionLayers
extends Node

@export var body: RootMotionBody

var guard: float = 0.0
var shield: float = 0.0


func tick(delta: float, intent: MoveIntent) -> void:
	var rate := body.tuning.layer_blend_per_s * delta
	guard = move_toward(guard, 1.0 if intent.guard else 0.0, rate)
	shield = move_toward(shield, 1.0 if intent.shield else 0.0, rate)
	body.tree.set(LocomotionTree.GUARD_AMOUNT, guard)
	body.tree.set(LocomotionTree.SHIELD_AMOUNT, shield)
