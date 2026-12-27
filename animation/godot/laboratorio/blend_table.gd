class_name BlendTable
extends RefCounted

var positions: PackedFloat32Array = []
var speeds: PackedFloat32Array = []


static func from_json(path: String) -> BlendTable:
	var table := BlendTable.new()
	if not FileAccess.file_exists(path):
		return table
	var parsed: Variant = JSON.parse_string(FileAccess.get_file_as_string(path))
	if not parsed is Dictionary:
		return table
	var data: Dictionary = parsed
	var points: Array = data.get("points", [])
	for point: Dictionary in points:
		var position: float = point.get("position", 0.0)
		var speed: float = point.get("speed_m_s", 0.0)
		table.positions.append(position)
		table.speeds.append(speed)
	return table


func is_empty() -> bool:
	return positions.is_empty()


func position_for(speed: float) -> float:
	if is_empty():
		return 0.0
	if speed <= speeds[0]:
		return positions[0]
	for i in range(1, speeds.size()):
		if speed <= speeds[i]:
			var share := (speed - speeds[i - 1]) / maxf(speeds[i] - speeds[i - 1], 0.0001)
			return lerpf(positions[i - 1], positions[i], share)
	return positions[-1]
