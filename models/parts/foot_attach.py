"""Puts a foot of parts/foot.json on a character whose leg ends in a ring of 12, and welds it to the leg. Rules P12 to P14.

    blender -b --factory-startup --python-exit-code 1 --python parts/foot_attach.py -- <character> <level> <out.blend> [male|female]

The foot is the man's, the default, or the woman's, made from it by foot.woman() (rule P22).

Length, turn and place come from the foot that it replaces; the width follows the ring of the leg. It never writes over a file.
"""
import json
import os
import sys
import tomllib

import bpy
import numpy as np
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from foot import BONE_Z, woman

BONE = .016                     # how much further than in a person the ankle bones stand out, over the length of the foot [p]
TOES = 1.25                     # toes thicker than in a person, only upwards [p]


def accents(p, plan):
    """What a low-poly foot has to say louder than a real one."""
    p, port = p.copy(), len(plan["port"])
    # the ring at the height of the ankle bones carries them; a dense foot has a shin ring above it
    ring = min((range(k * port, (k + 1) * port) for k in (1, 2)), key=lambda r: abs(p[r, 2].mean() - BONE_Z))
    out, in_ = max(ring, key=lambda i: p[i, 0] - .5 * abs(p[i, 1] - .17)), min(ring, key=lambda i: p[i, 0] + .5 * abs(p[i, 1] - .23))
    p[out] += (BONE, 0, -.012)
    p[in_] += (-BONE, 0, .008)
    tips = p[:, 1] > .80
    p[tips, 2] = p[tips, 2] * TOES
    return p


def main():
    name, level, out, *sex = sys.argv[sys.argv.index("--") + 1:]
    if sex not in ([], ["male"], ["female"]):
        sys.exit("the last word is male or female")
    if os.path.exists(out):
        sys.exit(f"{out} exists")
    who = tomllib.load(open(os.path.join(HERE, "characters.toml"), "rb"))[name]
    if who["by"] != "objects":
        sys.exit(f"{name} is one single mesh: not supported yet")
    plan = json.load(open(os.path.join(HERE, "foot.json")))[level]
    if sex == ["female"]:
        plan["points"] = woman(np.array(plan["points"]))
    bpy.ops.wm.open_mainfile(filepath=os.path.join(HERE, "..", who["file"]))
    foot, leg = (bpy.data.objects[who["prefix"] + who[p][0]] for p in ("foot", "leg"))
    where = lambda ob: np.array([ob.matrix_world @ v.co for v in ob.data.vertices])
    old, above = where(foot), where(leg)
    shared = above[np.linalg.norm(above[:, None] - old[None], axis=2).min(1) < 2e-5]
    if len(shared) != 12:
        sys.exit(f"the leg shares {len(shared)} points with the foot, not 12")
    # direction of the old foot, from the middle of the ankle to the middle of the toes
    middle = shared.mean(0)
    toes = old[old[:, 1] < old[:, 1].min() + .2 * np.ptp(old[:, 1])].mean(0)
    ahead = (toes - middle)[:2] / np.linalg.norm((toes - middle)[:2])
    aside = np.array([-ahead[1], ahead[0]])
    aside = aside if aside[0] > 0 else -aside
    length = np.ptp(old[:, :2] @ ahead)
    p, port = accents(np.array(plan["points"]), plan), plan["port"]
    ring = np.ptp(shared[:, :2] @ aside) / length / np.ptp(p[port][:, 0])
    p = p * (ring ** .5, 1, (middle[2] - old[:, 2].min()) / length / p[port][:, 2].mean())
    p -= (*p[port][:, :2].mean(0), 0)
    new = np.c_[(middle[:2] + length * (p[:, :1] * aside + p[:, 1:2] * ahead)), old[:, 2].min() + length * p[:, 2]]
    # each point of the ring goes to a point of the leg, in order; what hangs from it follows, less and less down to the instep
    turn = lambda q: q[np.argsort(np.arctan2(*(q - q.mean(0))[:, :2].T))]
    order = np.array(port)[np.argsort(np.arctan2(*(new[port] - new[port].mean(0))[:, :2].T))]
    goal = min((np.roll(turn(shared), k, 0) for k in range(12)), key=lambda q: np.linalg.norm(new[order] - q))
    move, top = goal - new[order], middle[2]
    rest = new.copy()
    fade = ((rest[:, 2] - old[:, 2].min()) / (top - old[:, 2].min()) - .5).clip(0, .5) * 2
    near = np.linalg.norm(rest[:, None, :2] - rest[order][None, :, :2], axis=2)
    pull = 1 / (near + .02 * length) ** 3
    new = rest + (pull @ move / pull.sum(1, keepdims=True)) * fade[:, None]
    new[order] = goal
    old_mesh = foot.data
    mesh = bpy.data.meshes.new(old_mesh.name)
    mesh.from_pydata([tuple(foot.matrix_world.inverted() @ Vector(q)) for q in new], [], plan["faces"])
    if mesh.polygons[0].normal.length and sum(f.area * f.normal.dot(f.center - Vector(new.mean(0))) for f in mesh.polygons) < 0:
        mesh.flip_normals()
    for m in old_mesh.materials:
        mesh.materials.append(m)
    for f in mesh.polygons:
        f.use_smooth = old_mesh.polygons[0].use_smooth
    before = sum(len(f.vertices) - 2 for f in old_mesh.polygons)
    print("ATTACH lost with the old mesh:", [g.name for g in foot.vertex_groups], [u.name for u in old_mesh.uv_layers], [a.name for a in old_mesh.attributes if not a.is_internal and a.name not in ("position", "sharp_face", "material_index")])
    foot.data = mesh
    bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(out), compress=True)
    print(f"ATTACH {name} {level}: {before} -> {sum(len(f.vertices) - 2 for f in mesh.polygons)} triangles, length {length:.3f} m, width x {ring ** .5:.2f}, ring moved {1000 * np.linalg.norm(move, axis=1).max():.0f} mm")


if __name__ == "__main__":
    main()
