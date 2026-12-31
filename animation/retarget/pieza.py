"""Lleva piezas oficiales (`clips/oficial/<set>.glb`) a un cuerpo. El arma y las dos manos mantienen su relación, a la escala del brazo.

    blender -b --factory-startup --python-exit-code 1 --python retarget/pieza.py -- <cuerpo> <set> <patrón> <salida.blend>

Usa las reglas de `llevar.py` (T1 a T9). El arma no se nombra: va por la palma derecha, y si la izquierda la sostiene en la pieza, la sostiene
en el cuerpo. Si no alcanza, adelanta el hombro (T24).
"""
import fnmatch
import json
import os
import sys
import tomllib

import bpy
import numpy as np
from mathutils import Matrix

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)
import llevar as L  # noqa: E402

SOSTIENE = .12          # metros del eje del arma a los que la mano izquierda la está sosteniendo


def leer_arma(rig, accion, n):
    rig.animation_data.action, rig.animation_data.action_slot = accion, accion.slots[0]
    fuera = []
    for f in range(n):
        bpy.context.scene.frame_set(f)
        m = rig.matrix_world @ rig.pose.bones["Weapon"].matrix
        fuera.append((np.array(m.to_3x3().normalized()), np.array(m.translation)))
    return fuera


def con_arma(suyo, mio, cuadros, arma, poses):
    """[(giro, lugar)] del arma en el cuerpo, y a cuántos cm queda la mano izquierda de donde debe."""
    crece, fuera, peor = mio.brazo / suyo.brazo, [], 0.0
    palma = lambda c, D, P, l: P[l + "Hand"] + D[l + "Hand"] @ (c.palma[l] - c.H[l + "Hand"])
    for (D, P), (R, w), pose in zip(cuadros, arma, poses):
        lugar = palma(mio, pose.D, pose.P, "Right") + (w - palma(suyo, D, P, "Right")) * crece
        izquierda = palma(suyo, D, P, "Left") - w
        eje = R[:, 1]
        if np.linalg.norm(izquierda - eje * (izquierda @ eje)) < SOSTIENE:
            meta = lugar + izquierda * crece - pose.D["LeftHand"] @ (mio.palma["Left"] - mio.H["LeftHand"])
            pose.adelantar_hombro("Left", meta)
            peor = max(peor, 100 * pose.doblar("Left", "Arm", meta))
        fuera.append((R, lugar))
    return fuera, peor


def poner_hueso(rig):
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode="EDIT")
    if "Weapon" not in rig.data.edit_bones:
        n = rig.data.edit_bones.new("Weapon")
        n.head = rig.data.edit_bones["RightHand"].head
        n.tail = n.head + rig.data.edit_bones["RightHand"].vector.normalized() * .1
        n.parent, n.use_deform = rig.data.edit_bones["RightHand"], False
    bpy.ops.object.mode_set(mode="OBJECT")


def escribir_arma(rig, mio, nombre, poses, arma):
    reposo = np.array(rig.data.bones["Weapon"].matrix_local)
    accion = bpy.data.actions[nombre]
    bolsa = L.anim_utils.action_ensure_channelbag_for_slot(accion, accion.slots[0])
    filas = []
    for pose, (R, w) in zip(poses, arma):
        mano, arma_ = np.eye(4), np.eye(4)
        mano[:3, :3], mano[:3, 3] = pose.D["RightHand"] @ mio.R["RightHand"], pose.P["RightHand"]
        arma_[:3, :3], arma_[:3, 3] = R, w
        base = np.linalg.inv(mano @ np.linalg.inv(mio.base["RightHand"]) @ reposo) @ arma_
        q = Matrix(base[:3, :3].tolist()).to_quaternion()
        q = np.array(q)
        filas.append(np.r_[base[:3, 3], -q if filas and q @ filas[-1][3:] < 0 else q])
    rig.pose.bones["Weapon"].rotation_mode = "QUATERNION"
    for i, v in enumerate(np.array(filas).T):
        c = bolsa.fcurves.new('pose.bones["Weapon"].' + ("location" if i < 3 else "rotation_quaternion"), index=i if i < 3 else i - 3, group_name="Weapon")
        c.keyframe_points.add(len(v))
        c.keyframe_points.foreach_set("co", np.column_stack([np.arange(len(v)), v]).ravel())
        c.update()


def main():
    nombre, cual, patron, salida = sys.argv[sys.argv.index("--") + 1:]
    with open(os.path.join(AQUI, "cuerpos.toml"), "rb") as fh:
        cuerpos = tomllib.load(fh)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.render.fps = L.FPS
    datos = cuerpos[nombre]
    rig, _ = L.abrir_cuerpo({k: v for k, v in datos.items() if k != "piel"})
    if "seguir_rig_de_control" in rig:
        rig["seguir_rig_de_control"] = 0
    poner_hueso(rig)
    mio, antes, objetos = L.Cuerpo(rig, datos), set(bpy.data.actions), set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=os.path.join(L.ANIMACION, "clips", "oficial", cual + ".glb"))
    nuevos = [o for o in bpy.data.objects if o not in objetos]
    otro = next(o for o in nuevos if o.type == "ARMATURE")
    for pista in list(otro.animation_data.nla_tracks):
        otro.animation_data.nla_tracks.remove(pista)
    suyo = L.Cuerpo(otro, cuerpos["neutro"])
    leidos = {}
    for a in set(bpy.data.actions) - antes:
        if fnmatch.fnmatchcase(a.name.split(".")[0], patron):
            cuadros = L.leer(otro, a)
            leidos[a.name.split(".")[0]] = cuadros, leer_arma(otro, a, len(cuadros))
    for a in set(bpy.data.actions) - antes:
        bpy.data.actions.remove(a)
    for o in nuevos:
        bpy.data.objects.remove(o)
    for clip, (cuadros, arma) in sorted(leidos.items()):
        poses, m = L.llevar(suyo, mio, cuadros, dict(name=clip, category="pieza", obstacles=[], markers={}), {})
        arma, falta = con_arma(suyo, mio, cuadros, arma, poses)
        L.escribir(rig, mio, clip, poses)
        escribir_arma(rig, mio, clip, poses, arma)
        print("LLEVADA", nombre, clip, json.dumps({k: m[k] for k in ("pie_resbala_cm", "suela_hundida_cm", "pie_no_llega_cm", "cadera_corrida_cm")} | {"mano_izquierda_falta_cm": round(falta, 2)}))
    rig["escala_del_arma"] = float(mio.brazo / suyo.brazo)
    rig.animation_data_create()
    L.bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(salida), compress=True)


main()
