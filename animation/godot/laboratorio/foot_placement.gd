class_name FootPlacement
extends SkeletonModifier3D

const UPPER: Array[String] = ["LeftUpperLeg", "RightUpperLeg"]
const LOWER: Array[String] = ["LeftLowerLeg", "RightLowerLeg"]
const FOOT: Array[String] = ["LeftFoot", "RightFoot"]
const TOES: Array[String] = ["LeftToes", "RightToes"]
const HIPS := "Hips"
const POLE_DISTANCE_M := 0.4
const STRAIGHT_LEG_M := 0.005

var body: RootMotionBody
var targets: Array[Marker3D] = []
var poles: Array[Marker3D] = []
var offsets: PackedFloat32Array = [0.0, 0.0]
var normals: Array[Vector3] = [Vector3.UP, Vector3.UP]
var align_weights: PackedFloat32Array = [0.0, 0.0]
var heel_lifts: PackedFloat32Array = [0.0, 0.0]
var animated_feet: Array[Basis] = [Basis.IDENTITY, Basis.IDENTITY]
var hips_drop: float = 0.0
var foot_locks: Array[FootLock] = []

var _still_seconds: float = 0.0
var _last_yaw: float = 0.0
var _last_origin: Vector3 = Vector3.ZERO

var _heel_rays: Array[RayCast3D] = []
var _toe_rays: Array[RayCast3D] = []


func _init() -> void:
	for i in FOOT.size():
		targets.append(_free_node(Marker3D.new(), "Target%d" % i) as Marker3D)
		poles.append(_free_node(Marker3D.new(), "Pole%d" % i) as Marker3D)
		_heel_rays.append(_ray("HeelRay%d" % i))
		_toe_rays.append(_ray("ToeRay%d" % i))


func _ready() -> void:
	for ray in _heel_rays + _toe_rays:
		ray.add_exception(body)


func _process_modification_with_delta(delta: float) -> void:
	var skeleton := get_skeleton()
	if skeleton == null or body == null:
		return
	var tuning := body.tuning
	if foot_locks.is_empty():
		foot_locks = [FootLock.new(tuning), FootLock.new(tuning)]
	var to_world := skeleton.global_transform
	var floor_y := body.global_position.y
	_turn_anchors()
	_still_seconds = _still_seconds + delta if _may_settle(tuning) else 0.0
	var ankles: Array[Vector3] = []
	var wanted: Array[Vector3] = []
	for i in FOOT.size():
		var foot := skeleton.find_bone(FOOT[i])
		var toes := skeleton.find_bone(TOES[i])
		var ankle := to_world * skeleton.get_bone_global_pose(foot).origin
		var toe := to_world * skeleton.get_bone_global_pose(toes).origin
		ankles.append(ankle)
		animated_feet[i] = skeleton.get_bone_global_pose(foot).basis.orthonormalized()
		var ankle_lift := skeleton.get_bone_global_pose(foot).origin.y - skeleton.get_bone_global_rest(foot).origin.y
		var toe_lift := skeleton.get_bone_global_pose(toes).origin.y - skeleton.get_bone_global_rest(toes).origin.y
		heel_lifts[i] = clampf((ankle_lift - toe_lift) / maxf(tuning.heel_lift_range_m, 0.001), 0.0, 1.0)
		align_weights[i] = (1.0 - clampf(minf(ankle_lift, toe_lift) / maxf(tuning.foot_align_fade_m, 0.001), 0.0, 1.0)) * (1.0 - heel_lifts[i])
		var lock := foot_locks[i]
		lock.update(toe, body.feet.is_down(FootContacts.SIDES[i]), _skidding(), _still_seconds, foot_locks[1 - i], tuning, delta)
		var held := lock.offset
		var reach := tuning.foot_ray_reach_m if body.is_on_floor() else 0.0
		var heel_floor := _cast(_heel_rays[i], ankle + held, floor_y, reach)
		var toe_floor := _cast(_toe_rays[i], toe + held, floor_y, reach)
		normals[i] = _normal(_heel_rays[i])
		var tilt := Quaternion.IDENTITY.slerp(Quaternion(Vector3.UP, normals[i]), align_weights[i])
		var from_heel := ankle + Vector3(0.0, heel_floor - floor_y, 0.0)
		var from_toe := toe + Vector3(0.0, toe_floor - floor_y, 0.0) - tilt * (toe - ankle)
		var toe_up := clampf((toe_lift - ankle_lift) / maxf(tuning.heel_lift_range_m, 0.001), 0.0, 1.0)
		var target := from_toe.lerp(from_heel, toe_up)
		offsets[i] = target.y - ankle.y
		wanted.append(Vector3(target.x + held.x, ankle.y + offsets[i] + lock.lift(tuning), target.z + held.z))
		_place_pole(i, skeleton, to_world, ankle)
	hips_drop = clampf(minf(offsets[0], offsets[1]), -tuning.hips_max_drop_m, 0.0)
	_lower_hips(skeleton, to_world)
	for i in FOOT.size():
		targets[i].global_position = wanted[i]


func worst_hold_m() -> float:
	var worst := 0.0
	for lock in foot_locks:
		worst = maxf(worst, lock.offset.length())
	return worst


func describe() -> String:
	if foot_locks.is_empty():
		return "-"
	return "left %s   right %s" % [foot_locks[0].describe(), foot_locks[1].describe()]


func _may_settle(tuning: LabTuning) -> bool:
	var kind := body.locomotion_kind()
	var resting := kind == LocomotionTree.Kind.IDLE or kind == LocomotionTree.Kind.STOP
	return resting and body.planar_speed() < tuning.settle_speed_m_s


func _skidding() -> bool:
	return body.braking or body.locomotion_kind() == LocomotionTree.Kind.PIVOT


func _turn_anchors() -> void:
	var origin := Vector3(body.global_position.x, 0.0, body.global_position.z)
	var turn := Basis(Vector3.UP, wrapf(body.facing_yaw() - _last_yaw, -PI, PI))
	for lock in foot_locks:
		lock.turn(turn, origin, _last_origin)
	_last_yaw = body.facing_yaw()
	_last_origin = origin


func _cast(ray: RayCast3D, point: Vector3, floor_y: float, reach: float) -> float:
	ray.enabled = reach > 0.0
	if not ray.enabled:
		return floor_y
	ray.global_position = Vector3(point.x, floor_y + reach, point.z)
	ray.target_position = Vector3(0.0, -2.0 * reach, 0.0)
	ray.force_raycast_update()
	return ray.get_collision_point().y if ray.is_colliding() else floor_y


func _normal(ray: RayCast3D) -> Vector3:
	return ray.get_collision_normal() if ray.is_colliding() else Vector3.UP


func _place_pole(i: int, skeleton: Skeleton3D, to_world: Transform3D, ankle: Vector3) -> void:
	var hip := to_world * skeleton.get_bone_global_pose(skeleton.find_bone(UPPER[i])).origin
	var knee := to_world * skeleton.get_bone_global_pose(skeleton.find_bone(LOWER[i])).origin
	var along := (ankle - hip).normalized()
	var bend := (knee - hip) - along * (knee - hip).dot(along)
	if bend.length() < STRAIGHT_LEG_M:
		bend = -body.global_basis.z
	poles[i].global_position = knee + bend.normalized() * POLE_DISTANCE_M


func _lower_hips(skeleton: Skeleton3D, to_world: Transform3D) -> void:
	var hips := skeleton.find_bone(HIPS)
	var parent := skeleton.get_bone_global_pose(skeleton.get_bone_parent(hips))
	var to_parent := (to_world.basis * parent.basis).inverse()
	var shift := to_parent * Vector3(0.0, hips_drop, 0.0)
	skeleton.set_bone_pose_position(hips, skeleton.get_bone_pose_position(hips) + shift)


func _ray(node_name: String) -> RayCast3D:
	var ray := _free_node(RayCast3D.new(), node_name) as RayCast3D
	ray.enabled = false
	return ray


func _free_node(node: Node3D, node_name: String) -> Node3D:
	node.name = node_name
	node.top_level = true
	add_child(node)
	return node
