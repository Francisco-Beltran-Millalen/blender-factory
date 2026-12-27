class_name StanceViewer
extends Node3D

const SPEEDS: Array[float] = [1.0, 0.5, 0.25, 0.1]
const FOOT_NAMES: Dictionary[StancePreview.Foot, String] = {
	StancePreview.Foot.LEFT: "left foot forward", StancePreview.Foot.RIGHT: "right foot forward",
}
const HELP := "hold the right mouse button and drag to move the sword · click or drag the pad\nUp / Down speed · Space pause · left click orbit · wheel zoom · Esc release"

@export var model: Node3D
@export var input: ViewerInput
@export var hud: Label

var stance: StancePreview
var pad: BlendPad
var paused: bool = false
var speed_index: int = 0


func _ready() -> void:
	var player: AnimationPlayer = model.find_children("*", "AnimationPlayer", true, false)[0]
	player.callback_mode_process = AnimationMixer.ANIMATION_CALLBACK_MODE_PROCESS_MANUAL
	player.stop()
	stance = StancePreview.new()
	add_child(stance)
	stance.build(player)
	pad = BlendPad.new()
	add_child(pad)
	pad.points = StancePreview.POINTS
	pad.visible = true
	pad.moved.connect(stance.point)
	input.dragged.connect(drag)
	input.pause_toggled.connect(func() -> void: paused = not paused)
	input.speed_stepped.connect(func(step: int) -> void: speed_index = clampi(speed_index + step, 0, SPEEDS.size() - 1))


func drag(relative: Vector2) -> void:
	stance.drag(relative)
	pad.blend = stance.at
	pad.queue_redraw()


func _physics_process(delta: float) -> void:
	if not paused:
		stance.advance(delta * SPEEDS[speed_index])
	hud.text = report()


func report() -> String:
	return "\n".join(PackedStringArray([
		"sword at (%.2f, %.2f)" % [stance.at.x, stance.at.y],
		"feet  %s%s   (%s)" % [FOOT_NAMES[stance.foot], "   STEPPING" if stance.stepping else "", stance.feet_clip],
		"speed  x%.2f%s" % [SPEEDS[speed_index], "   PAUSED" if paused else ""],
		"",
		HELP,
	]))
