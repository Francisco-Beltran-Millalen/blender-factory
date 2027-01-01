"""Pruebas del corrector con un cuerpo sin espada que avanza. No guarda nada.

    blender -b --factory-startup personajes/goblin/goblin_trote.blend --python-exit-code 1 --python corrector/probar_goblin.py
"""
import os
import sys

import bpy
import numpy as np
from mathutils import Quaternion

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import corregir_animaciones  # noqa: E402

corregir_animaciones.register()
from corregir_animaciones.motor import convertir as V  # noqa: E402
from corregir_animaciones.motor import curvas as K  # noqa: E402
from corregir_animaciones.motor import manijas as M  # noqa: E402
from corregir_animaciones.motor import pares  # noqa: E402
from corregir_animaciones.motor import poses as P  # noqa: E402
from corregir_animaciones.motor import suavizar_libre as L  # noqa: E402

MIRADOS = ("Hips", "Chest", "Head", "LeftHand", "RightHand", "LeftLowerLeg", "RightLowerLeg", "LeftFoot", "RightFoot", "LeftToes", "RightToes")
malas = []


def que(bien, texto):
    print(("  bien  " if bien else "  FALLA ") + texto, flush=True)
    if not bien:
        malas.append(texto)


def lugares(ob, accion):
    P.mostrar(ob, accion)
    G = P.muestrear(ob, MIRADOS, range(K.largo(accion) + 1))
    return {h: np.array([m.translation for m in v]) for h, v in G.items()}


def lejos(a, b):
    """Lo peor, en cm, y en qué hueso."""
    d = {h: np.linalg.norm(a[h] - b[h], axis=1).max() * 100 for h in a}
    peor = max(d, key=d.get)
    return d[peor], peor


def mover(ob, accion, cuadro, manija, giro=None, paso=None):
    bpy.context.scene.frame_set(cuadro)
    for pb in ob.pose.bones:
        pb.select = pb.name == manija
    P.empujar(ob, accion, cuadro, giro, paso)


def rodillas(ob, accion):
    """Lo más que se aparta una rodilla del lado al que apunta su manija, en grados, donde la pierna está doblada pero no plegada: más allá de
    medio pliegue la línea de la cadera al pie ya no dice para qué lado sale la rodilla."""
    P.mostrar(ob, accion)
    n, peor = K.largo(accion) + 1, 0
    for manija in M.RODILLAS:
        muslo, canilla, pie = M.brazo_de(manija)
        G = P.muestrear(ob, [muslo, canilla, pie, manija], range(n))
        for a, b, c, m in zip(*(G[h] for h in (muslo, canilla, pie, manija))):
            eje = (c.translation - a.translation).normalized()
            u, v = ((x.translation - a.translation) - eje * (x.translation - a.translation).dot(eje) for x in (b, m))
            plegada = (b.translation - a.translation).normalized().dot(eje) < .5
            if u.length > .02 and v.length > .02 and not plegada:
                peor = max(peor, np.degrees(u.angle(v)))
    return peor


def quieto(v, desde, hasta):
    return np.linalg.norm(v[desde:hasta + 1] - v[desde], axis=1).max() * 100


def main():
    ob = M.rig()
    que(not M.con_arma() and "espada" not in M.VISIBLES and len(M.VISIBLES) == 14, "catorce manijas, ninguna de la espada")
    originales = [a for a in bpy.data.actions if a.get("clip") and a.name != "jog-loop" and a.name not in pares.pruebas()]
    que(len(originales) > 10 and all(pares.par(a.name) in bpy.data.actions for a in originales), f"{len(originales)} clips, todos con su par")
    lista = pares.por_revisar()
    que(lista and all(c in pares.estados() for c in lista) and not any(pares.par(c) in lista for c in lista if pares.par(c) != c),
        f"{len(lista)} tentativas por revisar, una por par")
    P.mostrar(ob, bpy.data.actions[lista[0]])
    for c in lista:
        bpy.ops.golpes.revisada(clip=c)
    bpy.ops.golpes.revisada(clip=lista[2])                 # se desmarca
    bpy.ops.golpes.siguiente()
    vista = ob.animation_data.action
    que(vista.get("origen", vista.name) == lista[2] and bpy.ops.golpes.siguiente() == {"FINISHED"}, "«Siguiente» va a la que falta por revisar")
    for c in lista:
        bpy.data.actions[c].pop("revisada", None)
    hechas = {}
    for original in originales:
        antes = lugares(ob, original)
        accion = hechas[original.name] = V.corregir(ob, original, {}, 10)
        despues = lugares(ob, accion)
        cuadros = [p.cuadro for p in accion.golpe_poses]
        clave = lejos({h: v[cuadros] for h, v in antes.items()}, {h: v[cuadros] for h, v in despues.items()})
        todo = lejos(antes, despues)
        que(clave[0] < 1 and todo[0] < 5, f"{original.name}: en las poses {clave[0]:.1f} cm ({clave[1]}), entre ellas {todo[0]:.1f} cm ({todo[1]}), {len(cuadros)} poses")
        que(not P.abierto(accion), "  y no salta al repetirse")
    for original in originales:
        accion = hechas[original.name]
        que(rodillas(ob, accion) < 60, f"{accion.name}: la rodilla dobla hacia su manija ({rodillas(ob, accion):.0f}° lo peor)")
    recta = V.corregir(ob, bpy.data.actions["jog-turn-right-45"], {}, 9)
    mover(ob, recta, 11, "pie-izq", paso=V.Matrix.Translation((0, 0, .06)).translation)
    que(rodillas(ob, recta) < 60, f"y también al acercar un pie que tenía la pierna recta ({rodillas(ob, recta):.0f}°)")
    giro = hechas["jog-turn-right-90"]
    suelta = next(p.cuadro for p in giro.golpe_poses if p.name == "Lo suelta")
    v = lugares(ob, giro)
    apoya = 5                                  # ya rodó del talón a la planta
    que(quieto(v["LeftToes"], apoya, suelta) < 1, f"en el giro, el pie de afuera se corre {quieto(v['LeftToes'], apoya, suelta):.1f} cm mientras apoya")
    copia = giro.copy()
    mover(ob, giro, 5, "cadera", paso=V.Matrix.Translation((0, 0, -.04)).translation)
    w = lugares(ob, giro)
    que(abs((v["Hips"] - w["Hips"])[5, 2] - .04) < .002 and np.abs((v["LeftToes"] - w["LeftToes"])[:suelta]).max() < .002, "bajar la cadera 4 cm no mueve el pie que apoya")
    fin = K.largo(giro)
    que(lejos({h: x[[0, fin]] for h, x in v.items()}, {h: x[[0, fin]] for h, x in w.items()})[0] < .01, "y no toca ni el principio ni el final")
    mover(ob, giro, 5, "palma-der", paso=V.Matrix.Translation((0, 0, .03)).translation)
    x = lugares(ob, giro)
    que((x["RightHand"] - w["RightHand"])[5, 2] > .025 and lejos({"Hips": x["Hips"]}, {"Hips": w["Hips"]})[0] < .01, "la mano sube sola")
    mover(ob, giro, 5, "pecho", giro=Quaternion((0, 0, 1), .2))
    y = lugares(ob, giro)
    que(np.linalg.norm((y["RightHand"] - x["RightHand"])[5]) > .02, "girar el pecho se lleva las manos")
    G = V.al_juego(ob, copia)
    for h, valores in V.al_juego(ob, copia).items():
        que(np.isfinite(valores).all(), "sin huecos") if not np.isfinite(valores).all() else None
    # lo exportado, con el avance en `Root`, se ve igual que la corrección
    P.mostrar(ob, copia)
    antes = lugares(ob, copia)
    prueba = bpy.data.actions["jog-turn-right-90"].copy()
    for fc in [fc for fc in K.curvas(prueba) if fc.data_path.split('"')[1] in G]:
        K.curvas(prueba).remove(fc)
    K.densa(prueba, G)
    prueba.golpe_poses.clear()
    d = lejos(antes, lugares(ob, prueba))
    que(d[0] < .1, f"lo que recibe el juego es lo que se ve: {d[0]:.2f} cm ({d[1]})")
    avance = {n: V.al_juego(ob, hechas[n])["Root"] for n in ("jog-right-loop", "jog-turn-right-90")}
    pasos = np.linalg.norm(np.diff(avance["jog-right-loop"][:, :3], axis=0), axis=1)
    que(np.ptp(pasos) < 1e-4 and pasos.sum() > 1, f"el trote de costado avanza parejo, {pasos.sum():.2f} m")
    original = lugares_de_root(ob, bpy.data.actions["jog-turn-right-90"])
    P.mostrar(ob, bpy.data.actions["jog-turn-right-90"])
    r = avance["jog-turn-right-90"]
    que(np.abs(r[:, :3] - original[:, :3]).max() < .01, f"y el giro sigue el mismo camino: {np.abs(r[:, :3] - original[:, :3]).max() * 100:.1f} cm")
    ciclo = hechas["jog-right-loop"]
    mover(ob, ciclo, 0, "cadera", paso=V.Matrix.Translation((0, 0, -.03)).translation)
    que(not P.abierto(ciclo), "tocar la primera pose de un ciclo que avanza toca también la última")
    suave(ob, V.corregir(ob, bpy.data.actions["jog-turn-right-90"], {}, 10))
    igual = V.corregir(ob, bpy.data.actions["jog-left-loop"], {}, 10)
    mover(ob, igual, igual.golpe_poses[4].cuadro, "pecho", giro=Quaternion((0, 0, 1), .3))
    lisa, _ = L.suavizar(ob, igual, bpy.data.actions["jog-left-loop"])
    que(not P.abierto(lisa), "un ciclo suavizado sigue siendo un ciclo")
    trote = V.corregir(ob, bpy.data.actions["jog-loop"], {}, 9)
    mover(ob, trote, 0, "pie-izq", giro=Quaternion((1, 0, 0), .3))
    mover(ob, trote, trote.golpe_poses[1].cuadro, "pie-izq", giro=Quaternion((1, 0, 0), .2))
    lisa, _ = L.suavizar(ob, trote, bpy.data.actions["jog-loop"])
    que(not P.abierto(lisa), "también si se corrige el pie que apoya justo en la unión")
    print("todo bien" if not malas else f"{len(malas)} mal")
    sys.exit(1 if malas else 0)


def suave(ob, accion):
    """Una corrección brusca: el pecho gira en una pose, y el pie que apoya quedó corrido en otra."""
    original = bpy.data.actions[accion["origen"]]
    mover(ob, accion, 7, "pecho", giro=Quaternion((0, 0, 1), -.6))
    mover(ob, accion, 7, "cabeza", giro=Quaternion((0, 0, 1), -.6))
    mover(ob, accion, 4, "pie-izq", paso=V.Matrix.Translation((.06, 0, 0)).translation)
    larga = V.corregir(ob, bpy.data.actions["jog-start"], {}, 10)
    fin = K.largo(larga)
    for fc in K.curvas(larga):
        punta = fc.keyframe_points[-1]
        fc.keyframe_points.insert(fin + 2, punta.co.y)
    larga.golpe_poses[-1].cuadro = fin + 2
    P.mostrar(ob, larga)
    que(bpy.ops.golpes.suavizar() == {"CANCELLED"}, "sin una versión que dure lo mismo, el botón Suavizar avisa")
    L.guardar_base(larga)
    mover(ob, larga, larga.golpe_poses[4].cuadro, "pecho", giro=Quaternion((0, 0, 1), .3))
    que(bpy.ops.golpes.suavizar() == {"FINISHED"} and K.largo(ob.animation_data.action) == fin + 2, "el botón Suavizar sirve aunque la corrección dure más que el original")
    paso = V.corregir(ob, bpy.data.actions["jog-start"], {}, 10)
    c = next(p.cuadro for p in paso.golpe_poses if p.cuadro >= 3)
    antes = lugares(ob, paso)["LeftToes"][c]
    mover(ob, paso, c, "pie-izq", paso=V.Matrix.Translation((0, -.07, .06)).translation)
    sube = (lugares(ob, paso)["LeftToes"][c] - antes)[2]
    lisa, _ = L.suavizar(ob, paso, bpy.data.actions["jog-start"])
    queda = (lugares(ob, lisa)["LeftToes"][c] - antes)[2]
    que(queda > .6 * sube > .02, f"suavizar no vuelve a pegar al suelo un pie que se levantó: quedan {queda * 100:.1f} de {sube * 100:.1f} cm")
    copia, tramos = L.suavizar(ob, accion, original)
    P.mostrar(ob, original)
    antes = P.muestrear(ob, ["Chest"], range(20))["Chest"]
    v = lugares(ob, copia)
    despues = P.muestrear(ob, ["Chest"], range(20))["Chest"]
    queda = antes[7].to_quaternion().rotation_difference(despues[7].to_quaternion()).angle
    que(.85 < queda / .6 < 1.15, f"suavizar conserva la pose: queda el {queda / .6 * 100:.0f} % del giro del pecho")
    (a, b), = tramos["pie-izq"]
    que(quieto(v["LeftToes"], a, b) < 1.5, f"y clava el pie: se corre {quieto(v['LeftToes'], a, b):.1f} cm")
    orejas(ob, original, copia)
    w = lugares(ob, original)
    que(lejos({h: x[[0, -1]] for h, x in v.items()}, {h: x[[0, -1]] for h, x in w.items()})[0] < .1, "y se une con el trote en las dos puntas")


def orejas(ob, original, copia):
    """Cuánto se aparta cada oreja de la cabeza respecto del original, en grados."""
    puntas = []
    for a in (original, copia):
        P.mostrar(ob, a)
        G = P.muestrear(ob, ["Head", "LeftEar2", "RightEar2"], range(20))
        puntas.append({h: [G["Head"][k].to_quaternion().inverted() @ G[h][k].to_quaternion() for k in range(20)] for h in ("LeftEar2", "RightEar2")})
    d = {h: np.degrees([min(x := a.rotation_difference(b).angle, 2 * np.pi - x) for a, b in zip(puntas[0][h], puntas[1][h])]) for h in puntas[0]}
    que(max(v[[0, -1]].max() for v in d.values()) < .5, "las orejas terminan como en el trote")
    que(all(3 < v.max() < 45 for v in d.values()), f"y se atrasan con la cabeza: hasta {max(v.max() for v in d.values()):.0f}°")


def lugares_de_root(ob, accion):
    P.mostrar(ob, accion)
    reposo = ob.data.bones["Root"].matrix_local.inverted()
    return K.numeros([reposo @ m for m in P.muestrear(ob, ["Root"], range(K.largo(accion) + 1))["Root"]])


main()
