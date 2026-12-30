"""Export stage: glTF for the game, one file per profile.   blender -b --factory-startup --python stages/export.py -- <recipe>

With a [rig] table the UVs and materials go onto the rigged file, by object name; its meshes must be the same ones.
"""
import os
import sys

import bpy

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "lib"))
import blend as B
import common as C
import scene as S


def main(name):
    r = C.recipe(name)
    rig = r.get("rig")
    if rig:
        sets = S.open_model({**r, "model": rig["model"]})
        B.dress(r, sets, "painted")
        for s in r["sets"]:
            B.agree([bpy.data.objects[n] for n, t in sets.items() if t == s])
        keep = rig.get("clips")
        for a in list(bpy.data.actions):
            if keep and a.name not in keep:
                bpy.data.actions.remove(a)
        arm = next(o for o in bpy.data.objects if o.type == "ARMATURE" and any(m.type == "ARMATURE" and m.object == o for n in sets for m in bpy.data.objects[n].modifiers))
        arm.animation_data_create()
        for t in list(arm.animation_data.nla_tracks):
            arm.animation_data.nla_tracks.remove(t)
        missing = [k for k in keep or [] if k not in bpy.data.actions]
        assert not missing, f"clips not found: {missing}"
    else:
        bpy.ops.wm.open_mainfile(filepath=os.path.join(C.folder("out", name), name + ".blend"), load_ui=False)
        sets = {o.name: o.data.materials[0].name.rsplit("_", 2)[1] for o in bpy.data.objects if o.type == "MESH"}
        arm = None
    for o in bpy.data.objects:
        o.select_set(o.name in sets or o == arm)
    for p in ("painted", "unlit", "pbr"):
        for n, s in sets.items():
            bpy.data.objects[n].data.materials[0] = bpy.data.materials[f"{name}_{s}_{p}"]
        path = os.path.join(C.folder("out", name), f"{name}_{p}.glb")
        bpy.ops.export_scene.gltf(filepath=path, export_format="GLB", use_selection=True, export_tangents=p == "pbr", export_animations=bool(rig),
                                  export_animation_mode="ACTIONS", export_optimize_animation_size=True, export_def_bones=False, export_yup=True)
        print("EXPORT", os.path.basename(path), round(os.path.getsize(path) / 1e6, 1), "MB")


if __name__ == "__main__":
    main(sys.argv[sys.argv.index("--") + 1])
