extends SceneTree

const OUTPUT := "res://laboratorio/goblin/goblin_locomotion_tree.tres"
const GAIT_TABLE := "res://laboratorio/goblin/goblin_locomotion.json"
const TUNING := "res://laboratorio/lab_tuning.tres"


func _initialize() -> void:
	var tuning: LabTuning = load(TUNING)
	var machine := LocomotionTree.build_layers(GaitClips.from_json(GAIT_TABLE), tuning)
	var error := ResourceSaver.save(machine, OUTPUT)
	if error != OK:
		push_error("could not write %s: %s" % [OUTPUT, error_string(error)])
	else:
		print("WROTE ", OUTPUT)
	quit(0 if error == OK else 1)
