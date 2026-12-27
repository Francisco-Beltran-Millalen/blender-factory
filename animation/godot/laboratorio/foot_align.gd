class_name FootAlign
extends SkeletonModifier3D

var placement: FootPlacement


func _process_modification_with_delta(_delta: float) -> void:
	var skeleton := get_skeleton()
	if skeleton == null or placement == null:
		return
	var to_skeleton := skeleton.global_basis.orthonormalized().inverse()
	var up := (to_skeleton * Vector3.UP).normalized()
	for i in FootPlacement.FOOT.size():
		var foot := skeleton.find_bone(FootPlacement.FOOT[i])
		var normal := (to_skeleton * placement.normals[i]).normalized()
		var tilt := Quaternion.IDENTITY.slerp(Quaternion(up, normal), placement.align_weights[i])
		var parent := current_global(skeleton, skeleton.get_bone_parent(foot)).basis.orthonormalized()
		var turned := Basis(tilt) * placement.animated_feet[i]
		skeleton.set_bone_pose_rotation(foot, (parent.inverse() * turned).get_rotation_quaternion())


static func current_global(skeleton: Skeleton3D, bone: int) -> Transform3D:
	var pose := Transform3D.IDENTITY
	while bone >= 0:
		pose = skeleton.get_bone_pose(bone) * pose
		bone = skeleton.get_bone_parent(bone)
	return pose
