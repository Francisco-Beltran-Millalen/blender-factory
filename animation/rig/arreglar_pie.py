"""Le da al pie del goblin dónde doblarse y lo pesa para que el talón siga al pie.

    blender -b personajes/goblin/goblin_v13.blend --python rig/arreglar_pie.py -- personajes/goblin/goblin_v14.blend

El archivo de origen no se modifica: guarda una versión nueva.

Qué estaba mal (v13)
- La planta era una sola cara del talón a los dedos: entre el tobillo y la base de los dedos no había
  ningún vértice, así que el pie era una tabla y al doblar los dedos se estiraba la cara entera.
- Los vértices de abajo del talón seguían casi a medias a la pantorrilla (`LowerLeg` 0,44): al girar el
  tobillo el talón se iba con la pierna y el pie se deformaba.

Qué hace
- Corta cada pie con dos planos verticales, perpendiculares al pie: uno en la base de los dedos (la
  cabeza de `Toes`) y otro a mitad de la planta. Los cortes reparten bien los UV porque se interpolan.
- Pesos, por vértice del pie (por debajo de la caña):
  - delante de la base de los dedos: sólo `Toes`;
  - en el corte de la base de los dedos: mitad `Foot`, mitad `Toes`, para que doble en ese pliegue;
  - detrás, hasta el talón: sólo `Foot`.
  La caña (la boca de la bota, arriba del tobillo) no se toca: es la que mezcla pierna y pie. Sólo el
  empeine, su parte de delante, pasa a seguir 70 % al pie: a medias doblaba hacia adentro el frente
  del tobillo en cuanto la planta tuvo un vértice cerca.
"""
import sys

import bmesh
import bpy
from mathutils import Vector

MESH = "Goblin"
RIG = "GoblinRig"
SIDES = {"Left": 1.0, "Right": -1.0}
MID_SHARE = 0.6           # el corte de la planta, a esta fracción entre el tobillo y la base de los dedos
CREASE = 0.004            # a menos de esto del corte de la base de los dedos, el vértice es del pliegue
SHAFT_Z = 0.085           # por encima de esta altura (metros) empieza la caña: no se toca...
INSTEP = 0.03             # ...salvo el empeine, la caña a más de esto delante del tobillo: sigue sobre todo al pie


def foot_frame(rig, side):
    """Dirección horizontal del pie, base de los dedos y tobillo, en coordenadas de la malla."""
    bones = rig.data.bones
    ankle = bones[side + "Foot"].head_local.copy()
    ball = bones[side + "Toes"].head_local.copy()
    ahead = ball - ankle
    ahead.z = 0.0
    return ahead.normalized(), ball, ankle


def in_foot(co, sign):
    return co.x * sign > 0.03 and co.z < SHAFT_Z + 0.04


def cut(bm, sign, point, normal):
    faces = [f for f in bm.faces if all(in_foot(v.co, sign) for v in f.verts)]
    geom = list({e for f in faces for e in f.edges}) + list({v for f in faces for v in f.verts}) + faces
    bmesh.ops.bisect_plane(bm, geom=geom, plane_co=point, plane_no=normal, dist=0.0005)


def reweight(ob, rig, side, sign):
    ahead, ball, ankle = foot_frame(rig, side)
    groups = {name: ob.vertex_groups[side + name] for name in ("LowerLeg", "Foot", "Toes")}
    others = [vg for vg in ob.vertex_groups if vg.name not in {g.name for g in groups.values()}]
    changed = 0
    for v in ob.data.vertices:
        co = v.co
        if not in_foot(co, sign):
            continue
        t = (co - ball).dot(ahead)
        if co.z > SHAFT_Z:
            if (co - ankle).dot(ahead) < INSTEP:
                continue
            weights = {"Foot": 0.7, "LowerLeg": 0.3}
        elif t > CREASE:
            weights = {"Toes": 1.0}
        elif t > -CREASE:
            weights = {"Foot": 0.5, "Toes": 0.5}
        else:
            weights = {"Foot": 1.0}
        for vg in others:
            vg.remove([v.index])
        for name, vg in groups.items():
            if name in weights:
                vg.add([v.index], weights[name], "REPLACE")
            else:
                vg.remove([v.index])
        changed += 1
    return changed


def main(argv):
    out = argv[argv.index("--") + 1]
    ob = bpy.data.objects[MESH]
    rig = bpy.data.objects[RIG]
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    before = len(bm.verts)
    for side, sign in SIDES.items():
        ahead, ball, ankle = foot_frame(rig, side)
        mid = ankle + (ball - ankle) * MID_SHARE
        cut(bm, sign, ball, ahead)
        cut(bm, sign, mid, ahead)
    added = len(bm.verts) - before
    bm.to_mesh(ob.data)
    bm.free()
    ob.data.update()
    changed = {side: reweight(ob, rig, side, sign) for side, sign in SIDES.items()}
    print("PIE vértices agregados", added, "pesos rehechos", changed)
    bpy.ops.wm.save_as_mainfile(filepath=bpy.path.abspath(out), copy=False)


if __name__ == "__main__":
    main(sys.argv)
