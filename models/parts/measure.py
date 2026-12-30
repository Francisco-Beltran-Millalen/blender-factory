"""Reads one character and measures each part. Started by parts.py; it never saves the file.

    blender -b --factory-startup --python-exit-code 1 --python parts/measure.py -- <character> <out.json> [part <folder for the pictures>]
"""
import hashlib
import json
import os
import sys
import tomllib

import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from bend import bend

GROUPS = {"torso": ["Hips", "Spine", "Chest", "LeftShoulder", "RightShoulder"], "arm": ["LeftUpperArm", "LeftLowerArm"], "hand": ["LeftHand"],
          "leg": ["LeftUpperLeg", "LeftLowerLeg"], "foot": ["LeftFoot", "LeftToes"], "head": ["Head", "Neck"]}
FOLDS = {"arm": (0, -1, 0), "leg": (0, 1, 0)}      # an elbow folds forwards, a knee backwards


def table(name):
    with open(os.path.join(HERE, name + ".toml"), "rb") as fh:
        return tomllib.load(fh)


class Soup:
    """The left half of the skin as one mesh, joined by distance, and which part each face belongs to."""

    def __init__(self):
        self.points, self.index, self.faces, self.part, self.place = [], {}, [], [], []

    def add(self, ob, part_of):
        ids = []
        for v in ob.data.vertices:
            c = ob.matrix_world @ v.co
            key = tuple(round(a / 2e-5) for a in c)
            if key not in self.index:
                self.index[key] = len(self.points)
                self.points.append(tuple(c))
            ids.append(self.index[key])
        for p in ob.data.polygons:
            self.faces.append([ids[i] for i in p.vertices])
            self.part.append(part_of(p))
            self.place.append((ob.name, p.index))


def by_group(ob):
    owner = {g.index: part for part, names in GROUPS.items() for g in ob.vertex_groups if g.name in names}
    loose = {g.index: ("arm" if "Shoulder" in g.name or "Armpit" in g.name or "Arm" in g.name or "Elbow" in g.name else "leg" if any(k in g.name for k in ("Hip", "Leg", "Knee", "Butt")) else "torso")
             for g in ob.vertex_groups if g.index not in owner}

    def of(p):
        sums = {}
        for i in p.vertices:
            for g in ob.data.vertices[i].groups:
                part = owner.get(g.group) or loose[g.group]
                sums[part] = sums.get(part, 0) + g.weight
        return max(sums, key=sums.get) if sums else "torso"
    return of


def by_bone(ob, bones):
    def far(c, a, b):
        a, b = Vector(a), Vector(b)
        t = min(1, max(0, (c - a).dot(b - a) / (b - a).length_squared))
        return (a + (b - a) * t - c).length

    def of(p):
        c = ob.matrix_world @ p.center
        return min(bones, key=lambda part: min(far(c, a, b) for a, b in zip(bones[part], bones[part][1:])))
    return of


def gather(who):
    soup, objects = Soup(), {}
    if who["by"] == "objects":
        for part in ("torso", "arm", "leg", "foot", "head"):
            objects[part] = [who["prefix"] + n for n in who[part]]
            for n in objects[part]:
                soup.add(bpy.data.objects[n], lambda p, part=part: part)
    else:
        ob = bpy.data.objects[who["skin"]]
        soup.add(ob, by_group(ob) if who["by"] == "groups" else by_bone(ob, who["bones"]))
    for part, names in who.get("extra", {}).items():
        objects[part] = [who.get("prefix", "") + n for n in names]
    return soup, objects


def islands(faces):
    """A number per face: faces joined by points share it. A brow or a tooth pushed into the skin is another island, and crosses it on purpose."""
    parent = {}

    def root(i):
        while parent.setdefault(i, i) != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i
    for f in faces:
        for i in f[1:]:
            parent[root(f[0])] = root(i)
    return [root(f[0]) for f in faces]


def stamp(points, faces):
    """Changes when a point or a face of the part changes; not when Blender renumbers them."""
    rows = sorted(sorted(tuple(int(round(c * 1e4)) for c in points[i]) for i in f) for f in faces)
    return hashlib.sha256(json.dumps(rows).encode()).hexdigest()[:16]


def shape(points, faces):
    """Counts of one set of faces, and which ones are wrong."""
    count = {3: 0, 4: 0}
    folded, flat = [], []
    for k, f in enumerate(faces):
        count[len(f)] = count.get(len(f), 0) + 1
        p = [Vector(points[i]) for i in f]
        n = sum(((p[i] - p[0]).cross(p[i + 1] - p[0]) for i in range(1, len(p) - 1)), Vector())
        if n.length < 2e-8:
            flat.append(k)
        elif len(p) == 4 and min((p[i] - p[i - 1]).cross(p[(i + 1) % 4] - p[i]).dot(n) for i in range(4)) < 0:
            folded.append(k)
    return {"triangles": sum((len(f) - 2) for f in faces), "quads": count[4], "tris": count[3], "ngons": sum(v for k, v in count.items() if k > 4), "folded": folded, "flat": flat}


def measure(name):
    who, limits = table("characters")[name], table("parts")["limits"]
    bpy.ops.wm.open_mainfile(filepath=os.path.join(os.path.dirname(HERE), who["file"]))
    soup, objects = gather(who)
    out, points = {}, np.array(soup.points)
    edges = {}
    for k, f in enumerate(soup.faces):
        for a, b in zip(f, f[1:] + f[:1]):
            edges.setdefault((min(a, b), max(a, b)), []).append(k)
    crossed, island = {}, islands(soup.faces)
    tree = BVHTree.FromPolygons(soup.points, soup.faces)
    for a, b in tree.overlap(tree):
        if a < b and island[a] == island[b] and not set(soup.faces[a]) & set(soup.faces[b]):
            for part in {soup.part[a], soup.part[b]}:
                crossed.setdefault(part, []).append([soup.place[a], soup.place[b]])
    for part in sorted(set(soup.part)):
        mine = [k for k, q in enumerate(soup.part) if q == part]
        s = shape(soup.points, [soup.faces[k] for k in mine])
        places = lambda ks: [soup.place[mine[k]] for k in ks]
        s.update(folded=places(s["folded"]), flat=places(s["flat"]), crossed=crossed.get(part, []), over_shared=sum(1 for ks in edges.values() if len(ks) > 2 and part in {soup.part[k] for k in ks}),
                 stamp=stamp(soup.points, [soup.faces[k] for k in mine]))
        if part in who["hinges"]:
            faces = [np.array(f) for f, q in zip(soup.faces, soup.part) if q == part]
            s["bend"] = bend(points, faces, *who["hinges"][part], FOLDS[part])
        out[part] = s
    for part, names in objects.items():
        if part in out:
            continue
        extra = Soup()
        for n in names:
            extra.add(bpy.data.objects[n], lambda p: part)
        s = shape(extra.points, extra.faces)
        s.update(folded=[extra.place[k] for k in s["folded"]], flat=[extra.place[k] for k in s["flat"]], crossed=[], over_shared=0, stamp=stamp(extra.points, extra.faces))
        out[part] = s
    for part, s in out.items():
        s["errors"], s["warnings"] = judge(s, limits)
    return out, soup, objects


def judge(s, limits):
    """Errors stop an approval. Warnings are told and the user decides."""
    errors = [text for bad, text in ((s["over_shared"], f"{s['over_shared']} edges with more than two faces"), (s["flat"], f"{len(s['flat'])} faces with no area"),
                                     (s["crossed"], f"{len(s['crossed'])} pairs of faces cross")) if bad]
    warnings = [text for bad, text in ((s["folded"], f"{len(s['folded'])} folded quads"), (s["ngons"], f"{s['ngons']} faces with more than four sides")) if bad]
    if "bend" in s:
        b = s["bend"]
        if b["volume"] < limits["volume"]:
            warnings.append(f"bent 90° keeps {b['volume']:.0%} of its section, below {limits['volume']:.0%}")
        if b["outer"] < limits["outer"] or b["inner"] < limits["inner"]:
            warnings.append(f"{b['outer']} loops outside and {b['inner']} inside the joint; {limits['outer']} and {limits['inner']} are needed")
    return errors, warnings


def pictures(who, soup, objects, part, folder):
    """Four views of the part with its edges, in front of nothing else, and a fifth one bent 90° when it has a hinge."""
    bent = None
    if part in who["hinges"]:
        faces = [np.array(f) for f, q in zip(soup.faces, soup.part) if q == part]
        bent = bend(np.array(soup.points), faces, *who["hinges"][part], FOLDS[part], shape=True)[1]
    if part in soup.part:
        faces = [f for f, q in zip(soup.faces, soup.part) if q == part]
        points = soup.points
    else:
        extra = Soup()
        for n in objects[part]:
            extra.add(bpy.data.objects[n], lambda p: part)
        faces, points = extra.faces, extra.points
    used = sorted({i for f in faces for i in f})
    new = {i: k for k, i in enumerate(used)}
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    me = bpy.data.meshes.new(part)
    me.from_pydata([points[i] for i in used], [], [[new[i] for i in f] for f in faces])
    skin = bpy.data.objects.new(part, me)
    wire = bpy.data.objects.new("wire", me.copy())
    size = max(skin.dimensions)
    c = np.array([points[i] for i in used])
    low, high = c.min(0), c.max(0)
    centre, size = Vector((low + high) / 2), float((high - low).max())
    m = wire.modifiers.new("w", "WIREFRAME")
    m.thickness, m.use_replace, m.use_even_offset = size * .004, True, False
    skin.color, wire.color = (.72, .70, .67, 1), (.05, .05, .05, 1)
    for o in (skin, wire):
        scene.collection.objects.link(o)
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    scene.collection.objects.link(cam)
    scene.camera, cam.data.type, cam.data.ortho_scale = cam, "ORTHO", size * 1.12
    scene.render.engine = "BLENDER_WORKBENCH"
    scene.render.resolution_x = scene.render.resolution_y = 640
    scene.display.shading.light, scene.display.shading.color_type = "STUDIO", "OBJECT"
    scene.display.shading.show_cavity = False
    scene.render.film_transparent = False
    scene.world = bpy.data.worlds.new("w")
    for view, d in (("front", (0, -1, 0)), ("quarter", (.75, -1, .25)), ("side", (1, 0, 0)), ("back", (0, 1, 0)), ("bent", (1, 0, 0))):
        if view == "bent":
            if bent is None:
                break
            for o in (skin, wire):
                for v, i in zip(o.data.vertices, used):
                    v.co = bent[i]
        d = Vector(d).normalized()
        cam.location = centre + d * size * 4
        cam.rotation_euler = d.to_track_quat("Z", "Y").to_euler()
        scene.render.filepath = os.path.join(folder, view + ".png")
        bpy.ops.render.render(write_still=True)


def main():
    name, path, *more = sys.argv[sys.argv.index("--") + 1:]
    out, soup, objects = measure(name)
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(out, fh)
    if more:
        pictures(table("characters")[name], soup, objects, *more)


main()
