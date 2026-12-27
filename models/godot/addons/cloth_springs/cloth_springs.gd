class_name ClothSprings
extends RefCounted

const TABLE_SUFFIX := "_cloth.json"


static func read(scene_path: String) -> Dictionary:
	var path := scene_path.get_basename() + TABLE_SUFFIX
	if not FileAccess.file_exists(path):
		return {}
	return JSON.parse_string(FileAccess.get_file_as_string(path))


static func attach(skeleton: Skeleton3D, table: Dictionary, scene: Node) -> void:
	var by_kind: Dictionary[String, Array] = {}
	for chain: Dictionary in table["chains"]:
		var kind: String = chain["kind"]
		if not by_kind.has(kind):
			by_kind[kind] = []
		by_kind[kind].append(chain)
	for kind: String in by_kind:
		var simulator := _simulator(kind, by_kind[kind])
		skeleton.add_child(simulator)
		simulator.owner = scene
		for collider: Dictionary in table["colliders"]:
			if collider["kind"] == kind:
				var capsule := _capsule(collider)
				simulator.add_child(capsule)
				capsule.owner = scene
		if kind == "skirt":
			var follow := _follow(by_kind[kind], table["legs"])
			skeleton.add_child(follow)
			follow.owner = scene


static func _simulator(kind: String, chains: Array) -> SpringBoneSimulator3D:
	var springs := SpringBoneSimulator3D.new()
	springs.name = kind.capitalize() + "Springs"
	springs.set_setting_count(chains.size())
	for i: int in chains.size():
		var chain: Dictionary = chains[i]
		var root: String = chain["root"]
		var end: String = chain["end"]
		var tip: float = chain["tip"]
		var radius: float = chain["radius"]
		var stiffness: float = chain["stiffness"]
		var drag: float = chain["drag"]
		var gravity: float = chain["gravity"]
		springs.set_root_bone_name(i, root)
		springs.set_end_bone_name(i, end)
		springs.set_extend_end_bone(i, true)
		springs.set_end_bone_length(i, tip)
		springs.set_center_from(i, SpringBoneSimulator3D.CENTER_FROM_NODE)
		springs.set_center_node(i, NodePath(".."))
		springs.set_radius(i, radius)
		springs.set_stiffness(i, stiffness)
		springs.set_drag(i, drag)
		springs.set_gravity(i, gravity)
		springs.set_enable_all_child_collisions(i, true)
	return springs


static func _follow(chains: Array, legs: Array) -> SkirtFollow:
	var follow := SkirtFollow.new()
	follow.name = "SkirtFollow"
	for chain: Dictionary in chains:
		follow.roots.append(str(chain["root"]))
		follow.ends.append(str(chain["end"]))
		var tip: float = chain["tip"]
		follow.tips.append(tip)
	for leg: Dictionary in legs:
		follow.leg_bones.append(str(leg["bone"]))
		var radius: float = leg["radius"]
		var length: float = leg["length"]
		follow.leg_radii.append(radius)
		follow.leg_lengths.append(length)
	return follow


static func _capsule(collider: Dictionary) -> SpringBoneCollisionCapsule3D:
	var bone: String = collider["bone"]
	var radius: float = collider["radius"]
	var length: float = collider["length"]
	var capsule := SpringBoneCollisionCapsule3D.new()
	capsule.name = bone
	capsule.bone_name = bone
	capsule.height = length + radius * 2.0
	capsule.radius = radius
	capsule.position_offset = Vector3(0.0, length * 0.5, 0.0)
	return capsule
