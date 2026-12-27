class_name Sole
extends RefCounted

enum Foot { LEFT, RIGHT }

const BAND_M: float = 0.025
const FOOT_BONES: Array[String] = ["LeftFoot", "LeftToes", "RightFoot", "RightToes"]


class Point:
	var bones: PackedInt32Array = PackedInt32Array()
	var locals: PackedVector3Array = PackedVector3Array()
	var weights: PackedFloat32Array = PackedFloat32Array()
	var main_bone: int = -1
	var rest_height: float = 0.0


var skeleton: Skeleton3D
var points: Array[Array] = [[], []]


static func from_model(model: Node3D, band_m: float = BAND_M) -> Sole:
	var sole := Sole.new()
	sole.skeleton = model.find_children("*", "Skeleton3D", true, false)[0]
	for mesh_instance: MeshInstance3D in model.find_children("*", "MeshInstance3D", true, false):
		if mesh_instance.skin != null and mesh_instance.mesh != null:
			sole._collect(mesh_instance, band_m)
	return sole


func of(foot: Foot) -> Array:
	return points[foot]


func world(point: Point) -> Vector3:
	return skeleton.global_transform * blended(point, false)


func rest(point: Point) -> Vector3:
	return blended(point, true)


func blended(point: Point, at_rest: bool) -> Vector3:
	var sum := Vector3.ZERO
	for slot: int in point.bones.size():
		var pose := skeleton.get_bone_global_rest(point.bones[slot]) if at_rest else skeleton.get_bone_global_pose(point.bones[slot])
		sum += point.weights[slot] * (pose * point.locals[slot])
	return sum


func _collect(mesh_instance: MeshInstance3D, band_m: float) -> void:
	var skin: Skin = mesh_instance.skin
	var feet: Array[PackedInt32Array] = []
	for foot: int in Foot.size():
		feet.append(PackedInt32Array([
			skeleton.find_bone(FOOT_BONES[2 * foot]), skeleton.find_bone(FOOT_BONES[2 * foot + 1])
		]))
	for surface: int in mesh_instance.mesh.get_surface_count():
		var arrays: Array = mesh_instance.mesh.surface_get_arrays(surface)
		var vertices: PackedVector3Array = arrays[Mesh.ARRAY_VERTEX]
		var binds: PackedInt32Array = arrays[Mesh.ARRAY_BONES]
		var weights: PackedFloat32Array = arrays[Mesh.ARRAY_WEIGHTS]
		if vertices.is_empty() or binds.is_empty():
			continue
		var per_vertex: int = floori(float(binds.size()) / vertices.size())
		for index: int in vertices.size():
			var point := _point(skin, vertices[index], binds, weights, index * per_vertex, per_vertex)
			for foot: int in feet.size():
				if feet[foot].has(point.main_bone):
					point.rest_height = rest(point).y
					if point.rest_height < band_m:
						points[foot].append(point)


func _point(
	skin: Skin, vertex: Vector3, binds: PackedInt32Array, weights: PackedFloat32Array, start: int, count: int
) -> Point:
	var point := Point.new()
	var heaviest := 0.0
	var total := 0.0
	for slot: int in range(start, start + count):
		if weights[slot] <= 0.0:
			continue
		var bone := _bone_of(skin, binds[slot])
		point.bones.append(bone)
		point.locals.append(skin.get_bind_pose(binds[slot]) * vertex)
		point.weights.append(weights[slot])
		total += weights[slot]
		if weights[slot] > heaviest:
			heaviest = weights[slot]
			point.main_bone = bone
	for slot: int in point.weights.size():
		point.weights[slot] /= total
	return point


func _bone_of(skin: Skin, bind: int) -> int:
	var bone: int = skin.get_bind_bone(bind)
	if bone >= 0:
		return bone
	return skeleton.find_bone(skin.get_bind_name(bind))
