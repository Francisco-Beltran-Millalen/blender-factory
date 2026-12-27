class_name ViewerReport
extends RefCounted

const HELP := "C single clips / composed · E / Q category · X / Z clip or click the list · Up / Down speed · Space pause · Left / Right one frame\nP character · G ghosts · B blend space (combat: X / Z picks the sword over the legs) · R clear marks\nclick or drag the timeline to scrub · mouse orbit · wheel zoom · Esc release · F5 reload the files"


static func of(viewer: ClipViewer) -> String:
	var length := ViewerTimeline.total_of(viewer.timeline.durations) if viewer.blending else viewer.player.current_animation_length
	var clip_time := viewer.blend_time if viewer.blending else viewer.player.current_animation_position
	var playing := viewer.current_sequence()
	var title := "%s   now %s" % [playing.name, viewer.current_clip()] if playing != null else String(viewer.current_clip())
	if viewer.blending:
		title = "%s   at (%.2f, %.2f)   sword %s" % [ClipViewer.BLEND_NAME, viewer.pad.blend.x, viewer.pad.blend.y, viewer.blend.sword if viewer.sword_shown() else "off"]
	var lines: PackedStringArray = [
		"%s · %s   (%s)" % [viewer.kind.to_upper(), viewer.category.to_upper(), " · ".join(viewer.categories())],
		"clip  %s  (%d / %d)" % [title, viewer.clip_index + 1, viewer.entries()],
		"speed  x%.2f%s%s" % [ClipViewer.SPEEDS[viewer.speed_index], "   PAUSED" if viewer.paused else "", "   GHOSTS" if viewer.ghosts.visible else ""],
		"frame  %d / %d   phase %d%%" % [roundi(clip_time * ClipViewer.CLIP_FPS), roundi(length * ClipViewer.CLIP_FPS), roundi(100.0 * clip_time / maxf(length, 0.001))],
	]
	lines.append_array(viewer.tracer.lines())
	lines.append("")
	lines.append("marks: blue left, orange right planted · red scuffing · grey path in the air")
	lines.append(HELP)
	return "\n".join(lines)
