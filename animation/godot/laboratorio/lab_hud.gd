class_name LabHud
extends Label

@export var driver: LocomotionDriver
@export var body: RootMotionBody
@export var layers: ActionLayers
@export var broker: MovementBroker

const HELP := "WASD move · C walk · Shift run · Q or middle button lock-on · Space jump · left Alt roll\nF guard · right button shield · mouse orbit · Esc release · P character\n- and = locomotion pace"


func _ready() -> void:
	CharacterSwitch.add_to.call_deferred(owner)


func _unhandled_key_input(event: InputEvent) -> void:
	var key := event as InputEventKey
	if key == null or not key.pressed or key.echo:
		return
	var step := body.tuning.locomotion_pace_step
	if key.physical_keycode == KEY_MINUS or key.physical_keycode == KEY_KP_SUBTRACT:
		body.set_pace(body.tuning.locomotion_pace - step)
	elif key.physical_keycode == KEY_EQUAL or key.physical_keycode == KEY_KP_ADD:
		body.set_pace(body.tuning.locomotion_pace + step)


func _process(_delta: float) -> void:
	var lines: PackedStringArray = [
		"motor  %s   state  %s" % [LocomotionState.Mode.keys()[broker.state.mode], driver.state],
		"speed  %.2f m/s   locomotion pace  %.2f" % [body.planar_speed(), body.tuning.locomotion_pace],
		"gait blend  %.2f" % driver.blend,
		"lock-on  %s" % ("on, blend (%.2f, %.2f)" % [driver.strafe_blend.x, driver.strafe_blend.y] if driver.is_locked() else "off"),
		"last foot  %s" % body.feet.describe_last(),
		_feet_line(),
		"guard  %.2f   shield  %.2f" % [layers.guard, layers.shield],
		"",
		HELP,
	]
	text = "\n".join(lines)


func _feet_line() -> String:
	return "feet  %s" % (body.placement.describe() if body.placement != null else "-")
