extends GutTest

const GOBLIN := "res://laboratorio/goblin/goblin.glb"


func test_each_foot_finds_its_own_sole_at_floor_level() -> void:
	var model: Node3D = (load(GOBLIN) as PackedScene).instantiate()
	var sole := Sole.from_model(model)
	for foot: Sole.Foot in [Sole.Foot.LEFT, Sole.Foot.RIGHT]:
		assert_gt(sole.of(foot).size(), 8, "foot %d has sole points" % foot)
		for point: Sole.Point in sole.of(foot):
			assert_lt(point.rest_height, Sole.BAND_M)
			var rest := sole.rest(point)
			assert_true(rest.x > 0.0 if foot == Sole.Foot.LEFT else rest.x < 0.0, "sole point on its own side")
	model.free()


func test_the_viewer_lists_the_loops_first() -> void:
	var listed := ClipCategory.ordered_clips(PackedStringArray(["jump-land", "run", "walk", "jog"]))
	assert_eq(listed, PackedStringArray(["walk", "jog", "run", "jump-land"]))
