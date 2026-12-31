"""Head study: one closed clay head to sculpt, the low-poly head beside it, the sheet around.

blender -b --factory-startup --python races/tiefling_head_study.py -- parts.blend out.blend [voxel_mm]
"""

import math
import sys
from pathlib import Path

import bmesh
import bpy
from mathutils import Vector

SOURCE, OUT = sys.argv[sys.argv.index("--") + 1:][:2]
EXTRA = sys.argv[sys.argv.index("--") + 3:]
VOXEL = float(EXTRA[0]) / 1000 if EXTRA else 0.004
SHEET = Path(__file__).resolve().parent / "references" / "tiefling-turnaround.png"
CUT = 1.47
SMOOTH = 6
SOCKET = 0.016
BESIDE = Vector((-0.42, 0, 0))
CROPS = {"RefPrimerPlano": (1252, 10, 1534, 422), "RefPerfil": (1278, 432, 1506, 848)}


def applied(name):
    """Bmesh of an object with its mirror, in world space."""
    obj = bpy.data.objects[name]
    evaluated = obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
    bm = bmesh.new()
    bm.from_mesh(evaluated.to_mesh())
    bm.transform(obj.matrix_world)
    return bm


def new_object(name, bm, materials=()):
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    for material in materials:
        mesh.materials.append(material)
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    return obj


def join(names):
    whole = bmesh.new()
    for name in names:
        mesh = bpy.data.meshes.new("tmp")
        applied(name).to_mesh(mesh)
        whole.from_mesh(mesh)
    bmesh.ops.remove_doubles(whole, verts=whole.verts, dist=0.0006)
    return whole


def loops(bm):
    """Boundary edges grouped by connection."""
    left = {e for e in bm.edges if e.is_boundary}
    groups = []
    while left:
        group, front = set(), [left.pop()]
        while front:
            edge = front.pop()
            group.add(edge)
            for vert in edge.verts:
                for other in vert.link_edges:
                    if other in left:
                        left.discard(other)
                        front.append(other)
        groups.append(group)
    return groups


for obj in list(bpy.data.objects):
    bpy.data.objects.remove(obj)
with bpy.data.libraries.load(SOURCE) as (src, dst):
    dst.objects = src.objects
for obj in dst.objects:
    bpy.context.scene.collection.objects.link(obj)
bpy.context.view_layer.update()

bm = join(["TieflingFace", "TieflingMask", "TieflingTorso", "TieflingBust"])
bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], dist=1e-6,
                       plane_co=(0, 0, CUT), plane_no=(0, 0, -1), clear_outer=True)
for group in loops(bm):
    verts = {v for e in group for v in e.verts}
    centre = sum((v.co for v in verts), Vector()) / len(verts)
    print("hole", len(group), [round(c * 1000) for c in centre])
    if 1.56 < centre.z < 1.62 and abs(centre.x) > 0.02:
        made = bmesh.ops.extrude_edge_only(bm, edges=list(group))["geom"]
        for vert in (g for g in made if isinstance(g, bmesh.types.BMVert)):
            vert.co.y += SOCKET
        group = {g for g in made if isinstance(g, bmesh.types.BMEdge) and g.is_boundary}
    bmesh.ops.holes_fill(bm, edges=list(group), sides=0)
bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 4])
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
print("open edges", sum(not e.is_manifold for e in bm.edges))

clay = bpy.data.materials.new("Clay")
clay.diffuse_color = (0.62, 0.27, 0.19, 1)
head = new_object("Cabeza", bm, [clay])
bpy.context.view_layer.objects.active = head
head.select_set(True)
head.data.remesh_voxel_size = VOXEL
head.data.use_remesh_preserve_volume = True
head.data.use_mirror_x = True
bpy.ops.object.voxel_remesh()
clean = bmesh.new()
clean.from_mesh(head.data)
for _ in range(SMOOTH):
    inner = [v for v in clean.verts if v.co.z > CUT + 0.01]
    bmesh.ops.smooth_vert(clean, verts=inner, factor=0.5, use_axis_x=True, use_axis_y=True, use_axis_z=True)
bmesh.ops.symmetrize(clean, input=clean.verts[:] + clean.edges[:] + clean.faces[:],
                     direction="X", dist=0.0005)
bmesh.ops.recalc_face_normals(clean, faces=clean.faces)
print("closed", all(e.is_manifold for e in clean.edges))
clean.to_mesh(head.data)
places = {tuple(round(c, 5) for c in v.co) for v in clean.verts}
print("without mirror twin", sum((round(-x, 5), y, z) not in places for x, y, z in places))
bpy.ops.object.shade_smooth()

before = join(["TieflingFace", "TieflingMask", "TieflingTorso"])
bmesh.ops.bisect_plane(before, geom=before.verts[:] + before.edges[:] + before.faces[:],
                       dist=1e-6, plane_co=(0, 0, CUT), plane_no=(0, 0, -1), clear_outer=True)
for face in before.faces:
    face.material_index = 0
    face.smooth = False
new_object("Antes", before, [clay]).location = BESIDE

for source, name in (("TieflingEars", "Orejas"), ("TieflingEyes", "Ojos"),
                     ("Brows", "Cejas"), ("Horns", "Cuernos")):
    part = applied(source)
    materials = bpy.data.objects[source].data.materials[:]
    new_object(name, part, materials)
    if name in ("Orejas", "Ojos"):
        new_object("Antes" + name, part, materials).location = BESIDE
for name in ("Cejas", "Cuernos"):
    bpy.data.objects[name].hide_set(True)

for obj in list(dst.objects):
    if obj.type == "MESH":
        bpy.data.objects.remove(obj)

sheet = bpy.data.images.load(str(SHEET))
width, height = sheet.size
pixels = sheet.pixels[:]
for index, (name, (x0, y0, x1, y1)) in enumerate(CROPS.items()):
    crop = bpy.data.images.new(name, x1 - x0, y1 - y0)
    rows = []
    for y in range(height - y1, height - y0):
        rows.extend(pixels[(y * width + x0) * 4:(y * width + x1) * 4])
    crop.pixels = rows
    crop.pack()
    empty = bpy.data.objects.new(name, None)
    empty.empty_display_type = "IMAGE"
    empty.data = crop
    empty.empty_display_size = 0.42
    empty.location = (0.42 + 0.34 * index, 0.1, 1.62)
    empty.rotation_euler = (math.pi / 2, 0, 0)
    bpy.context.scene.collection.objects.link(empty)
bpy.data.images.remove(sheet)
for obj in bpy.data.objects:
    if obj != head:
        obj.hide_select = True
for name in ("RefFrente", "RefLado"):
    bpy.data.objects[name].data.pack()
    bpy.data.objects[name].hide_set(True)

for screen in bpy.data.screens:
    for area in screen.areas:
        for space in area.spaces:
            if space.type == "VIEW_3D":
                shading = space.shading
                shading.type = "SOLID"
                shading.light = "STUDIO"
                shading.color_type = "MATERIAL"
                shading.show_shadows = True
                shading.shadow_intensity = 0.45
                shading.show_specular_highlight = False
                space.overlay.show_floor = False
                space.region_3d.view_location = (0, 0, 1.6)
                space.region_3d.view_distance = 0.8
bpy.context.scene.display.light_direction = (-0.35, 0.45, 0.82)
print("faces", len(head.data.polygons), "size", [round(d, 3) for d in head.dimensions])
bpy.context.preferences.filepaths.save_version = 0
bpy.ops.wm.save_as_mainfile(filepath=str(Path(OUT).resolve()), relative_remap=False)
