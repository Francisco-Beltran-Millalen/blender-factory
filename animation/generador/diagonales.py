"""Diagonales del trote: el trote (o el trote hacia atrás) con la cadera girada hacia donde va.

blender -b personajes/goblin/goblin_v14.blend --python generador/locomotion.py --python generador/locomotion.py \
    --python generador/retarget_ual.py --python generador/diagonales.py --python generador/espada_2h.py \
    --python generador/escudo.py --python generador/arco.py --python generador/export_godot.py
No guarda el .blend: las acciones nuevas se suman a las pistas NLA que dejó `generate` y salen en la exportación.

Fuente: Kevin Iglesias `Run01_ForwardLeft` y las otras tres, medidas en `reference_timing.json` (giro medio respecto
del frente): adelante a la izquierda cadera 44,4°, pecho 20,7°, cabeza 2,1°; atrás a la izquierda −44,8°, −20,6°,
−0,7°. `PARTE` es la fracción del giro de la cadera que se queda cada hueso (los que no están, la de su padre); la
columna y el cuello a mitad de camino son nuestros. En `DIAGONALES` el giro positivo es hacia la izquierda.

Cada cuadro se lee de la acción ya escrita y se gira sobre el eje vertical; el avance de `Root` gira entero, así el
clip va en diagonal a la velocidad del trote y conserva sus fases (`LOCK_LEFT_LANDS`).
"""
import math
import os

import bpy
from bpy_extras import anim_utils
from mathutils import Matrix, Quaternion, Vector

ruta = os.path.normpath(os.path.join(os.path.dirname(bpy.data.filepath), "..", "..", "generador", "locomotion.py"))
L = {"LOCOMOTION_AUTORUN": False}
with open(ruta, encoding="utf-8") as fh:
    exec(compile(fh.read(), ruta, "exec"), L)

GIRO = math.radians(45.0)
PARTE = {"Hips": 1.0, "Spine": 0.73, "Chest": 0.46, "Neck": 0.23, "Head": 0.0}
DIAGONALES = [
    ("jog-forward-left-loop", "jog-loop", GIRO),
    ("jog-forward-right-loop", "jog-loop", -GIRO),
    ("jog-back-left-loop", "jog-back-loop", -GIRO),
    ("jog-back-right-loop", "jog-back-loop", GIRO),
]
DIAGONALES_AUTORUN = globals().get("DIAGONALES_AUTORUN", True)


def parte(rig, b):
    while b not in PARTE and rig.par[b]:
        b = rig.par[b]
    return PARTE.get(b, 1.0)


def curvas(accion):
    return anim_utils.action_get_channelbag_for_slot(accion, accion.slots[0])


def valor(bolsa, camino, indice, cuadro, si_falta):
    fc = bolsa.fcurves.find(camino, index=indice)
    return fc.evaluate(cuadro) if fc else si_falta


def leer_accion(rig, nombre):
    """Los cuadros (D, pos) y el recorrido de `Root` de una acción escrita por `write_action`, al revés de ella."""
    accion = bpy.data.actions[nombre]
    bolsa = curvas(accion)
    inicio, fin = (round(f) for f in accion.frame_range)
    reposo_raiz = rig.ob.data.bones[L["ROOT"]].matrix_local
    cuadros, recorrido = [], []
    for f in range(inicio, fin + 1):
        D = {}
        for b in rig.order:
            camino = 'pose.bones["%s"].rotation_quaternion' % b
            q = [valor(bolsa, camino, i, f, 1.0 if i == 0 else 0.0) for i in range(4)]
            m = Quaternion(q).normalized().to_matrix()
            p = rig.par[b]
            if p:
                D[b] = D[p] @ rig.R[p] @ (rig.R[p].transposed() @ rig.R[b]) @ m @ rig.R[b].transposed()
            else:
                D[b] = rig.R[b] @ m @ rig.R[b].transposed()
        lugar = Vector([valor(bolsa, 'pose.bones["Hips"].location', i, f, 0.0) for i in range(3)])
        cuadros.append(dict(D=D, pos={"Hips": rig.H["Hips"] + rig.R["Hips"] @ lugar}))
        raiz_lugar = Vector([valor(bolsa, 'pose.bones["%s"].location' % L["ROOT"], i, f, 0.0) for i in range(3)])
        mundo = reposo_raiz @ Matrix.Translation(raiz_lugar) @ reposo_raiz.inverted()
        recorrido.append((mundo.translation.x, -mundo.translation.y, 0.0))
    return cuadros, recorrido


def girar(rig, cuadros, recorrido, angulo):
    eje = {b: Matrix.Rotation(angulo * parte(rig, b), 3, "Z") for b in rig.order}
    todo = Matrix.Rotation(angulo, 3, "Z")
    girados = [dict(D={b: eje[b] @ c["D"][b] for b in rig.order}, pos={"Hips": todo @ c["pos"]["Hips"]}) for c in cuadros]
    camino = []
    for izquierda, adelante, giro in recorrido:
        v = todo @ Vector((izquierda, -adelante, 0.0))
        camino.append((v.x, -v.y, giro))
    return girados, camino


def escribir(rig, nombre, cuadros, recorrido):
    """Escribe la acción y la deja en su pista NLA (silenciada), para que salga en la exportación."""
    goblin = rig.ob
    L["write_action"](nombre, cuadros, rig, recorrido)
    pista = goblin.animation_data.nla_tracks.get(nombre) or goblin.animation_data.nla_tracks.new()
    pista.name = nombre
    for tira in list(pista.strips):
        pista.strips.remove(tira)
    pista.strips.new(nombre, 0, bpy.data.actions[nombre])
    pista.mute = True


def diagonales():
    rig = L["Rig"](bpy.data.objects[L["RIG_NAME"]])
    informe = []
    for nombre, fuente, angulo in DIAGONALES:
        cuadros, recorrido = leer_accion(rig, fuente)
        girados, camino = girar(rig, cuadros, recorrido, angulo)
        escribir(rig, nombre, girados, camino)
        izquierda, adelante, _ = camino[-1]
        informe.append(dict(nombre=nombre, cuadros=len(girados), izquierda_m=round(izquierda, 3),
                            adelante_m=round(adelante, 3)))
    return informe


if DIAGONALES_AUTORUN:
    DIAGONALES_REPORT = diagonales()
    for linea in DIAGONALES_REPORT:
        print("DIAGONAL", linea)
