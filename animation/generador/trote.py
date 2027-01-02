"""El trote del goblin: giros de 45, 90, 135 y 180 grados a cada lado, sobre el pie de afuera, y el trote de costado. Son un borrador para
corregir a mano.

    blender -b --factory-startup --python-exit-code 1 personajes/goblin/goblin_v14.blend --python generador/trote.py
    blender -b --factory-startup --python-exit-code 1 personajes/goblin/goblin_trote.blend --python generador/trote.py -- exportar

El primero genera `personajes/goblin/goblin_trote.blend` y publica `personajes/goblin/export/goblin_trote.glb`; si el `.blend` ya existe se niega, para no pisar lo corregido
(`-- pisar` lo rehace). El segundo exporta lo que el `.blend` tenga.

Publica con `clips/clips.py publicar`, que revisa el estándar y no cambia clips que ya están sin `--si` (`-- exportar --si`). Para probar sin publicar,
`-- exportar <salida.glb>` escribe sólo ese archivo.

`-- agregar` guarda en el `.blend` los clips que el exportador suma (arcos, giros del otro pie, arranques y frenadas), para corregirlos como los
demás; lo que el archivo ya tiene no cambia. Desde ahí manda el del `.blend`: para que uno vuelva a salir del generador, se borra su acción.

Se corrige con el corrector: `corrector/abrir.sh personajes/goblin/goblin_trote.blend`. Su botón «Llevar al taller de Godot» elige la
corrección de un clip (`elegida`) y exporta; los clips sin corrección salen tal como se generaron.
Un clip sin corrección propia sale en espejo de la de su par (`motor/pares.py`): el del otro lado o, si no tiene lado, el del otro pie.

Cada giro empieza en el trote cuando pisa el pie de afuera y termina en el trote cuando pisa el otro, así que entra y sale sin salto.
Nombre: `jog-turn-<lado>-<grados>`, y con `-r` sobre el otro pie. El juego mide el ángulo entre la marcha y la dirección pedida y elige el más parecido.

Los arcos (`jog-arc-<lado>-<wide|tight>-loop`) salen del trote elegido al exportar, con `doblar.py`: cambia el trote y cambian ellos. Si el
`.blend` ya tiene uno con ese nombre, manda el del `.blend`.

Con la misma regla, al exportar se suman los clips de `APARTE`: giros sobre el otro pie (`giros_otro_pie.py`), arranques (`arranques.py`),
arranques que giran (`arranques_giro.py`, del arranque recto corregido), frenadas (`frenadas.py`) y el trote en pendiente (`pendientes.py`: `jog-uphill-loop`,
`jog-downhill-loop` y sus `-steep`). Si dos módulos dan el mismo nombre, vale el último. Después van los de `DESPUES`, que salen de los clips que
los anteriores dejaron: el arranque y las frenadas en pendiente (`pendientes_extremos.py`: `jog-start-uphill`, `jog-stop-downhill-steep-r`…).

Antes de escribir el archivo, `plantar.py` deja quieta en el suelo la punta de cada pie mientras apoya, en todos los clips y también en los
corregidos a mano (no a los de pendiente: ver `pendientes.py`). Es sólo para lo exportado: las acciones del `.blend` no cambian.
Con `-- exportar ajustar [prueba.glb]`, `ajustar.py` mete después tobillo, rodilla y cadera en su rango y lima los golpes que acusa `suavidad.py`, sin tocar lo aprobado y
con 3° como mucho en lo corregido a mano. Va apagado: en el juego deja más golpes en las piernas que los clips sin ajustar (`joint_trial.gd` del taller).

De costado (`jog-left-loop`, `jog-right-loop`) la pierna que sigue cruza por delante y la que abre camino pasa por detrás, con la cadera
girada hacia el avance. `strafe-left-loop` y `strafe-right-loop`, los oficiales, lo hacen al revés.
"""
import importlib
import json
import math
import os
import subprocess
import sys

import bpy
import numpy as np
from mathutils import Matrix

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)
sys.path.insert(1, os.path.join(AQUI, "..", "corrector"))
import corregir_animaciones  # noqa: E402
import doblar  # noqa: E402
import plantar  # noqa: E402
import transiciones as T  # noqa: E402
from corregir_animaciones.motor import armar, convertir, curvas, poses  # noqa: E402
from corregir_animaciones.motor.pares import correccion  # noqa: E402
from corregir_animaciones.motor import manijas as M  # noqa: E402

ARCHIVO = os.path.join(AQUI, "..", "personajes", "goblin", "goblin_trote.blend")      # lo corregido a mano: está en git
PUBLICADOR = os.path.join(AQUI, "..", "clips", "clips.py")
PASO = os.path.join(AQUI, "work", "goblin_trote_paso.glb")       # de aquí `clips.py publicar` lo lleva a `export/`
CLIP = "jog-turn-%s-%d"
LADOS = {"right": (-1, "L"), "left": (1, "R")}      # signo del giro y pie de afuera
# grados: (cuadros que apoya el pie de afuera, cuadros en total)
TIEMPOS = {45: (9, 16), 90: (11, 19), 135: (15, 23), 180: (19, 27)}
# claves de STRAFE en locomotion.py
COSTADO = dict(stride_share=0.60, lead_fwd=-0.10, trail_fwd=0.10, lead_swing_fwd=-0.08, trail_swing_back=-0.08, hip_yaw=24.0,
               hip_yaw_swing=8.0, counter=0.8, lead_duty=0.26, trail_duty=0.22)
HUESOS = {"Root", "Hips", "Spine", "Chest", "Neck", "Head", *(lado + h for lado in ("Left", "Right") for h in (
    "Shoulder", "UpperArm", "LowerArm", "Hand", "UpperLeg", "LowerLeg", "Foot", "Toes"))}      # los que se animan, además de las orejas
ARCOS = {"wide": 15, "tight": 35}                      # grados por paso, siempre menos que el giro más chico (45): el juego mezcla entre los dos
ARCO = "jog-arc-%s-%s-loop"
APARTE = ["giros_otro_pie", "arranques", "arranques_giro", "frenadas", "pendientes"]    # módulos con `hacer(ob)`: clips que salen del trote elegido
DESPUES = ["pendientes_extremos"]                      # como los de `APARTE`, pero leen clips que aquéllos hacen
LATERALES = ["jog-left-loop", "jog-right-loop"]
K = dict(levanta=0.0, alto=0.07, inclina=0.30, baja=0.03, punta=16.0, adelanta=32.0)


def nombres():
    return [CLIP % (lado, g) for lado in LADOS for g in TIEMPOS] + LATERALES



def del_trote():
    """Los clips que salen solos del trote elegido: {nombre: cómo se hace con esa marcha}."""
    fuera = {}
    for lado, (signo, _) in LADOS.items():
        for abre, g in ARCOS.items():
            fuera[ARCO % (lado, abre)] = lambda m, g=signo * g: doblar.arco(m, g)
    return fuera


def leer_accion(rig, nombre):
    """Los cuadros de una acción, vistos desde `Root`, y cuánto avanza."""
    a, ob, cuadros = bpy.data.actions[nombre], rig.ob, []
    for pista in ob.animation_data.nla_tracks:
        pista.mute = True
    ob.animation_data.action, ob.animation_data.action_slot = a, a.slots[0]
    for i in range(round(a.frame_range[1]) + 1):
        bpy.context.scene.frame_set(i)
        raiz = ob.pose.bones["Root"].matrix @ ob.data.bones["Root"].matrix_local.inverted()
        D, pos = {}, {}
        for b in rig.order:
            m = raiz.inverted() @ ob.pose.bones[b].matrix
            D[b] = m.to_3x3().normalized() @ rig.R[b].transposed()
            pos[b] = m.translation.copy()
        cuadros.append(dict(D=D, pos=pos))
    return cuadros, -raiz.translation.y


def generar():
    L = {"LOCOMOTION_AUTORUN": False}
    with open(os.path.join(AQUI, "locomotion.py"), encoding="utf-8") as fh:
        exec(compile(fh.read(), "locomotion.py", "exec"), L)
    fps = L["FPS"]
    rig = L["Rig"](bpy.data.objects[L["RIG_NAME"]])
    trote, avance = leer_accion(rig, "jog-loop")
    n = len(trote) - 1
    v = (0.0, avance * fps / n)
    pies = T.Pies(rig, L["HEEL_BACK"], L["BALL_FWD"], (rig.T["LeftToes"] - rig.H["LeftToes"]).length)
    pisa = {"L": 0, "R": n // 2}
    for lado, (signo, fuera) in LADOS.items():
        for g, (apoya, total) in TIEMPOS.items():
            a, b = T.Punta(trote, pisa[fuera], v, 0), T.Punta(trote, pisa[T.OTRO[fuera]], v, 0)
            cuadros, camino, falta = T.paso(pies, a, b, fuera, signo * g, total / fps, K, fps, suelta=apoya)
            L["write_action"](CLIP % (lado, g), cuadros, rig, camino)
            empalme = [max(math.degrees(c["D"][h].to_quaternion().rotation_difference(p["D"][h].to_quaternion()).angle) for h in rig.order)
                       for c, p in ((cuadros[0], a.pose()), (cuadros[-1], b.pose()))]
            print("GIRO %-20s %.2f s  a la izquierda %+.2f  adelante %+.2f  falta pierna %2.0f mm  empalmes %.1f %.1f" % (
                CLIP % (lado, g), total / fps, camino[-1][0], camino[-1][1], falta * 1000, *empalme))
    costado(L, rig)
    ob, datos = rig.ob, rig.ob.animation_data
    datos.action = None
    for pista in list(datos.nla_tracks):
        datos.nla_tracks.remove(pista)
    for a in list(bpy.data.actions):
        if a.name not in nombres() + ["jog-loop"]:
            bpy.data.actions.remove(a)
    for m in nombres() + ["jog-loop"]:
        a = bpy.data.actions[m]
        a.use_fake_user = True
    con_manijas(ob, n)
    bpy.context.scene.render.fps = fps
    bpy.ops.wm.save_as_mainfile(filepath=ARCHIVO, compress=True)


def con_manijas(ob, n):
    """Deja sólo al goblin y su esqueleto, con las manijas del corrector, y el nombre de las poses que mandan en cada clip."""
    for o in list(bpy.data.objects):
        if o is not ob and o.name != "Goblin":
            bpy.data.objects.remove(o)
    for d in list(ob.animation_data.drivers):
        if "Rig de control" in d.data_path:
            ob.animation_data.drivers.remove(d)
    for pb in ob.pose.bones:
        for r in [r for r in pb.constraints if r.name == "Rig de control"]:
            pb.constraints.remove(r)
    for texto in list(bpy.data.texts):                  # los paneles del rig de control: ya no está
        bpy.data.texts.remove(texto)
    escena = bpy.context.scene
    escena["cuerpo"], escena["fuente"], escena["generador"] = "goblin", "goblin_trote", "trote.py"
    ob["huesos"] = [b.name for b in ob.data.bones if b.name in HUESOS or "Ear" in b.name]
    for clip in nombres() + ["jog-loop"]:
        bpy.data.actions[clip]["clip"] = clip
    for lado in LADOS:
        for g, (apoya, total) in TIEMPOS.items():
            bpy.data.actions[CLIP % (lado, g)]["poses"] = json.dumps({0: "Pisa el pie de afuera", 2: "Lo planta", apoya - 1: "Lo suelta", total: "Pisa el otro pie"})
    pisa = round(0.09 * n)
    abre, sigue = (round(COSTADO[k] * n) for k in ("lead_duty", "trail_duty"))
    for clip, pie, izq, der in ((LATERALES[0], "izquierdo", abre, sigue), (LATERALES[1], "derecho", sigue, abre)):
        bpy.data.actions[clip]["poses"] = json.dumps({pisa: "Pisa el izquierdo", pisa + izq: "Se levanta el izquierdo",
                                                      pisa + n // 2: "Pisa el derecho", pisa + n // 2 + der: "Se levanta el derecho"})
    corregir_animaciones.register()
    giros = armar.medir_dobleces(ob, [bpy.data.actions[c] for c in nombres()])
    print("DOBLECES", {k: "%.0f° ±%.0f" % (math.degrees(a), b) for k, (a, b) in giros.items()})
    ob["giros"] = {k: a for k, (a, _) in giros.items()}
    armar.construir(ob)
    ob.data.pose_position = "POSE"
    bpy.data.objects["Goblin"].hide_select = True
    escena.tool_settings.use_keyframe_insert_auto = True
    convertir.corregir(ob, bpy.data.actions[CLIP % ("right", 90)], {}, 10)
    escena.golpes.clip = CLIP % ("right", 90)
    bpy.data.orphans_purge(do_recursive=True)


def costado(L, rig):
    """Como los `strafe` de locomotion.py, con otras claves."""
    plan = L["strafe_plan"](L["load_setup"](), rig, **COSTADO)
    n, pisa = plan["frames"], L["LOCK_LEFT_LANDS"]
    for nombre, signo, fichas in (("jog-left-loop", 1, [L["strafe"](i / n - pisa, plan, rig) for i in range(n + 1)]),
                                  ("jog-right-loop", -1, [L["mirror_spec"](L["strafe"](i / n + 0.5 - pisa, plan, rig)) for i in range(n + 1)])):
        L["make_clip"](nombre, fichas, rig, True, root_path=L["straight"](n, signo * plan["stride"], 0.0), ears=plan["ears"])
    print("COSTADO %.2f m/s" % plan["speed"])


def marcha(ob, accion):
    """El trote con manijas, hueso por hueso, visto desde el rumbo."""
    huesos, n = ob.data.bones, curvas.largo(accion)
    poses.mostrar(ob, accion)
    G = poses.muestrear(ob, [*M.del_juego(ob), M.RUMBO], range(n + 1))
    rumbo = G.pop(M.RUMBO)
    G.pop("Root")
    avance = rumbo[0].translation.y - rumbo[-1].translation.y
    vista = {h: [np.array(Matrix.Translation((0, avance * k / n, 0)) @ m) for k, m in enumerate(v)] for h, v in G.items()}
    return doblar.Marcha(vista, {h: huesos[h].parent.name for h in G}, {h: np.array(huesos[h].matrix_local) for h in G}, avance)


def completar(ob):
    """Agrega los clips que salen del trote y que el archivo todavía no tiene. Uno que ya está, con o sin corrección, queda como está."""
    faltan = {n: hace for n, hace in del_trote().items() if n not in bpy.data.actions}
    trote = marcha(ob, correccion("jog-loop")[0]) if faltan else None
    escribir(ob, {nombre: hace(trote) for nombre, hace in faltan.items()})


def aparte(ob):
    """Los clips de los otros módulos, con la misma regla: el que ya está en el archivo no se toca."""
    nombres_ = []
    for tanda in (APARTE, DESPUES):
        hechos = {}
        for modulo in tanda:
            hechos.update(importlib.import_module(modulo).hacer(ob))
        escribir(ob, {n: v for n, v in hechos.items() if n not in bpy.data.actions})
        nombres_ += list(hechos)
    return nombres_


def escribir(ob, clips):
    huesos = ob.data.bones
    for nombre, (vista, raiz) in clips.items():
        G = {h: [Matrix(c @ m) for c, m in zip(raiz, v)] for h, v in vista.items()}
        G["Root"] = [Matrix(c) @ huesos["Root"].matrix_local for c in raiz]
        a = bpy.data.actions.new(nombre)
        a.use_fake_user, a["clip"] = True, nombre
        a.slots.new("OBJECT", ob.name)
        valores = {}
        for h in G:
            padre, reposo = huesos[h].parent, huesos[h].matrix_local
            relativo = padre.matrix_local.inverted() @ reposo if padre else reposo
            valores[h] = curvas.numeros([((G[padre.name][k] @ relativo) if padre else relativo).inverted() @ m for k, m in enumerate(G[h])])
        curvas.densa(a, valores)
        a.use_frame_range, a.frame_start, a.frame_end = True, 0, len(raiz) - 1
        print("SALE DEL TROTE %-26s %d cuadros" % (nombre, len(raiz)))


def agregar():
    """Deja en el `.blend` los clips que todavía no tiene y vuelve a mostrar lo que se estaba viendo."""
    ob, escena = bpy.data.objects["GoblinRig"], bpy.context.scene
    if not hasattr(bpy.types.Action, "golpe_poses"):
        corregir_animaciones.register()
    datos = ob.animation_data
    visto, ranura, cuadro = datos.action, datos.action_slot, escena.frame_current
    M.usar(ob)
    antes = set(bpy.data.actions.keys())
    completar(ob)
    aparte(ob)
    poses.mostrar(ob, visto)
    datos.action_slot = ranura
    escena.frame_set(cuadro)
    print("AGREGADOS %d" % len(set(bpy.data.actions.keys()) - antes))
    bpy.ops.wm.save_mainfile(compress=True)


def publicar(si):
    r = subprocess.run(["python3", PUBLICADOR, "publicar", "goblin", "goblin_trote", PASO, *(["--si"] if si else [])], capture_output=True, text=True)
    os.remove(PASO)
    print((r.stdout + r.stderr).strip())
    if r.returncode:
        raise SystemExit("no se publicó: ver arriba")


def poner(ob, accion, elegida, espejo=False):
    """Escribe en `accion` la corrección `elegida`, cuadro por cuadro, en los huesos del juego."""
    hecha = convertir.al_juego(ob, elegida, espejo)
    for fc in [fc for fc in curvas.curvas(accion) if fc.data_path.split('"')[1] in hecha]:
        curvas.curvas(accion).remove(fc)
    curvas.densa(accion, hecha)
    accion.frame_end = len(hecha["Root"]) - 1         # el generador le fija el largo, y la corrección puede durar más


def exportar(ruta, ajustado=False):
    ob = bpy.data.objects["GoblinRig"]
    if not hasattr(bpy.types.Action, "golpe_poses"):
        corregir_animaciones.register()
    M.usar(ob)
    datos = ob.animation_data
    completar(ob)
    clips = list(dict.fromkeys(nombres() + ["jog-loop"] + list(del_trote()) + aparte(ob)))
    a_mano = {nombre for nombre in clips if correccion(nombre)[0]}
    for nombre in clips:
        elegida, espejo = correccion(nombre)
        if elegida:
            poner(ob, bpy.data.actions[nombre], elegida, espejo)
            print("CORREGIDO %s con %s%s" % (nombre, elegida.name, " en espejo" if espejo else ""))
    M.activar(ob, False)
    for pb in ob.pose.bones:
        pb.matrix_basis.identity()
    datos.action = None
    aplanado = importlib.import_module("pendientes").aplanado      # ya vienen clavados: lo que no debe patinar es el pie que el juego repone
    plantar.plantar(ob, [c for c in clips if not aplanado(c)])          # al final: vale también para lo corregido a mano
    if ajustado:
        importlib.import_module("ajustar").ajustar(ob, clips, a_mano, aplanado)      # rangos y golpes: con los pies ya clavados
    for nombre in clips:
        a = bpy.data.actions[nombre]
        pista = datos.nla_tracks.new()
        pista.name = nombre
        pista.strips.new(nombre, 0, a).action_slot = a.slots[0]
    ob.data.bones["Root"].use_deform = True
    bpy.context.view_layer.objects.active = ob
    ob.hide_set(False)
    for o in bpy.context.view_layer.objects:
        o.select_set(o is ob or o.name == "Goblin")
    bpy.data.objects["Goblin"].hide_select = False
    bpy.data.objects["Goblin"].select_set(True)
    bpy.ops.export_scene.gltf(filepath=ruta, export_format="GLB", use_selection=True, export_animations=True,
                              export_animation_mode="NLA_TRACKS", export_force_sampling=True, export_optimize_animation_size=False,
                              export_skins=True, export_yup=True, export_def_bones=True)


if __name__ == "__main__":
    pedido = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    prueba = next((os.path.abspath(x) for x in pedido if x.endswith(".glb")), None)
    if "agregar" in pedido:
        agregar()
        raise SystemExit(0)
    if "exportar" not in pedido:
        if os.path.exists(ARCHIVO) and "pisar" not in pedido:
            raise SystemExit("ya existe %s y puede tener correcciones a mano: usar `-- exportar` o `-- pisar`" % ARCHIVO)
        generar()
    ruta = prueba or PASO
    os.makedirs(os.path.dirname(ruta), exist_ok=True)
    exportar(ruta, "ajustar" in pedido)
    if not prueba:
        publicar("--si" in pedido)
