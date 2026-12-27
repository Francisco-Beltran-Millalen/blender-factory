extends GutTest


func test_the_sword_guard_blocks_stances_and_the_shield_are_combat() -> void:
	for entry: String in ["2h-guard", "2h-block-up-hold", "2h-stance-center", "guard", "shield"]:
		assert_eq(ClipCategory.of(entry), ClipCategory.COMBAT, entry)


func test_every_attack_and_its_sequences_are_in_the_swing_category() -> void:
	for entry: String in ["2h-swing-right", "2h-swing-up-release", "2h-thrust-chain-left", "2h-swing chain: right, left"]:
		assert_eq(ClipCategory.of(entry), ClipCategory.SWING, entry)
	assert_true(ClipCategory.WITH_SWORD.has(ClipCategory.SWING))


func test_jumps_and_the_roll_are_jumps_even_inside_a_gait_sequence() -> void:
	for entry: String in ["jump-start-ual", "jog-jump-r", "run: loop, jump, loop", "roll"]:
		assert_eq(ClipCategory.of(entry), ClipCategory.JUMPS, entry)


func test_climbing_is_climb_and_the_rest_is_locomotion() -> void:
	assert_eq(ClipCategory.of("climb-top"), ClipCategory.CLIMB)
	for entry: String in ["walk", "run: start, loop, run-stop", "strafe-left", "jog-pivot-r", "idle"]:
		assert_eq(ClipCategory.of(entry), ClipCategory.LOCOMOTION, entry)


func test_stepping_goes_round_the_categories_in_order() -> void:
	assert_eq(ClipCategory.step(ClipCategory.SWING, 1), ClipCategory.COMBAT)
	assert_eq(ClipCategory.step(ClipCategory.COMBAT, -1), ClipCategory.SWING)
	assert_eq(ClipCategory.step(ClipCategory.SWING, -1), ClipCategory.CLIMB)


func test_the_one_handed_and_bow_clips_and_their_sequences_have_their_own_category() -> void:
	for entry: String in ["1h-guard", "1h-swing-right", "1h-block-shield-hold", "1h-thrust: guard"]:
		assert_eq(ClipCategory.of(entry), ClipCategory.SWORD_AND_SHIELD, entry)
	for entry: String in ["bow-guard", "bow-shoot-hold", "bow-shoot: guard, windup, hold"]:
		assert_eq(ClipCategory.of(entry), ClipCategory.BOW, entry)


func test_each_weapon_category_shows_only_its_own_weapons() -> void:
	var one_hand := ClipCategory.weapons_shown(ClipCategory.SWORD_AND_SHIELD)
	var bow := ClipCategory.weapons_shown(ClipCategory.BOW)
	var two_hands := ClipCategory.weapons_shown(ClipCategory.SWING)
	for weapon in ClipCategory.all_weapons():
		var holders := [one_hand.has(weapon), bow.has(weapon), two_hands.has(weapon)].count(true)
		assert_eq(holders, 1, weapon)
	assert_true(ClipCategory.weapons_shown(ClipCategory.LOCOMOTION).is_empty())
