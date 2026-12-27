extends GutTest


func _table() -> BlendTable:
	var table := BlendTable.new()
	table.positions = PackedFloat32Array([0.0, 1.0, 2.0])
	table.speeds = PackedFloat32Array([1.0, 2.0, 4.0])
	return table


func test_a_measured_speed_gives_its_position() -> void:
	assert_almost_eq(_table().position_for(2.0), 1.0, 0.0001)


func test_between_points_it_interpolates() -> void:
	assert_almost_eq(_table().position_for(3.0), 1.5, 0.0001)


func test_it_clamps_to_the_ends() -> void:
	assert_almost_eq(_table().position_for(0.2), 0.0, 0.0001)
	assert_almost_eq(_table().position_for(9.0), 2.0, 0.0001)


func test_an_empty_table_says_so() -> void:
	assert_true(BlendTable.new().is_empty())


func test_the_written_table_rises_with_position() -> void:
	var table := BlendTable.from_json("res://laboratorio/goblin/blend_table.json")
	assert_false(table.is_empty())
	for i in range(1, table.speeds.size()):
		assert_gt(table.speeds[i], table.speeds[i - 1])
