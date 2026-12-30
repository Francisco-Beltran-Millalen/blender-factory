"""Fixed views under fixed lights, to compare one version with another.
    blender -b --factory-startup --python stages/render.py -- <recipe> [painted|unlit|pbr] [light:studio|front|back|dark] [shots...]
"""
import os
import sys

import bpy
from mathutils import Vector

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "lib"))
import common as C

SHOTS = {                                   # camera, target, lens, size: for a body 1.95 m tall
    "body": ((2.05, -3.75, 1.30), (0, -0.02, 0.97), 50, (800, 1200)),
    "back": ((-1.9, 3.9, 1.45), (0, 0.02, 0.97), 50, (800, 1200)),
    "torso": ((0.80, -1.60, 1.40), (0.02, -0.12, 1.15), 50, (900, 900)),
    "face": ((0.50, -0.95, 1.86), (0, -0.04, 1.76), 60, (900, 900)),
    "game": ((2.6, -6.4, 3.4), (0, 0, 0.95), 35, (480, 480)),
}
WARM, COLD = (1, 0.92, 0.82), (0.75, 0.85, 1)
LIGHTS = {                                  # world, then area lights: watts, place, size, colour
    "studio": (0.5, [(230, (-2.2, -2.6, 3.0), 2, (1, 1, 1)), (80, (3, -2, 1.6), 3, (1, 1, 1)), (160, (0.8, 3, 2.6), 1.5, (1, 1, 1))]),
    "front": (0.45, [(330, (0.4, -3.8, 2.6), 2, WARM)]),
    "back": (0.18, [(420, (-1.2, 3.2, 2.8), 1.2, WARM), (30, (2.5, -2.5, 1.2), 3, COLD)]),
    "dark": (0.06, [(45, (2.4, -1.8, 2.2), 0.6, (1, 0.55, 0.22)), (35, (-2.6, 1.6, 2.6), 1.5, (0.35, 0.5, 1))]),
}


def aim(o, at):
    o.rotation_euler = (Vector(at) - o.location).to_track_quat("-Z", "Y").to_euler()


def stage(light, k):
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.samples = 40
    sc.cycles.use_denoising = True
    sc.view_settings.view_transform = "Standard"
    w = bpy.data.worlds.new("grey")
    w.use_nodes = True
    b = next(n for n in w.node_tree.nodes if n.type == "BACKGROUND")
    b.inputs[0].default_value = (0.32, 0.32, 0.32, 1)
    b.inputs[1].default_value, lamps = LIGHTS[light]
    sc.world = w
    bpy.ops.mesh.primitive_plane_add(size=60)
    m = bpy.data.materials.new("floor")
    m.use_nodes = True
    p = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    p.inputs["Base Color"].default_value = (0.25, 0.25, 0.25, 1)
    p.inputs["Roughness"].default_value = 0.9
    bpy.context.object.data.materials.append(m)
    for watts, at, size, colour in lamps:
        d = bpy.data.lights.new("lamp", "AREA")
        d.energy, d.size, d.color = watts * k * k, size * k, colour
        o = bpy.data.objects.new("lamp", d)
        sc.collection.objects.link(o)
        o.location = Vector(at) * k
        aim(o, (0, 0, k))
    cam = bpy.data.objects.new("camera", bpy.data.cameras.new("camera"))
    sc.collection.objects.link(cam)
    sc.camera = cam
    return cam


def steps(a):
    """The model after every step of the method, by its picture alone."""
    name = a[0]
    r = C.recipe(name)
    work = C.work(name, "steps")
    bpy.ops.wm.open_mainfile(filepath=os.path.join(C.folder("out", name), name + ".blend"), load_ui=False)
    k = r.get("view_scale", 1.0)
    cam = stage("studio", k)
    sc = bpy.context.scene
    sc.cycles.samples = 8
    texs = {}
    for s in r["sets"]:
        m = bpy.data.materials[f"{name}_{s}_unlit"]
        texs[s] = next(n for n in m.node_tree.nodes if n.type == "TEX_IMAGE")
    for o in bpy.data.objects:
        if o.type == "MESH" and o.data.materials[0].name.startswith(name):
            o.data.materials[0] = bpy.data.materials[o.data.materials[0].name.rsplit("_", 1)[0] + "_unlit"]
    first = next(iter(texs))
    names = sorted(f.removeprefix(f"{name}_{first}_")[:-4] for f in os.listdir(work) if f.startswith(f"{name}_{first}_"))
    shots = {**SHOTS, **{q: (v["from"], v["at"], v.get("lens", 50), v.get("size", (900, 900))) for q, v in r.get("shots", {}).items()}}
    for n in names:
        for s, t in texs.items():
            t.image = bpy.data.images.load(os.path.join(work, f"{name}_{s}_{n}.png"))
        for shot in ("body", "face"):
            at, to, lens, _ = shots[shot]
            f = 1 if shot in r.get("shots", {}) else k
            cam.location, cam.data.lens = Vector(at) * f, lens
            aim(cam, Vector(to) * f)
            sc.render.resolution_x, sc.render.resolution_y = (300, 450) if shot == "body" else (300, 300)
            sc.render.filepath = os.path.join(work, f"view_{n}_{shot}.png")
            bpy.ops.render.render(write_still=True)
    print("RENDER steps", len(names))


def main(a):
    name = a[0]
    r = C.recipe(name)
    profile = next((x for x in a if x in ("painted", "unlit", "pbr")), r.get("profile", "painted"))
    light = next((x for x in a[1:] if x.startswith("light:")), "light:studio").removeprefix("light:")
    shots = {**SHOTS, **{k: (v["from"], v["at"], v.get("lens", 50), v.get("size", (900, 900))) for k, v in r.get("shots", {}).items()}}
    want = [x for x in a[1:] if x in shots] or ["body", "torso", "face"]
    bpy.ops.wm.open_mainfile(filepath=os.path.join(C.folder("out", name), name + ".blend"), load_ui=False)
    for o in bpy.data.objects:
        if o.type == "MESH":
            s = o.data.materials[0].name.rsplit("_", 1)[0]
            o.data.materials[0] = bpy.data.materials[f"{s}_{profile}"]
    k = r.get("view_scale", 1.0)
    cam = stage(light, k)
    sc = bpy.context.scene
    for s in want:
        at, to, lens, size = shots[s]
        f = 1 if s in r.get("shots", {}) else k
        cam.location, cam.data.lens = Vector(at) * f, lens
        aim(cam, Vector(to) * f)
        sc.render.resolution_x, sc.render.resolution_y = size
        sc.render.filepath = C.work(name, "renders", f"{name}_{s}_{profile}_{light}.png")
        bpy.ops.render.render(write_still=True)
        print("RENDER", os.path.basename(sc.render.filepath))


if __name__ == "__main__":
    args = sys.argv[sys.argv.index("--") + 1:]
    (steps if "steps" in args else main)(args)
