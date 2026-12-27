"""Arma la muestra: el cuerpo nuevo haciendo cada clip, con sus armas y obstáculos a su medida, y el goblin al lado con los suyos.

    blender -b --factory-startup --python retarget/muestra.py -- humano magic sword-2h sword-shield parkour

Lee `personajes/<cuerpo>/<cuerpo>.blend` y los glb del goblin; escribe `simulacion/work/<cuerpo>_muestra.blend`. Cada clip tiene
un marcador con su nombre en la línea de tiempo. Los espejos no salen, y los ciclos se repiten hasta completar `CICLO` segundos.
"""
import json
import math
import os
import sys
import tomllib

import bpy
from mathutils import Vector

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)
import agarres as A  # noqa: E402
sys.argv, pedido = sys.argv[:1] + ["--"], sys.argv[sys.argv.index("--") + 1:]
ANIMACION = os.path.dirname(AQUI)
EXPORTA = os.path.join(ANIMACION, "personajes", "goblin", "export")
FPS, PAUSA, CICLO, AL_LADO = 60, 15, 1.6, 2.6
GOBLINS = {"magic": "goblin_magia", "parkour": "goblin_parkour"}
ARMAS = {"sword-2h": ("Espada2H",), "sword-shield": ("Espada1H", "Escudo"), "bow": ("Arco",)}
NOMBRE = {"Espada2H": "sword-2h", "Espada1H": "sword-1h", "Escudo": "shield", "Arco": "bow"}     # los de goblin.glb, y los de armas.json
MIRADA = Vector((-3.4, -4.3, 0.9))


def material(nombre, color):
    m = bpy.data.materials.new(nombre)
    m.diffuse_color = color
    return m


def visible(o, tramos, fin):
    """El objeto sólo se ve en esos tramos."""
    for f, oculto in [(0, True)] + [x for a, b in tramos for x in ((a, False), (b, True))] + [(fin, True)]:
        o.hide_viewport = o.hide_render = oculto
        o.keyframe_insert("hide_viewport", frame=f)
        o.keyframe_insert("hide_render", frame=f)


def main():
    nombre, *categorias = pedido
    solo = os.environ.get("SOLO", "").split()
    with open(os.path.join(AQUI, "cuerpos.toml"), "rb") as fh:
        cuerpos = tomllib.load(fh)
    with open(os.path.join(ANIMACION, "personajes", "goblin", "biblioteca", "manifest.json"), encoding="utf-8") as fh:
        clips = [c for c in json.load(fh)["clips"] if not c["mirror_of"] and (not solo or c["name"] in solo)]
    clips = [c for k in categorias for c in clips if c["category"] == k]
    bpy.ops.wm.open_mainfile(filepath=os.path.join(ANIMACION, "personajes", nombre, nombre + os.environ.get("PARTE", "") + ".blend"), load_ui=False)
    escena, rig = bpy.context.scene, bpy.data.objects[cuerpos[nombre]["esqueleto"]]
    k = rig["escala"]
    mias = {c["name"]: bpy.data.actions[c["name"]] for c in clips}
    for a in mias.values():
        a.name = nombre + " " + a.name
    # el goblin: una malla, y las acciones de los tres glb
    goblin, suyas, armas = None, {}, {}
    for fuente in ["goblin"] + sorted(set(GOBLINS.get(c, "goblin") for c in categorias) - {"goblin"}):
        antes, acciones = set(bpy.data.objects), set(bpy.data.actions)
        bpy.ops.import_scene.gltf(filepath=os.path.join(EXPORTA, fuente + ".glb"))
        nuevos = [o for o in bpy.data.objects if o not in antes]
        for a in set(bpy.data.actions) - acciones:
            suyas[a.name] = a
        if fuente == "goblin":
            goblin = next(o for o in nuevos if o.type == "ARMATURE")
            for o in nuevos:
                if o.name in NOMBRE:
                    armas[o.name] = o
                elif o is not goblin and o.name != "Goblin":
                    bpy.data.objects.remove(o)
        else:
            for o in nuevos:
                bpy.data.objects.remove(o)
    for r in (goblin, rig):
        r.animation_data_create()
        for pista in list(r.animation_data.nla_tracks):
            r.animation_data.nla_tracks.remove(pista)
        r.animation_data.action = None
        r.data.pose_position = "REST"
    bpy.context.view_layer.update()
    # las armas del cuerpo nuevo, apoyadas en su palma
    copias = A.poner_armas(rig, os.path.join(ANIMACION, "personajes", nombre, "agarres.json"))
    copias = {n: copias[NOMBRE[n]] for n in armas}
    for r in (goblin, rig):
        r.data.pose_position = "POSE"
    gris, madera, piel, verde = (material(*x) for x in (("piso", (.27, .29, .33, 1)), ("obstáculo", (.55, .43, .32, 1)),
                                                        ("piel", (.72, .50, .38, 1)), ("goblin", (.42, .58, .30, 1))))
    for m in bpy.data.materials:
        if m.name.startswith("skin"):
            m.diffuse_color = piel.diffuse_color
    bpy.data.objects["Goblin"].data.materials.clear()
    bpy.data.objects["Goblin"].data.materials.append(verde)
    bpy.ops.mesh.primitive_grid_add(size=80, x_subdivisions=80, y_subdivisions=80, location=(0, -15, -0.008))
    piso = bpy.context.object
    piso.name = "piso"
    piso.data.materials.append(gris)
    piso.show_wire = True

    camara = bpy.data.objects.new("Cámara", bpy.data.cameras.new("Cámara"))
    escena.collection.objects.link(camara)
    escena.camera, camara.data.lens = camara, 40
    pista = {r: r.animation_data.nla_tracks.new() for r in (goblin, rig)}
    cuadro, ve, tomas = 1, {n: [] for n in armas}, []
    for c in clips:
        largo = c["frames"] - 1
        veces = max(1, math.ceil(CICLO * FPS / largo)) if c["loop"] else 1
        fin = cuadro + largo * veces
        ancho = max([abs(p[0]) for o in c["obstacles"] for p in (o["from"], o["to"]) if o["from"][0] * o["to"][0] < 0] or [0])
        al_lado = max(AL_LADO if c["category"] == "parkour" else 2.0, ancho * (k + 1) + 0.5)
        for r, accion in ((goblin, suyas[c["name"]]), (rig, mias[c["name"]])):
            tira = pista[r].strips.new(c["name"], cuadro, accion)
            tira.action_slot = accion.slots[0]
            tira.action_frame_start, tira.action_frame_end = (round(f) for f in accion.frame_range)
            tira.repeat, tira.extrapolation = veces, "HOLD_FORWARD"
        goblin.location.x = al_lado
        for f in (cuadro, fin + PAUSA - 1):
            goblin.keyframe_insert("location", index=0, frame=f)
        escena.timeline_markers.new(c["name"], frame=cuadro)
        for n in ARMAS.get(c["category"], ()):
            ve[n].append((cuadro, fin + PAUSA))
        for quien, escala, x in ((nombre, k, 0.0), ("goblin", 1.0, al_lado)):
            for o in c["obstacles"]:
                a, b = (Vector((p[0], -p[2], p[1])) * escala for p in (o["from"], o["to"]))
                bpy.ops.mesh.primitive_cube_add(size=1, location=(a + b) / 2 + Vector((x, 0, 0)))
                caja = bpy.context.object
                caja.name = "caja %s %s" % (quien, c["name"])
                caja.scale = [abs(v) for v in b - a]
                caja.data.materials.append(madera)
                visible(caja, [(cuadro, fin + PAUSA)], fin + PAUSA)
        # una pared alta adelante taparía todo: se mira desde atrás
        alta = any(max(o["from"][1], o["to"][1]) > 1.0 and min(o["from"][1], o["to"][1]) < 0.5 and min(o["from"][0], o["to"][0]) < 0
                   and min(o["from"][2], o["to"][2]) > 1 for o in c["obstacles"])
        tomas.append((cuadro, fin + PAUSA - 1, -0.75 if alta else 1, 0.8 if c["category"] != "parkour" else 1.0))
        cuadro = fin + PAUSA
    for n, tramos in ve.items():
        for o in (armas[n], copias[n]):
            visible(o, tramos, cuadro)
    for curvas in [goblin.animation_data.action] if goblin.animation_data.action else []:
        from bpy_extras import anim_utils
        for c in anim_utils.action_get_channelbag_for_slot(curvas, curvas.slots[0]).fcurves:
            for p in c.keyframe_points:
                p.interpolation = "CONSTANT"
    escena.frame_start, escena.frame_end = 1, cuadro - 1
    for desde, hasta, frente, lejos in tomas:
        lugares = []
        cuadros = [*range(desde, hasta, 5), hasta]
        for f in cuadros:
            escena.frame_set(f)
            p = (rig.matrix_world @ rig.pose.bones["Hips"].matrix).translation
            lugares.append(Vector((0.55, p.y, 0.55 * max(p.z, 0.9) + 0.42)))
        mira = Vector((MIRADA.x, MIRADA.y * frente, MIRADA.z)) * lejos
        for i, f in enumerate(cuadros):
            cerca = lugares[max(0, i - 2):i + 3]
            camara.location = sum(cerca, Vector()) / len(cerca) + mira
            camara.rotation_euler = (-mira).to_track_quat("-Z", "Y").to_euler()
            camara.keyframe_insert("location", frame=f)
            camara.keyframe_insert("rotation_euler", frame=f)
        for curva in camara.animation_data.action.layers[0].strips[0].channelbags[0].fcurves:
            curva.keyframe_points[-1].interpolation = "CONSTANT"
    goblin.name, rig.hide_viewport = "Goblin esqueleto", False
    for r in (goblin, rig):
        r.hide_set(True)
    escena.frame_set(1)
    escena.display.shading.color_type = "MATERIAL"
    escena.view_settings.view_transform = "Standard"
    for texto in list(bpy.data.texts):
        bpy.data.texts.remove(texto)     # el panel de locomoción es del goblin y aquí daría error
    destino = os.path.join(ANIMACION, "simulacion", "work", nombre + "_muestra%s.blend" % os.environ.get("PARTE", ""))
    bpy.ops.wm.save_as_mainfile(filepath=destino, compress=True)
    print("MUESTRA", len(clips), "clips", round(cuadro / FPS, 1), "s", destino)


main()
