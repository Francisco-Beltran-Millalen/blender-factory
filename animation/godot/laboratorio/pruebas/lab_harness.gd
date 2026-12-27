class_name LabHarness
extends RefCounted

const LAB := "res://laboratorio/lab.tscn"
const TRACE_ENV := "LAB_TRACE"

var lab: Node
var broker: MovementBroker
var driver: LocomotionDriver
var body: RootMotionBody
var layers: ActionLayers

var _trace: String = OS.get_environment(TRACE_ENV)
var _clock: float = 0.0


func _init(tree: SceneTree) -> void:
	lab = (load(LAB) as PackedScene).instantiate()
	tree.root.add_child(lab)
	lab.get_node("PlayerInput").queue_free()
	broker = lab.get_node("Broker")
	driver = lab.get_node("Broker/Driver")
	body = lab.get_node("Goblin")
	layers = lab.get_node_or_null("Layers") as ActionLayers


func placement() -> FootPlacement:
	return body.placement


func ready() -> bool:
	return body.placement != null


func worst_lock() -> float:
	return body.placement.worst_hold_m()


func lean_deg() -> float:
	var mid := (_in_body(FootPlacement.FOOT[0]) + _in_body(FootPlacement.FOOT[1])) * 0.5
	var hips := _in_body(FootPlacement.HIPS)
	return rad_to_deg(atan2(Vector2(hips.x - mid.x, hips.z - mid.z).length(), hips.y - mid.y))


func feet_cross_m() -> float:
	return _in_body(FootPlacement.FOOT[0]).x - _in_body(FootPlacement.FOOT[1]).x


func _in_body(bone: String) -> Vector3:
	var sk := body.skeleton
	var shown := sk.global_transform * sk.get_bone_global_pose(sk.find_bone(bone)).origin
	return body.global_transform.affine_inverse() * shown


func trace(delta: float) -> void:
	_clock += delta
	if _trace == "" or body.placement == null:
		return
	var state := String(driver.state)
	if _trace != "all" and not state.begins_with(_trace):
		return
	var playback := body.playback()
	print("TRACE %7.3f %-12s pos %.3f speed %.2f blend %.2f  %s" % [
		_clock, state, playback.get_current_play_position(), body.planar_speed(), driver.blend, body.placement.describe()])
