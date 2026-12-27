"""Resuelve muchas fichas en un solo Blender y las deja en `espada/work/juego/<ficha>.glb`, más un `.blend` con todas en pistas.

    blender -b personajes/humano/humano.blend --python-exit-code 1 --python espada/serie.py -- <modulo> [ficha…]
    módulos: pasos, posturas, golpes, defensa. «2/4» en lugar de fichas resuelve el segundo de cuatro grupos.
"""
import importlib
import os
import sys

import bpy

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [AQUI, os.path.join(os.path.dirname(AQUI), "retarget")]
import agarres as A  # noqa: E402
import animador as N  # noqa: E402

SALIDA = os.path.join(AQUI, "work", "juego")
APROBADA = os.path.join(AQUI, "slashes", "longsword_slashes.blend")


def preparar():
    rig = bpy.data.objects["HumanRig"]
    rig.animation_data_create()
    for pista in list(rig.animation_data.nla_tracks):
        rig.animation_data.nla_tracks.remove(pista)
    rig.animation_data.action = None
    ruta = os.path.join(os.path.dirname(AQUI), "personajes", "humano", "agarres.json")
    rig.data.pose_position = "REST"
    bpy.context.view_layer.update()
    armas = A.poner_armas(rig, ruta)
    for n, o in list(armas.items()):
        if n != "sword-2h":
            bpy.data.objects.remove(o)
    rig.data.pose_position = "POSE"
    c = N.Humano(rig, ruta)
    N.poner_hueso_del_arma(rig, c, armas["sword-2h"])
    return rig, c


def brazos_aprobados(rig):
    """Los giros de brazos y espada en el primer cuadro de los tajos aprobados: la guardia."""
    antes = set(bpy.data.actions)
    with bpy.data.libraries.load(APROBADA) as (hay, pide):
        pide.actions = [a for a in hay.actions if a == "longsword-slashes"]
    accion = next(a for a in bpy.data.actions if a not in antes)
    rig.animation_data.action = accion
    rig.animation_data.action_slot = accion.slots[0]
    bpy.context.scene.frame_set(0)
    partes = [l + p for l in N.LADOS for p in ("Shoulder", "UpperArm", "LowerArm", "Hand")] + ["Weapon"]
    pose = {}
    for b in partes:
        rig.pose.bones[b].rotation_mode = "QUATERNION"
    bpy.context.scene.frame_set(0)
    for b in partes:
        pose[b] = rig.pose.bones[b].matrix_basis.to_quaternion()
    rig.animation_data.action = None
    bpy.data.actions.remove(accion)
    return pose


def cortar(cuadros, f):
    """De un ciclo resuelto tres veces queda la vuelta del medio."""
    if "ciclo" not in f:
        return cuadros
    a, b = (round(t * N.FPS) for t in f["ciclo"])
    return cuadros[a:b + 1]


def main():
    args = sys.argv[sys.argv.index("--") + 1:]
    modulo, *quiere = args
    salida, parte = modulo, next((q for q in quiere if q[0].isdigit()), None)
    if quiere and quiere[0].startswith("="):         # «=nombre»: cómo se llama el archivo
        salida = modulo + "-" + quiere.pop(0)[1:]
    if parte:                                       # «2/4»: el segundo de cuatro grupos, para correr varios a la vez
        k, n = (int(x) for x in parte.split("/"))
        quiere = [x for i, x in enumerate(importlib.import_module(modulo).FICHAS) if i % n == k - 1]
        salida = "%s-%d" % (modulo, k)
    fichas = importlib.import_module(modulo).FICHAS
    rig, c = preparar()
    guardia = brazos_aprobados(rig)
    os.makedirs(SALIDA, exist_ok=True)
    pistas = {}
    for n in quiere or fichas:
        f = fichas[n]
        print("\n=== ", n)
        cuadros = N.resolver(c, f)
        if "brazos" in f:
            piernas(c, cuadros, f)
        else:
            N.revisar(c, cuadros, f)
        cuadros = cortar(cuadros, f)
        inicio = cuadros[0]["Q"]["Hips"].copy()
        for i, q in enumerate(cuadros):
            fuera = inicio * [1, 1, 0] if "ciclo" in f else 0
            if f.get("quieto"):
                fuera = q["Q"]["Hips"] * [1, 1, 0]
            q["Q"]["Hips"] = q["Q"]["Hips"] - fuera
        accion = N.escribir(rig, c, cuadros, n)
        if "brazos" in f:
            for b, cu in guardia.items():
                rig.pose.bones[b].rotation_quaternion = cu
                rig.pose.bones[b].keyframe_insert("rotation_quaternion", frame=0)
        pistas[n] = (accion, len(cuadros) - 1)
        rig.animation_data.action = None
    for n, (accion, largo) in pistas.items():
        pista = rig.animation_data.nla_tracks.new()
        pista.name = n
        tira = pista.strips.new(n, 0, accion)
        tira.action_slot = accion.slots[0]
        pista.mute = True
    e = bpy.context.scene
    e.render.fps, e.frame_start = N.FPS, 0
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(SALIDA, salida + ".blend"), copy=True)
    for o in bpy.data.objects:
        o.select_set(o is rig or o.name in ("Skin", "sword-2h"))
    for p in rig.animation_data.nla_tracks:
        p.mute = False
    e.frame_end = max(l for _, l in pistas.values())
    bpy.ops.export_scene.gltf(filepath=os.path.join(SALIDA, salida + ".glb"), export_format="GLB", use_selection=True, export_animations=True,
                              export_animation_mode="NLA_TRACKS", export_force_sampling=True, export_optimize_animation_size=False,
                              export_def_bones=False)


def piernas(c, cuadros, f):
    """Lo que importa en un paso: que el pie apoyado no resbale, cuánto se dobla la rodilla y que la cadera no cabecee."""
    import numpy as np
    a, b = (round(t * N.FPS) for t in f["ciclo"]) if "ciclo" in f else (0, len(cuadros) - 1)
    q = cuadros[a:b + 1]
    z = np.array([x["Q"]["Hips"][2] for x in q])
    texto = "cadera %.0f a %.0f cm" % (100 * z.min(), 100 * z.max())
    for l in N.LADOS:
        rod = np.array([x["pies"][l]["dobla"] for x in q])
        bola = np.array([x["Q"][l + "Foot"] + x["G"][l + "Foot"] @ (c.P[l + "Toes"] - c.P[l + "Foot"]) for x in q])
        apoya = np.array([x["pies"][l]["vuela"] is None for x in q])
        d = np.linalg.norm(np.diff(bola, axis=0), axis=1)[apoya[1:] & apoya[:-1]]
        texto += " | %s rodilla %.0f a %.0f°, salto %.0f°, talón %.0f°, resbala %.1f mm" % (
            l, rod.min(), rod.max(), abs(np.diff(rod)).max(), max(x["pies"][l]["cab"] for x in q), 1000 * d.max() if len(d) else 0)
    print(texto)


if __name__ == "__main__":
    main()
