class_name ProceduralRig
extends RefCounted

const EAR_ROOTS: Array[String] = ["LeftEar1", "RightEar1"]
const EAR_ENDS: Array[String] = ["LeftEar2", "RightEar2"]


static func attach(body: RootMotionBody) -> void:
	var skeleton := body.skeleton
	var tuning := body.tuning
	var placement := FootPlacement.new()
	placement.name = "FootPlacement"
	placement.body = body
	placement.influence = tuning.foot_ik_influence
	skeleton.add_child(placement)
	body.placement = placement
	skeleton.add_child(_leg_ik(placement, tuning))
	var align := FootAlign.new()
	align.name = "FootAlign"
	align.placement = placement
	align.influence = tuning.foot_ik_influence
	skeleton.add_child(align)
	skeleton.add_child(_angular_limit(tuning))
	skeleton.add_child(_ear_springs(tuning))


static func _leg_ik(placement: FootPlacement, tuning: LabTuning) -> TwoBoneIK3D:
	var ik := TwoBoneIK3D.new()
	ik.name = "LegIK"
	ik.influence = tuning.foot_ik_influence
	ik.set_setting_count(FootPlacement.FOOT.size())
	for i in FootPlacement.FOOT.size():
		ik.set_root_bone_name(i, FootPlacement.UPPER[i])
		ik.set_middle_bone_name(i, FootPlacement.LOWER[i])
		ik.set_end_bone_name(i, FootPlacement.FOOT[i])
		ik.set_target_node(i, placement.targets[i].get_path())
		ik.set_pole_node(i, placement.poles[i].get_path())
	return ik


static func _angular_limit(tuning: LabTuning) -> LimitAngularVelocityModifier3D:
	var limit := LimitAngularVelocityModifier3D.new()
	limit.name = "AngularLimit"
	limit.max_angular_velocity = tuning.max_angular_velocity_rad_s
	limit.set_chain_count(FootPlacement.FOOT.size())
	for i in FootPlacement.FOOT.size():
		limit.set_root_bone_name(i, FootPlacement.UPPER[i])
		limit.set_end_bone_name(i, FootPlacement.FOOT[i])
	return limit


static func _ear_springs(tuning: LabTuning) -> SpringBoneSimulator3D:
	var springs := SpringBoneSimulator3D.new()
	springs.name = "EarSprings"
	springs.influence = tuning.ear_spring_influence
	springs.set_setting_count(EAR_ROOTS.size())
	for i in EAR_ROOTS.size():
		springs.set_root_bone_name(i, EAR_ROOTS[i])
		springs.set_end_bone_name(i, EAR_ENDS[i])
		springs.set_extend_end_bone(i, true)
		springs.set_end_bone_length(i, tuning.ear_tip_length_m)
		springs.set_stiffness(i, tuning.ear_stiffness)
		springs.set_drag(i, tuning.ear_drag)
		springs.set_gravity(i, tuning.ear_gravity)
	return springs
