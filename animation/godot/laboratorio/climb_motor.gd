class_name ClimbMotor
extends BaseMotor

const WEIGHT := 20

var climbing: bool = false
var topping: bool = false
var wall_normal: Vector3 = Vector3.ZERO
var blend: Vector2 = Vector2.ZERO

var _found_normal: Vector3 = Vector3.ZERO
var _top_seconds: float = 0.0
var _top_from: Vector3 = Vector3.ZERO
var _top_to: Vector3 = Vector3.ZERO
var _since_release: float = INF


func propose(_ground: GroundService, intent: MoveIntent) -> Array[TransitionProposal]:
	_since_release += body.get_physics_process_delta_time()
	if climbing or (_since_release > body.tuning.climb_regrab_s and _can_grab(intent)):
		return [TransitionProposal.new(LocomotionState.Mode.CLIMB, TransitionProposal.Priority.PLAYER_REQUESTED, WEIGHT, &"climb")]
	return []


func activate() -> void:
	climbing = true
	topping = false
	wall_normal = _found_normal
	blend = Vector2.ZERO
	body.velocity = Vector3.ZERO
	body.rotation.y = atan2(wall_normal.x, wall_normal.z)
	body.tree.set(LocomotionTree.CLIMB_BLEND, blend)
	body.playback().travel(LocomotionTree.CLIMB)


func deactivate() -> void:
	climbing = false
	topping = false
	_since_release = 0.0


func tick(delta: float, intent: MoveIntent) -> void:
	if topping:
		_top_out(delta)
		return
	var tuning := body.tuning
	var into := -wall_normal
	var right := into.cross(Vector3.UP)
	var up := intent.direction.dot(into)
	var side := intent.direction.dot(right)
	if intent.jump or up < -tuning.climb_attach_dot and body.is_on_floor():
		_let_go(intent.jump)
		body.climb_step(delta)
		return
	var chest := _wall_at(tuning.climb_chest_m, into, tuning.climb_reach_m)
	if chest.is_empty():
		_let_go(false)
		body.climb_step(delta)
		return
	var normal: Vector3 = chest["normal"]
	var contact: Vector3 = chest["position"]
	wall_normal = Vector3(normal.x, 0.0, normal.z).normalized()
	if up > 0.0 and _wall_at(tuning.climb_head_m, into, tuning.climb_reach_m).is_empty():
		_begin_top(into)
		return
	var gap := (contact - _origin_at(tuning.climb_chest_m)).dot(into) - tuning.climb_gap_m
	var settle := clampf(gap / delta, -tuning.climb_settle_m_s, tuning.climb_settle_m_s)
	body.velocity = Vector3.UP * up * tuning.climb_up_m_s + right * side * tuning.climb_side_m_s + into * settle
	blend = blend.move_toward(Vector2(side, up), tuning.climb_blend_per_s * delta)
	body.tree.set(LocomotionTree.CLIMB_BLEND, blend)
	body.climb_step(delta)


func _can_grab(intent: MoveIntent) -> bool:
	if intent.direction == Vector3.ZERO:
		return false
	var tuning := body.tuning
	var hit := _wall_at(tuning.climb_chest_m, intent.direction, tuning.climb_reach_m)
	if hit.is_empty():
		return false
	var normal: Vector3 = hit["normal"]
	if absf(normal.y) > tuning.climb_max_normal_y or intent.direction.dot(-normal) < tuning.climb_attach_dot:
		return false
	_found_normal = Vector3(normal.x, 0.0, normal.z).normalized()
	return true


func _wall_at(height: float, toward: Vector3, reach: float) -> Dictionary:
	var from := _origin_at(height)
	var query := PhysicsRayQueryParameters3D.create(from, from + toward * reach)
	query.exclude = [body.get_rid()]
	return body.get_world_3d().direct_space_state.intersect_ray(query)


func _origin_at(height: float) -> Vector3:
	return body.global_position + Vector3.UP * height


func _let_go(push: bool) -> void:
	climbing = false
	body.velocity = wall_normal * body.tuning.climb_push_off_m_s if push else Vector3.ZERO


func _begin_top(into: Vector3) -> void:
	var tuning := body.tuning
	var above := _origin_at(tuning.climb_head_m) + into * (tuning.climb_gap_m + tuning.climb_top_forward_m)
	var query := PhysicsRayQueryParameters3D.create(above, above + Vector3.DOWN * tuning.climb_head_m)
	query.exclude = [body.get_rid()]
	var ledge := body.get_world_3d().direct_space_state.intersect_ray(query)
	if ledge.is_empty():
		return
	topping = true
	_top_seconds = 0.0
	_top_from = body.global_position
	var top: Vector3 = ledge["position"]
	_top_to = Vector3(above.x, top.y, above.z)
	body.velocity = Vector3.ZERO
	body.playback().travel(LocomotionTree.CLIMB_TOP)


func _top_out(delta: float) -> void:
	_top_seconds += delta
	var share := clampf(_top_seconds / body.tuning.climb_top_s, 0.0, 1.0)
	var rise := smoothstep(0.0, 0.6, share)
	var forward := smoothstep(0.4, 1.0, share)
	var target := Vector3(lerpf(_top_from.x, _top_to.x, forward), lerpf(_top_from.y, _top_to.y, rise), lerpf(_top_from.z, _top_to.z, forward))
	body.velocity = (target - body.global_position) / delta
	body.climb_step(delta)
	if share >= 1.0:
		body.velocity = Vector3.ZERO
		climbing = false
		topping = false
