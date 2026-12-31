from mathutils import Vector

import bpy

import leg_mesh

VIEWS = {
    "front": Vector((0.0, -1.0, 0.0)),
    "side": Vector((1.0, 0.0, 0.0)),
    "three_quarter": Vector((0.7, -0.7, 0.25)),
    "knee_closeup": Vector((0.5, -0.85, 0.1)),
}


def render_views(out_dir, prefix, knee_focus):
    leg = leg_mesh.leg_object()
    if leg is None:
        return []
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_WORKBENCH"
    scene.display.shading.light = "STUDIO"
    scene.display.shading.color_type = "OBJECT"
    scene.render.resolution_x = 800
    scene.render.resolution_y = 800
    leg.color = (0.75, 0.75, 0.75, 1.0)
    wire = leg.copy()
    wire.name = "ReviewWire"
    scene.collection.objects.link(wire)
    modifier = wire.modifiers.new("Wire", "WIREFRAME")
    modifier.thickness = 0.0015
    modifier.use_replace = True
    wire.color = (0.0, 0.0, 0.0, 1.0)
    camera_data = bpy.data.cameras.new("ReviewCamera")
    camera_data.type = "ORTHO"
    camera = bpy.data.objects.new("ReviewCamera", camera_data)
    scene.collection.objects.link(camera)
    scene.camera = camera
    zs = [vert.co.z for vert in leg.data.vertices]
    outputs = []
    for name, direction in VIEWS.items():
        if name == "knee_closeup":
            target = Vector(knee_focus)
            camera_data.ortho_scale = 0.3
        else:
            target = Vector((0.0, 0.0, (min(zs) + max(zs)) / 2))
            camera_data.ortho_scale = (max(zs) - min(zs)) * 1.25
        camera.location = target + direction.normalized() * 3.0
        camera.rotation_euler = (target - camera.location).to_track_quat("-Z", "Y").to_euler()
        path = out_dir / f"{prefix}_{name}.png"
        scene.render.filepath = str(path)
        bpy.ops.render.render(write_still=True)
        outputs.append(str(path))
    bpy.data.objects.remove(wire)
    bpy.data.objects.remove(camera)
    bpy.data.cameras.remove(camera_data)
    return outputs
