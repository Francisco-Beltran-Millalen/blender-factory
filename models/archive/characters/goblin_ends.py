"""Takes the goblin's hand and foot, the approved ones, for models that are not made from the goblin:
    blender -b --factory-startup --python races/goblin_ends.py        writes races/goblin_ends.json"""
import json
import os

import bpy
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
bpy.ops.wm.open_mainfile(filepath=os.path.join(HERE, "../goblin/versions/goblin_base_2026-12-24.blend"))
me = bpy.data.objects["Goblin"].data
P = np.array([v.co for v in me.vertices])
F = [list(p.vertices) for p in me.polygons]
bones = json.load(open(os.path.join(HERE, "goblin_bones.json")))
wrist, elbow = np.array(bones["LeftHand"][0]), np.array(bones["LeftLowerArm"][0])
axis = (wrist - elbow) / np.linalg.norm(wrist - elbow)


def edge(faces):
    ahead = {(a, b) for f in faces for a, b in zip(f, f[1:] + f[:1])}
    after = {a: b for a, b in ahead if (b, a) not in ahead}
    ring = [min(after)]
    while after[ring[-1]] != ring[0]:
        ring.append(after[ring[-1]])
    assert len(ring) == len(after) == 8, "one open ring of eight"
    return ring


out = {}
for name, inside in (("hand", lambda c: c[0] > 0.17 and c[2] > 0.45 and (c - wrist) @ axis > 0), ("foot", lambda c: c[0] > 0 and c[2] < 0.1)):
    faces = [f for f in F if inside(P[f].mean(0))]
    ring, used = edge(faces), sorted({i for f in faces for i in f})
    at = {i: n for n, i in enumerate(used)}
    out[name] = dict(points=P[used].round(5).tolist(), faces=[[at[i] for i in f] for f in faces], ring=[at[i] for i in ring])
out["hand"]["axis"] = axis.round(5).tolist()
json.dump(out, open(os.path.join(HERE, "goblin_ends.json"), "w"))
print("ENDS", {k: (len(v["points"]), len(v["faces"])) for k, v in out.items()})
