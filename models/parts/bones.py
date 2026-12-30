"""Bones under the skin of ankle and wrist: the nearest point slides over the bone and stands out. It adds no triangles. Rule P9.

    blender -b --factory-startup --python-exit-code 1 --python parts/bones.py -- <character> <strength, 1 = bone of a person> <out.blend>

Places come from the skeleton of Blender Studio's Human Base Meshes (CC0), as parts of the height H and measured from the hinges:
    outer ankle   the tip of the fibula: 0.044 H, towards the back
    inner ankle   the tibia: 0.053 H, higher and 0.012 H further forward than the outer one
    wrist         the head of the ulna: on the back of the hand, little-finger side, 0.012 H above the wrist
It never writes over a file.
"""
import os
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
exec(compile(open(os.path.join(HERE, "measure.py"), encoding="utf-8").read().replace("\nmain()\n", "\n"), "measure.py", "exec"))

OUT = .0035                             # how far the bone stands out, over H [p]
REACH = {"ankle": .03, "wrist": .012}     # how far away a point may be to slide there, over H [p]


def bump(objects, start, direction, height, strength, reach):
    """Finds where a ray from inside the limb leaves the skin, and brings the nearest point there. Parts that share the point keep sharing it."""
    direction, best = direction.normalized(), None
    for ob in objects:
        bm = bmesh.new()
        bm.from_mesh(ob.data)
        bm.transform(ob.matrix_world)
        hit = BVHTree.FromBMesh(bm).ray_cast(start, direction)
        if hit[0] is not None and (best is None or hit[3] < best[1]):
            best = hit[0], hit[3], hit[1] if hit[1].dot(direction) > 0 else -hit[1]
        bm.free()
    if best is None:
        sys.exit("no skin over the bone")
    hit, _, normal = best
    world = lambda ob, v: ob.matrix_world @ v.co
    ob, v = min(((ob, v) for ob in objects for v in ob.data.vertices), key=lambda x: (world(*x) - hit).length)
    old = world(ob, v)
    if (old - hit).length > reach * height:
        print(f"BONES {ob.name}: left as it was, the nearest point is {(old - hit).length * 1000:.0f} mm from the bone; it needs a loop there")
        return None
    # half way over the skin, so that the neighbouring faces keep their shape; the rest of the way straight out
    new = old.lerp(hit, .5) + normal * OUT * height * strength
    for other in objects:
        for w in other.data.vertices:
            if (world(other, w) - old).length < 2e-5:
                w.co = other.matrix_world.inverted() @ new
    return new


def main_bones():
    name, strength, out = sys.argv[sys.argv.index("--") + 1:]
    if os.path.exists(out):
        sys.exit(f"{out} exists")
    who = table("characters")[name]
    before, soup, _ = measure(name)
    height = max(p[2] for p in soup.points)
    ankle, wrist = Vector(who["hinges"]["leg"][2]), Vector(who["hinges"]["arm"][2])
    along = (Vector(who["hinges"]["arm"][1]) - wrist).normalized()
    pick = lambda *parts: [bpy.data.objects[who["prefix"] + who[p][0]] for p in parts] if who["by"] == "objects" else [bpy.data.objects[who["skin"]]]
    points = np.array(soup.points)
    # the hinge is where the bones turn; the ray has to start in the middle of the flesh
    ring = points[(np.linalg.norm(points - np.array(wrist), axis=1) < .05 * height) & (abs((points - np.array(wrist)) @ np.array(along)) < .012 * height)]
    wrist = Vector((ring.min(0) + ring.max(0)) / 2)
    # the shin where it meets the foot gives the middle of the ankle
    near = points[(abs(points[:, 2] - .065 * height) < .012 * height) & (points[:, 0] > .02)]
    middle = Vector(((near[:, 0].min() + near[:, 0].max()) / 2, (near[:, 1].min() + near[:, 1].max()) / 2, 0))
    # the foot points outwards: its own side directions
    foot = points[(points[:, 2] < .03 * height)]
    ahead = Vector((*(foot[foot[:, 1] < np.percentile(foot[:, 1], 15)].mean(0) - foot[foot[:, 1] > np.percentile(foot[:, 1], 85)].mean(0))[:2], 0)).normalized()
    outwards = Vector((-ahead.y, ahead.x, 0))
    spots = {}
    for part, spot, z, forward, d in (("foot", "outer ankle", .044, -.002, outwards), ("foot", "inner ankle", .053, .010, -outwards)):
        spots[spot] = bump(pick(part, "leg"), middle + Vector((0, 0, z * height)) + ahead * forward * height, d, height, float(strength), REACH["ankle"])
    spots["wrist"] = bump(pick("arm"), wrist + along * .012 * height, Vector((1, .8, 0)) - along * Vector((1, .8, 0)).dot(along), height, float(strength), REACH["wrist"])
    spots = {k: p for k, p in spots.items() if p}
    bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(out), compress=True)
    who["file"] = os.path.abspath(out)
    all_ = table("characters")
    all_[name] = who
    globals()["table"] = lambda n, t=table: all_ if n == "characters" else t(n)
    after, *_ = measure(name)
    for part in after:
        a, b = before[part], after[part]
        if a["stamp"] != b["stamp"]:
            print("BONES", name, part, a["triangles"], "->", b["triangles"], "triangles, errors", b["errors"], "folded", len(a["folded"]), "->", len(b["folded"]))
    print("BONES", {k: [round(c, 3) for c in p] for k, p in spots.items()}, "z over H", {k: round(p.z / height, 3) for k, p in spots.items()})


main_bones()
