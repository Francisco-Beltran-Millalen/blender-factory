"""Pone en fila los clips de una raza, con los obstáculos a su medida y una cámara que la sigue, para mirarlos con sólo dar play.
Cada clip tiene su marcador. Los espejos (`-r`) no salen.

    blender -b --python-exit-code 1 personajes/orca/orca.blend --python rig/muestra_raza.py -- parkour personajes/orca/orca_parkour.blend
"""
import json
import os
import sys

import bpy
from mathutils import Vector

ANIMACION = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CICLO, PAUSA = 180, 20      # cuadros que dura un ciclo repetido, y los que se queda quieta al terminar un clip
ORDEN = {"locomotion": ["idle-loop", "walk-start", "walk-loop", "walk-stop", "walk-turn", "jog-start", "jog-loop", "jog-stop", "jog-turn", "jog-pivot",
                        "run-start", "run-loop", "run-stop", "run-turn", "run-pivot", "jog-forward-left-loop", "jog-forward-right-loop", "strafe-left-loop",
                        "strafe-center-loop", "strafe-right-loop", "jog-back-loop", "jog-back-left-loop", "jog-back-right-loop"]}
MIRADA = Vector((-3.9, -4.4, 1.0))


def material(nombre, color):
    m = bpy.data.materials.new(nombre)
    m.diffuse_color = color
    return m


def caja(nombre, a, b, mat):
    malla = bpy.data.meshes.new(nombre)
    malla.from_pydata([(x, y, z) for x in (a.x, b.x) for y in (a.y, b.y) for z in (a.z, b.z)], [],
                      [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)])
    malla.materials.append(mat)
    o = bpy.data.objects.new(nombre, malla)
    bpy.context.scene.collection.objects.link(o)
    return o


def main():
    categoria, salida = sys.argv[sys.argv.index("--") + 1:]
    with open(os.path.join(ANIMACION, "personajes", "goblin", "biblioteca", "manifest.json"), encoding="utf-8") as fh:
        fichas = {c["name"]: c for c in json.load(fh)["clips"] if c["category"] == categoria and not c["mirror_of"]}
    escena = bpy.context.scene
    rig = next(o for o in bpy.data.objects if o.type == "ARMATURE")
    k = rig["escala"]
    rig.animation_data.action = None
    pista, f, tramos = rig.animation_data.nla_tracks.new(), 0, []
    pista.name = "muestra"
    madera, gris = material("obstáculo", (.55, .43, .32, 1)), material("piso", (.27, .29, .33, 1))
    for n in ORDEN.get(categoria, fichas):
        a = bpy.data.actions[n]
        tira = pista.strips.new(n, f, a)
        tira.action_slot = a.slots[0]
        tira.extrapolation = "HOLD_FORWARD"
        if n.endswith("-loop"):
            tira.repeat = max(1, round(CICLO / a.frame_range[1]))
        escena.timeline_markers.new(n, frame=f)
        fin = int(round(tira.frame_end)) + (PAUSA if categoria != "locomotion" else 0)
        for o in fichas[n]["obstacles"]:
            p, q = (Vector((v[0], -v[2], v[1])) * k for v in (o["from"], o["to"]))
            c = caja("caja " + n, p, q, madera)
            for cuando, oculta in ((-1, True), (f, False), (fin + 1, True)):
                c.hide_viewport = c.hide_render = oculta
                c.keyframe_insert("hide_viewport", frame=cuando)
                c.keyframe_insert("hide_render", frame=cuando)
        alta = any(max(o["from"][1], o["to"][1]) > 1.0 and min(o["from"][1], o["to"][1]) < 0.5 and min(o["from"][2], o["to"][2]) > 1
                   for o in fichas[n]["obstacles"])      # una pared alta adelante taparía todo: se mira desde atrás
        tramos.append((f, fin, -0.75 if alta else 1.0))
        f = fin + 1
    escena.frame_start, escena.frame_end, escena.render.fps = 0, f - 1, 60
    caja("piso", Vector((-20, -30, -0.05)), Vector((20, 20, -0.008)), gris)

    camara = bpy.data.objects.new("Cámara", bpy.data.cameras.new("Cámara"))
    escena.collection.objects.link(camara)
    escena.camera, camara.data.lens = camara, 66
    for desde, hasta, frente in tramos:
        mira = Vector((MIRADA.x, MIRADA.y * frente, MIRADA.z))
        cuadros = [*range(desde, hasta, 6), hasta]
        lugares = []
        for c in cuadros:
            escena.frame_set(c)
            p = rig.pose.bones["Hips"].head
            lugares.append(Vector((p.x, p.y, 0.6 * max(p.z, 1.0) + 0.4)))
        for i, c in enumerate(cuadros):
            cerca = lugares[max(0, i - 2):i + 3]
            camara.location = sum(cerca, Vector()) / len(cerca) + mira
            camara.rotation_euler = (-mira).to_track_quat("-Z", "Y").to_euler()
            camara.keyframe_insert("location", frame=c)
            camara.keyframe_insert("rotation_euler", frame=c)
        for curva in camara.animation_data.action.layers[0].strips[0].channelbags[0].fcurves:
            curva.keyframe_points[-1].interpolation = "CONSTANT"
    escena.frame_set(0)
    rig.hide_set(True)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(salida), compress=True)
    print("MUESTRA", salida, len(tramos), "clips,", f, "cuadros")


main()
