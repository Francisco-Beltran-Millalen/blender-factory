extends GutTest

const TICK := 1.0 / 60.0

var tuning := LabTuning.new()


func _planted_at(toe: Vector3) -> FootLock:
	var foot := FootLock.new(tuning)
	foot.update(toe, true, false, 0.0, FootLock.new(tuning), tuning, TICK)
	return foot


func test_a_planted_foot_holds_its_anchor_while_the_clip_slides() -> void:
	var foot := _planted_at(Vector3.ZERO)
	foot.update(Vector3(0.1, 0.0, 0.0), true, false, 0.0, FootLock.new(tuning), tuning, TICK)
	assert_eq(foot.phase(), FootLock.Phase.PLANTED)
	assert_almost_eq(foot.offset.x, -0.1, 0.0001)


func test_the_hold_never_exceeds_the_lock_limit() -> void:
	var foot := _planted_at(Vector3.ZERO)
	foot.update(Vector3(1.0, 0.0, 0.0), true, false, 0.0, FootLock.new(tuning), tuning, TICK)
	assert_almost_eq(foot.offset.length(), tuning.foot_lock_max_m, 0.0001)


func test_a_lifted_foot_returns_to_the_clip_over_its_swing() -> void:
	var foot := _planted_at(Vector3.ZERO)
	foot.update(Vector3(0.1, 0.0, 0.0), true, false, 0.0, FootLock.new(tuning), tuning, TICK)
	for i in 60:
		foot.update(Vector3(0.1, 0.0, 0.0), false, false, 0.0, FootLock.new(tuning), tuning, TICK)
	assert_eq(foot.phase(), FootLock.Phase.SWING)
	assert_eq(foot.offset, Vector3.ZERO)


func test_a_foot_down_in_a_pivot_follows_the_clip() -> void:
	var foot := _planted_at(Vector3.ZERO)
	foot.update(Vector3(0.1, 0.0, 0.0), true, false, 0.0, FootLock.new(tuning), tuning, TICK)
	for i in 60:
		foot.update(Vector3(0.1 + 0.01 * i, 0.0, 0.0), true, true, 0.0, FootLock.new(tuning), tuning, TICK)
	assert_eq(foot.phase(), FootLock.Phase.SKID)
	assert_eq(foot.offset, Vector3.ZERO)


func test_a_held_foot_at_rest_steps_back_under_the_body() -> void:
	var foot := _planted_at(Vector3.ZERO)
	var still := tuning.settle_delay_s + TICK
	for i in roundi(tuning.settle_step_s / TICK) + 2:
		foot.update(Vector3(0.1, 0.0, 0.0), true, false, still, FootLock.new(tuning), tuning, TICK)
	assert_eq(foot.phase(), FootLock.Phase.PLANTED)
	assert_almost_eq(foot.offset.length(), 0.0, 0.0001)


func test_lifting_a_foot_cancels_its_settle_step() -> void:
	var foot := _planted_at(Vector3.ZERO)
	var still := tuning.settle_delay_s + TICK
	foot.update(Vector3(0.1, 0.0, 0.0), true, false, 0.0, FootLock.new(tuning), tuning, TICK)
	foot.update(Vector3(0.1, 0.0, 0.0), true, false, still, FootLock.new(tuning), tuning, TICK)
	assert_eq(foot.phase(), FootLock.Phase.SETTLE)
	foot.update(Vector3(0.1, 0.0, 0.0), false, false, 0.0, FootLock.new(tuning), tuning, TICK)
	assert_eq(foot.phase(), FootLock.Phase.SWING)
	assert_eq(foot.lift(tuning), 0.0)
