from mathutils import Vector

import bpy

VIEWS = {
    "front": Vector((0.0, -1.0, 0.0)),
    "side": Vector((1.0, 0.0, 0.0)),
    "back": Vector((0.0, 1.0, 0.0)),
    "three_quarter": Vector((0.7, -0.7, 0.25)),
    "closeup": Vector((0.6, -0.75, 0.15)),
}


def render_views(out_dir, prefix, obj, focus, closeup_scale):
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_WORKBENCH"
    scene.display.shading.light = "STUDIO"
    scene.display.shading.color_type = "OBJECT"
    scene.render.resolution_x = 800
    scene.render.resolution_y = 800
    obj.color = (0.85, 0.85, 0.85, 1.0)
    wires = []
    for source in [obj] + [other for other in scene.objects if other.name.startswith("Guide.")]:
        wire = source.copy()
        wire.name = f"ReviewWire.{source.name}"
        scene.collection.objects.link(wire)
        modifier = wire.modifiers.new("Wire", "WIREFRAME")
        modifier.thickness = 0.0015
        modifier.use_replace = True
        wire.color = (0.0, 0.0, 0.0, 1.0) if source is obj else (0.3, 0.4, 0.5, 1.0)
        wires.append(wire)
    camera_data = bpy.data.cameras.new("ReviewCamera")
    camera_data.type = "ORTHO"
    camera = bpy.data.objects.new("ReviewCamera", camera_data)
    scene.collection.objects.link(camera)
    scene.camera = camera
    points = [obj.matrix_world @ vert.co for vert in obj.data.vertices]
    low = Vector((min(p.x for p in points), min(p.y for p in points), min(p.z for p in points)))
    high = Vector((max(p.x for p in points), max(p.y for p in points), max(p.z for p in points)))
    middle = (low + high) / 2
    middle.x = 0.0
    extent = max(high.z - low.z, 2 * max(abs(low.x), abs(high.x)), high.y - low.y)
    outputs = []
    for name, direction in VIEWS.items():
        if name == "closeup":
            target = Vector(focus)
            camera_data.ortho_scale = closeup_scale
        else:
            target = middle
            camera_data.ortho_scale = extent * 1.4
        camera.location = target + direction.normalized() * 3.0
        camera.rotation_euler = (target - camera.location).to_track_quat("-Z", "Y").to_euler()
        path = out_dir / f"{prefix}_{name}.png"
        scene.render.filepath = str(path)
        bpy.ops.render.render(write_still=True)
        outputs.append(str(path))
    for wire in wires:
        bpy.data.objects.remove(wire)
    bpy.data.objects.remove(camera)
    bpy.data.cameras.remove(camera_data)
    return outputs
