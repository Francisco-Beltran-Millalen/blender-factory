import json

import bmesh
import bpy

RING = "ring"
SLOT = "slot"
RING_SPACING = 10


def open_bmesh(obj):
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.verts.ensure_lookup_table()
    return bm


def close_bmesh(bm, obj):
    bm.normal_update()
    bm.to_mesh(obj.data)
    obj.data.update()
    bm.free()


def int_layer(bm, name):
    layer = bm.verts.layers.int.get(name)
    return layer if layer is not None else bm.verts.layers.int.new(name)


def ring_verts(bm, ring_id):
    layer = int_layer(bm, RING)
    return [vert for vert in bm.verts if vert[layer] == ring_id]


def ring_ids(bm):
    layer = int_layer(bm, RING)
    return sorted({vert[layer] for vert in bm.verts})


def by_slot(verts, bm):
    layer = int_layer(bm, SLOT)
    return sorted(verts, key=lambda vert: vert[layer])


def centroid(verts):
    count = len(verts)
    return (
        sum(vert.co.x for vert in verts) / count,
        sum(vert.co.y for vert in verts) / count,
        sum(vert.co.z for vert in verts) / count,
    )


def loop_cut(bm, ring_a, ring_b, fraction_from_a, new_id):
    layer = int_layer(bm, RING)
    edges = [edge for edge in bm.edges if {edge.verts[0][layer], edge.verts[1][layer]} == {ring_a, ring_b}]
    percents = {edge: (fraction_from_a if edge.verts[0][layer] == ring_a else 1 - fraction_from_a) for edge in edges}
    existing = {vert.co.to_tuple(7) for vert in bm.verts}
    bmesh.ops.subdivide_edges(bm, edges=edges, cuts=1, edge_percents=percents, use_grid_fill=True)
    for vert in bm.verts:
        if vert.co.to_tuple(7) not in existing:
            vert[layer] = new_id


def merge_side_column(bm, column, ring_id):
    layer = int_layer(bm, RING)
    target = centroid(column)
    bmesh.ops.pointmerge(bm, verts=column, merge_co=target)
    pole = next(vert for vert in column if vert.is_valid)
    pole[layer] = ring_id
    edges = [edge for edge in pole.link_edges if len(edge.link_faces) == 2 and all(len(face.verts) == 3 for face in edge.link_faces)]
    bmesh.ops.dissolve_edges(bm, edges=edges, use_verts=False)


def export_mesh(obj, path):
    data = {
        "verts": [list(vert.co) for vert in obj.data.vertices],
        "edges": [list(edge.vertices) for edge in obj.data.edges],
        "faces": [list(poly.vertices) for poly in obj.data.polygons],
    }
    with open(path, "w") as handle:
        json.dump(data, handle)


def load_mesh_object(name, path, color):
    data = json.loads(open(path).read())
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(data["verts"], [], data["faces"])
    obj = bpy.data.objects.new(name, mesh)
    obj.color = color
    bpy.context.scene.collection.objects.link(obj)
    return obj
