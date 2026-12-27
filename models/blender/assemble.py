import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "blender"))

import bpy

import render
from factory.pipeline import steps_for


def final_blend(name):
    case = json.loads((ROOT / "cases" / f"{name}.json").read_text())
    last = steps_for(case)[-1]
    return ROOT / "work" / name / "steps" / f"{last['id']}_{last['name']}.blend", case.get("object", "Leg.L")


def main():
    argv = sys.argv[sys.argv.index("--") + 1 :]
    out_dir = Path(argv[0])
    names = argv[1:]
    bpy.ops.wm.read_factory_settings(use_empty=True)
    objects = []
    for name in names:
        path, object_name = final_blend(name)
        with bpy.data.libraries.load(str(path), link=False) as (source, target):
            target.objects = [object_name]
        for obj in target.objects:
            bpy.context.scene.collection.objects.link(obj)
            objects.append(obj)
    bpy.ops.wm.save_as_mainfile(filepath=str(out_dir / "generic-body.blend"))
    merged = bpy.data.meshes.new("Preview")
    preview = bpy.data.objects.new("Preview", merged)
    bpy.context.scene.collection.objects.link(preview)
    depsgraph = bpy.context.evaluated_depsgraph_get()
    verts = []
    faces = []
    for obj in objects:
        evaluated = obj.evaluated_get(depsgraph).to_mesh()
        offset = len(verts)
        verts.extend(obj.matrix_world @ vert.co for vert in evaluated.vertices)
        faces.extend([index + offset for index in poly.vertices] for poly in evaluated.polygons)
        obj.evaluated_get(depsgraph).to_mesh_clear()
    merged.from_pydata(verts, [], faces)
    for obj in objects:
        obj.hide_render = True
    renders = out_dir / "renders"
    renders.mkdir(exist_ok=True)
    top = max(vert.z for vert in verts)
    render.render_views(renders, "body", preview, (0.0, 0.0, top * 0.75), 0.6)
    triangles = sum(len(face) - 2 for face in faces)
    (out_dir / "summary.json").write_text(json.dumps({"parts": names, "triangles_with_mirror": triangles, "vertices_with_mirror": len(verts)}, indent=1))


main()
