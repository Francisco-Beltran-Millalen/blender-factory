"""Brings the loops of a knee or elbow closer to its joint, sliding their points along their own edges. No point is added. Rule P4.

    blender -b --factory-startup --python-exit-code 1 --python parts/hinge.py -- <character> <arm|leg> <slide 0 to 0.6> <out.blend>

It needs the merged hinge of body.md B12: two points of six edges, one on each side of the limb. It never writes over a file.
"""
import os
import sys

import bpy
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
source = open(os.path.join(HERE, "measure.py"), encoding="utf-8").read().replace("\nmain()\n", "\n")
exec(compile(source, "measure.py", "exec"))


def path(near, start, end, avoid):
    """Shortest way between two points along the edges, without the poles."""
    came, line = {start: None, **{p: None for p in avoid}}, [start]
    for i in line:
        if i == end:
            break
        for j in near[i]:
            if j not in came:
                came[j] = i
                line.append(j)
    way = [end]
    while came[way[-1]] is not None:
        way.append(came[way[-1]])
    return way


def loop(ob, joint, reach):
    """The points of the middle loop: from pole to pole, in front and behind, through the points of three edges across the face from each pole."""
    near = {v.index: set() for v in ob.data.vertices}
    for e in ob.data.edges:
        a, b = e.vertices
        near[a].add(b)
        near[b].add(a)
    far = {v.index: (ob.matrix_world @ v.co - joint).length for v in ob.data.vertices}
    poles = sorted((i for i in near if len(near[i]) == 6 and far[i] < reach), key=far.get)[:2]
    if len(poles) < 2:
        sys.exit("no merged hinge at the joint: it needs body.md B12 first")
    beside = [sorted((j for j in near if len(near[j]) == 3 and near[j] & near[p]), key=lambda j: (ob.data.vertices[j].co - ob.data.vertices[p].co).length)[:2] for p in poles]
    if min(map(len, beside)) < 2:
        sys.exit("the poles do not have a point of three edges on each side")
    a, (c, d) = beside[0][0], beside[1]
    first = min((path(near, a, x, poles) for x in (c, d)), key=len)
    second = path(near, beside[0][1], d if first[0] == c else c, poles)
    return set(poles) | set(first) | set(second), near


def main_hinge():
    name, part, slide, out = sys.argv[sys.argv.index("--") + 1:]
    if os.path.exists(out):
        sys.exit(f"{out} exists")
    who = table("characters")[name]
    before, *_ = measure(name)
    upper, joint, lower = (Vector(p) for p in who["hinges"][part])
    ob = bpy.data.objects[who["prefix"] + who[part][0] if who["by"] == "objects" else who["skin"]]
    middle, near = loop(ob, joint, (upper - joint).length * .5)
    me, moved = ob.data, {}
    for i in {j for m in middle for j in near[m]} - middle:
        ends = [me.vertices[m].co for m in near[i] & middle]
        moved[i] = me.vertices[i].co.lerp(sum(ends, Vector()) / len(ends), float(slide))
    for i, c in moved.items():
        me.vertices[i].co = c
    bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(out), compress=True)
    who["file"] = os.path.abspath(out)
    old = table("characters")
    old[name] = who
    globals()["table"] = lambda n, t=table: old if n == "characters" else t(n)
    after, *_ = measure(name)
    print("HINGE", name, part, slide, "middle", len(middle), "moved", len(moved), "|", before[part]["bend"], "->", after[part]["bend"], "| errors", after[part]["errors"], "folded", len(before[part]["folded"]), len(after[part]["folded"]))


main_hinge()
