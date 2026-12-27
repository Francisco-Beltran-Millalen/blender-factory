"""Copia animaciones de la Universal Animation Library (Quaternius, CC0) al goblin, como variantes para el visor.

blender -b personajes/goblin/goblin_v14.blend --python generador/locomotion.py --python generador/locomotion.py \
    --python generador/retarget_ual.py --python generador/export_godot.py
No guarda el .blend: las acciones nuevas se suman a las pistas NLA que dejó `generate` y salen en la exportación.

Los saltos y el roll salen de la UAL. Cada hueso del goblin
copia cuánto giró su par de la UAL desde el reposo, en el espacio del personaje. Como los reposos son distintos (la
UAL está en T), antes se alinea la dirección del hueso de la UAL en reposo con la del goblin: así el hueso del goblin
apunta hacia donde apunta el de la UAL en cada cuadro. La cadera se mueve lo mismo, escalada por la altura de cadera.
Los saltos van en el sitio (el juego lleva el vuelo); el roll guarda su avance en `Root` para que el juego lea su
curva de velocidad.
"""
import math
import os

import bpy
from mathutils import Matrix, Vector

ruta = os.path.normpath(os.path.join(os.path.dirname(bpy.data.filepath), "..", "..", "generador", "locomotion.py"))
L = {"LOCOMOTION_AUTORUN": False}
with open(ruta, encoding="utf-8") as fh:
    exec(compile(fh.read(), ruta, "exec"), L)

REFERENCIAS = os.path.normpath(os.path.join(os.path.dirname(ruta), "..", "referencias"))
UAL1 = os.path.join(REFERENCIAS, "Universal Animation Library[Standard]", "Unreal-Godot")

# (archivo, animación de la UAL, nombre en el goblin, con avance en Root)
CLIPS = [
    (os.path.join(UAL1, "UAL1_Standard.glb"), "Jump_Start", "jump-start-ual", False),
    (os.path.join(UAL1, "UAL1_Standard.glb"), "Jump_Loop", "jump-air-ual-loop", False),
    (os.path.join(UAL1, "UAL1_Standard.glb"), "Jump_Land", "jump-land-ual", False),
    (os.path.join(UAL1, "UAL1_Standard_RM.glb"), "Roll", "roll", True),
]

# hueso del goblin -> hueso de la UAL. El goblin tiene dos huesos de columna; la UAL, tres: el pecho sigue al de arriba
PARES = {"Hips": "pelvis", "Spine": "spine_01", "Chest": "spine_03", "Neck": "neck_01", "Head": "Head"}
for lado, l in (("Left", "l"), ("Right", "r")):
    PARES.update({lado + "Shoulder": "clavicle_" + l, lado + "UpperArm": "upperarm_" + l, lado + "LowerArm": "lowerarm_" + l,
                  lado + "Hand": "hand_" + l, lado + "UpperLeg": "thigh_" + l, lado + "LowerLeg": "calf_" + l,
                  lado + "Foot": "foot_" + l, lado + "Toes": "ball_" + l})
Y = Vector((0.0, 1.0, 0.0))

# cada esqueleto de referencia: sus pares con el goblin y los huesos que dan la cadera, la raíz y el frente (del tobillo
# a la base de los dedos)
UAL = dict(pares=PARES, pelvis="pelvis", raiz="root", tobillo="foot_l", dedos="ball_l")
UAL_AUTORUN = globals().get("UAL_AUTORUN", True)

# Con los brazos arriba el hombro se deformaba mal. Con el brazo a 150° todo el giro caía en la
# articulación del hombro y la malla quedaba como una hoja, con una punta en la axila; repartir de otra forma los pesos
# entre hombro y brazo plegaba el pectoral. En el cuerpo la clavícula y el omóplato suben con el brazo: pasada la
# elevación ESCAPULA_DESDE (ángulo del brazo con la vertical del pecho, 0 = colgando), la clavícula sube
# ESCAPULA_PARTE de lo que sobra, hasta ESCAPULA_MAX, contando lo que ya sube en la UAL. El brazo mantiene su
# dirección en el mundo: la mano llega al mismo lugar y sólo cambia cuánto se dobla cada articulación.
ESCAPULA_DESDE = math.radians(60.0)
ESCAPULA_PARTE = 0.4
ESCAPULA_MAX = math.radians(45.0)


def ritmo_escapular(D, rig):
    arriba = (D["Chest"] @ Vector((0.0, 0.0, 1.0))).normalized()
    for lado in ("Left", "Right"):
        brazo = (D[lado + "UpperArm"] @ rig.R[lado + "UpperArm"] @ Y).normalized()
        elevacion = brazo.angle(-arriba)
        querida = min(max(ESCAPULA_PARTE * (elevacion - ESCAPULA_DESDE), 0.0), ESCAPULA_MAX)
        clavicula = (D[lado + "Shoulder"] @ rig.R[lado + "Shoulder"] @ Y).normalized()
        reposo = (D["Chest"] @ rig.R[lado + "Shoulder"] @ Y).normalized()
        ya = math.asin(max(-1.0, min(1.0, clavicula.dot(arriba)))) - math.asin(max(-1.0, min(1.0, reposo.dot(arriba))))
        falta = querida - max(ya, 0.0)
        eje = clavicula.cross(arriba)
        if falta > 0.0 and eje.length > 1e-6:
            D[lado + "Shoulder"] = Matrix.Rotation(falta, 3, eje.normalized()) @ D[lado + "Shoulder"]


# Preparación del salto: el cuerpo baja y después sube de golpe. Los saltos de
# la UAL empiezan ya agachados; se les anteponen PREPARACION cuadros que bajan desde el reposo del goblin hasta ese
# primer cuadro. El juego despega cuando las piernas se estiran (jump_takeoff_s).
PREPARACION = 6


def preparacion(rig, primero):
    D0, pos0, _ = L["solve"](L["idle"](0.0, rig), rig)
    cuadros = []
    for j in range(PREPARACION):
        w = L["sstep"](j / PREPARACION)
        D = {b: D0[b].to_quaternion().slerp(primero["D"][b].to_quaternion(), w).to_matrix() for b in rig.order}
        cuadros.append(dict(D=D, pos={"Hips": pos0["Hips"].lerp(primero["pos"]["Hips"], w)}))
    return cuadros


def importar(archivo):
    """Importa un .glb (UAL) o un .fbx (Kevin Iglesias) y devuelve su esqueleto y sus acciones por nombre."""
    antes_obj, antes_acc = set(bpy.data.objects), set(bpy.data.actions)
    if archivo.lower().endswith(".fbx"):
        bpy.ops.import_scene.fbx(filepath=archivo)
    else:
        bpy.ops.import_scene.gltf(filepath=archivo)
    nuevos = [o for o in bpy.data.objects if o not in antes_obj]
    esqueleto = next(o for o in nuevos if o.type == "ARMATURE")
    acciones = {a.name: a for a in bpy.data.actions if a not in antes_acc}
    return esqueleto, nuevos, acciones


def accion_de(acciones, animacion):
    return next(a for nombre, a in sorted(acciones.items()) if nombre == animacion or nombre.startswith(animacion + "_")
                or nombre.startswith(animacion + ".") or ("|" + animacion + "|") in nombre)


def leer(rig, ual, accion, con_avance, esqueleto=UAL, extras=()):
    """Lee la acción de la referencia sobre el goblin. Devuelve los cuadros, el avance por cuadro y, para cada hueso de
    `extras` (los huesos de arma de Kevin Iglesias, `B-handProp.R`), su giro y su posición por cuadro en el espacio del
    goblin, la posición relativa a la cadera de la referencia y escalada como el cuerpo."""
    pares = esqueleto["pares"]
    goblin = rig.ob
    a_goblin = goblin.matrix_world.inverted() @ ual.matrix_world

    def en_goblin(m):
        return a_goblin @ m

    nombres = set(pares.values()) | {esqueleto["raiz"], esqueleto["pelvis"], esqueleto["tobillo"], esqueleto["dedos"]}
    reposo = {n: en_goblin(ual.data.bones[n].matrix_local) for n in nombres | set(extras)}
    # hacia adelante: de tobillo a base de los dedos, en el suelo. El goblin mira a −Y
    pie = reposo[esqueleto["dedos"]].translation - reposo[esqueleto["tobillo"]].translation
    pie.z = 0.0
    giro = pie.normalized().rotation_difference(Vector((0.0, -1.0, 0.0))).to_matrix()
    escala = rig.H["Hips"].z / reposo[esqueleto["pelvis"]].translation.z
    alinear = {}
    for g, u in pares.items():
        dir_ual = giro @ reposo[u].to_3x3().normalized() @ Y
        alinear[g] = dir_ual.rotation_difference(rig.R[g] @ Y).to_matrix().inverted()

    ad = ual.animation_data or ual.animation_data_create()
    ad.action = accion
    if ad.action_slot is None and len(accion.slots):
        ad.action_slot = accion.slots[0]
    inicio, fin = (round(f) for f in accion.frame_range)
    escena = bpy.context.scene
    # el importador de FBX deja la escena a los cuadros por segundo del archivo (30 en Kevin Iglesias): se lee por
    # segundos, a FPS cuadros por segundo, cualquiera sea la velocidad de la fuente
    fuente = escena.render.fps / escena.render.fps_base
    cuadros, recorrido, otros = [], [], {e: [] for e in extras}
    pelvis0, raiz0 = reposo[esqueleto["pelvis"]].translation, reposo[esqueleto["raiz"]].translation
    for i in range(round((fin - inicio) / fuente * L["FPS"]) + 1):
        f = inicio + i * fuente / L["FPS"]
        escena.frame_set(int(f), subframe=f - int(f))
        D = {}
        for b in rig.order:
            if b in pares:
                u = pares[b]
                ahora = en_goblin(ual.pose.bones[u].matrix).to_3x3().normalized()
                antes = reposo[u].to_3x3().normalized()
                D[b] = giro @ ahora @ antes.inverted() @ giro.inverted() @ alinear[b]
            else:
                D[b] = D[rig.par[b]] if rig.par[b] else Matrix.Identity(3)
        ritmo_escapular(D, rig)
        pelvis = en_goblin(ual.pose.bones[esqueleto["pelvis"]].matrix).translation
        cadera = giro @ (pelvis - pelvis0) * escala
        avance = Vector((0.0, 0.0, 0.0))
        if con_avance:
            avance = giro @ (en_goblin(ual.pose.bones[esqueleto["raiz"]].matrix).translation - raiz0) * escala
            avance.z = 0.0
        cuadros.append(dict(D=D, pos={"Hips": rig.H["Hips"] + cadera - avance}))
        recorrido.append((avance.x, -avance.y, 0.0))
        for e in extras:
            m = en_goblin(ual.pose.bones[e].matrix)
            otros[e].append(dict(giro=giro @ m.to_3x3().normalized(), lugar=giro @ (m.translation - pelvis) * escala))
    return cuadros, recorrido, otros


def escribir(rig, nombre, cuadros, recorrido=None):
    """Escribe la acción del goblin y la deja en su pista NLA (silenciada), para que salga en la exportación."""
    goblin = rig.ob
    L["write_action"](nombre, cuadros, rig, recorrido)
    pista = goblin.animation_data.nla_tracks.get(nombre) or goblin.animation_data.nla_tracks.new()
    pista.name = nombre
    for tira in list(pista.strips):
        pista.strips.remove(tira)
    pista.strips.new(nombre, 0, bpy.data.actions[nombre])
    pista.mute = True


def copiar(rig, ual, accion, nombre, con_avance):
    cuadros, recorrido, _ = leer(rig, ual, accion, con_avance)
    if nombre.startswith("jump-start"):
        cuadros = preparacion(rig, cuadros[0]) + cuadros
        recorrido = [recorrido[0]] * PREPARACION + recorrido
    escribir(rig, nombre, cuadros, recorrido if con_avance else None)
    return dict(nombre=nombre, cuadros=len(cuadros), segundos=round((len(cuadros) - 1) / L["FPS"], 3),
                avance_m=round(Vector(recorrido[-1][:2]).length, 3))


def copiar_todo():
    escena = bpy.context.scene
    escena.render.fps, escena.render.fps_base = L["FPS"], 1.0
    rig = L["Rig"](bpy.data.objects[L["RIG_NAME"]])
    informe = []
    for archivo in sorted({c[0] for c in CLIPS}):
        ual, objetos, acciones = importar(archivo)
        for _, animacion, nombre, con_avance in (c for c in CLIPS if c[0] == archivo):
            informe.append(copiar(rig, ual, accion_de(acciones, animacion), nombre, con_avance))
        for o in objetos:
            bpy.data.objects.remove(o, do_unlink=True)
    return informe


if UAL_AUTORUN:
    UAL_REPORT = copiar_todo()
    for linea in UAL_REPORT:
        print("UAL", linea)
