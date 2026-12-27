class_name LocomotionDriver
extends BaseMotor

const AIRBORNE_KINDS: Array[LocomotionTree.Kind] = [
	LocomotionTree.Kind.TAKEOFF, LocomotionTree.Kind.AIR, LocomotionTree.Kind.CLIMB, LocomotionTree.Kind.LEAP,
]
const ARRIVAL_KINDS: Array[LocomotionTree.Kind] = [LocomotionTree.Kind.LAND, LocomotionTree.Kind.CLIMB_TOP, LocomotionTree.Kind.ROLL]
const REST_KINDS: Array[LocomotionTree.Kind] = [
	LocomotionTree.Kind.IDLE, LocomotionTree.Kind.STOP, LocomotionTree.Kind.LAND, LocomotionTree.Kind.CLIMB_TOP,
	LocomotionTree.Kind.ROLL,
]
const PIVOT_FROM_KINDS: Array[LocomotionTree.Kind] = [LocomotionTree.Kind.MOVE, LocomotionTree.Kind.START, LocomotionTree.Kind.STOP]
const MIN_CLIP_TURN := 0.1

var state: StringName = LocomotionTree.IDLE
var blend: float = 0.0
var strafe_blend: Vector2 = Vector2.ZERO
var velocity: Vector3 = Vector3.ZERO

@export var lock_target: Node3D

var _intent: MoveIntent = MoveIntent.new()
var _matched: ClipPath
var _matched_traveled: float = 0.0
var _turn: Turn
var _ground_velocity: GroundVelocity


class Turn:
	var clip: StringName
	var gait: StringName
	var path: ClipPath
	var heading: Vector3
	var brake_heading: Vector3
	var brake_seconds: float
	var seconds: float
	var elapsed: float = 0.0
	var yaw_from: float
	var clip_yaw_from: float
	var yaw_scale: float


func propose(ground: GroundService, _intent_now: MoveIntent) -> Array[TransitionProposal]:
	if not ground.on_floor:
		return []
	return [TransitionProposal.new(LocomotionState.Mode.GROUND, TransitionProposal.Priority.PLAYER_REQUESTED, 0, &"ground")]


func activate() -> void:
	_sync_velocity()


func deactivate() -> void:
	if body.cascade != null:
		body.cascade.target_lean = 0.0


func tick(delta: float, intent: MoveIntent) -> void:
	_intent = intent
	var playback := body.playback()
	state = playback.get_current_node()
	var kind := LocomotionTree.kind_of(state)
	if _turn_under_way(playback, kind) or _begin_turn(playback, kind):
		_turning(playback, kind, delta)
	else:
		_move(playback, kind, delta)


func _turn_under_way(playback: AnimationNodeStateMachinePlayback, kind: LocomotionTree.Kind) -> bool:
	return _turn != null and (kind == LocomotionTree.Kind.PIVOT or playback.get_travel_path().has(_turn.clip))


func _move(playback: AnimationNodeStateMachinePlayback, kind: LocomotionTree.Kind, delta: float) -> void:
	_turn = null
	if _reversal_wanted() and kind != LocomotionTree.Kind.STOP and _can_pivot(kind):
		body.braking = false
	else:
		_update_velocity(delta)
	if kind == LocomotionTree.Kind.START and _wants_move() and not is_locked() and not _reversed():
		_take_start_speed(playback)
	var steer := _face_target(delta) if is_locked() else _face_heading(delta)
	_pose(playback, kind, delta)
	_lead(steer, delta)
	body.drive(delta, velocity, steer)
	_sync_velocity()


func _sync_velocity() -> void:
	velocity = Vector3(body.velocity.x, 0.0, body.velocity.z)


func _update_velocity(delta: float) -> void:
	var wanted := _wanted_velocity()
	var gait := _wanted_gait() if _wants_move() else &""
	body.braking = _ground().skidding(velocity, wanted, -body.global_transform.basis.z, is_locked())
	velocity = _ground().next(velocity, wanted, gait, is_locked(), delta)


func _ground() -> GroundVelocity:
	if _ground_velocity == null:
		_ground_velocity = GroundVelocity.new(body.tuning, body.clips)
	return _ground_velocity


func _wanted_velocity() -> Vector3:
	if not _wants_move():
		return Vector3.ZERO
	var top := body.tuning.lock_speed_m_s if is_locked() else _gait_speed(_wanted_gait())
	return _intent.direction.normalized() * top * minf(_intent.direction.length(), 1.0)


func _pose(playback: AnimationNodeStateMachinePlayback, kind: LocomotionTree.Kind, delta: float) -> void:
	var speed := velocity.length()
	var moving := _wants_move()
	body.set_clip_rate(1.0)
	if not moving and kind in AIRBORNE_KINDS:
		playback.travel(LocomotionTree.LAND)
	elif not moving and kind in ARRIVAL_KINDS:
		pass
	elif is_locked() and (moving or speed >= body.tuning.idle_speed_m_s):
		var local := body.global_transform.basis.inverse() * velocity
		_strafe_pose(Vector2(local.x, -local.z))
		playback.travel(LocomotionTree.STRAFE)
	elif kind == LocomotionTree.Kind.STOP and not moving:
		_follow_match(speed * delta)
	elif not moving and speed < body.tuning.idle_speed_m_s:
		playback.travel(LocomotionTree.IDLE)
	elif not moving:
		_enter_stop(playback, speed)
	elif kind == LocomotionTree.Kind.START:
		_follow_start(playback, delta)
	elif kind in REST_KINDS and speed < body.tuning.start_max_speed_m_s:
		_enter_match(playback, GaitClips.start_of(_wanted_gait()), 0.0)
	elif kind == LocomotionTree.Kind.LEAP and speed < (_gait_speed(GaitClips.WALK) + _gait_speed(GaitClips.gait_of(state))) * 0.5:
		playback.travel(LocomotionTree.LAND)
	elif kind == LocomotionTree.Kind.LEAP and not playback.get_travel_path().has(LocomotionTree.MOVE):
		body.seek(LocomotionTree.MOVE, body.clips.exit_seconds(GaitClips.gait_of(state), state))
		_move_pose(playback, speed)
	else:
		_move_pose(playback, speed)


func _move_pose(playback: AnimationNodeStateMachinePlayback, speed: float) -> void:
	blend = body.blend_table.position_for(speed) if not body.blend_table.is_empty() else 0.0
	body.tree.set(LocomotionTree.MOVE_BLEND, blend)
	body.set_clip_rate(clampf(speed / _gait_speed(GaitClips.WALK), body.tuning.min_clip_rate, 1.0))
	playback.travel(LocomotionTree.MOVE)


func _enter_stop(playback: AnimationNodeStateMachinePlayback, speed: float) -> void:
	var clip := GaitClips.stop_of(current_gait(), body.feet.last_planted == FootContacts.Foot.RIGHT)
	_enter_match(playback, clip, body.clip_path(clip).total() - _stopping_distance(speed))


func _stopping_distance(speed: float) -> float:
	return speed * speed / (2.0 * body.tuning.ground_decel_m_s2)


func _take_start_speed(playback: AnimationNodeStateMachinePlayback) -> void:
	if _matched == null:
		return
	var heading := velocity.normalized() if velocity.length() > 0.01 else _intent.direction.normalized()
	velocity = heading * _matched.speed_at(playback.get_current_play_position()) * body.clip_seconds_per_second()


func _follow_start(playback: AnimationNodeStateMachinePlayback, delta: float) -> void:
	var step := delta * body.clip_seconds_per_second()
	var left := playback.get_current_length() - playback.get_current_play_position()
	if left > step:
		return
	body.seek(LocomotionTree.MOVE, step - left)
	_move_pose(playback, velocity.length())


func _enter_match(playback: AnimationNodeStateMachinePlayback, clip: StringName, traveled: float) -> void:
	_matched = body.clip_path(clip)
	_matched_traveled = clampf(traveled, 0.0, _matched.total())
	body.seek(clip, _matched.time_at(_matched_traveled))
	playback.travel(clip)


func _follow_match(step_m: float) -> void:
	if step_m <= 0.0 or _matched == null:
		return
	_matched_traveled = minf(_matched_traveled + step_m, _matched.total())
	body.seek(state, _matched.time_at(_matched_traveled))


func _strafe_pose(local_velocity: Vector2) -> void:
	var tuning := body.tuning
	var target := Vector2.ZERO
	var rate := tuning.min_clip_rate
	var speed := local_velocity.length()
	if speed > 0.01:
		var side: float = body.clips.side_speed_m_s
		var ahead := _gait_speed(LocomotionTree.LOCK_GAIT)
		var across := absf(local_velocity.x) / side
		var along := absf(local_velocity.y) / ahead
		var edge := Vector2(signf(local_velocity.x) * across, signf(local_velocity.y) * along) / (across + along)
		rate = speed / Vector2(absf(edge.x) * side, absf(edge.y) * ahead).length()
		target = edge * minf(rate / tuning.min_clip_rate, 1.0)
	strafe_blend = strafe_blend.move_toward(target, tuning.strafe_blend_per_s * body.get_physics_process_delta_time())
	body.tree.set(LocomotionTree.STRAFE_BLEND, strafe_blend)
	body.set_clip_rate(clampf(rate, tuning.min_clip_rate, tuning.max_clip_rate))


func _begin_turn(playback: AnimationNodeStateMachinePlayback, kind: LocomotionTree.Kind) -> bool:
	if not _reversal_wanted():
		return false
	var speed := velocity.length()
	var stopping := kind == LocomotionTree.Kind.STOP
	if speed < body.tuning.idle_speed_m_s and not (stopping and _can_pivot(kind)):
		var wanted := _wanted_gait()
		_enter_turn(playback, GaitClips.turn_of(wanted, _gap() > 0.0), wanted, 0.0)
		return true
	var foot := body.feet.last_planted if stopping else _pivot_foot()
	if not _can_pivot(kind) or foot == FootContacts.Foot.NONE:
		return false
	var gait := current_gait()
	var clip := GaitClips.pivot_of(gait, foot == FootContacts.Foot.RIGHT)
	var feet := body.feet
	var since_plant := 0.0 if feet.planted_this_tick() != FootContacts.Foot.NONE else feet.seconds_since_plant * body.tuning.locomotion_rate()
	var path := body.clip_path(clip)
	var brake_entry := _brake_entry(path, body.clips.brake_seconds(clip), speed)
	_enter_turn(playback, clip, gait, _warp_entry(path, maxf(brake_entry, since_plant)))
	return true


func _reversal_wanted() -> bool:
	return not is_locked() and _wants_move() and _reversed()


func _can_pivot(kind: LocomotionTree.Kind) -> bool:
	return kind in PIVOT_FROM_KINDS and body.clips.has_pivot.get(current_gait(), false)


func _pivot_foot() -> FootContacts.Foot:
	var feet := body.feet
	if feet.planted_this_tick() != FootContacts.Foot.NONE:
		return feet.planted_this_tick()
	var since_plant := feet.seconds_since_plant * body.tuning.locomotion_rate()
	if since_plant < body.tuning.pivot_window_cycles * body.clips.cycle_seconds.get(current_gait(), 1.0):
		return feet.last_planted
	return FootContacts.Foot.NONE


func _warp_entry(path: ClipPath, seconds: float) -> float:
	var needed := absf(_gap()) / body.tuning.max_turn_warp
	while seconds > 0.0 and absf(path.yaws[-1] - path.yaw_at(seconds)) < needed:
		seconds -= ClipPath.SAMPLE_S
	return maxf(seconds, 0.0)


func _brake_entry(path: ClipPath, brake_seconds: float, speed: float) -> float:
	var clip_speed := speed / body.clip_seconds_per_second()
	var seconds := 0.0
	while seconds < brake_seconds and path.speed_at(seconds) > clip_speed:
		seconds += ClipPath.SAMPLE_S
	return minf(seconds, brake_seconds)


func _enter_turn(playback: AnimationNodeStateMachinePlayback, clip: StringName, gait: StringName, seconds: float) -> void:
	_turn = Turn.new()
	_turn.clip = clip
	_turn.gait = gait
	_turn.path = body.clip_path(clip)
	_turn.heading = _intent.direction.normalized()
	_turn.brake_heading = velocity.normalized()
	_turn.brake_seconds = body.clips.brake_seconds(clip)
	_turn.seconds = seconds
	_turn.yaw_from = body.facing_yaw()
	_turn.clip_yaw_from = _turn.path.yaw_at(seconds)
	var clip_turn := _turn.path.yaws[-1] - _turn.clip_yaw_from
	var wanted_turn := _gap()
	if signf(wanted_turn) != signf(clip_turn):
		wanted_turn += signf(clip_turn) * TAU
	_turn.yaw_scale = wanted_turn / clip_turn if absf(clip_turn) > MIN_CLIP_TURN else 0.0
	body.seek(clip, seconds)
	playback.travel(clip)


func _turning(playback: AnimationNodeStateMachinePlayback, kind: LocomotionTree.Kind, delta: float) -> void:
	if not _wants_move() or _intent.direction.normalized().dot(_turn.heading) < body.tuning.turn_abort_dot:
		_move(playback, kind, delta)
		return
	body.braking = false
	body.set_clip_rate(1.0)
	var step := delta * body.clip_seconds_per_second()
	_turn.elapsed += step
	_turn.seconds += step
	var heading := _turn.brake_heading if _turn.seconds < _turn.brake_seconds else _turn.heading
	velocity = heading * _turn.path.speed_at(_turn.seconds) * body.clip_seconds_per_second()
	var steer := _face_heading(delta)
	if _turn.yaw_scale != 0.0:
		var facing := _turn.yaw_from + (_turn.path.yaw_at(_turn.seconds) - _turn.clip_yaw_from) * _turn.yaw_scale
		steer = wrapf(facing - body.facing_yaw(), -PI, PI)
	var left := _turn.path.times[-1] - _turn.seconds
	if _turn.elapsed > body.tuning.pivot_xfade_s and left <= body.tuning.pivot_xfade_s:
		body.seek(LocomotionTree.MOVE, body.clips.exit_seconds(_turn.gait, _turn.clip) - left)
		blend = GaitClips.blend_position_of(_turn.gait)
		body.tree.set(LocomotionTree.MOVE_BLEND, blend)
		playback.travel(LocomotionTree.MOVE)
		_turn = null
	else:
		body.seek(_turn.clip, _turn.seconds)
	_lead(steer, delta)
	body.drive(delta, velocity, steer)
	_sync_velocity()


func _face_heading(delta: float) -> float:
	var speed := velocity.length()
	var toward := velocity if speed > body.tuning.idle_speed_m_s else Vector3.ZERO
	if _wants_move() and (toward == Vector3.ZERO or _ground().turning_along(velocity, _intent.direction)):
		toward = _intent.direction
	if toward == Vector3.ZERO:
		return 0.0
	var limit := _ground().turn_limit(speed, delta)
	return clampf(_gap_to(toward), -limit, limit)


func _face_target(delta: float) -> float:
	var limit := deg_to_rad(body.tuning.lock_turn_rate_deg_s) * delta
	return clampf(_target_gap(), -limit, limit)


func _lead(steer: float, delta: float) -> void:
	if body.cascade == null:
		return
	if is_locked():
		body.cascade.target_yaw = _target_gap()
	else:
		body.cascade.target_yaw = _gap() if _wants_move() else 0.0
	var speed := body.planar_speed()
	body.cascade.target_lean = atan2(speed * steer / delta, body.gravity()) * smoothstep(_gait_speed(GaitClips.JOG), _gait_speed(GaitClips.RUN), speed)


func _wants_move() -> bool:
	return _intent.direction.length() > body.tuning.input_dead_zone


func _reversed() -> bool:
	var forward := -body.global_transform.basis.z
	return forward.dot(_intent.direction.normalized()) < body.tuning.pivot_dot


func _wanted_gait() -> StringName:
	return GaitClips.GAITS[int(_intent.gait)]


func _gait_speed(gait: StringName) -> float:
	return _ground().speed_of(gait)


func current_gait() -> StringName:
	return GaitClips.GAITS[clampi(roundi(blend), 0, GaitClips.GAITS.size() - 1)]


func is_locked() -> bool:
	return _intent.lock_on and lock_target != null


func _gap() -> float:
	return _gap_to(_intent.direction)


func _target_gap() -> float:
	return _gap_to(lock_target.global_position - body.global_position)


func _gap_to(toward: Vector3) -> float:
	return wrapf(atan2(-toward.x, -toward.z) - body.facing_yaw(), -PI, PI)
