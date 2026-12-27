class_name GripIK
extends RefCounted

const RIGHT_ARM: Array[StringName] = [&"RightUpperArm", &"RightLowerArm", &"RightHand"]
const LEFT_ARM: Array[StringName] = [&"LeftUpperArm", &"LeftLowerArm", &"LeftHand"]
const REACH_MARGIN := 0.001

var grip: Transform3D = Transform3D.IDENTITY


static func elbow(shoulder: Vector3, wrist: Vector3, upper: float, lower: float, hint: Vector3) -> Vector3:
	var toward := wrist - shoulder
	var way := toward.normalized()
	var reach := clampf(toward.length(), absf(upper - lower) + REACH_MARGIN, upper + lower - REACH_MARGIN)
	var along := (upper * upper - lower * lower + reach * reach) / (2.0 * reach)
	var out := sqrt(maxf(upper * upper - along * along, 0.0))
	var side := hint - shoulder
	side = (side - way * side.dot(way)).normalized()
	return shoulder + way * along + side * out


static func shortfall(shoulder: Vector3, wrist: Vector3, reach: float) -> Vector3:
	var toward := wrist - shoulder
	return toward.normalized() * maxf(toward.length() - reach, 0.0)


func measure(skeleton: Skeleton3D) -> void:
	grip = _global(skeleton, RIGHT_ARM[2]).affine_inverse() * _global(skeleton, LEFT_ARM[2])


func hold(skeleton: Skeleton3D) -> void:
	var held := _global(skeleton, RIGHT_ARM[2])
	var short := shortfall(_global(skeleton, LEFT_ARM[0]).origin, (held * grip).origin, _reach(skeleton, LEFT_ARM))
	if short != Vector3.ZERO:
		held.origin -= short
		_solve_arm(skeleton, RIGHT_ARM, held)
	_solve_arm(skeleton, LEFT_ARM, held * grip)


func _global(skeleton: Skeleton3D, bone: StringName) -> Transform3D:
	return skeleton.get_bone_global_pose(skeleton.find_bone(bone))


func _reach(skeleton: Skeleton3D, arm: Array[StringName]) -> float:
	var lower := skeleton.get_bone_rest(skeleton.find_bone(arm[1])).origin.length()
	return lower + skeleton.get_bone_rest(skeleton.find_bone(arm[2])).origin.length() - REACH_MARGIN


func _solve_arm(skeleton: Skeleton3D, arm: Array[StringName], target: Transform3D) -> void:
	var upper := skeleton.find_bone(arm[0])
	var lower := skeleton.find_bone(arm[1])
	var hand := skeleton.find_bone(arm[2])
	var shoulder := skeleton.get_bone_global_pose(upper).origin
	var upper_length := skeleton.get_bone_rest(lower).origin.length()
	var lower_length := skeleton.get_bone_rest(hand).origin.length()
	var bend := elbow(shoulder, target.origin, upper_length, lower_length, skeleton.get_bone_global_pose(lower).origin)
	_aim(skeleton, upper, lower, bend - shoulder)
	_aim(skeleton, lower, hand, target.origin - bend)
	var parent := skeleton.get_bone_global_pose(lower).basis
	skeleton.set_bone_pose_rotation(hand, (parent.inverse() * target.basis).get_rotation_quaternion())


func _aim(skeleton: Skeleton3D, bone: int, child: int, toward: Vector3) -> void:
	var global := skeleton.get_bone_global_pose(bone)
	var now := (global.basis * skeleton.get_bone_rest(child).origin).normalized()
	var turned := Basis(Quaternion(now, toward.normalized())) * global.basis
	var parent := skeleton.get_bone_global_pose(skeleton.get_bone_parent(bone)).basis
	skeleton.set_bone_pose_rotation(bone, (parent.inverse() * turned).get_rotation_quaternion())
