class_name SoleMarks
extends MultiMeshInstance3D

@export var capacity: int = 8000
@export var dot_size_m: float = 0.012

var _next: int = 0


func _ready() -> void:
	var dot := BoxMesh.new()
	dot.size = Vector3.ONE
	var paint := StandardMaterial3D.new()
	paint.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	paint.vertex_color_use_as_albedo = true
	dot.material = paint
	var dots := MultiMesh.new()
	dots.transform_format = MultiMesh.TRANSFORM_3D
	dots.use_colors = true
	dots.mesh = dot
	dots.instance_count = capacity
	dots.visible_instance_count = 0
	multimesh = dots
	cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF


func mark(at: Vector3, color: Color, size_factor: float = 1.0) -> void:
	var size := dot_size_m * size_factor
	var place := Transform3D(Basis.from_scale(Vector3(size, size * 0.3, size)), at)
	multimesh.set_instance_transform(_next, place)
	multimesh.set_instance_color(_next, color)
	_next = (_next + 1) % capacity
	multimesh.visible_instance_count = maxi(multimesh.visible_instance_count, _next if _next > 0 else capacity)


func clear() -> void:
	_next = 0
	multimesh.visible_instance_count = 0
