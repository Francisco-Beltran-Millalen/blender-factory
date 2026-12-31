"""Pruebas del addon, sin ventana. No guarda nada en el .blend ni toca el juego.

    blender -b personajes/humano/humano_longsword.blend --python-exit-code 1 --python corrector/probar.py
"""
import atexit
import os
import shutil
import subprocess
import sys
import tempfile

import bpy
import numpy as np
from mathutils import Quaternion, Vector

AQUI = os.path.dirname(os.path.abspath(__file__))
TALLER = os.path.dirname(AQUI)


def sin_correcciones():
    """Una copia de los clips del humano con sus originales. El `.blend` trae los originales, y las marcas tienen que ser las suyas."""
    copia = tempfile.mkdtemp(prefix="corrector-")
    atexit.register(shutil.rmtree, copia, True)
    os.environ["PERSONAJES"] = copia
    humano = os.path.join(TALLER, "personajes", "humano")
    for carpeta in ("export", "a_mano"):
        if os.path.isdir(os.path.join(humano, carpeta)):
            shutil.copytree(os.path.join(humano, carpeta), os.path.join(copia, "humano", carpeta))
    a_mano = os.path.join(copia, "humano", "a_mano")
    for archivo in sorted(os.listdir(a_mano)) if os.path.isdir(a_mano) else []:
        if archivo.endswith(".npz"):
            subprocess.run(["python3", os.path.join(TALLER, "clips", "clips.py"), "restaurar", "humano", archivo[:-4]], check=True)


sin_correcciones()
sys.path.insert(0, AQUI)
import corregir_animaciones  # noqa: E402
from corregir_animaciones.interfaz import atajos, cuerpo  # noqa: E402
from corregir_animaciones.interfaz.estado import en_curso, versiones  # noqa: E402
from corregir_animaciones.motor import agarre as A  # noqa: E402
from corregir_animaciones.motor import al_dia, envio  # noqa: E402
from corregir_animaciones.motor import camara_lenta as C  # noqa: E402
from corregir_animaciones.motor import convertir as V  # noqa: E402
from corregir_animaciones.motor import curvas as K  # noqa: E402
from corregir_animaciones.motor import manijas as M  # noqa: E402
from corregir_animaciones.motor import poses as P  # noqa: E402
from corregir_animaciones.motor import suavizar as U  # noqa: E402

if not hasattr(bpy.types.Scene, "golpes"):
    corregir_animaciones.register()
malas = []


def que(bien, texto):
    print(("  bien  " if bien else "  FALLA ") + texto)
    if not bien:
        malas.append(texto)


def punta(ob, n):
    return np.array([m.translation for m in P.muestrear(ob, [M.PUNTA], range(n))[M.PUNTA]])


def fidelidad(ob, clip, cuantas=10):
    original = bpy.data.actions[clip]
    P.mostrar(ob, original)
    n = K.largo(original) + 1
    antes, pies = punta(ob, n), P.muestrear(ob, ["LeftFoot", "RightFoot", "Head"], range(n))
    accion = V.corregir(ob, original, envio.marcas().get(clip, {}), cuantas)
    d = np.linalg.norm(punta(ob, n) - antes, axis=1)
    ahora = P.muestrear(ob, ["LeftFoot", "RightFoot", "Head"], range(n))
    dp = [max((a.translation - b.translation).length for a, b in zip(pies[h], ahora[h])) for h in pies]
    clave = max(d[p.cuadro] for p in accion.golpe_poses)
    print(f"  {clip}: {len(accion.golpe_poses)} poses; punta: en las poses {clave * 100:.1f} cm, media {d.mean() * 100:.1f}, peor {d.max() * 100:.1f} (cuadro {d.argmax()}); pies {dp[0] * 100:.1f} y {dp[1] * 100:.1f}; cabeza {dp[2] * 100:.1f}")
    return accion, clave


def figura():
    """Cada manija está en el dibujo y en el teclado, y en el centro de cada forma se elige la suya."""
    que(set(cuerpo.PARTES) == set(M.VISIBLES) == set(M.AYUDA) == {*atajos.CON_ALT, *atajos.CON_ALT_MAYUS}, "cada manija tiene dibujo, ayuda y atajo")
    mal = [m for m, formas in cuerpo.PARTES.items() for f in formas if cuerpo.parte_en([sum(p[i] for p in f) / len(f) for i in (0, 1)], 0) != m]
    que(not mal, f"las partes del dibujo no se tapan {mal}")


def main():
    ob = M.rig()
    figura()
    al_dia.poner_al_dia(ob)
    que(ob is not None and sum(1 for a in bpy.data.actions if a.get("clip")) == 117, "están los 117 clips")
    for clip in ("longsword-slash-left-lead-right", "longsword-slash-down", "longsword-thrust-left", "longsword-counter-slash", "longsword-block-left"):
        a, clave = fidelidad(ob, clip)
        que(clave < .01, f"{clip}: en cada pose el cuerpo queda como en el original")
        bpy.data.actions.remove(a)
    accion, clave = fidelidad(ob, "longsword-slash-right")
    que(clave < .01, "slash-right: en cada pose el cuerpo queda como en el original")
    codos(ob, accion)
    munecas(ob, accion)
    hombros(ob, accion)
    rodillas(ob, accion)
    capa = ob.data.collections["Manijas"]
    bpy.ops.golpes.ver(accion="longsword-slash-right")
    escondidas = not capa.is_visible
    bpy.ops.golpes.ver(accion=accion.name)
    que(escondidas and capa.is_visible, "con el original en pantalla no hay manijas")
    navegar(ob, accion)
    acciones(ob, accion)
    manos(ob, accion)
    cuello(ob, accion)
    camara(ob, accion)
    otras(ob)
    suave(ob)
    retoques(ob, accion)
    borrar(ob, accion)
    editar(ob, accion)
    ida_y_vuelta(ob)
    print("todo bien" if not malas else f"{len(malas)} mal")
    sys.exit(1 if malas else 0)


def navegar(ob, accion):
    """El buscador y la pantalla hablan siempre del mismo clip, y sus versiones están a un clic."""
    ajustes = bpy.context.scene.golpes
    clip, otro = accion["origen"], "longsword-slash-left"
    ajustes.clip = otro
    que(en_curso()[1].name == otro, "elegir un clip lo muestra")
    bpy.ops.golpes.ver(accion=accion.name)
    que(ajustes.clip == clip and en_curso()[1] == accion, "ver una corrección lleva el buscador a su clip")
    ajustes.clip = clip
    que(en_curso()[1] == accion, "elegir el clip que ya se ve no saca la corrección")
    lista = [a.name for a in versiones(clip)]
    que(lista[0] == clip and accion.name in lista and all(n.startswith(clip + "-mano") for n in lista[1:]), "las versiones son el original y sus correcciones")
    bpy.ops.golpes.ver(accion=versiones(clip)[0].name)
    que(en_curso()[1].name == clip, "original muestra el original de lo que se estaba viendo")
    bpy.ops.golpes.ver(accion=accion.name)


def acciones(ob, accion):
    """Telegraph, strike y recovery se ven y se repiten por separado, y sus uniones son el mismo cuadro."""
    escena, f = bpy.context.scene, P.fases(accion)
    que(list(f) == ["GOLPE", "TELEGRAPH", "STRIKE", "RECOVERY"] and f["TELEGRAPH"][1] == f["STRIKE"][0] and f["STRIKE"][1] == f["RECOVERY"][0], "un golpe son tres acciones, una detrás de otra")
    for fase, (a, b) in f.items():
        escena.golpes.fase = fase
        que((escena.frame_start, escena.frame_end) == (a, b) and a <= escena.frame_current <= b and C.tramo(accion, a, False) == (a, b), f"{fase}: se ve sólo del {a} al {b}")
    escena.golpes.fase = "GOLPE"


def munecas(ob, accion):
    """Cada muñeca gira sola, y con el teclado cada toque hace lo que dice y queda guardado."""
    huesos = ["LeftHand", "RightHand", "LeftLowerArm", "RightLowerArm", M.PUNTA, "Weapon", "pecho"]
    cuadro = accion.golpe_poses[1].cuadro
    bpy.ops.golpes.ir(cuadro=cuadro)
    antes = {h: v[0] for h, v in P.muestrear(ob, huesos, [cuadro]).items()}

    def corre():
        ahora = P.muestrear(ob, huesos, [0, cuadro])
        return {h: (ahora[h][1].translation - antes[h].translation).length for h in huesos}
    bpy.ops.golpes.tomar(manija="mano-der")
    bpy.ops.golpes.empujar(eje="X", signo=1, gira=True)
    d = corre()
    que(d[M.PUNTA] > .03 and max(d["RightHand"], d["RightLowerArm"]) < .001, f"la muñeca derecha mueve la punta {d[M.PUNTA] * 100:.1f} cm y el brazo nada")
    bpy.ops.golpes.empujar(eje="X", signo=-1, gira=True)
    que(max(corre().values()) < .001, "el toque contrario lo deshace")
    bpy.ops.golpes.tomar(manija="muneca-izq")
    bpy.ops.golpes.empujar(eje="Y", signo=1, gira=True)
    d = corre()
    que(d["LeftHand"] > .002 and max(d[M.PUNTA], d["Weapon"], d["RightHand"]) < .001, f"la muñeca izquierda gira en el puño: {d['LeftHand'] * 1000:.0f} mm, y la espada quieta")
    volver(ob)
    ob.pose.bones["muneca-izq"].matrix_basis.identity()
    bpy.ops.golpes.agregar()
    bpy.ops.golpes.tomar(manija="espada")
    bpy.ops.golpes.empujar(eje="Y", signo=1)
    que(abs(corre()[M.PUNTA] - .01) < .0005, "mover la espada un toque: 1 cm")
    bpy.ops.golpes.empujar(eje="Y", signo=-1, fino=True)
    que(abs(corre()[M.PUNTA] - .008) < .0005, "con Mayús: 2 mm")
    bpy.ops.golpes.empujar(eje="Y", signo=-1)
    bpy.ops.golpes.empujar(eje="Y", signo=1, fino=True)
    bpy.ops.golpes.tomar(manija="pecho")
    bpy.ops.golpes.empujar(eje="X", signo=1)
    que(max(corre().values()) < .001, "el pecho no se mueve, sólo gira")


def manos(ob, original):
    a = original.copy()
    P.mostrar(ob, a)
    c = a.golpe_poses[2].cuadro
    bpy.ops.golpes.ir(cuadro=c)
    ver = lambda: {h: ob.pose.bones[h].matrix.copy() for h in ("RightHand", "LeftHand", "Weapon", M.PUNTA)}
    lejos = lambda x, y, h: (x[h].translation - y[h].translation).length * 100
    for manija, mano, otra in (("palma-der", "RightHand", "LeftHand"), ("muneca-izq", "LeftHand", "RightHand")):
        v0 = ver()
        bpy.ops.golpes.tomar(manija=manija)
        bpy.ops.golpes.empujar(eje="Y", signo=-1)
        bpy.ops.golpes.empujar(eje="X", signo=1)
        v1 = ver()
        que(lejos(v0, v1, mano) > 1 and max(lejos(v0, v1, h) for h in (otra, "Weapon", M.PUNTA)) < .05, f"{manija} mueve su mano {lejos(v0, v1, mano):.1f} cm; la espada y la otra mano, quietas")
        bpy.ops.golpes.volver()
        lejos_del_eje, cruzada, alto = A.medir(ob, manija)
        que(lejos_del_eje < .002 and cruzada < 2 and A.MANGO[0] < alto < A.MANGO[1], f"{manija} vuelve a empuñar: a {lejos_del_eje * 1000:.0f} mm del eje, cruzada {cruzada:.0f}°")
        que(lejos(v1, ver(), "Weapon") < .05, "empuñar no mueve la espada")
    P.mostrar(ob, original)


def cuello(ob, original):
    a = original.copy()
    P.mostrar(ob, a)
    bpy.ops.golpes.ir(cuadro=a.golpe_poses[2].cuadro)
    ver = lambda: {h: ob.pose.bones[h].matrix.copy() for h in ("Neck", "Head", "Chest", "Weapon", "LeftHand")}
    giro = lambda x, y, h: np.degrees(x[h].to_quaternion().rotation_difference(y[h].to_quaternion()).angle)
    for eje in "XYZ":
        v0 = ver()
        bpy.ops.golpes.tomar(manija="cuello")
        bpy.ops.golpes.empujar(eje=eje, signo=1, gira=True)
        v1 = ver()
        g = [giro(v0, v1, h) for h in ("Neck", "Head")]
        que(np.allclose(g, 3, atol=.1) and max((v0[h].translation - v1[h].translation).length for h in ("Neck", "Chest", "Weapon", "LeftHand")) < 1e-4,
            f"cuello, eje {eje}: gira {g[0]:.1f}° y la cabeza {g[1]:.1f}°; lo demás, quieto")
    bpy.ops.golpes.tomar(manija="cabeza")
    bpy.ops.golpes.empujar(eje="Z", signo=1, gira=True)
    v2 = ver()
    que(abs(giro(v1, v2, "Head") - 3) < .1 and giro(v1, v2, "Neck") < 2, "la manija Cabeza sigue girando la cabeza")
    P.mostrar(ob, original)


def camara(ob, accion):
    escena = bpy.context.scene
    fin, p = K.largo(accion), [x.cuadro for x in accion.golpe_poses]
    que(C.tramo(accion, p[3], False) == (0, fin) and C.tramo(accion, p[3], True) == (p[2], p[4]) and C.tramo(accion, 0, True) == (0, p[1]), "cámara lenta: todo o alrededor de la pose")
    escena.golpes.rapidez, escena.golpes.cerca = "25", False
    bpy.ops.golpes.ir(cuadro=0)
    capa = ob.data.collections["Manijas"]
    bpy.ops.golpes.reproducir()
    vistos = [C.avanzar(1 / 60) for _ in range(8)]
    que(np.allclose(np.diff(vistos), .25) and not capa.is_visible, "a 25 % avanza un cuarto de cuadro cada vez y esconde las manijas")
    for _ in range(4 * fin + 40):
        ultimo = C.avanzar(1 / 60)
    que(ultimo < fin, "llega al final, espera y repite")
    bpy.ops.golpes.reproducir()
    que(not C.andando() and capa.is_visible and escena.frame_subframe == 0, "al parar queda en un cuadro entero, con las manijas")


def otras(ob):
    """Lo que un golpe no tiene: clips que se repiten y clips en que gira la raíz."""
    marcas = envio.marcas()
    a = V.corregir(ob, bpy.data.actions["longsword-stance-long-hold-loop"], marcas["longsword-stance-long-hold"], 6)
    que(a.name == "longsword-stance-long-hold-mano-loop" and not P.abierto(a), "un ciclo corregido sigue siendo un ciclo")
    bpy.ops.golpes.ir(cuadro=0)
    bpy.ops.golpes.tomar(manija="espada")
    bpy.ops.golpes.empujar(eje="Y", signo=1)
    que(not P.abierto(a), "tocar la primera pose de un ciclo toca también la última")
    ob.pose.bones["espada"].location.x += .05
    ob.pose.bones["espada"].keyframe_insert("location")
    abierto = P.abierto(a)
    bpy.ops.golpes.cerrar()
    que(abierto and not P.abierto(a), "avisa si el ciclo quedó abierto, y lo cierra")
    a = V.corregir(ob, bpy.data.actions["longsword-guard-turn-left"], {}, 8)
    fin = P.muestrear(ob, [M.RUMBO], [K.largo(a)])[M.RUMBO][0] @ ob.data.bones[M.RUMBO].matrix_local.inverted()
    que(abs(np.degrees(fin.to_quaternion().angle) - 90) < 1, "guard-turn-left conserva el giro de la raíz")


def suave(ob):
    """Suavizar clips de distinto tipo, con un temblor puesto a propósito."""
    marcas = envio.marcas()
    for clip in ("longsword-slash-down", "longsword-thrust-left", "longsword-block-left", "longsword-guard-step-left", "longsword-guard-turn-left", "longsword-stance-long-hold-loop"):
        a = V.corregir(ob, bpy.data.actions[clip], marcas.get(clip.removesuffix("-loop"), {}), 10)
        n = K.largo(a) + 1
        for fc in K.curvas(a):
            if '"espada"' in fc.data_path and fc.data_path.endswith("location"):
                for c in range(4, min(n - 2, 16), 3):
                    fc.keyframe_points.insert(c, fc.evaluate(c) + (.03 if c % 2 else -.03))
        P.mostrar(ob, a)
        antes = punta(ob, n)
        de_manos = lambda x: [t for _, t in P.revisar(ob, x) if "mano" in t]
        agarraban = [t for t in de_manos(a) if "no agarra" in t]           # hay clips que ya venían mal agarrados: suavizar no los empeora
        P.mostrar(ob, a)
        b, tramos, cortes = U.suavizar(ob, a)
        ahora = punta(ob, n)
        tiron = [np.linalg.norm(np.diff(x[:18], 3, axis=0), axis=1).max() * 100 for x in (antes, ahora)]
        G = P.muestrear(ob, list(U.PIES.values()), range(n))
        corre = [np.ptp(np.array([m.translation for m in G[U.PIES[pie]]])[a_:b_ + 1, :2], axis=0).max() * 100 for pie, ts in tramos.items() for a_, b_ in ts]
        puntas = max(np.linalg.norm(ahora[k] - antes[k]) for k in (0, -1)) * 100
        que(tiron[1] < tiron[0] * .6 and puntas < 1.5 and max(corre, default=0) < 1.5 and not P.abierto(b) and not [t for t in de_manos(b) if "no llega" in t or not agarraban],
            f"suavizar {b.name}: tirón {tiron[0]:.1f} → {tiron[1]:.1f}, puntas {puntas:.1f} cm, pie apoyado {max(corre, default=0):.1f} cm, frenazos {cortes}, {len(b.golpe_poses)} poses")
        bpy.data.actions.remove(a)
        bpy.data.actions.remove(b)
    recta = np.array([[min(k, 20) * .5 + max(0, k - 20) * .05, 0, 0] for k in range(40)])
    print('  frenazos de los originales', {c: U.frenazos(punta(ob, K.largo(bpy.data.actions[c]) + 1)) for c in ('longsword-slash-right', 'longsword-slash-down', 'longsword-thrust-left', 'longsword-slash-left', 'longsword-block-left') if P.mostrar(ob, bpy.data.actions[c]) is None})
    que(U.frenazos(recta) == [20] and U.frenazos(np.cumsum(np.sin(np.linspace(0, 3.1, 40)))[:, None] * [.5, 0, 0]) == [], "reconoce un frenazo en seco, y no lo confunde con frenar de a poco")


def retoques(ob, original):
    a = original.copy()
    P.mostrar(ob, a)
    c = a.golpe_poses[2].cuadro
    bpy.ops.golpes.ir(cuadro=c)
    ver = lambda: {h: ob.pose.bones[h].matrix.copy() for h in (M.PUNTA, "Weapon", "LeftHand", M.AGARRE)}
    lejos = lambda x, y, h: (x[h].translation - y[h].translation).length * 100
    v0 = ver()
    bpy.ops.golpes.tomar(manija="espada-punta")
    for _ in range(10):
        bpy.ops.golpes.empujar(eje="Y", signo=1)
    v1 = ver()
    que(lejos(v0, v1, M.PUNTA) > 5 and lejos(v0, v1, "Weapon") < .1, f"Punta: la punta va {lejos(v0, v1, M.PUNTA):.1f} cm y el puño queda")
    bpy.ops.golpes.tomar(manija="espada-puno")
    for _ in range(5):
        bpy.ops.golpes.empujar(eje="X", signo=1)
    v2 = ver()
    que(lejos(v1, v2, "Weapon") > 3 and lejos(v1, v2, M.PUNTA) < lejos(v1, v2, "Weapon"), f"Puño: el puño va {lejos(v1, v2, 'Weapon'):.1f} cm y la punta {lejos(v1, v2, M.PUNTA):.1f}")
    bpy.ops.golpes.tomar(manija="espada-filo")
    pb = ob.pose.bones["espada-filo"]
    pb.rotation_quaternion = Quaternion((0, 1, 0), .5)
    bpy.ops.golpes.agregar()
    bpy.ops.golpes.ir(cuadro=c)
    v3 = ver()
    giro = v2["Weapon"].to_quaternion().rotation_difference(v3["Weapon"].to_quaternion()).angle
    que(lejos(v2, v3, M.PUNTA) < .1 and abs(giro - .5) < .01, "Filo: la hoja gira sobre sí misma")
    bpy.ops.golpes.empujar(eje="X", signo=1, gira=True)
    e = pb.rotation_quaternion
    que(abs(e.x) + abs(e.z) < 1e-5, "Filo: con el teclado también gira sólo sobre la hoja")
    v3 = ver()
    bpy.ops.golpes.tomar(manija="espada")
    v4 = ver()
    que(max(lejos(v3, v4, h) for h in v3) < .1 and ob.pose.bones["espada-puno"].location.length < 1e-6, "al volver a Espada la pose no cambia y los retoques quedan en cero")
    que(lejos(v4, v4 | {"LeftHand": v4[M.AGARRE]}, "LeftHand") < 1, "la mano izquierda sigue agarrada")
    bpy.context.scene.frame_set(c + 1)
    ob.pose.bones["espada"].keyframe_insert("location")
    que(P.sueltos(a) == [c + 1], "avisa de un retoque suelto")
    bpy.ops.golpes.limpiar()
    limpia = ob.animation_data.action
    que(limpia != a and not P.sueltos(limpia) and P.sueltos(a) == [c + 1], "la copia limpia no lo tiene, y la otra no cambia")
    P.mostrar(ob, original)


def borrar(ob, original):
    """Los tres cortes, sobre una copia."""
    def nueva():
        a = original.copy()
        P.mostrar(ob, a)
        return a, K.largo(a), punta(ob, K.largo(a) + 1), [p.cuadro for p in a.golpe_poses]

    def lejos(a, b):
        return np.linalg.norm(a - b, axis=1).max() * 100
    corte = next(p.cuadro for p in original.golpe_poses if p.papel == "CORTE")
    for aqui in (12, 16):
        a, fin, antes, poses = nueva()
        bpy.context.scene.frame_set(aqui)
        bpy.ops.golpes.borrar(parte="ANTES")
        d = punta(ob, fin - aqui + 1) - antes[aqui:]
        d = np.linalg.norm(d, axis=1) * 100
        ahora = [p.cuadro for p in a.golpe_poses]
        que(K.largo(a) == fin - aqui and ahora == [0] + [c - aqui for c in poses if c > aqui] and next(p.cuadro for p in a.golpe_poses if p.papel == "CORTE") == corte - aqui,
            f"empezar en el {aqui}: quedan {len(ahora)} poses y el corte sale en el {corte - aqui}")
        que(d.max() < .1, f"empezar en el {aqui}: lo que queda es idéntico ({d.max() * 10:.2f} mm)")
        claves = {tuple(round(k.co.x) for k in fc.keyframe_points) for fc in K.curvas(a)}
        que(claves == {tuple(ahora)}, "las claves siguen a las poses")
    a, fin, antes, poses = nueva()
    bpy.context.scene.frame_set(70)
    bpy.ops.golpes.borrar(parte="DESPUES")
    que(K.largo(a) == 70 and lejos(punta(ob, 71), antes[:71]) < .1, "terminar en el 70: lo anterior no cambia")
    a, fin, antes, poses = nueva()
    bpy.context.scene.frame_set(12)
    bpy.context.scene.golpes.tramo = 6
    bpy.ops.golpes.borrar(parte="TRAMO")
    ahora = punta(ob, fin - 5)
    v = np.linalg.norm(np.diff(ahora[:25], axis=0), axis=1) * M.FPS
    que(K.largo(a) == fin - 6 and lejos(ahora[[12, 15, 23, 40]], antes[[12, 21, 29, 46]]) < .1 and v[11:16].max() < 25, "borrar 6 cuadros del medio: las poses quedan igual y no hay salto")
    print("  rapidez de la punta en la unión (m/s)", v[8:20].round(1), "antes", (np.linalg.norm(np.diff(antes[:32], axis=0), axis=1) * M.FPS)[8:27].round(1))
    bpy.context.scene.frame_set(corte)
    bpy.ops.golpes.borrar(parte="ANTES")
    que(K.largo(a) == fin - 6, "no deja borrar la pose en que sale el corte")
    P.mostrar(ob, original)


def volver(ob):
    pb = ob.pose.bones["muneca-izq"]
    pb.location += Vector((.04, .01, -.05))
    bpy.context.view_layer.update()
    espada = ob.pose.bones["Weapon"].matrix.copy()
    bpy.ops.golpes.tomar(manija="muneca-izq")
    bpy.ops.golpes.volver()
    igual = (ob.pose.bones["Weapon"].matrix.translation - espada.translation).length < 1e-4
    lejos = P.volver_al_puno(ob, ob.animation_data.action, bpy.context.scene.frame_current)[0]
    que(igual and A.agarra(ob, "muneca-izq") and lejos < 1e-3, f"la mano vuelve a empuñar, la espada queda quieta y repetirlo no la mueve ({lejos * 1000:.1f} mm)")


def codos(ob, accion):
    cuadros, huesos = [p.cuadro for p in accion.golpe_poses], ["LeftLowerArm", "RightLowerArm", "LeftHand", "RightHand"]
    ahora = P.muestrear(ob, huesos, cuadros)
    P.mostrar(ob, bpy.data.actions["longsword-slash-right"])
    antes = P.muestrear(ob, huesos, cuadros)
    P.mostrar(ob, accion)
    lejos = max((a.translation - b.translation).length for h in huesos for a, b in zip(antes[h], ahora[h]))
    que(lejos < .01, f"en cada pose los codos quedan como en el original: {lejos * 100:.1f} cm")
    for manija, codo, mano in (("codo-izq", "LeftLowerArm", "LeftHand"), ("codo-der", "RightLowerArm", "RightHand")):
        bpy.context.scene.frame_set(0)
        pb = ob.pose.bones[manija]
        a = {h: ob.pose.bones[h].matrix.translation.copy() for h in (codo, mano)}
        pb.location.z += .15
        bpy.context.view_layer.update()
        d = {h: (ob.pose.bones[h].matrix.translation - a[h]).length for h in a}
        que(d[codo] > .03 and d[mano] < .002, f"{manija} mueve el codo {d[codo] * 100:.1f} cm y la mano {d[mano] * 100:.1f}")
        pb.location.z -= .15


def hombros(ob, accion):
    cuadros, huesos = [p.cuadro for p in accion.golpe_poses], ["LeftUpperArm", "RightUpperArm"]
    ahora = P.muestrear(ob, huesos, cuadros)
    P.mostrar(ob, bpy.data.actions["longsword-slash-right"])
    antes = P.muestrear(ob, huesos, cuadros)
    P.mostrar(ob, accion)
    lejos = max((a.translation - b.translation).length for h in huesos for a, b in zip(antes[h], ahora[h]))
    que(lejos < .01, f"en cada pose los hombros quedan como en el original: {lejos * 100:.1f} cm")
    for manija, lado in M.HOMBROS.items():
        bpy.context.scene.frame_set(0)
        lugar = lambda h: ob.pose.bones[lado + h].matrix.translation.copy()
        brazo, mano, pb = lugar("UpperArm"), lugar("Hand"), ob.pose.bones[manija]
        que((pb.matrix.translation - brazo).length < .002, f"{manija} está donde nace el brazo")
        pb.location.z += .05
        bpy.context.view_layer.update()
        que((lugar("UpperArm") - brazo).length > .03 and (lugar("Hand") - mano).length < .002,
            f"{manija} mueve el hombro {(lugar('UpperArm') - brazo).length * 100:.1f} cm y la mano {(lugar('Hand') - mano).length * 100:.1f}")
        medio, brazo_local = (ob.pose.bones[lado + h] for h in ("ShoulderHalf", "UpperArm"))
        q = lambda b: ob.convert_space(pose_bone=b, matrix=b.matrix, from_space="POSE", to_space="LOCAL").to_quaternion()
        falta = Quaternion().slerp(q(brazo_local), .5).rotation_difference(q(medio)).angle
        que(min(falta, 6.2832 - falta) < .02, f"el relleno de {manija} toma la mitad del giro del brazo")
        pb.location.z -= .05


def rodillas(ob, accion):
    cuadros, huesos = [p.cuadro for p in accion.golpe_poses], ["LeftLowerLeg", "RightLowerLeg", "LeftFoot", "RightFoot"]
    ahora = P.muestrear(ob, huesos, cuadros)
    P.mostrar(ob, bpy.data.actions["longsword-slash-right"])
    antes = P.muestrear(ob, huesos, cuadros)
    P.mostrar(ob, accion)
    lejos = max((a.translation - b.translation).length for h in huesos for a, b in zip(antes[h], ahora[h]))
    que(lejos < .01, f"en cada pose las rodillas quedan como en el original: {lejos * 100:.1f} cm")
    for manija, (lado, _) in M.RODILLAS.items():
        bpy.context.scene.frame_set(0)
        lugar = lambda h: ob.pose.bones[lado + h].matrix.translation.copy()
        rodilla, pie, pb = lugar("LowerLeg"), lugar("Foot"), ob.pose.bones[manija]
        lado_a = ob.pose.bones[lado + "UpperLeg"].matrix.to_3x3().col[0].normalized() * .12
        hacia = pb.matrix.to_quaternion().inverted() @ lado_a
        pb.location += hacia
        bpy.context.view_layer.update()
        corre = lugar("LowerLeg") - rodilla
        que(corre.length > .02 and corre.dot(lado_a) > 0 and (lugar("Foot") - pie).length < .002, f"{manija} mueve la rodilla {corre.length * 100:.1f} cm hacia ella y el pie {(lugar('Foot') - pie).length * 100:.1f}")
        pb.location -= hacia


def editar(ob, accion):
    bpy.ops.object.mode_set(mode="OBJECT")
    carga = next(p for p in accion.golpe_poses if p.name.startswith("Carga"))
    bpy.ops.golpes.tomar(manija="espada")
    que(ob.mode == "POSE", "tomar una manija entra en modo pose")
    bpy.ops.golpes.ir(cuadro=carga.cuadro)
    antes = P.muestrear(ob, ["RightHand", "LeftHand", "LeftFoot", "Hips"], [carga.cuadro])
    pb = ob.pose.bones["espada"]
    pb.rotation_quaternion = pb.rotation_quaternion @ Quaternion((0, 0, 1), .3)
    bpy.ops.golpes.agregar()
    d = P.muestrear(ob, ["RightHand", "LeftHand", "LeftFoot", "Hips", M.AGARRE], [carga.cuadro])
    corre = {h: (d[h][0].translation - antes[h][0].translation).length for h in antes}
    que(corre["LeftHand"] > .02 and corre["LeftFoot"] < .001 and corre["Hips"] < .001, "girar la espada mueve las manos y nada más")
    que((d["LeftHand"][0].translation - d[M.AGARRE][0].translation).length < .01, "la mano izquierda sigue agarrada")
    n, fin = len(accion.golpe_poses), K.largo(accion)
    i = next(i for i, p in enumerate(accion.golpe_poses) if p.papel == "CORTE")
    viejo = [p.cuadro for p in accion.golpe_poses]
    accion.golpe_poses[i].tiempo += 6 / 60
    nuevo = [p.cuadro for p in accion.golpe_poses]
    que(nuevo == viejo[:i] + [c + 6 for c in viejo[i:]] and K.largo(accion) == fin + 6, "mover una pose corre las siguientes")
    claves = {tuple(round(k.co.x) for k in fc.keyframe_points) for fc in K.curvas(accion)}
    que(claves == {tuple(nuevo)}, "todas las claves están en las poses")
    bpy.context.scene.frame_set(1)
    bpy.ops.golpes.agregar()
    que(len(accion.golpe_poses) == n + 1 and accion.golpe_poses[1].cuadro == 1, "agregar una pose")
    bpy.ops.golpes.quitar(indice=1)
    que(len(accion.golpe_poses) == n, "quitar una pose")
    pb.location.x += .8
    bpy.context.scene.frame_set(accion.golpe_poses[2].cuadro)
    pb.location.x += .8
    bpy.ops.golpes.agregar()
    bpy.ops.golpes.revisar()
    avisos = [a.name for a in bpy.context.scene.golpes.avisos]
    que(any("mano" in a for a in avisos), f"revisar avisa si una mano no llega: {avisos}")


def ida_y_vuelta(ob):
    """Un original que sale de Blender tiene que quedar como el archivo del juego."""
    sys.path.insert(0, AQUI)
    import pistas as J
    clip = bpy.data.actions["longsword-slash-right"]
    P.mostrar(ob, clip)
    g = J.Cuerpo("humano").exigir("longsword-slash-right").glb
    union, huesos = J.reposos(g), M.del_juego(ob)
    G = P.muestrear(ob, huesos, range(K.largo(clip) + 1))
    a, b = np.array(M.DE_GLTF.inverted()), np.array(M.DE_GLTF)
    D = {h: np.array([a @ np.array(m) @ np.linalg.inv(np.array(ob.data.bones[h].matrix_local)) @ b for m in G[h]]) for h in huesos}
    p, q = J.pistas(g, union, D), g.leer("longsword-slash-right")
    fijos = [h for h in huesos if "Fix" not in h and "Half" not in h]
    lugar = max(np.abs(p[h + "|translation"] - q[h + "|translation"]).max() for h in fijos)
    giro = max(np.degrees(2 * np.arccos(np.clip(np.abs((p[h + "|rotation"] * q[h + "|rotation"]).sum(1)), 0, 1))).max() for h in fijos)
    que(lugar < .0005 and giro < .2, f"ida y vuelta: {lugar * 1000:.2f} mm y {giro:.2f}°")
    m = J.pisadas(D, union)
    print("  pisadas medidas", m, "las del juego", {k: envio.marcas()["longsword-slash-right"][k] for k in m})


main()
